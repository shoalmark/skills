import argparse
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tokenize


SCANNER_VERSION = "1.0.0"

# Directories skipped in --path mode (never traversed for generated/VCS artifacts).
SKIP_DIRS = {
    ".git", ".lake", "target", "node_modules", "__pycache__", ".venv", "venv",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", "dist", "build",
}

TEXT_EXTENSIONS = {
    ".lean", ".rs", ".py", ".pyw", ".toml", ".yml", ".yaml", ".json",
    ".md", ".txt", ".sh", ".go", ".ts", ".js", ".c", ".h", ".cpp",
}

SPEC_EXTENSIONS = (".toml", ".json", ".yaml", ".yml")
PROSE_SPEC_RE = re.compile(
    r"(?:^|/)(?:spec|specs|rfcs?)/[^/]+\.md$|(?:^|/)(?:spec|rfc|protocol|draft)[^/]*\.md$",
    re.IGNORECASE,
)
CONTRACT_TOML_RE = re.compile(
    r"(?:^|/)(?:spec|specs|contract|contracts|schema|schemas)/[^/]+\.toml$|"
    r"(?:^|/)(?:contract|envelope|vocabulary|rules[^/]*|schema)\.toml$",
    re.IGNORECASE,
)
VECTOR_DIR_RE = re.compile(
    r"(?:^|/)(?:cases|vectors|conformance|golden|hail-tests|fixtures)/",
    re.IGNORECASE,
)
PLANTED_RE = re.compile(r"(?:planted|mutat|faults?[_-]?test|check_planted|inject[_-]?fault)", re.IGNORECASE)
DIFF_RUNNER_RE = re.compile(
    r"(?:histories|differential|diff[_-]?test|oracle|parity|proptest|quickcheck|falls\.py|model)",
    re.IGNORECASE,
)
FUZZ_PATH_RE = re.compile(r"(?:^|/)fuzz(?:ing|ers?)?(?:/|$)|fuzz_targets/", re.IGNORECASE)
PENDING_NAME_RE = re.compile(r"(?:^|/)PENDING(?:\.[A-Za-z0-9_-]+)?$")
WORKFLOW_RE = re.compile(r"^\.github/workflows/[^/]+\.ya?ml$")
GH_ACTION_USES_RE = re.compile(r"^\s*-?\s*uses:\s*([^\s#]+)")
GH_SHA_PIN_RE = re.compile(r"@[0-9a-f]{40}$")
PIN_FILE_RE = re.compile(r"(?:^|/)(?:PINS\.toml|SHA256SUMS[^/]*|.*manifest.*\.txt)$")
LEAN_TOOLCHAIN_RE = re.compile(r"(?:^|/)lean-toolchain$")
LEAN_FLOATING_RE = re.compile(r"(?:^|:)(?:stable|nightly|latest|main|master)$", re.IGNORECASE)
LAKEFILE_RE = re.compile(r"(?:^|/)lakefile\.(?:toml|lean)$")

LEAN_WORD_SORRY = re.compile(r"\bsorry\b")
LEAN_WORD_ADMIT = re.compile(r"\badmit\b")
LEAN_WORD_NATIVE_DECIDE = re.compile(r"\bnative_decide\b")
LEAN_AXIOM_DECL = re.compile(
    r"^\s*(?:(?:private|protected|noncomputable|unsafe)\s+)*axiom\s+([A-Za-z_][A-Za-z0-9_'.]*)"
)
LEAN_PRINT_AXIOMS = re.compile(r"^\s*#print\s+axioms\s+([A-Za-z0-9_'.]+)")
LEAN_THEOREM_START = re.compile(
    r"^\s*(?:@\[[^\]]*\]\s*)*(?:(?:private|protected|noncomputable|scoped|local)\s+)*"
    r"(?:theorem|lemma)\s+([A-Za-z_][A-Za-z0-9_'.]*)"
)
LEAN_TOP_DECL = re.compile(
    r"^(?:@\[[^\]]*\]\s*)*(?:(?:private|protected|noncomputable|scoped|local|partial|unsafe|meta)\s+)*"
    r"(?:theorem|lemma|def|abbrev|structure|inductive|class|instance|axiom|opaque|"
    r"namespace|end|section|variable|universe|open|import|export|set_option|#)"
)

RUST_IGNORE_RE = re.compile(r"#\[\s*ignore(?:\s*=|\s*\(|\s*\])")
RUST_CFG_TEST_RE = re.compile(r"#\[\s*(?:cfg\s*\(\s*test\s*\)|(?:[A-Za-z0-9_]+::)*test)\s*\]")
RUST_CFG_TEST_MOD_RE = re.compile(r"#\[\s*cfg\s*\(\s*test\s*\)\s*\](?:\s*#\[[^\]]*\])*\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+([A-Za-z_][A-Za-z0-9_]*)\s*;")
TEST_LIKE_PATH_RE = re.compile(
    r"(?:^|/)(?:tests?|fuzz|interop|drills?|e2e|benches|\.github/workflows)(?:/|$)|"
    r"(?:^|/)test_[^/]+$|_tests?\.[^/]+$|(?:^|/)tests?\.rs$",
    re.IGNORECASE,
)
RUST_UNSAFE_RE = re.compile(r"\bunsafe\s*(?:\{|fn\b|impl\b|trait\b)")
RUST_PANIC_RE = re.compile(r"\b(?:todo|unimplemented|panic)!\s*\(")
RUST_UNWRAP_RE = re.compile(r"\.(?:unwrap|expect)\s*\(")
RUST_CLOCK_RE = re.compile(r"\b(?:SystemTime::now|Instant::now)\b")
RUST_FUZZ_MACRO_RE = re.compile(r"\bfuzz_target!\s*\(")

