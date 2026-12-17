import { TEMPLATES } from "./core/poster-templates.mjs";
import { StudioStorage } from "./core/storage.mjs";

const $ = (selector, root = document) => root.querySelector(selector);

const CATEGORY_ORDER = ["सर्व", "सण", "दुकान", "हॉटेल", "सलून", "सुविचार", "निमंत्रण"];
const TEMPLATE_CATEGORY = {
  diwali: "सण",
  fresh: "दुकान",
  hotel: "हॉटेल",
  beauty: "सलून",
  suvichar: "सुविचार",
  wedding: "निमंत्रण"
};

const FIELD_LABELS = {
  name: "नाव",
  title: "शीर्षक",
  offer: "ऑफर",
  offerNote: "ऑफर तपशील",
  details: "तपशील",
  validity: "वैधता",
  phone: "फोन",
  address: "पत्ता",
  line1: "पहिली ओळ",
  line2: "दुसरी ओळ",
  bride: "वधूचे नाव",
  groom: "वराचे नाव"
};

const TEMPLATE_FIELDS = {
  diwali: ["name", "title", "offer", "offerNote", "details", "validity", "phone", "address"],
  fresh: ["name", "title", "offerNote", "details", "offer", "validity", "phone", "address"],
  hotel: ["name", "title", "offerNote", "offer", "details", "validity", "phone", "address"],
  beauty: ["name", "title", "offerNote", "offer", "details", "validity", "phone", "address"],
  suvichar: ["title", "line1", "line2", "name"],
  wedding: ["title", "line1", "bride", "groom", "validity", "address", "name"]
};

const MULTILINE_FIELDS = new Set(["details", "line1", "line2", "address"]);

const SAMPLE_DATA = {
  diwali: {
    name: "श्री गणेश ट्रेडर्स",
    title: "दिवाळी स्पेशल ऑफर",
    offer: "३०% सूट",
    offerNote: "सर्व वस्तूंवर",
    details: "दिवाळी फराळ व भेटवस्तू उपलब्ध",
    validity: "३१ ऑक्टोबरपर्यंत",
    phone: "98765 43210",
    address: "मुख्य रस्ता, पुणे"
  },
  fresh: {
    name: "श्री समर्थ किराणा",
    title: "ताज्या भाज्या व फळे",
    offer: "५०%",
    offerNote: "सूट",
    details: "दररोज ताजी भाजी व किराणा",
    validity: "मर्यादित कालावधी",
    phone: "98765 43210",
    address: "मेन रोड, कोल्हापूर"
  },
  hotel: {
    name: "सुवर्णा टिफिन सेंटर",
    title: "घरगुती जेवण",
    offer: "१०% सूट",
    offerNote: "पहिल्या ऑर्डरवर",
    details: "शुद्ध घरगुती जेवण, रोज ताजे",
    validity: "३१ डिसेंबरपर्यंत",
    phone: "98765 43210",
    address: "कोथरूड, पुणे"
  },
  beauty: {
    name: "ग्लो ब्युटी पार्लर",
    title: "ब्रायडल व स्किन केअर",
    offer: "२०% सूट",
    offerNote: "आजच बुक करा",
    details: "फेशियल, हेअर स्टाईल व मेकअप",
    validity: "मर्यादित स्लॉट",
    phone: "98765 43210",
    address: "शिवाजीनगर, पुणे"
  },
  suvichar: {
    title: "आजचा सुविचार",
    line1: "कर्मण्येवाधिकारस्ते मा फलेषु कदाचन",
    line2: "योगः कर्मसु कौशलम्",
    name: "मराठी डिझाइन स्टुडिओ"
  },
  wedding: {
    title: "शुभविवाह",
    line1: "सस्नेह निमंत्रण",
    bride: "ऋतुजा",
    groom: "अमोल",
    validity: "२५ डिसेंबर २०२६",
    address: "श्री गणेश मंगल कार्यालय, पुणे",
    name: "देशपांडे व पाटील कुटुंब"
  }
};

const STUDIO_TITLES = { quote: "सुविचार कार्ड", biodata: "लग्न बायोडाटा", invitation: "आमंत्रण पत्रिका", business: "बिझनेस बॅनर" };

const DEVA_RANGE = "U+0900-097F, U+1CD0-1CF4, U+1CF7-1CF9, U+200C-200D, U+20A8, U+20B9, U+20F0, U+25CC, U+A830-A839, U+A8E0-A8FF, U+11B00-11B0A";
const LATIN_RANGE = "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD";

