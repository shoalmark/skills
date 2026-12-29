"""Mechanical test suite for plugins/hail/skills (hail/2 lifecycle skills)."""
from pathlib import Path
import re
import sys


HERE = Path(__file__).resolve().parent
HAIL = HERE / "plugins" / "hail" / "skills"
CONTRACT_SKILL = HERE / "plugins" / "shoalmark" / "skills" / "create-executable-contract" / "SKILL.md"

# Exact CLI table pinned directly from `hail 0.2.4 <cmd> --help`.
VALID_HAIL_FLAGS = {
    "--version": frozenset(),
    "-V": frozenset(),
    "--help": frozenset(),
    "-h": frozenset(),
    "init": frozenset({
        "--kind", "--name", "--person", "--identity", "--repository",
        "--date-depth", "--signing", "--root-key", "--sign-with", "--key",
        "--branch", "--trial", "--workflow-out", "--help",
    }),
    "read": frozenset({"--json", "--help"}),
    "show": frozenset({"--repo", "--seat", "--json", "--at", "--source", "--policy", "--digest", "--help"}),
    "replay": frozenset({"--json", "--repo", "--at", "--holds", "--marker", "--re", "--help"}),
    "check": frozenset({"--repo", "--base", "--head", "--by", "--actor", "--json", "--print-hook", "--help"}),
    "check-push": frozenset({"--actor", "--base", "--head", "--repo", "--json", "--help"}),
    "next": frozenset({
        "--seat", "--session", "--repo", "--remote", "--json", "--wait", "--limit",
        "--max-backoff", "--offline", "--all", "--again", "--include-body", "--help",
    }),
    "sync": frozenset({"--repo", "--remote", "--again", "--json", "--expect-head", "--expect-remote", "--past-stop", "--help"}),
    "held": frozenset({"--repo", "--json", "--help"}),
    "hook": frozenset({"--repo", "--help"}),
    "catch-up": frozenset({"--seat", "--session", "--repo", "--json", "--filter", "--help"}),
    "session": frozenset({
        "--from", "--to", "--bot", "--bot-session", "--matter", "--session",
        "--stop", "--yes", "--re", "--supersedes", "--stdin", "--body-file",
        "--model", "--key", "--by", "--repo", "--remote", "--preview", "--no-push", "--help",
    }),
    "send": frozenset({
        "--from", "--to", "--marker", "--stdin", "--body-file",
        "--re", "--supersedes", "--copy", "--after", "--source", "--header",
        "--session", "--model", "--draft-out", "--key", "--by",
        "--repo", "--remote", "--preview", "--no-push", "--again", "--json", "--past-stop", "--help",
    }),
    "key": frozenset({
        "--name", "--purpose", "--algorithm", "--no-passphrase",
        "--private", "--json", "--private-key-too", "--help",
    }),
    "seal": frozenset({"--by", "--key", "--yes", "--help"}),
}
VALID_SESSION_SUBS = frozenset({"start", "claim", "forced-end", "usage"})
VALID_KEY_SUBS = frozenset({"new", "add", "list", "public", "retire", "delete"})
VALID_HELD_SUBS = frozenset({"set-aside", "drop"})
VALID_HOOK_SUBS = frozenset({"install"})
VALID_GOV_KEYS = frozenset({
    "hail", "spec", "rules-version", "kind", "name", "signing", "date-depth",
    "root-holder", "root-keys", "standing", "identities", "first-key",
    "id", "public", "namespaces", "label", "added",
    "answered-by", "grants", "model", "effort", "profile", "role",
    "signing-required", "keys", "filers", "lead", "principal", "places", "org", "audit", "mode",
})
ALLOWED_WORKFLOW_ACTIONS = frozenset({"actions/checkout"})

TEMPLATE_PLACEHOLDERS = (
    "<show the clean",
    "<saubere hail.toml",
    "ready to go live · try one task first · no fit",
    "bereit für den live-start · erst an einer aufgabe testen · passt nicht",
    "setup live · one-task trial · awaiting go-live · declined · no fit",
    "live eingerichtet · 1-aufgaben-test · wartet auf live-start",
    "<64-hex-record-id>",
    "<concrete signal with real numbers from replay json>",
    "approve #1, #2, both, or adjust?",
)


