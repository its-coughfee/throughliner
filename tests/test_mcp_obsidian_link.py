#!/usr/bin/env python3
"""Regression test for mcp/server.py's obsidian_link tool.

Host-only dev artifact — not shipped in the plugin package.

Run:  py tests/test_mcp_obsidian_link.py

No test framework, matching the suites alongside it.

Why this exists ([obsidian-phone-link-for-handed-over-files]): a file handed
over in a project inside an Obsidian vault carries a second link, an ordinary
web link to a go-between page, which opens the file in Obsidian on the phone.
The tool builds that link from the project CLAUDE.md's `Obsidian vault:` line
and the folder holding `.obsidian`, and refuses, saying which, where the line
is missing, no vault root is found, or the file sits outside the vault.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.parse

for _stream in (sys.stderr, sys.stdout):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError, OSError):
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER = os.path.join(ROOT, "plugin", "throughliner", "mcp", "server.py")
PAGE = "https://its-coughfee.github.io/throughliner/open/"

failures = []


def check(name, condition, detail=""):
    if condition:
        print("  ok   " + name)
    else:
        print("  FAIL " + name + ("\n       " + detail if detail else ""))
        failures.append(name)


def rpc(cwd, method, params):
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": method, "params": params},
    ]
    payload = "".join(json.dumps(r, ensure_ascii=False) + "\n"
                      for r in requests).encode("utf-8")
    env = dict(os.environ)
    env["THROUGHLINER_PROJECT_ROOT"] = cwd
    proc = subprocess.run([sys.executable, SERVER], input=payload, cwd=cwd,
                          capture_output=True, env=env, timeout=60)
    if proc.returncode != 0:
        raise AssertionError("server exited %d\nstderr: %r"
                             % (proc.returncode, proc.stderr))
    for line in proc.stdout.decode("utf-8").splitlines():
        if line.strip():
            message = json.loads(line)
            if message.get("id") == 2:
                return message
    return {}


def link(cwd, path):
    answer = rpc(cwd, "tools/call",
                 {"name": "obsidian_link", "arguments": {"path": path}})
    return answer.get("result", {}).get("content", [{}])[0].get("text", "")


def project(base, claude_md):
    d = os.path.join(base, "Projects", "My project")
    os.makedirs(d)
    with open(os.path.join(d, "SPEC.md"), "w", encoding="utf-8") as f:
        f.write("# SPEC\n")
    with open(os.path.join(d, "CLAUDE.md"), "w", encoding="utf-8") as f:
        f.write(claude_md)
    return d


def parts(text):
    """(vault, file) decoded from the part after `#`."""
    query = urllib.parse.parse_qs(text.split("#", 1)[1], keep_blank_values=True)
    return query["vault"][0], query["file"][0]


print("test_mcp_obsidian_link")

# A vault: the folder holding `.obsidian`, with the project two levels down.
vault = tempfile.mkdtemp(prefix="obsidian-link-")
os.makedirs(os.path.join(vault, ".obsidian"))
d = project(vault, "# CLAUDE.md\n\nObsidian vault: My Vault\n")

listed = rpc(d, "tools/list", {})
names = [t["name"] for t in listed.get("result", {}).get("tools", [])]
check("the server lists the obsidian_link tool", "obsidian_link" in names,
      repr(names))

text = link(d, "QUEUE.md")
check("a file inside the vault gets a link to the go-between page",
      text.startswith(PAGE + "#vault=") and "\n" not in text.strip(), text)
check("the vault's name and the path from the vault root are carried",
      text.startswith(PAGE) and parts(text) == ("My Vault", "Projects/My project/QUEUE.md"),
      text)
check("spaces are percent-encoded, so nothing in the link breaks it",
      " " not in text and "My%20Vault" in text
      and "Projects%2FMy%20project%2FQUEUE.md" in text, text)

text = link(d, os.path.join("temp", "a draft with spaces.md"))
check("a path with spaces, to a file not yet written, gets its link",
      text.startswith(PAGE)
      and parts(text)[1] == "Projects/My project/temp/a draft with spaces.md", text)

text = link(d, os.path.join(d, "LOG", "index.md"))
check("an absolute path inside the vault is taken",
      text.startswith(PAGE) and parts(text)[1] == "Projects/My project/LOG/index.md",
      text)

outside = tempfile.mkdtemp(prefix="obsidian-outside-")
text = link(d, os.path.join(outside, "notes.md"))
check("a file outside the vault is refused, saying so",
      text.startswith("Refused") and "outside the Obsidian vault" in text, text)
text = link(d, os.path.join("..", "..", "..", "elsewhere.md"))
check("a relative path climbing out of the vault is refused",
      text.startswith("Refused") and "outside the Obsidian vault" in text, text)
shutil.rmtree(outside, ignore_errors=True)

with open(os.path.join(d, "CLAUDE.md"), "w", encoding="utf-8") as f:
    f.write("# CLAUDE.md\n\nA project with no vault line.\n")
text = link(d, "QUEUE.md")
check("a project with no `Obsidian vault:` line is refused, saying so",
      text.startswith("Refused") and "`Obsidian vault:` line" in text, text)

with open(os.path.join(d, "CLAUDE.md"), "w", encoding="utf-8") as f:
    f.write("# CLAUDE.md\n\n- **Obsidian vault:** `Desktop`\n")
text = link(d, "QUEUE.md")
check("a bulleted, bolded line with the name in backticks is read",
      text.startswith(PAGE) and parts(text)[0] == "Desktop", text)
shutil.rmtree(vault, ignore_errors=True)

# No `.obsidian` folder anywhere above the project.
bare = tempfile.mkdtemp(prefix="obsidian-novault-")
d = project(bare, "# CLAUDE.md\n\nObsidian vault: My Vault\n")
text = link(d, "QUEUE.md")
# The system temp folder could itself sit inside a vault on some machine;
# the case is asserted only where it does not.
above, has_vault = d, False
while True:
    if os.path.isdir(os.path.join(above, ".obsidian")):
        has_vault = True
        break
    parent = os.path.dirname(above)
    if parent == above:
        break
    above = parent
if has_vault:
    print("  (the temp folder sits inside a vault — the no-vault case is skipped)")
else:
    check("no `.obsidian` folder above the project is refused, saying so",
          text.startswith("Refused") and "`.obsidian`" in text, text)
shutil.rmtree(bare, ignore_errors=True)

print()
if failures:
    print("%d failure(s):" % len(failures))
    for name in failures:
        print("  " + name)
    sys.exit(1)
print("all cases passed")
