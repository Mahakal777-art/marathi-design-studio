#!/usr/bin/env python3
"""Reproduce the CI static-pattern scan locally so dispositions can be validated."""
import json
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

findings = []
for path in sorted(Path(".").rglob("*")):
    if not path.is_file() or path.suffix not in {".js", ".mjs", ".html"}:
        continue
    if any(part in {".git", "node_modules", ".wrangler", "test-results"} for part in path.parts):
        continue
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (UnicodeError, OSError):
        continue
    for number, line in enumerate(lines, 1):
        for needle, label in PATTERNS.items():
            if needle in line:
                findings.append({
                    "file": str(path).replace("\\", "/"),
                    "line": number,
                    "pattern": needle,
                    "classification": label,
                    "source_line": line.strip()[:500],
                    "manual_validation": "PENDING",
                })

report = {"target_commit": "local", "patterns": list(PATTERNS), "finding_count": len(findings), "findings": findings}
Path("evidence/security-audit/static-pattern-review.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
print("static_pattern_matches=", len(findings))