const FONT_FACES = [
  { family: "Yatra One", weight: "400", file: "yatra-one-400-normal-devanagari.woff2", range: DEVA_RANGE },
  { family: "Yatra One", weight: "400", file: "yatra-one-400-normal-latin.woff2", range: LATIN_RANGE },
  { family: "Rozha One", weight: "400", file: "rozha-one-400-normal-devanagari.woff2", range: DEVA_RANGE },
  { family: "Rozha One", weight: "400", file: "rozha-one-400-normal-latin.woff2", range: LATIN_RANGE },
  { family: "Tiro Devanagari Marathi", weight: "400", file: "tiro-devanagari-marathi-400-normal-devanagari.woff2", range: DEVA_RANGE },
  { family: "Tiro Devanagari Marathi", weight: "400", file: "tiro-devanagari-marathi-400-normal-latin.woff2", range: LATIN_RANGE },
  { family: "Kalam", weight: "400", file: "kalam-400-normal-devanagari.woff2", range: DEVA_RANGE },
  { family: "Kalam", weight: "400", file: "kalam-400-normal-latin.woff2", range: LATIN_RANGE },
  { family: "Kalam", weight: "700", file: "kalam-700-normal-devanagari.woff2", range: DEVA_RANGE },
  { family: "Kalam", weight: "700", file: "kalam-700-normal-latin.woff2", range: LATIN_RANGE },
  { family: "Noto Sans Devanagari", weight: "400", file: "noto-sans-devanagari-400-normal-devanagari.woff2", range: DEVA_RANGE },
  { family: "Noto Sans Devanagari", weight: "400", file: "noto-sans-devanagari-400-normal-latin.woff2", range: LATIN_RANGE },
  { family: "Noto Sans Devanagari", weight: "500", file: "noto-sans-devanagari-500-normal-devanagari.woff2", range: DEVA_RANGE },
  { family: "Noto Sans Devanagari", weight: "500", file: "noto-sans-devanagari-500-normal-latin.woff2", range: LATIN_RANGE },
  { family: "Noto Sans Devanagari", weight: "600", file: "noto-sans-devanagari-600-normal-devanagari.woff2", range: DEVA_RANGE },
  { family: "Noto Sans Devanagari", weight: "600", file: "noto-sans-devanagari-600-normal-latin.woff2", range: LATIN_RANGE },
  { family: "Noto Sans Devanagari", weight: "700", file: "noto-sans-devanagari-700-normal-devanagari.woff2", range: DEVA_RANGE },
  { family: "Noto Sans Devanagari", weight: "700", file: "noto-sans-devanagari-700-normal-latin.woff2", range: LATIN_RANGE },
  { family: "Noto Sans Devanagari", weight: "800", file: "noto-sans-devanagari-800-normal-devanagari.woff2", range: DEVA_RANGE },
  { family: "Noto Sans Devanagari", weight: "800", file: "noto-sans-devanagari-800-normal-latin.woff2", range: LATIN_RANGE }
];

const fontBase64Cache = new Map();
const templateById = new Map(TEMPLATES.map((template) => [template.id, template]));

let activeCategory = "सर्व";
let activeTemplateId = null;
let activeData = {};
let latestBlob = null;
let latestFileName = "";
let toastTimer = null;
let renderSeq = 0;

function uniquifySvg(svgText) {
  const suffix = String(++renderSeq);
  return svgText
    .replace(/id="([^"]+)"/g, `id="$1-u${suffix}"`)
    .replace(/url\(#([^)]+)\)/g, `url(#$1-u${suffix})`);
}

function createSvgNode(markup) {
  const parsed = new DOMParser().parseFromString(markup, "image/svg+xml");
  const svg = parsed.documentElement;
  if (
    parsed.querySelector("parsererror") ||
    svg.localName !== "svg" ||
    svg.namespaceURI !== "http://www.w3.org/2000/svg" ||
    svg.querySelector("script, foreignObject, iframe, object, embed")
  ) {
    throw new Error("पोस्टर टेम्पलेटमधील SVG सुरक्षितपणे वाचता आले नाही.");
  }
  return document.importNode(svg, true);
}

function renderTemplateInto(container, template, data) {
  if (!container || !template) return;
  const svg = createSvgNode(uniquifySvg(template.svg({ ...data })));
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", template.label);
  container.replaceChildren(svg);
}

function toast(message, duration = 2600) {
  const el = $("#toast");
  if (!el) return;
  el.textContent = message;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), duration);
}

function showView(name) {
  for (const viewName of ["home", "editor", "result"]) {
    const el = $(`#${viewName}View`);
    if (el) el.hidden = viewName !== name;
  }
  const back = $("#btnBack");
  if (back) back.hidden = name === "home";
  window.scrollTo({ top: 0 });
}

function renderChips() {
  const root = $("#categoryChips");
  root.replaceChildren();
  for (const category of CATEGORY_ORDER) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `v1-chip${category === activeCategory ? " active" : ""}`;
    button.dataset.category = category;
    button.setAttribute("aria-pressed", String(category === activeCategory));
    button.textContent = category;
    root.append(button);
  }
}

