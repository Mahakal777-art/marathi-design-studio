import { createProject, createTextLayer, createRectLayer, createImageLayer, createId, CANVAS_PRESETS, deepClone } from "./project-model.mjs";
import { DEFAULT_LEGACY_STATE, QUOTES, INV, BIZ, BD_IDS, INV_IDS, BIZ_IDS } from "../data/legacy-data.mjs";
import { buildBusinessPosterLayers } from "./business-poster-layouts.mjs";

export const STUDIO_IDS = ["quote", "biodata", "invitation", "business"];
export const STUDIO_TITLES = { quote: "सुविचार कार्ड", biodata: "लग्न बायोडाटा", invitation: "आमंत्रण पत्रिका", business: "बिझनेस बॅनर" };
const LEGACY_TAB = { quote: "quote", biodata: "biodata", invitation: "invite", business: "business" };
const PRESET_BY_STUDIO = { quote: "square", biodata: "a4", invitation: "story", business: "square" };

export function defaultLegacyForm() {
  const form = {};
  for (const id of [...BD_IDS, ...INV_IDS, ...BIZ_IDS]) form[id] = "";
  form.bdHeader = "॥ श्री गणेशाय नमः ॥"; form.bdGender = "वर";
  form.invHeader = "॥ श्री गणेशाय नमः ॥"; form.invVerse = INV["लग्न"].verses[0];
  return form;
}

function deepMerge(base, override) {
  const result = deepClone(base);
  for (const [key, value] of Object.entries(override || {})) {
    if (value && typeof value === "object" && !Array.isArray(value) && result[key] && typeof result[key] === "object") result[key] = deepMerge(result[key], value);
    else result[key] = deepClone(value);
  }
  return result;
}

function t(id, name, text, x, y, width, height, opts = {}) {
  return createTextLayer({ id, name, text: String(text ?? ""), x, y, width, height, zIndex: opts.zIndex ?? 10,
    fill: opts.fill || "#2a2238", fontSize: opts.fontSize || 38, fontFamily: opts.fontFamily || '"Noto Sans Devanagari", sans-serif',
    fontWeight: opts.fontWeight || 600, align: opts.align || "left", lineHeight: opts.lineHeight || 1.35,
    visible: opts.visible !== false && String(text ?? "").length > 0, locked: !!opts.locked, contentKey: opts.contentKey || null,
    autoHeight: true, minFontSize: opts.minFontSize || 12, shadow: !!opts.shadow });
}
function panel(id, name, x, y, width, height, fill, stroke, radius = 24, zIndex = 1) {
  return createRectLayer({ id, name, x, y, width, height, fill, stroke, strokeWidth: stroke ? 5 : 0, radius, zIndex, locked: false });
}
function photoLayer(project, slot, box, { shape = "rect", zoomState = {}, name = "Photo" } = {}) {
  const assetId = project.content.assetIds?.[slot] || null;
  return createImageLayer({ id: `photo-${slot}`, name, slot, assetId, ...box, zIndex: 15, shape,
    radius: shape === "circle" ? Math.min(box.width, box.height) / 2 : 18,
    zoom: zoomState.zoom || 1, px: zoomState.px || 0, py: zoomState.py || 0, visible: !!assetId,
    locked: false, contentKey: `asset:${slot}` });
}

const QUOTE_PANEL_DARK = "rgba(40,12,36,.45)";
const QUOTE_PANEL_LIGHT = "rgba(255,250,236,.78)";

function makeQuote(project) {
  const { width: w, height: h } = project.document.size;
  const story = h > 1400, state = project.content.state, form = project.content.form;
  const q = state.q, profile = state.profile;
  const layers = [panel("quote-panel", "सुविचाराची चौकट", 90, story ? 480 : 330, w - 180, story ? 650 : 440, ["peshwai", "bhakti"].includes(project.design.theme) ? QUOTE_PANEL_LIGHT : QUOTE_PANEL_DARK, "rgba(232,180,74,.85)", 30, 2)];
  const photoY = story ? 210 : 130, photoSize = story ? 220 : 190;
  layers.push(photoLayer(project, "p", { x: (w - photoSize) / 2, y: photoY, width: photoSize, height: photoSize }, { shape: "circle", zoomState: q, name: "तुमचा फोटो" }));
  const qText = q.text || "तुमचा सुविचार येथे लिहा...";
  layers.push(t("quote-text", "मुख्य सुविचार", qText, 140, story ? 560 : 390, w - 280, story ? 520 : 340,
    { contentKey: "state.q.text", fill: project.design.color || "#fff3d6", fontFamily: project.design.font, fontSize: story ? 60 : 58, fontWeight: 700, align: "center", lineHeight: 1.48, shadow: true }));
  layers.push(t("quote-sender-label", "शुभेच्छुक", profile.name ? "शुभेच्छुक" : "", 160, h - (story ? 380 : 295), w - 320, 56,
    { fill: project.design.color || "#fff3d6", fontSize: 30, align: "center", fontWeight: 500 }));
  layers.push(t("quote-sender", "पाठवणाऱ्याचे नाव", profile.name || "", 140, h - (story ? 320 : 245), w - 280, 72,
    { contentKey: "state.profile.name", fill: project.design.color || "#fff3d6", fontSize: 46, fontFamily: project.design.font, align: "center" }));
  layers.push(t("quote-subtitle", "उपशीर्षक", profile.sub || "", 140, h - (story ? 255 : 185), w - 280, 55,
    { contentKey: "state.profile.sub", fill: project.design.color || "#fff3d6", fontSize: 28, align: "center" }));
  return layers;
}

