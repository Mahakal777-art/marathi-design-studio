import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { resolve, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const origin = "https://marathi-design-studio-full.pages.dev";
const guides = [
  { slug: "local-business-poster", heading: "स्थानिक व्यवसायासाठी चांगले पोस्टर कसे बनवावे?", marker: "पोस्टर पाहणाऱ्या ग्राहकाला काही सेकंदांत तीन गोष्टी समजल्या पाहिजेत" },
  { slug: "kirana-offer-poster", heading: "किराणा किंवा जनरल स्टोअरसाठी ऑफर पोस्टर", marker: "किराणा दुकानाच्या पोस्टरमध्ये वस्तूंचे नाव किंवा गट" },
  { slug: "hotel-tiffin-poster", heading: "हॉटेल, रेस्टॉरंट किंवा टिफिन सेवेसाठी पोस्टर", marker: "खाद्यसेवेच्या जाहिरातीत menu, वेळ आणि order करण्याची पद्धत महत्त्वाची असते." },
  { slug: "salon-beauty-poster", heading: "सलून आणि ब्युटी पार्लरसाठी आकर्षक पोस्टर", marker: "सलून पोस्टरमध्ये सेवा आणि booking कशी करायची हे सर्वात महत्त्वाचे." },
  { slug: "festival-suvichar-cards", heading: "सणांच्या शुभेच्छा आणि सुविचार कार्ड", marker: "सणांचे कार्ड तयार करण्यापूर्वी योग्य सण, दिनांक आणि शुभेच्छा मजकूर तपासा." },
  { slug: "marathi-wedding-biodata", heading: "मराठी लग्न बायोडाटा तयार करताना काय तपासावे?", marker: "बायोडाटा हा वैयक्तिक माहितीचा दस्तऐवज आहे." },
  { slug: "invitation-card", heading: "लग्न किंवा कार्यक्रमासाठी आमंत्रण पत्रिका", marker: "आमंत्रणात कार्यक्रमाचा प्रकार, यजमान/कुटुंब, तारीख, वार, वेळ, स्थळ आणि संपर्क तपशील यांचा क्रम महत्त्वाचा असतो." },
  { slug: "whatsapp-hd-poster-download", heading: "WhatsApp साठी HD पोस्टर डाउनलोड आणि शेअर", marker: "डिझाईन पूर्ण झाल्यावर screenshot घेण्यापेक्षा Download PNG वापरा." }
];

function markupText(value) {
  return value.replace(/<[^>]*>/g, "").replace(/&amp;/g, "&").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/\s+/g, " ").trim();
}
function extractTagContents(html, tagName) {
  const results = [];
  const openTag = "<" + tagName;
  const closeTag = "</" + tagName + ">";
  let cursor = 0;
  while (cursor < html.length) {
    const tagStart = html.indexOf(openTag, cursor);
    if (tagStart < 0) break;
    const contentStart = html.indexOf(">", tagStart);
    if (contentStart < 0) break;
    const contentEnd = html.indexOf(closeTag, contentStart + 1);
    if (contentEnd < 0) break;
    results.push(html.slice(contentStart + 1, contentEnd));
    cursor = contentEnd + closeTag.length;
  }
  return results;
}

