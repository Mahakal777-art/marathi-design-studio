import { PDF_TOOL_LIMITS, validateSelection, hasPdfSignature, sanitizePdfFilename, paperDimensions, fitImage, clampMargin, isSupportedImage } from "./pdf-tools-core.mjs";

const byId = (id) => document.getElementById(id);
const state = { pdfFiles: [], photoFiles: [], pdfBusy: false, photoBusy: false, pdfLibPromise: null };

function setStatus(id, message, kind = "") {
  const target = byId(id);
  target.textContent = message;
  target.className = "pdf-status" + (kind ? " " + kind : "");
}
function formatBytes(value) {
  if (value < 1024) return value + " B";
  if (value < 1024 * 1024) return (value / 1024).toFixed(1) + " KB";
  return (value / (1024 * 1024)).toFixed(1) + " MB";
}
function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.hidden = true;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 30000);
}
function loadPdfLibrary() {
  if (window.PDFLib && window.PDFLib.PDFDocument) return Promise.resolve(window.PDFLib);
  if (state.pdfLibPromise) return state.pdfLibPromise;
  state.pdfLibPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "/vendor/pdf-lib.min.js";
    script.async = true;
    script.onload = () => window.PDFLib && window.PDFLib.PDFDocument ? resolve(window.PDFLib) : reject(new Error("PDF engine load झाला, पण सुरू झाला नाही."));
    script.onerror = () => reject(new Error("PDF engine मिळाला नाही. इंटरनेट जोडून पान पुन्हा उघडा."));
    document.head.append(script);
  }).catch((error) => { state.pdfLibPromise = null; throw error; });
  return state.pdfLibPromise;
}
function renderFileList(listId, files, onRemove, onMove) {
  const list = byId(listId);
  list.replaceChildren();
  if (!files.length) {
    const empty = document.createElement("li");
    empty.className = "pdf-empty";
    empty.textContent = "अजून फाइल निवडलेली नाही.";
    list.append(empty);
    return;
  }
  files.forEach((file, index) => {
    const item = document.createElement("li");
    const number = document.createElement("span");
    number.className = "pdf-file-number";
    number.textContent = String(index + 1);
    const details = document.createElement("span");
    details.className = "pdf-file-details";
    const name = document.createElement("span");
    name.className = "pdf-file-name";
    name.textContent = file.name || "नाव नसलेली फाइल";
    const meta = document.createElement("span");
    meta.className = "pdf-file-meta";
    meta.textContent = formatBytes(file.size || 0);
    details.append(name, meta);
    const controls = document.createElement("span");
    controls.className = "pdf-file-controls";
    const up = document.createElement("button");
    up.className = "pdf-mini-button";
    up.type = "button"; up.textContent = "↑"; up.title = "वर हलवा"; up.disabled = index === 0;
    up.setAttribute("aria-label", (file.name || "फाइल") + " वर हलवा");
    up.addEventListener("click", () => onMove(index, -1));
    const down = document.createElement("button");
    down.className = "pdf-mini-button";
    down.type = "button"; down.textContent = "↓"; down.title = "खाली हलवा"; down.disabled = index === files.length - 1;
    down.setAttribute("aria-label", (file.name || "फाइल") + " खाली हलवा");
    down.addEventListener("click", () => onMove(index, 1));
    const remove = document.createElement("button");
    remove.className = "pdf-mini-button remove";
    remove.type = "button"; remove.textContent = "×"; remove.title = "काढा";
    remove.setAttribute("aria-label", (file.name || "फाइल") + " काढा");
    remove.addEventListener("click", () => onRemove(index));
    controls.append(up, down, remove);
    item.append(number, details, controls);
    list.append(item);
  });
}
function moveItem(items, index, offset) {
  const next = index + offset;
  if (next < 0 || next >= items.length) return;
  const selected = items.splice(index, 1)[0];
  items.splice(next, 0, selected);
}
function updatePdfList() {
  renderFileList("pdfFileList", state.pdfFiles, (index) => { state.pdfFiles.splice(index, 1); updatePdfList(); }, (index, offset) => { moveItem(state.pdfFiles, index, offset); updatePdfList(); });
  const count = state.pdfFiles.length;
  byId("pdfFileCount").textContent = count + (count === 1 ? " फाइल" : " फाइल्स");
  byId("mergePdf").disabled = count < 2 || state.pdfBusy;
  byId("clearPdf").disabled = count === 0 || state.pdfBusy;
}
function addFiles(current, incoming, statusId, update, type) {
  const additions = Array.from(incoming || []);
  const merged = current.concat(additions);
  const validation = validateSelection(merged);
  if (!validation.ok) { setStatus(statusId, validation.error, "error"); return false; }
  if (type === "pdf") {
    const invalid = additions.find((file) => !/\.pdf$/i.test(file.name || "") && file.type !== "application/pdf");
    if (invalid) { setStatus(statusId, (invalid.name || "फाइल") + " PDF फाइल नाही.", "error"); return false; }
  } else {
    const invalid = additions.find((file) => !isSupportedImage(file));
    if (invalid) { setStatus(statusId, (invalid.name || "फाइल") + " हा format समर्थित नाही. JPG, PNG किंवा WebP वापरा.", "error"); return false; }
  }
  current.push(...additions);
  update();
  setStatus(statusId, current.length + " फाइल्स तयार आहेत.");
  return true;
}
byId("pdfFiles").addEventListener("change", (event) => {
  addFiles(state.pdfFiles, event.target.files, "mergeStatus", updatePdfList, "pdf");
  event.target.value = "";
});
byId("clearPdf").addEventListener("click", () => {
  state.pdfFiles = []; updatePdfList(); setStatus("mergeStatus", "निवडलेल्या सर्व PDF काढल्या.");
});
byId("mergePdf").addEventListener("click", async () => {
  if (state.pdfBusy) return;
  const validation = validateSelection(state.pdfFiles);
  if (!validation.ok || state.pdfFiles.length < 2) { setStatus("mergeStatus", validation.error || "किमान 2 PDF निवडा.", "error"); return; }
  state.pdfBusy = true; updatePdfList(); byId("mergePdf").textContent = "PDF जोडत आहे…";
  try {
    const library = await loadPdfLibrary();
    const sourceDocuments = [];
    let pageCount = 0;
    for (let index = 0; index < state.pdfFiles.length; index += 1) {
      const file = state.pdfFiles[index];
      setStatus("mergeStatus", (index + 1) + "/" + state.pdfFiles.length + " — " + file.name + " तपासत आहे…");
      const bytes = new Uint8Array(await file.arrayBuffer());
      if (!hasPdfSignature(bytes)) throw new Error(file.name + " ही वैध PDF वाटत नाही.");
      const document = await library.PDFDocument.load(bytes, { ignoreEncryption: false, updateMetadata: false });
      pageCount += document.getPageCount();
      if (pageCount > PDF_TOOL_LIMITS.maxPdfPages) throw new Error("एकत्रित PDF मध्ये कमाल " + PDF_TOOL_LIMITS.maxPdfPages + " पानेच ठेवा.");
      sourceDocuments.push(document);
    }
    const merged = await library.PDFDocument.create();
    for (const source of sourceDocuments) {
      const pages = await merged.copyPages(source, source.getPageIndices());
      for (const page of pages) merged.addPage(page);
    }
    setStatus("mergeStatus", "एकत्रित PDF तयार होत आहे…");
    const output = await merged.save();
    downloadBlob(new Blob([output], { type: "application/pdf" }), sanitizePdfFilename("mds-merged"));
    setStatus("mergeStatus", "यशस्वी! " + state.pdfFiles.length + " PDF मधील " + pageCount + " पाने एकत्र केली. डाउनलोड सुरू झाले.", "success");
  } catch (error) {
    setStatus("mergeStatus", error && error.message ? error.message : "PDF एकत्र करता आली नाही. फाइल पुन्हा तपासा.", "error");
  } finally {
    state.pdfBusy = false; byId("mergePdf").textContent = "PDF एकत्र करा"; updatePdfList();
  }
});

