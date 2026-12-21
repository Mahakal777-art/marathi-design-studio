export const PDF_TOOL_LIMITS = Object.freeze({
  maxFiles: 20,
  maxTotalBytes: 50 * 1024 * 1024,
  maxFileBytes: 20 * 1024 * 1024,
  maxPdfPages: 300,
});

export function validateSelection(files, limits = PDF_TOOL_LIMITS) {
  const list = Array.from(files || []);
  if (!list.length) return { ok: false, error: "किमान एक फाइल निवडा." };
  if (list.length > limits.maxFiles) return { ok: false, error: "एका वेळी कमाल " + limits.maxFiles + " फाइल्स निवडा." };
  let totalBytes = 0;
  for (const file of list) {
    const size = Number(file && file.size);
    if (!Number.isFinite(size) || size < 0) return { ok: false, error: "फाइलचा आकार वाचता आला नाही." };
    if (size > limits.maxFileBytes) return { ok: false, error: (file.name || "फाइल") + " ही 20 MB पेक्षा मोठी आहे." };
    totalBytes += size;
  }
  if (totalBytes > limits.maxTotalBytes) return { ok: false, error: "सर्व फाइल्सचा एकूण आकार 50 MB पेक्षा कमी ठेवा." };
  return { ok: true, totalBytes, count: list.length };
}

export function hasPdfSignature(value) {
  const bytes = value instanceof Uint8Array ? value : new Uint8Array(value || []);
  const signature = [37, 80, 68, 70, 45];
  const end = Math.min(bytes.length - signature.length, 1024);
  for (let offset = 0; offset <= end; offset += 1) {
    let match = true;
    for (let i = 0; i < signature.length; i += 1) if (bytes[offset + i] !== signature[i]) { match = false; break; }
    if (match) return true;
  }
  return false;
}

export function sanitizePdfFilename(value, fallback = "mds-document") {
  const cleaned = String(value || "")
    .replace(/\.pdf$/i, "")
    .replace(/[\\/:*?"<>|\u0000-\u001f]/g, " ")
    .replace(/\s+/g, " ")
    .replace(/^[. ]+/g, "")
    .trim()
    .replace(/[. ]+$/g, "")
    .slice(0, 64);
  return (cleaned || fallback) + ".pdf";
}

export function paperDimensions(format = "A4", orientation = "portrait") {
  const dimensions = format === "Letter" ? [215.9, 279.4] : [210, 297];
  const landscape = orientation === "landscape";
  const widthMm = landscape ? dimensions[1] : dimensions[0];
  const heightMm = landscape ? dimensions[0] : dimensions[1];
  return { widthMm, heightMm, widthPt: widthMm * 72 / 25.4, heightPt: heightMm * 72 / 25.4 };
}

export function fitImage(width, height, pageWidth, pageHeight, marginPt) {
  const values = [width, height, pageWidth, pageHeight, marginPt].map(Number);
  if (values.some((value) => !Number.isFinite(value)) || values.some((value, index) => index < 4 && value <= 0) || marginPt < 0) {
    throw new TypeError("Image and page dimensions must be positive numbers.");
  }
  const availableWidth = pageWidth - (2 * marginPt);
  const availableHeight = pageHeight - (2 * marginPt);
  if (availableWidth <= 0 || availableHeight <= 0) throw new RangeError("Page margin leaves no room for the image.");
  const scale = Math.min(availableWidth / width, availableHeight / height);
  const fittedWidth = width * scale;
  const fittedHeight = height * scale;
  return { x: (pageWidth - fittedWidth) / 2, y: (pageHeight - fittedHeight) / 2, width: fittedWidth, height: fittedHeight };
}

export function clampMargin(value, fallback = 10) {
  const number = Number(value);
  if (!Number.isFinite(number)) return fallback;
  return Math.min(30, Math.max(0, number));
}

export function isSupportedImage(file) {
  const type = String(file && file.type || "").toLowerCase();
  const name = String(file && file.name || "").toLowerCase();
  return ["image/jpeg", "image/png", "image/webp"].includes(type) || /\.(jpe?g|png|webp)$/.test(name);
}