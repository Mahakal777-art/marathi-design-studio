#!/usr/bin/env python3
"""Fail closed unless every committed D1 migration is strictly additive."""
from __future__ import annotations
import re
import sys
from pathlib import Path

MIGRATIONS = Path("worker/migrations")
ALLOWED = (
    re.compile(r"^PRAGMA\s+foreign_keys\s*=\s*(?:ON|OFF)$", re.I),
    re.compile(r"^CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+[A-Za-z_][A-Za-z0-9_]*\s*\(", re.I),
    re.compile(r"^CREATE\s+(?:UNIQUE\s+)?INDEX\s+IF\s+NOT\s+EXISTS\s+[A-Za-z_][A-Za-z0-9_]*\s+ON\s+[A-Za-z_][A-Za-z0-9_]*\s*\(", re.I),
    re.compile(r"^ALTER\s+TABLE\s+[A-Za-z_][A-Za-z0-9_]*\s+ADD\s+(?:COLUMN\s+)?[A-Za-z_][A-Za-z0-9_]*\s+", re.I),
    re.compile(r"^INSERT\s+OR\s+IGNORE\s+INTO\s+schema_migrations\s*\([^;]+\)\s*VALUES\s*\(.+\)$", re.I),
    re.compile(
        r"^CREATE\s+TRIGGER\s+IF\s+NOT\s+EXISTS\s+[A-Za-z_][A-Za-z0-9_]*\s+"
        r"AFTER\s+INSERT\s+ON\s+[A-Za-z_][A-Za-z0-9_]*\s+FOR\s+EACH\s+ROW\s+BEGIN\s+.+\s+END$",
        re.I | re.S,
    ),
)
TRIGGER_BLOCK = re.compile(r"CREATE\s+TRIGGER\s+IF\s+NOT\s+EXISTS\b.*?\bEND\s*;", re.I | re.S)
TRIGGER_FORBIDDEN = (
    "DELETE ",
    "DROP ",
    "ALTER ",
    "UPDATE OFFERS",
    "UPDATE PAYMENT",
    "UPDATE BUSINESSES",
    "UPDATE AUDIT",
)

def statements(sql: str) -> list[str]:
    sql = re.sub(r"/\*.*?\*/", "", sql, flags=re.S)
    sql = re.sub(r"--[^\n]*", "", sql)
    blocks: list[str] = []

    def keep(match: re.Match[str]) -> str:
        blocks.append(re.sub(r"\s+", " ", match.group(0)).strip().rstrip(";").strip())
        return f" __TRIGGER_BLOCK_{len(blocks) - 1}__ ;"

    sql = TRIGGER_BLOCK.sub(keep, sql)
    parts = [re.sub(r"\s+", " ", part).strip() for part in sql.split(";") if part.strip()]
    result: list[str] = []
    for part in parts:
        placeholder = re.fullmatch(r"__TRIGGER_BLOCK_(\d+)__", part)
        result.append(blocks[int(placeholder.group(1))] if placeholder else part)
    return result

def check(paths: list[Path]) -> list[str]:
    errors: list[str] = []
    for path in paths:
        try:
            content = path.read_text(encoding="utf-8")
        except OSError as exc:
            errors.append(f"{path}: cannot read migration: {exc}")
            continue
        for number, statement in enumerate(statements(content), 1):
            if not any(pattern.match(statement) for pattern in ALLOWED):
                errors.append(f"{path}: statement {number} is not on the additive allow-list: {statement[:180]}")
                continue
            if statement.upper().startswith("CREATE TRIGGER"):
                upper = statement.upper()
                if "INSERT INTO DAILY_OFFER_METRICS" not in upper:
                    errors.append(f"{path}: trigger {number} must only maintain daily_offer_metrics")
                for forbidden in TRIGGER_FORBIDDEN:
                    if forbidden in upper:
                        errors.append(f"{path}: trigger {number} contains forbidden operation {forbidden.strip()}")
    return errors

def main() -> int:
    paths = sorted(MIGRATIONS.glob("*.sql"))
    if not paths:
        print("BLOCKED: no migration files found")
        return 1
    errors = check(paths)
    if errors:
        print("BLOCKED: non-additive or unrecognized migration SQL detected")
        for error in errors:
            print(error)
        return 1
    print(f"PASS: all {len(paths)} D1 migration files contain only allow-listed additive statements")
    return 0

if __name__ == "__main__":
    sys.exit(main())