function renderGallery() {
  const root = $("#v1Gallery");
  root.replaceChildren();
  for (const template of TEMPLATES) {
    const category = TEMPLATE_CATEGORY[template.id];
    if (activeCategory !== "सर्व" && category !== activeCategory) continue;
    const card = document.createElement("button");
    card.type = "button";
    card.className = "v1-card";
    card.dataset.template = template.id;
    card.dataset.category = category;
    card.setAttribute("aria-label", `${template.label} टेम्पलेट`);
    const thumb = document.createElement("span");
    thumb.className = "v1-thumb";
    thumb.append(createSvgNode(uniquifySvg(template.svg({ ...SAMPLE_DATA[template.id] }))));
    const caption = document.createElement("span");
    caption.className = "v1-card-label";
    caption.textContent = template.label;
    card.append(thumb, caption);
    root.append(card);
  }
}

function openEditor(templateId) {
  const template = templateById.get(templateId);
  if (!template) return;
  activeTemplateId = templateId;
  activeData = { ...SAMPLE_DATA[templateId] };
  latestBlob = null;
  latestFileName = "";
  renderEditor();
  showView("editor");
}

function renderEditor() {
  const preview = $("#posterPreview");
  const template = templateById.get(activeTemplateId);
  if (!preview || !template) return;
  renderTemplateInto(preview, template, activeData);

  const form = $("#posterForm");
  if (!form.dataset.submitGuard) { form.addEventListener("submit", (event) => event.preventDefault()); form.dataset.submitGuard = "1"; }
  form.replaceChildren();
  for (const key of TEMPLATE_FIELDS[activeTemplateId] || []) {
    const label = document.createElement("label");
    label.className = "v1-field";
    const span = document.createElement("span");
    span.textContent = FIELD_LABELS[key] || key;
    const multiline = MULTILINE_FIELDS.has(key);
    const input = document.createElement(multiline ? "textarea" : "input");
    if (!multiline) input.type = key === "phone" ? "tel" : "text";
    if (multiline) input.rows = 2;
    input.name = key;
    input.dataset.field = key;
    input.value = activeData[key] ?? "";
    input.addEventListener("input", () => {
      activeData[key] = input.value;
      updatePreviewOnly();
    });
    label.append(span, input);
    form.append(label);
  }
}

function updatePreviewOnly() {
  const preview = $("#posterPreview");
  const template = templateById.get(activeTemplateId);
  if (!preview || !template) return;
  renderTemplateInto(preview, template, activeData);
}

function openResult() {
  const template = templateById.get(activeTemplateId);
  const root = $("#resultPoster");
  const resultView = $("#resultView");
  if (!template || !root || !resultView) {
    toast("पोस्टर तयार करता आले नाही. कृपया टेम्पलेट पुन्हा निवडा.");
    return false;
  }
  renderTemplateInto(root, template, activeData);
  root.dataset.templateId = activeTemplateId;
  latestBlob = null;
  latestFileName = "";
  showView("result");
  resultView.hidden = false;
  $("#homeView").hidden = true;
  $("#editorView").hidden = true;
  $("#btnBack").hidden = false;
  window.scrollTo({ top: 0 });
  return true;
}

async function loadFontBase64(file) {
  if (fontBase64Cache.has(file)) return fontBase64Cache.get(file);
  const response = await fetch(`/assets/fonts/${file}`);
  if (!response.ok) throw new Error(`Font file ${file} did not load.`);
  const buffer = await response.arrayBuffer();
  let binary = "";
  const bytes = new Uint8Array(buffer);
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  const encoded = btoa(binary);
  fontBase64Cache.set(file, encoded);
  return encoded;
}

async function buildEmbeddedFontCss(svgText) {
  const families = new Set();
  const weights = new Set();
  for (const match of svgText.matchAll(/font-family="'([^']+)'"/g)) families.add(match[1]);
  for (const match of svgText.matchAll(/font-weight="(\d+)"/g)) weights.add(match[1]);
  const used = FONT_FACES.filter((face) => families.has(face.family) && weights.has(face.weight));
  const rules = await Promise.all(used.map(async (face) => {
    const base64 = await loadFontBase64(face.file);
    return `@font-face{font-family:"${face.family}";font-style:normal;font-weight:${face.weight};src:url(data:font/woff2;base64,${base64}) format("woff2");unicode-range:${face.range};}`;
  }));
  return rules.join("");
}

function loadImage(url) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("Poster image could not be loaded."));
    img.src = url;
  });
}

