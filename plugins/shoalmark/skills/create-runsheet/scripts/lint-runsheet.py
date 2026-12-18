"""Lints a runsheet: a zsh script that a bot writes and a person runs. Refuses the traps that stopped earlier sheets.

    python3 -B -I lint-runsheet.py <sheet> [--gh <the gh program>]

Each finding is one line, `<sheet>:<line>: <rule>: <the line>`; the exit status is 1 when there is one, else 0.
The rules:
  caret         a ^ outside quotes under extendedglob: a glob, not git's caret (HEAD^{tree} must be quoted)
  special       a zsh special parameter assigned (GID, UID, EUID, status, path, ...): it changes the shell itself
  rm            rm, rmdir, unlink, shred, find -delete: a sheet makes new folders and removes nothing
  placeholder   a value left to fill (__FILL_...__, TODO, HH:MM, a time like 19:1x, ...)
  push          a git push with no identity check since the step before it: ident_ok, tag_ok, a function that
                calls one, or the author and committer (%an <%ae>, %cn <%ce>) or the tagger compared
  question      a step that changes the forge (git push, gh pr create or merge, gh release create, gh api with a
                method or fields, ...) with no y/N question (ask, read -q) since the step before it
  identity      git's own identity read (git config user.name or user.email): a sheet takes the forge login's
  zip           a zip unpacked by Python's zipfile, which drops the scripts' modes: use unzip
  pipefail      under pipefail, a pipe into grep -q (-qi, -qx, ...) whose first command is gh, git, curl, wget or
                ssh: these end non-zero while they print what grep looks for, so the pipe fails though grep found it
                (gh pr checks ends 1 while it says no checks are reported); read the output into a parameter first
  argzero       by token, anywhere in the sheet: a $ followed by any run of { ( ) = ~ ^ # + ! @ * % : and then a 0
                that no digit follows (as in $=0, $#0, x$=0y, ${0:A}); a $ followed by 0, or by { then at
                most one flags group, then any of # ^ = ~ +, then 0, where a flags group ends at its first ) or, read
                as zsh reads it, after its delimited arguments (g I j l r s Z _ each take one, l and r up to three; a
                ) inside does not end it), either end counting, as in ${(q)0} or ${(s:):)0}; a backslash-newline right
                after a $ (and any run of those characters), or between a ${ and its }; argv, or ${@ or ${* (after any
                flags) followed by : or [; the P flag in any flags group, its whole text read, delimited
                arguments too (so ${(s:P:)x} is refused); and the word eval in any spelling, looked for with quote
                characters and backslashes removed (and the $ of $' or $"), a doubled backslash read as one escaped
                pair, in two views: one with each backslash-newline removed, one with its newline kept. Every one of
                these reads the sheet's whole text, comments and here-document bodies included, so a string or a comment
                that holds the word eval is refused too. One exception: the line SELF=${0:A} exactly, at one fixed
                place, the first line after the common part's opening marker, with only the sheet's opening comments
                before that marker, and only once. Inside a function zsh gives the function's name, not the sheet's
                path. The lint guards against traps met on real nights, not every spelling zsh accepts: a further
                spelling is a note for a later release unless it is plainly one of these classes.
With --gh, each gh subcommand the sheet calls is asked for its --help, and each flag the sheet gives it must be there.
Reads only; Python 3.9 or later, the standard library alone.
"""
import re
import subprocess
import sys

SPECIAL = ("ARGC", "argv", "status", "pipestatus", "GID", "EGID", "UID", "EUID", "USERNAME", "HOME", "PWD", "OLDPWD",
           "PPID", "RANDOM", "SECONDS", "LINENO", "ERRNO", "HISTCMD", "TTYIDLE", "SHLVL", "path", "cdpath", "fpath",
           "manpath", "mailpath", "module_path", "psvar", "commands", "functions", "options", "parameters",
           "aliases", "builtins", "history", "signals")
