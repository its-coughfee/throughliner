#!/usr/bin/env python3
"""The opening runs no rule-checks script and prints no board line.

Host-only dev artifact — not shipped in the plugin package.

Run:  py tests/test_session_start_rule_checks_line.py

The plugin once looked for a project's own `rule_signals.py` and printed a
board from it; that branch served one project and was removed. A script by
that name in a project is the project's own business: the opening neither
runs it nor mentions it.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "plugin", "throughliner", "hooks", "session_start.py")

STUB = ("import sys\n"
        "sys.stdout.write('[FIRING] example-slug: a stub signal\\n')\n")

_failures = []


def check(name, condition, detail=""):
    if condition:
        print("  ok   " + name)
    else:
        print("  FAIL " + name + ("\n       " + detail if detail else ""))
        _failures.append(name)


def project(script_rel=None):
    d = tempfile.mkdtemp(prefix="rule-checks-line-")
    with open(os.path.join(d, "SPEC.md"), "w", encoding="utf-8") as f:
        f.write("# SPEC\n")
    with open(os.path.join(d, "QUEUE.md"), "w", encoding="utf-8") as f:
        f.write("# QUEUE\n\n## Processed\n\n"
                "--- Cleared to run above this line ---\n\n## Unprocessed\n")
    if script_rel:
        path = os.path.join(d, *script_rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(STUB)
    return d


def opening(cwd):
    payload = {"cwd": cwd, "session_id": "rule-checks-line-session"}
    proc = subprocess.run([sys.executable, HOOK], input=json.dumps(payload),
                          capture_output=True, text=True, encoding="utf-8",
                          cwd=cwd, timeout=120)
    return proc.stdout


def main():
    print("test_session_start_rule_checks_line")

    for rel in ("method/rule_signals.py", "workshop/resources/rule_signals.py",
                None):
        d = project(rel)
        out = opening(d)
        check("no board line with %s" % (rel or "no script"),
              "Rule-lifecycle board" not in out and "example-slug" not in out,
              out[-600:])
        shutil.rmtree(d, ignore_errors=True)

    if _failures:
        print(f"\n{len(_failures)} FAILURE(S)")
        return 1
    print("\nall passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
