#!/usr/bin/env python3
"""Both hooks read a build run's own items off its working file.

Run: py tests/test_working_file_ticked_slugs.py
(Plain script, never pytest — see CLAUDE.md's scripting constraints.)

[lint-misses-run-ticked-slugs-unbracketed-in-working-file]: the working file
`build_open` writes names each item unbracketed, on its `Run:` line
(`build <slug>, …`) and its Entries lines (`- build — <slug> — <text>`), and
`build_tick` writes `Depth: <slug> — short`. `_slugs_ticked_in_working_file`
in post_tool_use.py and in stop.py collected bracketed slugs only, so the
queue check named a blocker the same run had just ticked as missing.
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
HOOKS = os.path.join(ROOT, "plugin", "throughliner", "hooks")


def load(name):
    spec = importlib.util.spec_from_file_location(
        name + "_ticked", os.path.join(HOOKS, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


post_tool_use = load("post_tool_use")
stop = load("stop")
READERS = (("post_tool_use", post_tool_use._slugs_ticked_in_working_file),
           ("stop", stop._slugs_ticked_in_working_file))

failures = []


def check(label, ok, detail=""):
    print(("  PASS  " if ok else "  FAIL  ") + label + ("" if ok else f" — {detail}"))
    if not ok:
        failures.append(label)


SESSION = "ticked-slugs-suite"

# The shapes `build_open` and `build_tick` write, with one bracketed citation
# in a run-level line and one single-word slug.
WORKING = """# Active Build

Run: build alpha-item, [audit] beta-review, build solo

Entries:
- build — alpha-item — The first thing built
- [audit] — beta-review — A review pass
- build — solo — A one-word slug

Index entry candidates:
- alpha.md — reworded

Run-level:
- Capture filed: [gamma-noticed], seen mid-run.

Files:
- alpha.md

Progress:
- [x] The first thing built — done, confirmed
Depth: alpha-item — short
Bears on: alpha-item — none found

Changes:
- alpha.md: reworded
"""

print("test_working_file_ticked_slugs")
d = tempfile.mkdtemp(prefix="ticked-slugs-")
with open(os.path.join(d, "_build-%s.md" % SESSION), "w", encoding="utf-8") as f:
    f.write(WORKING)

for name, reader in READERS:
    got = reader(d, SESSION)
    check(f"{name}: every item's slug is read off the Run and Entries lines",
          {"alpha-item", "beta-review", "solo"} <= got, repr(sorted(got)))
    check(f"{name}: a bracketed citation still counts",
          "gamma-noticed" in got, repr(sorted(got)))
    check(f"{name}: the tick mark and the flavor tag are not slugs",
          "x" not in got and "audit" not in got and "build" not in got,
          repr(sorted(got)))

# A file carrying only a Depth line names its item.
with open(os.path.join(d, "_build-%s.md" % SESSION), "w", encoding="utf-8") as f:
    f.write("# Active Build\n\nProgress:\nDepth: delta-thing — full, reasoning contested\n")
for name, reader in READERS:
    check(f"{name}: a Depth line names its item",
          reader(d, SESSION) == {"delta-thing"}, repr(reader(d, SESSION)))

with open(os.path.join(d, "_build-%s.md" % SESSION), "w", encoding="utf-8") as f:
    f.write("")
for name, reader in READERS:
    check(f"{name}: an empty file yields an empty set", reader(d, SESSION) == set())
os.remove(os.path.join(d, "_build-%s.md" % SESSION))
for name, reader in READERS:
    check(f"{name}: a missing file yields an empty set", reader(d, SESSION) == set())
    check(f"{name}: no session id yields an empty set", reader(d, "") == set())
shutil.rmtree(d, ignore_errors=True)

if failures:
    print(f"\n{len(failures)} FAILED")
    sys.exit(1)
print("\nall passed")