LEAD = r"(?m:^)(?:[ \t]*)(?:|.*?[;&|({`]\s*|.*?\b(?:then|do|else|elif|if|while|until|command|builtin|exec|xargs|sudo|noglob|nocorrect)\s+)(?<![\w-])"
ASSIGN = re.compile(LEAD + r"(?:(?:local|typeset|declare|readonly|integer|float|export)(?:\s+-\w+)*\s+)?"
                    r"(" + "|".join(SPECIAL) + r")(?:\[[^\]]*\])?\+?=")
DECLARE = re.compile(LEAD + r"(?:local|typeset|declare|readonly|integer|float|export)(?:\s+-\w+)*((?:\s+\w+)+)\s*(?:$|;)")
FOR_VAR = re.compile(r"\bfor\s+(" + "|".join(SPECIAL) + r")\s+in\b")
READ_VAR = re.compile(r"\bread\b(?:\s+-\w+(?:\s+\d+)?)*\s+[\"']?(\w+)(?:\?|[\"'\s;]|$)")
REMOVE = re.compile(LEAD + r"(rm|rmdir|unlink|shred)\b(?![-\w])|-exec\s+(?:rm|rmdir)\b|\bfind\b[^\n;|]*\s-delete\b")
PLACEHOLDER = re.compile(r"__FILL_\w*__|<FILL[^>]*>|\b(?:TODO|TBD|FIXME)\b|\bHH:MM\b|\bYYYY-MM-DD\b"
                         r"|\b\d{1,2}:[0-5]?[xX]{1,2}\b|\bXXX\b")
PUSH = re.compile(r"\bgit\b[^\n;|&]*?\spush\b")
FORGE = re.compile(r"\bgit\b[^\n;|&]*?\spush\b"
                   r"|\bgh\s+pr\s+(?:create|merge|close|ready|edit|comment|review|reopen)\b"
                   r"|\bgh\s+release\s+(?:create|upload|delete|edit)\b"
                   r"|\bgh\s+repo\s+(?:create|delete|edit|rename|archive)\b"
                   r"|\bgh\s+(?:workflow\s+run|secret\s+set|variable\s+set|label\s+create|ruleset\s+\w+)\b"
                   r"|\bgh\s+api\b[^\n;|&]*?\s(?:-X|--method)\s*['\"]?(?:PUT|POST|PATCH|DELETE)"
                   r"|\bgh\s+api\b[^\n;|&]*?\s(?:-f|-F|--field|--raw-field|--input)\s")
