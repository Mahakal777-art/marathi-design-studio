import { createId, createTextLayer, getLayers } from "./project-model.mjs";
import { updateBoundContent } from "./studio-content.mjs";

export class EditorController {
  constructor({ project, renderer, history, onChange = () => {}, onSelection = () => {}, onReplace = () => {} }) {
    this.project = project; this.renderer = renderer; this.history = history; this.onChange = onChange; this.onSelection = onSelection; this.onReplace = onReplace;
  }
  setProject(project) { this.project = project; this.renderer.setProject(project); this.history.clear(); this.refresh(); }
  selected() { return this.renderer.getSelectedLayer(); }
  select(id) { this.renderer.selectLayer(id); this.onSelection(this.selected()); }
  snapshot() { this.history.begin(this.project); }
  commit() { this.history.commit(this.project); this.onChange(this.project); this.refresh(); }
  updateLayer(id, patch, { syncContent = true } = {}) {
    const layer = getLayers(this.project).find((item) => item.id === id); if (!layer || (layer.locked && !Object.keys(patch).every((key) => key === "name"))) return false;
    this.snapshot(); Object.assign(layer, patch);
    if (["x", "y", "width", "height"].some((key) => key in patch)) layer.userMoved = true;
    if (syncContent && typeof patch.text === "string") updateBoundContent(this.project, layer);
    this.commit(); return true;
  }
  addText() {
    this.snapshot();
    const layer = createTextLayer({ name: "नवीन मजकूर", text: "नवीन मजकूर", x: 180, y: 180, width: 520, height: 120,
      zIndex: Math.max(0,...getLayers(this.project).map((item)=>item.zIndex||0))+1, fill: this.project.studioId === "biodata" ? "#2a1a0e" : (this.project.design.color || "#ffffff"),
      fontFamily: this.project.design.font || '"Noto Sans Devanagari", sans-serif', fontSize: 52, align: "center" });
    layer.templateLayer = false; this.project.document.layers.push(layer); this.renderer.selectLayer(layer.id); this.commit(); return layer;
  }
  deleteSelected() {
    const selected = this.selected(); if (!selected || selected.locked) return false;
    this.snapshot(); this.project.document.layers = getLayers(this.project).filter((layer)=>layer.id!==selected.id);
    this.renderer.selectLayer(null); this.commit(); return true;
  }
  setVisible(id, visible) {
    const layer = getLayers(this.project).find((item) => item.id === id);
    if (!layer) return false;
    this.snapshot(); layer.visible = !!visible; layer.userHidden = !visible; this.commit(); return true;
  }
  setLocked(id, locked) {
    const layer = getLayers(this.project).find((item)=>item.id===id); if(!layer)return false;
    this.snapshot(); layer.locked=!!locked; this.commit(); return true;
  }
  moveZ(id, direction) {
    const layers=getLayers(this.project),layer=layers.find((item)=>item.id===id);if(!layer||layer.locked)return false;
    this.snapshot(); const max=Math.max(...layers.map((item)=>item.zIndex||0)),min=Math.min(...layers.map((item)=>item.zIndex||0));
    layer.zIndex=direction>0?max+1:min-1;this.commit();return true;
  }
  undo() { const project=this.history.undo(this.project);if(!project)return false;this.project=project;this.onReplace(project);this.renderer.setProject(project);this.onChange(project);this.refresh();return true; }
  redo() { const project=this.history.redo(this.project);if(!project)return false;this.project=project;this.onReplace(project);this.renderer.setProject(project);this.onChange(project);this.refresh();return true; }
  refresh(){this.onSelection(this.selected());}
}
