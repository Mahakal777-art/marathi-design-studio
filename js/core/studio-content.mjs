import { createProject, createTextLayer, createRectLayer, createImageLayer, createId, CANVAS_PRESETS, deepClone } from "./project-model.mjs";
import { DEFAULT_LEGACY_STATE, QUOTES, INV, BIZ, BD_IDS, INV_IDS, BIZ_IDS } from "../data/legacy-data.mjs";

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

function makeQuote(project) {
  const { width: w, height: h } = project.document.size;
  const story = h > 1400, state = project.content.state, form = project.content.form;
  const q = state.q, profile = state.profile;
  const layers = [panel("quote-panel", "सुविचाराची चौकट", 90, story ? 480 : 330, w - 180, story ? 650 : 550, "rgba(40,12,36,.45)", "rgba(232,180,74,.85)", 30, 2)];
  const photoY = story ? 210 : 130, photoSize = story ? 220 : 190;
  layers.push(photoLayer(project, "p", { x: (w - photoSize) / 2, y: photoY, width: photoSize, height: photoSize }, { shape: "circle", zoomState: q, name: "तुमचा फोटो" }));
  const qText = q.text || "तुमचा सुविचार येथे लिहा...";
  layers.push(t("quote-text", "मुख्य सुविचार", qText, 140, story ? 560 : 390, w - 280, story ? 520 : 430,
    { contentKey: "state.q.text", fill: project.design.color || "#fff3d6", fontFamily: project.design.font, fontSize: story ? 60 : 58, fontWeight: 700, align: "center", lineHeight: 1.48, shadow: true }));
  layers.push(t("quote-sender-label", "शुभेच्छुक", profile.name ? "शुभेच्छुक" : "", 160, h - (story ? 380 : 270), w - 320, 56,
    { fill: project.design.color || "#fff3d6", fontSize: 30, align: "center", fontWeight: 500 }));
  layers.push(t("quote-sender", "पाठवणाऱ्याचे नाव", profile.name || "", 140, h - (story ? 320 : 220), w - 280, 72,
    { contentKey: "state.profile.name", fill: project.design.color || "#fff3d6", fontSize: 46, fontFamily: project.design.font, align: "center" }));
  layers.push(t("quote-subtitle", "उपशीर्षक", profile.sub || "", 140, h - (story ? 255 : 160), w - 280, 55,
    { contentKey: "state.profile.sub", fill: project.design.color || "#fff3d6", fontSize: 28, align: "center" }));
  return layers;
}

