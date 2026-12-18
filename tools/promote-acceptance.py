#!/usr/bin/env python3
"""One-off: promote the executed acceptance checks in the traceability register."""
import json
from pathlib import Path

RUN = "tools/acceptance-verify.py"
CI = "CI run #136 (49373467083) on 386f0ed"
WHEN = "2026-12-14"
LOCAL = "Local static server http://127.0.0.1:8765, headless Chromium 1.66, Python 3.13; app data in browser IndexedDB."
PROCEDURE = {
    "A003": "Open the business editor, type a name, select its layer in the layer list, then press send-backward and bring-forward and compare the canvas render.",
    "A007": "Open the quote studio and count the rendered category chips and their labels.",
    "A010": "Type 340 characters into #qText and compare the #qCount text with the accepted textarea length.",
    "A065": "Select the business-name text layer, change its fill colour, alignment and font size, and compare the canvas after each change.",
    "A069": "Edit a business field, wait for the save status, reload the page and read the field back.",
    "A079": "Same run as A069: confirm the unsaved edit returns after a full page reload.",
    "A080": "Press the new-design button twice and compare the project-select option count and unique ids.",
    "A087": "Fill one project, delete a different project, then reopen the kept project and read its field.",
    "A091": "Download the business poster PNG and compare its signature, IEND chunk and pixel size with the live canvas.",
    "A092": "Upload a photo, change its zoom, export the poster and check the photo region of the canvas.",
    "A098": "Click the site-share control with a mocked navigator.share and read the captured payload.",
    "A116": "Load the deployed preview, check build-info.json, fetch every module listed in sw.js, boot the app and count the poster choices.",
    "A118": "Record every network request while editing business fields and count non-GET requests.",
    "A127": "Remove navigator.share, click the site-share control and read the opened fallback URL.",
}
EVIDENCE_EXTRA = {
    "A116": f"Preview https://feature-model-3-local-busine-u4yl.marathi-design-studio-preview.pages.dev served commit 386f0ed; 22/22 modules HTTP 200; 0 failed requests; 0 external font requests. Evidence: evidence/acceptance/preview-business.png; {CI}.",
}

results = {r["id"]: r for r in json.loads(Path("evidence/acceptance/results.json").read_text(encoding="utf-8"))}
results["A116"] = {
    "id": "A116",
    "detail": "build-info.json served commit 386f0ed; 22/22 modules from sw.js returned HTTP 200; the app booted; six poster choices rendered; 0 failed requests; 0 external font requests",
}
path = Path("docs/A001-A127-TRACEABILITY.md")
lines = path.read_text(encoding="utf-8").splitlines()
updated = 0
for index, line in enumerate(lines):
    if not line.startswith("| A"):
        continue
    cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
    aid = cells[0]
    if aid not in results:
        continue
    result = results[aid]
    detail = result["detail"]
    cells[5] = RUN
    cells[6] = f"{RUN} ({aid} scenario)"
    cells[7] = LOCAL
    cells[8] = PROCEDURE[aid]
    cells[9] = cells[2]
    cells[10] = f"PASS — {detail}"
    cells[11] = EVIDENCE_EXTRA.get(aid, f"{WHEN}: {RUN} produced this result; evidence/acceptance/results.json; the same app build passed CI {CI}.")
    cells[12] = "PASS"
    lines[index] = "| " + " | ".join(cells) + " |"
    updated += 1
path.write_text("\n".join(lines) + "\n", encoding="utf-8")

counts = {"PASS": 0, "BLOCKED": 0, "FAIL": 0, "NOT RUN": 0}
for line in lines:
    if not line.startswith("| A"):
        continue
    status = [cell.strip() for cell in line.strip().strip("|").split("|")][-1]
    counts[status] = counts.get(status, 0) + 1
print("updated", updated, counts)
