"""Standard-library HTML and JSON evidence writer for browser smoke runs."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
from typing import Any

VALID_STATUSES = {"PASS", "FAIL", "BLOCKED", "NOT RUN"}


def build_report(base_url: str, outcomes: list[dict[str, Any]], started_at: str, finished_at: str) -> dict[str, Any]:
    normalized = []
    for item in outcomes:
        status = str(item.get("status", "NOT RUN")).upper()
        if status not in VALID_STATUSES:
            raise ValueError(f"unsupported test status: {status}")
        normalized.append({**item, "status": status})
    counts = Counter(item["status"] for item in normalized)
    return {
        "suite": "Marathi Design Studio browser smoke",
        "acceptance_certification": False,
        "base_url": base_url,
        "started_at": started_at,
        "finished_at": finished_at,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "counts": {status: counts.get(status, 0) for status in ("PASS", "FAIL", "BLOCKED", "NOT RUN")},
        "tests": normalized,
    }


def write_report(output_dir: str | Path, report: dict[str, Any]) -> tuple[str, str]:
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    json_path = root / "report.json"
    html_path = root / "index.html"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    rows = []
    for item in report["tests"]:
        rows.append(
            "<tr><td>{}</td><td>{}</td><td>{}</td><td><pre>{}</pre></td></tr>".format(
                escape(str(item.get("name", "unnamed"))),
                escape(item["status"]),
                escape(str(item.get("duration_ms", ""))),
                escape(str(item.get("error", ""))),
            )
        )
    counts = report["counts"]
    html = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Marathi Design Studio browser smoke report</title>
<style>body{font:16px system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem}table{border-collapse:collapse;width:100%}th,td{border:1px solid #ccc;padding:.6rem;text-align:left}pre{white-space:pre-wrap}</style>
<h1>Marathi Design Studio browser smoke report</h1>
<p><strong>OPEN — NOT CERTIFIED</strong>. This grouped smoke suite is not the A001–A127 acceptance suite.</p>
<p>URL: <code>__URL__</code></p>
<p>PASS: __PASS__ · FAIL: __FAIL__ · BLOCKED: __BLOCKED__ · NOT RUN: __NOT_RUN__</p>
<table><thead><tr><th>Scenario</th><th>Status</th><th>Duration (ms)</th><th>Error</th></tr></thead><tbody>__ROWS__</tbody></table>
</html>"""
    replacements = {
        "__URL__": escape(str(report["base_url"])),
        "__PASS__": str(counts["PASS"]),
        "__FAIL__": str(counts["FAIL"]),
        "__BLOCKED__": str(counts["BLOCKED"]),
        "__NOT_RUN__": str(counts["NOT RUN"]),
        "__ROWS__": "\n".join(rows),
    }
    for marker, value in replacements.items():
        html = html.replace(marker, value)
    html_path.write_text(html, encoding="utf-8")
    return str(json_path), str(html_path)
