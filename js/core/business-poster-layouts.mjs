import { createTextLayer, createRectLayer, createImageLayer } from "./project-model.mjs";
import { BIZ_SAMPLE } from "../data/legacy-data.mjs";

const PALETTES = {
  "retail-premium": { bg: "#153e2b", accent: "#f2c94c", ink: "#12291d", paper: "#fff8e8", soft: "#22513a" },
  "retail-local": { bg: "#fff4d6", accent: "#bd3b2e", ink: "#38271c", paper: "#ffffff", soft: "#f3ddaa" },
  "food-premium": { bg: "#28160f", accent: "#e9b84e", ink: "#28160f", paper: "#fff0d2", soft: "#43251a" },
  "food-local": { bg: "#8c2f20", accent: "#ffd36a", ink: "#3d1d13", paper: "#fff4df", soft: "#6f2519" },
  "salon-premium": { bg: "#f9e4e8", accent: "#9e3157", ink: "#54203a", paper: "#ffffff", soft: "#f3ccd6" },
  "salon-local": { bg: "#203b68", accent: "#f0d18c", ink: "#172c50", paper: "#f8fbff", soft: "#2c4b7d" }
};
const FONT = '"Noto Sans Devanagari", sans-serif';
const value = (v) => String(v ?? "").trim();

// Pick the text colour with the stronger contrast so dark text never lands on a dark fill.
export function readableOn(fill, { light = "#fff8e8", dark = "#12291d" } = {}) {
  const shade = (hex) => {
    const clean = String(hex || "").replace("#", "");
    if (clean.length !== 6) return null;
    const rgb = [0, 2, 4].map((i) => parseInt(clean.slice(i, i + 2), 16) / 255)
      .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2];
  };
  const base = shade(fill);
  const lightShade = shade(light), darkShade = shade(dark);
  if (base === null) return light;
  const contrast = (a, b) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
  return contrast(base, lightShade) >= contrast(base, darkShade) ? light : dark;
}

function txt(id, name, text, x, y, width, height, { fill = "#12291d", size = 36, min = 14, weight = 700, align = "center", line = 1.22, z = 10 } = {}) {
  const content = value(text);
  return createTextLayer({ id, name, text: content, x, y, width, height, zIndex: z, fill, fontFamily: FONT, fontSize: size, minFontSize: min, fontWeight: weight, align, lineHeight: line, visible: !!content, autoHeight: true });
}

function rect(id, x, y, width, height, fill, z = 1, radius = 18) {
  return createRectLayer({ id, name: id, x, y, width, height, fill, radius, zIndex: z, locked: true });
}

function image(project, slot, id, x, y, width, height, z = 5) {
  const assetId = project.content.assetIds?.[slot] || null;
  return createImageLayer({
    id, name: slot === "logo" ? "व्यवसायाचा लोगो" : "उत्पादनाचा फोटो", slot, assetId, x, y, width, height,
    zIndex: z, shape: "rect", radius: 16, visible: !!assetId, locked: false,
    zoom: project.content.state?.[slot]?.zoom || 1, px: project.content.state?.[slot]?.px || 0, py: project.content.state?.[slot]?.py || 0,
    contentKey: "asset:" + slot
  });
}

function categoryFor(type) {
  const s = String(type || "").toLowerCase();
  if (/हॉटेल|खाद्य|टिफिन|रेस्टॉरंट|food|cafe/.test(s)) return "food";
  if (/सलून|ब्युटी|पार्लर|beauty|salon/.test(s)) return "salon";
  return "retail";
}

const BUSINESS_CONTENT_KEYS = ["bizName", "bizOwner", "bizHead", "bizDesc", "bizBadge", "bizPrice", "bizValid", "bizPhone", "bizAddress"];

