import {
  CANVAS_PRESETS, createId, createTextLayer, deepClone, getLayers, getProjectSize, validateProject, upgradeProject
} from "./core/project-model.mjs";
import { ProjectHistory } from "./core/history.mjs";
import { StudioStorage } from "./core/storage.mjs";
import { ImageAssetCache, processImageFile } from "./core/image-assets.mjs";
import { migrateLegacyLocalStorage } from "./core/legacy-migration.mjs";
import { CanvasRenderer } from "./core/canvas-renderer.mjs";
import { EditorController } from "./core/editor-controller.mjs";
import { BIODATA_SECTIONS, createStudioProject, defaultLegacyForm, getBiodataStyle, STUDIO_TITLES, syncStudioLayers } from "./core/studio-content.mjs";
import { createProjectForStudio } from "./studios/registry.mjs";
import { BD_IDS, BD_SAMPLE, BIZ, BIZ_IDS, CAT_THEME, FESTIVALS, FONT_OPTIONS, INV, INV_IDS, QUOTES, TEXT_COLORS, THEME_IDS } from "./data/legacy-data.mjs";
import { buildCaption, buildPagesPdf, copyCaption, downloadBlob, exportProjectPages, exportProjectPng, printProject, shareProject } from "./core/export.mjs";
import { captureAttribution } from "./core/attribution.mjs";
import { track } from "./core/events.mjs";
import { sortLayersByZIndex } from "./core/geometry.mjs";
import { applyBusinessTemplate } from "./business-template-packs.mjs";
import { initOrderSection } from "./order-section.mjs";

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const TAB_BY_STUDIO = { quote: "quote", biodata: "biodata", invitation: "invite", business: "business" };
const STUDIO_BY_TAB = { quote: "quote", biodata: "biodata", invite: "invitation", business: "business" };
const PHOTO_CONFIG = { p: { input: "pPhoto", label: "pPhotoLbl", remove: "pPhotoRemove", field: "zoomField", zoom: "pZoom", max: 900 }, bd: { input: "bdPhoto", label: "bdPhotoLbl", remove: "bdPhotoRemove", field: "bdZoomField", zoom: "bdZoom", max: 1000 }, inv: { input: "invPhoto", label: "invPhotoLbl", remove: "invPhotoRemove", field: "invZoomField", zoom: "invZoom", max: 1000 }, biz: { input: "bizPhoto", label: "bizPhotoLbl", remove: "bizPhotoRemove", field: "bizZoomField", zoom: "bizZoom", max: 1400 }, logo: { input: "logoPhoto", label: "logoPhotoLbl", remove: "logoPhotoRemove", field: null, zoom: "logoZoom", max: 700 }, bg: { input: "bgPhoto", label: "bgPhotoLbl", max: 1920 } };
const FORM_IDS = [...BD_IDS, ...INV_IDS, ...BIZ_IDS];
const SIZE_KEYS = Object.keys(CANVAS_PRESETS);

async function loadFontFamily(family, sampleText = "मराठी") {
  if (!document.fonts?.load) return false;
  await document.fonts.ready;
  // Load the declared regular face; the canvas can synthesize bold weights where needed.
  const faces = await document.fonts.load(`400 24px "${family}"`, sampleText || "मराठी");
  return faces.some((face) => face.status === "loaded");
}
async function loadProjectFonts(project) {
  const available = new Set(FONT_OPTIONS.map((font) => font.id));
  const required = new Map();
  const addFontText = (family, text) => {
    if (!family || !available.has(family)) return;
    if (!required.has(family)) required.set(family, new Set(["मराठी"]));
    if (text) for (const glyph of String(text)) required.get(family).add(glyph);
  };
  addFontText(project.design?.font, "मराठी");
  if (project.studioId === "biodata") addFontText(getBiodataStyle(project).font, "मराठी");
  for (const layer of project.document?.layers || []) {
    if (layer.type !== "text") continue;
    const family = [...available].find((candidate) => layer.fontFamily?.includes(candidate)) || project.design?.font;
    addFontText(family, layer.text);
  }
  const results = await Promise.all([...required.entries()].map(async ([family, glyphs]) => {
    try {
      return await loadFontFamily(family, [...glyphs].join("")) ? null : family;
    } catch (error) {
      console.warn(`Font load failed: ${family}`, error);
      return family;
    }
  }));
  return results.filter(Boolean);
}

let storage, assetCache, renderer, editor, history;
let activeProject = null;
let projects = [];
let dirtyTimer = null;
let historyTimer = null;
let saveChain = Promise.resolve();
let deferredInstallPrompt = null;
let modalTrigger = null;
let toastTimer = null;
let booted = false;
let bootStage = "module startup";
let overflowIds = [];