const BIODATA_ROWS = [
  ["जन्मतारीख", "bdDob"], ["जन्मवेळ", "bdTob"], ["जन्मठिकाण", "bdPob"], ["उंची", "bdHeight"], ["रक्तगट", "bdBlood"],
  ["वर्ण", "bdComplexion"], ["शिक्षण", "bdEdu"], ["नोकरी / व्यवसाय", "bdJob"], ["वार्षिक उत्पन्न", "bdIncome"], ["जात / पोटजात", "bdCaste"],
  ["गोत्र", "bdGotra"], ["कुलदैवत", "bdKul"], ["राशी / नक्षत्र", "bdRashi"], ["मंगळ", "bdMangal"], ["देवक", "bdDevak"],
  ["वडिलांचे नाव व व्यवसाय", "bdFather"], ["आईचे नाव", "bdMother"], ["भावंडे", "bdSiblings"], ["मामाचे नाव व गाव", "bdMama"],
  ["पत्ता", "bdAddress"], ["संपर्क क्रमांक", "bdPhone"], ["अपेक्षा", "bdExpect"]
];
function makeBiodata(project) {
  const { width: w, height: h } = project.document.size, form = project.content.form, state = project.content.state;
  const hasPhoto = !!project.content.assetIds?.bd;
  const photoShape = state.bd.shape === "circle" ? "circle" : "rect";
  const photoTop = 210;
  const photoWidth = photoShape === "circle" ? 170 : 190;
  const photoHeight = photoShape === "circle" ? 170 : 230;
  const nameY = hasPhoto ? photoTop + photoHeight + 36 : 245;
  const nameH = 64;
  const layers = [
    panel("biodata-paper", "बायोडाटा कागद", 55, 55, w - 110, h - 110, "rgba(255,253,245,.94)", "#c9962d", 24, 1),
    t("biodata-header", "मंगलाचरण", form.bdHeader || state.bd.header, 100, 100, w - 200, 56,
      { contentKey: "form.bdHeader", fill: "#b23a00", fontFamily: '"Tiro Devanagari Marathi", serif', fontSize: 34, align: "center", fontWeight: 700 }),
    t("biodata-gender", "वर / वधू", state.bd.gender === "वधू" || form.bdGender === "वधू" ? "वधू परिचय" : "वर परिचय", 100, 155, w - 200, 52,
      { contentKey: "state.bd.genderLabel", fill: "#8a5a00", fontFamily: '"Rozha One", serif', fontSize: 30, align: "center" }),
    photoLayer(project, "bd", { x: (w - photoWidth) / 2, y: photoTop, width: photoWidth, height: photoHeight }, { shape: photoShape, zoomState: state.bd, name: "बायोडाटा फोटो" }),
    t("biodata-name", "पूर्ण नाव", form.bdName || "पूर्ण नाव", 130, nameY, w - 260, nameH,
      { contentKey: "form.bdName", fill: "#2a1a0e", fontFamily: project.design.font, fontSize: 44, align: "center", fontWeight: 800 })
  ];
  let y = nameY + nameH + 20;
  const xLabel = 105, xValue = 430, labelW = 300, valueW = w - xValue - 95;
  const baseFont = h > 1800 ? 26 : 23;
  const populated = BIODATA_ROWS.map(([label, key]) => ({ label, key, val: String(form[key] || "") })).filter((row) => row.val.trim());
  const estimates = populated.map(({ val }) => Math.max(1, Math.ceil([...val].length / Math.max(16, Math.floor(valueW / (baseFont * .95))))));
  const estimatedTotal = estimates.reduce((sum, lines) => sum + Math.max(43, lines * baseFont * 1.35 + 8) + 3, 0);
  const available = Math.max(300, h - 180 - y);
  const scale = estimatedTotal > available ? Math.max(.68, available / estimatedTotal) : 1;
  const fontSize = Math.max(16, Math.floor(baseFont * scale));
  for (const { label, key, val } of populated) {
    const estimatedLines = Math.max(1, Math.ceil([...val].length / Math.max(16, Math.floor(valueW / (fontSize * .95)))));
    const rowH = Math.max(38, estimatedLines * fontSize * 1.45 + 8);
    layers.push(t(`biodata-label-${key}`, label, label, xLabel, y, labelW, rowH,
      { fill: "#8a5a00", fontSize, fontWeight: 650 }));
    layers.push(t(`biodata-value-${key}`, label, val, xValue, y, valueW, rowH,
      { contentKey: `form.${key}`, fill: "#2a1a0e", fontSize, fontWeight: 500 }));
    y += rowH + 3;
  }
  layers.push(t("biodata-footer", "बायोडाटा सजावट", "❦ ═══ ✦ ═══ ❦", 100, h - 115, w - 200, 45,
    { fill: "#8a5a00", fontFamily: '"Tiro Devanagari Marathi", serif', fontSize: 24, align: "center" }));
  return layers;
}

