#!/usr/bin/env python3
"""session_start.py's opening names a nested project's inner repository whose
`.gitignore` lacks `temp/` — report only.

Run: py tests/test_session_start_inner_ignore_temp.py
(Plain script, never pytest — see CLAUDE.md's scripting constraints.)

[private-file-written-into-public-inner-repository]: setup wrote `temp/` into
the outer `.gitignore` only, so a private file placed in the inner
repository's temp folder showed as an untracked file of a repository that may
go public.
"""

import importlib.util
import os
import shutil
import sys
import tempfile

for _stream in (sys.stderr, sys.stdout):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError, OSError):
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "plugin", "throughliner", "hooks", "session_start.py")

_spec = importlib.util.spec_from_file_location("session_start", HOOK)
hook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hook)

failures = []


def check(label, ok, detail=""):
    print(("  PASS  " if ok else "  FAIL  ") + label + ("" if ok else f" — {detail}"))
    if not ok:
        failures.append(label)


def write(d, rel, text):
    path = os.path.join(d, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read(d):
    return hook._inner_repositories_missing_temp_ignore(d)


print("test_session_start_inner_ignore_temp")

d = tempfile.mkdtemp(prefix="inner-ignore-")
os.makedirs(os.path.join(d, "product", ".git"))

write(d, "product/.gitignore", "node_modules/\ntemp/\n")
check("an inner with the line is silent", read(d) == [], repr(read(d)))

write(d, "product/.gitignore", "node_modules/\n")
check("an inner without the line is named", read(d) == ["product"], repr(read(d)))

with open(os.path.join(d, "product", ".gitignore"), "wb") as f:
    f.write(b"\xef\xbb\xbftemp/\n")
check("a byte-order mark does not hide the line", read(d) == [], repr(read(d)))

os.remove(os.path.join(d, "product", ".gitignore"))
check("an inner with no .gitignore is named", read(d) == ["product"], repr(read(d)))

os.makedirs(os.path.join(d, "product", "temp"))
check("named whether or not a temp folder is present",
      read(d) == ["product"], repr(read(d)))

write(d, "product/QUEUE.md", "# QUEUE\n")
check("a subfolder holding QUEUE.md is passed over", read(d) == [], repr(read(d)))
shutil.rmtree(d, ignore_errors=True)

d = tempfile.mkdtemp(prefix="inner-ignore-")
os.makedirs(os.path.join(d, "notes"))
write(d, "QUEUE.md", "# QUEUE\n")
check("a project with no inner is silent", read(d) == [], repr(read(d)))
shutil.rmtree(d, ignore_errors=True)

if failures:
    print(f"\n{len(failures)} FAILED")
    sys.exit(1)
print("\nall passed")
