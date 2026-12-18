export function graphemes(value, locale = "mr") {
  const text = String(value ?? "");
  if (globalThis.Intl?.Segmenter) return [...new Intl.Segmenter(locale, { granularity: "grapheme" }).segment(text)].map((item) => item.segment);
  return Array.from(text);
}

function splitLongToken(ctx, token, maxWidth) {
  const parts = graphemes(token); const lines = []; let current = "";
  for (const part of parts) {
    const candidate = current + part;
    if (current && ctx.measureText(candidate).width > maxWidth) { lines.push(current); current = part; }
    else current = candidate;
  }
  if (current) lines.push(current);
  return lines;
}

export function wrapText(ctx, text, maxWidth, font) {
  ctx.save(); if (font) ctx.font = font;
  const output = [];
  for (const paragraph of String(text ?? "").replace(/\r/g, "").split("\n")) {
    const words = paragraph.split(/\s+/u).filter(Boolean);
    if (!words.length) { output.push(""); continue; }
    let line = "";
    for (const word of words) {
      if (ctx.measureText(word).width > maxWidth) {
        if (line) { output.push(line); line = ""; }
        const pieces = splitLongToken(ctx, word, maxWidth);
        output.push(...pieces.slice(0, -1)); line = pieces.at(-1) || "";
      } else {
        const candidate = line ? `${line} ${word}` : word;
        if (line && ctx.measureText(candidate).width > maxWidth) { output.push(line); line = word; }
        else line = candidate;
      }
    }
    output.push(line);
  }
  ctx.restore();
  return output;
}

export function layoutText(ctx, layer, { minFontSize = 16, maxFontSize = layer.fontSize || 48 } = {}) {
  const base = Number(layer.fontSize) || 48;
  const maxWidth = Math.max(8, Number(layer.width) || 8);
  const maxHeight = Math.max(1, Number(layer.height) || 1);
  let fontSize = Math.min(maxFontSize, base);
  const family = layer.fontFamily || '"Noto Sans Devanagari", sans-serif';
  const weight = layer.fontWeight || 700;
  const factor = Number(layer.lineHeight) || 1.25;
  let lines = [];
  const measure = (size) => {
    const font = `${weight} ${size}px ${family}`;
    ctx.save(); ctx.font = font; lines = wrapText(ctx, layer.text || "", maxWidth, font); ctx.restore();
    return lines.length * size * factor;
  };
  let required = measure(fontSize);
  if (layer.autoFit !== false) {
    while (required > maxHeight && fontSize > minFontSize) { fontSize = Math.max(minFontSize, fontSize - 1); required = measure(fontSize); }
  }
  // Measure with the final layout font; wrapText restores the caller canvas state.
  const previousFont = ctx.font;
  ctx.font = `${weight} ${fontSize}px ${family}`;
  const widestLine = lines.reduce((max, line) => Math.max(max, ctx.measureText(line).width), 0);
  ctx.font = previousFont;
  const overflowWidth = widestLine > maxWidth + 1;
  const overflowHeight = required > maxHeight + 1;
  const overflow = overflowHeight || overflowWidth;
  return { lines, fontSize, lineHeight: fontSize * factor, requiredHeight: required, widestLine, overflowWidth, overflowHeight, overflow, font: `${weight} ${fontSize}px ${family}` };
}

export function measureTextHeight(ctx, text, width, font, lineHeight = 1.25) {
  const size = Number.parseFloat(font.match(/[\d.]+px/)?.[0] || "40");
  return wrapText(ctx, text, width, font).length * size * lineHeight;
}
