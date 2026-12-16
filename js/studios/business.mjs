import { CANVAS_PRESETS, createEllipseLayer, createProject, createRectLayer, createTextLayer } from "../core/project-model.mjs";

export function mapBusinessFormToTemplateData(form = {}) {
  return {
    name: form.bizName ?? "",
    title: form.bizHead ?? "",
    offer: form.bizBadge ?? "",
    offerNote: form.bizPrice ?? "",
    details: form.bizDesc ?? "",
    validity: form.bizValid ?? "",
    phone: form.bizPhone ?? "",
    address: form.bizAddress ?? ""
  };
}

export const businessStudio = {
  id: "business",
  name: "बिझनेस बॅनर",
  englishName: "Business Studio",
  createInitialProject() {
    return createProject({
      studioId: "business",
      title: "बिझनेस बॅनर",
      size: CANVAS_PRESETS.square,
      background: "#0f172a",
      layers: [
        createRectLayer({
          id: "business-offer-card",
          name: "Offer Card",
          x: 95,
          y: 130,
          width: 890,
          height: 820,
          zIndex: 1,
          fill: "#ffffff",
          radius: 48
        }),
        createEllipseLayer({
          id: "business-price-badge",
          name: "Price Badge",
          x: 680,
          y: 190,
          width: 230,
          height: 230,
          zIndex: 2,
          fill: "#f97316"
        }),
        createTextLayer({
          id: "business-shop-name",
          name: "Shop Name",
          text: "महालक्ष्मी इलेक्ट्रॉनिक्स",
          x: 145,
          y: 210,
          width: 560,
          height: 90,
          zIndex: 3,
          fill: "#0f172a",
          fontSize: 50,
          fontWeight: 900,
          align: "left"
        }),
        createTextLayer({
          id: "business-offer",
          name: "Main Offer",
          text: "दिवाळी स्पेशल\n३०% सूट",
          x: 145,
          y: 395,
          width: 790,
          height: 190,
          zIndex: 4,
          fill: "#9f1239",
          fontSize: 82,
          fontWeight: 950,
          align: "center",
          lineHeight: 1.08
        }),
        createTextLayer({
          id: "business-badge-text",
          name: "Badge Text",
          text: "आजच",
          x: 700,
          y: 268,
          width: 190,
          height: 76,
          zIndex: 5,
          fill: "#ffffff",
          fontSize: 48,
          fontWeight: 950,
          align: "center"
        }),
        createTextLayer({
          id: "business-contact",
          name: "Contact Line",
          text: "Call / WhatsApp: 98765 43210",
          x: 170,
          y: 770,
          width: 740,
          height: 60,
          zIndex: 6,
          fill: "#334155",
          fontSize: 34,
          fontWeight: 800,
          align: "center"
        })
      ]
    });
  }
};