const PROJECT_VERSION = 2;
let fallbackIdCounter = 0;

export const CANVAS_PRESETS = Object.freeze({
  square: { label: "Square Post", width: 1080, height: 1080 },
  portrait: { label: "Portrait Post", width: 1080, height: 1350 },
  story: { label: "Story / Status", width: 1080, height: 1920 },
  a4: { label: "A4 Document", width: 1240, height: 1754 }
});

export function createId(prefix = "item") {
  if (globalThis.crypto?.randomUUID) return `${prefix}-${globalThis.crypto.randomUUID()}`;
  fallbackIdCounter += 1;
  return `${prefix}-${Date.now().toString(36)}-${fallbackIdCounter.toString(36)}`;
}

export function deepClone(value) {
  if (typeof structuredClone === "function") return structuredClone(value);
  return JSON.parse(JSON.stringify(value));
}

export function createProject({ studioId, title, size = CANVAS_PRESETS.square, background = "#fff7ed", layers = [], content = {}, design = {} }) {
  const now = new Date().toISOString();
  return {
    id: createId("project"), version: PROJECT_VERSION, studioId, title,
    createdAt: now, updatedAt: now,
    document: { size: { width: size.width, height: size.height }, background, layers },
    content: deepClone(content),
    design: {
      theme: "paithani", font: "Tiro Devanagari Marathi", color: "#ffffff", fontScale: 1,
      stickers: true, watermark: true, bgDark: true, bgOverlay: 0.45, sizeKey: "square",
      ...deepClone(design)
    }
  };
}

export function createTextLayer({
  id = createId("text"), name = "Text", text = "", x = 0, y = 0, width = 300, height = 80,
  zIndex = 1, fill = "#1f1720", fontSize = 48, fontFamily = "Noto Sans Devanagari, sans-serif",
  fontWeight = 700, align = "left", lineHeight = 1.2, visible = true, locked = false,
  opacity = 1, contentKey = null, autoHeight = true, rotation = 0, shadow = false, minFontSize = 12
}) {
  return { id, type: "text", name, text, x, y, width, height, zIndex, fill, fontSize, minFontSize, fontFamily, fontWeight, align, lineHeight, visible, locked, opacity, contentKey, autoHeight, rotation, shadow };
}

export function createRectLayer({
  id = createId("rect"), name = "Rectangle", x = 0, y = 0, width = 100, height = 100,
  zIndex = 1, fill = "#ffffff", stroke = null, strokeWidth = 0, radius = 0,
  visible = true, locked = false, opacity = 1, rotation = 0
}) {
  return { id, type: "rect", name, x, y, width, height, zIndex, fill, stroke, strokeWidth, radius, visible, locked, opacity, rotation };
}

export function createEllipseLayer({
  id = createId("ellipse"), name = "Ellipse", x = 0, y = 0, width = 100, height = 100,
  zIndex = 1, fill = "#ffffff", stroke = null, strokeWidth = 0,
  visible = true, locked = false, opacity = 1, rotation = 0
}) {
  return { id, type: "ellipse", name, x, y, width, height, zIndex, fill, stroke, strokeWidth, visible, locked, opacity, rotation };
}

export function createImageLayer({
  id = createId("image"), name = "Image", assetId = null, slot = null,
  x = 0, y = 0, width = 300, height = 300, zIndex = 1, fit = "cover",
  shape = "rect", radius = 16, zoom = 1, px = 0, py = 0,
  visible = true, locked = false, opacity = 1, rotation = 0, contentKey = null
}) {
  return { id, type: "image", name, assetId, slot, x, y, width, height, zIndex, fit, shape, radius, zoom, px, py, visible, locked, opacity, rotation, contentKey };
}

export function createStickerLayer({ id = createId("sticker"), name = "Sticker", emoji = "✨", x = 0, y = 0, width = 90, height = 90, zIndex = 10, fill = "#c9962d", visible = true, locked = false, opacity = 1 }) {
  return { id, type: "sticker", name, emoji, x, y, width, height, zIndex, fill, visible, locked, opacity };
}

export function getProjectSize(project) {
  return { width: project?.document?.size?.width ?? 1080, height: project?.document?.size?.height ?? 1080 };
}
export function getLayers(project) { return Array.isArray(project?.document?.layers) ? project.document.layers : []; }
export function getLayerById(project, layerId) { return getLayers(project).find((layer) => layer.id === layerId) || null; }

