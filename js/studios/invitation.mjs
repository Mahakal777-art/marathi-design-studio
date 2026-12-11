import { CANVAS_PRESETS, createEllipseLayer, createProject, createRectLayer, createTextLayer } from "../core/project-model.mjs";

export const invitationStudio = {
  id: "invitation",
  name: "आमंत्रण पत्रिका",
  englishName: "Invitation Studio",
  createInitialProject() {
    return createProject({
      studioId: "invitation",
      title: "आमंत्रण पत्रिका",
      size: CANVAS_PRESETS.portrait,
      background: "#fff1f2",
      layers: [
        createRectLayer({
          id: "invitation-panel",
          name: "Invitation Panel",
          x: 95,
          y: 105,
          width: 890,
          height: 1140,
          zIndex: 1,
          fill: "#ffffff",
          stroke: "#be123c",
          strokeWidth: 7,
          radius: 60
        }),
        createEllipseLayer({
          id: "invitation-flower-left",
          name: "Left Decoration",
          x: 95,
          y: 95,
          width: 180,
          height: 180,
          zIndex: 2,
          fill: "#fecdd3"
        }),
        createEllipseLayer({
          id: "invitation-flower-right",
          name: "Right Decoration",
          x: 805,
          y: 1075,
          width: 180,
          height: 180,
          zIndex: 2,
          fill: "#fda4af"
        }),
        createTextLayer({
          id: "invitation-title",
          name: "Invitation Title",
          text: "सप्रेम आमंत्रण",
          x: 155,
          y: 230,
          width: 770,
          height: 100,
          zIndex: 3,
          fill: "#9f1239",
          fontSize: 70,
          fontWeight: 900,
          align: "center"
        }),
        createTextLayer({
          id: "invitation-names",
          name: "Names",
          text: "स्वरा  ♥  आदित्य",
          x: 140,
          y: 465,
          width: 800,
          height: 105,
          zIndex: 4,
          fill: "#1f1720",
          fontSize: 76,
          fontWeight: 900,
          align: "center"
        }),
        createTextLayer({
          id: "invitation-details",
          name: "Event Details",
          text: "रविवार, २१ जानेवारी २०२७\nसायं. ७:३० वा.\nश्री मंगल कार्यालय, कोल्हापूर",
          x: 170,
          y: 720,
          width: 740,
          height: 230,
          zIndex: 5,
          fill: "#6b2137",
          fontSize: 40,
          fontWeight: 700,
          align: "center",
          lineHeight: 1.42
        })
      ]
    });
  }
};