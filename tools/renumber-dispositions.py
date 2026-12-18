#!/usr/bin/env python3
"""Renumber disposition rows after inserted or removed lines, using difflib against a base commit."""
import difflib
import re
import subprocess
import sys
from pathlib import Path

BASE = "c2f7003"
HANDOVER = Path("docs/EXECUTION_HANDOVER.md")
row = re.compile(r"^\|\s*`(?P<file>[^`:]+):(?P<line>\d+)`\s*\|\s*`(?P<pattern>[^`]+)`\s*\|")

def base_lines(name):
    result = subprocess.run(["git", "show", f"{BASE}:{name}"], capture_output=True)
    if result.returncode != 0:
        return None
    return result.stdout.decode("utf-8", "replace").replace("\r\n", "\n").splitlines()

matchers = {}
def shift(name, old_line):
    if name not in matchers:
        old = base_lines(name)
        if old is None:
            matchers[name] = None
        else:
            current = Path(name).read_text(encoding="utf-8").replace("\r\n", "\n").splitlines()
            matchers[name] = difflib.SequenceMatcher(a=old, b=current, autojunk=False)
    matcher = matchers[name]
    if matcher is None:
        return old_line
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal" and i1 + 1 <= old_line <= i2:
            return j1 + (old_line - i1)
    return None

text = HANDOVER.read_text(encoding="utf-8")
lines = text.splitlines()
changed = 0
for index, line in enumerate(lines):
    match = row.match(line.strip())
    if not match:
        continue
    name, old = match.group("file"), int(match.group("line"))
    pattern = match.group("pattern")
    current = Path(name).read_text(encoding="utf-8").replace("\r\n", "\n").splitlines()
    if 0 < old <= len(current) and pattern in current[old - 1]:
        continue  # already points at the live line
    new = shift(name, old)
    if new is None:
        print("UNMAPPED", name, old, match.group("pattern"), file=sys.stderr)
        continue
    if new != old:
        lines[index] = f"| `{name}:{new}`" + line.strip()[len(f"| `{name}:{old}`"):]
        changed += 1
HANDOVER.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("renumbered_rows=", changed)
