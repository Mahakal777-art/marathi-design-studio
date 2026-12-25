// Campaign names that offline QR material and ads are allowed to use.
// The Worker keeps the same list in SITE_CAMPAIGNS; a unit test compares them.
export const CAMPAIGN_NAMES = [
  "shop_counter",
  "salon_counter",
  "tiffin_box",
  "wedding_service",
  "biodata_desk",
  "general",
];

const CAMPAIGN_SET = new Set(CAMPAIGN_NAMES);

export function isKnownCampaign(value) {
  return CAMPAIGN_SET.has(String(value || ""));
}
