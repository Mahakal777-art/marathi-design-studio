#!/usr/bin/env python3
"""Local copy of the security-audit static pattern scan, for disposition upkeep."""
import json, re, sys
from pathlib import Path

PATTERNS = {
    "eval(": "dynamic evaluation",
    "new Function": "dynamic function construction",
    ".innerHTML": "HTML string insertion",
    "insertAdjacentHTML": "HTML string insertion",
    "document.write": "document write",
    "XMLHttpRequest": "network request",
    "fetch(": "network request",
    "WebSocket": "socket connection",
    "sendBeacon": "beacon transmission",
}
ROW = re.compile(
    r"^\|\s*`(?P<location>[^`]+)`\s*\|\s*`(?P<pattern>[^`]+)`\s*\|\s*"
    r"(?P<classification>SAFE|FIX|ACCEPTED RISK)\s*\|\s*"
    r"(?P<reason>.*?)\s*\|\s*(?P<priority>Low|Medium|High|Info)\s*\|$"
)

findings = []
for path in sorted(Path(".").rglob("*")):
    if not path.is_file() or path.suffix not in {".js", ".mjs", ".html"}:
        continue
    if any(part in {".git", "node_modules", "test-results", ".wrangler"} for part in path.parts):
        continue
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (UnicodeError, OSError):
        continue
    for number, line in enumerate(lines, 1):
        for needle in PATTERNS:
            if needle in line:
                findings.append({"file": path.as_posix(), "line": number, "pattern": needle,
                                 "source_line": line.strip()[:120]})

markdown = Path("docs/EXECUTION_HANDOVER.md").read_text(encoding="utf-8")
dispositions = {}
for line in markdown.splitlines():
    m = ROW.fullmatch(line.strip())
    if m:
        file_name, number = m.group("location").rsplit(":", 1)
        dispositions[(file_name, int(number), m.group("pattern"))] = True

current = {(f["file"], f["line"], f["pattern"]) for f in findings}
missing = [k for k in sorted(current) if k not in dispositions]
stale = [k for k in sorted(dispositions) if k not in current]
print("findings:", len(findings), "dispositions:", len(dispositions))
print("MISSING (need new rows):")
for k in missing:
    src = next(f["source_line"] for f in findings if (f["file"], f["line"], f["pattern"]) == k)
    print(" ", k, "|", src)
print("STALE (rows to remove/renumber):")
for k in stale:
    print(" ", k)
if "--write" in sys.argv:
    Path("evidence/security-audit/static-pattern-review.json").write_text(
        json.dumps({"patterns": list(PATTERNS), "finding_count": len(findings), "findings": findings},
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote evidence/security-audit/static-pattern-review.json")