QUESTION = re.compile(r"\bask\b|\bread\s+-q\b")
IDENT_CALL = ("ident_ok", "tag_ok")
# An identity check written out: the author and committer compared, or the tagger. A signature alone is not one.
INLINE_IDENT = re.compile(r"%an <%ae>|%cn <%ce>|\^tagger |tagger \$\{?WHO\b")
GIT_IDENTITY = re.compile(r"\bgit\b[^\n;|&]*\bconfig\b[^\n;|&]*\buser\.(?:name|email)\b(?![\w.]*=)")
ZIPFILE = re.compile(r"zipfile[^\n]*\s-e\b|\bzipfile\.ZipFile\b[^\n]*\bextractall\b")
PIPEFAIL = re.compile(r"\bsetopt\b[^\n#]*\b(?:pipefail|pipe_fail|PIPE_FAIL)\b|\bset\s+-o\s+pipefail\b")
# A pipe into grep with -q among its options (or --quiet, --silent); the commands that may end non-zero before it.
GREP_QUIET = re.compile(r"(?<![|])\|(?![|&])\s*grep\b((?:\s+-[^\s|;&)]*)*)")
FALLIBLE = ("gh", "git", "curl", "wget", "ssh")
SEPARATOR = re.compile(r"\n|;|&&|\|\||(?<![<>&0-9])&(?![>&])|\$\(|\(|`|(?<!\$)\{(?=\s)")
LEADING = re.compile(r"\s*(?:(?:do|then|else|elif|if|while|until|!|time|command|builtin|noglob|exec)\s+|\w+=\S*\s+)*(\S+)")
EXTENDED = re.compile(r"\bsetopt\b[^\n#]*\b(?:extendedglob|extended_glob|EXTENDED_GLOB)\b|\bset\s+-o\s+extendedglob\b")
GH_CALL = re.compile(r"\bgh\s+([a-z][a-z-]*)(?:\s+([a-z][a-z-]*))?((?:[^\n;|&)]*))")
GH_FLAG = re.compile(r"(?:^|\s)(--[a-z][a-z-]*)")
# A $ followed by 0 or by {0, also with flags before the 0 (a flags group read to its first ")"); the one line
# allowed, and the marker it follows.
ZERO = re.compile(r"\$(?:\{(?:\([^)]*\))?[#^=~+]*)?0")
# A flags group read as zsh reads it: each of these flags takes a delimited argument (l and r up to three), whose
# delimiter is the next character, or one of ( [ { < closed by its partner; a ")" inside an argument does not end
# the group. Either end of a group, its first ")" or zsh's, followed by any of # ^ = ~ + and 0, is a finding.
FLAGS_OPEN = re.compile(r"\$\{\(")
DELIMITED, PAIRS = "gIjlrsZ_", {"(": ")", "[": "]", "{": "}", "<": ">"}
AFTER_FLAGS = re.compile(r"[#^=~+]*0")
# By token: a $, any run of these characters, then a 0 that no digit follows (zsh reads $=0y as $=0
# and y); a backslash-newline right after a $ and any run of the same characters; argv, or ${@ or ${* (after any
# flags) followed by : or [, which take an offset from $0; and eval as a word, looked for in eval_view(). A
# backslash-newline between a ${ and its } is found by continued_braces(); the P flag in a flags group, in lint().
TOKEN_ZERO = re.compile(r"\$[{()=~^#+!@*%:]*0(?![0-9])")
DOLLAR_CONTINUED = re.compile(r"\$[{()=~^#+!@*%:]*\\\n")
POSITIONAL = re.compile(r"(?<!\w)argv(?!\w)|\$\{(?:\([^}]*?\))?[#^=~+]*[@*][:\[]")
EVAL = re.compile(r"(?<![\w-])eval(?![\w-])")
SELF_LINE = "SELF=${0:A}"
MARKER = "# ==== common: from runsheet-skeleton.zsh ===="


def zsh_flags_end(text, start):
    """The offset after the ")" that ends the flags group opening at text[start] (the "(" right after "${"), as zsh
    reads it. None where the group meets a "}" first or never closes: zsh refuses those."""
    i = start + 1
    while i < len(text) and text[i] != "}":
        c = text[i]
        i += 1
        if c == ")":
            return i
        if c in DELIMITED:
            opener = None
            for _ in range(3 if c in "lr" else 1):
                if i >= len(text) or text[i] == "}" or (opener is not None and text[i] != opener):
                    break
                opener = text[i]
                close = text.find(PAIRS.get(opener, opener), i + 1)
                if close < 0 or "}" in text[i + 1:close]:
                    return None
                i = close + 1
    return None


def continued_braces(text):
    """The offset of each ${ that has a backslash-newline before its matching }, or before the text ends."""
    for m in re.finditer(r"\$\{", text):
        depth, i = 0, m.start() + 1
        while i < len(text):
            c = text[i]
            if c == "\\":
                if text.startswith("\\\n", i):
                    yield m.start()
                    break
                i += 2
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    break
            i += 1