function toast(message, duration = 2400) {
  const el = $("#toast"); if (!el) return;
  el.textContent = message; el.classList.add("show"); clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), duration);
}
function appError(message, error) {
  console.error(message, error);
  toast(message, 4200);
}
function parseLocal(key, fallback) {
  try { const raw = localStorage.getItem(`ms_${key}`); return raw == null ? fallback : JSON.parse(raw); }
  catch { return fallback; }
}
function mergeObjects(base, extra) {
  const result = deepClone(base);
  for (const [key, value] of Object.entries(extra || {})) {
    if (value && typeof value === "object" && !Array.isArray(value) && result[key] && typeof result[key] === "object") result[key] = mergeObjects(result[key], value);
    else result[key] = deepClone(value);
  }
  return result;
}
function createStarterProject(studioId) {
  const project = upgradeProject(createProjectForStudio(studioId));
  project.title = `${STUDIO_TITLES[studioId]} · नमुना डिझाईन`;
  project.content = { form: defaultLegacyForm(), state: mergeObjects(DEFAULT_LEGACY_STATE, { tab: TAB_BY_STUDIO[studioId] }), assetIds: {}, template: "starter", removedLayerIds: [] };
  project.design = { ...project.design, theme: "paithani", font: "Tiro Devanagari Marathi", color: "#ffffff", sizeKey: SIZE_KEYS.find((key) => CANVAS_PRESETS[key].width === project.document.size.width && CANVAS_PRESETS[key].height === project.document.size.height) || "square" };
  return project;
}
function currentStudio() { return activeProject?.studioId || "quote"; }
function activeForm() { return activeProject?.content?.form || {}; }
function activeState() { return activeProject?.content?.state || {}; }
function activeDesign() { return activeProject?.design || {}; }
function setSaveStatus(text, state = "") {
  const el = $("#saveStatus"); if (!el) return;
  el.textContent = text; el.dataset.state = state;
}
function scheduleSave() {
  if (!activeProject || !storage) return;
  const temporary = storage.mode === "memory";
  clearTimeout(dirtyTimer);
  setSaveStatus(temporary ? "या सत्रात बदल जतन होत आहेत…" : "तुमचे डिझाईन जतन होत आहे…", temporary ? "warning" : "");
  dirtyTimer = setTimeout(() => { void saveActiveProject().catch(() => {}); }, 380);
}
async function saveActiveProject(projectToSave = activeProject) {
  if (!projectToSave || !storage) return;
  const snapshot = deepClone(projectToSave);
  saveChain = saveChain.catch(() => {}).then(async () => {
    const validation = validateProject(snapshot);
    if (!validation.ok) throw new Error(validation.errors.join("; "));
    const saved = await storage.saveProject(snapshot);
    const index = projects.findIndex((item) => item.id === saved.id);
    if (index >= 0) projects[index] = saved; else projects.push(saved);
    if (activeProject?.id === saved.id) activeProject.updatedAt = saved.updatedAt;
    await storage.setMeta("last-active-project", saved.id);
    setSaveStatus(storage.mode === "memory" ? "या सत्रात बदल जतन झाले. ब्राउझर बंद केल्यावर ते उपलब्ध राहणार नाहीत." : "तुमचे सर्व बदल जतन झाले.", storage.mode === "memory" ? "warning" : "success");
    if (overflowIds.length) setSaveStatus("काही मजकूर चौकटीत पूर्ण बसत नाही.", "warning");
    renderProjectSelect();
  }).catch((error) => {
    setSaveStatus("डिझाईन जतन करता आले नाही.", "error"); appError("डिझाईन जतन करता आले नाही. कृपया डिव्हाइसवरील जागा तपासा.", error);
    throw error;
  });
  return saveChain;
}
async function flushActiveProject() {
  clearTimeout(dirtyTimer); clearTimeout(historyTimer);
  if (history?.pending && activeProject) history.commit(activeProject);
  renderHistoryButtons();
  if (activeProject) await saveActiveProject(activeProject);
}
function commitPendingHistory() {
  clearTimeout(historyTimer);
  if (history?.pending) history.commit(activeProject);
  renderHistoryButtons();
  scheduleSave();
}
function beginFormHistory() {
  history?.begin(activeProject);
  clearTimeout(historyTimer);
}
function afterProjectMutation({ sync = true, save = true, syncOptions = null } = {}) {
  if (sync && activeProject.content?.template !== "starter") syncStudioLayers(activeProject, syncOptions || undefined);
  renderer?.requestRender();
  renderLayerList(editor?.selected()?.id || null);
  if (currentStudio() === "biodata") { renderBiodataCustomRows(); renderBdPageNav(); }
  if (save) scheduleSave();
}
function mutateProject(mutator, { sync = true, persist = true, syncOptions = null } = {}) {
  if (!activeProject) return;
  history.begin(activeProject);
  mutator(activeProject);
  history.commit(activeProject);
  afterProjectMutation({ sync, save: persist, syncOptions });
  renderHistoryButtons();
  updateProjectUi();
}
function mutateProjectDebounced(mutator, { sync = true } = {}) {
  beginFormHistory();
  mutator(activeProject);
  if (sync && activeProject.content?.template !== "starter") syncStudioLayers(activeProject);
  renderer.requestRender();
  clearTimeout(historyTimer);
  historyTimer = setTimeout(() => commitPendingHistory(), 420);
  renderHistoryButtons();
}
async function setActiveProject(project) {
  const nextProject = upgradeProject(project);
  const validation = validateProject(nextProject);
  if (!validation.ok) throw new Error(`प्रकल्प डेटा अवैध: ${validation.errors.join("; ")}`);
  activeProject = nextProject;
  // Font downloads must not block IndexedDB restoration or project-selector rendering.
  // Render immediately with the system fallback, then repaint when the selected
  // project's fonts settle. Ignore stale completions after the user switches projects.
  const projectFontLoad = loadProjectFonts(nextProject);
  if (!renderer) {
    renderer = new CanvasRenderer({
      canvas: $("#preview"), project: activeProject, assetCache,
      onSelectionChange: (layer) => { if (editor) editor.onSelection(layer); updateSelectionUi(layer); renderLayerList(layer?.id || null); },
      onEditStart: () => history.begin(activeProject),
      onEditEnd: () => { history.commit(activeProject); renderHistoryButtons(); scheduleSave(); },
      onProjectChange: (_project, meta = {}) => { if (!meta.preview) scheduleSave(); updateProjectUi(); },
      onOverflow: (ids) => { overflowIds = ids; updateOverflowStatus(); }
    });
  } else renderer.setProject(activeProject);
  history = new ProjectHistory(100);
  editor = new EditorController({ project: activeProject, renderer, history, onChange: () => { afterProjectMutation(); renderHistoryButtons(); }, onSelection: updateSelectionUi, onReplace: (project) => { activeProject = project; } });
  renderer.assetCache = assetCache;
  renderer.loadProjectAssets();
  hydrateForm();
  renderStudioTabs();
  renderStudioChoices();
  renderProjectSelect();
  renderLayerList(null);
  updateProjectUi();
  renderHistoryButtons();
  void projectFontLoad.then((unavailableFonts) => {
    if (unavailableFonts.length) console.warn("Some project fonts are unavailable; system fallback will be used:", unavailableFonts);
    if (activeProject?.id === nextProject.id) renderer?.requestRender();
  }).catch((error) => {
    console.warn("Project fonts could not be loaded; system fallback will be used:", error);
    if (activeProject?.id === nextProject.id) renderer?.requestRender();
  });
}
async function openProject(projectId) {
  await flushActiveProject();
  let project = projects.find((item) => item.id === projectId) || await storage.getProject(projectId);
  if (!project) return;
  const validation = validateProject(project);
  if (!validation.ok) { appError("ही डिझाईन उघडता आली नाही; कृपया दुसरी डिझाईन निवडा.", new Error(validation.errors.join("; "))); return; }
  const idx = projects.findIndex((item) => item.id === project.id);
  if (idx >= 0) projects[idx] = project; else projects.push(project);
  await setActiveProject(project); await storage.setMeta("last-active-project", project.id); setSaveStatus("जतन केलेली डिझाईन उघडली", "success");
}
function renderProjectSelect() {
  const select = $("#projectSelect"); if (!select) return;
  const list = [...projects].sort((a, b) => String(b.updatedAt || "").localeCompare(String(a.updatedAt || "")));
  select.replaceChildren();
  for (const project of list) {
    const option = document.createElement("option"); option.value = project.id;
    option.textContent = `${STUDIO_TITLES[project.studioId] || project.studioId} · ${project.title}`;
    select.append(option);
  }
  if (activeProject) select.value = activeProject.id;
}
function markStep(step) {
  ["#step1", "#step2", "#step3"].forEach((selector, index) => $(selector)?.classList.toggle("active", index < step));
}
function renderStudioTabs() {
  const tab = TAB_BY_STUDIO[currentStudio()];
  $$(".tabs [data-tab]").forEach((button) => { const active = button.dataset.tab === tab; button.classList.toggle("active", active); button.setAttribute("aria-selected", String(active)); });
  $$(".view").forEach((view) => { const active = view.id === `view-${tab}`; view.classList.toggle("active", active); view.hidden = !active; });
  markStep(1);
  const isBiodata = currentStudio() === "biodata";
  $("#btnPrint").style.display = isBiodata ? "block" : "none";
}
function renderStudioChoices() {
  const state = activeState();
  const quoteCat = state.q?.cat || "आजचा सुविचार";
  $("#qCats").replaceChildren();
  for (const category of Object.keys(QUOTES)) {
    const button = document.createElement("button"); button.type = "button"; button.className = `chip${quoteCat === category ? " active" : ""}`; button.dataset.category = category; button.textContent = category;
    $("#qCats").append(button);
  }
  renderQuoteList();
  renderChoiceButtons("#invTypes", Object.keys(INV), state.inv?.type, "inv-type");
  renderChoiceButtons("#bizTypes", Object.keys(BIZ), state.biz?.type, "biz-type");
  renderBusinessThemes();
  renderBusinessPosterTemplates();
  renderThemes(); renderFontChoices(); renderColors();
}
function renderBusinessPosterTemplates() {
  const root = $("#businessPosterTemplates"); if (!root) return;
  const selected = activeState().biz?.posterTemplate || "retail-premium";
  root.querySelectorAll("[data-poster-template]").forEach((button) => {
    const active = button.dataset.posterTemplate === selected;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  });
}
function renderBusinessThemes() {
  const selected = activeDesign().theme || "paithani";
  document.querySelectorAll("#bizThemes [data-biz-theme]").forEach((button) => {
    const active = button.dataset.bizTheme === selected;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  });
}
function renderChoiceButtons(selector, values, active, dataset) {
  const root = $(selector); root.replaceChildren();
  for (const value of values) {
    const button = document.createElement("button"); button.type = "button"; button.className = `chip${value === active ? " active" : ""}`;
    button.dataset[dataset === "inv-type" ? "invType" : "bizType"] = value; button.textContent = value; root.append(button);
  }
}
function renderQuoteList() {
  const category = activeState().q?.cat || "आजचा सुविचार"; const root = $("#qList"); root.replaceChildren();
  const items = QUOTES[category] || [];
  let added = 0;
  items.forEach((quote, index) => {
    if (!quote) return;
    const button = document.createElement("button"); button.type = "button"; button.className = `qitem${activeState().q?.text === quote ? " active" : ""}`;
    button.dataset.quoteIndex = String(index); button.textContent = quote; root.append(button); added += 1;
  });
  if (!added) { const empty = document.createElement("button"); empty.type = "button"; empty.disabled = true; empty.textContent = "खाली तुमचा स्वतःचा मजकूर लिहा"; root.append(empty); }
}
function renderThemes() { $$("#themes [data-t]").forEach((button) => button.classList.toggle("active", button.dataset.t === activeDesign().theme)); $("#bgField").style.display = activeDesign().theme === "photo" ? "block" : "none"; }
function renderFontChoices() { $$("#fonts [data-f]").forEach((button) => button.classList.toggle("active", button.dataset.f === activeDesign().font)); }
function renderColors() {
  const root = $("#textColors"); root.replaceChildren();
  for (const color of TEXT_COLORS) { const button = document.createElement("button"); button.type = "button"; button.className = `swatch${activeDesign().color === color ? " active" : ""}`; button.style.backgroundColor = color; button.title = color; button.setAttribute("aria-label", `मजकूर रंग ${color}`); button.dataset.color = color; root.append(button); }
}
function hydrateForm() {
  const form = activeForm(), state = activeState(), design = activeDesign();
  for (const id of FORM_IDS) { const el = document.getElementById(id); if (el) el.value = form[id] ?? ""; }
  $("#qText").value = state.q?.text || ""; $("#pName").value = state.profile?.name || ""; $("#pSub").value = state.profile?.sub || "";
  $("#qCount").textContent = String($("#qText").value.length);
  $("#bdHeader").value = form.bdHeader || state.bd?.header || "॥ श्री गणेशाय नमः ॥";
  $("#bdGender").value = form.bdGender || state.bd?.gender || "वर";
  $("#invHeader").value = form.invHeader || state.inv?.header || "॥ श्री गणेशाय नमः ॥";
  const invitation = INV[state.inv?.type] || INV["लग्न"];
  $("#invN1Lbl").textContent = invitation.n1; $("#invN2Lbl").textContent = invitation.n2;
  $("#invName1").placeholder = invitation.ph[0]; $("#invName2").placeholder = invitation.ph[1];
  $("#invVerse").value = form.invVerse || invitation.verses[state.inv?.verseIdx || 0] || invitation.verses[0];
  const bizDefaults = BIZ[state.biz?.type] || BIZ["खास ऑफर"];
  $("#bizHead").placeholder = bizDefaults.head; $("#bizBadge").placeholder = bizDefaults.badge;
  for (const [slot, config] of Object.entries(PHOTO_CONFIG)) {
    if (!config.input) continue;
    const has = !!activeProject.content.assetIds?.[slot];
    if ($("#" + config.field)) $("#" + config.field).style.display = has ? "block" : "none";
    if ($("#" + config.remove)) $("#" + config.remove).style.display = has ? "inline-flex" : "none";
    if ($("#" + config.label)) $("#" + config.label).textContent = has ? "✅ फोटो सेव्ह आहे" : slot === "bg" ? "🖼️ बॅकग्राउंड फोटो निवडा" : "📷 फोटो निवडा (ऐच्छिक)";
    const zoom = slot === "p" ? state.q?.zoom : state[slot]?.zoom;
    if (config.zoom && $("#" + config.zoom)) $("#" + config.zoom).value = String(zoom || 1);
  }
  $$("#bdPhotoShape [data-v]").forEach((button) => button.classList.toggle("active", button.dataset.v === (state.bd?.shape || "circle")));
  if (currentStudio() === "biodata") {
    const bdStyle = getBiodataStyle(activeProject);
    if ($("#bdHeadingColor")) $("#bdHeadingColor").value = bdStyle.headingColor;
    if ($("#bdLabelColor")) $("#bdLabelColor").value = bdStyle.labelColor;
    if ($("#bdValueColor")) $("#bdValueColor").value = bdStyle.valueColor;
    if ($("#bdBorderColor")) $("#bdBorderColor").value = bdStyle.borderColor;
    if ($("#bdFont")) $("#bdFont").value = bdStyle.font;
    if ($("#bdTextSize")) $("#bdTextSize").value = String(bdStyle.fontSize);
    renderBiodataCustomRows();
  }
  renderBdPageNav();
  $("#bgDark").classList.toggle("on", design.bgDark !== false); $("#stickers").classList.toggle("on", design.stickers !== false); $("#watermark").classList.toggle("on", design.watermark !== false);
  $("#bgOverlay").value = String(design.bgOverlay ?? .45); $("#fontScale").value = String(design.fontScale ?? 1);
  $("#advancedSizeSelect").value = design.sizeKey || "square";
  $$("#sizeSeg [data-s]").forEach((button) => button.classList.toggle("active", button.dataset.s === (design.sizeKey || "square")));
  renderStudioChoices(); updateProjectUi();
  const formDisabled = activeProject.content.template === "starter";
  $$("#view-quote input,#view-quote textarea,#view-biodata input,#view-biodata textarea,#view-biodata select,#view-invite input,#view-invite textarea,#view-business input,#view-business textarea").forEach((el) => { el.disabled = formDisabled; });
  if (formDisabled) toast("नमुना डिझाईन निवडले आहे. डिझाईनमधील घटक थेट बदलू शकता.");
}
function updateProjectUi() {
  if (!activeProject) return;
  $("#activeStudioName") && ($("#activeStudioName").textContent = STUDIO_TITLES[currentStudio()]);
  $("#projectTitle").value = activeProject.title || STUDIO_TITLES[currentStudio()];
  const size = getProjectSize(activeProject); $("#canvasSizeLabel") && ($("#canvasSizeLabel").textContent = `${size.width} × ${size.height}`);
  renderProjectSelect(); updateOverflowStatus();
}
function updateOverflowStatus() {
  const help = $("#layerHelp");
  const warningText = "अक्षरांचा आकार कमी करा किंवा मजकूर थोडक्यात लिहा.";
  const defaultText = "डिझाईनमधील घटक निवडून त्याचा मजकूर, रंग, आकार किंवा जागा बदला.";
  if (overflowIds.length) { setSaveStatus("काही मजकूर चौकटीत पूर्ण बसत नाही.", "warning"); if (help) help.textContent = warningText; }
  else if (help && help.textContent === warningText) help.textContent = defaultText;
}
function renderHistoryButtons() { $("#btnUndo").disabled = !history?.canUndo; $("#btnRedo").disabled = !history?.canRedo; }
function renderLayerList(selectedId = null) {
  const root = $("#layerList"); if (!root || !activeProject) return;
  root.replaceChildren();
  for (const layer of sortLayersByZIndex(getLayers(activeProject)).reverse()) {
    const item = document.createElement("li"); item.className = "layer-item"; item.classList.toggle("is-selected", layer.id === selectedId); item.dataset.layerId = layer.id;
    const select = document.createElement("button"); select.type = "button"; select.className = "layer-select"; const typeNames = { text: "मजकूर", rect: "चौकट", image: "फोटो", ellipse: "आकार", sticker: "स्टिकर" }; select.textContent = `${layer.name} · ${typeNames[layer.type] || "घटक"}`; select.addEventListener("click", () => editor.select(layer.id));
    const visible = document.createElement("button"); visible.type = "button"; visible.className = "layer-mini"; visible.title = layer.visible === false ? "दाखवा" : "लपवा"; visible.textContent = layer.visible === false ? "◉" : "◌"; visible.setAttribute("aria-label", visible.title); visible.addEventListener("click", () => editor.setVisible(layer.id, layer.visible === false));
    const lock = document.createElement("button"); lock.type = "button"; lock.className = "layer-mini"; lock.title = layer.locked ? "बदल करण्यासाठी उघडा" : "बदल रोखा"; lock.textContent = layer.locked ? "🔒" : "🔓"; lock.setAttribute("aria-label", lock.title); lock.addEventListener("click", () => editor.setLocked(layer.id, !layer.locked));
    item.append(select, visible, lock); root.append(item);
  }
}
function updateSelectionUi(layer) {
  const fields = ["layerName", "layerX", "layerY", "layerW", "layerH", "layerFontSize", "layerFill", "layerAlign", "layerText"];
  const selected = layer || null;
  $("#selectedLayerLabel") && ($("#selectedLayerLabel").textContent = selected ? `निवडलेला घटक: ${selected.name}` : "बदल करण्यासाठी डिझाईनमधील घटक निवडा.");
  for (const id of fields) { const el = $("#" + id); if (!el) continue; el.disabled = !selected || (selected.locked && id !== "layerName"); }
  const isText = selected?.type === "text"; $("#layerText").disabled = !isText || !!selected?.locked; $("#layerFontSize").disabled = !isText || !!selected?.locked; $("#layerAlign").disabled = !isText || !!selected?.locked;
  $("#layerFontField").style.display = isText ? "block" : "none"; $("#layerAlignField").style.display = isText ? "block" : "none";
  $("#layerColorField").style.display = selected && ["text", "rect", "ellipse", "sticker"].includes(selected.type) ? "block" : "none";
  if (selected) {
    $("#layerName").value = selected.name || ""; $("#layerX").value = Math.round(selected.x); $("#layerY").value = Math.round(selected.y);
    $("#layerW").value = Math.round(selected.width); $("#layerH").value = Math.round(selected.height);
    $("#layerText").value = isText ? selected.text : ""; $("#layerFontSize").value = selected.fontSize || 40;
    $("#layerFill").value = /^#[0-9a-f]{6}$/i.test(selected.fill || "") ? selected.fill : "#ffffff"; $("#layerAlign").value = selected.align || "left";
  } else { for (const id of fields) if ($( "#" + id)) $("#" + id).value = ""; }
  for (const id of ["bringForward", "sendBackward", "toggleLayerVisibility", "toggleLayerLock", "deleteLayer"]) $("#" + id).disabled = !selected;
  if (selected) { $("#toggleLayerVisibility").textContent = selected.visible === false ? "दाखवा" : "लपवा"; $("#toggleLayerLock").textContent = selected.locked ? "बदल सुरू करा" : "बदल रोखा"; }
  renderBdPageNav();
}
function bdMarathiDigits(value) { return String(value).replace(/\d/g, (digit) => "०१२३४५६७८९"[Number(digit)]); }
function renderBiodataCustomRows() {
  const root = $("#bdCustomRows"); if (!root || currentStudio() !== "biodata" || !activeProject) return;
  const rows = Array.isArray(activeProject.content.customRows) ? activeProject.content.customRows : [];
  root.replaceChildren();
  for (const row of rows) {
    const item = document.createElement("li"); item.className = "bd-custom-item"; item.dataset.customRowId = row.id || "";
    const section = BIODATA_SECTIONS.find((entry) => entry.id === row.section) || BIODATA_SECTIONS[0];
    const text = document.createElement("span");
    const label = document.createElement("strong"); label.textContent = row.label || "अतिरिक्त माहिती";
    const sectionTag = document.createElement("small"); sectionTag.textContent = section.label;
    const value = document.createElement("span"); value.className = "bd-custom-value"; value.textContent = row.value || "";
    text.append(label, " ", sectionTag, document.createElement("br"), value);
    const remove = document.createElement("button"); remove.type = "button"; remove.className = "btn btn-outline btn-sm"; remove.dataset.removeCustomRow = row.id || ""; remove.textContent = "हटवा";
    item.append(text, remove);
    root.append(item);
  }
}
function renderBdPageNav() {
  const nav = $("#bdPageNav"); if (!nav) return;
  const isBiodata = currentStudio() === "biodata" && !!renderer;
  const count = isBiodata && renderer.getPageCount ? renderer.getPageCount() : 1;
  nav.hidden = !isBiodata || count <= 1;
  if (!isBiodata) return;
  if (renderer.page > count - 1) { renderer.page = count - 1; renderer.requestRender(); }
  const label = $("#bdPageLabel");
  if (label) label.textContent = `पान ${bdMarathiDigits((renderer.page || 0) + 1)} / ${bdMarathiDigits(count)}`;
  if ($("#bdPrevPage")) $("#bdPrevPage").disabled = (renderer.page || 0) <= 0;
  if ($("#bdNextPage")) $("#bdNextPage").disabled = (renderer.page || 0) >= count - 1;
}
function readBiodataStyleControls() {
  const current = getBiodataStyle(activeProject);
  return {
    headingColor: $("#bdHeadingColor")?.value || current.headingColor,
    labelColor: $("#bdLabelColor")?.value || current.labelColor,
    valueColor: $("#bdValueColor")?.value || current.valueColor,
    borderColor: $("#bdBorderColor")?.value || current.borderColor,
    fontSize: Number($("#bdTextSize")?.value) || current.fontSize,
    font: current.font
  };
}
function applyBiodataStyleControls() {
  if (!activeProject || currentStudio() !== "biodata" || activeProject.content.template === "starter") return;
  const next = readBiodataStyleControls();
  mutateProject((project) => { project.content.state.bd ||= {}; project.content.state.bd.style = { ...getBiodataStyle(project), ...next }; });
  renderer.requestRender();
  renderBdPageNav();
}
function addBiodataCustomRow() {
  if (!activeProject || currentStudio() !== "biodata") return;
  if (activeProject.content.template === "starter") { toast("नमुना डिझाईनमध्ये माहिती जोडता येत नाही."); return; }
  const label = ($("#bdCustomLabel")?.value || "").trim();
  const value = ($("#bdCustomValue")?.value || "").trim();
  const section = $("#bdCustomSection")?.value || "personal";
  if (!label || !value) { toast("लेबल आणि माहिती दोन्ही भरा."); return; }
  mutateProject((project) => {
    project.content.customRows ||= [];
    project.content.customRows.push({ id: createId("bdrow"), label, value, section: BIODATA_SECTIONS.some((entry) => entry.id === section) ? section : "personal" });
  });
  if ($("#bdCustomLabel")) $("#bdCustomLabel").value = "";
  if ($("#bdCustomValue")) $("#bdCustomValue").value = "";
  const rows = activeProject.content.customRows || [];
  const added = rows[rows.length - 1];
  if (added) focusBiodataLayerPage(`biodata-value-custom-${added.id}`);
  renderBiodataCustomRows(); renderBdPageNav();
  toast("माहिती आपोआप जोडली.");
}
function applyBoundFormChange(id, value) {
  const form = activeForm(), state = activeState();
  if (id === "qText") { state.q.text = value; return; }
  if (id === "pName") { state.profile.name = value; return; }
  if (id === "pSub") { state.profile.sub = value; return; }
  form[id] = value;
  if (id === "bdHeader") state.bd.header = value;
  if (id === "bdGender") { state.bd.gender = value; state.bd.genderLabel = value === "वधू" ? "वधू परिचय" : "वर परिचय"; }
  if (id === "invHeader") state.inv.header = value;
  if (id === "bdPhone" || id === "bizPhone") state.profile.phone = value;
  if (id === "bizName") state.profile.business = value;
}
function focusBiodataLayerPage(layerId) {
  if (currentStudio() !== "biodata" || !renderer || !activeProject) return;
  const layer = getLayers(activeProject).find((item) => item.id === layerId);
  if (!layer) return;
  const page = Math.max(0, Math.min(renderer.getPageCount() - 1, Number(layer.page) || 0));
  if (page !== renderer.page) { renderer.page = page; renderer.requestRender(); renderBdPageNav(); }
}
function handleFormInput(id, value) {
  if (!activeProject || activeProject.content.template === "starter") return;
  mutateProjectDebounced(() => {
    applyBoundFormChange(id, value);
    if (id === "qText") $("#qCount").textContent = String(value.length);
    if (id === "invHeader") activeState().inv.header = value;
  });
  if (currentStudio() === "biodata") {
    const layerId = id === "bdName" ? "biodata-name" : id === "bdHeader" ? "biodata-header" : id === "bdGender" ? "biodata-gender" : `biodata-value-${id}`;
    focusBiodataLayerPage(layerId);
  }
}
function handleStudioTypeChange(studio, type) {
  let syncOptions = null;
  if (studio === "business") {
    const previous = activeState().biz.type;
    const previousAccent = (BIZ[previous] || BIZ["खास ऑफर"]).accent;
    syncOptions = { forceStyle: { fill: previousAccent } };
  }
  mutateProject(() => {
    if (studio === "invitation") {
      activeState().inv.type = type; activeState().inv.verseIdx = 0;
      const config = INV[type]; activeForm().invVerse = config.verses[0];
    } else {
      activeState().biz.type = type;
      const config = BIZ[type] || BIZ["खास ऑफर"];
      if (!String(activeForm().bizHead || "").trim()) activeForm().bizHead = config.head;
      if (!String(activeForm().bizBadge || "").trim()) activeForm().bizBadge = config.badge;
    }
  }, { syncOptions });
  hydrateForm();
}
function selectQuoteCategory(category) {
  mutateProject(() => {
    activeState().q.cat = category;
    const list = QUOTES[category] || [];
    activeState().q.text = category === "स्वतःचा मजकूर" ? "" : (list[0] || "");
    const theme = CAT_THEME[category];
    if (theme && activeDesign().theme !== "photo") activeDesign().theme = theme;
  });
  hydrateForm();
}
function chooseQuote(index) {
  const category = activeState().q.cat || "आजचा सुविचार", quote = (QUOTES[category] || [])[index];
  if (typeof quote !== "string") return;
  mutateProject(() => { activeState().q.text = quote; }); hydrateForm();
}
async function randomQuote() {
  const categories = Object.keys(QUOTES).filter((key) => key !== "स्वतःचा मजकूर" && QUOTES[key]?.some(Boolean));
  const category = categories[Math.floor(Math.random() * categories.length)] || "आजचा सुविचार";
  const list = QUOTES[category].filter(Boolean), quote = list[Math.floor(Math.random() * list.length)];
  const themes = ["paithani", "peshwai", "warli", "bhakti", "sahyadri"];
  const theme = themes[Math.floor(Math.random() * themes.length)];
  const randomFonts = ["Tiro Devanagari Marathi", "Rozha One", "Yatra One", "Kalam"];
  const font = randomFonts[Math.floor(Math.random() * randomFonts.length)];
  if (!(await loadFontFamily(font))) throw new Error(`मराठी फॉन्ट उपलब्ध नाही: ${font}`);
  const allowedColors = ["peshwai", "bhakti"].includes(theme) ? ["#2b1e6b", "#3a1f0b", "#7a0f1f", "#0f4c3a"] : ["#ffffff", "#fff3d6", "#f6d56a"];
  const color = allowedColors[Math.floor(Math.random() * allowedColors.length)];
  const previousColor = activeDesign().color;
  mutateProject(() => { activeState().q.cat = category; activeState().q.text = quote; activeDesign().theme = theme; activeDesign().font = font; activeDesign().color = color; }, { syncOptions: { forceStyle: { fill: previousColor } } });
  hydrateForm(); toast("🎲 नवीन सुविचार आणि डिझाईन तयार!");
}
async function selectFont(family) {
  if (!FONT_OPTIONS.some((font) => font.id === family)) return;
  if (!(await loadFontFamily(family))) throw new Error(`मराठी फॉन्ट उपलब्ध नाही: ${family}`);
  const previous = activeDesign().font;
  mutateProject(() => { activeDesign().font = family; }, { syncOptions: { forceStyle: { fontFamily: previous } } });
  renderFontChoices();
}
function selectTheme(theme) {
  if (!THEME_IDS.includes(theme)) return;
  const previousColor = activeDesign().color;
  mutateProject(() => {
    activeDesign().theme = theme;
    const lightColors = ["#ffffff", "#fff3d6", "#f6d56a"];
    const darkColors = ["#2b1e6b", "#3a1f0b", "#7a0f1f", "#0f4c3a", "#111111"];
    if (["peshwai", "bhakti"].includes(theme) && lightColors.includes(activeDesign().color)) activeDesign().color = "#3a1f0b";
    if (!["peshwai", "bhakti"].includes(theme) && darkColors.includes(activeDesign().color)) activeDesign().color = "#ffffff";
  }, { syncOptions: { forceStyle: { fill: previousColor } } }); renderThemes(); renderColors();
  if (theme === "photo" && !activeProject.content.assetIds.bg) toast("बॅकग्राउंड फोटो निवडा.");
}
function selectFormat(sizeKey, userAction = true) {
  const preset = CANVAS_PRESETS[sizeKey]; if (!preset) return;
  mutateProject(() => {
    const old = getProjectSize(activeProject), sx = preset.width / old.width, sy = preset.height / old.height;
    if (activeProject.content.template === "starter") {
      for (const layer of getLayers(activeProject)) { layer.x *= sx; layer.y *= sy; layer.width *= sx; layer.height *= sy; }
    }
    activeProject.document.size = { width: preset.width, height: preset.height };
    activeDesign().sizeKey = sizeKey; activeState().size = sizeKey;
    if (userAction) { activeProject.content.userSizeTouched = true; activeState()._invSizeTouched = true; }
  });
  renderer.syncCanvasSize(); renderer.requestRender();
  $("#advancedSizeSelect").value = sizeKey;
  $$("#sizeSeg [data-s]").forEach((button) => button.classList.toggle("active", button.dataset.s === sizeKey));
  updateProjectUi();
}
function handlePhotoZoom(slot, value) {
  const stateKey = slot === "p" ? "q" : slot;
  mutateProject(() => {
    const state = activeState()[stateKey]; if (!state) return; state.zoom = Number(value);
    const layer = getLayers(activeProject).find((item) => item.type === "image" && item.slot === slot);
    if (layer) layer.zoom = Number(value);
  }, { sync: false });
  renderer.requestRender();
}
async function uploadImage(slot, file) {
  if (!file) return;
  const config = PHOTO_CONFIG[slot];
  try {
    const asset = await processImageFile(file, config.max);
    await storage.putAsset(asset);
    const oldAsset = activeProject.content.assetIds[slot];
    mutateProject(() => {
      activeProject.content.assetIds[slot] = asset.id;
      if (slot === "p") activeState().q = { ...activeState().q, zoom: 1, px: 0, py: 0 };
      else if (slot !== "bg") activeState()[slot] = { ...activeState()[slot], zoom: 1, px: 0, py: 0 };
      if (slot === "bd") activeState().bd.shape ||= "circle";
    });
    await renderer.loadProjectAssets();
    if (config.zoom) $("#" + config.zoom).value = "1";
    if (slot === "bg") renderThemes();
    hydrateForm(); toast("फोटो यशस्वीपणे सेव्ह झाला.");
    if (oldAsset) console.info("Previous asset retained for project history compatibility:", oldAsset);
  } catch (error) { appError("फोटो जोडता आला नाही. कृपया दुसरा फोटो निवडा.", error); }
}
function removeImage(slot) {
  if (!activeProject.content.assetIds?.[slot]) return;
  mutateProject(() => {
    delete activeProject.content.assetIds[slot];
    if (slot === "p") activeState().q = { ...activeState().q, zoom: 1, px: 0, py: 0 };
    else if (slot !== "bg") activeState()[slot] = { ...activeState()[slot], zoom: 1, px: 0, py: 0 };
  });
  hydrateForm(); renderer.loadProjectAssets();
}
function setPhotoShape(value) { mutateProject(() => { activeState().bd.shape = value; }); hydrateForm(); }
function setSwitch(id, key) {
  mutateProject(() => { activeDesign()[key] = !activeDesign()[key]; });
  $("#" + id).classList.toggle("on", !!activeDesign()[key]);
}
function setProperty(id, patch) {
  const layer = editor.selected(); if (!layer) return;
  const selectedId = layer.id;
  if (typeof patch.text === "string") {
    mutateProjectDebounced(() => {
      Object.assign(layer, patch);
      if (layer.contentKey) {
        const [scope, ...parts] = layer.contentKey.split("."); let target = activeProject.content[scope];
        while (parts.length > 1) target = target[parts.shift()] ||= {};
        if (target) target[parts[0]] = patch.text;
      }
      if (activeProject.content.template !== "starter") syncStudioLayers(activeProject);
    }, { sync: false });
    renderer.requestRender();
    return;
  }
  editor.updateLayer(selectedId, patch, { syncContent: false });
  renderer.selectLayer(selectedId); scheduleSave();
}
function undo() { commitPendingHistory(); if (editor.undo()) { activeProject = editor.project; hydrateForm(); renderHistoryButtons(); toast("↶ बदल मागे घेतले"); } }
function redo() { commitPendingHistory(); if (editor.redo()) { activeProject = editor.project; hydrateForm(); renderHistoryButtons(); toast("↷ बदल पुन्हा केले"); } }
async function newProject(starter = false) {
  await flushActiveProject();
  const studioId = currentStudio();
  const project = starter ? createStarterProject(studioId) : createStudioProject(studioId);
  if (!starter) project.title = `${STUDIO_TITLES[studioId]} · नवीन डिझाईन`;
  projects.push(project); await storage.saveProject(project); await setActiveProject(project); await storage.setMeta("last-active-project", project.id); toast(starter ? "नमुना डिझाईन तयार झाले." : "नवीन डिझाईन तयार झाले.");
}
async function deleteCurrentProject() {
  if (!activeProject) return;
  const deleting = activeProject;
  if (!confirm(`"${deleting.title || STUDIO_TITLES[deleting.studioId]}" ही डिझाईन हटवायची आहे का? इतर डिझाईन्स सुरक्षित राहतील.`)) return;
  await flushActiveProject();
  const removedAssetIds = await storage.deleteProject(deleting.id);
  for (const assetId of removedAssetIds) assetCache.invalidate(assetId);
  projects = projects.filter((project) => project.id !== deleting.id);
  const replacement = [...projects].sort((a, b) => String(b.updatedAt || "").localeCompare(String(a.updatedAt || "")))
    .find((project) => project.studioId === deleting.studioId) || projects[0];
  if (replacement) await setActiveProject(replacement);
  else {
    const fresh = createStudioProject(deleting.studioId);
    projects.push(fresh);
    await storage.saveProject(fresh);
    await setActiveProject(fresh);
  }
  await storage.setMeta("last-active-project", activeProject.id);
  renderProjectSelect();
  toast("डिझाईन हटवले. इतर डिझाईन्स आणि वापरलेले फोटो सुरक्षित आहेत.");
}
async function switchStudio(tab) {
  const studioId = STUDIO_BY_TAB[tab]; if (!studioId) return;
  await flushActiveProject();
  if (currentStudio() === studioId) return;
  const existing = projects.filter((item) => item.studioId === studioId && item.content?.template !== "starter").sort((a,b)=>String(b.updatedAt||"").localeCompare(String(a.updatedAt||"")))[0]
    || projects.find((item) => item.studioId === studioId);
  if (existing) { await setActiveProject(existing); await storage.setMeta("last-active-project", existing.id); }
  else {
    const project = createStudioProject(studioId); projects.push(project); await setActiveProject(project); await storage.saveProject(project); await storage.setMeta("last-active-project", project.id);
  }
  if (studioId === "invitation" && !activeProject.content.userSizeTouched && !activeState()._invSizeTouched && activeDesign().sizeKey !== "story") selectFormat("story", false);
  track("studio_open", { studio: studioId });
}
function setLayerAction(action) {
  const layer = editor.selected(); if (!layer) return;
  if (action === "forward") editor.moveZ(layer.id, 1);
  else if (action === "backward") editor.moveZ(layer.id, -1);
  else if (action === "visible") editor.setVisible(layer.id, layer.visible === false);
  else if (action === "lock") editor.setLocked(layer.id, !layer.locked);
  else if (action === "delete") {
    if (layer.templateLayer) { editor.snapshot(); activeProject.content.removedLayerIds ||= []; if (!activeProject.content.removedLayerIds.includes(layer.id)) activeProject.content.removedLayerIds.push(layer.id); }
    editor.deleteSelected();
  }
  renderer.requestRender(); renderLayerList(editor.selected()?.id || null);
}
function bindStudioForms() {
  for (const id of [...FORM_IDS, "qText", "pName", "pSub"]) {
    const el = document.getElementById(id); if (!el) continue;
    el.addEventListener("input", () => handleFormInput(id, el.value));
    el.addEventListener("change", () => handleFormInput(id, el.value));
  }
  $("#qText").addEventListener("input", () => { $("#qCount").textContent = String($("#qText").value.length); });
  $("#qCats").addEventListener("click", (event) => { const button = event.target.closest("[data-category]"); if (button) selectQuoteCategory(button.dataset.category); });
  $("#qList").addEventListener("click", (event) => { const button = event.target.closest("[data-quote-index]"); if (button) chooseQuote(Number(button.dataset.quoteIndex)); });
  $("#btnDice").addEventListener("click", () => { void randomQuote().catch((error) => appError("नवीन सुविचार तयार करता आला नाही.", error)); });
  $("#invTypes").addEventListener("click", (event) => { const button = event.target.closest("[data-inv-type]"); if (button) handleStudioTypeChange("invitation", button.dataset.invType); });
  $("#bizTypes").addEventListener("click", (event) => { const button = event.target.closest("[data-biz-type]"); if (button) handleStudioTypeChange("business", button.dataset.bizType); });
  $("#businessPosterTemplates")?.addEventListener("click", (event) => {
    const button = event.target.closest("[data-poster-template]");
    if (!button) return;
    mutateProject(() => { activeState().biz.posterTemplate = button.dataset.posterTemplate; });
    renderBusinessPosterTemplates();
  });
  $("#bizThemes")?.addEventListener("click", (event) => {
    const button = event.target.closest("[data-biz-theme]");
    if (!button) return;
    selectTheme(button.dataset.bizTheme);
    renderBusinessThemes();
  });
  $("#invVerseNext").addEventListener("click", () => {
    const type = INV[activeState().inv.type] || INV["लग्न"];
    if (type.verses.length <= 1) { toast("या कार्यक्रमासाठी एकच काव्यपंक्ती उपलब्ध आहे."); return; }
    mutateProject(() => { activeState().inv.verseIdx = (activeState().inv.verseIdx + 1) % type.verses.length; activeForm().invVerse = type.verses[activeState().inv.verseIdx]; }); hydrateForm();
  });
  $("#bdSample").addEventListener("click", () => {
    if (!activeProject || currentStudio() !== "biodata") return;
    const hasData = BD_IDS.some((id) => !["bdHeader", "bdGender"].includes(id) && String(activeForm()[id] || "").trim()) ||
      (Array.isArray(activeProject.content.customRows) && activeProject.content.customRows.length > 0) ||
      !!activeProject.content.assetIds?.bd;
    if (hasData && !confirm("नमुना भरल्यास जुनी माहिती आणि फोटो रिकामे होतील. पुढे जायचे?")) return;
    mutateProject((project) => {
      for (const id of BD_IDS) if (!["bdHeader", "bdGender"].includes(id)) project.content.form[id] = "";
      project.content.customRows = [];
      delete project.content.assetIds.bd;
      const photoState = project.content.state.bd ||= {};
      photoState.zoom = 1; photoState.px = 0; photoState.py = 0;
      Object.assign(project.content.form, BD_SAMPLE);
    });
    hydrateForm();
    void renderer.loadProjectAssets().catch((error) => appError("बायोडाटा फोटो अपडेट करता आला नाही.", error));
    toast("नमुना माहिती भरली.");
  });
  $("#bdClear").addEventListener("click", () => {
    if (!confirm("बायोडाटा माहिती रिकामी करायची आहे का?")) return;
    mutateProject((project) => {
      for (const id of BD_IDS) if (!["bdHeader", "bdGender"].includes(id)) project.content.form[id] = "";
      project.content.customRows = [];
      // Keep the asset record: history may need it for Undo. Clear only this
      // project's reference so the generated photo layer and preview disappear.
      delete project.content.assetIds.bd;
      const photoState = project.content.state.bd ||= {};
      photoState.zoom = 1;
      photoState.px = 0;
      photoState.py = 0;
    });
    hydrateForm();
    void renderer.loadProjectAssets().catch((error) => appError("बायोडाटा फोटो अपडेट करता आला नाही.", error));
    toast("बायोडाटा माहिती रिकामी केली.");
  });
  $("#bdAddCustomRow")?.addEventListener("click", addBiodataCustomRow);
  for (const id of ["bdCustomLabel", "bdCustomValue"]) $("#" + id)?.addEventListener("keydown", (event) => { if (event.key === "Enter") { event.preventDefault(); addBiodataCustomRow(); } });
  $("#bdCustomRows")?.addEventListener("click", (event) => {
    const button = event.target.closest("[data-remove-custom-row]"); if (!button || !activeProject) return;
    const rowId = button.dataset.removeCustomRow;
    mutateProject((project) => { project.content.customRows = (project.content.customRows || []).filter((row) => row.id !== rowId); });
    renderBiodataCustomRows(); renderBdPageNav(); toast("ओळ हटवली.");
  });
  for (const id of ["bdHeadingColor", "bdLabelColor", "bdValueColor", "bdBorderColor", "bdTextSize"]) {
    const el = $("#" + id); if (!el) continue;
    el.addEventListener("input", applyBiodataStyleControls);
    el.addEventListener("change", applyBiodataStyleControls);
  }
  $("#bdFont")?.addEventListener("change", async (event) => {
    const family = event.target.value;
    if (!activeProject || currentStudio() !== "biodata" || activeProject.content.template === "starter") return;
    try { await loadFontFamily(family); } catch (error) { console.warn("Biodata font load failed", error); }
    mutateProject((project) => { project.content.state.bd ||= {}; project.content.state.bd.style = { ...getBiodataStyle(project), font: family }; });
    renderer.requestRender(); renderBdPageNav();
  });
  $$(".tabs [data-tab]").forEach((button) => button.addEventListener("click", () => { void switchStudio(button.dataset.tab).catch((error) => appError("स्टुडिओ बदलता आला नाही.", error)); }));
  $$("[data-goto]").forEach((button) => button.addEventListener("click", () => { void switchStudio(button.dataset.goto).catch((error) => appError("स्टुडिओ बदलता आला नाही.", error)); }));
}
function bindStudioDiscovery() {
  const search = $("#studioSearch");
  const filterRoot = $("#studioFilters");
  const emptyState = $("#studioSearchEmpty");
  const cards = $$(".studio-discovery-card");
  if (!search || !filterRoot || !emptyState || !cards.length) return;

  let activeFilter = "all";
  const normalize = (value) => String(value || "").toLocaleLowerCase("mr").normalize("NFC").trim();
  const applyFilters = () => {
    const query = normalize(search.value);
    let visibleCount = 0;
    for (const card of cards) {
      const matchesFilter = activeFilter === "all" || card.dataset.kind === activeFilter;
      const searchableText = normalize([card.dataset.search, card.textContent].join(" "));
      const matchesSearch = !query || searchableText.includes(query);
      const visible = matchesFilter && matchesSearch;
      card.hidden = !visible;
      if (visible) visibleCount += 1;
    }
    emptyState.hidden = visibleCount > 0;
  };

  search.addEventListener("input", applyFilters);
  filterRoot.addEventListener("click", (event) => {
    const button = event.target.closest("[data-studio-filter]");
    if (!button || !filterRoot.contains(button)) return;
    activeFilter = button.dataset.studioFilter || "all";
    for (const item of filterRoot.querySelectorAll("[data-studio-filter]")) {
      const selected = item === button;
      item.classList.toggle("active", selected);
      item.setAttribute("aria-pressed", String(selected));
    }
    applyFilters();
  });
}
function bindSharedDesignControls() {
  for (const panel of [$("#designPanel"), $(".editor-panel")]) {
    if (!panel) continue;
    for (const type of ["click", "input", "change"]) panel.addEventListener(type, () => markStep(2));
  }
  $("#themes").addEventListener("click", (event) => { const button = event.target.closest("[data-t]"); if (button) selectTheme(button.dataset.t); });
  $("#fonts").addEventListener("click", (event) => {
    const button = event.target.closest("[data-f]"); if (!button) return;
    void selectFont(button.dataset.f).catch((error) => appError("निवडलेला मराठी फॉन्ट लोड करता आला नाही.", error));
  });
  $("#textColors").addEventListener("click", (event) => { const button = event.target.closest("[data-color]"); if (!button) return; const previous = activeDesign().color; mutateProject(() => { activeDesign().color = button.dataset.color; }, { syncOptions: { forceStyle: { fill: previous } } }); renderColors(); });
  $("#fontScale").addEventListener("input", (event) => mutateProjectDebounced(() => { activeDesign().fontScale = Number(event.target.value); }));
  $("#bgOverlay").addEventListener("input", (event) => mutateProjectDebounced(() => { activeDesign().bgOverlay = Number(event.target.value); }));
  $("#bgDark").addEventListener("click", () => setSwitch("bgDark", "bgDark"));
  $("#stickers").addEventListener("click", () => setSwitch("stickers", "stickers"));
  $("#watermark").addEventListener("click", () => setSwitch("watermark", "watermark"));
  $("#sizeSeg").addEventListener("click", (event) => { const button = event.target.closest("[data-s]"); if (button) selectFormat(button.dataset.s); });
  $("#advancedSizeSelect").addEventListener("change", (event) => selectFormat(event.target.value));
  const toggleCropMode = () => { const on = !renderer.cropMode; renderer.setCropMode(on); for (const button of [$("#cropModeToggle"), $("#bizCropModeToggle")]) { button?.setAttribute("aria-pressed", String(on)); button?.classList.toggle("active", on); } toast(on ? "फोटोची जागा बदलण्यासाठी फोटो हलवा; आकार बदलण्यासाठी स्क्रोल करा." : "फोटोची जागा बदलणे बंद केले."); };
  $("#cropModeToggle").addEventListener("click", toggleCropMode);
  $("#bizCropModeToggle")?.addEventListener("click", toggleCropMode);
  for (const [slot, config] of Object.entries(PHOTO_CONFIG)) {
    if (config.input) $("#" + config.input).addEventListener("change", (event) => uploadImage(slot, event.target.files?.[0]));
    if (config.remove) $("#" + config.remove).addEventListener("click", () => removeImage(slot));
    if (config.zoom) $("#" + config.zoom).addEventListener("input", (event) => handlePhotoZoom(slot, event.target.value));
  }
  $("#bdPhotoShape").addEventListener("click", (event) => { const button = event.target.closest("[data-v]"); if (button) setPhotoShape(button.dataset.v); });
  $("#btnInstallNo").addEventListener("click", () => { localStorage.setItem("ms_installDismissed", "true"); $("#installBanner").classList.remove("show"); });
}
function bindEditorControls() {
  $("#addTextLayer").addEventListener("click", () => { if (activeProject.content.template === "starter") { /* starter projects remain editable */ } editor.addText(); renderLayerList(editor.selected()?.id); });
  $("#bdPrevPage")?.addEventListener("click", () => { if (renderer.getPageCount() <= 1) return; renderer.setPage((renderer.page || 0) - 1); renderBdPageNav(); updateSelectionUi(null); renderLayerList(null); });
  $("#bdNextPage")?.addEventListener("click", () => { if (renderer.getPageCount() <= 1) return; renderer.setPage((renderer.page || 0) + 1); renderBdPageNav(); updateSelectionUi(null); renderLayerList(null); });
  $("#layerList").addEventListener("click", (event) => {
    const item = event.target.closest("[data-layer-id]"); if (item && !event.target.closest("button")) editor.select(item.dataset.layerId);
  });
  $("#layerName").addEventListener("change", (event) => setProperty("layerName", { name: event.target.value }));
  $("#layerText").addEventListener("input", (event) => setProperty("layerText", { text: event.target.value }));
  for (const id of ["layerX", "layerY", "layerW", "layerH", "layerFontSize"]) $("#" + id).addEventListener("change", (event) => {
    const key = ({ layerX: "x", layerY: "y", layerW: "width", layerH: "height", layerFontSize: "fontSize" })[id];
    const value = Number(event.target.value); if (!Number.isFinite(value)) return; setProperty(id, { [key]: Math.max(key === "width" || key === "height" ? 20 : 0, value) });
  });
  $("#layerFill").addEventListener("change", (event) => setProperty("layerFill", { fill: event.target.value }));
  $("#layerAlign").addEventListener("change", (event) => setProperty("layerAlign", { align: event.target.value }));
  $("#bringForward").addEventListener("click", () => setLayerAction("forward"));
  $("#sendBackward").addEventListener("click", () => setLayerAction("backward"));
  $("#toggleLayerVisibility").addEventListener("click", () => setLayerAction("visible"));
  $("#toggleLayerLock").addEventListener("click", () => setLayerAction("lock"));
  $("#deleteLayer").addEventListener("click", () => setLayerAction("delete"));
  $("#btnUndo").addEventListener("click", undo); $("#btnRedo").addEventListener("click", redo);
  $("#btnNewProject").addEventListener("click", () => { void newProject(false).catch((error) => appError("नवीन डिझाईन तयार करता आले नाही.", error)); });
  $("#btnStarter").addEventListener("click", () => { void newProject(true).catch((error) => appError("नमुना डिझाईन तयार करता आले नाही.", error)); });
  $("#btnDeleteProject").addEventListener("click", () => { void deleteCurrentProject().catch((error) => appError("डिझाईन हटवता आले नाही.", error)); });
  $("#projectSelect").addEventListener("change", (event) => { void openProject(event.target.value).catch((error) => appError("डिझाईन उघडता आली नाही.", error)); });
  $("#projectTitle").addEventListener("change", (event) => { mutateProject(() => { activeProject.title = event.target.value.trim() || STUDIO_TITLES[currentStudio()]; }, { sync: false }); });
}

