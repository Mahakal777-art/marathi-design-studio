import { promises as fs } from "node:fs";
import path from "node:path";
import { vendorPdfLib } from "./vendor-pdf-lib.mjs";

// Build the full MDS Pages artifact from one checked-out Git SHA.
// Preserve the main editor, all public product pages, the gallery and Pages Functions.
const ROOT = process.cwd();
const OUT = path.join(ROOT, "dist-full");
const SHA = process.env.GITHUB_SHA || "local";
const MODE = process.env.MDS_BUILD_MODE || "production";
if (!["production", "preview"].includes(MODE)) throw new Error("MDS_BUILD_MODE must be production or preview; received " + MODE);

const ROOT_FILES = [
  "index.html",
  "owner.html",
  "checkout.html",
  "404.html",
  "privacy.html",
  "terms.html",
  "about.html",
  "guides.html",
  "posters.html",
  "pdf-tools.html",
  "manifest.webmanifest",
  "sw.js",
  "_headers",
  "_routes.json"
];
const DIRECTORIES = ["css", "js", "assets", "functions", "guides"];
const GUIDE_HTML_FILES = [
  "guides/local-business-poster.html",
  "guides/kirana-offer-poster.html",
  "guides/hotel-tiffin-poster.html",
  "guides/salon-beauty-poster.html",
  "guides/festival-suvichar-cards.html",
  "guides/marathi-wedding-biodata.html",
  "guides/invitation-card.html",
  "guides/whatsapp-hd-poster-download.html"
];
const PUBLIC_FILES = [
  ["ads.txt", "ads.txt"],
  ["robots.txt", "robots.txt"],
  ["sitemap.xml", "sitemap.xml"],
  ["googlef5bfb174d29ebe89.html", "googlef5bfb174d29ebe89.html"]
];
const PUBLIC_HTML = new Set([
  "index.html", "privacy.html", "terms.html", "about.html", "guides.html", "posters.html", "pdf-tools.html"
]);
const FORBIDDEN_HTML_MARKER = /<meta\s+name=["']mds-build["']\s+content=["']preview["']/i;

function setMeta(html, name, content) {
  const tag = `<meta name="${name}" content="${content}">`;
  const pattern = new RegExp(`<meta\\s+name=["']${name}["'][^>]*>`, "i");
  if (pattern.test(html)) return html.replace(pattern, tag);
  return html.replace(/<head([^>]*)>/i, (match) => match + "\n  " + tag);
}

await fs.rm(OUT, { recursive: true, force: true });
await fs.mkdir(OUT, { recursive: true });

for (const file of ROOT_FILES) {
  const source = path.join(ROOT, file);
  let content = await fs.readFile(source);
  if (file.endsWith(".html")) {
    let html = content.toString("utf8");
    html = setMeta(html, "mds-build", MODE);
    if (PUBLIC_HTML.has(file)) {
      html = setMeta(html, "robots", MODE === "production" ? "index, follow" : "noindex, nofollow");
      const hasPreviewMarker = FORBIDDEN_HTML_MARKER.test(html);
      if (MODE === "production" && hasPreviewMarker) throw new Error("Preview marker present in production file " + file);
      if (MODE === "preview" && !hasPreviewMarker) throw new Error("Preview marker missing from preview file " + file);
    } else {
      html = setMeta(html, "robots", file === "owner.html" ? "noindex,nofollow" : "noindex, follow");
    }
    content = Buffer.from(html, "utf8");
  }
  await fs.writeFile(path.join(OUT, file), content);
}

for (const directory of DIRECTORIES) {
  await fs.cp(path.join(ROOT, directory), path.join(OUT, directory), { recursive: true });
}

const pdfLibInfo = await vendorPdfLib(path.join(OUT, "vendor"));
console.log("Pinned browser PDF engine included: " + pdfLibInfo.package + " (" + pdfLibInfo.bytes + " bytes)");

// The PDF engine is generated during this build, so add it to the built app-shell
// cache only after its package integrity has been verified.
const serviceWorkerPath = path.join(OUT, "sw.js");
let serviceWorker = await fs.readFile(serviceWorkerPath, "utf8");
const coreAssetsMarker = "const CORE_ASSETS = [";
if (!serviceWorker.includes(coreAssetsMarker) || serviceWorker.includes('"/vendor/pdf-lib.min.js"')) {
  throw new Error("Service worker PDF engine precache marker is missing or duplicated.");
}
serviceWorker = serviceWorker.replace(coreAssetsMarker, coreAssetsMarker + '\\n  "/vendor/pdf-lib.min.js",');
await fs.writeFile(serviceWorkerPath, serviceWorker, "utf8");


for (const file of GUIDE_HTML_FILES) {
  const target = path.join(OUT, file);
  let html = await fs.readFile(target, "utf8");
  html = setMeta(html, "mds-build", MODE);
  html = setMeta(html, "robots", MODE === "production" ? "index, follow" : "noindex, nofollow");
  const hasPreviewMarker = FORBIDDEN_HTML_MARKER.test(html);
  if (MODE === "production" && hasPreviewMarker) throw new Error("Preview marker present in production file " + file);
  if (MODE === "preview" && !hasPreviewMarker) throw new Error("Preview marker missing from preview file " + file);
  await fs.writeFile(target, html, "utf8");
}

for (const [from, to] of PUBLIC_FILES) {
  await fs.copyFile(path.join(ROOT, from), path.join(OUT, to));
}

const REQUIRED_OUTPUTS = [
  "index.html", "owner.html", "checkout.html", "404.html",
  "posters.html", "guides.html", "about.html", "privacy.html", "terms.html", "pdf-tools.html",
  "css/pdf-tools.css", "js/pdf-tools.mjs", "js/pdf-tools-core.mjs",
  "vendor/pdf-lib.min.js", "vendor/PDF-LIB-LICENSE.md",
  "guides/local-business-poster.html",
  "guides/kirana-offer-poster.html",
  "guides/hotel-tiffin-poster.html",
  "guides/salon-beauty-poster.html",
  "guides/festival-suvichar-cards.html",
  "guides/marathi-wedding-biodata.html",
  "guides/invitation-card.html",
  "guides/whatsapp-hd-poster-download.html",
  "css/poster-gallery.css", "css/content-pages.css", "js/poster-gallery.mjs",
  "js/core/poster-templates.mjs", "js/app.mjs",
  "js/order-config.mjs", "js/order-section.mjs", "assets/order-upi-qr.svg",
  "functions/_middleware.js", "functions/api/[[path]].js", "functions/o/[[path]].js",
  "ads.txt", "robots.txt", "sitemap.xml", "googlef5bfb174d29ebe89.html", "_routes.json", "_headers"
];
for (const required of REQUIRED_OUTPUTS) {
  const stat = await fs.stat(path.join(OUT, required)).catch(() => null);
  if (!stat || !stat.isFile()) throw new Error("Missing candidate output file: " + required);
}

for (const forbidden of ["docs", "tools", "worker", "evidence", "release", "legacy", "package.json"]) {
  const exists = await fs.stat(path.join(OUT, forbidden)).catch(() => null);
  if (exists) throw new Error("Forbidden path in candidate output: " + forbidden);
}

const info = JSON.stringify({
  product: "Marathi Design Studio Full",
  commit_sha: SHA,
  sha: SHA,
  mode: MODE,
  builtAt: new Date().toISOString()
}, null, 2) + "\n";
await fs.writeFile(path.join(OUT, "build-info.json"), info, "utf8");
console.log("Full MDS Pages candidate built at dist-full for SHA " + SHA + " (" + MODE + " mode)");
