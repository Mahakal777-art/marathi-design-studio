import { deepClone } from "./project-model.mjs";

export class ProjectHistory {
  constructor(limit = 80) { this.limit = limit; this.past = []; this.future = []; this.pending = null; }
  begin(project) { if (!this.pending) this.pending = deepClone(project); }
  commit(project) {
    if (!this.pending) return false;
    if (JSON.stringify(this.pending) !== JSON.stringify(project)) {
      this.past.push(this.pending);
      if (this.past.length > this.limit) this.past.shift();
      this.future.length = 0;
    }
    this.pending = null;
    return true;
  }
  snapshot(project) { this.begin(project); this.commit(project); }
  undo(project) {
    this.commit(project);
    if (!this.past.length) return null;
    const previous = this.past.pop(); this.future.push(deepClone(project)); return deepClone(previous);
  }
  redo(project) {
    this.commit(project);
    if (!this.future.length) return null;
    const next = this.future.pop(); this.past.push(deepClone(project)); return deepClone(next);
  }
  clear() { this.past.length = 0; this.future.length = 0; this.pending = null; }
  get canUndo() { return this.past.length > 0 || !!this.pending; }
  get canRedo() { return this.future.length > 0; }
}
