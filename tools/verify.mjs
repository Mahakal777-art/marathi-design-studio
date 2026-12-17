import { createServer } from "node:http";
import { readFile, stat } from "node:fs/promises";
import { existsSync } from "node:fs";
import { extname, join, resolve } from "node:path";
import { execFileSync } from "node:child_process";

const root = resolve(process.cwd());

const requiredFiles = [
  "index.html",
  "studio.html",
  "css/v1.css",
  "js/v1.mjs",
  "js/core/poster-templates.mjs",
  "manifest.webmanifest",
  "sw.js",
  "_headers",
  "functions/_middleware.js",
  "public/ads.txt",
  "public/robots.txt",
  "public/sitemap.xml",
  "assets/icons/icon.svg",
  "css/app.css",
  "css/experience.css",
  "js/app.mjs",
  "js/core/geometry.mjs",
  "js/core/project-model.mjs",
  "js/core/canvas-renderer.mjs",
  "js/studios/quote.mjs",
  "js/studios/biodata.mjs",
  "js/studios/invitation.mjs",
  "js/studios/business.mjs",
  "js/studios/registry.mjs",
  "legacy/index.legacy.html"
];

const jsFiles = [
  "sw.js",
  "functions/_middleware.js",
  "js/app.mjs",
  "js/v1.mjs",
  "js/core/geometry.mjs",
  "js/core/project-model.mjs",
  "js/core/canvas-renderer.mjs",
  "js/studios/quote.mjs",
  "js/studios/biodata.mjs",
  "js/studios/invitation.mjs",
  "js/studios/business.mjs",
  "js/studios/registry.mjs",
  "tools/verify.mjs"
];

const httpPaths = [
  "/",
  "/index.html",
  "/studio.html",
  "/css/v1.css",
  "/js/v1.mjs",
  "/js/core/poster-templates.mjs",
  "/manifest.webmanifest",
  "/css/app.css",
  "/css/experience.css",
  "/assets/icons/icon.svg",
  "/js/app.mjs",
  "/js/core/geometry.mjs",
  "/js/core/project-model.mjs",
  "/js/core/canvas-renderer.mjs",
  "/js/studios/registry.mjs"
];

const mimeTypes = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".svg": "image/svg+xml; charset=utf-8",
  ".webmanifest": "application/manifest+json; charset=utf-8"
};

await run();

async function run() {
  console.log("Marathi Design Studio verification");
  console.log("----------------------------------");

  await checkRequiredFiles();
  checkJavaScriptSyntax();
  await checkManifest();
  await checkServiceWorker();
  await checkStudioDiscovery();
  await checkCustomerFacingCopy();
  await checkModules();
  await checkHttpServer();

  console.log("");
  console.log("PASS");
}

async function checkRequiredFiles() {
  for (const file of requiredFiles) {
    const fullPath = join(root, file);

    if (!existsSync(fullPath)) {
      throw new Error(`Missing required file: ${file}`);
    }

    const fileStat = await stat(fullPath);

    if (!fileStat.isFile()) {
      throw new Error(`Required path is not a file: ${file}`);
    }
  }

  console.log("✓ Required files found");
}

function checkJavaScriptSyntax() {
  for (const file of jsFiles) {
    execFileSync(process.execPath, ["--check", join(root, file)], {
      stdio: "pipe"
    });
  }

  console.log("✓ JavaScript syntax checks passed");
}

async function checkManifest() {
  const manifestText = await readFile(join(root, "manifest.webmanifest"), "utf8");
  const manifest = JSON.parse(manifestText);

  if (!manifest.name || !manifest.short_name || !manifest.start_url) {
    throw new Error("Manifest must include name, short_name and start_url.");
  }

  if (!Array.isArray(manifest.icons) || manifest.icons.length === 0) {
    throw new Error("Manifest must include at least one icon.");
  }

  console.log("✓ Manifest checks passed");
}

async function checkServiceWorker() {
  const serviceWorkerText = await readFile(join(root, "sw.js"), "utf8");

  for (const asset of [
    "/css/experience.css",
    "/js/core/canvas-renderer.mjs",
    "/js/core/geometry.mjs",
    "/js/studios/registry.mjs"
  ]) {
    if (!serviceWorkerText.includes(asset)) {
      throw new Error(`Service worker cache list is missing ${asset}`);
    }
  }

  if (!serviceWorkerText.includes("self.addEventListener(\"fetch\"")) {
    throw new Error("Service worker must include a fetch handler.");
  }

  console.log("✓ Service Worker checks passed");
}