export function buildBusinessPosterLayers(project) {
  const rawForm = project.content.form || {}, state = project.content.state || {}, biz = state.biz || {};
  // A brand-new poster has empty fields. Show a sample in the preview only; the saved
  // form values stay empty and any typed text or saved design is never overwritten.
  const hasContent = BUSINESS_CONTENT_KEYS.some((key) => value(rawForm[key]));
  const f = hasContent ? rawForm : { ...rawForm, ...BIZ_SAMPLE };
  const selected = String(biz.posterTemplate || "retail-premium");
  const requested = selected.split("-")[0];
  const category = ["retail", "food", "salon"].includes(requested) ? requested : categoryFor(biz.type);
  const style = selected.endsWith("-local") ? "local" : "premium";
  const key = category + "-" + style, p = PALETTES[key] || PALETTES["retail-premium"];
  const { width: w, height: h } = project.document.size;
  const story = h > 1400;

  const margin = Math.round(w * 0.062), cw = w - margin * 2;
  const top = Math.round(h * 0.045);
  const hasContact = [f.bizPhone, f.bizOwner, f.bizAddress].some((v) => value(v));
  const onlyName = !hasContact && !["bizHead", "bizDesc", "bizBadge", "bizPrice", "bizValid"].some((field) => value(f[field]));
  // With no offer rows the poster is a signboard: the name band fills the poster so the
  // canvas never shows a large empty area.
  const headerH = onlyName ? Math.round(h - top - Math.round(h * 0.045)) : Math.round(h * (story ? 0.16 : 0.172));
  const hasLogo = !!project.content.assetIds?.logo;
  const hasPhoto = !!project.content.assetIds?.biz;
  const logoSize = Math.round(headerH * 0.62);

  const layers = [
    { ...rect("business-background", 0, 0, w, h, p.bg, 0, 0), posterPalette: key },
    { ...rect("business-header-panel", margin, top, cw, headerH, p.paper, 2), posterPalette: key },
    { ...image(project, "logo", "photo-logo", margin + Math.round(cw * 0.035), top + Math.round((headerH - logoSize) / 2), logoSize, logoSize, 8), posterPalette: key }
  ];
  const nameX = margin + (hasLogo ? Math.round(cw * 0.035) + logoSize + Math.round(cw * 0.035) : Math.round(cw * 0.04));
  const nameW = cw - (nameX - margin) - Math.round(cw * 0.04);
  const nameH = Math.round(headerH * (onlyName ? 0.7 : 0.62));
  layers.push({
    ...txt("business-name", "दुकान / व्यवसायाचे नाव", f.bizName, nameX, top + Math.round((headerH - nameH) / 2), nameW, nameH,
      { fill: readableOn(p.paper, { light: p.paper, dark: p.ink }), size: Math.round(w * (onlyName ? 0.085 : 0.062)), min: 18, weight: 900, line: 1.16, z: 10 }),
    posterPalette: key
  });

  // Content rows flow between the header and the contact band; empty fields leave no row.
  const footerH = Math.round(h * (story ? 0.135 : 0.142));
  const footerY = h - footerH;
  const contentTop = top + headerH + Math.round(h * 0.028);
  const contentBottom = footerY - Math.round(h * 0.022);
  // The offer badge sits on the photo corner when a photo exists, so the photo can stay
  // the dominant element instead of a separate badge row eating its height.
  const badgeOverlay = hasPhoto && !!value(f.bizBadge);
  const rows = [];
  if (hasPhoto) rows.push({ id: "photo", height: 0, grow: 6 });
  rows.push({ id: "headline", height: Math.round(h * 0.092), grow: 3 });
  if (!badgeOverlay) rows.push({ id: "badge", height: Math.round(h * 0.058), grow: 0 });
  rows.push({ id: "description", height: Math.round(h * 0.08), grow: 2 });
  rows.push({ id: "price", height: Math.round(h * 0.056), grow: 0 });
  rows.push({ id: "validity", height: Math.round(h * 0.038), grow: 0 });

  const present = rows.filter((row) => (row.id === "photo" ? hasPhoto : row.id === "headline" ? value(f.bizHead) : row.id === "badge" ? value(f.bizBadge) : row.id === "description" ? value(f.bizDesc) : row.id === "price" ? value(f.bizPrice) : value(f.bizValid)));
  const available = contentBottom - contentTop;
  const solidRows = present.filter((row) => row.id !== "photo");
  const fixedHeight = solidRows.reduce((sum, row) => sum + row.height, 0);
  const minGap = Math.round(h * 0.016);
  const photoRow = present.find((row) => row.id === "photo");
  // Devanagari matras sit above the text box, so leave extra air under the photo.
  if (photoRow) photoRow.height = Math.max(Math.round(h * 0.22), available - fixedHeight - minGap * (present.length + 1) - Math.round(h * 0.018));
  const totalWithMinGap = fixedHeight + minGap * (present.length + 1) + (photoRow ? photoRow.height : 0);
  let gap = minGap;
  let leftover = available - totalWithMinGap;
  if (leftover > 0) {
    gap = Math.min(minGap + Math.floor(leftover / (present.length + 1)), Math.round(h * 0.03));
    leftover = available - fixedHeight - gap * (present.length + 1) - (photoRow ? photoRow.height : 0);
    const growWeight = present.reduce((sum, row) => sum + row.grow, 0);
    if (leftover > 0 && growWeight) for (const row of present) row.height += Math.round(leftover * (row.grow / growWeight));
  }

  let y = contentTop + gap;
  for (const row of present) {
    if (row.id === "photo") {
      layers.push({ ...image(project, "biz", "photo-biz", margin, y, cw, row.height, 4), posterPalette: key });
      if (badgeOverlay) {
        const bw = Math.min(Math.round(cw * 0.46), Math.round((value(f.bizBadge).length + 6) * w * 0.024));
        const bh = Math.round(h * 0.07);
        layers.push({ ...rect("business-badge-panel", margin + cw - bw - 16, y + 16, bw, bh, p.accent, 6), posterPalette: key });
        layers.push({
          ...txt("business-badge", "ऑफर बॅज", f.bizBadge, margin + cw - bw - 16, y + 16, bw, bh,
            { fill: readableOn(p.accent, { light: p.paper, dark: p.ink }), size: Math.round(w * 0.038), min: 16, weight: 900, line: 1.1, z: 11 }),
          posterPalette: key
        });
      }
    } else if (row.id === "headline") {
      const size = Math.max(Math.round(w * 0.045), Math.min(Math.round(row.height * 0.6), Math.round(w * 0.105)));
      layers.push({ ...txt("business-headline", "मुख्य हेडलाइन", f.bizHead, margin, y, cw, row.height, { fill: readableOn(p.bg, { light: p.accent, dark: p.ink }), size, min: 20, weight: 900, line: 1.12, z: 10 }), posterPalette: key });
    } else if (row.id === "badge") {
      layers.push({ ...rect("business-badge-panel", margin, y, cw, row.height, p.accent, 6), posterPalette: key });
      layers.push({
        ...txt("business-badge", "ऑफर बॅज", f.bizBadge, margin + 18, y, cw - 36, row.height,
          { fill: readableOn(p.accent, { light: p.paper, dark: p.ink }), size: Math.round(w * 0.046), min: 18, weight: 900, line: 1.1, z: 11 }),
        posterPalette: key
      });
    } else if (row.id === "description") {
      const size = Math.max(Math.round(w * 0.026), Math.min(Math.round(row.height * 0.26), Math.round(w * 0.036)));
      layers.push({ ...txt("business-description", "वर्णन / वस्तूंची यादी", f.bizDesc, margin + 10, y, cw - 20, row.height, { fill: readableOn(p.bg, { light: p.paper, dark: p.ink }), size, min: 14, weight: 600, line: 1.34, z: 10 }), posterPalette: key });
    } else if (row.id === "price") {
      layers.push({ ...txt("business-price", "किंमत", f.bizPrice, margin, y, cw, row.height, { fill: readableOn(p.bg, { light: p.accent, dark: p.ink }), size: Math.round(w * 0.048), min: 18, weight: 900, line: 1.1, z: 10 }), posterPalette: key });
    } else if (row.id === "validity") {
      layers.push({ ...txt("business-validity", "वैधता", f.bizValid, margin, y, cw, row.height, { fill: readableOn(p.bg, { light: p.paper, dark: p.ink }), size: Math.round(w * 0.024), min: 14, weight: 600, line: 1.15, z: 10 }), posterPalette: key });
    }
    y += row.height + gap;
  }

  // Contact band: only when at least one contact field exists. The bottom strip stays
  // clear of the renderer watermark.
  if (hasContact) {
    layers.push({ ...rect("business-contact-strip", margin, footerY, cw, footerH, p.accent, 18), posterPalette: key });
    const ink = readableOn(p.accent, { light: p.paper, dark: p.ink });
    // Keep the bottom 62px of the band free so the renderer watermark never sits on the address.
    const usable = footerH - 62;
    const phoneH = Math.round(usable * 0.42), ownerH = Math.round(usable * 0.28), addressH = usable - phoneH - ownerH;
    const innerX = margin + 24, innerW = cw - 48;
    layers.push({ ...txt("business-phone", "फोन / WhatsApp", f.bizPhone, innerX, footerY + 10, innerW, phoneH, { fill: ink, size: Math.round(w * 0.038), min: 16, weight: 900, line: 1.1, z: 21 }), posterPalette: key });
    layers.push({ ...txt("business-owner", "मालकाचे नाव", f.bizOwner, innerX, footerY + 10 + phoneH, innerW, ownerH, { fill: ink, size: Math.round(w * 0.023), min: 14, weight: 650, line: 1.15, z: 21 }), posterPalette: key });
    layers.push({ ...txt("business-address", "पत्ता", f.bizAddress, innerX, footerY + 10 + phoneH + ownerH, innerW, addressH, { fill: ink, size: Math.round(w * 0.021), min: 13, weight: 600, line: 1.15, z: 21 }), posterPalette: key });
  }
  return layers;
}