def _is_filled(text):
    if not text.strip():
        return False
    low = text.lower()
    return not any(p in low for p in TEMPLATE_PLACEHOLDERS)


def _workflow_uses_lines(yaml_text):
    """Return every active (non-comment) uses: target in a workflow YAML."""
    targets = []
    for raw in yaml_text.splitlines():
        code = raw.split("#", 1)[0].strip()
        m = re.match(r"^(?:-\s*)?uses:\s*(\S+)", code)
        if m:
            targets.append(m.group(1))
    return targets


def _workflow_permissions(yaml_text):
    """Parse active top-level permissions mappings in a workflow YAML."""
    perms = {}
    in_block = False
    block_indent = None
    for raw in yaml_text.splitlines():
        code = raw.split("#", 1)[0].rstrip()
        if not code.strip():
            continue
        indent = len(code) - len(code.lstrip(" "))
        stripped = code.strip()
        if stripped.startswith("permissions:"):
            rest = stripped[len("permissions:"):].strip()
            if rest.startswith("{") and rest.endswith("}"):
                for pair in rest[1:-1].split(","):
                    if ":" in pair:
                        k, v = pair.split(":", 1)
                        perms[k.strip()] = v.strip()
                in_block = False
            elif rest:
                perms["__inline__"] = rest
                in_block = False
            else:
                in_block = True
                block_indent = indent
            continue
        if in_block:
            if indent <= block_indent:
                in_block = False
                continue
            if ":" in stripped:
                k, v = stripped.split(":", 1)
                perms[k.strip()] = v.strip()
    return perms


def _has_active_shell_line(yaml_text, exact_command):
    for raw in yaml_text.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped == exact_command:
            return True
    return False


def _has_active_yaml_kv(yaml_text, key, value):
    pat = re.compile(r"^\s*" + re.escape(key) + r":\s*" + re.escape(value) + r"\s*$")
    for raw in yaml_text.splitlines():
        code = raw.split("#", 1)[0]
        if pat.match(code):
            return True
    return False


def _workflow_env_value(yaml_text, var_name):
    pat = re.compile(r"^\s*" + re.escape(var_name) + r':\s*"([^"]+)"\s*$')
    for raw in yaml_text.splitlines():
        code = raw.split("#", 1)[0]
        m = pat.match(code)
        if m:
            return m.group(1)
    return None


