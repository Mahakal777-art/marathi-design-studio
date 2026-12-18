#!/usr/bin/env python3
"""Validate every current static-pattern finding against the reviewed handover table."""
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(".")
REPORT = Path("evidence/security-audit/static-pattern-review.json")
ROW = re.compile(
    r"^\|\s*`(?P<location>[^\`]+)`\s*\|\s*`(?P<pattern>[^\`]+)`\s*\|\s*"
    r"(?P<classification>SAFE|FIX|ACCEPTED RISK)\s*\|\s*"
    r"(?P<reason>.*?)\s*\|\s*(?P<priority>Low|Medium|High|Info)\s*\|$"
)

def parse_dispositions(markdown):
    result = {}
    for line in markdown.splitlines():
        match = ROW.fullmatch(line.strip())
        if not match:
            continue
        location = match.group("location")
        if ":" not in location:
            raise ValueError(f"Invalid disposition location: {location}")
        file_name, number = location.rsplit(":", 1)
        key = (file_name, int(number), match.group("pattern"))
        if key in result:
            raise ValueError(f"Duplicate disposition: {key}")
        reason = match.group("reason").strip()
        if not reason:
            raise ValueError(f"Empty disposition reason: {key}")
        result[key] = {
            "classification": match.group("classification"),
            "disposition": reason,
            "priority": match.group("priority"),
        }
    return result

def validate(findings, markdown, root=ROOT):
    dispositions = parse_dispositions(markdown)
    matched = set()
    for finding in findings:
        key = (finding["file"], int(finding["line"]), finding["pattern"])
        disposition = dispositions.get(key)
        if disposition is None:
            raise ValueError(f"Undispositioned static pattern: {key}")
        source_path = root / finding["file"]
        source = source_path.read_text(encoding="utf-8").splitlines()
        line = int(finding["line"])
        if line < 1 or line > len(source) or finding["pattern"] not in source[line - 1]:
            raise ValueError(f"Source changed since disposition: {key}")
        finding.update(disposition)
        finding["manual_validation"] = "REVIEWED"
        matched.add(key)
    extras = sorted(set(dispositions) - matched)
    if extras:
        raise ValueError(f"Stale dispositions not present in current scan: {extras}")
    return len(matched)

def main():
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    handover_path = Path("docs/EXECUTION_HANDOVER.md")
    markdown = handover_path.read_text(encoding="utf-8")
    findings = report.get("findings", [])
    reviewed = validate(findings, markdown)

    # Negative regression: a temporary copy with one real disposition removed must fail.
    first = findings[0]
    first_key = (first["file"], int(first["line"]), first["pattern"])
    escaped_file = re.escape(first_key[0])
    escaped_pattern = re.escape(first_key[2])
    target = re.compile(
        r"^\|\s*`" + escaped_file + r":" + str(first_key[1]) +
        r"`\s*\|\s*`" + escaped_pattern + r"`.*$",
        re.MULTILINE,
    )
    reduced, count = target.subn("", markdown, count=1)
    if count != 1:
        raise SystemExit("Negative test setup failed: could not remove exactly one disposition row")
    with tempfile.TemporaryDirectory(prefix="mds-disposition-negative-") as temp_dir:
        temp_copy = Path(temp_dir) / "EXECUTION_HANDOVER.md"
        temp_copy.write_text(reduced, encoding="utf-8")
        try:
            validate(findings, temp_copy.read_text(encoding="utf-8"))
        except ValueError as error:
            if "Undispositioned static pattern" not in str(error):
                raise SystemExit(f"Negative test failed for an unexpected reason: {error}")
        else:
            raise SystemExit("Negative test failed: validator accepted a missing disposition")

    report["reviewed_count"] = reviewed
    report["undispositioned_count"] = len(findings) - reviewed
    report["negative_test"] = "PASS: temporary handover copy missing one disposition was rejected"
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Reviewed {reviewed} current source matches; undispositioned={len(findings) - reviewed}")
    print("Negative validator regression: PASS")

if __name__ == "__main__":
    main()