function offerOwnerKey(slug){return "mds_offer_owner_"+slug;}
function activePublishedOffer(){const slug=localStorage.getItem("mds_active_offer_slug")||"";return slug&&localStorage.getItem(offerOwnerKey(slug))?slug:"";}
function offerStatus(message,state=""){const el=$("#offerStatus");el.textContent=message;el.dataset.state=state;}
// Server refusals arrive as English text. Say the real reason in Marathi instead of
// telling every user to check their internet, and fall back to the server text.
const SERVER_ERROR_MARATHI={
 "This business has reached its active offer limit.":"या व्यवसायाची प्रकाशित ऑफर मर्यादा पूर्ण झाली आहे. नवीन ऑफरसाठी आधीची ऑफर बंद करा किंवा हटवा.",
 "Too many requests. Please try again shortly.":"खूप विनंत्या झाल्या आहेत. कृपया काही मिनिटांनी पुन्हा प्रयत्न करा.",
 "Offer creation is already in progress. Retry with the same idempotency key.":"ऑफर तयार होत आहे. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा.",
 "Offer not found.":"ही ऑफर सापडली नाही. कदाचित ती हटवली गेली आहे.",
 "Owner token is invalid.":"व्यवस्थापन कोड चुकीचा आहे किंवा जुळत नाही.",
 "Owner authorization is invalid.":"व्यवस्थापन कोड चुकीचा आहे किंवा जुळत नाही.",
 "This UTR is already used on another payment order.":"हा बँक व्यवहार क्रमांक दुसऱ्या पेमेंटसाठी वापरला आहे."
};
function serverMessage(error,data){const server=typeof data?.error==="string"?data.error.trim():"";if(!server)return null;error.serverMessage=server;return SERVER_ERROR_MARATHI[server]||`${server}`;}
// An error response may carry no JSON at all; name the HTTP status rather than
// blaming the user's internet connection.
async function offerResponseData(response){try{return await response.json();}catch{return {error:`सर्व्हरने विनंती पूर्ण केली नाही (HTTP ${response.status}). कृपया पुन्हा प्रयत्न करा.`};}}
function errorText(error,fallback){const server=error?.serverMessage;if(!server)return fallback;return SERVER_ERROR_MARATHI[server]||`${server}`;}
function currentOfferPayload(){
 const bytes=new Uint8Array(32);crypto.getRandomValues(bytes);const ownerToken=[...bytes].map(v=>v.toString(16).padStart(2,"0")).join("");
 const form=activeForm(),date=$("#offerExpiryDate").value;
 return {ownerToken,payload:{owner_token:ownerToken,business:{name:form.bizName||"",owner:form.bizOwner||"",phone:form.bizPhone||"",address:form.bizAddress||"",hours:form.bizHours||""},offer:{headline:form.bizHead||"",description:form.bizDesc||"",price:form.bizPrice||"",discount:form.bizBadge||"",validity:form.bizValid||"",expires_at:date?new Date(date+"T23:59:59+05:30").toISOString():"",template_id:form.bizTemplateId||$("#bizTemplatePack").value||"retail-new-stock"}}};
}
function showOfferLink(slug,link,state="published"){
 $("#offerLinkResult").hidden=false;$("#offerPublicLink").href=link;$("#offerPublicLink").textContent=link;$("#btnDownloadOfferPoster").href=link+"/poster.svg";
 $("#btnCreateOffer").hidden=true;$("#btnUpdateOffer").hidden=false;$("#btnDisableOffer").hidden=state!=="published";$("#btnDeleteOffer").hidden=false;
 offerStatus(state==="published"?"ऑफर प्रकाशित झाली आहे.":"ऑफर सध्या बंद आहे.",state);
}
async function createOfferLink(){
 if(!navigator.onLine){offerStatus("ऑफलाइन आहात. हा मसुदा प्रकाशित झालेला नाही; इंटरनेट आल्यावर पुन्हा प्रयत्न करा.","pending");return;}
 const {ownerToken,payload}=currentOfferPayload();offerStatus("ऑफर प्रकाशित होत आहे…");
 const idem=[...crypto.getRandomValues(new Uint8Array(16))].map(v=>v.toString(16).padStart(2,"0")).join("");
 const response=await fetch("/api/offers",{method:"POST",headers:{"Content-Type":"application/json","Idempotency-Key":idem},body:JSON.stringify(payload)});
 const data=await offerResponseData(response);if(!response.ok){const error=new Error("ऑफर प्रकाशित करता आली नाही.");serverMessage(error,data);throw error;}
 localStorage.setItem(offerOwnerKey(data.slug),ownerToken);localStorage.setItem("mds_active_offer_slug",data.slug);showOfferLink(data.slug,data.url);$("#offerOwnerTokenPanel").hidden=false;$("#offerOwnerTokenValue").textContent=ownerToken;toast("ऑफर लिंक प्रकाशित झाली. व्यवस्थापन कोड एकदाच दाखवला आहे; तो सुरक्षित ठेवा.");
}
async function updateOfferLink(){
 const slug=activePublishedOffer();if(!slug)throw new Error("या डिव्हाइसवर ऑफरचा व्यवस्थापन कोड उपलब्ध नाही.");
 const {payload}=currentOfferPayload();delete payload.owner_token;
 const response=await fetch("/api/offers/"+slug,{method:"PUT",headers:{"Content-Type":"application/json","X-Offer-Edit-Token":localStorage.getItem(offerOwnerKey(slug))},body:JSON.stringify(payload)});
 const data=await offerResponseData(response);if(!response.ok){const error=new Error("ऑफर अपडेट करता आली नाही.");serverMessage(error,data);throw error;}showOfferLink(slug,data.url,data.state);toast("ऑफर अपडेट झाली.");
}
async function changeOfferState(action){
 const slug=activePublishedOffer();if(!slug)throw new Error("व्यवस्थापन कोड उपलब्ध नाही.");
 if(action==="delete"&&!confirm("ही सार्वजनिक ऑफर आणि तिची माहिती हटवायची आहे का?"))return;
 const response=await fetch("/api/offers/"+slug+"/"+action,{method:"POST",headers:{"Content-Type":"application/json","X-Offer-Edit-Token":localStorage.getItem(offerOwnerKey(slug))},body:"{}"});
 const data=await offerResponseData(response);if(!response.ok){const error=new Error("ऑफरमध्ये बदल करता आला नाही.");serverMessage(error,data);throw error;}
 if(action==="delete"){localStorage.removeItem(offerOwnerKey(slug));localStorage.removeItem("mds_active_offer_slug");$("#offerLinkResult").hidden=true;$("#btnCreateOffer").hidden=false;$("#btnUpdateOffer").hidden=true;$("#btnDisableOffer").hidden=true;$("#btnDeleteOffer").hidden=true;offerStatus("ऑफर हटवली. ती सार्वजनिकरित्या उपलब्ध नाही.");}
 else{$("#btnDisableOffer").hidden=true;offerStatus("ऑफर बंद केली. सार्वजनिक लिंक आता निष्क्रिय आहे.","disabled");}
}
function openCheckout(planCode){
 const slug=activePublishedOffer();if(!slug){offerStatus("पेमेंटपूर्वी व्यवसायाची ऑफर प्रकाशित करा.","error");toast("आधी ऑफर प्रकाशित करा.");return;}
 location.href="/checkout.html?plan="+encodeURIComponent(planCode)+"&offer="+encodeURIComponent(slug);
}
function bindOfferControls(){
 $("#bizApplyTemplatePack").addEventListener("click",()=>{const id=$("#bizTemplatePack").value;if(!id){toast("आधी टेम्पलेट पॅक निवडा.");return;}const updated=applyBusinessTemplate(activeForm(),id);mutateProject(()=>Object.assign(activeForm(),updated));hydrateForm();toast("मराठी टेम्पलेट मजकूर भरला.");});
 $("#btnCreateOffer").addEventListener("click",()=>void createOfferLink().catch(error=>{const message=errorText(error,"ऑफर प्रकाशित करता आली नाही. इंटरनेट तपासून पुन्हा प्रयत्न करा.");offerStatus(message,"error");appError(message,error);}));
 $("#btnUpdateOffer").addEventListener("click",()=>void updateOfferLink().catch(error=>{const message=errorText(error,"ऑफर अपडेट करता आली नाही. पुन्हा प्रयत्न करा.");offerStatus(message,"error");appError(message,error);}));
 $("#btnDisableOffer").addEventListener("click",()=>void changeOfferState("disable").catch(error=>appError(errorText(error,"ऑफर बंद करता आली नाही. पुन्हा प्रयत्न करा."),error)));
 $("#btnDeleteOffer").addEventListener("click",()=>void changeOfferState("delete").catch(error=>appError(errorText(error,"ऑफर हटवता आली नाही. पुन्हा प्रयत्न करा."),error)));
 $("#btnCopyOfferLink").addEventListener("click",async()=>{try{await navigator.clipboard.writeText($("#offerPublicLink").href);toast("ऑफर लिंक कॉपी झाली.");}catch{appError("लिंक कॉपी करता आली नाही.");}});
 $("#btnCopyOfferOwnerToken").addEventListener("click",async()=>{const token=$("#offerOwnerTokenValue").textContent;if(!token)return;try{await navigator.clipboard.writeText(token);$("#offerOwnerTokenPanel").hidden=true;$("#offerOwnerTokenValue").textContent="";toast("व्यवस्थापन कोड कॉपी झाला. तो सुरक्षित ठेवा.");}catch{appError("व्यवस्थापन कोड कॉपी करता आला नाही.");}});
 $("#btnShareOfferLink").addEventListener("click",async()=>{const link=$("#offerPublicLink").href;try{if(navigator.share)await navigator.share({title:"व्यवसायाची ऑफर",url:link});else window.open("https://wa.me/?text="+encodeURIComponent(link),"_blank","noopener,noreferrer");}catch(error){if(error.name!=="AbortError")appError("लिंक शेअर करता आली नाही.",error);}});
 const slug=activePublishedOffer();if(slug)showOfferLink(slug,location.origin+"/o/"+slug);
}