def _scan_hail_cli_invocations(md_paths):
    """Return violations where a markdown file uses an unknown hail subcommand or flag."""
    violations = []
    for path in md_paths:
        rel = path.relative_to(HERE).as_posix()
        text = path.read_text(encoding="utf-8")
        candidates = []
        for span in re.findall(r"`(hail [^`]+)`", text):
            candidates.append(span)
        in_fence = False
        fence_lang = ""
        cont_buf = ""
        for raw in text.splitlines():
            s = raw.strip()
            if s.startswith("```"):
                if cont_buf:
                    candidates.append(cont_buf)
                    cont_buf = ""
                if not in_fence:
                    in_fence = True
                    fence_lang = s[3:].strip().lower()
                else:
                    in_fence = False
                    fence_lang = ""
                continue
            if in_fence and fence_lang in ("sh", "bash", "zsh", "shell", ""):
                if cont_buf:
                    if s.endswith("\\"):
                        cont_buf += " " + s[:-1].strip()
                    else:
                        candidates.append(cont_buf + " " + s)
                        cont_buf = ""
                elif s.startswith("hail "):
                    if s.endswith("\\"):
                        cont_buf = s[:-1].strip()
                    else:
                        candidates.append(s)
        for cmd in candidates:
            tokens = cmd.split()
            if len(tokens) < 2:
                continue
            sub = tokens[1]
            # Skip TOML key assignments ("hail = 1"), version labels ("hail 0.2.0"), or prose skill refs
            if sub == "=" or re.match(r"^\d+\.\d+", sub) or sub in ("join-channel", "create-channel", "install-hail", "tune-hail", "harden-channel"):
                continue
            if sub not in VALID_HAIL_FLAGS:
                violations.append(rel + ": unknown hail command '" + sub + "' in `" + cmd + "`")
                continue
            allowed_flags = VALID_HAIL_FLAGS[sub]
            if sub == "session" and len(tokens) >= 3 and not tokens[2].startswith("-"):
                if tokens[2] not in VALID_SESSION_SUBS:
                    violations.append(rel + ": unknown hail session action '" + tokens[2] + "' in `" + cmd + "`")
            if sub == "key" and len(tokens) >= 3 and not tokens[2].startswith("-"):
                if tokens[2] not in VALID_KEY_SUBS:
                    violations.append(rel + ": unknown hail key action '" + tokens[2] + "' in `" + cmd + "`")
            if sub == "held" and len(tokens) >= 3 and not tokens[2].startswith("-"):
                if tokens[2] not in VALID_HELD_SUBS:
                    violations.append(rel + ": unknown hail held action '" + tokens[2] + "' in `" + cmd + "`")
            if sub == "hook" and len(tokens) >= 3 and not tokens[2].startswith("-"):
                if tokens[2] not in VALID_HOOK_SUBS:
                    violations.append(rel + ": unknown hail hook action '" + tokens[2] + "' in `" + cmd + "`")
            for tok in tokens[2:]:
                clean_tok = tok.lstrip("[")
                if clean_tok.startswith("--"):
                    flag = clean_tok.split("=", 1)[0].rstrip(",.;:)]")
                    if flag not in allowed_flags:
                        violations.append(rel + ": invalid flag '" + flag + "' for 'hail " + sub + "' in `" + cmd + "`")
            if sub == "init" and "--root-key" in tokens:
                if tokens.count("--root-key") != tokens.count("--sign-with"):
                    violations.append(rel + ": 'hail init --root-key' requires a matching --sign-with for every --root-key in `" + cmd + "`")
            if sub == "send" and "--marker" in tokens and "--to" in tokens:
                m_idx = tokens.index("--marker")
                t_idx = tokens.index("--to")
                marker_val = tokens[m_idx + 1] if m_idx + 1 < len(tokens) else ""
                to_val = tokens[t_idx + 1] if t_idx + 1 < len(tokens) else ""
                if marker_val == "INFORMATION" and to_val == "record":
                    violations.append(rel + ": INFORMATION sent --to record (violates define.record-marker) in `" + cmd + "`")
            if sub == "send" and "--marker" in tokens and "--draft-out" in tokens:
                m_idx = tokens.index("--marker")
                marker_val = tokens[m_idx + 1] if m_idx + 1 < len(tokens) else ""
                if marker_val == "GOVERNANCE":
                    violations.append(rel + ": --draft-out is not supported on GOVERNANCE in hail 0.2.0 in `" + cmd + "`")
            if sub == "send" and "--from" in tokens and "--session" in tokens:
                f_idx = tokens.index("--from")
                from_val = tokens[f_idx + 1] if f_idx + 1 < len(tokens) else ""
                if from_val.startswith("person."):
                    violations.append(rel + ": person.* address must omit --session (fails h-address-form) in `" + cmd + "`")
            if sub == "session" and len(tokens) >= 3 and tokens[2] == "usage" and "--from" in tokens:
                f_idx = tokens.index("--from")
                from_val = tokens[f_idx + 1] if f_idx + 1 < len(tokens) else ""
                b_val = tokens[tokens.index("--bot") + 1] if "--bot" in tokens and tokens.index("--bot") + 1 < len(tokens) else ""
                if not from_val.startswith("person."):
                    if "--session" not in tokens:
                        violations.append(rel + ": bot 'hail session usage' requires --session in `" + cmd + "`")
                    if b_val and b_val != from_val and "--bot-session" not in tokens:
                        violations.append(rel + ": bot 'hail session usage' for another --bot requires --bot-session in `" + cmd + "`")
    return violations