function makeInvitation(project) {
  const { width: w, height: h } = project.document.size, story = h > 1400;
  const state = project.content.state, form = project.content.form, type = INV[state.inv.type] || INV["लग्न"];
  let y = story ? 170 : 95;
  const layers = [
    panel("invitation-frame", "आमंत्रण चौकट", 48, 48, w - 96, h - 96, "rgba(255,255,255,.18)", "rgba(255,240,210,.85)", 42, 1),
    t("invitation-header", "मंगलाचरण", form.invHeader || state.inv.header, 100, y, w - 200, 54,
      { contentKey: "form.invHeader", fill: project.design.color, fontFamily: '"Tiro Devanagari Marathi", serif', fontSize: 30, align: "center", shadow: true })
  ]; y += story ? 90 : 70;
  layers.push(t("invitation-title", "कार्यक्रम शीर्षक", type.title, 100, y, w - 200, 90,
    { fill: "#c9962d", fontFamily: '"Rozha One", serif', fontSize: story ? 54 : 44, align: "center" })); y += 110;
  layers.push(photoLayer(project, "inv", { x: (w - 190) / 2, y, width: 190, height: 190 }, { shape: "circle", zoomState: state.inv, name: "आमंत्रण फोटो" }));
  if (project.content.assetIds?.inv) y += 225;
  const n1 = form.invName1 || type.ph[0], n2 = form.invName2 || type.ph[1];
  layers.push(t("invitation-name1", type.n1, n1, 90, y, w - 180, 78, { contentKey: "form.invName1", fill: project.design.color, fontFamily: project.design.font, fontSize: story ? 68 : 58, align: "center", shadow: true })); y += 85;
  layers.push(t("invitation-and", "मधला अलंकार", state.inv.type === "लग्न" || state.inv.type === "साखरपुडा" ? "❧ व ❧" : "❧", 100, y, w - 200, 55, { fill: "#c9962d", fontFamily: '"Yatra One", serif', fontSize: 38, align: "center" })); y += 60;
  layers.push(t("invitation-name2", type.n2, n2, 90, y, w - 180, 78, { contentKey: "form.invName2", fill: project.design.color, fontFamily: project.design.font, fontSize: story ? 68 : 58, align: "center", shadow: true })); y += 95;
  const verse = form.invVerse || type.verses[0];
  layers.push(panel("invitation-verse-panel", "काव्यपंक्ती पार्श्वभूमी", 90, y, w - 180, 250, "rgba(255,248,230,.18)", "rgba(232,180,74,.7)", 24, 5));
  layers.push(t("invitation-verse", "काव्यपंक्ती", verse, 120, y + 24, w - 240, 205,
    { contentKey: "form.invVerse", fill: project.design.color, fontFamily: '"Tiro Devanagari Marathi", serif', fontSize: story ? 31 : 27, align: "center", lineHeight: 1.5, shadow: true })); y += 280;
  const details = [["दिनांक", "invDate"], ["वेळ", "invTime"], ["स्थळ", "invVenue"]];
  for (const [label, key] of details) {
    const value = form[key] || ""; if (!value) continue;
    const icon = key === "invDate" ? "📅" : key === "invTime" ? "🕒" : "📍";
    layers.push(t(`invitation-${key}`, label, `${icon}  ${value}`, 105, y, w - 210, key === "invVenue" ? 92 : 58,
      { contentKey: `form.${key}`, fill: project.design.color, fontSize: story ? 32 : 28, align: "center", lineHeight: 1.45, shadow: true }));
    y += key === "invVenue" ? 100 : 64;
  }
  layers.push(t("invitation-host-label", "निमंत्रक लेबल", "आपले नम्र / निमंत्रक", 100, Math.min(y + 8, h - 320), w - 200, 42,
    { fill: "#e8b44a", fontSize: 24, align: "center" }));
  layers.push(t("invitation-host", "आमंत्रक", form.invHost, 100, Math.min(y + 52, h - 275), w - 200, 60,
    { contentKey: "form.invHost", fill: project.design.color, fontFamily: project.design.font, fontSize: 36, align: "center" }));
  layers.push(t("invitation-phone", "संपर्क", form.invPhone ? `📞 ${form.invPhone}` : "", 100, Math.min(y + 110, h - 210), w - 200, 48,
    { contentKey: "form.invPhone", fill: project.design.color, fontSize: 26, align: "center" }));
  layers.push(t("invitation-footer", "तळटीप", form.invFooter || "आपली उपस्थिती प्रार्थनीय आहे", 100, h - 155, w - 200, 54,
    { contentKey: "form.invFooter", fill: project.design.color, fontFamily: '"Tiro Devanagari Marathi", serif', fontSize: 26, align: "center" }));
  return layers;
}

