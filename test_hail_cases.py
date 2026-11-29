import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


HERE = Path(__file__).resolve().parent


def _shell():
    if os.name == "nt":
        git = shutil.which("git")
        if git:
            # Git for Windows keeps its POSIX shell outside the cmd folder on PATH.
            for root in list(Path(git).resolve().parents)[:3]:
                for relative in ("bin/sh.exe", "usr/bin/sh.exe"):
                    candidate = root / relative
                    if candidate.is_file():
                        return str(candidate)
        return None
    return shutil.which("sh")


def main():
    requested = os.environ.get("HAIL_BIN")
    hail = shutil.which(requested or "hail")
    if not hail:
        print("FAIL: hail program not found: " + ("HAIL_BIN=" + requested if requested else "hail on PATH"))
        return 1
    shell = _shell()
    if not shell:
        print("FAIL: POSIX shell not found" + (" in Git for Windows" if os.name == "nt" else " on PATH"))
        return 1
    command = [shell, "hail_cases.sh", "plugins/hail/skills", Path(hail).resolve().as_posix()]
    environment = os.environ.copy()
    if os.name == "nt" and environment.get("TMPDIR"):
        environment["TMPDIR"] = Path(environment["TMPDIR"]).resolve().as_posix()
    try:
        result = subprocess.run(command, cwd=HERE, env=environment, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    except OSError as error:
        print("FAIL: could not run the hail cases: " + str(error))
        return 1
    print(result.stdout, end="")
    lines = result.stdout.splitlines()
    summary = lines[-1] if lines else ""
    if result.returncode != 0 or re.fullmatch(r"15 cases, 0 failed(?:, with .+)?", summary) is None:
        print("FAIL: hail cases must exit 0 and report 15 cases, 0 failed; exit " + str(result.returncode))
        return 1
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