function bindActions() {
  $("#btnDownload").addEventListener("click", async () => { try { commitPendingHistory(); const pages = await exportProjectPages(renderer, activeProject); if (activeProject.studioId === "biodata" && pages.length > 1) { const pdf = await buildPagesPdf(pages, activeProject); downloadBlob(pdf.blob, pdf.fileName); markStep(3); track("export_success", { studio: activeProject.studioId }); toast(`PDF तयार: ${bdMarathiDigits(pages.length)} पाने`); return; } for (const output of pages) downloadBlob(output.blob, output.fileName); markStep(3); track("export_success", { studio: activeProject.studioId }); toast(pages.length > 1 ? `HD इमेज तयार: ${bdMarathiDigits(pages.length)} पाने` : `HD इमेज तयार: ${pages[0].width} × ${pages[0].height}`); } catch (error) { appError("HD इमेज तयार करता आली नाही. कृपया पुन्हा प्रयत्न करा.", error); } });
  $("#btnShare").addEventListener("click", async () => { try { commitPendingHistory(); track("share_click", { studio: activeProject.studioId }); const result = await shareProject(renderer, activeProject); markStep(3); toast(result.method === "web-share" ? "शेअर मेनू उघडला." : result.method === "pdf-download" ? result.message : "इमेज डाउनलोड आणि WhatsApp संदेश उघडला."); } catch (error) { if (error.name !== "AbortError") appError("शेअर करता आले नाही.", error); } });
  $("#btnCopyCaption").addEventListener("click", async () => { try { await copyCaption(buildCaption(activeProject)); markStep(3); toast("कॅप्शन कॉपी झाले."); } catch (error) { appError("कॅप्शन कॉपी करता आले नाही.", error); } });
  $("#btnPrint").addEventListener("click", async () => { try { commitPendingHistory(); await printProject(renderer, activeProject, $("#printImg")); markStep(3); } catch (error) { appError("प्रिंट/PDF उघडता आले नाही.", error); } });
  $("#btnReset").addEventListener("click", async () => {
    if (!confirm("सर्व जतन केलेल्या डिझाईन्स, फोटो आणि भरलेली माहिती पुसायची आहे का? हे बदल परत मिळवता येणार नाहीत.")) return;
    try {
      await storage.clearAll();
      for (const key of ["ms_state", "ms_form", "ms_images", "ms_installDismissed"]) localStorage.removeItem(key);
      projects = []; const fresh = createStudioProject(currentStudio()); projects.push(fresh); await storage.saveProject(fresh); await setActiveProject(fresh); await storage.setMeta("last-active-project", fresh.id); toast("सर्व डिझाईन्स रीसेट केल्या.");
    } catch (error) { appError("रीसेट अयशस्वी.", error); }
  });
  $("#btnShareSite").addEventListener("click", async () => {
    track("share_click", { studio: activeProject.studioId });
    const url = location.origin + "/", title = "मराठी शुभेच्छा व कार्ड स्टुडिओ";
    const text = "मोफत मराठी सुविचार कार्ड, लग्न बायोडाटा, आमंत्रण पत्रिका आणि बिझनेस बॅनर बनवा!";
    try {
      if (navigator.share) await navigator.share({ title, text, url });
      else window.open(`https://wa.me/?text=${encodeURIComponent(`${text} ${url}`)}`, "_blank", "noopener,noreferrer");
    } catch (error) { if (error.name !== "AbortError") appError("वेबसाइट शेअर करता आली नाही.", error); }
  });
  $("#modalX").addEventListener("click", closeModal);
  $("#modal").addEventListener("click", (event) => { if (event.target.id === "modal") closeModal(); });
  $$('[data-modal]').forEach((button) => button.addEventListener("click", () => openModal(button.dataset.modal, button)));
}
function closeModal() {
  const modal = $("#modal");
  if (!modal?.classList.contains("open")) return;
  modal.classList.remove("open"); modal.setAttribute("aria-hidden", "true"); document.body.classList.remove("modal-open");
  if (modalTrigger && document.contains(modalTrigger)) modalTrigger.focus();
  modalTrigger = null;
}
function openModal(type, trigger = null) {
  const content = {
    about: "<h2>आमच्याबद्दल</h2><p>मराठी डिझाईन स्टुडिओमध्ये सुविचार, बायोडाटा, आमंत्रण आणि व्यवसाय पोस्टर एकाच ठिकाणी तयार करता येतात. <a href='/about.html'>MDS विषयी सविस्तर वाचा</a>.</p>",
    privacy: "<h2>गोपनीयता धोरण</h2><p>स्थानिक डिझाईन्स, प्रकाशित ऑफर्स, वापर मोजमाप आणि जाहिरात भागीदारांबद्दल संपूर्ण माहिती <a href='/privacy.html'>गोपनीयता धोरणात</a> दिली आहे. Cloudflare ही सेवा पुरवठादार कंपनी आहे; Google Fonts ही बाह्य सेवा आहे.</p>",
    terms: "<h2>वापराच्या अटी</h2><p>डिझाईन्स, सार्वजनिक ऑफर्स आणि UPI पडताळणीसाठी <a href='/terms.html'>पूर्ण वापराच्या अटी वाचा</a>.</p>",
    contact: "<h2>संपर्क</h2><p>मदत, ऑर्डर, परतावा किंवा गोपनीयता विनंतीसाठी <a href='https://wa.me/919284769061' target='_blank' rel='noopener noreferrer'>WhatsApp: +91 92847 69061</a> किंवा <a href='mailto:hemant@shivgangaconsulting.in'>Email: hemant@shivgangaconsulting.in</a> वर संपर्क करा. OTP, UPI PIN, बँक लॉगिन किंवा पासवर्ड कधीही देऊ नका.</p>"
  };;
  const modal = $("#modal");
  modalTrigger = trigger || (document.activeElement instanceof HTMLElement ? document.activeElement : null);
  $("#modalBody").innerHTML = content[type] || "";
  modal.classList.add("open"); modal.setAttribute("aria-hidden", "false"); document.body.classList.add("modal-open");
  $("#modalX").focus();
}
function bindKeyboard() {
  document.addEventListener("keydown", (event) => {
    const openDialog = $("#modal");
    if (openDialog?.classList.contains("open")) {
      if (event.key === "Escape") { event.preventDefault(); closeModal(); return; }
      if (event.key === "Tab") {
        const focusable = Array.from(openDialog.querySelectorAll('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])')).filter((element) => !element.disabled && element.offsetParent !== null);
        if (!focusable.length) { event.preventDefault(); openDialog.querySelector(".box")?.focus(); return; }
        const first = focusable[0], last = focusable[focusable.length - 1];
        if (event.shiftKey && (document.activeElement === first || !openDialog.contains(document.activeElement))) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && (document.activeElement === last || !openDialog.contains(document.activeElement))) { event.preventDefault(); first.focus(); }
        return;
      }
      return;
    }
    const target = event.target;
    const isTyping = target instanceof HTMLElement && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));
    const mod = event.ctrlKey || event.metaKey;
    if (mod && event.key.toLowerCase() === "s") { event.preventDefault(); $("#btnDownload").click(); }
    else if (mod && !isTyping && event.key.toLowerCase() === "z") { event.preventDefault(); event.shiftKey ? redo() : undo(); }
    else if (mod && !isTyping && event.key.toLowerCase() === "y") { event.preventDefault(); redo(); }
    else if (!isTyping && event.shiftKey && event.key.toLowerCase() === "r" && currentStudio() === "quote") { event.preventDefault(); void randomQuote().catch((error) => appError("नवीन सुविचार तयार करता आला नाही.", error)); }
    else if (!isTyping && !mod && editor?.selected() && ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(event.key)) {
      event.preventDefault(); const layer = editor.selected(); if (layer.locked) return; const step = event.shiftKey ? 10 : 1;
      const patch = { x: layer.x + (event.key === "ArrowLeft" ? -step : event.key === "ArrowRight" ? step : 0), y: layer.y + (event.key === "ArrowUp" ? -step : event.key === "ArrowDown" ? step : 0) };
      editor.updateLayer(layer.id, patch, { syncContent: false });
    }
  });
}
function setupFestivalBanner() {
  const now = new Date(), year = now.getFullYear();
  let next = null;
  for (const festival of FESTIVALS) {
    const [month, day] = festival[0].split("-").map(Number);
    let date = new Date(year, month - 1, day);
    if (date < new Date(now.getFullYear(), now.getMonth(), now.getDate())) date = new Date(year + 1, month - 1, day);
    const difference = Math.round((date - new Date(now.getFullYear(), now.getMonth(), now.getDate())) / 86400000);
    if (difference >= 0 && difference <= 10 && (!next || difference < next.difference)) next = { difference, festival };
  }
  const strip = $("#festivalStrip");
  if (!next) { strip.hidden = true; strip.style.display = "none"; return; }
  const [difference, festival] = [next.difference, next.festival];
  const toMarathiDigits = (value) => String(value).replace(/\d/g, (digit) => "०१२३४५६७८९"[Number(digit)]);
  strip.hidden = false; strip.style.display = "block";
  strip.innerHTML = `${difference === 0 ? `🪔 आज <b>${festival[1]}</b>! शुभेच्छा कार्ड बनवा` : `🪔 <b>${festival[1]}</b> अजून ${toMarathiDigits(difference)} दिवसांवर! आताच शुभेच्छा कार्ड तयार ठेवा`} <button type="button" class="btn btn-gold btn-sm" id="festivalQuote">कार्ड बनवा →</button>`;
  $("#festivalQuote").addEventListener("click", async () => {
    try { await switchStudio("quote"); selectQuoteCategory(festival[2]); }
    catch (error) { appError("सणाचा सुविचार उघडता आला नाही.", error); }
  });
}
function setupInstallPrompt() {
  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault(); deferredInstallPrompt = event; $("#btnInstallHdr").style.display = "inline-flex";
    if (!parseLocal("installDismissed", false)) $("#installBanner").classList.add("show");
  });
  const install = async () => {
    if (!deferredInstallPrompt) { toast('ब्राउझर मेनूमधून "मुख्य स्क्रीनवर जोडा" निवडा', 3200); return; }
    deferredInstallPrompt.prompt(); const result = await deferredInstallPrompt.userChoice;
    toast(result.outcome === "accepted" ? "📲 अ‍ॅप इन्स्टॉल झाले!" : "इन्स्टॉल रद्द केले."); deferredInstallPrompt = null; $("#installBanner").classList.remove("show");
  };
  $("#btnInstall").addEventListener("click", install); $("#btnInstallHdr").addEventListener("click", install);
  if (/iphone|ipad/i.test(navigator.userAgent) && !navigator.standalone && !parseLocal("installDismissed", false)) $("#installBanner").classList.add("show");
}