BOUNDARY_SSH_RE = re.compile(r"\bssh-keygen\b|sk-ssh-ed25519|FIDO2|USER_PRESENT", re.IGNORECASE)
BOUNDARY_GIT_RE = re.compile(r"\bgit\s+(?:init|cat-file|rev-parse|commit-tree)|object-format=sha256|--filter=blob:none")
GO_FUZZ_RE = re.compile(r"^\s*func\s+Fuzz[A-Za-z0-9_]*\s*\(")
PY_ATHERIS_RE = re.compile(r"\b(?:atheris|hypothesis)\b")


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def git(root, *args):
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode:
        err = result.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError("git " + args[0] + " failed: " + (err or "exit " + str(result.returncode)))
    return result.stdout


def revision(root, name):
    value = git(root, "rev-parse", "--verify", "--end-of-options", name + "^{commit}").decode("ascii").strip()
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", value):
        raise ValueError("expected a commit id")
    return value


def load_git_snapshot(root, rev):
    """Read committed regular files from `rev` without touching the working tree."""
    files = {}
    symlinks = []
    submodules = []
    entries = []
    for entry in git(root, "ls-tree", "-rz", "--full-tree", rev).split(b"\0"):
        if not entry:
            continue
        header, raw_path = entry.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        path = raw_path.decode("utf-8", errors="surrogateescape")
        if mode == "120000":
            symlinks.append(path)
        elif mode == "160000" or kind == "commit":
            submodules.append(path)
        elif kind == "blob" and mode in ("100644", "100755"):
            entries.append((path, oid))
    if entries:
        batch_in = "".join(oid + "\n" for _, oid in entries).encode("ascii")
        proc = subprocess.run(
            ["git", "cat-file", "--batch"],
            cwd=root,
            input=batch_in,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if proc.returncode:
            raise ValueError("git cat-file --batch failed")
        buf = proc.stdout
        pos = 0
        for path, _ in entries:
            nl = buf.index(b"\n", pos)
            meta = buf[pos:nl].decode("ascii").split()
            pos = nl + 1
            if len(meta) >= 3 and meta[1] == "blob":
                size = int(meta[2])
                data = buf[pos:pos + size]
                pos += size + 1  # trailing LF
                files[path] = data
            else:
                raise ValueError("unexpected cat-file header for " + path)
    return files, sorted(symlinks), sorted(submodules)


def _is_link(path):
    return os.path.islink(path) or (hasattr(os.path, "isjunction") and os.path.isjunction(path))


def load_dir_snapshot(folder):
    """Read regular files from a directory without following symlinks or skipping hidden files cleanly."""
    root = Path(folder).resolve()
    if not root.is_dir():
        raise ValueError("not a directory: " + str(folder))
    files = {}
    symlinks = []
    stack = [root]
    while stack:
        current = stack.pop()
        if _is_link(current):
            symlinks.append(current.relative_to(root).as_posix())
            continue
        if current.is_dir():
            with os.scandir(current) as entries:
                for entry in entries:
                    child = Path(entry.path)
                    if _is_link(child):
                        symlinks.append(child.relative_to(root).as_posix())
                    elif child.is_dir():
                        if child.name in SKIP_DIRS:
                            continue
                        stack.append(child)
                    elif child.is_file():
                        rel = child.relative_to(root).as_posix()
                        files[rel] = child.read_bytes()
    return files, sorted(symlinks), []


def decode_utf8(data):
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


# ---------------------------------------------------------------------------
# Lexical strippers (preserve exact line numbers so every citation is exact)
# ---------------------------------------------------------------------------

def strip_lean_comments_and_strings(text):
    """
    Remove Lean 4 `--` line comments, nested `/- ... -/` block comments,
    and string/char literals while preserving exact line count (`\n`).
    """
    out = []
    i = 0
    n = len(text)
    block_depth = 0
    in_line = False
    in_str = False
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_line:
            if ch == "\n":
                in_line = False
                out.append("\n")
            else:
                out.append(" ")
            i += 1
            continue
        if block_depth > 0:
            if ch == "/" and nxt == "-":
                block_depth += 1
                out.append("  ")
                i += 2
            elif ch == "-" and nxt == "/":
                block_depth -= 1
                out.append("  ")
                i += 2
            elif ch == "\n":
                out.append("\n")
                i += 1
            else:
                out.append(" ")
                i += 1
            continue
        if in_str:
            if ch == "\\" and i + 1 < n:
                if nxt == "\n":
                    out.append(" \n")
                else:
                    out.append("  ")
                i += 2
            elif ch == '"':
                in_str = False
                out.append(" ")
                i += 1
            elif ch == "\n":
                out.append("\n")
                i += 1
            else:
                out.append(" ")
                i += 1
            continue
        # Normal code state
        if ch == "-" and nxt == "-":
            in_line = True
            out.append("  ")
            i += 2
        elif ch == "/" and nxt == "-":
            block_depth = 1
            out.append("  ")
            i += 2
        elif ch == '"':
            in_str = True
            out.append(" ")
            i += 1
        elif ch == "'" and i + 2 < n:
            if nxt == "\\" and i + 3 < n:
                # Lean char escape like '\'' or '\n'
                k = i + 2
                while k < n and text[k] != "'" and text[k] != "\n":
                    k += 1
                if k < n and text[k] == "'":
                    out.append(" " * (k - i + 1))
                    i = k + 1
                    continue
            elif text[i + 2] == "'" and nxt != "\n":
                out.append("   ")
                i += 3
                continue
            out.append(ch)
            i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def strip_rust_comments_and_strings(text):
    """
    Remove Rust `//` line comments, nested `/* ... */` block comments,
    normal string literals, and raw string literals `r#*"..."#*`, preserving `\n`.
    """
    out = []
    i = 0
    n = len(text)
    block_depth = 0
    in_line = False
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_line:
            if ch == "\n":
                in_line = False
                out.append("\n")
            else:
                out.append(" ")
            i += 1
            continue
        if block_depth > 0:
            if ch == "/" and nxt == "*":
                block_depth += 1
                out.append("  ")
                i += 2
            elif ch == "*" and nxt == "/":
                block_depth -= 1
                out.append("  ")
                i += 2
            elif ch == "\n":
                out.append("\n")
                i += 1
            else:
                out.append(" ")
                i += 1
            continue
        if ch == "/" and nxt == "/":
            in_line = True
            out.append("  ")
            i += 2
            continue
        if ch == "/" and nxt == "*":
            block_depth = 1
            out.append("  ")
            i += 2
            continue
        # Raw string literal: r"..." or r#"..."# (preceded by non-identifier char)
        if ch in ("r", "b") and i + 1 < n:
            prev = text[i - 1] if i > 0 else " "
            if not (prev.isalnum() or prev == "_"):
                j = i + 1
                if ch == "b" and j < n and text[j] == "r":
                    j += 1
                if (ch == "r") or (ch == "b" and j > i + 1):
                    hashes = 0
                    while j < n and text[j] == "#":
                        hashes += 1
                        j += 1
                    if j < n and text[j] == '"':
                        end_seq = '"' + ("#" * hashes)
                        k = j + 1
                        out.append(" " * (k - i))
                        while k < n:
                            if text.startswith(end_seq, k):
                                out.append(" " * len(end_seq))
                                k += len(end_seq)
                                break
                            out.append("\n" if text[k] == "\n" else " ")
                            k += 1
                        i = k
                        continue
        if ch == "'":
            # Rust char literal (`'a'`, `'{'`, `'"'`, `'\''`, `'\x7f'`, `'\u{1F600}'`), not a lifetime `'a`
            if nxt == "\\" and i + 2 < n:
                k = i + 2
                while k < n and text[k] != "'" and text[k] != "\n" and (k - i) <= 16:
                    k += 1
                if k < n and text[k] == "'":
                    out.append(" " * (k - i + 1))
                    i = k + 1
                    continue
            elif i + 2 < n and text[i + 2] == "'" and nxt not in ("\n", "'"):
                out.append("   ")
                i += 3
                continue
            out.append(ch)
            i += 1
            continue
        if ch == '"':
            out.append(" ")
            i += 1
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    out.append(" \n" if text[i + 1] == "\n" else "  ")
                    i += 2
                elif c == '"':
                    out.append(" ")
                    i += 1
                    break
                elif c == "\n":
                    out.append("\n")
                    i += 1
                else:
                    out.append(" ")
                    i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


# ---------------------------------------------------------------------------
# Per-language static analyzers
# ---------------------------------------------------------------------------

def analyze_lean_file(path, text):
    stripped = strip_lean_comments_and_strings(text)
    lines = stripped.splitlines()
    sorries = []
    admits = []
    native_decides = []
    custom_axioms = []
    print_axioms = []
    theorems = []

    for lineno, line in enumerate(lines, 1):
        if LEAN_WORD_SORRY.search(line):
            sorries.append(path + ":" + str(lineno))
        if LEAN_WORD_ADMIT.search(line):
            admits.append(path + ":" + str(lineno))
        if LEAN_WORD_NATIVE_DECIDE.search(line):
            native_decides.append(path + ":" + str(lineno))
        m_ax = LEAN_AXIOM_DECL.match(line)
        if m_ax:
            custom_axioms.append({"where": path + ":" + str(lineno), "name": m_ax.group(1)})
        m_pa = LEAN_PRINT_AXIOMS.match(line)
        if m_pa:
            print_axioms.append({"where": path + ":" + str(lineno), "target": m_pa.group(1)})

    # Classify theorem/lemma blocks into definitional (`rfl`/`trivial`), finite `decide`, or structural.
    idx = 0
    total = len(lines)
    while idx < total:
        m_thm = LEAN_THEOREM_START.match(lines[idx])
        if not m_thm:
            idx += 1
            continue
        name = m_thm.group(1)
        start_line = idx + 1
        end = idx + 1
        while end < total:
            if lines[end].strip() and not lines[end].startswith((" ", "\t")) and LEAN_TOP_DECL.match(lines[end]):
                break
            end += 1
        block = "\n".join(lines[idx:end])
        block_norm = " ".join(block.split())
        m_trivial = re.search(r":=\s*(?:by\s+)?(rfl|trivial|decide)\s*;?$", block_norm)
        m_simp_only = re.search(r":=\s*by\s+simp\s*;?$", block_norm)
        proof_tail = block_norm.rsplit(":=", 1)[1].strip() if ":=" in block_norm else ""
        if LEAN_WORD_SORRY.search(block) or LEAN_WORD_ADMIT.search(block) or LEAN_WORD_NATIVE_DECIDE.search(block):
            kind = "incomplete"
        elif m_trivial:
            tok = m_trivial.group(1)
            kind = "finite_decide" if tok == "decide" else "definitional"
        elif m_simp_only and proof_tail == "by simp":
            kind = "definitional"
        else:
            kind = "structural"
        theorems.append({
            "where": path + ":" + str(start_line),
            "name": name,
            "kind": kind,
        })
        idx = end

    return {
        "path": path,
        "sorries": sorries,
        "admits": admits,
        "native_decides": native_decides,
        "custom_axioms": custom_axioms,
        "print_axioms": print_axioms,
        "theorems": theorems,
    }


def _find_rust_test_lines(stripped_lines):
    """Identify line numbers inside `#[cfg(test)] mod ... { ... }` blocks."""
    test_lines = set()
    i = 0
    n = len(stripped_lines)
    while i < n:
        if RUST_CFG_TEST_RE.search(stripped_lines[i]):
            test_lines.add(i + 1)
            j = i + 1
            depth = 0
            started = False
            while j < n:
                line = stripped_lines[j]
                opens = line.count("{")
                closes = line.count("}")
                if opens > 0:
                    started = True
                depth += opens - closes
                test_lines.add(j + 1)
                if started and depth <= 0:
                    break
                if not started and ";" in line and not line.lstrip().startswith("#["):
                    break
                j += 1
            i = j + 1
        else:
            i += 1
    return test_lines


def collect_rust_cfg_test_files(files):
    """Find external `.rs` files declared via `#[cfg(test)] mod <name>;` in parent modules."""
    cfg_test_files = set()
    for path, data in files.items():
        if not path.endswith(".rs"):
            continue
        text = decode_utf8(data)
        if text is None:
            continue
        stripped = strip_rust_comments_and_strings(text)
        parent_dir = path.rsplit("/", 1)[0] if "/" in path else ""
        stem = Path(path).stem
        search_dirs = []
        if stem in ("lib", "main", "mod"):
            search_dirs.append(parent_dir)
        else:
            search_dirs.append((parent_dir + "/" + stem) if parent_dir else stem)
            search_dirs.append(parent_dir)
        for m in RUST_CFG_TEST_MOD_RE.finditer(stripped):
            mod_name = m.group(1)
            for d in search_dirs:
                prefix = (d + "/") if d else ""
                for cand in (prefix + mod_name + ".rs", prefix + mod_name + "/mod.rs"):
                    if cand in files:
                        cfg_test_files.add(cand)
    return cfg_test_files


def analyze_rust_file(path, text, cfg_test_files=None):
    stripped = strip_rust_comments_and_strings(text)
    lines = stripped.splitlines()
    is_test_path = (
        bool(TEST_LIKE_PATH_RE.search(path))
        or (cfg_test_files is not None and path in cfg_test_files)
    )
    test_lines = _find_rust_test_lines(lines)
    ignores = []
    unsafes = []
    panics = []
    unwraps = []
    clocks = []
    fuzz_targets = []
    boundary_hits = []

    for lineno, line in enumerate(lines, 1):
        if RUST_IGNORE_RE.search(line):
            ignores.append(path + ":" + str(lineno))
        if RUST_FUZZ_MACRO_RE.search(line):
            fuzz_targets.append(path + ":" + str(lineno))
        in_test = is_test_path or (lineno in test_lines)
        if not in_test:
            if RUST_UNSAFE_RE.search(line):
                unsafes.append(path + ":" + str(lineno))
            if RUST_PANIC_RE.search(line):
                panics.append(path + ":" + str(lineno))
            if RUST_UNWRAP_RE.search(line):
                unwraps.append(path + ":" + str(lineno))
            if RUST_CLOCK_RE.search(line):
                clocks.append(path + ":" + str(lineno))

    if is_test_path:
        raw_lines = text.splitlines()
        for lineno, line in enumerate(raw_lines, 1):
            if BOUNDARY_SSH_RE.search(line) or BOUNDARY_GIT_RE.search(line):
                boundary_hits.append(path + ":" + str(lineno))
                break

    return {
        "path": path,
        "ignores": ignores,
        "unsafes": unsafes,
        "panics": panics,
        "unwraps": unwraps,
        "clocks": clocks,
        "fuzz_targets": fuzz_targets,
        "boundary_hits": boundary_hits,
    }


def analyze_python_file(path, data):
    skips = []
    fuzz_hits = []
    boundary_hits = []
    planted_fn = False
    parse_error = False
    try:
        tree = ast.parse(data, filename=path)
    except (SyntaxError, ValueError, UnicodeError):
        return {
            "path": path,
            "parse_error": True,
            "skips": [],
            "fuzz_hits": [],
            "boundary_hits": [],
            "planted_fn": False,
        }

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if "planted" in node.name.lower():
                planted_fn = True
            for dec in node.decorator_list:
                d_str = ast.dump(dec)
                if any(tok in d_str for tok in ("'skip'", "'skipIf'", "'skipUnless'", "'xfail'")):
                    skips.append(path + ":" + str(getattr(dec, "lineno", node.lineno)))
        elif isinstance(node, ast.Call):
            fn = node.func
            name = ""
            if isinstance(fn, ast.Attribute):
                name = fn.attr
            elif isinstance(fn, ast.Name):
                name = fn.id
            if name in ("skipTest", "skip", "xfail"):
                skips.append(path + ":" + str(node.lineno))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in ("atheris", "hypothesis"):
                    fuzz_hits.append(path + ":" + str(node.lineno))
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.module.split(".")[0] in ("atheris", "hypothesis"):
                fuzz_hits.append(path + ":" + str(node.lineno))

    if TEST_LIKE_PATH_RE.search(path):
        text = decode_utf8(data)
        if text is not None:
            for lineno, line in enumerate(text.splitlines(), 1):
                if BOUNDARY_SSH_RE.search(line) or BOUNDARY_GIT_RE.search(line):
                    boundary_hits.append(path + ":" + str(lineno))
                    break

    return {
        "path": path,
        "parse_error": parse_error,
        "skips": sorted(set(skips)),
        "fuzz_hits": sorted(set(fuzz_hits)),
        "boundary_hits": boundary_hits,
        "planted_fn": planted_fn,
    }


def analyze_cargo_toml(path, text):
    lints = {}
    for key in (
        "unsafe_code", "unwrap_used", "expect_used", "panic",
        "indexing_slicing", "string_slice", "overflow-checks",
    ):
        m = re.search(r"(?m)^\s*" + re.escape(key) + r"\s*=\s*([^\s#]+)", text)
        if m:
            lints[key] = m.group(1).strip('"\'')
    return {"path": path, "lints": lints}


def analyze_workflow(path, text):
    unpinned = []
    pinned = []
    for lineno, line in enumerate(text.splitlines(), 1):
        m = GH_ACTION_USES_RE.match(line)
        if not m:
            continue
        target = m.group(1).strip('"\'')
        if target.startswith("./"):
            continue
        if GH_SHA_PIN_RE.search(target):
            pinned.append(path + ":" + str(lineno) + ": " + target)
        else:
            unpinned.append(path + ":" + str(lineno) + ": " + target)
    return {"path": path, "pinned": pinned, "unpinned": unpinned}


def analyze_pending_file(path, text):
    entries = []
    for lineno, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s and not s.startswith("#"):
            entries.append(path + ":" + str(lineno) + ": " + s)
    return {"path": path, "count": len(entries), "entries": entries}


# ---------------------------------------------------------------------------
# Whole-snapshot aggregation
# ---------------------------------------------------------------------------

def scan_snapshot(files, symlinks, submodules):
    report = {
        "scanner_version": SCANNER_VERSION,
        "file_count": len(files),
        "symlinks": symlinks,
        "submodules": submodules,
        "unreadable_utf8": [],
        "languages": {},
        "pillar1": {
            "contract_files": [],
            "prose_specs": [],
            "vector_files_count": 0,
            "vector_dirs": [],
            "planted_fault_candidates": [],
            "pin_files": [],
            "unpinned_workflows": [],
            "pinned_workflows": [],
        },
        "pillar2": {
            "toolchains": [],
            "lakefiles": [],
            "lean_files": 0,
            "theorems_structural": 0,
            "theorems_definitional": 0,
            "theorems_finite_decide": 0,
            "theorems_incomplete": 0,
            "rfl_only_files": [],
            "sorries": [],
            "admits": [],
            "native_decides": [],
            "custom_axioms": [],
            "print_axioms_count": 0,
            "print_axioms_files": [],
            "lean_executables": [],
            "uses_mathlib": False,
        },
        "pillar3": {
            "pending_files": [],
            "rust_ignores": [],
            "python_skips": [],
            "rust_lints": [],
            "rust_unsafes_non_test": [],
            "rust_panics_non_test": [],
            "rust_unwraps_non_test": [],
            "rust_clocks_non_test": [],
            "differential_candidates": [],
            "has_deny_toml": False,
            "python_parse_errors": [],
        },
        "pillar4": {
            "fuzz_files": [],
            "fuzz_targets": [],
            "boundary_test_files": [],
        },
        "hashes": {},
    }

    lang_counts = {}
    vector_dirs = set()
    rust_cfg_test_files = collect_rust_cfg_test_files(files)

    for path in sorted(files):
        data = files[path]
        ext = Path(path).suffix.lower()
        if ext in (".lean", ".rs", ".py", ".go", ".ts", ".js", ".c", ".cpp", ".sh"):
            lang_counts[ext] = lang_counts.get(ext, 0) + 1

        if VECTOR_DIR_RE.search(path):
            report["pillar1"]["vector_files_count"] += 1
            parts = path.split("/")
            for idx, part in enumerate(parts):
                if part.lower() in ("cases", "vectors", "conformance", "golden", "hail-tests", "fixtures"):
                    vector_dirs.add("/".join(parts[:idx + 1]))
                    break

        if CONTRACT_TOML_RE.search(path):
            report["pillar1"]["contract_files"].append(path)
            report["hashes"][path] = sha256_hex(data)
        elif PROSE_SPEC_RE.search(path):
            report["pillar1"]["prose_specs"].append(path)
            report["hashes"][path] = sha256_hex(data)

        if PLANTED_RE.search(path):
            report["pillar1"]["planted_fault_candidates"].append(path)
            report["hashes"][path] = sha256_hex(data)

        if PIN_FILE_RE.search(path):
            report["pillar1"]["pin_files"].append(path)
            report["hashes"][path] = sha256_hex(data)

        if DIFF_RUNNER_RE.search(path) and ext in (".py", ".rs", ".lean", ".sh"):
            report["pillar3"]["differential_candidates"].append(path)

        if FUZZ_PATH_RE.search(path):
            report["pillar4"]["fuzz_files"].append(path)

        if path == "deny.toml" or path.endswith("/deny.toml"):
            report["pillar3"]["has_deny_toml"] = True
            report["hashes"][path] = sha256_hex(data)

        # Decode text only for files we analyze structurally
        needs_text = (
            ext in (".lean", ".rs", ".go")
            or PENDING_NAME_RE.search(path)
            or WORKFLOW_RE.match(path)
            or LEAN_TOOLCHAIN_RE.search(path)
            or LAKEFILE_RE.search(path)
            or path == "Cargo.toml"
            or path.endswith("/Cargo.toml")
        )
        text = None
        if needs_text:
            text = decode_utf8(data)
            if text is None:
                report["unreadable_utf8"].append(path)
                continue

        if PENDING_NAME_RE.search(path):
            pf = analyze_pending_file(path, text)
            if pf["count"] > 0:
                report["pillar3"]["pending_files"].append(pf)
            report["hashes"][path] = sha256_hex(data)

        if WORKFLOW_RE.match(path):
            wf = analyze_workflow(path, text)
            report["pillar1"]["unpinned_workflows"].extend(wf["unpinned"])
            report["pillar1"]["pinned_workflows"].extend(wf["pinned"])
            report["hashes"][path] = sha256_hex(data)

        if LEAN_TOOLCHAIN_RE.search(path):
            val = text.strip()
            floating = bool(LEAN_FLOATING_RE.search(val)) or not val
            report["pillar2"]["toolchains"].append({
                "path": path,
                "value": val,
                "pinned": not floating,
            })
            report["hashes"][path] = sha256_hex(data)

        if LAKEFILE_RE.search(path):
            report["pillar2"]["lakefiles"].append(path)
            report["hashes"][path] = sha256_hex(data)
            if "mathlib" in text.lower():
                report["pillar2"]["uses_mathlib"] = True
            for m in re.finditer(r"(?m)^\s*\[\[lean_exe\]\]|^\s*lean_exe\s+", text):
                ln = text.count("\n", 0, m.start()) + 1
                report["pillar2"]["lean_executables"].append(path + ":" + str(ln))

        if path == "Cargo.toml" or path.endswith("/Cargo.toml"):
            cl = analyze_cargo_toml(path, text)
            if cl["lints"]:
                report["pillar3"]["rust_lints"].append(cl)
            report["hashes"][path] = sha256_hex(data)

        if ext == ".lean":
            report["pillar2"]["lean_files"] += 1
            report["hashes"][path] = sha256_hex(data)
            lf = analyze_lean_file(path, text)
            report["pillar2"]["sorries"].extend(lf["sorries"])
            report["pillar2"]["admits"].extend(lf["admits"])
            report["pillar2"]["native_decides"].extend(lf["native_decides"])
            report["pillar2"]["custom_axioms"].extend(lf["custom_axioms"])
            if lf["print_axioms"]:
                report["pillar2"]["print_axioms_count"] += len(lf["print_axioms"])
                report["pillar2"]["print_axioms_files"].append(path)
            s_cnt = sum(1 for t in lf["theorems"] if t["kind"] == "structural")
            d_cnt = sum(1 for t in lf["theorems"] if t["kind"] == "definitional")
            f_cnt = sum(1 for t in lf["theorems"] if t["kind"] == "finite_decide")
            i_cnt = sum(1 for t in lf["theorems"] if t["kind"] == "incomplete")
            report["pillar2"]["theorems_structural"] += s_cnt
            report["pillar2"]["theorems_definitional"] += d_cnt
            report["pillar2"]["theorems_finite_decide"] += f_cnt
            report["pillar2"]["theorems_incomplete"] += i_cnt
            if (d_cnt + f_cnt) > 0 and s_cnt == 0 and i_cnt == 0:
                report["pillar2"]["rfl_only_files"].append({
                    "path": path,
                    "definitional": d_cnt,
                    "finite_decide": f_cnt,
                })

        elif ext == ".rs":
            rf = analyze_rust_file(path, text, rust_cfg_test_files)
            report["pillar3"]["rust_ignores"].extend(rf["ignores"])
            report["pillar3"]["rust_unsafes_non_test"].extend(rf["unsafes"])
            report["pillar3"]["rust_panics_non_test"].extend(rf["panics"])
            report["pillar3"]["rust_unwraps_non_test"].extend(rf["unwraps"])
            report["pillar3"]["rust_clocks_non_test"].extend(rf["clocks"])
            report["pillar4"]["fuzz_targets"].extend(rf["fuzz_targets"])
            report["pillar4"]["boundary_test_files"].extend(rf["boundary_hits"])

        elif ext in (".py", ".pyw"):
            pf = analyze_python_file(path, data)
            if pf["parse_error"]:
                report["pillar3"]["python_parse_errors"].append(path)
            if pf["planted_fn"] and path not in report["pillar1"]["planted_fault_candidates"]:
                report["pillar1"]["planted_fault_candidates"].append(path)
                report["hashes"][path] = sha256_hex(data)
            report["pillar3"]["python_skips"].extend(pf["skips"])
            report["pillar4"]["fuzz_targets"].extend(pf["fuzz_hits"])
            report["pillar4"]["boundary_test_files"].extend(pf["boundary_hits"])

        elif ext == ".go":
            for lineno, line in enumerate(text.splitlines(), 1):
                if GO_FUZZ_RE.match(line):
                    report["pillar4"]["fuzz_targets"].append(path + ":" + str(lineno))

    report["languages"] = dict(sorted(lang_counts.items()))
    report["pillar1"]["vector_dirs"] = sorted(vector_dirs)
    return report


def format_text(target_label, report):
    lines = []
    lines.append("scan_pillars " + report["scanner_version"] + " target=" + target_label)
    lines.append("files=" + str(report["file_count"])
                 + " symlinks=" + str(len(report["symlinks"]))
                 + " submodules=" + str(len(report["submodules"])))
    if report["languages"]:
        langs = ", ".join(k + ":" + str(v) for k, v in report["languages"].items())
        lines.append("languages: " + langs)
    if report["symlinks"]:
        lines.append("symlinks_unfollowed: " + ", ".join(report["symlinks"]))
    if report["submodules"]:
        lines.append("submodules_untraversed: " + ", ".join(report["submodules"]))
    if report["unreadable_utf8"]:
        lines.append("unreadable_utf8: " + ", ".join(report["unreadable_utf8"]))

    p1 = report["pillar1"]
    lines.append("\n[pillar 1: contract & vectors]")
    lines.append("  contract_files: " + str(len(p1["contract_files"]))
                 + (" (" + ", ".join(p1["contract_files"][:12]) + ")" if p1["contract_files"] else ""))
    lines.append("  prose_specs: " + str(len(p1["prose_specs"]))
                 + (" (" + ", ".join(p1["prose_specs"][:12]) + ")" if p1["prose_specs"] else ""))
    lines.append("  vector_files: " + str(p1["vector_files_count"])
                 + (" dirs=" + ", ".join(p1["vector_dirs"][:10]) if p1["vector_dirs"] else ""))
    lines.append("  planted_fault_candidates: " + str(len(p1["planted_fault_candidates"]))
                 + (" (" + ", ".join(p1["planted_fault_candidates"][:10]) + ")" if p1["planted_fault_candidates"] else ""))
    lines.append("  pin_files: " + str(len(p1["pin_files"]))
                 + (" (" + ", ".join(p1["pin_files"][:10]) + ")" if p1["pin_files"] else ""))
    lines.append("  workflow_actions: pinned=" + str(len(p1["pinned_workflows"]))
                 + " unpinned=" + str(len(p1["unpinned_workflows"])))
    for item in p1["unpinned_workflows"]:
        lines.append("    CHEAT unpinned_action " + item)

    p2 = report["pillar2"]
    lines.append("\n[pillar 2: formal proofs & model oracle]")
    lines.append("  lean_files: " + str(p2["lean_files"])
                 + " mathlib=" + ("yes" if p2["uses_mathlib"] else "no"))
    for tc in p2["toolchains"]:
        tag = "pinned" if tc["pinned"] else "CHEAT floating_toolchain"
        lines.append("  toolchain: " + tc["path"] + " = " + tc["value"] + " (" + tag + ")")
    lines.append("  theorems: structural=" + str(p2["theorems_structural"])
                 + " definitional_rfl=" + str(p2["theorems_definitional"])
                 + " finite_decide=" + str(p2["theorems_finite_decide"])
                 + " incomplete=" + str(p2["theorems_incomplete"]))
    lines.append("  print_axioms: " + str(p2["print_axioms_count"])
                 + (" in " + ", ".join(p2["print_axioms_files"]) if p2["print_axioms_files"] else ""))
    lines.append("  lean_executables: " + str(len(p2["lean_executables"]))
                 + (" (" + ", ".join(p2["lean_executables"]) + ")" if p2["lean_executables"] else ""))
    for hit in p2["sorries"]:
        lines.append("    CHEAT lean_sorry " + hit)
    for hit in p2["admits"]:
        lines.append("    CHEAT lean_admit " + hit)
    for hit in p2["native_decides"]:
        lines.append("    CHEAT lean_native_decide " + hit)
    for ax in p2["custom_axioms"]:
        lines.append("    CHEAT lean_custom_axiom " + ax["where"] + " " + ax["name"])
    for rf in p2["rfl_only_files"]:
        lines.append("    CHEAT lean_rfl_only_file " + rf["path"]
                     + " (definitional=" + str(rf["definitional"])
                     + " finite_decide=" + str(rf["finite_decide"]) + ")")

    p3 = report["pillar3"]
    lines.append("\n[pillar 3: parity & core purity]")
    lines.append("  deny_toml: " + ("yes" if p3["has_deny_toml"] else "no"))
    lines.append("  differential_candidates: " + str(len(p3["differential_candidates"]))
                 + (" (" + ", ".join(p3["differential_candidates"][:10]) + ")" if p3["differential_candidates"] else ""))
    for cl in p3["rust_lints"]:
        summary = ", ".join(k + "=" + v for k, v in sorted(cl["lints"].items()))
        lines.append("  rust_lints " + cl["path"] + ": " + summary)
    for pf in p3["pending_files"]:
        lines.append("    CHEAT pending_file " + pf["path"] + " (" + str(pf["count"]) + " entries)")
    for hit in p3["rust_ignores"]:
        lines.append("    CHEAT rust_ignore " + hit)
    for hit in p3["python_skips"]:
        lines.append("    CHEAT python_skip " + hit)
    lines.append("  rust_non_test: unsafe=" + str(len(p3["rust_unsafes_non_test"]))
                 + " panic=" + str(len(p3["rust_panics_non_test"]))
                 + " unwrap_or_expect=" + str(len(p3["rust_unwraps_non_test"]))
                 + " clock=" + str(len(p3["rust_clocks_non_test"])))
    for label, hits in (
        ("rust_unsafe", p3["rust_unsafes_non_test"]),
        ("rust_panic", p3["rust_panics_non_test"]),
        ("rust_unwrap_or_expect", p3["rust_unwraps_non_test"]),
        ("rust_clock", p3["rust_clocks_non_test"]),
    ):
        for hit in hits[:10]:
            lines.append("    " + label + " " + hit)
    if p3["python_parse_errors"]:
        lines.append("  python_parse_errors: " + ", ".join(p3["python_parse_errors"]))

    p4 = report["pillar4"]
    lines.append("\n[pillar 4: hostile-world & boundaries]")
    lines.append("  fuzz_files: " + str(len(p4["fuzz_files"]))
                 + (" (" + ", ".join(p4["fuzz_files"][:10]) + ")" if p4["fuzz_files"] else ""))
    lines.append("  fuzz_targets: " + str(len(p4["fuzz_targets"]))
                 + (" (" + ", ".join(p4["fuzz_targets"][:10]) + ")" if p4["fuzz_targets"] else ""))
    lines.append("  boundary_test_files: " + str(len(p4["boundary_test_files"]))
                 + (" (" + ", ".join(p4["boundary_test_files"][:10]) + ")" if p4["boundary_test_files"] else ""))

    lines.append("\n[hashes]")
    for path, digest in sorted(report["hashes"].items()):
        lines.append("  " + digest + "  " + path)
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Read-only static proof and verification scanner across the four pillars."
    )
    parser.add_argument(
        "rev",
        nargs="?",
        default="HEAD",
        help="git commit revision to scan (default: HEAD); ignored when --path is given",
    )
    parser.add_argument(
        "--path",
        default=None,
        help="scan a directory on disk instead of a git revision (never follows symlinks)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="emit machine-readable JSON",
    )
    args = parser.parse_args(argv)
    try:
        if args.path is not None:
            files, symlinks, submodules = load_dir_snapshot(args.path)
            target_label = "path:" + Path(args.path).name
        else:
            root = Path(git(None, "rev-parse", "--show-toplevel").decode("utf-8", errors="surrogateescape").strip())
            rev = revision(root, args.rev)
            files, symlinks, submodules = load_git_snapshot(root, rev)
            target_label = "git:" + rev
        report = scan_snapshot(files, symlinks, submodules)
        if args.json:
            print(json.dumps(report, indent=2, sort_keys=True))
        else:
            print(format_text(target_label, report))
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print("scan_pillars error: " + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