export function upgradeProject(input) {
  const project = deepClone(input);
  if (!project || typeof project !== "object") throw new TypeError("Project must be an object");
  project.version = PROJECT_VERSION;
  project.content ||= { form: {}, state: {}, assetIds: {} };
  project.content.form ||= {};
  project.content.state ||= {};
  project.content.assetIds ||= {};
  project.design ||= {};
  project.createdAt ||= project.updatedAt || new Date().toISOString();
  project.updatedAt ||= new Date().toISOString();
  project.document ||= { size: { width: 1080, height: 1080 }, background: "#fff7ed", layers: [] };
  project.document.size ||= { width: 1080, height: 1080 };
  project.document.background ||= "#fff7ed";
  project.document.layers ||= [];
  project.design = { theme: "paithani", font: "Tiro Devanagari Marathi", color: "#ffffff", fontScale: 1,
    stickers: true, watermark: true, bgDark: true, bgOverlay: 0.45, sizeKey: "square", ...project.design };
  return project;
}

export function validateProject(project) {
  const errors = [];
  if (!project || typeof project !== "object" || Array.isArray(project)) return { ok: false, errors: ["Project must be an object."] };
  if (typeof project.id !== "string" || !project.id.trim()) errors.push("Project id is required.");
  if (typeof project.studioId !== "string" || !["quote", "biodata", "invitation", "business"].includes(project.studioId)) errors.push("Project studioId is invalid.");
  if (!project.document || typeof project.document !== "object") errors.push("Project document is required.");
  const width = project.document?.size?.width;
  const height = project.document?.size?.height;
  if (!Number.isFinite(width) || width < 320 || width > 12000) errors.push("Project document width must be between 320 and 12000.");
  if (!Number.isFinite(height) || height < 320 || height > 12000) errors.push("Project document height must be between 320 and 12000.");
  if (!Array.isArray(project.document?.layers)) errors.push("Project document layers must be an array.");
  const ids = new Set();
  for (const layer of getLayers(project)) {
    if (!layer || typeof layer !== "object" || Array.isArray(layer)) { errors.push("Every layer must be an object."); continue; }
    if (typeof layer.id !== "string" || !layer.id.trim()) errors.push("Every layer must have an id.");
    else if (ids.has(layer.id)) errors.push(`Duplicate layer id: ${layer.id}.`);
    else ids.add(layer.id);
    if (!["text", "rect", "ellipse", "image", "sticker"].includes(layer.type)) errors.push(`Unsupported layer type: ${layer.type}`);
    for (const key of ["x", "y", "width", "height", "zIndex"]) {
      if (!Number.isFinite(layer[key])) errors.push(`Layer ${layer.id || "(unknown)"} has invalid ${key}.`);
    }
    if (Number.isFinite(layer.width) && (layer.width <= 0 || layer.width > 12000)) errors.push(`Layer ${layer.id} width must be positive and no greater than 12000.`);
    if (Number.isFinite(layer.height) && (layer.height <= 0 || layer.height > 12000)) errors.push(`Layer ${layer.id} height must be positive and no greater than 12000.`);
    if (layer.rotation != null && !Number.isFinite(layer.rotation)) errors.push(`Layer ${layer.id} rotation must be finite.`);
    if (layer.type === "text") {
      if (typeof layer.text !== "string") errors.push(`Text layer ${layer.id} must have string text.`);
      if (!Number.isFinite(layer.fontSize) || layer.fontSize <= 0 || layer.fontSize > 500) errors.push(`Text layer ${layer.id} fontSize is invalid.`);
      if (layer.align != null && !["left", "center", "right"].includes(layer.align)) errors.push(`Text layer ${layer.id} alignment is invalid.`);
      if (layer.fontFamily != null && typeof layer.fontFamily !== "string") errors.push(`Text layer ${layer.id} fontFamily must be a string.`);
    }
    if (layer.type === "image") {
      if (!layer.assetId && layer.visible !== false) errors.push(`Visible image layer ${layer.id} requires an assetId.`);
      if (layer.zoom != null && (!Number.isFinite(layer.zoom) || layer.zoom < 1 || layer.zoom > 3)) errors.push(`Image layer ${layer.id} zoom must be between 1 and 3.`);
      if (layer.shape != null && !["circle", "rect"].includes(layer.shape)) errors.push(`Image layer ${layer.id} shape is invalid.`);
    }
    if (layer.opacity != null && (!Number.isFinite(layer.opacity) || layer.opacity < 0 || layer.opacity > 1)) errors.push(`Layer ${layer.id} opacity must be between 0 and 1.`);
    if (layer.strokeWidth != null && (!Number.isFinite(layer.strokeWidth) || layer.strokeWidth < 0)) errors.push(`Layer ${layer.id} strokeWidth is invalid.`);
  }
  if (project.content != null && (typeof project.content !== "object" || Array.isArray(project.content))) errors.push("Project content must be an object.");
  if (project.design != null && (typeof project.design !== "object" || Array.isArray(project.design))) errors.push("Project design must be an object.");
  if (project.design?.fontScale != null && (!Number.isFinite(project.design.fontScale) || project.design.fontScale < .4 || project.design.fontScale > 2)) errors.push("Project fontScale must be between 0.4 and 2.");
  return { ok: errors.length === 0, errors };
}