function setupPolish() {
  const top = document.getElementById("toTop");
  const update = () => {
    const y = window.scrollY || document.documentElement.scrollTop || 0;
    document.body.classList.toggle("is-scrolled", y > 8);
    if (top) top.classList.toggle("show", y > 520);
  };
  window.addEventListener("scroll", update, { passive: true });
  update();
  top?.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));
}

function setupStoryShowcase() {
  const chapters = [...document.querySelectorAll("[data-story-chapter]")];
  if (!chapters.length) return;
  const card = document.querySelector("[data-story-stage-card]");
  const kicker = document.querySelector("[data-story-kicker]");
  const title = document.querySelector("[data-story-title]");
  const copy = document.querySelector("[data-story-copy]");
  let activeIndex = -1;
  let ticking = false;
  const activate = (chapter) => {
    const index = chapters.indexOf(chapter);
    if (index < 0 || index === activeIndex) return;
    activeIndex = index;
    chapters.forEach((item, i) => item.classList.toggle("is-active", i === index));
    if (kicker) kicker.textContent = chapter.dataset.kicker || "";
    if (title) title.textContent = chapter.dataset.title || "";
    if (copy) copy.textContent = chapter.dataset.copy || "";
    if (card) {
      card.style.animation = "none";
      void card.offsetWidth;
      card.style.animation = "";
    }
  };
  const pick = () => {
    const target = window.innerHeight * 0.45;
    let best = chapters[0];
    let bestDistance = Infinity;
    for (const chapter of chapters) {
      const rect = chapter.getBoundingClientRect();
      const distance = Math.abs((rect.top + rect.height / 2) - target);
      if (distance < bestDistance) {
        bestDistance = distance;
        best = chapter;
      }
    }
    activate(best);
  };
  const requestPick = () => {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(() => {
      ticking = false;
      pick();
    });
  };
  window.addEventListener("scroll", requestPick, { passive: true });
  window.addEventListener("resize", requestPick);
  pick();
}