function makeBusiness(project) {
  const { width: w, height: h } = project.document.size, story = h > 1400;
  const form = project.content.form, state = project.content.state, bizType = state.biz.type;
  const category = BIZ[bizType] || BIZ["खास ऑफर"];
  const headerY = story ? 110 : 52, nameY = story ? 145 : 76;
  const nameHeight = story ? 184 : 176, photoY = story ? 350 : 250;
  const photoHeight = story ? 430 : 290, logoSize = story ? 132 : 112;
  const contentY = photoY + photoHeight + (story ? 24 : 18);
  const footerTop = h - (story ? 245 : 190);
  const layers = [
    panel("business-header-panel", "व्यवसाय शीर्षक पट्टी", 42, headerY, w - 84, nameHeight + 18, "rgba(255,250,241,.94)", "rgba(185,77,53,.45)", 26, 2),
    photoLayer(project, "logo", { x: 76, y: nameY + 8, width: logoSize, height: logoSize }, { shape: "circle", zoomState: state.logo || {}, name: "व्यवसायाचा लोगो" }),
    t("business-name", "दुकान / व्यवसायाचे नाव", form.bizName || "तुमच्या दुकानाचे नाव", 195, nameY + 2, w - 265, nameHeight - 4,
      { contentKey: "form.bizName", fill: "#26372e", fontFamily: '"Noto Sans Devanagari", sans-serif', fontSize: 46, minFontSize: 14, align: "center", shadow: false, lineHeight: 1.28 }),
    photoLayer(project, "biz", { x: 120, y: photoY, width: w - 240, height: photoHeight }, { shape: "rect", zoomState: state.biz || {}, name: "उत्पादन / दुकान फोटो" }),
    t("business-headline", "मुख्य हेडलाइन", form.bizHead || "खास ऑफर!", 80, contentY, w - 160, story ? 150 : 112,
      { contentKey: "form.bizHead", fill: category.accent, fontFamily: '"Noto Sans Devanagari", sans-serif', fontSize: 68, minFontSize: 22, align: "center", shadow: true, lineHeight: 1.3 }),
    t("business-description", "वर्णन / वस्तूंची यादी", form.bizDesc || "", 100, contentY + (story ? 165 : 122), w - 200, story ? 235 : 105,
      { contentKey: "form.bizDesc", fill: "#26372e", fontSize: 29, minFontSize: 16, align: "center", shadow: false, lineHeight: 1.45 }),
    t("business-badge", "ऑफर बॅज", form.bizBadge || category.badge, w - 270, photoY + 20, 170, 126,
      { contentKey: "form.bizBadge", fill: "#fffaf1", fontFamily: '"Noto Sans Devanagari", sans-serif', fontSize: 34, minFontSize: 16, align: "center", shadow: true }),
    t("business-price", "किंमत", form.bizPrice || "", 100, h - (story ? 475 : 310), w - 200, 54,
      { contentKey: "form.bizPrice", fill: "#b94d35", fontFamily: '"Noto Sans Devanagari", sans-serif', fontSize: 44, minFontSize: 20, align: "center" }),
    t("business-validity", "वैधता", form.bizValid ? `⏳ ${form.bizValid}` : "", 100, h - (story ? 405 : 254), w - 200, 44,
      { contentKey: "form.bizValid", fill: "#26372e", fontSize: 24, minFontSize: 16, align: "center" }),
    panel("business-contact-strip", "संपर्क पट्टी", 42, footerTop, w - 84, story ? 195 : 170, category.accent, null, 24, 20),
    t("business-phone", "फोन / WhatsApp", form.bizPhone ? `📞 ${form.bizPhone}` : "📞 तुमचा फोन नंबर", 72, footerTop + 22, w - 144, 62,
      { contentKey: "form.bizPhone", fill: "#ffffff", fontSize: 38, minFontSize: 20, align: "center", fontWeight: 800 }),
    t("business-owner", "मालकाचे नाव", form.bizOwner || "", 72, footerTop + 88, w - 144, 40,
      { contentKey: "form.bizOwner", fill: "#ffffff", fontSize: 23, minFontSize: 16, align: "center" }),
    t("business-address", "पत्ता", form.bizAddress || "", 72, footerTop + 128, w - 144, 38,
      { contentKey: "form.bizAddress", fill: "#ffffff", fontSize: 21, minFontSize: 15, align: "center" })
  ];
  return layers;
}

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
    if (migrateBusinessLayout) {
      const defaultBoxProperties = matchingLegacyDefaultBoxProperties(old, legacyBoxes?.[fresh.id]);
      for (const key of defaultBoxProperties) merged[key] = fresh[key];
      if (defaultBoxProperties.length >= 3) {
        for (const key of ["fill", "fontSize", "minFontSize", "fontFamily", "fontWeight", "lineHeight", "align", "shadow", "radius", "stroke", "strokeWidth"]) {
          if (fresh[key] !== undefined) merged[key] = fresh[key];
        }
      }
    }
    if (forceStyle) for (const [key, oldValue] of Object.entries(forceStyle)) if (fresh[key] !== undefined && merged[key] === oldValue) merged[key] = fresh[key];
    if (fresh.type === "text") merged.text = fresh.text;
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