def eval_view(text, join=True):
    """The text as eval is looked for in it, the whole text, comments and here-document bodies included: each quote
    character and backslash removed, and the $ of a $' or $" too; a doubled backslash is read as one escaped pair,
    which starts no backslash-newline. A backslash-newline is removed whole where join is true (zsh joins the lines
    there, outside a comment); where it is false, its newline is kept, as zsh keeps it in a comment. Returns the view
    and, for each of its characters, its offset in the text."""
    chars = [(c, i) for i, c in enumerate(text)]
    view, where, k = [], [], 0
    while k < len(chars):
        c = chars[k][0]
        after = chars[k + 1][0] if k + 1 < len(chars) else ""
        if c == "\\" and after == "\\":
            k += 2
            continue
        if c == "\\" and after == "\n":
            k += 2 if join else 1
            continue
        if c == "$" and after in ("'", '"'):
            k += 1
            continue
        if c in "'\"\\":
            k += 1
            continue
        view.append(c)
        where.append(chars[k][1])
        k += 1
    return "".join(view), where


def allowed_zero(text):
    """The offset of the one $ allowed: the SELF=${0:A} line right after the first common marker, where every line
    before that marker is blank or a comment (the shebang too). None where there is no such line."""
    offset = 0
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if line == MARKER:
            if i + 1 < len(lines) and lines[i + 1] == SELF_LINE:
                return offset + len(line) + 1 + len("SELF=")
            return None
        if line.strip() and not line.lstrip().startswith("#"):
            return None
        offset += len(line) + 1
    return None


class Context:
    def __init__(self, kind):
        self.kind, self.depth = kind, 0


def scan(text):
    """Return (code, carets): the text with every quoted or commented character blanked, and the offsets of each
    ^ that stands where zsh would read it as a pattern. Here-documents are blanked too."""
    code, carets, stack, i, n = list(text), [], [Context("code")], 0, len(text)
    heredocs = []

    def blank(a, b):
        for k in range(a, min(b, n)):
            if code[k] != "\n":
                code[k] = " "

    while i < n:
        c, top = text[i], stack[-1]
        if c == "\n" and heredocs and top.kind in ("code", "subst"):
            j = i + 1
            for term, strip in heredocs:
                while j < n:
                    k = text.find("\n", j)
                    k = n if k < 0 else k
                    line = text[j:k]
                    blank(j, k)
                    j = k + 1
                    if (line.lstrip("\t") if strip else line) == term:
                        break
            heredocs, i = [], j
            continue
        if top.kind in ("code", "subst"):
            if c == "\\":
                blank(i, i + 2)
                i += 2
            elif c == "'":
                stack.append(Context("sq"))
                blank(i, i + 1)
                i += 1
            elif c == '"':
                stack.append(Context("dq"))
                blank(i, i + 1)
                i += 1
            elif text.startswith("$'", i):
                stack.append(Context("ansi"))
                blank(i, i + 2)
                i += 2
            elif text.startswith("$((", i) or (text.startswith("((", i) and (i == 0 or text[i - 1] in " \t\n;&|")):
                stack.append(Context("arith"))
                i += 3 if c == "$" else 2
            elif text.startswith("$(", i):
                stack.append(Context("subst"))
                i += 2
            elif text.startswith("${", i):
                stack.append(Context("brace"))
                i += 2
            elif c == "`":
                if top is not stack[0] and getattr(top, "tick", False):
                    stack.pop()
                else:
                    ctx = Context("subst")
                    ctx.tick = True
                    stack.append(ctx)
                i += 1
            elif c == "(":
                top.depth += 1
                i += 1
            elif c == ")":
                if top.depth > 0:
                    top.depth -= 1
                elif len(stack) > 1 and top.kind == "subst":
                    stack.pop()
                i += 1
            elif c == "#" and (i == 0 or text[i - 1] in " \t\n;&|("):
                k = text.find("\n", i)
                k = n if k < 0 else k
                blank(i, k)
                i = k
            elif text.startswith("<<", i) and not text.startswith("<<<", i):
                m = re.match(r"<<(-?)\s*(['\"]?)([A-Za-z_][\w-]*)\2", text[i:])
                if m:
                    heredocs.append((m.group(3), bool(m.group(1))))
                    i += m.end()
                else:
                    i += 2
            else:
                if c == "^":
                    carets.append(i)
                i += 1
        elif top.kind == "sq":
            blank(i, i + 1)
            if c == "'":
                stack.pop()
            i += 1
        elif top.kind == "ansi":
            if c == "\\":
                blank(i, i + 2)
                i += 2
                continue
            blank(i, i + 1)
            if c == "'":
                stack.pop()
            i += 1
        elif top.kind == "dq":
            if c == "\\":
                blank(i, i + 2)
                i += 2
            elif c == '"':
                blank(i, i + 1)
                stack.pop()
                i += 1
            elif text.startswith("$((", i):
                stack.append(Context("arith"))
                i += 3
            elif text.startswith("$(", i):
                stack.append(Context("subst"))
                i += 2
            elif text.startswith("${", i):
                stack.append(Context("brace"))
                i += 2
            else:
                blank(i, i + 1)
                i += 1
        elif top.kind == "brace":
            if c == "}":
                stack.pop()
            elif c == "{":
                stack.append(Context("brace"))
            elif text.startswith("$(", i):
                stack.append(Context("subst"))
                i += 2
                continue
            elif c in "\"'":
                stack.append(Context("dq" if c == '"' else "sq"))
                blank(i, i + 1)
            i += 1
        elif top.kind == "arith":
            if c == "(":
                top.depth += 1
            elif text.startswith("))", i) and top.depth == 0:
                stack.pop()
                i += 2
                continue
            elif c == ")":
                top.depth -= 1
            i += 1
    return "".join(code), carets


