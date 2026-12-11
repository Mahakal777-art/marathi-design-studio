import { createId } from "./project-model.mjs";

export function dataUrlToBlob(dataUrl) {
  const [header, payload] = String(dataUrl).split(",");
  if (!header || !payload) throw new TypeError("Invalid image data URL");
  const mime = header.match(/data:([^;]+)/)?.[1] || "application/octet-stream";
  const binary = atob(payload);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
  return new Blob([bytes], { type: mime });
}

function decodeImage(blob) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(blob);
    const image = new Image();
    image.onload = () => { URL.revokeObjectURL(url); resolve({ width: image.naturalWidth, height: image.naturalHeight }); };
    image.onerror = () => { URL.revokeObjectURL(url); reject(new Error("The selected image could not be decoded.")); };
    image.src = url;
  });
}

export async function processImageFile(file, maxSide, maxBytes = 12 * 1024 * 1024) {
  if (!(file instanceof Blob) || !file.type.startsWith("image/")) throw new TypeError("Please choose an image file.");
  if (file.size > maxBytes) throw new Error("फोटो १२ MB पेक्षा लहान असावा");
  const sourceUrl = URL.createObjectURL(file);
  try {
    const image = new Image();
    await new Promise((resolve, reject) => { image.onload = resolve; image.onerror = () => reject(new Error("फोटो उघडता आला नाही")); image.src = sourceUrl; });
    const scale = Math.min(1, maxSide / Math.max(image.naturalWidth, image.naturalHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
    canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
    const context = canvas.getContext("2d");
    if (!context) throw new Error("Image processing canvas is unavailable.");
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve, reject) => canvas.toBlob((value) => value ? resolve(value) : reject(new Error("फोटो प्रक्रिया अयशस्वी")), "image/jpeg", 0.86));
    return { id: createId("asset"), blob, mime: blob.type, width: canvas.width, height: canvas.height, originalName: file.name || "uploaded-image", createdAt: new Date().toISOString() };
  } finally { URL.revokeObjectURL(sourceUrl); }
}

export class ImageAssetCache {
  constructor(storage) { this.storage = storage; this.cache = new Map(); this.urls = new Map(); }
  async getImage(assetId) {
    if (!assetId) return null;
    if (this.cache.has(assetId)) return this.cache.get(assetId);
    const record = await this.storage.getAsset(assetId);
    if (!record?.blob) return null;
    const url = URL.createObjectURL(record.blob);
    const image = new Image();
    await new Promise((resolve, reject) => { image.onload = resolve; image.onerror = () => reject(new Error("Saved image asset could not be loaded.")); image.src = url; });
    this.cache.set(assetId, image); this.urls.set(assetId, url);
    return image;
  }
  invalidate(assetId) {
    this.cache.delete(assetId);
    const url = this.urls.get(assetId); if (url) URL.revokeObjectURL(url);
    this.urls.delete(assetId);
  }
  dispose() { for (const url of this.urls.values()) URL.revokeObjectURL(url); this.urls.clear(); this.cache.clear(); }
}
