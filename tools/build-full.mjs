import { promises as fs } from "node:fs";
import path from "node:path";

// Build the full production-candidate Pages output:
// V1 gallery UI + legacy editor + owner console + Pages Functions, with the
// production build marker (never the preview marker) and an exact-SHA manifest.
const ROOT = process.cwd();
const OUT = path.join(ROOT, "dist-full");
const SHA = process.env.GITHUB_SHA || "local";
const MODE = process.env.MDS_BUILD_MODE === "preview" ? "preview" : "production";

const ROOT_FILES = [
  "index.html",
  "studio.html",
  "posters.html",
  "owner.html",
  "404.html",
  "privacy.html",
  "manifest.webmanifest",
  "sw.js",
  "_headers",
  "_routes.json"
];
const DIRECTORIES = ["css", "js", "assets", "functions"];
const PUBLIC_FILES = [
  ["public/robots.txt", "robots.txt"],
  ["public/sitemap.xml", "sitemap.xml"],
  ["public/og-image.png", "og-image.png"]
];
const PUBLIC_HTML = new Set(["index.html", "studio.html", "posters.html", "privacy.html"]);
const FORBIDDEN_HTML_MARKER = MODE === "production"
  ? /<meta\s+name=["']mds-build["']\s+content=["']preview["']/i
  : /<meta\s+name=["']mds-build["']\s+content=["']production["']/i;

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
    let text = content.toString("utf8");
    text = setMeta(text, "mds-build", MODE);
    if (PUBLIC_HTML.has(file)) {
      text = setMeta(text, "robots", MODE === "production" ? "index, follow" : "noindex, follow");
      if (FORBIDDEN_HTML_MARKER.test(text)) throw new Error("Wrong build marker present in " + file);
    } else {
      text = setMeta(text, "robots", file === "owner.html" ? "noindex,nofollow" : "noindex, follow");
    }
    content = Buffer.from(text, "utf8");
  }
  await fs.writeFile(path.join(OUT, file), content);
}

for (const directory of DIRECTORIES) {
  await fs.cp(path.join(ROOT, directory), path.join(OUT, directory), { recursive: true });
}

for (const [from, to] of PUBLIC_FILES) {
  await fs.copyFile(path.join(ROOT, from), path.join(OUT, to));
}

for (const required of ["index.html", "studio.html", "posters.html", "owner.html", "css/v1.css", "js/v1.mjs", "js/app.mjs", "css/poster-gallery.css", "js/poster-gallery.mjs", "js/core/poster-templates.mjs", "functions/api/[[path]].js", "functions/o/[[path]].js"]) {
  const stat = await fs.stat(path.join(OUT, required)).catch(() => null);
  if (!stat || !stat.isFile()) throw new Error("Missing candidate output file: " + required);
}
for (const forbidden of ["docs", "tools", "worker", "evidence", "release", "legacy", "package.json", "worker/.dev.vars"]) {
  const exists = await fs.stat(path.join(OUT, forbidden)).catch(() => null);
  if (exists) throw new Error("Forbidden path in candidate output: " + forbidden);
}

const info = JSON.stringify({
  product: "Marathi Design Studio Full Candidate",
  commit_sha: SHA,
  sha: SHA,
  mode: MODE,
  builtAt: new Date().toISOString()
}, null, 2) + "\n";
await fs.writeFile(path.join(OUT, "build-info.json"), info, "utf8");
console.log("Full candidate output built at dist-full for SHA " + SHA + " (mode=" + MODE + ")");
