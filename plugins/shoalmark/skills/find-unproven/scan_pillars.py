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
try:
    import tomllib
except ImportError:  # pragma: no cover - Python < 3.11 fallback
    tomllib = None


SCANNER_VERSION = "1.1.0"
COMPANION_ROLES = ("spec", "vectors", "proofs", "reference", "impl", "companion")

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
    r"(?:^|/)(?:spec|specs|rfcs?)/[^/]+\.md$|"
    r"(?:^|/)(?:spec|rfc|protocol|draft|rules?|contract|policy)[^/]*\.md$",
    re.IGNORECASE,
)
CONTRACT_TOML_RE = re.compile(
    r"(?:^|/)(?:spec|specs|contract|contracts|schema|schemas)/[^/]+\.toml$|"
    r"(?:^|/)(?:contract|envelope|vocabulary|rules[^/]*|schema)\.toml$",
    re.IGNORECASE,
)
VECTOR_DIR_RE = re.compile(
    r"(?:^|/)(?:cases|vectors|conformance|golden|hail-tests|hail-vectors|fixtures)/",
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
PIN_FILE_RE = re.compile(
    r"(?:^|/)(?:CONTRACT\.toml|PINS\.toml|SHA256SUMS[^/]*|.*manifest.*\.txt)$"
)
HEX_PIN_RE = re.compile(r"(?<![0-9a-fA-F])([0-9a-f]{64}|[0-9a-f]{40})(?![0-9a-fA-F])")
CASE_FILE_RE = re.compile(r"(?:^|/)([^/]+)/(?:expect|case)\.(?:toml|json)$", re.IGNORECASE)
CODE_SEARCH_EXTS = {".rs", ".py", ".pyw", ".go", ".ts", ".js", ".c", ".h", ".cpp", ".lean", ".sh"}
LEAN_TOOLCHAIN_RE = re.compile(r"(?:^|/)lean-toolchain$")
LEAN_FLOATING_RE = re.compile(r"(?:^|:)(?:stable|nightly|latest|main|master)$", re.IGNORECASE)
LAKEFILE_RE = re.compile(r"(?:^|/)lakefile\.(?:toml|lean)$")

LEAN_WORD_SORRY = re.compile(r"\b(?:sorry|sorryAx)\b")
LEAN_WORD_ADMIT = re.compile(r"\badmit\b")
LEAN_WORD_NATIVE_DECIDE = re.compile(r"\bnative_decide\b")
LEAN_IMPLEMENTED_BY_RE = re.compile(r"@\[[^\]]*\bimplemented_by\b[^\]]*\]")
LEAN_UNSAFE_RE = re.compile(
    r"(?:^|\s)unsafe\s+(?:def|axiom|opaque|theorem|lemma|structure|inductive|class|instance|partial)\b"
)
LEAN_PARTIAL_RE = re.compile(r"(?:^|\s)partial\s+def\b")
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
    r"(?:theorem|lemma|example|def|abbrev|structure|inductive|class|instance|axiom|opaque|mutual|"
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
RUST_TEST_DIR_RE = re.compile(
    r"(?:^|/)(?:tests?|fuzz|interop|drills?|e2e|benches|\.github/workflows)(?:/|$)",
    re.IGNORECASE,
)
RUST_SRC_DIR_RE = re.compile(r"(?:^|/)src/")
RUST_UNSAFE_RE = re.compile(r"\bunsafe\s*(?:\{|fn\b|impl\b|trait\b)")
RUST_PANIC_RE = re.compile(r"\b(?:todo|unimplemented|panic|unreachable)!\s*\(")
RUST_UNWRAP_RE = re.compile(r"\.(?:unwrap|expect)\s*\(")
RUST_CLOCK_RE = re.compile(r"\b(?:SystemTime::now|Instant::now|Utc::now|Local::now|Timestamp::now)\b")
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

def strip_comments_keep_strings(path, text):
    """Strip comments while preserving string literals and exact line numbers (for symbol search)."""
    ext = Path(path).suffix.lower()
    if ext in (".rs", ".go", ".ts", ".js", ".c", ".h", ".cpp"):
        out = []
        i, n = 0, len(text)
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
                if ch == "/" and nxt == "*" and ext == ".rs":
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
            if ext == ".rs" and ch in ("r", "b") and i + 1 < n:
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
                            out.append(text[i:k])
                            while k < n:
                                if text.startswith(end_seq, k):
                                    out.append(end_seq)
                                    k += len(end_seq)
                                    break
                                out.append(text[k])
                                k += 1
                            i = k
                            continue
            if ch == '"':
                out.append(ch)
                i += 1
                while i < n:
                    c = text[i]
                    if c == "\\" and i + 1 < n:
                        out.append(text[i:i + 2])
                        i += 2
                    elif c == '"':
                        out.append(c)
                        i += 1
                        break
                    else:
                        out.append(c)
                        i += 1
                continue
            out.append(ch)
            i += 1
        return "".join(out)

    if ext in (".py", ".pyw", ".sh"):
        out = []
        i, n = 0, len(text)
        quote = None
        in_line = False
        while i < n:
            ch = text[i]
            if in_line:
                if ch == "\n":
                    in_line = False
                    out.append("\n")
                else:
                    out.append(" ")
                i += 1
                continue
            if quote is not None:
                if ch == "\\" and i + 1 < n and quote != "'":
                    out.append(text[i:i + 2])
                    i += 2
                elif text.startswith(quote, i):
                    out.append(quote)
                    i += len(quote)
                    quote = None
                else:
                    out.append(ch)
                    i += 1
                continue
            if ext in (".py", ".pyw") and text[i:i + 3] in ('"""', "'''"):
                quote = text[i:i + 3]
                out.append(quote)
                i += 3
                continue
            if ch in ('"', "'"):
                quote = ch
                out.append(ch)
                i += 1
                continue
            if ch == "#":
                in_line = True
                out.append(" ")
                i += 1
                continue
            out.append(ch)
            i += 1
        return "".join(out)

    if ext == ".lean":
        out = []
        i, n = 0, len(text)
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
                    out.append(text[i:i + 2])
                    i += 2
                elif ch == '"':
                    in_str = False
                    out.append(ch)
                    i += 1
                else:
                    out.append(ch)
                    i += 1
                continue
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
                out.append(ch)
                i += 1
            else:
                out.append(ch)
                i += 1
        return "".join(out)

    return text


def analyze_lean_file(path, text):
    stripped = strip_lean_comments_and_strings(text)
    lines = stripped.splitlines()
    sorries = []
    admits = []
    native_decides = []
    custom_axioms = []
    implemented_bys = []
    unsafes = []
    partials = []
    print_axioms = []
    theorems = []

    for lineno, line in enumerate(lines, 1):
        if LEAN_WORD_SORRY.search(line):
            sorries.append(path + ":" + str(lineno))
        if LEAN_WORD_ADMIT.search(line):
            admits.append(path + ":" + str(lineno))
        if LEAN_WORD_NATIVE_DECIDE.search(line):
            native_decides.append(path + ":" + str(lineno))
        if LEAN_IMPLEMENTED_BY_RE.search(line):
            implemented_bys.append(path + ":" + str(lineno))
        if LEAN_UNSAFE_RE.search(line):
            unsafes.append(path + ":" + str(lineno))
        if LEAN_PARTIAL_RE.search(line):
            partials.append(path + ":" + str(lineno))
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
        if (
            LEAN_WORD_SORRY.search(block)
            or LEAN_WORD_ADMIT.search(block)
            or LEAN_WORD_NATIVE_DECIDE.search(block)
            or LEAN_UNSAFE_RE.search(block)
        ):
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
        "implemented_bys": implemented_bys,
        "unsafes": unsafes,
        "partials": partials,
        "print_axioms": print_axioms,
        "theorems": theorems,
    }