function meta(html, attribute, value) {
  return [...html.matchAll(/<meta\b[^>]*>/gi)]
    .map(match => match[0])
    .find(tag => tagAttribute(tag, attribute) === value) || "";
}
function tagAttribute(tag, name) {
  const doubleQuoted = tag.match(new RegExp(name + '="([^"]*)"', "i"));
  const singleQuoted = tag.match(new RegExp(name + "='([^']*)'", "i"));
  return doubleQuoted?.[1] ?? singleQuoted?.[1] ?? "";
}
function canonical(html) {
  return html.match(/<link\s+rel=["']canonical["']\s+href=["']([^"']+)["'][^>]*>/i)?.[1] || "";
}
function jsonLd(html) {
  return [...html.matchAll(/<script\s+type=["']application\/ld\+json["']>([\s\S]*?)<\/script>/gi)].map(match => JSON.parse(match[1]));
}
async function page(path) {
  return readFile(join(root, path), "utf8");
}


test("homepage has a single descriptive Marathi H1 and truthful site/application metadata", async () => {
  const html = await page("index.html");
  const title = markupText(extractTagContents(html, "title")[0] || "");
  const description = tagAttribute(meta(html, "name", "description"), "content");
  const h1s = extractTagContents(html, "h1");
  assert.equal(title, "मराठी डिझाईन स्टुडिओ | मोफत पोस्टर, निमंत्रण व बायोडाटा");
  assert.ok([...description].length >= 140 && [...description].length <= 160);
  assert.equal(description, "व्यवसाय ऑफर पोस्टर, सुविचार कार्ड, लग्न बायोडाटा आणि निमंत्रण पत्रिका मराठीत तयार करा. मजकूर बदला, HD PNG डाउनलोड करा आणि WhatsApp वर शेअर करा.");
  assert.ok(html.includes('lang="mr"') || html.includes("lang='mr'"));
  assert.equal(canonical(html), origin + "/");
  assert.equal(h1s.length, 1);
  assert.equal(markupText(h1s[0][1]), "मराठी पोस्टर, निमंत्रण पत्रिका आणि लग्न बायोडाटा तयार करा मोफत डिझाईन स्टुडिओमध्ये.");
  assert.ok(html.includes('<meta name="robots" content="index, follow">'));
  assert.ok(html.includes('<meta property="og:title" content="' + title + '">'));
  assert.ok(html.includes('<meta property="og:description" content="' + description + '">'));

  const graph = jsonLd(html).flatMap(schema => Array.isArray(schema["@graph"]) ? schema["@graph"] : [schema]);
  const website = graph.find(schema => schema["@type"] === "WebSite");
  const application = graph.find(schema => schema["@type"] === "SoftwareApplication");
  assert.ok(website, "homepage must declare WebSite structured data");
  assert.equal(website.name, "मराठी डिझाईन स्टुडिओ");
  assert.equal(website.alternateName, "MDS");
  assert.equal(website.inLanguage, "mr-IN");
  assert.ok(application, "homepage must declare SoftwareApplication structured data");
  assert.equal(application.name, "मराठी डिझाईन स्टुडिओ");
  assert.equal(application.applicationCategory, "DesignApplication");
  assert.equal(application.operatingSystem, "Any modern web browser");
  assert.equal(application.inLanguage, "mr-IN");
  assert.equal(application.description, description);
  assert.equal(application.offers?.price, "0");
  assert.equal(application.offers?.priceCurrency, "INR");
  assert.equal(application.isAccessibleForFree, true);
  assert.equal(application.featureList.length, 5);
  assert.doesNotMatch(html, /"aggregateRating"|"reviewRating"|"reviewCount"/);
});

test("guides index contains eight concise, individually linked guide summaries", async () => {
  const html = await page("guides.html");
  const links = [...html.matchAll(/<a\s+[^>]*href=["'](\/guides\/[a-z0-9-]+)["'][^>]*>([\s\S]*?)<\/a>/gi)];
  assert.equal(links.length, 8, "index must link to exactly eight guide pages");
  assert.deepEqual(links.map(item => item[1]), guides.map(item => "/guides/" + item.slug));
  for (const guide of guides) {
    assert.ok(html.includes('href="/guides/' + guide.slug + '"'), guide.slug + " summary link missing");
  }
  for (const guide of guides) assert.ok(!html.includes(guide.marker), "full guide body must live on its own page: " + guide.slug);
});

test("every guide page has unique on-page metadata, a single H1, and truthful breadcrumbs/articles", async () => {
  const allTitles = new Set();
  for (let index = 0; index < guides.length; index += 1) {
    const guide = guides[index];
    const path = "guides/" + guide.slug + ".html";
    const html = await page(path);
  const title = markupText(extractTagContents(html, "title")[0] || "");
    const descriptionTag = meta(html, "name", "description");
    const description = tagAttribute(descriptionTag, "content");
    const h1s = [...html.matchAll(/<h1\b[^>]*>([\s\S]*?)<\/h1>/gi)];
    const h1 = markupText(h1s[0]?.[1] || "");
    const url = origin + "/guides/" + guide.slug;

    assert.ok(title, guide.slug + " must have a title");
    assert.ok(!allTitles.has(title), "guide titles must be unique");
    allTitles.add(title);
    assert.ok([...description].length >= 140 && [...description].length <= 160,
      guide.slug + " description must be 140-160 characters; got " + [...description].length);
    assert.equal(canonical(html), url, guide.slug + " canonical");
    assert.equal(h1s.length, 1, guide.slug + " must contain exactly one H1");
    assert.equal(h1, guide.heading, guide.slug + " H1");
    assert.ok(html.includes('<meta property="og:title" content="' + title + '">'), guide.slug + " og:title");
    assert.ok(html.includes('<meta property="og:description" content="' + description + '">'), guide.slug + " og:description");
    assert.ok(html.includes('<meta property="og:url" content="' + url + '">'), guide.slug + " og:url");
    assert.ok(html.includes(guide.marker), guide.slug + " must retain the existing Marathi guide text");
    const articleText = markupText(html.match(/<article class="guide-article">([\s\S]*?)<\/article>/i)?.[1] || "");
    assert.ok([...articleText].length >= 1500, guide.slug + " must contain expanded Marathi guidance");
    assert.ok(html.includes('href="/"') && /डिझाईन टूल|MDS editor|MDS स्टुडिओ|मुख्य MDS editor|मुख्य MDS स्टुडिओ/.test(html),
      guide.slug + " must link to the design tool");
    assert.ok(html.includes('class="breadcrumbs"') && html.includes('href="/">') && html.includes('href="/guides">'),
      guide.slug + " must show linked breadcrumbs");
    const related = html.match(/<nav class="related-guides"[^>]*>([\s\S]*?)<\/nav>/i)?.[1] || "";
    const relatedLinks = [...related.matchAll(/href=["'](\/guides\/[a-z0-9-]+)["']/gi)].map(match => match[1]);
    assert.ok(relatedLinks.length >= 2 && relatedLinks.length <= 3, guide.slug + " must link to 2-3 related guides");
    assert.ok(!relatedLinks.includes("/guides/" + guide.slug), guide.slug + " cannot link to itself as related content");

    const schemas = jsonLd(html);
    const breadcrumb = schemas.find(schema => schema["@type"] === "BreadcrumbList");
    const article = schemas.find(schema => schema["@type"] === "Article");
    assert.ok(breadcrumb, guide.slug + " requires BreadcrumbList JSON-LD");
    assert.equal(breadcrumb.itemListElement.length, 3, guide.slug + " breadcrumb depth");
    assert.ok(article, guide.slug + " requires Article JSON-LD");
    assert.equal(article.headline, h1);
    assert.equal(article.datePublished, "2026-12-18");
    assert.equal(article.dateModified, "2026-12-19");
    assert.equal(article.publisher?.["@type"], "Organization");
    assert.equal(article.publisher?.name, "मराठी डिझाईन स्टुडिओ");
    assert.equal(schemas.filter(schema => schema["@type"] === "Article").length, 1);
    assert.equal(schemas.filter(schema => schema["@type"] === "FAQPage").length, 0);
    assert.doesNotMatch(html, /"aggregateRating"|"reviewRating"|"reviewCount"/);
  }
});

test("guide index has its own metadata, one H1, and BreadcrumbList only", async () => {
  const html = await page("guides.html");
  const title = markupText(extractTagContents(html, "title")[0] || "");
  const description = tagAttribute(meta(html, "name", "description"), "content");
  assert.ok(title);
  assert.ok([...description].length >= 140 && [...description].length <= 160);
  assert.equal(canonical(html), origin + "/guides");
  assert.equal((html.match(/<h1\b/gi) || []).length, 1);
  assert.ok(html.includes('<meta property="og:title" content="' + title + '">'));
  assert.ok(html.includes('<meta property="og:description" content="' + description + '">'));
  assert.ok(html.includes('<meta property="og:url" content="' + origin + '/guides">'));
  assert.ok(html.includes('class="breadcrumbs"'));
  const schemas = jsonLd(html);
  assert.ok(schemas.some(schema => schema["@type"] === "BreadcrumbList"));
  assert.equal(schemas.filter(schema => schema["@type"] === "Article").length, 0);
});

test("sitemap contains exactly each page's canonical URL and a lastmod date", async () => {
  const staticPaths = ["/", "/guides", ...guides.map(guide => "/guides/" + guide.slug), "/posters", "/about", "/privacy", "/terms", "/pdf-tools"];
  const canonicalPages = ["index.html", "guides.html", "posters.html", "about.html", "privacy.html", "terms.html", "pdf-tools.html",
    ...guides.map(guide => "guides/" + guide.slug + ".html")];
  const canonicalUrls = [];
  for (const path of canonicalPages) {
    const html = await page(path);
    const url = canonical(html);
    assert.ok(url, path + " canonical missing");
    canonicalUrls.push(url);
  }
  assert.deepEqual(new Set(canonicalUrls).size, canonicalUrls.length, "canonical URLs must be unique");

  const sitemap = await page("sitemap.xml");
  const entries = [...sitemap.matchAll(/<url>([\s\S]*?)<\/url>/gi)].map(match => {
    const loc = match[1].match(/<loc>([^<]+)<\/loc>/i)?.[1] || "";
    const lastmod = match[1].match(/<lastmod>([^<]+)<\/lastmod>/i)?.[1] || "";
    return { loc, lastmod };
  });
  assert.deepEqual(entries.map(entry => entry.loc).sort(), canonicalUrls.sort(), "sitemap locs must exactly equal all indexed page canonicals");
  for (const entry of entries) assert.match(entry.lastmod, /^2026-12-\d{2}$/, "every sitemap URL needs an ISO lastmod");
  assert.ok(entries.every(entry => !entry.loc.endsWith(".html")), "sitemap must contain only canonical clean URLs");
  assert.equal(entries.find(entry => entry.loc === origin + "/")?.lastmod, "2026-12-21",
    "homepage sitemap lastmod must match its SEO update");
  for (const path of ["/privacy", "/terms"]) {
    assert.ok(entries.some(entry => entry.loc === origin + path), path + " must have one clean canonical entry");
    assert.ok(!entries.some(entry => entry.loc === origin + path + ".html"), path + ".html must not be in sitemap");
  }
  for (const guide of guides) {
    const entry = entries.find(item => item.loc === origin + "/guides/" + guide.slug);
    assert.equal(entry?.lastmod, "2026-12-19");
  }
});

test("PDF tools page has Marathi metadata and a clean canonical route", async () => {
  const html = await page("pdf-tools.html");
  assert.equal(canonical(html), origin + "/pdf-tools");
  assert.equal(html.split("<h1").length - 1, 1);
  for (const feature of ["PDF Merge", "Photo to PDF", "Document Print"]) assert.ok(html.includes(feature));
  assert.ok(html.includes("फाइल अपलोड नाही"));
  assert.ok(!html.includes("fonts.googleapis.com") && !html.includes("adsbygoogle.js"));
});

test("all public pages use the site's one clean privacy and terms canonical form", async () => {
  for (const [path, expected] of [["privacy.html", "/privacy"], ["terms.html", "/terms"]]) {
    const html = await page(path);
    assert.equal(canonical(html), origin + expected);
  }
});
