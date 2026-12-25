#!/usr/bin/env node
/**
 * Generate the offline campaign QR SVGs with the local MIT QR library that
 * already produces the payment QR codes. No external service, no paid API.
 *
 * Usage: node tools/make-campaign-qr.mjs [--out dir]
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import qrcode from "../worker/src/qrcode.mjs";
import { CAMPAIGN_NAMES } from "../js/core/campaigns.mjs";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const ORIGIN = "https://marathi-design-studio-full.pages.dev";

export const CAMPAIGNS = [
  { id: "QR-SHOP", path: "/guides/kirana-offer-poster", campaign: "shop_counter", alt: "किराणा दुकान पोस्टर मार्गदर्शन" },
  { id: "QR-SALON", path: "/guides/salon-beauty-poster", campaign: "salon_counter", alt: "सलून पोस्टर मार्गदर्शन" },
  { id: "QR-TIFFIN", path: "/guides/hotel-tiffin-poster", campaign: "tiffin_box", alt: "हॉटेल व टिफिन पोस्टर मार्गदर्शन" },
  { id: "QR-WEDDING", path: "/guides/invitation-card", campaign: "wedding_service", alt: "मराठी आमंत्रण पत्रिका मार्गदर्शन" },
  { id: "QR-BIODATA", path: "/guides/marathi-wedding-biodata", campaign: "biodata_desk", alt: "मराठी लग्न बायोडाटा मार्गदर्शन" },
  { id: "QR-GENERAL", path: "/", campaign: "general", alt: "मराठी डिझाईन स्टुडिओ" },
];

for (const campaign of CAMPAIGNS) {
  if (!CAMPAIGN_NAMES.includes(campaign.campaign)) {
    throw new Error(`Campaign ${campaign.campaign} is not in js/core/campaigns.mjs`);
  }
}

export function campaignUrl(campaign) {
  return `${ORIGIN}${campaign.path}?utm_source=qr&utm_medium=qr&utm_campaign=${campaign.campaign}`;
}

function xmlAttribute(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function campaignQrSvg(url, label) {
  if (!url || url.length > 1024) throw new Error("QR payload must contain 1-1024 characters.");
  const code = qrcode(0, "M");
  code.addData(url, "Byte");
  code.make();
  const svg = code.createSvgTag({ cellSize: 4, margin: 16, scalable: true });
  return svg.replace(
    "<svg ",
    `<svg role="img" aria-label="${xmlAttribute(label)}" data-campaign-url="${xmlAttribute(url)}" `,
  );
}

function main() {
  const argIndex = process.argv.indexOf("--out");
  const outDir = argIndex > -1 ? resolve(process.argv[argIndex + 1]) : join(ROOT, "docs/growth/qr");
  mkdirSync(outDir, { recursive: true });
  for (const campaign of CAMPAIGNS) {
    const url = campaignUrl(campaign);
    const file = join(outDir, `${campaign.id}.svg`);
    writeFileSync(file, campaignQrSvg(url, campaign.alt), "utf8");
    console.log(`${campaign.id}\t${url}\t${file}`);
  }
}

if (process.argv[1] && process.argv[1].endsWith("make-campaign-qr.mjs")) main();