export const BIODATA_SECTIONS = Object.freeze([
  { id: "personal", label: "वैयक्तिक" },
  { id: "education", label: "शिक्षण-नोकरी" },
  { id: "family", label: "कुटुंब" },
  { id: "contact", label: "संपर्क" }
]);
const BIODATA_SECTION_IDS = BIODATA_SECTIONS.map((section) => section.id);
export const BIODATA_STYLE_DEFAULTS = Object.freeze({
  headingColor: "#b23a00", labelColor: "#8a5a00", valueColor: "#2a1a0e", borderColor: "#c9962d", font: "Noto Sans Devanagari", fontSize: 23
});
const BIODATA_FONT_FAMILIES = {
  "Tiro Devanagari Marathi": '"Tiro Devanagari Marathi", serif',
  "Rozha One": '"Rozha One", serif',
  "Yatra One": '"Yatra One", serif',
  "Kalam": '"Kalam", cursive',
  "Noto Sans Devanagari": '"Noto Sans Devanagari", sans-serif'
};
function biodataFontFamily(font) {
  return BIODATA_FONT_FAMILIES[font] || BIODATA_FONT_FAMILIES[BIODATA_STYLE_DEFAULTS.font];
}
export function getBiodataStyle(project) {
  const raw = project?.content?.state?.bd?.style || {};
  const hex = (value, fallback) => /^#[0-9a-f]{6}$/i.test(String(value || "")) ? String(value) : fallback;
  const size = Number(raw.fontSize);
  return {
    headingColor: hex(raw.headingColor, BIODATA_STYLE_DEFAULTS.headingColor),
    labelColor: hex(raw.labelColor, BIODATA_STYLE_DEFAULTS.labelColor),
    valueColor: hex(raw.valueColor, BIODATA_STYLE_DEFAULTS.valueColor),
    borderColor: hex(raw.borderColor, BIODATA_STYLE_DEFAULTS.borderColor),
    font: BIODATA_FONT_FAMILIES[raw.font] ? raw.font : BIODATA_STYLE_DEFAULTS.font,
    fontSize: Number.isFinite(size) && size >= 14 && size <= 40 ? Math.round(size) : BIODATA_STYLE_DEFAULTS.fontSize
  };
}
const BIODATA_ROWS = [
  ["जन्मतारीख", "bdDob", "personal"], ["जन्मवेळ", "bdTob", "personal"], ["जन्मठिकाण", "bdPob", "personal"], ["उंची", "bdHeight", "personal"],
  ["रक्तगट", "bdBlood", "personal"], ["वर्ण", "bdComplexion", "personal"], ["वैवाहिक स्थिती", "bdMarital", "personal"], ["नाडी", "bdNadi", "personal"],
  ["गण", "bdGan", "personal"], ["चरण", "bdCharan", "personal"], ["आहार", "bdAhar", "personal"], ["जात / पोटजात", "bdCaste", "personal"],
  ["गोत्र", "bdGotra", "personal"], ["कुलदैवत", "bdKul", "personal"], ["राशी / नक्षत्र", "bdRashi", "personal"], ["मंगळ", "bdMangal", "personal"], ["देवक", "bdDevak", "personal"],
  ["शिक्षण", "bdEdu", "education"], ["नोकरी / व्यवसाय", "bdJob", "education"], ["नोकरीचे ठिकाण", "bdJobPlace", "education"], ["वार्षिक उत्पन्न", "bdIncome", "education"],
  ["शेती/मालमत्ता", "bdProperty", "education"], ["छंद", "bdHobby", "education"],
  ["वडिलांचे नाव व व्यवसाय", "bdFather", "family"], ["आईचे नाव", "bdMother", "family"], ["भावंडे", "bdSiblings", "family"], ["मामाचे नाव व गाव", "bdMama", "family"],
  ["काका", "bdKaka", "family"], ["आत्या", "bdAatya", "family"], ["मावशी", "bdMavshi", "family"], ["अपेक्षा", "bdExpect", "family"],
  ["मूळ गाव", "bdNative", "contact"], ["पत्ता", "bdAddress", "contact"], ["संपर्क क्रमांक", "bdPhone", "contact"]
];
function biodataMarathiDigits(value) { return String(value).replace(/\d/g, (digit) => "०१२३४५६७८९"[Number(digit)]); }
function biodataGlyphWidth(character, fontSize) {
  if (character === " ") return fontSize * 0.3;
  if (/[\u0900-\u097F]/.test(character)) return fontSize * 0.58;
  if (/[A-Z]/.test(character)) return fontSize * 0.64;
  if (/[a-z0-9]/.test(character)) return fontSize * 0.52;
  return fontSize * 0.42;
}
function biodataWrapLines(text, maxWidth, fontSize) {
  const lines = [];
  for (const paragraph of String(text || "").split(/\r?\n/)) {
    if (!paragraph.trim()) { lines.push(""); continue; }
    let line = "", width = 0;
    for (const character of paragraph) {
      const charWidth = biodataGlyphWidth(character, fontSize);
      if (line && width + charWidth > maxWidth) { lines.push(line); line = character === " " ? "" : character; width = character === " " ? 0 : charWidth; }
      else { line += character; width += charWidth; }
    }
    lines.push(line);
  }
  return lines.length ? lines : [""];
}
function withBiodataPage(layer, page) { layer.page = page; return layer; }
function makeBiodata(project) {
  const { width: w, height: h } = project.document.size, form = project.content.form || {}, state = project.content.state || {};
  const style = getBiodataStyle(project);
  const fontFamily = biodataFontFamily(style.font);
  const hasPhoto = !!project.content.assetIds?.bd;
  const photoShape = state.bd?.shape === "circle" ? "circle" : "rect";
  const photoTop = 210;
  const photoWidth = photoShape === "circle" ? 170 : 190;
  const photoHeight = photoShape === "circle" ? 170 : 230;
  const nameY = hasPhoto ? photoTop + photoHeight + 36 : 245;
  const nameH = 64;
  const pageLimit = h - 150;
  const xLabel = 105, xValue = 430, labelW = 300, valueW = w - xValue - 95;
  const customRows = (Array.isArray(project.content.customRows) ? project.content.customRows : []).map((row, index) => {
    const section = BIODATA_SECTION_IDS.includes(row?.section) ? row.section : "personal";
    return {
      id: "custom-" + (row?.id || String(index)),
      label: String(row?.label || "").trim() || "अतिरिक्त माहिती",
      value: String(row?.value || ""),
      section,
      isCustom: true
    };
  }).filter((row) => row.value.trim());
  const populated = BIODATA_ROWS.map(([label, key, section]) => ({ id: key, label, value: String(form[key] || ""), section, isCustom: false }))
    .filter((row) => row.value.trim()).concat(customRows);
  const planFor = (rowFontSize, compact) => {
    const cfg = {
      rowFontSize,
      lineHeight: compact ? 1.30 : 1.42,
      rowPad: compact ? 4 : 10,
      minRow: compact ? 32 : 40,
      rowGap: compact ? 1 : 4,
      sectionH: compact ? 36 : 46,
      startGap: compact ? 10 : 18,
      contY: compact ? 205 : 220
    };
    const firstPageY = nameY + nameH + cfg.startGap;
    const maxRowHeight = Math.max(cfg.minRow, Math.min(pageLimit - firstPageY, pageLimit - cfg.contY) - cfg.sectionH);
    const lineHeightPx = rowFontSize * cfg.lineHeight;
    const rowsWithParts = [];
    for (const row of populated) {
      const labelLines = biodataWrapLines(row.label, labelW, rowFontSize);
      const valueLines = biodataWrapLines(row.value, valueW, rowFontSize);
      const height = Math.max(cfg.minRow, Math.max(labelLines.length, valueLines.length) * lineHeightPx + cfg.rowPad);
      if (height <= maxRowHeight) {
        rowsWithParts.push({ ...row, height });
        continue;
      }
      // A single unusually long custom row must never clip or cross the page edge.
      // Split only such an extreme row into readable continuation rows that each fit.
      const maxLines = Math.max(1, Math.floor((maxRowHeight - cfg.rowPad) / lineHeightPx));
      for (let part = 0, start = 0; start < valueLines.length; part += 1, start += maxLines) {
        const partLines = valueLines.slice(start, start + maxLines);
        const partLabel = part === 0 ? row.label : `${row.label} (पुढे)`;
        const partId = part === 0 ? row.id : `${row.id}-part-${part + 1}`;
        const partHeight = Math.max(cfg.minRow, Math.max(biodataWrapLines(partLabel, labelW, rowFontSize).length, partLines.length) * lineHeightPx + cfg.rowPad);
        rowsWithParts.push({ ...row, id: partId, label: partLabel, value: partLines.join("\n"), height: Math.min(partHeight, maxRowHeight) });
      }
    }
    const pagesData = [{ index: 0, startY: firstPageY, y: firstPageY, items: [], lastSection: null }];
    let current = pagesData[0];
    const newPage = () => { current = { index: pagesData.length, startY: cfg.contY, y: cfg.contY, items: [], lastSection: null }; pagesData.push(current); };
    for (const section of BIODATA_SECTIONS) {
      const rows = rowsWithParts.filter((row) => row.section === section.id);
      for (const row of rows) {
        let needHeading = current.lastSection !== section.id;
        const needed = (needHeading ? cfg.sectionH : 0) + row.height;
        if (current.y + needed > pageLimit) {
          newPage();
          needHeading = true;
        }
        if (needHeading) { current.items.push({ type: "section", section }); current.y += cfg.sectionH; current.lastSection = section.id; }
        current.items.push({ type: "row", row }); current.y += row.height + cfg.rowGap;
      }
    }
    return { cfg, pagesData, rowFontSize };
  };
  let plan = planFor(style.fontSize, false);
  if (plan.pagesData.length > 1 && style.fontSize <= 23) {
    // First try a slightly tighter A4 layout so ordinary biodata fits on one page.
    // Keep the user's chosen size when no page is saved, so text stays readable.
    const compactSize = Math.min(style.fontSize, Math.max(18, style.fontSize - 2));
    const compactPlan = planFor(compactSize, true);
    if (compactPlan.pagesData.length < plan.pagesData.length) plan = compactPlan;
  }
  const { cfg, pagesData, rowFontSize } = plan;
  const layers = [];
  for (const pageData of pagesData) {
    const p = pageData.index;
    layers.push(withBiodataPage(panel(p === 0 ? "biodata-paper" : `biodata-paper-${p + 1}`, "बायोडाटा कागद", 55, 55, w - 110, h - 110, "rgba(255,253,245,.94)", style.borderColor, 24, 1), p));
    if (p === 0) {
      layers.push(withBiodataPage(t("biodata-header", "मंगलाचरण", form.bdHeader || state.bd?.header || "॥ श्री गणेशाय नमः ॥", 100, 100, w - 200, 56,
        { contentKey: "form.bdHeader", fill: style.headingColor, fontFamily, fontSize: Math.max(24, rowFontSize + 10), align: "center", fontWeight: 700 }), 0));
      layers.push(withBiodataPage(t("biodata-gender", "वर / वधू", state.bd?.gender === "वधू" || form.bdGender === "वधू" ? "वधू परिचय" : "वर परिचय", 100, 155, w - 200, 52,
        { contentKey: "state.bd.genderLabel", fill: style.headingColor, fontFamily, fontSize: Math.max(22, rowFontSize + 6), align: "center", fontWeight: 700 }), 0));
      layers.push(withBiodataPage(photoLayer(project, "bd", { x: (w - photoWidth) / 2, y: photoTop, width: photoWidth, height: photoHeight }, { shape: photoShape, zoomState: state.bd || {}, name: "बायोडाटा फोटो" }), 0));
      layers.push(withBiodataPage(t("biodata-name", "पूर्ण नाव", form.bdName || "पूर्ण नाव", 130, nameY, w - 260, nameH,
        { contentKey: "form.bdName", fill: style.headingColor, fontFamily, fontSize: Math.max(32, rowFontSize + 17), align: "center", fontWeight: 800 }), 0));
    } else {
      layers.push(withBiodataPage(t(`biodata-continued-${p + 1}`, "बायोडाटा पान", `बायोडाटा · पान ${biodataMarathiDigits(p + 1)}`, 100, 95, w - 200, 52,
        { fill: style.headingColor, fontFamily, fontSize: Math.max(24, rowFontSize + 8), align: "center", fontWeight: 800 }), p));
      if (String(form.bdName || "").trim()) layers.push(withBiodataPage(t(`biodata-name-cont-${p + 1}`, "पूर्ण नाव", form.bdName, 130, 152, w - 260, 52,
        { contentKey: "form.bdName", fill: style.headingColor, fontFamily, fontSize: Math.max(26, rowFontSize + 7), align: "center", fontWeight: 750 }), p));
    }
    let y = pageData.startY;
    for (const item of pageData.items) {
      if (item.type === "section") {
        layers.push(withBiodataPage(t(`biodata-section-${item.section.id}-${p + 1}`, item.section.label, item.section.label, 105, y + 2, w - 210, Math.max(32, cfg.sectionH - 6),
          { fill: style.headingColor, fontFamily, fontSize: Math.max(20, rowFontSize + 4), fontWeight: 800 }), p));
        y += cfg.sectionH;
      } else {
        const row = item.row;
        layers.push(withBiodataPage(t(`biodata-label-${row.id}`, row.label, row.label, xLabel, y, labelW, row.height,
          { fill: style.labelColor, fontFamily, fontSize: rowFontSize, fontWeight: 650, lineHeight: cfg.lineHeight }), p));
        layers.push(withBiodataPage(t(`biodata-value-${row.id}`, row.label, row.value, xValue, y, valueW, row.height,
          { contentKey: row.isCustom ? null : `form.${row.id}`, fill: style.valueColor, fontFamily, fontSize: rowFontSize, fontWeight: 500, lineHeight: cfg.lineHeight }), p));
        y += row.height + cfg.rowGap;
      }
    }
    layers.push(withBiodataPage(t(p === 0 ? "biodata-footer" : `biodata-footer-${p + 1}`, "बायोडाटा सजावट", "❦ ═══ ✦ ═══ ❦", 100, h - 115, w - 200, 45,
      { fill: style.headingColor, fontFamily, fontSize: Math.max(18, rowFontSize + 1), align: "center" }), p));
  }
  project.content.state ||= {};
  project.content.state.bd ||= {};
  project.content.state.bd.pageCount = pagesData.length;
  return layers;
}
function makeInvitation(project) {
  const { width: w, height: h } = project.document.size, story = h > 1400;
  const state = project.content.state, form = project.content.form, type = INV[state.inv.type] || INV["लग्न"];
  // Tall story pages have room for a photo block; the square page uses a compact
  // layout with a small corner photo so no two text rows can overlap.
  const L = story
    ? { top: 170, headerH: 54, headerStep: 90, titleH: 90, titleFont: 54, titleStep: 110,
        photo: 190, photoStep: 225, nameH: 78, nameFont: 68, nameStep: 85,
        andH: 55, andStep: 60, name2Step: 95, verseH: 250, verseFont: 31, versePad: 24, verseText: 205, verseStep: 280,
        dateH: 58, dateStep: 64, venueH: 92, venueStep: 100, detailFont: 32, gap: 8 }
    : { top: 50, headerH: 40, headerStep: 58, titleH: 66, titleFont: 42, titleStep: 78,
        photo: 108, photoStep: 0, nameH: 62, nameFont: 50, nameStep: 68,
        andH: 40, andStep: 46, name2Step: 74, verseH: 132, verseFont: 24, versePad: 14, verseText: 104, verseStep: 150,
        dateH: 40, dateStep: 46, venueH: 58, venueStep: 64, detailFont: 24, gap: 6 };
  let y = L.top;
  const layers = [
    panel("invitation-frame", "आमंत्रण चौकट", 48, 48, w - 96, h - 96, "rgba(255,255,255,.18)", "rgba(255,240,210,.85)", 42, 1),
    t("invitation-header", "मंगलाचरण", form.invHeader || state.inv.header, 100, y, w - 200, L.headerH,
      { contentKey: "form.invHeader", fill: project.design.color, fontFamily: '"Tiro Devanagari Marathi", serif', fontSize: story ? 30 : 24, align: "center", shadow: true })
  ]; y += L.headerStep;
  layers.push(t("invitation-title", "कार्यक्रम शीर्षक", type.title, 100, y, w - 200, L.titleH,
    { fill: "#c9962d", fontFamily: '"Rozha One", serif', fontSize: L.titleFont, align: "center" })); y += L.titleStep;
  if (story) {
    layers.push(photoLayer(project, "inv", { x: (w - L.photo) / 2, y, width: L.photo, height: L.photo }, { shape: "circle", zoomState: state.inv, name: "आमंत्रण फोटो" }));
    if (project.content.assetIds?.inv) y += L.photoStep;
  } else {
    layers.push(photoLayer(project, "inv", { x: 66, y: 66, width: L.photo, height: L.photo }, { shape: "circle", zoomState: state.inv, name: "आमंत्रण फोटो" }));
  }
  const n1 = form.invName1 || type.ph[0], n2 = form.invName2 || type.ph[1];
  layers.push(t("invitation-name1", type.n1, n1, 90, y, w - 180, L.nameH, { contentKey: "form.invName1", fill: project.design.color, fontFamily: project.design.font, fontSize: L.nameFont, align: "center", shadow: true })); y += L.nameStep;
  layers.push(t("invitation-and", "मधला अलंकार", state.inv.type === "लग्न" || state.inv.type === "साखरपुडा" ? "❧ व ❧" : "❧", 100, y, w - 200, L.andH, { fill: "#c9962d", fontFamily: '"Yatra One", serif', fontSize: story ? 38 : 30, align: "center" })); y += L.andStep;
  layers.push(t("invitation-name2", type.n2, n2, 90, y, w - 180, L.nameH, { contentKey: "form.invName2", fill: project.design.color, fontFamily: project.design.font, fontSize: L.nameFont, align: "center", shadow: true })); y += L.name2Step;
  const verse = form.invVerse || type.verses[0];
  layers.push(panel("invitation-verse-panel", "काव्यपंक्ती पार्श्वभूमी", 90, y, w - 180, L.verseH, "rgba(255,248,230,.18)", "rgba(232,180,74,.7)", 24, 5));
  layers.push(t("invitation-verse", "काव्यपंक्ती", verse, 120, y + L.versePad, w - 240, L.verseText,
    { contentKey: "form.invVerse", fill: project.design.color, fontFamily: '"Tiro Devanagari Marathi", serif', fontSize: L.verseFont, align: "center", lineHeight: 1.5, shadow: true })); y += L.verseStep;
  const details = [["दिनांक", "invDate"], ["वेळ", "invTime"], ["स्थळ", "invVenue"]];
  for (const [label, key] of details) {
    const value = form[key] || ""; if (!value) continue;
    const icon = key === "invDate" ? "📅" : key === "invTime" ? "🕒" : "📍";
    const venue = key === "invVenue";
    layers.push(t(`invitation-${key}`, label, `${icon}  ${value}`, 105, y, w - 210, venue ? L.venueH : L.dateH,
      { contentKey: `form.${key}`, fill: project.design.color, fontSize: L.detailFont, align: "center", lineHeight: 1.45, shadow: true }));
    y += venue ? L.venueStep : L.dateStep;
  }
  const hostLabelY = story ? Math.min(y + L.gap, h - 320) : y + L.gap;
  const hostY = story ? Math.min(hostLabelY + 44, h - 275) : hostLabelY + 42;
  const phoneY = story ? Math.min(hostY + 64, h - 210) : hostY + 60;
  layers.push(t("invitation-host-label", "निमंत्रक लेबल", "आपले नम्र / निमंत्रक", 100, hostLabelY, w - 200, 42,
    { fill: "#e8b44a", fontSize: story ? 24 : 20, align: "center" }));
  layers.push(t("invitation-host", "आमंत्रक", form.invHost, 100, hostY, w - 200, story ? 60 : 46,
    { contentKey: "form.invHost", fill: project.design.color, fontFamily: project.design.font, fontSize: story ? 36 : 28, align: "center" }));
  layers.push(t("invitation-phone", "संपर्क", form.invPhone ? `📞 ${form.invPhone}` : "", 100, phoneY, w - 200, story ? 48 : 40,
    { contentKey: "form.invPhone", fill: project.design.color, fontSize: story ? 26 : 22, align: "center" }));
  layers.push(t("invitation-footer", "तळटीप", form.invFooter || "आपली उपस्थिती प्रार्थनीय आहे", 100, h - (story ? 155 : 130), w - 200, 54,
    { contentKey: "form.invFooter", fill: project.design.color, fontFamily: '"Tiro Devanagari Marathi", serif', fontSize: story ? 26 : 22, align: "center" }));
  return layers;
}