function updatePhotoList() {
  renderFileList("photoFileList", state.photoFiles, (index) => { state.photoFiles.splice(index, 1); updatePhotoList(); }, (index, offset) => { moveItem(state.photoFiles, index, offset); updatePhotoList(); });
  byId("makePhotoPdf").disabled = state.photoFiles.length === 0 || state.photoBusy;
  byId("clearPhotos").disabled = state.photoFiles.length === 0 || state.photoBusy;
}
byId("photoFiles").addEventListener("change", (event) => {
  addFiles(state.photoFiles, event.target.files, "photoStatus", updatePhotoList, "image");
  event.target.value = "";
});
byId("clearPhotos").addEventListener("click", () => {
  state.photoFiles = []; updatePhotoList(); setStatus("photoStatus", "निवडलेले सर्व फोटो काढले.");
});
async function decodePhoto(file) {
  if (typeof window.createImageBitmap === "function") {
    try { return { image: await window.createImageBitmap(file), close: true }; } catch { /* image element fallback */ }
  }
  const url = URL.createObjectURL(file);
  const image = new Image(); image.src = url;
  try { await image.decode(); return { image, close: false, revoke: () => URL.revokeObjectURL(url) }; }
  catch (error) { URL.revokeObjectURL(url); throw error; }
}
async function photoAsJpeg(file) {
  const decoded = await decodePhoto(file);
  const image = decoded.image;
  try {
    const width = image.width || image.naturalWidth;
    const height = image.height || image.naturalHeight;
    if (!width || !height || width * height > 60000000) throw new Error(file.name + " चे image dimensions समर्थित मर्यादेबाहेर आहेत.");
    const scale = Math.min(1, 2000 / Math.max(width, height));
    const outputWidth = Math.max(1, Math.round(width * scale));
    const outputHeight = Math.max(1, Math.round(height * scale));
    const canvas = document.createElement("canvas"); canvas.width = outputWidth; canvas.height = outputHeight;
    const context = canvas.getContext("2d", { alpha: false });
    if (!context) throw new Error("या browser मध्ये photo canvas सुरू होत नाही.");
    context.fillStyle = "#ffffff"; context.fillRect(0, 0, outputWidth, outputHeight);
    context.drawImage(image, 0, 0, outputWidth, outputHeight);
    const blob = await new Promise((resolve, reject) => canvas.toBlob((result) => result ? resolve(result) : reject(new Error("फोटो रूपांतरित करता आला नाही.")), "image/jpeg", 0.9));
    const bytes = new Uint8Array(await blob.arrayBuffer());
    canvas.width = 0; canvas.height = 0;
    return { bytes, width: outputWidth, height: outputHeight };
  } finally {
    if (decoded.close && typeof image.close === "function") image.close();
    if (decoded.revoke) decoded.revoke();
  }
}
byId("makePhotoPdf").addEventListener("click", async () => {
  if (state.photoBusy || !state.photoFiles.length) return;
  const validation = validateSelection(state.photoFiles);
  if (!validation.ok) { setStatus("photoStatus", validation.error, "error"); return; }
  state.photoBusy = true; updatePhotoList(); byId("makePhotoPdf").textContent = "PDF तयार होत आहे…";
  try {
    const library = await loadPdfLibrary();
    const output = await library.PDFDocument.create();
    const paper = byId("photoPaper").value;
    const orientation = byId("photoOrientation").value;
    const marginPt = clampMargin(byId("photoMargin").value) * 72 / 25.4;
    for (let index = 0; index < state.photoFiles.length; index += 1) {
      const file = state.photoFiles[index];
      setStatus("photoStatus", (index + 1) + "/" + state.photoFiles.length + " — " + file.name + " जोडत आहे…");
      const converted = await photoAsJpeg(file);
      const embedded = await output.embedJpg(converted.bytes);
      const pageOrientation = orientation === "auto" ? (converted.width > converted.height ? "landscape" : "portrait") : orientation;
      const dimensions = paperDimensions(paper, pageOrientation);
      const page = output.addPage([dimensions.widthPt, dimensions.heightPt]);
      page.drawImage(embedded, fitImage(embedded.width, embedded.height, dimensions.widthPt, dimensions.heightPt, marginPt));
    }
    const bytes = await output.save();
    downloadBlob(new Blob([bytes], { type: "application/pdf" }), sanitizePdfFilename("mds-photos"));
    setStatus("photoStatus", "यशस्वी! " + state.photoFiles.length + " फोटोचे PDF तयार झाले. डाउनलोड सुरू झाले.", "success");
  } catch (error) {
    setStatus("photoStatus", error && error.message ? error.message : "फोटोचा PDF तयार करता आला नाही.", "error");
  } finally {
    state.photoBusy = false; byId("makePhotoPdf").textContent = "फोटोचा PDF बनवा"; updatePhotoList();
  }
});