def line_of(text, offset):
    return text.count("\n", 0, offset) + 1


def lint(path, gh=None):
    text = open(path, encoding="utf-8").read()
    lines = text.splitlines()
    code, carets = scan(text)
    found = []

    def say(offset_or_line, rule, is_line=False):
        number = offset_or_line if is_line else line_of(text, offset_or_line)
        found.append((number, rule, lines[number - 1].strip() if number <= len(lines) else ""))

    if EXTENDED.search(code):
        for offset in carets:
            say(offset, "caret")
    for m in ASSIGN.finditer(code):
        say(m.start(1), "special")
    for m in DECLARE.finditer(code):
        for name in m.group(1).split():
            if name in SPECIAL:
                say(m.start(1), "special")
    for m in FOR_VAR.finditer(code):
        say(m.start(1), "special")
    for number, line in enumerate(lines, 1):
        stripped_code = code.splitlines()[number - 1] if number <= len(code.splitlines()) else ""
        if re.search(r"\bread\b", stripped_code):
            for m in READ_VAR.finditer(line):
                if m.group(1) in SPECIAL:
                    say(number, "special", True)
    for m in REMOVE.finditer(code):
        say(m.start(), "rm")
    for m in PLACEHOLDER.finditer(text):
        say(m.start(), "placeholder")
    for m in GIT_IDENTITY.finditer(code):
        say(m.start(), "identity")
    for m in ZIPFILE.finditer(text):
        if not text[text.rfind("\n", 0, m.start()) + 1:m.start()].lstrip().startswith("#"):
            say(m.start(), "zip")
    if PIPEFAIL.search(code):
        for m in GREP_QUIET.finditer(code):
            options = m.group(1).split()
            if not any(o in ("--quiet", "--silent") or (not o.startswith("--") and "q" in o) for o in options):
                continue
            starts = [s.end() for s in SEPARATOR.finditer(code, 0, m.start())]
            first = LEADING.match(code, starts[-1] if starts else 0)
            if first and first.group(1).rsplit("/", 1)[-1] in FALLIBLE:
                say(m.start(), "pipefail")

    allowed = allowed_zero(text)
    zeros = []
    for m in ZERO.finditer(text):
        zeros.append(m.start())
    for m in FLAGS_OPEN.finditer(text):
        end = zsh_flags_end(text, m.end() - 1)
        if end is not None and AFTER_FLAGS.match(text, end) and m.start() not in zeros:
            zeros.append(m.start())
        first = text.find(")", m.end())
        group = text[m.end():first if first >= 0 else m.end()] + (text[m.end():end - 1] if end is not None else "")
        if "P" in group and m.start() not in zeros:
            zeros.append(m.start())
    tokens = [m.start() for m in TOKEN_ZERO.finditer(text)] + [m.start() for m in DOLLAR_CONTINUED.finditer(text)]
    tokens += list(continued_braces(text)) + [m.start() for m in POSITIONAL.finditer(text)]
    view, where = eval_view(text)
    tokens += [where[m.start()] for m in EVAL.finditer(view)]
    kept, kept_where = eval_view(text, join=False)
    tokens += [kept_where[m.start()] for m in EVAL.finditer(kept)]
    for start in tokens:
        if start not in zeros:
            zeros.append(start)
    for start in sorted(zeros):
        if start == allowed:
            continue
        say(start, "argzero")

    bodies, checkers = [], set(IDENT_CALL)
    for m in re.finditer(r"(?m)^[ \t]*(\w+)[ \t]*\(\)[ \t]*\{", code):
        depth, k = 0, m.end() - 1
        while k < len(code):
            depth += {"{": 1, "}": -1}.get(code[k], 0)
            if depth == 0:
                break
            k += 1
        bodies.append((m.start(), k))
        body = code[m.end():k] + text[m.end():k]
        if any(re.search(r"\b" + c + r"\b", body) for c in IDENT_CALL) or INLINE_IDENT.search(text[m.end():k]):
            checkers.add(m.group(1))

    def called(offset):
        return not any(a <= offset <= b for a, b in bodies)

    checks = [m.start() for m in re.finditer(r"\b(?:" + "|".join(sorted(checkers)) + r")\b(?!\s*\(\))", code)
              if called(m.start())]
    checks += [m.start() for m in INLINE_IDENT.finditer(text) if called(m.start())]
    asks = [m.start() for m in QUESTION.finditer(code) if called(m.start())]
    pushes = [m.start() for m in PUSH.finditer(code) if called(m.start())]
    forges = sorted({m.start() for m in FORGE.finditer(code) if called(m.start())})
    last = -1
    for offset in pushes:
        if not any(last < c < offset for c in checks):
            say(offset, "push")
        last = offset
    last = -1
    for offset in forges:
        if not any(last < a < offset for a in asks):
            say(offset, "question")
        last = offset

    if gh:
        seen = set()
        for m in GH_CALL.finditer(code):
            command, sub, rest = m.group(1), m.group(2) or "", m.group(3)
            words = [command] + ([sub] if sub and not sub.startswith("-") else [])
            flags = [f for f in GH_FLAG.findall(" " + rest) if f != "--help"]
            key = (tuple(words), tuple(flags))
            if key in seen or not flags:
                continue
            seen.add(key)
            run = subprocess.run([gh] + words + ["--help"], capture_output=True, text=True, encoding="utf-8", errors="replace")
            help_text = run.stdout + run.stderr
            for flag in flags:
                if not re.search(r"(?<![\w-])" + re.escape(flag) + r"(?![\w-])", help_text):
                    found.append((line_of(text, m.start()), "gh", " ".join(["gh"] + words) + " has no " + flag))

    for number, rule, line in sorted(set(found)):
        print("{}:{}: {}: {}".format(path, number, rule, line))
    return 1 if found else 0


def main(argv):
    if not argv or argv[0].startswith("-"):
        print("usage: python3 -B -I lint-runsheet.py <sheet> [--gh <the gh program>]", file=sys.stderr)
        return 2
    gh = None
    if "--gh" in argv:
        i = argv.index("--gh")
        if i + 1 >= len(argv) or not argv[i + 1].strip():
            print("lint-runsheet: --gh needs a non-empty gh program path (install gh before running forge checks)", file=sys.stderr)
            return 2
        gh = argv[i + 1]
    status = lint(argv[0], gh)
    if status == 0:
        print("lint-runsheet: no finding in " + argv[0])
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