function makeBusiness(project) { return buildBusinessPosterLayers(project); }

export function buildStudioLayers(project) {
  switch (project.studioId) {
    case "quote": return makeQuote(project);
    case "biodata": return makeBiodata(project);
    case "invitation": return makeInvitation(project);
    case "business": return makeBusiness(project);
    default: throw new Error(`Unsupported studio: ${project.studioId}`);
  }
}

function legacyBusinessDefaultGeometry(project) {
  if (project.studioId !== "business") return null;
  const { width: w, height: h } = project.document.size, story = h > 1400;
  const y = story ? 300 : 210;
  return {
    "business-header-panel": { x: 50, y: story ? 115 : 55, width: w - 100, height: 135 },
    "business-name": { x: 90, y: story ? 150 : 80, width: w - 180, height: 92 },
    "photo-biz": { x: 145, y, width: w - 290, height: story ? 440 : 340 },
    "business-headline": { x: 90, y: y + (story ? 460 : 365), width: w - 180, height: 140 },
    "business-description": { x: 105, y: y + (story ? 620 : 520), width: w - 210, height: story ? 230 : 180 },
    "business-badge": { x: w - 285, y: story ? 255 : 170, width: 190, height: 150 },
    "business-price": { x: 100, y: h - (story ? 430 : 340), width: w - 200, height: 70 },
    "business-validity": { x: 100, y: h - (story ? 360 : 275), width: w - 200, height: 52 },
    "business-contact-strip": { x: 50, y: h - (story ? 230 : 200), width: w - 100, height: story ? 170 : 150 },
    "business-phone": { x: 80, y: h - (story ? 195 : 165), width: w - 160, height: 62 },
    "business-owner": { x: 80, y: h - (story ? 130 : 105), width: w - 160, height: 44 },
    "business-address": { x: 80, y: h - (story ? 85 : 65), width: w - 160, height: 42 }
  };
}
function matchingLegacyDefaultBoxProperties(layer, box) {
  return box ? ["x", "y", "width", "height"].filter((key) => Math.abs(Number(layer?.[key]) - box[key]) < 0.01) : [];
}