function setupTiltCards() {
  if (!window.matchMedia || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  if (!window.matchMedia("(hover: hover) and (pointer: fine)").matches) return;
  const cards = document.querySelectorAll(".studio-discovery-card, .hero-sample");
  for (const card of cards) {
    card.addEventListener("pointermove", (event) => {
      const rect = card.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const px = Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width));
      const py = Math.min(1, Math.max(0, (event.clientY - rect.top) / rect.height));
      card.style.setProperty("--mx", `${px * 100}%`);
      card.style.setProperty("--my", `${py * 100}%`);
      if (card.classList.contains("studio-discovery-card")) {
        card.style.setProperty("--ry", `${(px - 0.5) * 8}deg`);
        card.style.setProperty("--rx", `${(0.5 - py) * 8}deg`);
      }
    });
    card.addEventListener("pointerleave", () => {
      for (const prop of ["--rx", "--ry", "--mx", "--my"]) card.style.removeProperty(prop);
    });
  }
}

async function boot() {
  if (booted) return; booted = true; bootStage = "DOM setup";
  $("#year").textContent = String(new Date().getFullYear());
  initOrderSection();
  setupFestivalBanner(); setupInstallPrompt(); setupPolish(); setupStoryShowcase(); setupTiltCards();
  bootStage = "storage initialization";
  storage = await new StudioStorage().init(); assetCache = new ImageAssetCache(storage);
  if (storage.mode === "memory") setSaveStatus("या सत्रात बदल जतन होतील; ब्राउझर बंद केल्यावर ते उपलब्ध राहणार नाहीत.", "warning");
  bootStage = "loading saved projects";
  projects = await storage.listProjects();
  if (!projects.length) {
    const migrated = await migrateLegacyLocalStorage({ storage });
    if (migrated.length) projects = migrated;
  }
  if (!projects.length) {
    const fresh = createStudioProject("quote"); projects.push(fresh); await storage.saveProject(fresh);
  }
  bootStage = "restoring active project";
  const lastId = await storage.getMeta("last-active-project");
  const requestedProjectId = new URL(window.location.href).searchParams.get("project");
  const initial = projects.find((item) => item.id === requestedProjectId) || projects.find((item) => item.id === lastId) || projects.sort((a,b)=>String(b.updatedAt||"").localeCompare(String(a.updatedAt||"")))[0];
  await setActiveProject(initial);
  bootStage = "binding studio forms"; bindStudioForms();
  bootStage = "binding discovery controls"; bindStudioDiscovery();
  bootStage = "binding shared design controls"; bindSharedDesignControls();
  bootStage = "binding editor controls"; bindEditorControls();
  bootStage = "binding actions"; bindActions();
  bootStage = "binding offer controls"; bindOfferControls();
  bootStage = "binding keyboard controls"; bindKeyboard();
  renderProjectSelect();
  captureAttribution();
  bootStage = "opening linked studio";
  const requestedTab = new URL(window.location.href).searchParams.get("studio");
  if (requestedTab && Object.hasOwn(STUDIO_BY_TAB, requestedTab)) await switchStudio(requestedTab);
  if (storage.warning) toast("या ब्राउझरमध्ये डिझाईन्स कायमस्वरूपी जतन करता येत नाहीत. कृपया दुसऱ्या ब्राउझरमध्ये प्रयत्न करा.", 5000);
  bootStage = "saving restored project";
  if (activeProject.content?.template !== "starter") await saveActiveProject();
  bootStage = "ready";
}

boot().catch((error) => {
  const detail = error instanceof Error ? `${error.name}: ${error.message}` : String(error);
  const status = $("#saveStatus");
  if (status) status.classList.add(`boot-stage-${bootStage.toLowerCase().replace(/[^a-z0-9-]+/g, "-")}`);
  console.error(`Marathi Design Studio initialization failed at ${bootStage}: ${detail}`, error?.stack || "");
  setSaveStatus("अ‍ॅप सुरू झाले नाही", "error");
  toast("अ‍ॅप सुरू करताना त्रुटी आली. पेज रीलोड करा.", 6000);
});
