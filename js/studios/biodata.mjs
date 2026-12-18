import { CANVAS_PRESETS, createProject, createRectLayer, createTextLayer } from "../core/project-model.mjs";

export const biodataStudio = {
  id: "biodata",
  name: "लग्न बायोडाटा",
  englishName: "Biodata Studio",
  createInitialProject() {
    return createProject({
      studioId: "biodata",
      title: "लग्न बायोडाटा",
      size: CANVAS_PRESETS.a4,
      background: "#fffaf0",
      layers: [
        createRectLayer({
          id: "biodata-border",
          name: "A4 Border",
          x: 70,
          y: 70,
          width: 1100,
          height: 1614,
          zIndex: 1,
          fill: "#ffffff",
          stroke: "#b45309",
          strokeWidth: 6,
          radius: 28
        }),
        createRectLayer({
          id: "biodata-photo-box",
          name: "Photo Box",
          x: 785,
          y: 210,
          width: 250,
          height: 320,
          zIndex: 2,
          fill: "#fef3c7",
          stroke: "#92400e",
          strokeWidth: 4,
          radius: 22
        }),
        createTextLayer({
          id: "biodata-title",
          name: "Title",
          text: "लग्न बायोडाटा",
          x: 180,
          y: 125,
          width: 880,
          height: 90,
          zIndex: 3,
          fill: "#92400e",
          fontSize: 62,
          fontWeight: 900,
          align: "center"
        }),
        createTextLayer({
          id: "biodata-name",
          name: "Name",
          text: "नाव: अमोल पाटील",
          x: 155,
          y: 275,
          width: 560,
          height: 68,
          zIndex: 4,
          fill: "#1f2937",
          fontSize: 42,
          fontWeight: 800,
          align: "left"
        }),
        createTextLayer({
          id: "biodata-details",
          name: "Basic Details",
          text: "जन्मतारीख: १२ मे १९९८\nशिक्षण: B.E. Computer\nनोकरी: Software Engineer\nउंची: ५ फूट ९ इंच\nगाव: पुणे",
          x: 155,
          y: 410,
          width: 720,
          height: 430,
          zIndex: 5,
          fill: "#374151",
          fontSize: 36,
          fontWeight: 650,
          align: "left",
          lineHeight: 1.45
        })
      ]
    });
  }
};