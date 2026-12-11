import { quoteStudio } from "./quote.mjs";
import { biodataStudio } from "./biodata.mjs";
import { invitationStudio } from "./invitation.mjs";
import { businessStudio } from "./business.mjs";

export const STUDIO_REGISTRY = Object.freeze({
  quote: quoteStudio,
  biodata: biodataStudio,
  invitation: invitationStudio,
  business: businessStudio
});

export function listStudios() {
  return Object.values(STUDIO_REGISTRY);
}

export function getStudio(studioId) {
  const studio = STUDIO_REGISTRY[studioId];

  if (!studio) {
    throw new Error(`Unknown studio: ${studioId}`);
  }

  return studio;
}

export function createProjectForStudio(studioId) {
  return getStudio(studioId).createInitialProject();
}