def _find_rust_test_lines(stripped_lines):
    """Identify line numbers inside `#[cfg(test)]` / `#[test]` items (single-line or multi-line)."""
    test_lines = set()
    i = 0
    n = len(stripped_lines)
    while i < n:
        m = RUST_CFG_TEST_RE.search(stripped_lines[i])
        if m:
            test_lines.add(i + 1)
            j = i
            depth = 0
            started = False
            while j < n:
                seg = stripped_lines[j][m.end():] if j == i else stripped_lines[j]
                opens = seg.count("{")
                closes = seg.count("}")
                if opens > 0:
                    started = True
                depth += opens - closes
                test_lines.add(j + 1)
                if started and depth <= 0:
                    break
                if not started and ";" in seg and not seg.lstrip().startswith("#["):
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
    in_src = bool(RUST_SRC_DIR_RE.search(path))
    is_test_path = (
        bool(RUST_TEST_DIR_RE.search(path))
        or (cfg_test_files is not None and path in cfg_test_files)
        or (not in_src and bool(TEST_LIKE_PATH_RE.search(path)))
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
            "implemented_bys": [],
            "unsafes": [],
            "partials": [],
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

        if VECTOR_DIR_RE.search(path) and not PENDING_NAME_RE.search(path):
            report["pillar1"]["vector_files_count"] += 1
            parts = path.split("/")
            for idx, part in enumerate(parts):
                if part.lower() in ("cases", "vectors", "conformance", "golden", "hail-tests", "hail-vectors", "fixtures"):
                    vector_dirs.add("/".join(parts[:idx + 1]))
                    break

        if CONTRACT_TOML_RE.search(path) and not PIN_FILE_RE.search(path):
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
            report["pillar2"]["implemented_bys"].extend(lf["implemented_bys"])
            report["pillar2"]["unsafes"].extend(lf["unsafes"])
            report["pillar2"]["partials"].extend(lf["partials"])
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


# ---------------------------------------------------------------------------
# Multi-repo companion loading and cross-repo verification checks
# ---------------------------------------------------------------------------

def parse_companion_arg(spec):
    role, sep, raw_target = spec.partition("=")
    role = role.strip()
    raw_target = raw_target.strip()
    if not sep or not role or not raw_target:
        raise ValueError("companion must be ROLE=PATH (got: " + spec + ")")
    if role not in COMPANION_ROLES:
        raise ValueError(
            "unknown companion role '" + role + "' (expected one of: " + ", ".join(COMPANION_ROLES) + ")"
        )
    rev = None
    path_str = raw_target
    if not Path(raw_target).exists() and "@" in raw_target:
        candidate_path, _, candidate_rev = raw_target.rpartition("@")
        if candidate_path and candidate_rev:
            path_str = candidate_path
            rev = candidate_rev
    return role, path_str, rev


def load_companion(spec):
    role, path_str, explicit_rev = parse_companion_arg(spec)
    target_path = Path(path_str)
    if not target_path.exists() or not target_path.is_dir():
        raise ValueError("companion path is not an existing directory: " + path_str)
    resolved = target_path.resolve()

    git_root = None
    try:
        top = git(resolved, "rev-parse", "--show-toplevel").decode("utf-8", errors="surrogateescape").strip()
        if top:
            git_root = Path(top).resolve()
    except ValueError:
        git_root = None

    use_git = False
    if explicit_rev is not None:
        if git_root is None:
            raise ValueError("companion revision '@" + explicit_rev + "' requires a git repository: " + path_str)
        use_git = True
    elif git_root is not None and git_root == resolved:
        use_git = True

    if use_git:
        commit = revision(git_root, explicit_rev or "HEAD")
        files, symlinks, submodules = load_git_snapshot(git_root, commit)
        dirty = bool(git(git_root, "status", "--porcelain", "--untracked-files=all").strip())
        target_label = "git:" + commit
        kind = "git"
    else:
        commit = None
        files, symlinks, submodules = load_dir_snapshot(resolved)
        dirty = False
        target_label = "path:" + resolved.name
        kind = "path"

    comp_report = scan_snapshot(files, symlinks, submodules)
    return {
        "role": role,
        "kind": kind,
        "target": target_label,
        "commit": commit,
        "resolved_path": str(resolved),
        "dirty": dirty,
        "files": files,
        "report": comp_report,
    }


def _collect_cheats(comp_key, comp_report):
    cheats = []
    p1 = comp_report["pillar1"]
    p2 = comp_report["pillar2"]
    p3 = comp_report["pillar3"]
    for item in p1["unpinned_workflows"]:
        cheats.append({"companion": comp_key, "kind": "unpinned_action", "where": item})
    for tc in p2["toolchains"]:
        if not tc["pinned"]:
            cheats.append({"companion": comp_key, "kind": "floating_toolchain", "where": tc["path"] + " = " + tc["value"]})
    for hit in p2["sorries"]:
        cheats.append({"companion": comp_key, "kind": "lean_sorry", "where": hit})
    for hit in p2["admits"]:
        cheats.append({"companion": comp_key, "kind": "lean_admit", "where": hit})
    for hit in p2["native_decides"]:
        cheats.append({"companion": comp_key, "kind": "lean_native_decide", "where": hit})
    for ax in p2["custom_axioms"]:
        cheats.append({"companion": comp_key, "kind": "lean_custom_axiom", "where": ax["where"] + " " + ax["name"]})
    for rf in p2["rfl_only_files"]:
        cheats.append({"companion": comp_key, "kind": "lean_rfl_only_file", "where": rf["path"]})
    for hit in p2["implemented_bys"]:
        cheats.append({"companion": comp_key, "kind": "lean_implemented_by", "where": hit})
    for hit in p2["unsafes"]:
        cheats.append({"companion": comp_key, "kind": "lean_unsafe", "where": hit})
    for pf in p3["pending_files"]:
        cheats.append({"companion": comp_key, "kind": "pending_file", "where": pf["path"] + " (" + str(pf["count"]) + ")"})
    for hit in p3["rust_ignores"]:
        cheats.append({"companion": comp_key, "kind": "rust_ignore", "where": hit})
    for hit in p3["python_skips"]:
        cheats.append({"companion": comp_key, "kind": "python_skip", "where": hit})
    return cheats


def _find_symbols_in_files(files, symbols, only_paths=None):
    """Find first exact-identifier match (path:lineno) for each symbol across selected text files."""
    if not symbols:
        return {}
    ordered = sorted(symbols, key=lambda s: (-len(s), s))
    pattern = re.compile(
        r"(?<![A-Za-z0-9_-])(?:" + "|".join(re.escape(s) for s in ordered) + r")(?![A-Za-z0-9_-])"
    )
    remaining = set(symbols)
    found = {}
    for path in sorted(files):
        if not remaining:
            break
        if only_paths is not None and not only_paths(path):
            continue
        text = decode_utf8(files[path])
        if text is None:
            continue
        searchable = strip_comments_keep_strings(path, text)
        for lineno, line in enumerate(searchable.splitlines(), 1):
            if not remaining:
                break
            for match in pattern.finditer(line):
                sym = match.group(0)
                if sym in remaining:
                    found[sym] = path + ":" + str(lineno)
                    remaining.remove(sym)
    return found


TOML_CONTRACT_SECTION_RE = re.compile(
    r'^\s*\[(code|codes|rule|rules|define)\.(?:"([^"]+)"|\'([^\']+)\'|([A-Za-z0-9_-]+))\]\s*(?:#.*)?$'
)


def _extract_contract_symbols_regex(text):
    codes, rules, defines = set(), set(), set()
    in_triple = None
    for line in text.splitlines():
        if in_triple is not None:
            idx = line.find(in_triple)
            if idx != -1:
                in_triple = None
            continue
        # Track start of multiline triple-quoted TOML strings
        stripped_comment = line.split("#", 1)[0]
        for delim in ('"""', "'''"):
            if stripped_comment.count(delim) % 2 == 1:
                in_triple = delim
                break
        m = TOML_CONTRACT_SECTION_RE.match(line)
        if not m:
            continue
        section = m.group(1)
        ident = m.group(2) or m.group(3) or m.group(4)
        if section in ("code", "codes"):
            codes.add(ident)
        elif section in ("rule", "rules"):
            rules.add(ident)
        elif section == "define":
            defines.add(ident)
    return codes, rules, defines


def _extract_contract_symbols(comp_key, comp):
    sources = []
    codes = set()
    rules = set()
    defines = set()
    parse_errors = []
    for path in comp["report"]["pillar1"]["contract_files"]:
        if not path.endswith(".toml"):
            continue
        text = decode_utf8(comp["files"][path])
        if text is None:
            parse_errors.append(comp_key + ":" + path)
            continue
        if tomllib is not None:
            try:
                doc = tomllib.loads(text)
            except Exception:
                parse_errors.append(comp_key + ":" + path)
                continue
            sources.append(comp_key + ":" + path)
            for tbl_name in ("code", "codes"):
                tbl = doc.get(tbl_name)
                if isinstance(tbl, dict):
                    codes.update(str(k) for k in tbl)
            for tbl_name in ("rule", "rules"):
                tbl = doc.get(tbl_name)
                if isinstance(tbl, dict):
                    rules.update(str(k) for k in tbl)
            tbl = doc.get("define")
            if isinstance(tbl, dict):
                defines.update(str(k) for k in tbl)
        else:
            sources.append(comp_key + ":" + path)
            c_set, r_set, d_set = _extract_contract_symbols_regex(text)
            codes |= c_set
            rules |= r_set
            defines |= d_set
    return sources, codes, rules, defines, parse_errors


def _find_suite_refs(files, raw_suites, only_paths=None):
    """Find realistic vector-suite wiring references (filename match or path-like ref in test/CI files)."""
    hits = {}
    selected = [p for p in sorted(files) if only_paths is None or only_paths(p)]
    for key, suite, base_tok, _ in raw_suites:
        if len(base_tok) < 3 or base_tok == ".":
            continue
        name_re = re.compile(r"(?:^|[/_.-])" + re.escape(base_tok) + r"(?:[/_.-]|$)", re.IGNORECASE)
        path_ref_re = re.compile(
            r"""(?:['"]""" + re.escape(suite) + r"""[/\\'"\s]|[/\\]""" + re.escape(base_tok)
            + r"""[/\\'"\s]|['"]""" + re.escape(base_tok) + r"""[/\\])""",
            re.IGNORECASE,
        )
        matched = None
        for path in selected:
            stem = Path(path).name
            if name_re.search(stem):
                matched = path + ":1"
                break
        if matched is None:
            for path in selected:
                text = decode_utf8(files[path])
                if text is None:
                    continue
                for lineno, line in enumerate(text.splitlines(), 1):
                    if path_ref_re.search(line):
                        matched = path + ":" + str(lineno)
                        break
                if matched is not None:
                    break
        if matched is not None:
            hits[(key, suite)] = matched
    return hits
def _discover_vector_suites(comp):
    """Group golden cases by suite path inside a vector companion."""
    suite_cases = {}
    for path in sorted(comp["files"]):
        m = CASE_FILE_RE.search(path)
        if not m:
            continue
        parts = path.split("/")
        if len(parts) >= 3:
            suite = "/".join(parts[:-2])
            case_name = parts[-2]
        elif len(parts) == 2:
            suite = "."
            case_name = parts[0]
        else:
            continue
        suite_cases.setdefault(suite, set()).add(case_name)
    if suite_cases:
        return {suite: len(cases) for suite, cases in sorted(suite_cases.items())}

    # Fallback for flat vector repositories without expect.toml/case.toml pairs
    flat = {}
    for path in sorted(comp["files"]):
        ext = Path(path).suffix.lower()
        if ext in (".md", ".py", ".sh", ".rs") or "/" not in path:
            continue
        top = path.split("/", 1)[0]
        if top.startswith(".") or top in ("tools", "scripts", "docs"):
            continue
        flat[top] = flat.get(top, 0) + 1
    return dict(sorted(flat.items()))


def analyze_cross_repo(primary_files, primary_report, companions):
    """Compute generic, read-only cross-repo verification checks."""
    # 1. Pin / hash alignment
    primary_digests = {sha256_hex(data): path for path, data in primary_files.items()}
    companion_digests = {}
    for key, comp in companions.items():
        if comp["commit"]:
            companion_digests.setdefault(comp["commit"], []).append(key + ":HEAD")
        for path, digest in comp["report"]["hashes"].items():
            companion_digests.setdefault(digest, []).append(key + ":" + path)
        for path, data in comp["files"].items():
            if CONTRACT_TOML_RE.search(path) or PIN_FILE_RE.search(path):
                companion_digests.setdefault(sha256_hex(data), []).append(key + ":" + path)

    pin_matched = []
    pin_internal = []
    pin_unmatched = []
    for pin_path in primary_report["pillar1"]["pin_files"]:
        text = decode_utf8(primary_files[pin_path])
        if text is None:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            for m in HEX_PIN_RE.finditer(stripped):
                digest = m.group(1)
                where = pin_path + ":" + str(lineno)
                if digest in companion_digests:
                    pin_matched.append({
                        "where": where,
                        "digest": digest,
                        "matches": sorted(set(companion_digests[digest])),
                    })
                elif digest in primary_digests:
                    pin_internal.append({
                        "where": where,
                        "digest": digest,
                        "path": primary_digests[digest],
                    })
                else:
                    pin_unmatched.append({"where": where, "digest": digest})

    # 2. Contract symbol coverage
    spec_comps = [(k, c) for k, c in companions.items() if c["role"] == "spec"]
    if not spec_comps:
        spec_comps = [(k, c) for k, c in companions.items() if c["report"]["pillar1"]["contract_files"]]

    spec_sources = []
    all_codes, all_rules, all_defines = set(), set(), set()
    spec_parse_errors = []
    unextractable_contracts = []
    for key, comp in spec_comps:
        srcs, codes, rules, defines, errs = _extract_contract_symbols(key, comp)
        spec_sources.extend(srcs)
        all_codes |= codes
        all_rules |= rules
        all_defines |= defines
        spec_parse_errors.extend(errs)
        if not codes and not rules and not defines:
            for path in sorted(comp["files"]):
                ext = Path(path).suffix.lower()
                if ext in (".json", ".yaml", ".yml", ".proto", ".cddl", ".toml") and (
                    CONTRACT_TOML_RE.search(path) or re.search(r"(?:^|/)(?:spec|specs|schema|schemas|openapi|proto)/", path, re.IGNORECASE)
                ):
                    unextractable_contracts.append(key + ":" + path)

    def _is_code_file(path):
        return Path(path).suffix.lower() in CODE_SEARCH_EXTS

    code_hits = _find_symbols_in_files(primary_files, all_codes, only_paths=_is_code_file)
    codes_missing = sorted(all_codes - set(code_hits))

    # 3. Vector suite inventory and wiring signal
    vec_comps = [(k, c) for k, c in companions.items() if c["role"] == "vectors"]
    if not vec_comps:
        vec_comps = [
            (k, c) for k, c in companions.items()
            if c["report"]["pillar1"]["vector_files_count"] > 0
        ]

    def _is_test_or_ci(path):
        name = Path(path).name.lower()
        return (
            bool(WORKFLOW_RE.match(path))
            or bool(TEST_LIKE_PATH_RE.search(path))
            or bool(VECTOR_DIR_RE.search(path))
            or path.startswith("editions/")
            or name.startswith(("check_", "verify_", "test_"))
        )

    suites_out = []
    total_cases = 0
    raw_suites = []
    for key, comp in vec_comps:
        discovered = _discover_vector_suites(comp)
        for suite, count in discovered.items():
            total_cases += count
            base_tok = suite.rsplit("/", 1)[-1]
            raw_suites.append((key, suite, base_tok, count))

    suite_hits = _find_suite_refs(primary_files, raw_suites, only_paths=_is_test_or_ci)
    for key, suite, _, count in raw_suites:
        hit = suite_hits.get((key, suite))
        suites_out.append({
            "source": key,
            "suite": suite,
            "cases": count,
            "referenced_in_primary": hit is not None,
            "sample_ref": hit,
        })

    # 4. Formal proof & oracle linkage
    proof_comps = [
        (k, c) for k, c in companions.items()
        if c["role"] == "proofs" or c["report"]["pillar2"]["lean_files"] > 0
    ]
    proof_summary = None
    if proof_comps:
        proof_files_combined = {}
        lean_files = 0
        structural = 0
        definitional = 0
        finite_decide = 0
        incomplete = 0
        print_axioms = 0
        executables = []
        toolchains = []
        for key, comp in proof_comps:
            p2 = comp["report"]["pillar2"]
            lean_files += p2["lean_files"]
            structural += p2["theorems_structural"]
            definitional += p2["theorems_definitional"]
            finite_decide += p2["theorems_finite_decide"]
            incomplete += p2["theorems_incomplete"]
            print_axioms += p2["print_axioms_count"]
            executables.extend(key + ":" + exe for exe in p2["lean_executables"])
            for tc in p2["toolchains"]:
                toolchains.append({
                    "companion": key,
                    "path": tc["path"],
                    "value": tc["value"],
                    "pinned": tc["pinned"],
                })
            for p, d in comp["files"].items():
                proof_files_combined[key + ":" + p] = d
        oracle_suite_hits = {}
        if executables and raw_suites:
            found_oracle = _find_suite_refs(
                proof_files_combined,
                raw_suites,
                only_paths=lambda p: Path(p.split(":", 1)[-1]).suffix.lower() in (".lean", ".py", ".sh", ".toml"),
            )
            for (_, suite), where in found_oracle.items():
                oracle_suite_hits[suite] = where
        proof_summary = {
            "sources": [k for k, _ in proof_comps],
            "lean_files": lean_files,
            "toolchains": toolchains,
            "theorems_structural": structural,
            "theorems_definitional": definitional,
            "theorems_finite_decide": finite_decide,
            "theorems_incomplete": incomplete,
            "print_axioms_count": print_axioms,
            "lean_executables": executables,
            "vector_suite_refs": dict(sorted(oracle_suite_hits.items())),
        }

    # 5. Companion cheats rollup
    companion_cheats = []
    for key, comp in companions.items():
        companion_cheats.extend(_collect_cheats(key, comp["report"]))

    return {
        "pin_checks": {
            "matched": pin_matched,
            "internal_matched": pin_internal,
            "unmatched": pin_unmatched,
        },
        "spec_coverage": {
            "sources": spec_sources,
            "parse_errors": spec_parse_errors,
            "unextractable_contracts": unextractable_contracts,
            "codes_total": len(all_codes),
            "codes_referenced": len(code_hits),
            "codes_referenced_samples": dict(sorted(code_hits.items())),
            "codes_missing": codes_missing,
            "rules_total": len(all_rules),
            "defines_total": len(all_defines),
        } if spec_comps else None,
        "vector_coverage": {
            "sources": [k for k, _ in vec_comps],
            "total_cases": total_cases,
            "suites": suites_out,
        } if vec_comps else None,
        "proof_coverage": proof_summary,
        "companion_cheats": companion_cheats,
    }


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
    for hit in p2["implemented_bys"]:
        lines.append("    CHEAT lean_implemented_by " + hit)
    for hit in p2["unsafes"]:
        lines.append("    CHEAT lean_unsafe " + hit)
    if p2["partials"]:
        lines.append("  lean_partial_defs: " + str(len(p2["partials"]))
                     + " (" + ", ".join(p2["partials"][:10]) + ")")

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

    if "companions" in report:
        lines.append("\n[companions]")
        for key, comp in report["companions"].items():
            dirty_note = " DIRTY_WORKING_TREE" if comp["dirty"] else ""
            lines.append(
                "  " + key + " role=" + comp["role"] + " target=" + comp["target"]
                + " files=" + str(comp["report"]["file_count"]) + dirty_note
            )
            if comp["report"]["symlinks"]:
                lines.append("    symlinks_unfollowed: " + ", ".join(comp["report"]["symlinks"]))
            if comp["report"]["submodules"]:
                lines.append("    submodules_untraversed: " + ", ".join(comp["report"]["submodules"]))

    if "cross_repo" in report:
        cr = report["cross_repo"]
        lines.append("\n[cross-repo]")
        pc = cr["pin_checks"]
        lines.append(
            "  pin_checks: matched=" + str(len(pc["matched"]))
            + " internal=" + str(len(pc["internal_matched"]))
            + " unmatched=" + str(len(pc["unmatched"]))
        )
        for item in pc["matched"][:10]:
            lines.append("    pin_match " + item["where"] + " -> " + ", ".join(item["matches"]))
        for item in pc["unmatched"][:10]:
            lines.append("    UNMATCHED_PIN " + item["where"] + " " + item["digest"])

        sc = cr["spec_coverage"]
        if sc is not None:
            lines.append(
                "  spec_coverage: codes=" + str(sc["codes_referenced"]) + "/" + str(sc["codes_total"])
                + " rules=" + str(sc["rules_total"])
                + " defines=" + str(sc["defines_total"])
                + " sources=" + str(len(sc["sources"]))
            )
            if sc["codes_missing"]:
                sample = ", ".join(sc["codes_missing"][:15])
                extra = " (+" + str(len(sc["codes_missing"]) - 15) + " more)" if len(sc["codes_missing"]) > 15 else ""
                lines.append("    codes_missing: " + sample + extra)
            if sc["parse_errors"]:
                lines.append("    spec_parse_errors: " + ", ".join(sc["parse_errors"]))
            if sc["codes_total"] == 0 and sc.get("unextractable_contracts"):
                lines.append(
                    "    NOTE unextractable_contract_format: "
                    + ", ".join(sc["unextractable_contracts"][:10])
                    + " (audit code coverage manually)"
                )

        vc = cr["vector_coverage"]
        if vc is not None:
            wired = sum(1 for s in vc["suites"] if s["referenced_in_primary"])
            lines.append(
                "  vector_coverage: total_cases=" + str(vc["total_cases"])
                + " suites_referenced=" + str(wired) + "/" + str(len(vc["suites"]))
            )
            for s in vc["suites"]:
                tag = "ref=" + s["sample_ref"] if s["referenced_in_primary"] else "UNREFERENCED"
                lines.append("    suite " + s["source"] + ":" + s["suite"] + " cases=" + str(s["cases"]) + " " + tag)

        prc = cr["proof_coverage"]
        if prc is not None:
            lines.append(
                "  proof_coverage: lean_files=" + str(prc["lean_files"])
                + " structural=" + str(prc["theorems_structural"])
                + " definitional_rfl=" + str(prc["theorems_definitional"])
                + " finite_decide=" + str(prc["theorems_finite_decide"])
                + " print_axioms=" + str(prc["print_axioms_count"])
                + " executables=" + str(len(prc["lean_executables"]))
            )
            if prc["vector_suite_refs"]:
                lines.append("    oracle_vector_refs: " + ", ".join(sorted(prc["vector_suite_refs"])))

        if cr["companion_cheats"]:
            for ch in cr["companion_cheats"]:
                lines.append("    CHEAT companion:" + ch["companion"] + " " + ch["kind"] + " " + ch["where"])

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
        "--with",
        dest="companions",
        action="append",
        default=[],
        metavar="ROLE=TARGET",
        help=(
            "attach a read-only local companion repository or folder "
            "(ROLE in spec,vectors,proofs,reference,impl,companion; "
            "TARGET is PATH or PATH@REV for a git repo); repeatable"
        ),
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
        if args.companions:
            loaded = {}
            seen_targets = set()
            role_counts = {}
            for raw_comp in args.companions:
                comp = load_companion(raw_comp)
                dedup_key = (comp["role"], comp["resolved_path"], comp["commit"])
                if dedup_key in seen_targets:
                    raise ValueError("duplicate companion target: " + raw_comp)
                seen_targets.add(dedup_key)
                count = role_counts.get(comp["role"], 0) + 1
                role_counts[comp["role"]] = count
                key = comp["role"] if count == 1 else comp["role"] + "#" + str(count)
                loaded[key] = comp
            report["companions"] = {
                key: {
                    "role": comp["role"],
                    "kind": comp["kind"],
                    "target": comp["target"],
                    "dirty": comp["dirty"],
                    "report": comp["report"],
                }
                for key, comp in loaded.items()
            }
            report["cross_repo"] = analyze_cross_repo(files, report, loaded)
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
