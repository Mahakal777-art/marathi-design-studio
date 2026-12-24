// Keeps the first campaign touch when the visitor lands on a guide or landing page.
// The value stays in sessionStorage, so the studio opened in the same tab can use it.
import { captureAttribution } from "./core/attribution.mjs";

captureAttribution();
