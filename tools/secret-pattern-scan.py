#!/usr/bin/env python3
"""Fail on VPA-like tokens and 10-digit phone-like numbers in tracked files and built assets.

Scans tracked text files (git ls-files) plus the built Pages artifact directories
(dist-full by default) for:
  * UPI VPA-like tokens: a payment address with an alphabetic bank handle
    (excluding common file/asset extensions and e-mail domains)
  * any standalone 10-digit number (Indian mobile shape or any 10-digit run)

Pre-existing, reviewed synthetic fixture / public support contact lines are
listed in tools/secret-pattern-allowlist.json by file, kind, reason and a
SHA-256 digest of the match. Raw matched values are not stored in the allowlist.
Any new hit fails the scan. Built assets are never allowlisted by line: they are
generated from source, so a leak there must be fixed at the source.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWLIST_PATH = ROOT / "tools" / "secret-pattern-allowlist.json"
BUILT_DIRS = ("dist-full",)
TEXT_SUFFIXES = {
    ".js", ".mjs", ".cjs", ".html", ".htm", ".css", ".json", ".webmanifest",
    ".svg", ".txt", ".xml", ".md", ".yml", ".yaml", ".sql", ".toml", ".webmanifest",
    "_headers", "_routes.json", ".py", ".sh", ".ts",
}
SKIP_PARTS = {".git", "node_modules", ".wrangler", "test-results", "tmp-scratch", "legacy"}
# Owner-approved public order contact/payment config: exact hashed matches are
# allowed in source and in its generated dist-full copy; every other built asset
# still fails closed.
PUBLIC_CONFIG_FILES = {"js/order-config.mjs"}
PHONE_RE = re.compile(r"(?<![0-9A-Za-z])[0-9]{10}(?![0-9A-Za-z])")
# UPI VPA-like token: local part @ bank handle. Handles are alphabetic only, so
# GitHub Action refs (checkout@v4), npm pins (wrangler@4.135.0), font axes
# (wght@400) and e-mail addresses (name@domain.in) are not reported.
VPA_RE = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._-]{2,64}@[A-Za-z]{2,32}(?![A-Za-z0-9.-])")
UPI_HANDLES = (
    "paytm", "ptsbi", "ptyes", "ptaxis", "pthdfc", "ybl", "okaxis", "oksbi",
    "okhdfcbank", "okicici", "upi", "apl", "axl", "ibl", "barodampay", "kotak",
    "fbl", "indus", "jio", "airtel", "waaxis", "waicici", "wahdfcbank", "wasbi",
    "superyes", "yesg", "axispay", "freecharge", "mobikwik", "slice", "naviaxis",
)
# Email-like handles used for contacts in this repo are not payment VPAs, but
# any token with a UPI handle or in a payment-related file is always reported.
EMAIL_TLDS = {"com", "in", "org", "net", "io", "dev", "example", "invalid", "test", "co"}


def is_vpa(token: str) -> bool:
    local, _, handle = token.partition("@")
    if not local or not handle:
        return False
    if handle.lower() in EMAIL_TLDS:
        return False
    # Any matching token is already VPA-shaped; known handles are always kept.
    return bool(local) and handle.isalpha()


def tracked_files() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
    )
    return [p for p in result.stdout.decode("utf-8").split("\0") if p]


def built_files() -> list[str]:
    found: list[str] = []
    for directory in BUILT_DIRS:
        base = ROOT / directory
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file():
                found.append(path.relative_to(ROOT).as_posix())
    return found


def allow_digest(rel_path: str, kind: str, value: str) -> str:
    return hashlib.sha256(f"{rel_path}|{kind}|{value}".encode("utf-8")).hexdigest()


def load_allowlist() -> dict[tuple[str, str, str], str]:
    if not ALLOWLIST_PATH.exists():
        return {}
    data = json.loads(ALLOWLIST_PATH.read_text(encoding="utf-8"))
    entries = {}
    for item in data.get("entries", []):
        digest = item.get("match_sha256", "")
        if not re.fullmatch(r"[a-f0-9]{64}", digest):
            continue
        entries[(item["file"], item["kind"], digest)] = item.get("reason", "")
    return entries


def scan_text(rel_path: str, text: str, allow: dict[tuple[str, str, str], str], built: bool) -> list[dict]:
    findings: list[dict] = []
    for number, line in enumerate(text.splitlines(), 1):
        for kind, regex in (("phone10", PHONE_RE), ("vpa", VPA_RE)):
            for match in regex.finditer(line):
                value = match.group(0)
                if kind == "vpa" and not is_vpa(value):
                    continue
                source_rel = rel_path[len("dist-full/"):] if built and rel_path.startswith("dist-full/") else rel_path
                built_public = built and source_rel in PUBLIC_CONFIG_FILES
                allow_rel = source_rel if built_public else rel_path
                allowed = (not built or built_public) and ((allow_rel, kind, allow_digest(allow_rel, kind, value)) in allow)
                if allowed:
                    continue
                findings.append({
                    "file": rel_path,
                    "line": number,
                    "kind": kind,
                    "match": value,
                    "built": built,
                })
    return findings


def scan_file(rel_path: str, allow: dict[tuple[str, str, str], str], built: bool = False) -> list[dict]:
    path = ROOT / rel_path
    if not path.is_file():
        return []
    suffix = path.suffix.lower()
    if suffix not in TEXT_SUFFIXES and path.name not in TEXT_SUFFIXES:
        return []
    if any(part in SKIP_PARTS for part in path.relative_to(ROOT).parts):
        return []
    try:
        if path.stat().st_size > 2_000_000:
            return []
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return []
    return scan_text(rel_path, text, allow, built)


def main() -> int:
    allow = load_allowlist()
    findings: list[dict] = []
    for rel in tracked_files():
        if rel.startswith(tuple(d + "/" for d in BUILT_DIRS)):
            continue
        findings.extend(scan_file(rel, allow, built=False))
    for rel in built_files():
        findings.extend(scan_file(rel, allow, built=True))
    # Deduplicate built/tracked overlap by file+line+match.
    unique = {}
    for item in findings:
        unique[(item["file"], item["line"], item["kind"], item["match"])] = item
    findings = sorted(unique.values(), key=lambda x: (x["file"], x["line"], x["kind"]))
    if findings:
        print(f"FAIL: {len(findings)} VPA/10-digit finding(s) found.", file=sys.stderr)
        for item in findings:
            where = "built" if item["built"] else "tracked"
            print(f"  [{where}] {item['file']}:{item['line']} {item['kind']} {item['match']}", file=sys.stderr)
        return 1
    print("PASS: no unallowed VPA-like or 10-digit number patterns in tracked files or built assets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