const CONTACT_TEXT_LAYER_IDS = ["business-phone", "business-owner", "business-address"];

export function syncStudioLayers(project, { forceStyle = null } = {}) {
  if (project.content?.template === "starter") return project;
  const migrateBusinessLayout = project.studioId === "business" && project.content?.state?.biz?.layoutVersion !== 2;
  const legacyBoxes = migrateBusinessLayout ? legacyBusinessDefaultGeometry(project) : null;
  const generated = buildStudioLayers(project);
  const current = new Map((project.document.layers || []).map((layer) => [layer.id, layer]));
  const removed = new Set(project.content.removedLayerIds || []);
  const next = generated.filter((fresh) => !removed.has(fresh.id)).map((fresh) => {
    const old = current.get(fresh.id);
    if (!old) return { ...fresh, templateLayer: true };
    const merged = { ...fresh, ...old, id: fresh.id, type: fresh.type, name: old.name || fresh.name,
      contentKey: fresh.contentKey || old.contentKey, templateLayer: true };
    let keepOwnBox = false;
    if (migrateBusinessLayout) {
      const defaultBoxProperties = matchingLegacyDefaultBoxProperties(old, legacyBoxes?.[fresh.id]);
      for (const key of defaultBoxProperties) merged[key] = fresh[key];
      // One box property differs from the old default: the user placed this layer by
      // hand, so keep its box from now on.
      if (defaultBoxProperties.length > 0 && defaultBoxProperties.length < 4) keepOwnBox = true;
      if (defaultBoxProperties.length >= 3) {
        for (const key of ["fill", "fontSize", "minFontSize", "fontFamily", "fontWeight", "lineHeight", "align", "shadow", "radius", "stroke", "strokeWidth"]) {
          if (fresh[key] !== undefined) merged[key] = fresh[key];
        }
      }
    }
    // A business poster template owns its palette and type scale. When the chosen
    // template changes (or an older poster has no palette marker yet), take the fresh
    // colours, weights and sizes so the palette and reflowed rows really apply.
    const paletteChanged = fresh.posterPalette && old.posterPalette !== fresh.posterPalette;
    if (fresh.posterPalette) merged.posterPalette = fresh.posterPalette;
    if (paletteChanged) {
      for (const key of ["fill", "radius", "stroke", "strokeWidth", "fontFamily", "fontWeight", "fontSize", "minFontSize", "align", "lineHeight", "shadow"]) {
        if (fresh[key] !== undefined) merged[key] = fresh[key];
      }
    }
    if (forceStyle) for (const [key, oldValue] of Object.entries(forceStyle)) if (fresh[key] !== undefined && merged[key] === oldValue) merged[key] = fresh[key];
    // The quote panel follows the theme unless the user gave it a custom fill.
    if (fresh.id === "quote-panel" && [QUOTE_PANEL_DARK, QUOTE_PANEL_LIGHT].includes(merged.fill)) merged.fill = fresh.fill;
    if (project.studioId === "biodata") {
      // Biodata uses one shared style panel and automatic section pagination.
      // Generated layers always take fresh geometry, page assignment and style so
      // older per-layer edits cannot override the panel or overlap rows.
      for (const key of ["x", "y", "width", "height", "page", "fill", "fontSize", "minFontSize", "fontFamily", "fontWeight", "lineHeight", "align", "shadow", "stroke", "strokeWidth", "radius"]) {
        if (fresh[key] !== undefined) merged[key] = fresh[key];
      }
      if (fresh.page === undefined) merged.page = 0;
    } else if (!old.userMoved && !merged.userMoved && !keepOwnBox) { merged.x = fresh.x; merged.y = fresh.y; merged.width = fresh.width; merged.height = fresh.height; }
    if (fresh.type === "text") {
      // A template text layer starts hidden while empty. Show it as soon as it has text,
      // unless the user hid it on purpose.
      if (!old.text && fresh.text) merged.visible = true;
      if (!old.userHidden && String(merged.text || "").trim() && merged.visible === false) merged.visible = true;
      merged.text = fresh.text;
    }
    // Contact-strip text sat underneath the strip panel (zIndex 20) and never showed.
    if (CONTACT_TEXT_LAYER_IDS.includes(fresh.id) && Number(merged.zIndex) < 21) merged.zIndex = 21;
    if (fresh.type === "image") {
      merged.assetId = fresh.assetId; merged.visible = !!fresh.assetId && (!old.assetId || old.visible !== false); merged.slot = fresh.slot;
      merged.zoom = project.content.state?.[fresh.slot === "p" ? "q" : fresh.slot]?.zoom ?? fresh.zoom;
      merged.px = project.content.state?.[fresh.slot === "p" ? "q" : fresh.slot]?.px ?? fresh.px;
      merged.py = project.content.state?.[fresh.slot === "p" ? "q" : fresh.slot]?.py ?? fresh.py;
    }
    return merged;
  });
  for (const layer of project.document.layers || []) if (!layer.templateLayer && !next.some((item) => item.id === layer.id)) next.push(layer);
  project.document.layers = next;
  if (migrateBusinessLayout) {
    project.content.state ||= {};
    project.content.state.biz ||= {};
    project.content.state.biz.layoutVersion = 2;
  }
  return project;
}

