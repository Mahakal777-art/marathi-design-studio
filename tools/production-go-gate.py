#!/usr/bin/env python3
"""Fail-closed MDS production GO gate for acceptance and owner policy decisions."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRACEABILITY = ROOT / "docs" / "A001-A127-TRACEABILITY.md"
OWNER_DECISIONS = ROOT / "docs" / "OWNER-DECISION-SHEET.md"
EXPECTED_IDS = tuple(f"A{i:03d}" for i in range(1, 128))
REQUIRED_DECISIONS = (
    "Refund / reversal",
    "Retention / deletion",
    "Customer support contact",
    "Pricing / plan terms",
)
UNDECIDED_VALUES = {
    "", "not decided", "not decided.", "tbd", "pending", "not approved",
    "to be decided", "unknown", "—", "-"
}


def parse_acceptance_rows(markdown: str) -> tuple[dict[str, str], list[str]]:
    states: dict[str, str] = {}
    duplicates: list[str] = []
    for line in markdown.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not cells or not re.fullmatch(r"A\d{3}", cells[0]):
            continue
        criterion = cells[0]
        if criterion in states:
            duplicates.append(criterion)
            continue
        states[criterion] = cells[-1].strip().upper() if len(cells) > 1 else ""
    return states, duplicates


def parse_owner_decisions(markdown: str) -> tuple[str, dict[str, str]]:
    status = ""
    for line in markdown.splitlines():
        match = re.match(r"^\*\*Status:\s*(.*?)\*\*\s*$", line.strip(), re.IGNORECASE)
        if match:
            status = match.group(1).strip()
            break

    decisions: dict[str, str] = {}
    for line in markdown.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        label = cells[0].strip("* ").strip()
        if label in REQUIRED_DECISIONS:
            decisions[label] = cells[-1].strip().strip("* ").strip()
    return status, decisions


def evaluate_readiness(traceability_markdown: str, owner_markdown: str) -> dict:
    states, duplicates = parse_acceptance_rows(traceability_markdown)
    owner_status, decisions = parse_owner_decisions(owner_markdown)

    expected = set(EXPECTED_IDS)
    observed = set(states)
    missing = sorted(expected - observed)
    unexpected = sorted(observed - expected)
    blocked = sorted(criterion for criterion, state in states.items() if state != "PASS")
    undecided = {
        label: value
        for label, value in decisions.items()
        if value.strip().lower() in UNDECIDED_VALUES
    }
    missing_decisions = [label for label in REQUIRED_DECISIONS if label not in decisions]
    blockers: list[str] = []

    if missing:
        blockers.append("Acceptance register is incomplete: " + ", ".join(missing))
    if unexpected:
        blockers.append("Acceptance register has unexpected IDs: " + ", ".join(unexpected))
    if duplicates:
        blockers.append("Acceptance register contains duplicate IDs: " + ", ".join(sorted(set(duplicates))))
    if blocked:
        blockers.append("Acceptance criteria are not all PASS: " + ", ".join(blocked))
    if not owner_status.upper().startswith("APPROVED") or owner_status.upper().startswith("NOT APPROVED"):
        blockers.append("Owner decision sheet status is not APPROVED.")
    if missing_decisions:
        blockers.append("Owner decisions are missing: " + ", ".join(missing_decisions))
    if undecided:
        blockers.append("Owner decisions remain undecided: " + ", ".join(undecided))

    return {
        "status": "GO" if not blockers else "NO-GO",
        "acceptance": {
            "expected_count": len(EXPECTED_IDS),
            "observed_count": len(states),
            "pass_count": sum(state == "PASS" for state in states.values()),
            "not_pass_ids": blocked,
            "missing_ids": missing,
            "unexpected_ids": unexpected,
            "duplicate_ids": sorted(set(duplicates)),
        },
        "owner_decisions": {
            "status": owner_status,
            "required_count": len(REQUIRED_DECISIONS),
            "recorded_count": len(decisions),
            "undecided": undecided,
            "missing": missing_decisions,
        },
        "blockers": blockers,
    }


def main() -> int:
    if not TRACEABILITY.is_file() or not OWNER_DECISIONS.is_file():
        print("NO-GO: required acceptance or owner-decision document is missing.", file=sys.stderr)
        return 1
    report = evaluate_readiness(
        TRACEABILITY.read_text(encoding="utf-8"),
        OWNER_DECISIONS.read_text(encoding="utf-8"),
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "GO" else 1


if __name__ == "__main__":
    raise SystemExit(main())
