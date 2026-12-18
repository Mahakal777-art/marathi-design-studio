#!/usr/bin/env python3
"""Fail-closed MDS free-public-launch GO gate; commercial payments remain separately gated."""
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
    "Pricing / plan terms",
)
SUPPORT_DECISION = "Customer support contact"
ACCEPTED_RISK_STATUS = "OWNER-ACCEPTED RISK"
ACCEPTED_RISK_IDS = {"A068", "A115"}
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
        if label in (*REQUIRED_DECISIONS, SUPPORT_DECISION):
            decisions[label] = cells[-1].strip().strip("* ").strip()
    return status, decisions


def evaluate_readiness(traceability_markdown: str, owner_markdown: str) -> dict:
    states, duplicates = parse_acceptance_rows(traceability_markdown)
    owner_status, decisions = parse_owner_decisions(owner_markdown)

    expected = set(EXPECTED_IDS)
    observed = set(states)
    missing = sorted(expected - observed)
    unexpected = sorted(observed - expected)
    accepted_risks = sorted(
        criterion for criterion, state in states.items()
        if state == ACCEPTED_RISK_STATUS
    )
    invalid_risks = sorted(set(accepted_risks) - ACCEPTED_RISK_IDS)
    not_pass = sorted(
        criterion for criterion, state in states.items()
        if state != "PASS" and not (
            state == ACCEPTED_RISK_STATUS and criterion in ACCEPTED_RISK_IDS
        )
    )
    undecided = {
        label: value
        for label, value in decisions.items()
        if label in REQUIRED_DECISIONS and value.strip().lower() in UNDECIDED_VALUES
    }
    missing_decisions = [label for label in REQUIRED_DECISIONS if label not in decisions]
    blockers: list[str] = []

    if missing:
        blockers.append("Acceptance register is incomplete: " + ", ".join(missing))
    if unexpected:
        blockers.append("Acceptance register has unexpected IDs: " + ", ".join(unexpected))
    if duplicates:
        blockers.append("Acceptance register contains duplicate IDs: " + ", ".join(sorted(set(duplicates))))
    if not_pass:
        blockers.append("Acceptance criteria are neither PASS nor an allowed owner-accepted risk: " + ", ".join(not_pass))
    if invalid_risks:
        blockers.append("Owner-accepted risk is not permitted for: " + ", ".join(invalid_risks))
    normalized_status = owner_status.upper()
    if not normalized_status.startswith("APPROVED FOR FREE PUBLIC LAUNCH"):
        blockers.append("Owner decision sheet does not approve the free public launch.")
    if missing_decisions:
        blockers.append("Free-launch owner decisions are missing: " + ", ".join(missing_decisions))
    if undecided:
        blockers.append("Free-launch owner decisions remain undecided: " + ", ".join(undecided))

    support = decisions.get(SUPPORT_DECISION, "")
    support_unconfigured = (
        not support
        or support.strip().lower() in UNDECIDED_VALUES
        or "not configured" in support.lower()
        or "unconfigured" in support.lower()
    )
    commercial_blockers = []
    if support_unconfigured:
        commercial_blockers.append(
            "Official customer-support contact is not configured; commercial payments remain on HOLD."
        )
    commercial_blockers.append(
        "Initial launch pricing is free; paid pricing and tax terms require a later owner approval."
    )

    return {
        "status": "GO" if not blockers else "NO-GO",
        "launch_scope": "FREE PUBLIC LAUNCH",
        "acceptance": {
            "expected_count": len(EXPECTED_IDS),
            "observed_count": len(states),
            "pass_count": sum(state == "PASS" for state in states.values()),
            "owner_accepted_risk_count": len(accepted_risks),
            "owner_accepted_risk_ids": accepted_risks,
            "not_pass_ids": not_pass,
            "missing_ids": missing,
            "unexpected_ids": unexpected,
            "duplicate_ids": sorted(set(duplicates)),
        },
        "owner_decisions": {
            "status": owner_status,
            "required_count": len(REQUIRED_DECISIONS),
            "recorded_count": sum(label in decisions for label in REQUIRED_DECISIONS),
            "undecided": undecided,
            "missing": missing_decisions,
            "support_contact": "UNCONFIGURED" if support_unconfigured else "CONFIGURED",
        },
        "commercial_payment_status": "HOLD",
        "commercial_payment_blockers": commercial_blockers,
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