export function createStudioProject(studioId, { form = {}, state = {}, assetIds = {}, title = null, template = "legacy" } = {}) {
  const defaults = deepMerge(DEFAULT_LEGACY_STATE, state);
  const contentForm = { ...defaultLegacyForm(), ...deepClone(form) };
  const defaultSizeKey = PRESET_BY_STUDIO[studioId] || "square";
  const sizeKey = state?.size || defaultSizeKey;
  defaults.tab = LEGACY_TAB[studioId] || studioId;
  defaults.size = sizeKey;
  const size = CANVAS_PRESETS[sizeKey] || CANVAS_PRESETS[defaultSizeKey];
  const design = {
    theme: defaults.theme || "paithani", font: defaults.font || "Tiro Devanagari Marathi", color: defaults.color || "#ffffff",
    fontScale: defaults.fontScale ?? 1, stickers: defaults.stickers ?? true, watermark: defaults.watermark ?? true,
    bgDark: defaults.bgDark ?? true, bgOverlay: defaults.bgOverlay ?? .45, sizeKey
  };
  const project = createProject({
    studioId, title: title || `${STUDIO_TITLES[studioId]} · ${template === "starter" ? "नमुना डिझाईन" : "मराठी डिझाईन"}`,
    size, background: "#fff7ed", layers: [],
    content: { form: contentForm, state: defaults, assetIds: deepClone(assetIds), template }, design
  });
  project.content.removedLayerIds = [];
  if (template === "legacy") project.document.layers = buildStudioLayers(project).map((layer) => ({ ...layer, templateLayer: true }));
  return project;
}

export function updateBoundContent(project, layer) {
  if (!layer?.contentKey) return;
  const [scope, key] = layer.contentKey.split(".");
  if (scope === "form") project.content.form[key] = layer.text;
  else if (scope === "state") {
    const parts = layer.contentKey.split(".").slice(1);
    let target = project.content.state;
    while (parts.length > 1) target = target[parts.shift()] ||= {};
    target[parts[0]] = layer.text;
  }
}