async function checkStudioDiscovery() {
  const html = await readFile(join(root, "studio.html"), "utf8");
  const app = await readFile(join(root, "js/app.mjs"), "utf8");
  const v1Html = await readFile(join(root, "index.html"), "utf8");
  const v1Source = await readFile(join(root, "js/v1.mjs"), "utf8");
  for (const marker of ["id=\"categoryChips\"", "id=\"v1Gallery\"", "id=\"editorView\"", "id=\"resultView\"", "id=\"btnCreatePoster\"", "id=\"btnWhatsApp\"", "id=\"btnDownloadV1\""]) {
    if (!v1Html.includes(marker)) throw new Error(`Version 1 home is missing required markup: ${marker}`);
  }
  for (const category of ["सण", "दुकान", "हॉटेल", "सलून", "सुविचार", "निमंत्रण"]) {
    if (!v1Source.includes(`\"${category}\"`)) throw new Error(`Version 1 category chip is missing: ${category}`);
  }
  if (v1Html.includes("mumbaiHeroTitle") || v1Html.includes("studio-discovery")) throw new Error("Version 1 home must not include the old marketing hero.");
  const requiredMarkup = [
    'id="mumbaiHeroTitle"',
    'id="studio-discovery"',
    'id="studioSearch"',
    'id="studioFilters"',
    'id="studioCards"',
    'data-studio-filter="business"',
    'data-goto="quote"',
    'data-goto="biodata"',
    'data-goto="invite"',
    'data-goto="business"',
  ];

  if (!/href="\/css\/experience\.css(?:\?[^"]*)?"/.test(html)) {
    throw new Error("Landing experience stylesheet must be linked, with an optional cache-busting query.");
  }

  if (!/class="[^"]*\bhero-sample-grid\b[^"]*"/.test(html)) {
    throw new Error("Landing experience must include the hero sample grid.");
  }

  for (const marker of requiredMarkup) {
    if (!html.includes(marker)) {
      throw new Error(`Landing experience is missing required markup: ${marker}`);
    }
  }

  const sampleCount = (html.match(/class="hero-sample hero-sample-/g) || []).length;
  if (sampleCount !== 4) throw new Error(`Expected 4 visual sample cards, found ${sampleCount}.`);

  const cardCount = (html.match(/class="studio-discovery-card"/g) || []).length;
  if (cardCount !== 4) {
    throw new Error(`Expected 4 studio discovery cards, found ${cardCount}.`);
  }

  if (
    !app.includes("function bindStudioDiscovery()") ||
    !app.includes("bindStudioDiscovery();") ||
    !app.includes('$$(".tabs [data-tab]").forEach') ||
    !app.includes('$$("[data-goto]").forEach') ||
    !app.includes('const cards = $$(".studio-discovery-card");') ||
    app.includes('$$$("')
  ) {
    throw new Error("Studio navigation and discovery controls must bind all matching elements.");
  }

  console.log("✓ Mumbai landing experience and studio discovery checks passed");
}


async function checkCustomerFacingCopy() {
  const html = await readFile(join(root, "studio.html"), "utf8");
  const app = await readFile(join(root, "js/app.mjs"), "utf8");
  const studio = await readFile(join(root, "js/core/studio-content.mjs"), "utf8");
  const renderer = await readFile(join(root, "js/core/canvas-renderer.mjs"), "utf8");
  const customerSources = [html, app, studio, renderer].join("\\n");
  const forbidden = [
    "Cloudflare Worker", "IndexedDB उपलब्ध नाही", "या MVP मध्ये", "R2 सक्रिय",
    "Original Starter", "Modular Marathi Design Editor", "Layer Editor",
    "Create Offer Link", "No layer selected", "Selected: ", "Status: PENDING",
    "ब्राउझर IndexedDB बंद आहे", "marathi-design-studio-preview.pages.dev", "siteHost", "appBootDiagnostic", "dataset.appBootStage", "HD PNG तयार", "PNG डाउनलोड आणि WhatsApp संदेश उघडला", "प्रकल्प हटवता आला नाही", "प्रकल्प उघडता आला नाही"
  ];
  for (const phrase of forbidden) if (customerSources.includes(phrase)) throw new Error(`Developer-facing wording remains in customer source: ${phrase}`);
  for (const marker of [
    "डिझाईनमधील घटक बदला", "नमुना डिझाईन", "ऑफर लिंक तयार करा",
    "तुमची डिझाईन्स आणि निवडलेले फोटो या डिव्हाइसवरच जतन होतात.",
    "बँक व्यवहार क्रमांक नोंदवा"
  ]) if (!customerSources.includes(marker)) throw new Error(`Customer-friendly Marathi copy is missing: ${marker}`);
  if (
    !app.includes('$$(".tabs [data-tab]").forEach') ||
    !app.includes('$$("[data-goto]").forEach') ||
    !app.includes('const cards = $$(".studio-discovery-card");') ||
    app.includes('$$$("')
  ) throw new Error("Studio controls must use valid multi-element selectors.");
  if (html.includes('id="siteHost"')) throw new Error("Preview deployment host must not appear in the customer footer.");
  if (!renderer.includes('ctx.fillText("मराठी डिझाईन स्टुडिओ"')) throw new Error("Watermark must use the product brand, not the deployment host.");
  if (!app.includes("Cloudflare ही सेवा पुरवठादार कंपनी") || !app.includes("Google Fonts ही बाह्य सेवा")) throw new Error("Privacy policy must retain clear third-party service-provider disclosures.");
  if (app.includes("Cloudflare Worker") || app.includes("D1 डेटाबेस")) throw new Error("Privacy policy must not expose internal deployment architecture.");
  console.log("✓ Customer-facing Marathi copy and technical-content separation checks passed");
}

async function checkModules() {
  const { listStudios, createProjectForStudio } = await import(pathToFileUrl("js/studios/registry.mjs"));
  const { validateProject } = await import(pathToFileUrl("js/core/project-model.mjs"));
  const { findTopLayerAtPoint } = await import(pathToFileUrl("js/core/geometry.mjs"));
  const { CanvasRenderer } = await import(pathToFileUrl("js/core/canvas-renderer.mjs"));

  const studios = listStudios();

  if (studios.length !== 4) {
    throw new Error(`Expected 4 studios, found ${studios.length}.`);
  }

  if (typeof CanvasRenderer !== "function") {
    throw new Error("CanvasRenderer export must be a class/function.");
  }

  for (const studio of studios) {
    const project = createProjectForStudio(studio.id);
    const validation = validateProject(project);

    if (!validation.ok) {
      throw new Error(`${studio.id} project validation failed: ${validation.errors.join(", ")}`);
    }

    const topLayer = findTopLayerAtPoint(
      { x: project.document.size.width / 2, y: project.document.size.height / 2 },
      project.document.layers
    );

    if (!topLayer) {
      throw new Error(`${studio.id} must have at least one hittable layer near the canvas center.`);
    }
  }

  console.log("✓ Studio registry, project model and hit-testing checks passed");
}

async function checkHttpServer() {
  const server = createStaticServer();
  await new Promise((resolveListen) => server.listen(0, "127.0.0.1", resolveListen));

  const { port } = server.address();

  try {
    for (const path of httpPaths) {
      const response = await fetch(`http://127.0.0.1:${port}${path}`);

      if (response.status !== 200) {
        throw new Error(`HTTP ${path} returned ${response.status}`);
      }

      await response.arrayBuffer();
    }
  } finally {
    await new Promise((resolveClose) => server.close(resolveClose));
  }

  console.log("✓ Local HTTP server checks passed");
}

function createStaticServer() {
  return createServer(async (request, response) => {
    try {
      const url = new URL(request.url, "http://127.0.0.1");
      const safePath = url.pathname === "/" ? "/index.html" : url.pathname;
      const normalizedPath = safePath.replace(/^\/+/, "");
      const fullPath = join(root, normalizedPath);

      if (!fullPath.startsWith(root)) {
        response.writeHead(403);
        response.end("Forbidden");
        return;
      }

      const body = await readFile(fullPath);
      const extension = extname(fullPath);
      response.writeHead(200, {
        "Content-Type": mimeTypes[extension] || "application/octet-stream",
        "Cache-Control": "no-store"
      });
      response.end(body);
    } catch {
      response.writeHead(404);
      response.end("Not found");
    }
  });
}

function pathToFileUrl(relativePath) {
  const fullPath = join(root, relativePath).replaceAll("\\", "/");
  return `file://${fullPath.startsWith("/") ? "" : "/"}${fullPath}`;
}