const DB_NAME = "marathi-design-studio";
const DB_VERSION = 1;
let databasePromise;
const memory = { projects: new Map(), assets: new Map(), meta: new Map() };

function requestResult(request) {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error || new Error("IndexedDB request failed"));
  });
}
function transactionComplete(transaction) {
  return new Promise((resolve, reject) => {
    transaction.oncomplete = () => resolve();
    transaction.onerror = () => reject(transaction.error || new Error("IndexedDB transaction failed"));
    transaction.onabort = () => reject(transaction.error || new Error("IndexedDB transaction aborted"));
  });
}
function referencedAssetIds(project) {
  const ids = new Set(Object.values(project?.content?.assetIds || {}).filter((value) => typeof value === "string" && value));
  for (const layer of project?.document?.layers || []) if (typeof layer?.assetId === "string" && layer.assetId) ids.add(layer.assetId);
  return ids;
}

export async function openStudioDatabase() {
  if (!globalThis.indexedDB) throw new Error("IndexedDB is not available in this browser context.");
  if (!databasePromise) {
    databasePromise = new Promise((resolve, reject) => {
      const request = indexedDB.open(DB_NAME, DB_VERSION);
      request.onupgradeneeded = () => {
        const db = request.result;
        if (!db.objectStoreNames.contains("projects")) db.createObjectStore("projects", { keyPath: "id" });
        if (!db.objectStoreNames.contains("assets")) db.createObjectStore("assets", { keyPath: "id" });
        if (!db.objectStoreNames.contains("meta")) db.createObjectStore("meta", { keyPath: "key" });
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error || new Error("Could not open IndexedDB"));
      request.onblocked = () => reject(new Error("IndexedDB upgrade is blocked by another open tab."));
    });
  }
  return databasePromise;
}

export class StudioStorage {
  constructor() { this.mode = "indexeddb"; }
  async init() {
    try { await openStudioDatabase(); this.mode = "indexeddb"; }
    catch (error) { this.mode = "memory"; this.warning = error; }
    return this;
  }
  async saveProject(project) {
    const value = { ...project, updatedAt: new Date().toISOString() };
    if (this.mode === "memory") { memory.projects.set(value.id, structuredClone(value)); return value; }
    const db = await openStudioDatabase();
    const tx = db.transaction("projects", "readwrite");
    tx.objectStore("projects").put(value);
    await transactionComplete(tx);
    return value;
  }
  async saveProjectsAndAssets(projects, assets, meta = {}) {
    if (this.mode === "memory") {
      for (const asset of assets) memory.assets.set(asset.id, asset);
      for (const project of projects) memory.projects.set(project.id, structuredClone(project));
      for (const [key, value] of Object.entries(meta)) memory.meta.set(key, value);
      return;
    }
    const db = await openStudioDatabase();
    const tx = db.transaction(["projects", "assets", "meta"], "readwrite");
    const projectStore = tx.objectStore("projects"), assetStore = tx.objectStore("assets"), metaStore = tx.objectStore("meta");
    for (const asset of assets) assetStore.put(asset);
    for (const project of projects) projectStore.put(project);
    for (const [key, value] of Object.entries(meta)) metaStore.put({ key, value });
    await new Promise((resolve, reject) => { tx.oncomplete = resolve; tx.onerror = () => reject(tx.error); tx.onabort = () => reject(tx.error || new Error("Storage transaction aborted")); });
  }
  async getProject(id) {
    if (this.mode === "memory") return memory.projects.get(id) || null;
    const db = await openStudioDatabase(); return requestResult(db.transaction("projects").objectStore("projects").get(id));
  }
  async listProjects() {
    const values = this.mode === "memory" ? [...memory.projects.values()] : await requestResult((await openStudioDatabase()).transaction("projects").objectStore("projects").getAll());
    return values.sort((a, b) => String(b.updatedAt || "").localeCompare(String(a.updatedAt || "")));
  }
  async deleteProject(id) {
    if (this.mode === "memory") {
      const target = memory.projects.get(id);
      if (!target) return [];
      memory.projects.delete(id);
      const stillUsed = new Set();
      for (const project of memory.projects.values()) for (const assetId of referencedAssetIds(project)) stillUsed.add(assetId);
      const removed = [...referencedAssetIds(target)].filter((assetId) => !stillUsed.has(assetId));
      for (const assetId of removed) memory.assets.delete(assetId);
      return removed;
    }
    const db = await openStudioDatabase();
    const tx = db.transaction(["projects", "assets"], "readwrite");
    const projectStore = tx.objectStore("projects");
    const assetStore = tx.objectStore("assets");
    const request = projectStore.getAll();
    let removedAssetIds = [];
    request.onsuccess = () => {
      const allProjects = request.result || [];
      const target = allProjects.find((project) => project.id === id);
      if (!target) return;
      const otherProjects = allProjects.filter((project) => project.id !== id);
      const stillUsed = new Set(otherProjects.flatMap((project) => [...referencedAssetIds(project)]));
      removedAssetIds = [...referencedAssetIds(target)].filter((assetId) => !stillUsed.has(assetId));
      projectStore.delete(id);
      for (const assetId of removedAssetIds) assetStore.delete(assetId);
    };
    await transactionComplete(tx);
    return removedAssetIds;
  }
  async putAsset(asset) {
    if (this.mode === "memory") { memory.assets.set(asset.id, asset); return asset; }
    const db = await openStudioDatabase(); const tx = db.transaction("assets", "readwrite");
    tx.objectStore("assets").put(asset); await transactionComplete(tx); return asset;
  }
  async getAsset(id) {
    if (!id) return null;
    if (this.mode === "memory") return memory.assets.get(id) || null;
    const db = await openStudioDatabase(); return requestResult(db.transaction("assets").objectStore("assets").get(id));
  }
  async getMeta(key) {
    if (this.mode === "memory") return memory.meta.get(key) ?? null;
    const db = await openStudioDatabase(); const result = await requestResult(db.transaction("meta").objectStore("meta").get(key)); return result?.value ?? null;
  }
  async setMeta(key, value) {
    if (this.mode === "memory") { memory.meta.set(key, value); return; }
    const db = await openStudioDatabase(); const tx = db.transaction("meta", "readwrite");
    tx.objectStore("meta").put({ key, value }); await transactionComplete(tx);
  }
  async clearAll() {
    if (this.mode === "memory") { memory.projects.clear(); memory.assets.clear(); memory.meta.clear(); return; }
    const db = await openStudioDatabase(); const tx = db.transaction(["projects", "assets", "meta"], "readwrite");
    tx.objectStore("projects").clear(); tx.objectStore("assets").clear(); tx.objectStore("meta").clear();
    await transactionComplete(tx);
  }
}