function syncPrintPreview() {
  const title = byId("documentTitle").value.trim();
  const content = byId("documentBody").value;
  const paper = byId("printPaper").value;
  const orientation = byId("printOrientation").value;
  const margin = clampMargin(byId("printMargin").value, 12);
  const fontSize = Math.min(24, Math.max(8, Number(byId("printFontSize").value) || 12));
  const align = ["left", "center", "justify"].includes(byId("printAlign").value) ? byId("printAlign").value : "left";
  byId("printPreviewTitle").textContent = title || "दस्तऐवजाचे शीर्षक";
  byId("printPreviewBody").textContent = content || "तुमचा मजकूर येथे दिसेल.";
  byId("printPreviewBody").style.fontSize = fontSize + "pt";
  byId("printPreviewBody").style.textAlign = align;
  byId("printSheet").style.padding = margin + "mm";
  const dimensions = paperDimensions(paper, orientation);
  byId("printSheet").style.aspectRatio = dimensions.widthMm + " / " + dimensions.heightMm;
  byId("pagePrintStyle").textContent = "@page { size: " + paper + " " + orientation + "; margin: 0; }";
}
for (const id of ["documentTitle", "documentBody", "printPaper", "printOrientation", "printMargin", "printFontSize", "printAlign"]) {
  byId(id).addEventListener("input", syncPrintPreview);
  byId(id).addEventListener("change", syncPrintPreview);
}
byId("printDocument").addEventListener("click", () => {
  if (!byId("documentTitle").value.trim() && !byId("documentBody").value.trim()) {
    setStatus("printStatus", "प्रिंट करण्यापूर्वी शीर्षक किंवा मजकूर लिहा.", "error"); return;
  }
  syncPrintPreview();
  setStatus("printStatus", "Browser चा print dialog उघडत आहे. PDF साठी Save as PDF निवडा.", "success");
  window.print();
});
for (const tab of document.querySelectorAll("[data-tool-tab]")) {
  tab.addEventListener("click", () => {
    const selected = tab.dataset.toolTab;
    for (const candidate of document.querySelectorAll("[data-tool-tab]")) {
      const active = candidate === tab; candidate.classList.toggle("active", active);
      candidate.setAttribute("aria-selected", active ? "true" : "false");
    }
    for (const panel of document.querySelectorAll("[data-tool-panel]")) panel.hidden = panel.dataset.toolPanel !== selected;
  });
}
updatePdfList();
updatePhotoList();
syncPrintPreview();