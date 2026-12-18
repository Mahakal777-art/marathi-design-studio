import { CANVAS_PRESETS, createEllipseLayer, createProject, createRectLayer, createTextLayer } from "../core/project-model.mjs";

export const quoteStudio = {
  id: "quote",
  name: "सुविचार कार्ड",
  englishName: "Quote Studio",
  createInitialProject() {
    return createProject({
      studioId: "quote",
      title: "सुविचार कार्ड",
      size: CANVAS_PRESETS.square,
      background: "#fff7ed",
      layers: [
        createRectLayer({
          id: "quote-card-bg",
          name: "Warm Card Background",
          x: 90,
          y: 90,
          width: 900,
          height: 900,
          zIndex: 1,
          fill: "#ffffff",
          stroke: "#fed7aa",
          strokeWidth: 8,
          radius: 56
        }),
        createEllipseLayer({
          id: "quote-sun",
          name: "Decorative Circle",
          x: 735,
          y: 95,
          width: 210,
          height: 210,
          zIndex: 2,
          fill: "#fb7185"
        }),
        createTextLayer({
          id: "quote-heading",
          name: "Heading Text",
          text: "आजचा सुविचार",
          x: 160,
          y: 190,
          width: 760,
          height: 95,
          zIndex: 3,
          fill: "#9f1239",
          fontSize: 58,
          fontWeight: 900,
          align: "center"
        }),
        createTextLayer({
          id: "quote-main",
          name: "Main Quote Text",
          text: "चांगले विचार\nचांगले आयुष्य घडवतात.",
          x: 165,
          y: 390,
          width: 750,
          height: 210,
          zIndex: 4,
          fill: "#1f1720",
          fontSize: 70,
          fontWeight: 850,
          align: "center",
          lineHeight: 1.22
        }),
        createTextLayer({
          id: "quote-footer",
          name: "Footer Text",
          text: "Marathi Design Studio",
          x: 230,
          y: 815,
          width: 620,
          height: 62,
          zIndex: 5,
          fill: "#7c2d12",
          fontSize: 32,
          fontWeight: 700,
          align: "center"
        })
      ]
    });
  }
};