def _scan_governing_toml_blocks(md_paths):
    """Validate governing keys inside ```toml blocks and inline `key = ...` assignments across hail skills."""
    violations = []
    # Inline TOML-style governing assignments in prose/code (exclude shell env vars, flag values, and JSON)
    inline_kv = re.compile(r"`([a-z][a-z0-9-]+)\s*=\s*(?:\"[^\"]*\"|\[[^\]]*\]|true|false|\d+)`")
    inline_non_gov = frozenset({"record-id", "record-commit", "verdict", "result", "kind", "act", "to", "only", "signing-required"})
    for path in md_paths:
        rel = path.relative_to(HERE).as_posix()
        text = path.read_text(encoding="utf-8")
        for block in re.findall(r"```toml\n(.*?)```", text, flags=re.S):
            section = ""
            record_kind = ""
            for raw in block.splitlines():
                line = raw.split("#", 1)[0].strip()
                if not line:
                    continue
                if line.startswith("[") and line.endswith("]"):
                    section = line[1:-1].strip()
                    continue
                if "=" in line:
                    key, _, val = line.partition("=")
                    key = key.strip()
                    val = val.strip()
                    if key == "kind" and section in ("", "record"):
                        record_kind = val.strip('"')
                    if section == "repositories" or section.startswith("repositories."):
                        continue
                    if key not in VALID_GOV_KEYS:
                        violations.append(rel + ": unknown governing key '" + key + "' in [" + section + "]")
                    if key == "role" and section.startswith("bots.") and record_kind in ("personal", "channel"):
                        violations.append(rel + ": 'role' is invalid on bot in kind=" + record_kind)
        for line in text.splitlines():
            # Also catch standalone TOML key=val lines added right beside `signing = ...` in prose
            stripped = line.strip()
            m_plain = re.match(r"^`?([a-z][a-z0-9-]+)\s*=\s*(?:\"[^\"]*\"|\[[^\]]*\]|true|false)", stripped)
            if m_plain:
                k = m_plain.group(1)
                if k not in VALID_GOV_KEYS and k not in inline_non_gov:
                    violations.append(rel + ": unknown standalone governing key '" + k + "'")
            for k in inline_kv.findall(line):
                if k not in VALID_GOV_KEYS and k not in inline_non_gov:
                    violations.append(rel + ": unknown inline governing key '" + k + "'")
    return violations


