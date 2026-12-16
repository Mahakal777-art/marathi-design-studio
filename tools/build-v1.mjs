import { promises as fs } from "node:fs";
import path from "node:path";

const ROOT = process.cwd();
const OUT = path.join(ROOT, "dist-v1");
const LIMIT = 20 * 1024 * 1024;
const excluded = /(^|\/)(functions|worker|tests?|docs|evidence)(\/|$)|(^|\/)(owner(?:\.html)?|offer-page(?:\.mjs)?)(\/|$)|(^|\/)\.env(?:\.|$)|\.dev\.vars/i;
const visited = new Set();
const queue = ["index.html"];

function resolveLocal(ref, from) {
  if (!ref || /^(?:[a-z]+:|\/\/|#|data:|blob:)/i.test(ref)) return null;
  const clean = decodeURIComponent(ref.split(/[?#]/, 1)[0]);
  const value = clean.startsWith("/") ? clean.slice(1) : path.posix.join(path.posix.dirname(from), clean);
  const normalized = path.posix.normalize(value);
  if (normalized === ".." || normalized.startsWith("../")) throw new Error("Asset escapes repository: " + ref);
  return normalized;
}
async function isFile(file) { try { return (await fs.stat(path.join(ROOT, file))).isFile(); } catch { return false; } }
function add(ref, from) {
  const file = resolveLocal(ref, from);
  if (file && !excluded.test(file) && !visited.has(file)) queue.push(file);
}
function scan(text, file) {
  const patterns = [
    /<(?:script|link|img|source|audio|video|iframe)[^>]+?(?:src|href)=["']([^"']+)["'][^>]*>/gi,
    /@import\s+(?:url\()?["']?([^"')\s;]+)["']?\)?/gi,
    /url\(\s*["']?([^"')]+)["']?\s*\)/gi,
    /\b(?:import|export)\s+(?:[^"'()]*?\s+from\s+)?["']([^"']+)["']/g,
    /\bimport\s*\(\s*["']([^"']+)["']\s*\)/g,
    /["'](\/(?:studio\.html|legacy\/[^"']+|assets\/[^"']+|css\/[^"']+|js\/[^"']+|manifest\.webmanifest|sw\.js|index\.html))["']/g
  ];
  for (const pattern of patterns) for (const match of text.matchAll(pattern)) add(match[1], file);
}
function scanPrecache(text) {
  const match = text.match(/(?:CORE_ASSETS|PRECACHE_URLS|PRECACHE_ASSETS)\s*=\s*\[([\s\S]*?)\]/);
  if (!match) return;
  for (const item of match[1].matchAll(/["']([^"']+)["']/g)) {
    if (/^\/(?:api|o|owner)(?:\/|$)/.test(item[1]) || /owner|offer-page|payment/i.test(item[1])) continue;
    add(item[1], "sw.js");
  }
}
await fs.rm(OUT, { recursive: true, force: true });
while (queue.length) {
  const file = queue.shift();
  if (visited.has(file) || excluded.test(file)) continue;
  if (!(await isFile(file))) throw new Error("Missing dependency in static closure: " + file);
  const stat = await fs.stat(path.join(ROOT, file));
  if (stat.size > LIMIT) throw new Error("File exceeds 20 MB: " + file);
  visited.add(file);
  const content = await fs.readFile(path.join(ROOT, file));
  const text = content.toString("utf8");
  if (file === "sw.js") scanPrecache(text);
  scan(text, file);
}
if (!visited.has("index.html")) throw new Error("index.html missing");
const forbiddenFetch = /(?:fetch|XMLHttpRequest\.open|axios\.(?:get|post|put|delete))\s*\(\s*["'](?:https?:\/\/[^"']+)?\/(?:api|o)(?:\/|["'])/i;
const forbiddenNavigation = /(?:location(?:\.href)?\s*=|window\.open)\s*\(\s*["']\/(?:owner(?:\.html)?|api|o)(?:\/|["'])/i;
await fs.mkdir(OUT, { recursive: true });
let total = 0;
for (const file of [...visited].sort()) {
  const source = await fs.readFile(path.join(ROOT, file));
  let decoded = source.toString("utf8");
  if (file === "js/app.mjs") {
    const start = decoded.indexOf("function offerOwnerKey(slug)");
    const end = decoded.indexOf("function bindActions()", start);
    if (start < 0 || end < 0) throw new Error("Cannot isolate publishing/payment code in legacy editor.");
    decoded = decoded.slice(0, start) + "function bindOfferControls() { throw new Error('Publishing and payments are disabled in V1 static.'); }\n\n" + decoded.slice(end);
  }
  if (file === "studio.html") {
    decoded = decoded.replace("<head>", '<head>\n  <meta name="mds-build" content="production">');
    decoded = decoded.replace(/<a([^>]*?)href=["']\/owner(?:\/[^"']*)?["']([^>]*)>/gi, "<a$1$2 hidden>");
  }
  if (file === "sw.js") {
    decoded = decoded.replace(/,\s*["']\/js\/offer-page\.mjs["']/, "");
    if (decoded.includes("/js/offer-page.mjs")) throw new Error("Offer module remains in service-worker precache.");
  }
  if (forbiddenFetch.test(decoded) || forbiddenNavigation.test(decoded)) throw new Error("Forbidden API/offer/owner route in " + file);
  if (/owner\.html|\/owner(?:\/|["'])|offer-page|payment(?:s|[-_/])/i.test(file)) throw new Error("Forbidden owner/payment code path: " + file);
  const dest = path.join(OUT, file);
  await fs.mkdir(path.dirname(dest), { recursive: true });
  await fs.writeFile(dest, decoded);
  total += Buffer.byteLength(decoded);
}
const info = JSON.stringify({ product: "Marathi Design Studio V1 Static", sha: process.env.GITHUB_SHA || "local", builtAt: new Date().toISOString() }, null, 2) + "\n";
await fs.writeFile(path.join(OUT, "build-info.json"), info);
const bytes = total + Buffer.byteLength(info);
console.log("V1 static closure: " + (visited.size + 1) + " files, " + bytes + " bytes (" + (bytes / 1048576).toFixed(2) + " MiB)");
