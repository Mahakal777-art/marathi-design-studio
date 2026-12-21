import test from "node:test";
import assert from "node:assert/strict";
import {
  PDF_TOOL_LIMITS,
  validateSelection,
  hasPdfSignature,
  sanitizePdfFilename,
  paperDimensions,
  fitImage,
  clampMargin,
  isSupportedImage,
} from "../js/pdf-tools-core.mjs";

test("PDF tools enforce a bounded local file selection", () => {
  assert.deepEqual(validateSelection([]), { ok: false, error: "किमान एक फाइल निवडा." });
  assert.equal(validateSelection([{ name: "one.pdf", size: 1024 }]).ok, true);
  assert.equal(validateSelection(Array.from({ length: PDF_TOOL_LIMITS.maxFiles + 1 }, () => ({ size: 1 }))).ok, false);
  assert.equal(validateSelection([{ name: "large.pdf", size: PDF_TOOL_LIMITS.maxFileBytes + 1 }]).ok, false);
  assert.equal(validateSelection([{ size: PDF_TOOL_LIMITS.maxTotalBytes }, { size: 1 }]).ok, false);
});

test("PDF signature accepts a header near the beginning but rejects unrelated bytes", () => {
  assert.equal(hasPdfSignature(new TextEncoder().encode("%PDF-1.7")), true);
  assert.equal(hasPdfSignature(new TextEncoder().encode("not a pdf")), false);
  assert.equal(hasPdfSignature(new TextEncoder().encode("x".repeat(1025) + "%PDF-1.7")), false);
});

test("PDF download names are safe and always have one PDF extension", () => {
  assert.equal(sanitizePdfFilename("invoice.pdf"), "invoice.pdf");
  assert.equal(sanitizePdfFilename("../my:invoice"), "my invoice.pdf");
  assert.equal(sanitizePdfFilename("   "), "mds-document.pdf");
});

test("A4 and Letter page dimensions honour orientation in PDF points", () => {
  const portrait = paperDimensions("A4", "portrait");
  const landscape = paperDimensions("A4", "landscape");
  assert.ok(portrait.heightPt > portrait.widthPt);
  assert.equal(landscape.widthPt, portrait.heightPt);
  assert.equal(landscape.heightPt, portrait.widthPt);
  assert.ok(paperDimensions("Letter", "portrait").heightMm < portrait.heightMm);
});

test("photo placement contains the full image inside the printable page with centered margins", () => {
  const placement = fitImage(1600, 900, 595.28, 841.89, 28);
  assert.ok(placement.x >= 28);
  assert.ok(placement.y >= 28);
  assert.ok(placement.x + placement.width <= 595.28 - 28 + 0.001);
  assert.ok(placement.y + placement.height <= 841.89 - 28 + 0.001);
  assert.ok(placement.width > placement.height);
  assert.throws(() => fitImage(1600, 900, 50, 50, 30), RangeError);
});

test("margin settings are safely clamped and unsupported photo formats are refused", () => {
  assert.equal(clampMargin(-10), 0);
  assert.equal(clampMargin(99), 30);
  assert.equal(clampMargin("invalid", 12), 12);
  assert.equal(isSupportedImage({ type: "image/jpeg", name: "photo.bin" }), true);
  assert.equal(isSupportedImage({ type: "image/heic", name: "photo.heic" }), false);
});