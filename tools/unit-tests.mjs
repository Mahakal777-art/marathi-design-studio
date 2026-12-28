import test from "node:test";
import assert from "node:assert/strict";
import { readFile, readdir } from "node:fs/promises";
import { createHash } from "node:crypto";
import { resolve, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createStudioProject, syncStudioLayers, getBiodataStyle, STUDIO_IDS } from "../js/core/studio-content.mjs";
import { createProjectForStudio } from "../js/studios/registry.mjs";
import { validateProject, upgradeProject, createTextLayer, CANVAS_PRESETS } from "../js/core/project-model.mjs";
import { ProjectHistory } from "../js/core/history.mjs";
import { EditorController } from "../js/core/editor-controller.mjs";
import { wrapText, layoutText, graphemes } from "../js/core/text-layout.mjs";
import { drawThemeBackground } from "../js/core/theme-renderer.mjs";
import { findTopLayerAtPoint, hitResizeHandle, sortLayersByZIndex } from "../js/core/geometry.mjs";
import { StudioStorage } from "../js/core/storage.mjs";
import { CanvasRenderer } from "../js/core/canvas-renderer.mjs";
import { migrateLegacyLocalStorage, LEGACY_MIGRATION_KEY } from "../js/core/legacy-migration.mjs";
import { createImageLayer } from "../js/core/project-model.mjs";
import { QUOTES, INV, BIZ, BD_IDS, INV_IDS, BIZ_IDS, TEXT_COLORS, FONT_OPTIONS, THEME_IDS, CAT_THEME, BD_SAMPLE } from "../js/data/legacy-data.mjs";
import { onRequest as proxyApiRequest } from "../functions/api/[[path]].js";
import { onRequest as proxyOfferRequest } from "../functions/o/[[path]].js";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");

test("FORM_IDS identifiers used by app.mjs are imported from legacy-data exports", async () => {
  const app = await readFile(join(root, "js/app.mjs"), "utf8");
  const importMatch = app.match(/import\s*\{([^}]+)\}\s*from\s*["']\.\/data\/legacy-data\.mjs["'];/);
  assert.ok(importMatch, "app.mjs must import its legacy data bindings");
  const imported = new Set(importMatch[1].split(",").map((item) => item.trim().split(/\s+as\s+/)[0]));
  const formMatch = app.match(/const FORM_IDS\s*=\s*\[([^\]]+)\];/);
  assert.ok(formMatch, "FORM_IDS declaration must remain explicit");
  const referenced = [...formMatch[1].matchAll(/\.\.\.([A-Z][A-Z0-9_]*)/g)].map((match) => match[1]);
  assert.deepEqual(referenced, ["BD_IDS", "INV_IDS", "BIZ_IDS"]);
  const legacyData = await import("../js/data/legacy-data.mjs");
  for (const name of referenced) {
    assert.ok(imported.has(name), `FORM_IDS uses ${name}, but app.mjs does not import it`);
    assert.ok(name in legacyData, `legacy-data.mjs does not export ${name}`);
  }
});

function mockCanvasContext() {
  const gradient = { addColorStop() {} };
  return new Proxy({}, {
    get(_target, key) {
      if (key === "createLinearGradient" || key === "createRadialGradient") return () => gradient;
      if (key === "measureText") return (text) => ({ width: [...String(text)].length * 12 });
      return () => {};
    },
    set(target, key, value) { target[key] = value; return true; }
  });
}

async function listFiles(path) {
  const found = [];
  for (const entry of await readdir(path, { withFileTypes: true })) {
    const full = join(path, entry.name);
    if (entry.isDirectory()) found.push(...await listFiles(full));
    else found.push(full);
  }
  return found;
}

test("all four legacy studio projects construct and validate", () => {
  for (const studio of STUDIO_IDS) {
    const project = createStudioProject(studio);
    assert.equal(validateProject(project).ok, true, `${studio}: ${validateProject(project).errors.join("; ")}`);
    assert.ok(project.document.layers.length > 0);
    const ids = project.document.layers.map((layer) => layer.id);
    assert.equal(new Set(ids).size, ids.length, `${studio} has duplicate layer IDs`);
  }
});

test("all four original modular starter designs remain available and valid", () => {
  for (const studio of STUDIO_IDS) {
    const project = createProjectForStudio(studio);
    const validation = validateProject(project);
    assert.equal(validation.ok, true, `${studio}: ${validation.errors.join("; ")}`);
    assert.ok(project.document.layers.length >= 5, `${studio} should retain its original starter layers`);
  }
});