def run_checks(results=None):
    if results is None:
        results = []

    def check(label, ok, detail=""):
        results.append((label, bool(ok), detail))

    # 1. Anti-vacuity: raw skill templates must NOT pass filled-artifact checks
    en = (HAIL / "install-hail" / "SKILL.md").read_text(encoding="utf-8")
    de = (HAIL / "install-hail" / "INSTALL.de.md").read_text(encoding="utf-8")
    th = (HAIL / "tune-hail" / "SKILL.md").read_text(encoding="utf-8")
    cc = (HAIL / "create-channel" / "SKILL.md").read_text(encoding="utf-8")
    jc = (HAIL / "join-channel" / "SKILL.md").read_text(encoding="utf-8")
    hc = (HAIL / "harden-channel" / "SKILL.md").read_text(encoding="utf-8")

    check("anti-vacuity: unfilled install-hail EN template rejected", not _is_filled(en))
    check("anti-vacuity: unfilled install-hail DE template rejected", not _is_filled(de))
    check("anti-vacuity: unfilled tune-hail template rejected", not _is_filled(th))

    # 2. Every relative markdown link across plugins/hail/skills resolves cleanly
    broken = []
    for md in sorted(HAIL.rglob("*.md")):
        txt = md.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", txt):
            if target.startswith(("http://", "https://", "#")):
                continue
            resolved = (md.parent / target).resolve()
            if not resolved.is_file():
                broken.append(md.relative_to(HERE).as_posix() + " -> " + target)
    check("every relative link in plugins/hail/skills resolves to an existing file",
          not broken, "; ".join(broken))

    # 3. Protocol honesty: no AWAY/BACK presence claims (with or without backticks), no invented gov keys, no meat-proxy
    for name, txt in (("install-hail EN", en), ("install-hail DE", de), ("create-channel", cc),
                      ("join-channel", jc), ("tune-hail", th), ("harden-channel", hc)):
        check(name + " makes no Day-1 AWAY/BACK presence claim (with or without backticks)",
              re.search(r"\b(?:AWAY|BACK)\b", txt) is None)
        check(name + " names no nonexistent hail/2 governing keys (model-tier, scopes, sandboxes)",
              re.search(r"\b(?:model-tier|scopes|sandboxes)\b", txt) is None)
        check(name + " uses clean modern language (no meat-proxy jargon)",
              "meat-proxy" not in txt.lower())

    # 4. Exact mandatory handoff sidecars, freshness record-commit pins, and clean-tree gates (no optional weakening)
    check("install-hail EN and DE require report.md.sha256 sidecar",
          "report.md.sha256" in en and "report.md.sha256" in de)
    check("create-channel requires mandatory report.md.sha256 check",
          "verify `<probe>/report.md` against `<probe>/report.md.sha256` first" in cc)
    check("create-channel enforces clean working tree before GOVERNANCE",
          "Never file a `GOVERNANCE` hail onto a dirty record working tree (`git status --porcelain` must be clean first)." in cc)
    check("tune-hail pins record-commit (not replay-head), writes tune-report.md.sha256, and requires clean tree",
          "record-commit:" in th and "replay-head" not in th
          and "tune-report.md.sha256" in th
          and "Verify `<record-dir>` has a clean working tree (`git status --porcelain`), and never" in th)
    check("harden-channel requires mandatory tune-report.md.sha256 + record-commit match and clean tree",
          "**and** its `<out>/tune-report.md.sha256` sidecar, `record-id`, and `record-commit` all match live git + replay" in hc
          and "replay-head" not in hc
          and "Verify the record clone has a clean working tree (`git status --porcelain`)" in hc
          and "sk-ssh-ed25519@openssh.com" in hc)

    # 5. CLI flag alignment and protocol rules
    all_hail_mds = sorted(HAIL.rglob("*.md"))
    cli_violations = _scan_hail_cli_invocations(all_hail_mds + [CONTRACT_SKILL])
    check("every hail command and flag across hail skills (EN+DE) and contract skill matches rust CLI table (and no INFORMATION --to record)",
          not cli_violations, "; ".join(cli_violations))
    gov_violations = _scan_governing_toml_blocks(all_hail_mds)
    check("every governing key in hail skill TOML blocks is a valid hail/2 draft key",
          not gov_violations, "; ".join(gov_violations))

    contract_md = CONTRACT_SKILL.read_text(encoding="utf-8")
    check("create-executable-contract pins record-commit (not replay-head)",
          "record-commit" in contract_md and "replay-head" not in contract_md)

    bilateral_grants = 'grants = [{ act = "hail.message", to = ["<peer>"] }, { act = "hail.answer", to = ["<peer>"] }]'
    ref_en = (HAIL / "install-hail" / "REFERENCE.md").read_text(encoding="utf-8")
    ref_de = (HAIL / "install-hail" / "REFERENCE.de.md").read_text(encoding="utf-8")
    check("install-hail EN and DE use exact hail init --trial record path, --supersedes <head-id> (never <record-id>), and bilateral grants",
          all(tok in en for tok in ("--person", "--repository", "--body-file", "--header kind=decide", "hail next --seat", "--no-push",
                                    "--repo <probe>/trial/record", "--supersedes <head-id>",
                                    "define.holds-message", "define.holds-answer", bilateral_grants))
          and en.count("--supersedes <head-id>") >= 2
          and "supersedes=<head-id> <record-id>" not in en
          and "supersedes=<genesis-id> <record-id>" not in en
          and en.count("hail.answer") == en.count("hail.message") and en.count("hail.answer") >= 3
          and "Bot Onboarding Card" in ref_en and "feedback.md" in ref_en
          and "Bot-Onboarding-Karte" in ref_de and "feedback.md" in ref_de
          and all(tok in de for tok in ("--person", "--repository", "--body-file", "--header kind=decide", "hail next --seat", "--no-push",
                                        "--repo <probe>/trial/record", "--supersedes <head-id>",
                                        "define.holds-message", "define.holds-answer", bilateral_grants))
          and de.count("--supersedes <head-id>") >= 2
          and "supersedes=<head-id> <record-id>" not in de
          and "supersedes=<genesis-id> <record-id>" not in de
          and de.count("hail.answer") == de.count("hail.message") and de.count("hail.answer") >= 3)
    check("create-channel avoids clone-before-init, requires --identity, uses --base ... --head HEAD, and files bots via superseding GOVERNANCE",
          "hail init <dir>" in cc and "no bots yet" in cc
          and cc.count("--supersedes <genesis-id>") >= 1
          and "supersedes=<genesis-id> <record-id>" not in cc
          and "git -C <dir> remote add origin" in cc
          and "--identity <owner-git-email>" in cc
          and cc.count("hail check --repo <dir> --base HEAD~1 --head HEAD") >= 1
          and "--base origin/main --head HEAD" in cc
          and all(tok in cc for tok in ("define.holds-message", "define.holds-answer", "hail.message", "hail.answer", "define.record-marker"))
          and "--to <first-bot-addr> --marker INFORMATION" in cc)
    check("join-channel enforces fail-closed security check, record-id check before config, per-clone git config, define.record-marker/holds-owner, and define.pin",
          "STOP before installing" in jc
          and "git config user.name" in jc
          and "without an automatic CLI pin file" in jc
          and "define.pin" in jc and "define.record-marker" in jc and "define.holds-owner" in jc)
    check("tune-hail restricts bot role field to org records, pins model tier enum, and uses --supersedes + --base origin/main --head HEAD",
          "`role` in `org` records only" in th and "--supersedes <head-id>" in th
          and '"light" | "standard" | "strongest"' in th
          and "hail check --repo <record-dir> --base origin/main --head HEAD" in th)
    check("harden-channel documents hail key/seal, --supersedes, define.root-keys-proven, define.pin, and --base origin/main --head HEAD verification",
          "define.root-keys-proven" in hc and "define.pin" in hc and "--no-push" in hc
          and "hail key new" in hc and "hail seal" in hc and "--supersedes <head-id>" in hc
          and "hail check --repo <record-dir> --base origin/main --head HEAD" in hc and "--record" not in hc)

    # 6. External channel-check.yml workflow template: structural security & CLI checks
    wf = (HAIL / "create-channel" / "channel-check.yml").read_text(encoding="utf-8")
    uses = _workflow_uses_lines(wf)
    unpinned_uses = [u for u in uses if not re.search(r"@[0-9a-f]{40}$", u)]
    untrusted_uses = [u for u in uses if u.split("@", 1)[0] not in ALLOWED_WORKFLOW_ACTIONS]
    perms = _workflow_permissions(wf)
    sha_env = _workflow_env_value(wf, "HAIL_SHA256")
    ver_env = _workflow_env_value(wf, "HAIL_VERSION")
    pipe_to_shell = [
        ln.strip() for ln in wf.splitlines()
        if ln.strip() and not ln.strip().startswith("#")
        and re.search(r"\b(?:curl|wget)\b.*\|\s*(?:sh|bash|zsh)\b", ln)
    ]
    check("channel-check.yml pins EVERY uses: action to a trusted 40-hex SHA and sets active persist-credentials: false",
          bool(uses) and not unpinned_uses and not untrusted_uses
          and _has_active_yaml_kv(wf, "persist-credentials", "false"),
          "uses=" + str(uses) + " unpinned=" + str(unpinned_uses) + " untrusted=" + str(untrusted_uses))
    check("channel-check.yml permissions equal read-only contents and nothing more",
          perms == {"contents": "read"} and "write" not in [v.lower() for v in perms.values()],
          "perms=" + str(perms))
    check("channel-check.yml never pipes a download into a shell",
          not pipe_to_shell, "; ".join(pipe_to_shell))
    check("channel-check.yml pins hail 0.2.4 and its linux-amd64 SHA-256 and verifies downloaded archive via active command",
          _has_active_shell_line(wf, 'echo "${HAIL_SHA256}  /tmp/${ARCHIVE}" | sha256sum -c -')
          and ver_env == "0.2.4"
          and sha_env == "94d01daf2159fbfac5bb7c6a590318c52b60594290cc73a374ea21b482247feb"
          and _has_active_shell_line(wf, "exit 2"),
          "ver=" + str(ver_env) + " sha=" + str(sha_env))
    check("install-hail EN and DE pin hail-v0.2.4 SHA256SUMS and plugins/hail/ carries zero rc, UNPINNED, PENDING_R5, or AWAITING strings",
          "45dedc74ac48f50d02a82b27ffab438199c2d3f08e33bf6520c85e14e7064594" in en
          and "45dedc74ac48f50d02a82b27ffab438199c2d3f08e33bf6520c85e14e7064594" in de
          and all(
              "0.2.0-rc" not in p.read_text(encoding="utf-8")
              and "UNPINNED" not in p.read_text(encoding="utf-8")
              and "PENDING_R5" not in p.read_text(encoding="utf-8")
              and "AWAITING_" not in p.read_text(encoding="utf-8")
              and not re.search(r"(?:or|oder)\s+(?:pass\s+)?`?GIT_AUTHOR_", p.read_text(encoding="utf-8"))
              for p in sorted(HAIL.rglob("*")) if p.is_file()
          ))

    check("channel-check.yml uses hail-v archive naming, hail check --repo . --base ... --head when BASE_SHA is set, and hail check-push ... --repo .",
          'ARCHIVE="hail-v${HAIL_VERSION}-linux-amd64.tar.gz"' in wf
          and "releases/download/hail-v${HAIL_VERSION}/${ARCHIVE}" in wf
          and _has_active_shell_line(wf, 'hail check --repo . --base "$BASE_SHA" --head "$HEAD_SHA"')
          and _has_active_shell_line(wf, 'hail check --repo . --head "$HEAD_SHA"')
          and "--record" not in wf
          and "--repo ." in wf)

    ref_en = (HAIL / "install-hail" / "REFERENCE.md").read_text(encoding="utf-8")
    ref_de = (HAIL / "install-hail" / "REFERENCE.de.md").read_text(encoding="utf-8")
    changelog = (HERE / "CHANGELOG.md").read_text(encoding="utf-8")
    en_card = re.search(r"## 2\. Self-contained Bot Onboarding Card template.*?```text\n(.*?)```", ref_en, re.S)
    de_card = re.search(r"## 2\. Eigenständige Bot-Onboarding-Karte.*?```text\n(.*?)```", ref_de, re.S)
    en_card_txt = en_card.group(1) if en_card else ""
    de_card_txt = de_card.group(1) if de_card else ""
    en_card_words = len(en_card_txt.split())
    de_card_words = len(de_card_txt.split())
    check("Bot Onboarding Cards (EN+DE) use hail 0.2.4 built-ins (hook install, show, sync/held/set-aside, --again, --past-stop, --max-backoff, exits 0/1/2/3/4), drop 0.2.0 pull/rebase workarounds, and stay slim (<= 360 words full two-mode card)",
          bool(en_card_txt) and bool(de_card_txt)
          and en_card_words <= 360 and de_card_words <= 360
          and all(
              "hail hook install --repo <dir>" in card
              and "hail show <request-id> --repo <dir>" in card
              and "hail sync --repo <dir>" in card
              and "hail held --repo <dir>" in card
              and "hail held set-aside <id> --repo <dir>" in card
              and "--again" in card
              and "--max-backoff 5" in card
              and "`0`" in card and "`1`" in card and "`2`" in card and "`3`" in card and "`4`" in card
              and "git -C <dir> pull --ff-only" not in card
              and "--wait --limit 15" not in card
              and "pull --rebase" not in card
              and "ls-remote origin" not in card
              and "status -sb" not in card
              and ">= 2" not in card
              and "--print-hook" not in card
              for card in (en_card_txt, de_card_txt)
          )
          and all(
              ">= 0.2.4, < 0.3.0" in doc
              and "which -a hail" in doc
              and "where.exe hail" in doc
              and "hail hook install --repo <dir>" in doc
              and "hail sync --repo <dir>" in doc
              and "hail held set-aside <id> --repo <dir>" in doc
              and "hail show <id> --repo <dir>" in doc
              and "record-id" in doc and "active-stops" in doc and "clean" in doc
              and "--max-backoff" in doc
              and "--supersedes" in doc
              for doc in (en, de)
          )
          and "[--key <name>]" in th and "until `hail 0.2.1`" not in th
          and "--by <filer> --key <filer-key>" in hc and "planned for `hail 0.2.1`" not in hc
          and "has no command yet" not in hc
          and all(
              not re.search(r"--wait\s+--limit\s+1\b", doc)
              and "~30s" not in doc
              and "Principle #" not in doc
              for doc in (en, de, ref_en, ref_de, jc, th, changelog)
          ),
          f"en_card_words={en_card_words} de_card_words={de_card_words}")

    check("v2.0.3 operational patterns: hub-and-spoke anti-loop + --holds scope, bare repo --initial-branch=main + two-step remote move, headless held+replay check, and explicit-path hook note",
          "Hub-and-spoke anti-loop" in cc
          and "hail replay --repo <dir> --holds <seat> <act> <to>" in cc
          and "hub-and-spoke topology" in th
          and "hail replay --repo <record-dir> --holds <seat> <act> <to>" in th
          and "git init --bare --initial-branch=main" in cc
          and "git init --bare --initial-branch=main" in en
          and "git init --bare --initial-branch=main" in de
          and "git -C <dir> remote set-url origin <remote-url>" in cc
          and "git -C <dir> push origin main" in cc
          and "git -C <dir> remote set-url origin <remote-url>" in en
          and "git -C <dir> push origin main" in en
          and "git -C <dir> remote set-url origin <remote-url>" in de
          and "git -C <dir> push origin main" in de
          and "exit code `0` alone" in ref_en
          and "Exitcode `0` einer CLI" in ref_de
          and "hail replay --repo <dir> --holds <seat> <act> <to>" in ref_en
          and "hail replay --repo <dir> --holds <seat> <act> <to>" in ref_de
          and "global `PATH`" in en
          and "globalen `PATH`" in de
          and "<owner>.<role>" in cc
          and "<owner>.<role>" in en
          and "<owner>.<rolle>" in de
          and "over model or harness names" in cc
          and "over model or harness names" in en
          and "Modell- oder Harness-Namen" in de)

    check("v2.0.5 hail 0.2.4 teachings: stop preview check, sender-STOP --past-stop, pinned sync, --json writes, show --at, 9-marker seal, and untracked-branch precision",
          all(
              "again (--again): pass" in doc
              and "held (hail held, hail sync): pass" in doc
              and "stop (--past-stop): pass" in doc
              and "--past-stop" in doc
              and "--expect-head" in doc
              and "--expect-remote" in doc
              and "--at <rev>" in doc
              and "held: <n> earlier hails wait; see hail held, then hail sync" in doc
              and "HAIL_KEPT=off" in doc
              and "SSH_ASKPASS" in doc
              and "hail catch-up" in doc
              and ("2,000" in doc or "2.000" in doc)
              and "`replay`/`next`/`show`" in doc
              for doc in (en, de)
          )
          and all("--past-stop" in card for card in (en_card_txt, de_card_txt))
          and "SSH_ASKPASS" in hc
          and all(m in hc for m in ("DECISION", "INFORMATION", "ANSWER", "WILCO", "DONE", "DECLINED", "QUESTION", "REQUEST", "STOP"))
          and "HAIL_KEPT=off" in th
          and "stop (--past-stop): pass" in th
          and "--expect-head" in th
          and "`hail replay`, `next`, and `show`" in cc
          and all("hail/1" not in p.read_text(encoding="utf-8") for p in sorted(HAIL.rglob("*.md"))))

    check("install-hail Step 6 live trial uses --offline on hail next after --no-push sends (EN + DE)",
          "hail next --seat <target-bot> --offline --repo <probe>/trial/record" in en
          and "hail next --seat <ziel-bot> --offline --repo <probe>/trial/record" in de)

    return results


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    checks = run_checks()
    for label, ok, detail in checks:
        print(("  ok    " if ok else "  FAIL  ") + label)
        if not ok and detail:
            print("        " + detail)
    failures = sum(not ok for _, ok, _ in checks)
    print("\n" + ("FAILED: " + str(failures) if failures else "all green"))
    sys.exit(1 if failures else 0)