async function exportPosterPng() {
  const template = templateById.get(activeTemplateId);
  if (!template) throw new Error("No template is selected.");
  const data = { ...activeData };
  const svgText = template.svg(data);
  const css = await buildEmbeddedFontCss(svgText);
  const doc = new DOMParser().parseFromString(svgText, "image/svg+xml");
  const svg = doc.documentElement;
  const style = doc.createElementNS("http://www.w3.org/2000/svg", "style");
  style.textContent = css;
  svg.insertBefore(style, svg.firstChild);
  const serialized = new XMLSerializer().serializeToString(svg);
  const svgBlob = new Blob([serialized], { type: "image/svg+xml;charset=utf-8" });
  const url = URL.createObjectURL(svgBlob);
  try {
    const img = await loadImage(url);
    if (img.decode) {
      try { await img.decode(); } catch { /* already loaded */ }
    }
    const canvas = document.createElement("canvas");
    canvas.width = 1080;
    canvas.height = 1350;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(img, 0, 0, 1080, 1350);
    const blob = await new Promise((resolve, reject) => canvas.toBlob((value) => value ? resolve(value) : reject(new Error("PNG export failed.")), "image/png"));
    return { blob, fileName: `poster-${activeTemplateId}.png` };
  } finally {
    URL.revokeObjectURL(url);
  }
}

async function getExport() {
  if (latestBlob) return { blob: latestBlob, fileName: latestFileName };
  const output = await exportPosterPng();
  latestBlob = output.blob;
  latestFileName = output.fileName;
  return output;
}

function downloadBlob(blob, fileName) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = fileName;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

function buildShareText() {
  const template = templateById.get(activeTemplateId);
  const name = activeData.name || activeData.title || "";
  return name ? `${template?.label || "मराठी पोस्टर"} — ${name}` : (template?.label || "मराठी पोस्टर");
}

async function shareWhatsApp() {
  const button = $("#btnWhatsApp");
  button.disabled = true;
  try {
    const output = await getExport();
    const file = new File([output.blob], output.fileName, { type: "image/png" });
    const text = buildShareText();
    if (navigator.canShare?.({ files: [file] }) && navigator.share) {
      try {
        await navigator.share({ files: [file], title: "मराठी पोस्टर", text });
        return;
      } catch (error) {
        if (error.name === "AbortError") return;
      }
    }
    downloadBlob(output.blob, output.fileName);
    window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, "_blank", "noopener,noreferrer");
  } catch (error) {
    console.error("WhatsApp share failed:", error);
    toast("पोस्टर पाठवता आले नाही. पुन्हा प्रयत्न करा.");
  } finally {
    button.disabled = false;
  }
}

async function downloadPoster() {
  const button = $("#btnDownloadV1");
  button.disabled = true;
  const previous = button.textContent;
  button.textContent = "तयार होत आहे…";
  try {
    const output = await getExport();
    downloadBlob(output.blob, output.fileName);
    toast("पोस्टर डाउनलोड झाले.");
  } catch (error) {
    console.error("Download failed:", error);
    toast("पोस्टर डाउनलोड करता आले नाही. पुन्हा प्रयत्न करा.");
  } finally {
    button.disabled = false;
    button.textContent = previous;
  }
}

async function renderSavedProjects() {
  const section = $("#savedProjectsSection");
  const list = $("#savedProjectsList");
  if (!section || !list) return;
  let projects = [];
  try {
    const storage = await new StudioStorage().init();
    projects = await storage.listProjects();
  } catch (error) {
    console.warn("Saved projects could not be listed:", error);
  }
  list.replaceChildren();
  if (!projects.length) {
    section.hidden = true;
    return;
  }
  for (const project of projects) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "v1-saved-item";
    button.dataset.projectId = project.id;
    const studio = STUDIO_TITLES[project.studioId] || "डिझाईन";
    button.textContent = project.title ? `${studio} · ${project.title}` : studio;
    button.addEventListener("click", () => {
      window.location.href = `/studio.html?project=${encodeURIComponent(project.id)}`;
    });
    list.append(button);
  }
  section.hidden = false;
}

function bindEvents() {
  $("#categoryChips").addEventListener("click", (event) => {
    const button = event.target.closest("[data-category]");
    if (!button) return;
    activeCategory = button.dataset.category;
    renderChips();
    renderGallery();
  });
  $("#v1Gallery").addEventListener("click", (event) => {
    const card = event.target.closest("[data-template]");
    if (!card) return;
    openEditor(card.dataset.template);
  });
  $("#btnBack").addEventListener("click", () => {
    if (!$("#resultView").hidden) {
      showView("editor");
      return;
    }
    if (!$("#editorView").hidden) {
      activeTemplateId = null;
      showView("home");
    }
  });
  $("#btnCreatePoster").addEventListener("click", openResult);
  $("#btnWhatsApp").addEventListener("click", () => { void shareWhatsApp(); });
  $("#btnDownloadV1").addEventListener("click", () => { void downloadPoster(); });
}

function init() {
  renderChips();
  renderGallery();
  bindEvents();
  void renderSavedProjects();
}

if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
else init();