test("legacy catalog preserves all category and control counts", () => {
  assert.equal(Object.keys(QUOTES).length, 12);
  assert.equal(Object.keys(INV).length, 8);
  assert.equal(Object.keys(BIZ).length, 8);
  assert.equal(BD_IDS.length, 37);
  assert.equal(INV_IDS.length, 10);
  assert.equal(BIZ_IDS.length, 10);
  assert.equal(TEXT_COLORS.length, 8);
  assert.equal(FONT_OPTIONS.length, 5);
  assert.equal(THEME_IDS.length, 7);
  assert.ok(Object.keys(CAT_THEME).length >= 10);
  assert.ok(Object.values(QUOTES).every((quotes) => Array.isArray(quotes) && quotes.length > 0));
  assert.ok(Object.values(INV).every((event) => event.title && event.n1 && event.n2 && event.verses.length > 0 && event.ph.length === 2));
  assert.ok(Object.values(BIZ).every((category) => category.head && category.badge && /^#[0-9a-f]{6}$/i.test(category.accent)));
  assert.ok(Object.keys(BD_SAMPLE).length >= 18);
});

test("quote, invitation, business and biodata catalog entries are preserved from the legacy source", async () => {
  const legacy = await readFile(join(root, "legacy/index.legacy.html"), "utf8");
  for (const entries of Object.values(QUOTES)) for (const quote of entries) if (quote) assert.ok(legacy.includes(quote), `missing legacy quote: ${quote}`);
  for (const event of Object.values(INV)) {
    for (const value of [event.title, event.n1, event.n2, ...event.ph, ...event.verses.flatMap((verse) => verse.split("\n"))]) {
      if (value) assert.ok(legacy.includes(value), `missing legacy invitation entry: ${value}`);
    }
  }
  for (const category of Object.values(BIZ)) for (const value of [category.head, category.badge, category.accent]) assert.ok(legacy.includes(value), `missing legacy business entry: ${value}`);
  for (const value of Object.values(BD_SAMPLE)) if (value) assert.ok(legacy.includes(value), `missing legacy biodata sample: ${value}`);
});

test("all four original document presets remain available", () => {
  assert.deepEqual(Object.keys(CANVAS_PRESETS), ["square", "portrait", "story", "a4"]);
  assert.deepEqual(CANVAS_PRESETS.square, { label: "Square Post", width: 1080, height: 1080 });
  assert.deepEqual(CANVAS_PRESETS.story, { label: "Story / Status", width: 1080, height: 1920 });
  assert.deepEqual(CANVAS_PRESETS.portrait, { label: "Portrait Post", width: 1080, height: 1350 });
  assert.deepEqual(CANVAS_PRESETS.a4, { label: "A4 Document", width: 1240, height: 1754 });
});

test("project validation rejects duplicate IDs and zero or negative geometry", () => {
  const duplicate = upgradeProject(createStudioProject("quote"));
  duplicate.document.layers.push({ ...duplicate.document.layers[0] });
  assert.equal(validateProject(duplicate).ok, false);
  for (const value of [0, -1]) {
    const invalid = createStudioProject("quote");
    invalid.document.layers[0].width = value;
    assert.equal(validateProject(invalid).ok, false);
  }
});

test("z-order sorting and top-layer hit testing select the upper eligible layer", () => {
  const lower = { id: "lower", type: "rect", x: 10, y: 10, width: 100, height: 100, zIndex: 1 };
  const upper = { id: "upper", type: "rect", x: 10, y: 10, width: 100, height: 100, zIndex: 2 };
  assert.equal(sortLayersByZIndex([upper, lower])[1].id, "upper");
  assert.equal(findTopLayerAtPoint({ x: 50, y: 50 }, [lower, upper]).id, "upper");
  upper.locked = true;
  assert.equal(findTopLayerAtPoint({ x: 50, y: 50 }, [lower, upper]).id, "lower");
  upper.visible = false;
  assert.equal(findTopLayerAtPoint({ x: 50, y: 50 }, [lower, upper]).id, "lower");
});

test("editor supports add, select, text editing, visibility, locking, ordering and deletion", () => {
  const project = createStudioProject("quote");
  const history = new ProjectHistory();
  let selected = null;
  const fakeRenderer = {
    selectLayer(id) { selected = project.document.layers.find((layer) => layer.id === id) || null; },
    getSelectedLayer() { return selected; },
    setProject(next) { this.project = next; selected = null; }
  };
  const editor = new EditorController({ project, renderer: fakeRenderer, history });
  const added = editor.addText();
  assert.equal(added.type, "text");
  editor.select(added.id);
  assert.equal(editor.selected().id, added.id);
  assert.equal(editor.updateLayer(added.id, { text: "मराठी संपादन" }), true);
  assert.equal(editor.selected().id, added.id);
  assert.equal(editor.setVisible(added.id, false), true);
  assert.equal(editor.project.document.layers.find((layer) => layer.id === added.id).visible, false);
  assert.equal(editor.setLocked(added.id, true), true);
  assert.equal(editor.updateLayer(added.id, { text: "लॉक" }), false);
  assert.equal(editor.moveZ(added.id, 1), false);
  assert.equal(editor.setLocked(added.id, false), true);
  assert.equal(editor.moveZ(added.id, 1), true);
  editor.select(added.id);
  assert.equal(editor.deleteSelected(), true);
  assert.equal(editor.project.document.layers.some((layer) => layer.id === added.id), false);
});

test("complete project history restores content, design, assets and layer changes", () => {
  const project = createStudioProject("quote");
  const history = new ProjectHistory();
  let replaced = null;
  const fakeRenderer = { selectLayer() {}, getSelectedLayer() { return null; }, setProject(next) { this.project = next; } };
  const editor = new EditorController({ project, renderer: fakeRenderer, history, onReplace: (next) => { replaced = next; } });
  const layer = editor.addText();
  editor.updateLayer(layer.id, { text: "मराठी चाचणी" });
  history.begin(editor.project);
  editor.project.content.form.bdName = "आधीचे नाव";
  editor.project.content.state.q.zoom = 1.7;
  editor.project.content.assetIds.p = "history-photo";
  editor.project.design.theme = "mumbai";
  editor.project.document.layers.find((item) => item.id === layer.id).x = 245;
  history.commit(editor.project);
  assert.equal(editor.project.document.layers.find((item) => item.id === layer.id).text, "मराठी चाचणी");
  assert.equal(editor.undo(), true);
  assert.ok(replaced);
  assert.equal(editor.project.document.layers.find((item) => item.id === layer.id).text, "मराठी चाचणी");
  assert.equal(editor.project.content.form.bdName || "", "");
  assert.equal(editor.project.content.state.q.zoom || 1, 1);
  assert.equal(editor.project.content.assetIds.p, undefined);
  assert.notEqual(editor.project.design.theme, "mumbai");
  assert.notEqual(editor.project.document.layers.find((item) => item.id === layer.id).x, 245);
  assert.equal(editor.redo(), true);
  assert.equal(editor.project.content.form.bdName, "आधीचे नाव");
  assert.equal(editor.project.content.state.q.zoom, 1.7);
  assert.equal(editor.project.content.assetIds.p, "history-photo");
  assert.equal(editor.project.design.theme, "mumbai");
  assert.equal(editor.project.document.layers.find((item) => item.id === layer.id).x, 245);
});

test("Marathi wrapping preserves grapheme clusters and reports overflow", () => {
  const ctx = mockCanvasContext();
  assert.deepEqual(graphemes("क्ष"), ["क्ष"]);
  assert.deepEqual(graphemes("किं"), ["किं"]);
  const wrapped = wrapText(ctx, "मराठी डिझाईन संपादक", 72, "40px sans-serif");
  assert.ok(wrapped.length > 1);
  const long = "अतिशयलांबलचकशब्दमजकूरजोपुढेहीचालूराहतो";
  assert.ok(wrapText(ctx, long, 60, "24px sans-serif").length > 1);
  const result = layoutText(ctx, { text: "हा खूप मोठा मराठी मजकूर आहे आणि त्याला योग्य प्रकारे मांडले पाहिजे", width: 60, height: 40, fontSize: 40, fontFamily: "sans-serif", autoFit: false }, { minFontSize: 12 });
  assert.equal(result.overflow, true);

  const fontAwareContext = {
    font: "10px sans-serif", stack: [],
    save() { this.stack.push(this.font); },
    restore() { this.font = this.stack.pop(); },
    measureText(value) {
      const size = Number(this.font.match(/(\d+(?:\.\d+)?)px/)?.[1] || 10);
      return { width: [...String(value)].length * size };
    }
  };
  const measured = layoutText(fontAwareContext, {
    text: "SHOP", width: 200, height: 80, fontSize: 30,
    fontFamily: "sans-serif", autoFit: false
  });
  assert.equal(measured.widestLine, 120, "line width must use the final 30px font");
  assert.equal(measured.overflowWidth, false);

  const longMarathiName = "श्री गणेश किराणा स्टोअर्स आणि सुपरमार्केट नाशिक पंचवटी ".repeat(3);
  const fitted = layoutText(ctx, {
    text: longMarathiName, width: 795, height: 142, fontSize: 48,
    minFontSize: 18, fontFamily: '"Noto Sans Devanagari", sans-serif',
    fontWeight: 600, lineHeight: 1.3
  });
  assert.equal(fitted.overflow, false, "long Marathi business names must wrap and fit");
});

test("legacy default business poster geometry migrates to Design A without moving customized layers", () => {
  const project = createStudioProject("business");
  const { width: w, height: h } = project.document.size;
  const story = h > 1400, y = story ? 300 : 210;
  const oldBoxes = {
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
  for (const layer of project.document.layers) if (oldBoxes[layer.id]) Object.assign(layer, oldBoxes[layer.id]);
  project.content.form.bizHead = "आजची खास ऑफर";
  const name = project.document.layers.find((layer) => layer.id === "business-name");
  name.x = 108;
  syncStudioLayers(project);
  const byId = new Map(project.document.layers.map((layer) => [layer.id, layer]));
  assert.equal(byId.get("business-name").x, 108, "user-moved layer position is preserved");
  assert.equal(byId.get("business-name").height, 115, "current poster name height migrates while the customized x position remains");
  assert.equal(byId.has("business-description"), false, "empty description disappears instead of reserving space");
  assert.equal(byId.get("business-headline").y, 297, "headline moves directly under the name band when there is no photo");
  assert.equal(byId.has("photo-biz"), false, "a project with no photo upload gets no photo box or empty placeholder");
  assert.equal(project.content.state.biz.layoutVersion, 2);
  assert.ok(byId.has("photo-logo"), "new business logo layer is added during sync");
});

test("invitation poster text rows never overlap on the square or story page", () => {
  for (const height of [1080, 1920]) {
    const project = createStudioProject("invitation");
    project.document.size = { width: 1080, height };
    syncStudioLayers(project);
    Object.assign(project.content.form, {
      invName1: "सचिन देशमुख", invName2: "प्रिया जोशी", invHost: "देशमुख कुटुंब",
      invDate: "15 जानेवारी 2027", invTime: "संध्या. ६:३०", invVenue: "श्री गणेश मंगल कार्यालय, पुणे",
      invPhone: "9876543210",
      invVerse: "मंगलमूर्ती मोरया\nशुभ विवाह संपन्न होवो\nआनंदाने नटू दोघे"
    });
    syncStudioLayers(project);
    const rows = project.document.layers.filter((layer) => layer.type === "text" && layer.visible && String(layer.text || "").trim());
    assert.ok(rows.length >= 8, `expected the main invitation rows at height ${height}, found ${rows.length}`);
    for (let i = 0; i < rows.length; i += 1) {
      for (let j = i + 1; j < rows.length; j += 1) {
        const a = rows[i], b = rows[j];
        const overlaps = a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;
        assert.equal(overlaps, false, `${a.id} overlaps ${b.id} at height ${height}`);
      }
      assert.ok(rows[i].y >= 0 && rows[i].y + rows[i].height <= height + 1, `${rows[i].id} is outside the page at height ${height}`);
    }
  }
});

test("a hand-moved or hand-hidden business layer keeps that state when the poster re-lays out", () => {
  const project = createStudioProject("business");
  project.content.state.biz.layoutVersion = 2;
  project.content.form.bizDesc = "बदललेला मजकूर";
  syncStudioLayers(project);
  const name = project.document.layers.find((layer) => layer.id === "business-name");
  const description = project.document.layers.find((layer) => layer.id === "business-description");
  assert.ok(description, "a description layer exists while its field has text");
  name.x = 117; name.userMoved = true;
  description.visible = false; description.userHidden = true;
  description.text = "बदललेला मजकूर";
  syncStudioLayers(project);
  const byId = new Map(project.document.layers.map((layer) => [layer.id, layer]));
  assert.equal(byId.get("business-name").x, 117, "a hand-placed layer keeps its x position");
  assert.equal(byId.get("business-description").visible, false, "a layer hidden by hand stays hidden while it has text");
  assert.equal(byId.get("business-description").userHidden, true, "the hand-hidden flag survives a re-layout");
});

test("all advertised themes execute their rendering paths without runtime exceptions", () => {
  const ctx = mockCanvasContext();
  const project = createStudioProject("quote");
  const renderedThemes = [];
  for (const theme of THEME_IDS) {
    project.design.theme = theme;
    const output = drawThemeBackground(ctx, project, {});
    assert.ok(output && typeof output.accent === "string", theme);
    renderedThemes.push(output);
  }
  assert.equal(new Set(renderedThemes).size, THEME_IDS.length, "each theme must resolve to its own renderer configuration");
});

test("new image assets reveal their layer and retain photo crop settings", () => {
  const project = createStudioProject("quote");
  project.content.assetIds.p = "test-photo";
  project.content.state.q.zoom = 1.5;
  project.content.state.q.px = .25;
  syncStudioLayers(project);
  const photo = project.document.layers.find((layer) => layer.type === "image" && layer.slot === "p");
  assert.ok(photo?.visible);
  assert.equal(photo.zoom, 1.5);
  assert.equal(photo.px, .25);
});

test("resize-handle hit testing recognizes the southeast handle", () => {
  const box = { x: 30, y: 40, width: 120, height: 80 };
  assert.equal(hitResizeHandle({ x: 150, y: 120 }, box, 4), "se");
});


test("CanvasRenderer pointer gestures drag, resize and crop an image layer", () => {
  const project = createStudioProject("quote");
  const layer = createTextLayer({ id: "pointer-layer", name: "Pointer layer", text: "चाचणी", x: 50, y: 60, width: 200, height: 120, zIndex: 1 });
  project.document.layers = [layer];
  const renderer = Object.create(CanvasRenderer.prototype);
  renderer.project = project;
  renderer.canvas = { getBoundingClientRect: () => ({ left: 0, top: 0, width: 1080, height: 1080 }), setPointerCapture() {} };
  renderer.selectedLayerId = null; renderer.cropMode = false; renderer.gesture = null;
  let editStarts = 0, editEnds = 0;
  renderer.requestRender = () => {}; renderer.onSelectionChange = () => {}; renderer.onEditStart = () => { editStarts += 1; }; renderer.onEditEnd = () => { editEnds += 1; }; renderer.onProjectChange = () => {};
  const event = (x, y, pointerId = 1) => ({ button: 0, pointerId, clientX: x, clientY: y, preventDefault() {} });
  renderer.handlePointerDown(event(100, 100));
  assert.equal(renderer.getSelectedLayer().id, layer.id);
  renderer.handlePointerMove(event(130, 125)); renderer.handlePointerUp(event(130, 125));
  assert.equal(layer.x, 80); assert.equal(layer.y, 85);
  renderer.handlePointerDown(event(280, 205, 2));
  assert.equal(renderer.gesture.type, "resize");
  renderer.handlePointerMove(event(320, 235, 2)); renderer.handlePointerUp(event(320, 235, 2));
  assert.equal(layer.width, 240); assert.equal(layer.height, 150);
  assert.equal(editStarts, 2, "one edit history start is emitted per pointer gesture");
  assert.equal(editEnds, 2, "one edit history commit is emitted per pointer gesture");

  const imageProject = createStudioProject("quote");
  const image = createImageLayer({ id: "photo-test", assetId: "test-asset", slot: "p", x: 100, y: 100, width: 200, height: 200, visible: true });
  imageProject.document.layers = [image]; imageProject.content.state.q = { zoom: 1, px: 0, py: 0 };
  const crop = Object.create(CanvasRenderer.prototype);
  crop.project = imageProject; crop.canvas = renderer.canvas; crop.selectedLayerId = null; crop.cropMode = true; crop.gesture = null;
  crop.requestRender = () => {}; crop.onSelectionChange = () => {}; crop.onEditStart = () => {}; crop.onEditEnd = () => {}; crop.onProjectChange = () => {};
  crop.handlePointerDown(event(200, 200, 3));
  assert.equal(crop.gesture.type, "crop");
  crop.handlePointerMove(event(250, 220, 3)); crop.handlePointerUp(event(250, 220, 3));
  assert.equal(image.px, .25); assert.equal(image.py, .1);
});

test("legacy localStorage migration creates four projects and assets without deleting source keys", async () => {
  const storage = await new StudioStorage().init();
  const entries = new Map([
    ["ms_state", JSON.stringify({ theme: "sahyadri", q: { cat: "शुभ सकाळ", text: "जुना सुविचार", zoom: 1.4, px: .1, py: -.1 }, _invSizeTouched: true })],
    ["ms_form", JSON.stringify({ bdName: "जुने नाव", invName1: "नाव एक", bizName: "जुने दुकान" })],
    ["ms_images", JSON.stringify({ p: "data:image/png;base64,iVBORw0KGgo=", bg: "data:image/png;base64,iVBORw0KGgo=" })]
  ]);
  const localStorageRef = { getItem(key) { return entries.get(key) ?? null; }, removeItem(key) { entries.delete(key); } };
  const migrated = await migrateLegacyLocalStorage({ storage, localStorageRef });
  assert.equal(migrated.length, 4);
  assert.equal(migrated.find((item) => item.studioId === "quote").content.state.q.text, "जुना सुविचार");
  assert.equal(migrated.find((item) => item.studioId === "biodata").content.form.bdName, "जुने नाव");
  assert.equal(migrated.find((item) => item.studioId === "invitation").content.state.size, "square");
  assert.ok(migrated.every((item) => item.content.assetIds.p && item.content.assetIds.bg));
  assert.equal((await storage.getMeta(LEGACY_MIGRATION_KEY)).projects.length, 4);
  assert.ok(entries.has("ms_state") && entries.has("ms_form") && entries.has("ms_images"));
  assert.equal((await migrateLegacyLocalStorage({ storage, localStorageRef })).length, 0);
});

test("project storage can delete one project without damaging other projects or shared assets", async () => {
  const storage = await new StudioStorage().init();
  const shared = { id: `test-shared-${Date.now()}`, blob: new Blob(["shared"], { type: "text/plain" }) };
  const privateAsset = { id: `test-private-${Date.now()}`, blob: new Blob(["private"], { type: "text/plain" }) };
  const first = createStudioProject("business");
  const second = createStudioProject("quote");
  first.content.assetIds = { businessPhoto: shared.id, background: privateAsset.id };
  second.content.assetIds = { quotePhoto: shared.id };
  await storage.putAsset(shared); await storage.putAsset(privateAsset);
  await storage.saveProject(first); await storage.saveProject(second);
  assert.equal((await storage.getProject(first.id)).id, first.id);
  assert.ok((await storage.listProjects()).some((item) => item.id === first.id));
  const removedAssets = await storage.deleteProject(first.id);
  assert.equal(await storage.getProject(first.id), null);
  assert.equal((await storage.getProject(second.id)).id, second.id);
  assert.ok(await storage.getAsset(shared.id), "an asset referenced by the remaining project must be retained");
  assert.equal(await storage.getAsset(privateAsset.id), null, "an unreferenced project asset should be removed");
  assert.deepEqual(removedAssets, [privateAsset.id]);
  const secondRemoved = await storage.deleteProject(second.id);
  assert.deepEqual(secondRemoved, [shared.id]);
  assert.equal(await storage.getProject(second.id), null);
  assert.equal(await storage.getAsset(shared.id), null);
});

test("all source-relative module imports and HTML production references resolve", async () => {
  const files = await listFiles(join(root, "js"));
  const sourceFiles = [...files, join(root, "sw.js")];
  const importedRuntimePaths = new Set();
  for (const file of sourceFiles) {
    const source = await readFile(file, "utf8");
    for (const match of source.matchAll(/(?:from\s*|import\s*)["'](\.[^"']+)["']/g)) {
      const target = resolve(dirname(file), match[1]);
      await readFile(target, "utf8");
      if (target.startsWith(join(root, "js") + "/")) importedRuntimePaths.add("/" + target.slice(root.length + 1).replaceAll("\\", "/"));
    }
    assert.doesNotMatch(source, /(?:[A-Z]:\\\\|\\\\\\\\Users\\\\)/, `${file} contains a local Windows path`);
  }
  const sw = await readFile(join(root, "sw.js"), "utf8");
  const precache = new Set([...sw.matchAll(/"(\/(?:js|css|assets|index\.html|manifest\.webmanifest)[^" ]*)"/g)].map((m) => m[1]));
  for (const path of importedRuntimePaths) assert.ok(precache.has(path), `${path} is imported but not precached`);
  const html = await readFile(join(root, "index.html"), "utf8");
  for (const path of [...html.matchAll(/(?:src|href)=["'](\/(?:css|js|assets|manifest)[^"']*)["']/g)].map((m) => m[1].split("?")[0])) {
    await readFile(join(root, path.slice(1)), "utf8");
  }
});

test("the new modular HTML retains supported legacy IDs and excludes the preview host", async () => {
  const [legacy, current] = await Promise.all([
    readFile(join(root, "legacy/index.legacy.html"), "utf8"),
    readFile(join(root, "index.html"), "utf8")
  ]);
  const ids = (source) => new Set([...source.matchAll(/\bid=["']([^"']+)["']/g)].map((m) => m[1]));
  const currentIds = ids(current);
  const legacyStaticIds = ids(legacy);
  // The festival CTA is generated as festivalQuote. The preview-host footer ID
  // is intentionally removed so deployment infrastructure is never shown to customers.
  const dynamicLegacyIds = new Set(["festGo", "siteHost"]);
  for (const id of legacyStaticIds) {
    if (!dynamicLegacyIds.has(id)) assert.ok(currentIds.has(id), `missing legacy HTML ID ${id}`);
  }
  const app = await readFile(join(root, "js/app.mjs"), "utf8");
  assert.match(app, /festivalQuote/);
  assert.ok(currentIds.has("btnDeleteProject"), "project manager must expose project deletion");
  assert.match(app, /btnDeleteProject.*deleteCurrentProject/s);
});

test("every service-worker precache entry resolves to a real static application asset", async () => {
  const sw = await readFile(join(root, "sw.js"), "utf8");
  const core = sw.match(/const CORE_ASSETS\s*=\s*\[([\s\S]*?)\];/);
  assert.ok(core, "service worker must declare its core precache list");
  const assets = [...core[1].matchAll(/"([^"]+)"/g)].map((match) => match[1]);
  assert.ok(assets.includes("/posters.html"), "poster gallery must be available in the offline shell");
  const galleryHtml = await readFile(join(root, "posters.html"), "utf8");
  const galleryModuleUrl = galleryHtml.match(/<script type="module" src="([^"]+)"/)?.[1];
  assert.ok(galleryModuleUrl, "poster gallery must declare its module entrypoint");
  const galleryModulePath = galleryModuleUrl.split("?", 1)[0];
  assert.ok(assets.includes(galleryModulePath), "poster gallery module path must be precached");
  assert.match(sw, /cache\.match\(request,\s*\{\s*ignoreSearch:\s*true\s*\}\)/, "versioned static URLs must fall back to the precache key without a query string");
  assert.match(sw, /v44-occasions/, "query matching changes must activate a fresh offline cache");
  assert.ok(assets.includes("/js/core/poster-templates.mjs"), "poster templates must be precached");
  for (const asset of assets) {
    const path = asset === "/" ? "index.html" : asset.replace(/^\//, "").split("?", 1)[0];
    await readFile(join(root, path), "utf8");
  }
});

test("manifest is valid and service worker only deletes application-owned cache versions", async () => {
  const manifest = JSON.parse(await readFile(join(root, "manifest.webmanifest"), "utf8"));
  assert.equal(manifest.start_url, "/");
  assert.equal(manifest.scope, "/");
  assert.ok(manifest.icons.some((item) => item.src === "/assets/icons/icon.svg"));
  const sw = await readFile(join(root, "sw.js"), "utf8");
  assert.match(sw, /name\.startsWith\(CACHE_PREFIX\)/);
  assert.match(sw, /if \(request\.mode === "navigate"\)/);
  assert.match(sw, /"\/js\/business-template-packs\.mjs"/);
  assert.match(sw, /"\/js\/offer-page\.mjs"/);
  assert.match(sw, /url\.pathname\.startsWith\("\/api\/"\) \|\| url\.pathname\.startsWith\("\/o\/"\)/);
  assert.doesNotMatch(sw, /register\(\s*URL\.createObjectURL/);
});

test("the preserved legacy implementation matches the immutable uploaded baseline digest", async () => {
  const expectedSha256 = "8f31206e40f09f9975a4b2759793114ca3b3c4a59593dc50654ea65b5528b374";
  const current = (await readFile(join(root, "legacy/index.legacy.html"), "utf8")).replace(/\r\n/g, "\n");
  assert.equal(createHash("sha256").update(current).digest("hex"), expectedSha256);
});


test("Pages API proxy forwards same-origin requests through the MDS_PLATFORM service binding", async () => {
  const request = new Request("https://preview.example/api/health", { headers: { Origin: "https://preview.example" } });
  let forwarded;
  const response = await proxyApiRequest({
    request,
    env: { MDS_PLATFORM: { fetch: async (incoming) => { forwarded = incoming; return new Response('{"status":"ok"}', { status: 200 }); } } }
  });
  assert.equal(response.status, 200);
  assert.equal(forwarded.url, request.url);
  assert.equal(forwarded.headers.get("origin"), "https://preview.example");
  assert.equal(await response.text(), '{"status":"ok"}');
});

test("Pages public-offer proxy preserves offer and poster paths", async () => {
  const url = "https://preview.example/o/0123456789abcdef0123456789abcdef/poster.svg";
  let forwarded;
  const response = await proxyOfferRequest({
    request: new Request(url),
    env: { MDS_PLATFORM: { fetch: async (incoming) => { forwarded = incoming; return new Response("<svg/>", { status: 200 }); } } }
  });
  assert.equal(response.status, 200);
  assert.equal(forwarded.url, url);
  assert.equal(await response.text(), "<svg/>");
});

test("Pages proxy fails closed when its Worker service binding is absent", async () => {
  for (const handler of [proxyApiRequest, proxyOfferRequest]) {
    const response = await handler({ request: new Request("https://preview.example/api/health"), env: {} });
    assert.equal(response.status, 503);
    assert.deepEqual(await response.json(), { error: "Preview API service is not configured." });
  }
});

test("Pages proxy returns a controlled 502 when the Worker service binding fails", async () => {
  const response = await proxyApiRequest({
    request: new Request("https://preview.example/api/health"),
    env: { MDS_PLATFORM: { fetch: async () => { throw new Error("upstream failure"); } } }
  });
  assert.equal(response.status, 502);
  assert.deepEqual(await response.json(), { error: "The platform service is temporarily unavailable." });
});

test("Pages Functions routing includes AdSense documents and keeps dynamic API, offer and owner routes", async () => {
  const routes = JSON.parse(await readFile(join(root, "_routes.json"), "utf8"));
  assert.equal(routes.version, 1);
  assert.deepEqual([...routes.include].sort(), [
    "/api/*", "/o/*", "/owner", "/owner/*", "/", "/guides", "/guides/*"
  ].sort());
  assert.deepEqual(routes.exclude, []);
  for (const path of ["/api/*", "/o/*", "/owner", "/owner/*", "/", "/guides", "/guides/*"]) {
    assert.ok(routes.include.includes(path), "Pages Functions must execute for " + path);
  }
});




test("service worker bootstrap runs independently of app module initialization", async () => {
  const html = await readFile(join(root, "index.html"), "utf8");
  const bootstrap = await readFile(join(root, "js/register-sw.js"), "utf8");
  const sw = await readFile(join(root, "sw.js"), "utf8");
  const app = await readFile(join(root, "js/app.mjs"), "utf8");
  assert.ok(html.includes('<script src="/js/register-sw.js?v=22" defer></script>'));
  assert.ok(html.includes('<script type="module" src="/js/app.mjs?v=32">'));
  assert.ok(bootstrap.includes('navigator.serviceWorker.register("/sw.js", { updateViaCache: "none" })'));
  assert.ok(bootstrap.includes('sw-bootstrap-loaded'));
  assert.ok(bootstrap.includes('sw-register-complete'));
  assert.ok(bootstrap.includes('controllerchange'));
  assert.ok(bootstrap.includes('registration.update()'));
  assert.ok(bootstrap.includes('mds-sw-reload-v22'));
  // First install must not reload a freshly loaded page; only a real update does.
  assert.ok(bootstrap.includes('let hadController = !!navigator.serviceWorker.controller;'));
  assert.ok(bootstrap.includes('if (!hadController) {'));
  assert.ok(!bootstrap.includes('}, { once: true });'));
  assert.ok(sw.includes('"/js/register-sw.js"'));
  assert.ok(!app.includes("registerServiceWorker();"));
});

test("service worker precaches guide documents and resolves clean guide and policy URLs offline", async () => {
  const sw = await readFile(join(root, "sw.js"), "utf8");
  const routes = JSON.parse(await readFile(join(root, "_routes.json"), "utf8"));
  for (const path of [
    "/guides.html", "/privacy.html", "/terms.html",
    "/guides/local-business-poster.html",
    "/guides/kirana-offer-poster.html",
    "/guides/hotel-tiffin-poster.html",
    "/guides/salon-beauty-poster.html",
    "/guides/festival-suvichar-cards.html",
    "/guides/marathi-wedding-biodata.html",
    "/guides/invitation-card.html",
    "/guides/whatsapp-hd-poster-download.html"
  ]) assert.ok(sw.includes('"' + path + '"'), "offline precache must include " + path);
  assert.ok(sw.includes("function cleanDocumentPath(pathname)"));
  assert.ok(sw.includes('if (pathname === "/guides") return "/guides.html";'));
  assert.ok(sw.includes('if (pathname === "/privacy") return "/privacy.html";'));
  assert.ok(sw.includes('if (pathname === "/terms") return "/terms.html";'));
  assert.ok(sw.includes("cleanDocumentPath(url.pathname)"));
  assert.ok(routes.include.includes("/guides/*"), "individual guides must pass through Pages middleware for production-only AdSense injection");
});

test("customer pages do not expose boot diagnostics", async () => {
  const html = await readFile(join(root, "index.html"), "utf8");
  const app = await readFile(join(root, "js/app.mjs"), "utf8");
  assert.ok(!html.includes("appBootDiagnostic"));
  assert.ok(!app.includes("diagnostic.textContent"));
  assert.ok(!app.includes("dataset.appBootStage"));
});


test("festival banner is displayed and the three-step indicator advances with user actions", async () => {
  const html = await readFile(join(root, "index.html"), "utf8");
  const app = await readFile(join(root, "js/app.mjs"), "utf8");
  const css = await readFile(join(root, "css/app.css"), "utf8");
  // .festival is display:none by default, so showing it requires an explicit display value.
  assert.ok(/\.festival\{[^}]*display:none/.test(css));
  assert.ok(app.includes('strip.hidden = false; strip.style.display = "block";'));
  assert.ok(app.includes('strip.style.display = "none"; return;'));
  // Steps 2 and 3 must react to design and export actions instead of staying inactive.
  assert.ok(app.includes("function markStep(step)"));
  assert.ok(app.includes('for (const panel of [$("#designPanel"), $(".editor-panel")])'));
  assert.ok(html.includes('id="designPanel"'));
  assert.ok(app.includes('downloadBlob(output.blob, output.fileName); markStep(3);'));
  assert.ok(app.includes('await printProject(renderer, activeProject, $("#printImg")); markStep(3);'));
  assert.ok(app.includes('markStep(1);'));
});

test("information modal is a keyboard-accessible dialog", async () => {
  const html = await readFile(join(root, "index.html"), "utf8");
  const app = await readFile(join(root, "js/app.mjs"), "utf8");
  const css = await readFile(join(root, "css/app.css"), "utf8");
  const modalTag = html.match(/<div[^>]*id="modal"[^>]*>/)?.[0] || "";
  assert.ok(modalTag.includes('role="dialog"'));
  assert.ok(modalTag.includes('aria-modal="true"'));
  assert.ok(modalTag.includes('aria-labelledby="modalBody"'));
  assert.ok(modalTag.includes('aria-hidden="true"'));
  assert.ok(app.includes("function closeModal()"));
  assert.ok(app.includes("$$('[data-modal]').forEach((button) => button.addEventListener"));
  assert.ok(app.includes('if (event.key === "Escape") { event.preventDefault(); closeModal(); return; }'));
  assert.ok(app.includes('if (event.key === "Tab")'));
  assert.ok(app.includes('$("#modalX").focus();'));
  assert.ok(app.includes('modal.setAttribute("aria-hidden", "false")'));
  assert.ok(app.includes('modal.setAttribute("aria-hidden", "true")'));
  assert.ok(css.includes('body.modal-open{overflow:hidden}'));
});

test("mutable app modules and styles are revalidated instead of held stale for an hour", async () => {
  const headers = (await readFile(join(root, "_headers"), "utf8")).replace(/\r\n/g, "\n");
  assert.ok(headers.includes("/*.mjs\n  Cache-Control: no-cache, must-revalidate"));
  assert.ok(headers.includes("/*.css\n  Cache-Control: no-cache, must-revalidate"));
  assert.ok(headers.includes("/js/*\n  Cache-Control: no-cache, must-revalidate"));
  assert.ok(headers.includes("/css/*\n  Cache-Control: no-cache, must-revalidate"));
  assert.ok(headers.includes("/js/register-sw.js\n  Cache-Control: no-cache, must-revalidate"));
  assert.ok(headers.includes("/sw.js\n  Cache-Control: no-cache, must-revalidate"));
  assert.ok(headers.includes("/assets/fonts/*\n  Cache-Control: public, max-age=2592000"));
  assert.ok(headers.includes("/assets/samples/*\n  Cache-Control: public, max-age=2592000"));
});

test("home studio labels point at their form controls", async () => {
  const html = await readFile(join(root, "index.html"), "utf8");
  const ids = new Set([...html.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]));
  const forIds = [...html.matchAll(/<label\b[^>]*\bfor="([^"]+)"/g)].map(match => match[1]);
  assert.ok(forIds.length >= 90, `expected linked labels, found ${forIds.length}`);
  for (const id of forIds) assert.ok(ids.has(id), "label for missing id " + id);
  for (const match of html.matchAll(/<(input|select|textarea)\b[^>]*>/gi)) {
    const tag = match[0];
    const id = tag.match(/\bid="([^"]+)"/)?.[1];
    assert.ok(id, "control needs an id: " + tag.slice(0, 80));
    assert.ok(forIds.includes(id) || /aria-label=/.test(tag), "control needs a label or aria-label: " + id);
  }
});

test("font bundle keeps one copy of each font file and links every face", async () => {
  const dir = join(root, "assets", "fonts");
  const files = (await readdir(dir)).filter(name => name.endsWith(".woff2"));
  const hashes = new Map();
  for (const name of files) {
    const digest = createHash("sha1").update(await readFile(join(dir, name))).digest("hex");
    assert.ok(!hashes.has(digest), `duplicate font file ${name} matches ${hashes.get(digest)}`);
    hashes.set(digest, name);
  }
  for (const cssName of ["fonts.css", "inter.css"]) {
    const css = await readFile(join(dir, cssName), "utf8");
    for (const match of css.matchAll(/url\('([^']+\.woff2)'\)/g)) {
      assert.ok(files.includes(match[1]), `${cssName} references missing ${match[1]}`);
    }
  }
  const gallery = await readFile(join(root, "js", "poster-gallery.mjs"), "utf8");
  for (const match of gallery.matchAll(/file: "([^"]+\.woff2)"/g)) {
    assert.ok(files.includes(match[1]), `poster gallery references missing ${match[1]}`);
  }
});

test("home page sample images stay small", async () => {
  const names = ["new-year-poster-sample.png", "festival-pack-3-sample.png", "marriage-biodata-sample.png"];
  let total = 0;
  for (const name of names) total += (await readFile(join(root, "assets", "samples", name))).length;
  assert.ok(total < 500 * 1024, `sample images total ${total} bytes`);
});

test("biodata studio supports optional fields, 10 custom section rows, shared style and A4 page continuation", () => {
  const optional = {
    bdMarital: "अविवाहित", bdNadi: "अनुलोम", bdGan: "देव", bdCharan: "प्रथम", bdAhar: "शाकाहारी",
    bdJobPlace: "पुणे", bdNative: "सातारा", bdKaka: "श्री. दादा पाटील", bdAatya: "सौ. मंगल कुलकर्णी",
    bdMavshi: "सौ. शालन तांबे", bdProperty: "शेती २ एकर, घर", bdHobby: "वाचन, प्रवास, छायाचित्रण"
  };
  const longText = "ही खूप लांब मराठी माहिती आहे जी आपोआप गुंडाळली पाहिजे आणि पुढील ओळीत तसेच गरज पडल्यास दुसऱ्या पानावर जावी. ".repeat(2);
  const project = createStudioProject("biodata", { form: { ...BD_SAMPLE, ...optional } });
  project.content.customRows = Array.from({ length: 10 }, (_, index) => ({
    id: `row-${index}`, label: `अतिरिक्त माहिती ${index + 1}`, value: `${longText} नोंद ${index + 1}.`,
    section: ["personal", "education", "family", "contact"][index % 4]
  }));
  project.content.state.bd.style = { headingColor: "#123456", labelColor: "#234567", valueColor: "#345678", borderColor: "#456789", font: "Rozha One", fontSize: 26 };
  syncStudioLayers(project);
  const style = getBiodataStyle(project);
  const layers = project.document.layers;
  const pageCount = project.content.state.bd.pageCount;
  assert.ok(pageCount >= 2, "long biodata must continue to a second A4 page");
  assert.equal(new Set(layers.map((layer) => layer.id)).size, layers.length, "biodata pages must not duplicate layer IDs");
  const labelRows = layers.filter((layer) => layer.id.startsWith("biodata-label-"));
  const valueRows = layers.filter((layer) => layer.id.startsWith("biodata-value-"));
  assert.ok(labelRows.some((layer) => layer.id === "biodata-label-custom-row-9"), "custom row label missing");
  assert.ok(valueRows.some((layer) => layer.id === "biodata-value-custom-row-9" && layer.text.includes("नोंद 10")), "custom row value missing");
  for (const layer of [...labelRows, ...valueRows]) {
    assert.ok(layer.page >= 0 && layer.page < pageCount, `row ${layer.id} has invalid page`);
    assert.ok(layer.y >= 55 && layer.y + layer.height <= 1604, `row ${layer.id} crosses the A4 page limit`);
    assert.ok(layer.fontSize === 26 && layer.fontFamily.includes("Rozha One"), `row ${layer.id} did not take the shared font/size`);
  }
  assert.ok(labelRows.every((layer) => layer.fill === style.labelColor));
  assert.ok(valueRows.every((layer) => layer.fill === style.valueColor));
  assert.ok(layers.filter((layer) => layer.id.startsWith("biodata-paper")).every((layer) => layer.stroke === style.borderColor));
  assert.ok(layers.filter((layer) => /biodata-(header|gender|name|section-|continued)/.test(layer.id)).every((layer) => layer.fill === style.headingColor));
  // Empty fields are not printed.
  const sparse = createStudioProject("biodata", { form: { bdName: "फक्त नाव", bdNadi: "" } });
  sparse.content.customRows = [{ id: "empty", label: "रिकामी", value: "   ", section: "personal" }];
  syncStudioLayers(sparse);
  assert.equal(sparse.document.layers.some((layer) => layer.id === "biodata-value-bdNadi"), false);
  assert.equal(sparse.document.layers.some((layer) => layer.id === "biodata-value-custom-empty"), false);
  // Older saved biodata without customRows/style keeps working with safe defaults.
  const legacySaved = upgradeProject(createStudioProject("biodata", { form: { bdName: "जुने नाव", bdMarried: "नाही" } }));
  delete legacySaved.content.customRows; delete legacySaved.content.state.bd.style;
  syncStudioLayers(legacySaved);
  assert.equal(legacySaved.content.form.bdName, "जुने नाव");
  assert.equal(getBiodataStyle(legacySaved).fontSize, 23);
  assert.equal(legacySaved.document.layers.some((layer) => layer.id === "biodata-name" && layer.text === "जुने नाव"), true);
});

test("offline campaign QR kit uses the production origin, unique campaign tags and real SVG QR codes", async () => {
  const { CAMPAIGNS, campaignUrl, campaignQrSvg } = await import("./make-campaign-qr.mjs");
  assert.equal(CAMPAIGNS.length, 6);
  assert.equal(new Set(CAMPAIGNS.map((c) => c.id)).size, 6, "campaign ids must be unique");
  assert.equal(new Set(CAMPAIGNS.map((c) => c.campaign)).size, 6, "campaign names must be unique");
  for (const campaign of CAMPAIGNS) {
    const url = campaignUrl(campaign);
    assert.match(url, /^https:\/\/marathi-design-studio-full\.pages\.dev\//);
    assert.match(url, /utm_source=qr&utm_medium=qr&utm_campaign=/);
    const svg = campaignQrSvg(url, campaign.alt);
    assert.match(svg, /^<svg role="img"/);
    assert.ok(svg.includes(`data-campaign-url="${url.replace(/&/g, "&amp;")}"`), "SVG must record its destination URL as valid XML");
    assert.ok(!/="[^"]*&(?!amp;|quot;|lt;|gt;)[^"]*"/.test(svg), "attributes must not contain a raw ampersand");
    const pathData = (svg.match(/ d="[^"]*"/g) || []).join("");
    const modules = (pathData.match(/M/g) || []).length;
    assert.ok(modules > 400, `QR code for ${campaign.id} must contain real modules, got ${modules}`);
  }
  const saved = await readFile(new URL("../docs/growth/qr/QR-SHOP.svg", import.meta.url), "utf8");
  assert.ok(saved.includes("utm_campaign=shop_counter"), "saved QR asset must carry its campaign tag");
});
