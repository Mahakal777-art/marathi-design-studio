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
)

def statements(sql: str) -> list[str]:
    sql = re.sub(r"/\*.*?\*/", "", sql, flags=re.S)
    sql = re.sub(r"--[^\n]*", "", sql)
    return [re.sub(r"\s+", " ", part).strip() for part in sql.split(";") if part.strip()]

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
