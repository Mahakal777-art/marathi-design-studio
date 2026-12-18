import { dataUrlToBlob } from "./image-assets.mjs";
import { createStudioProject, defaultLegacyForm, STUDIO_IDS, STUDIO_TITLES } from "./studio-content.mjs";
import { DEFAULT_LEGACY_STATE, QUOTES } from "../data/legacy-data.mjs";
import { deepClone } from "./project-model.mjs";

const MIGRATION_KEY = "legacy-migration-v2";
const TAB_BY_STUDIO = { quote: "quote", biodata: "biodata", invitation: "invite", business: "business" };
const IMAGE_SLOTS = ["p", "bd", "inv", "biz", "bg"];

function parseLegacyValue(localStorageRef, key, fallback) {
  try {
    const raw = localStorageRef.getItem(`ms_${key}`);
    return raw == null ? fallback : JSON.parse(raw);
  } catch {
    return fallback;
  }
}

function mergeDeep(base, extra) {
  const result = deepClone(base);
  for (const [key, value] of Object.entries(extra || {})) {
    if (value && typeof value === "object" && !Array.isArray(value) && result[key] && typeof result[key] === "object") result[key] = mergeDeep(result[key], value);
    else result[key] = deepClone(value);
  }
  return result;
}

function convertLegacyImage(dataUrl, slot) {
  const blob = dataUrlToBlob(dataUrl);
  const uuid = globalThis.crypto?.randomUUID?.() || `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
  return { id: `legacy-${slot}-${uuid}`, blob, mime: blob.type, width: 0, height: 0, originalName: `legacy-${slot}`, createdAt: new Date().toISOString() };
}

/**
 * Imports legacy ms_state/ms_form/ms_images into IndexedDB through a single
 * storage transaction. The original localStorage values are deliberately
 * retained; only an explicit user reset may remove them.
 */
export async function migrateLegacyLocalStorage({ storage, localStorageRef = globalThis.localStorage } = {}) {
  if (!storage || !localStorageRef) return [];
  if (await storage.getMeta(MIGRATION_KEY)) return [];

  const legacyKeys = ["ms_state", "ms_form", "ms_images"];
  let hasLegacyData = false;
  try { hasLegacyData = legacyKeys.some((key) => localStorageRef.getItem(key) != null); }
  catch { return []; }
  if (!hasLegacyData) return [];

  const state = mergeDeep(DEFAULT_LEGACY_STATE, parseLegacyValue(localStorageRef, "state", {}));
  const form = { ...defaultLegacyForm(), ...parseLegacyValue(localStorageRef, "form", {}) };
  const imageData = parseLegacyValue(localStorageRef, "images", {});
  const assets = [];
  const assetIds = {};
  for (const slot of IMAGE_SLOTS) {
    const dataUrl = imageData?.[slot];
    if (typeof dataUrl !== "string" || !dataUrl.startsWith("data:image/")) continue;
    try {
      const asset = convertLegacyImage(dataUrl, slot);
      assets.push(asset);
      assetIds[slot] = asset.id;
    } catch (error) {
      console.warn(`Legacy ${slot} image was skipped because it could not be decoded as a data URL.`, error);
    }
  }

  const migrated = STUDIO_IDS.map((studioId) => {
    const projectState = deepClone(state);
    projectState.tab = TAB_BY_STUDIO[studioId];
    if (studioId === "invitation" && !projectState._invSizeTouched) projectState.size = "story";
    if (studioId === "quote" && !projectState.q?.text) projectState.q.text = QUOTES[projectState.q?.cat]?.[0] || QUOTES["आजचा सुविचार"][0];
    const project = createStudioProject(studioId, {
      title: `${STUDIO_TITLES[studioId]} · स्थलांतरित प्रकल्प`,
      form,
      state: projectState,
      assetIds,
      template: "legacy"
    });
    project.content.migratedFromLegacy = true;
    return project;
  });

  await storage.saveProjectsAndAssets(migrated, assets, {
    [MIGRATION_KEY]: {
      completedAt: new Date().toISOString(),
      projects: migrated.map((project) => project.id),
      migratedAssetSlots: Object.keys(assetIds)
    }
  });
  return migrated;
}

export const LEGACY_MIGRATION_KEY = MIGRATION_KEY;
