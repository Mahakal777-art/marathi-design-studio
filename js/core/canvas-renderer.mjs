import { drawThemeBackground } from "./theme-renderer.mjs";
import { getLayers, getProjectSize } from "./project-model.mjs";
import { findTopLayerAtPoint, getLayerBounds, hitResizeHandle, sortLayersByZIndex } from "./geometry.mjs";
import { layoutText } from "./text-layout.mjs";

const HANDLE_SIZE = 14;

export class CanvasRenderer {
  constructor({ canvas, project, assetCache, onSelectionChange = () => {}, onEditStart = () => {}, onEditEnd = () => {}, onProjectChange = () => {}, onOverflow = () => {} }) {
    if (!(canvas instanceof HTMLCanvasElement)) throw new TypeError("CanvasRenderer requires a canvas element.");
    this.canvas = canvas; this.ctx = canvas.getContext("2d");
    if (!this.ctx) throw new Error("Canvas 2D context is unavailable.");
    this.project = project; this.assetCache = assetCache;
    this.onSelectionChange = onSelectionChange; this.onEditStart = onEditStart; this.onEditEnd = onEditEnd;
    this.onProjectChange = onProjectChange; this.onOverflow = onOverflow;
    this.selectedLayerId = null; this.page = 0; this.dpr = Math.max(1, Math.min(globalThis.devicePixelRatio || 1, 2));
    this.isRenderQueued = false; this.gesture = null; this.cropMode = false; this.assetImages = new Map(); this.overflowLayers = [];
    this.handlePointerDown = this.handlePointerDown.bind(this); this.handlePointerMove = this.handlePointerMove.bind(this);
    this.handlePointerUp = this.handlePointerUp.bind(this); this.handleDoubleClick = this.handleDoubleClick.bind(this);
    this.handleWheel = this.handleWheel.bind(this); this.wheelCommitTimer = null; this.wheelEditOpen = false;
    canvas.addEventListener("pointerdown", this.handlePointerDown);
    canvas.addEventListener("pointermove", this.handlePointerMove);
    canvas.addEventListener("pointerup", this.handlePointerUp);
    canvas.addEventListener("pointercancel", this.handlePointerUp);
    canvas.addEventListener("dblclick", this.handleDoubleClick);
    canvas.addEventListener("wheel", this.handleWheel, { passive: false });
    this.syncCanvasSize(); this.loadProjectAssets(); this.requestRender();
  }
  destroy() {
    this.canvas.removeEventListener("pointerdown", this.handlePointerDown);
    this.canvas.removeEventListener("pointermove", this.handlePointerMove);
    this.canvas.removeEventListener("pointerup", this.handlePointerUp);
    this.canvas.removeEventListener("pointercancel", this.handlePointerUp);
    this.canvas.removeEventListener("dblclick", this.handleDoubleClick);
    this.canvas.removeEventListener("wheel", this.handleWheel);
    clearTimeout(this.wheelCommitTimer);
    if (this.wheelEditOpen) this.onEditEnd(this.project);
  }
  setProject(project) {
    this.project = project; this.selectedLayerId = null; this.gesture = null; this.page = 0;
    this.syncCanvasSize(); this.loadProjectAssets(); this.requestRender(); this.onSelectionChange(null);
  }
  getPageCount() {
    if (this.project?.studioId !== "biodata") return 1;
    const count = Number(this.project?.content?.state?.bd?.pageCount);
    return Number.isFinite(count) && count > 1 ? Math.min(20, Math.floor(count)) : 1;
  }
  isLayerOnPage(layer) { return this.project?.studioId !== "biodata" || (Number(layer.page) || 0) === this.page; }
  setPage(page) {
    const next = Math.max(0, Math.min(this.getPageCount() - 1, Math.floor(Number(page) || 0)));
    if (next === this.page) return; this.page = next; this.selectedLayerId = null; this.requestRender(); this.onSelectionChange(null);
  }
  getSelectedLayer() { return getLayers(this.project).find((layer) => layer.id === this.selectedLayerId) || null; }
  selectLayer(layerId) {
    const layer = getLayers(this.project).find((item) => item.id === layerId) || null;
    if (layer && this.project?.studioId === "biodata") this.page = Math.max(0, Math.min(this.getPageCount() - 1, Number(layer.page) || 0));
    this.selectedLayerId = layer ? layer.id : null; this.requestRender(); this.onSelectionChange(layer);
  }
  setCropMode(enabled) { this.cropMode = !!enabled; this.canvas.classList.toggle("crop-mode", this.cropMode); }
  syncCanvasSize() {
    const size = getProjectSize(this.project);
    this.canvas.width = Math.round(size.width * this.dpr); this.canvas.height = Math.round(size.height * this.dpr);
    this.canvas.style.aspectRatio = `${size.width} / ${size.height}`;
  }
  async loadProjectAssets() {
    if (!this.assetCache) return;
    const ids = new Set([this.project.content?.assetIds?.bg, ...getLayers(this.project).filter((layer) => layer.type === "image").map((layer) => layer.assetId)].filter(Boolean));
    for (const id of ids) {
      try { const image = await this.assetCache.getImage(id); if (image) this.assetImages.set(id, image); }
      catch (error) { console.warn("Image asset failed to load", id, error); }
    }
    this.requestRender();
  }
  requestRender() {
    if (this.isRenderQueued) return;
    this.isRenderQueued = true;
    requestAnimationFrame(() => { this.isRenderQueued = false; this.render(); });
  }
  render() {
    const size = getProjectSize(this.project), ctx = this.ctx;
    this.overflowLayers = [];
    ctx.save(); ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.clearRect(0, 0, size.width, size.height);
    const bgImage = this.assetImages.get(this.project.content?.assetIds?.bg) || null;
    const theme = drawThemeBackground(ctx, this.project, { bg: bgImage });
    for (const layer of sortLayersByZIndex(getLayers(this.project))) if (layer.visible !== false && this.isLayerOnPage(layer)) this.drawLayer(ctx, layer);
    this.drawStudioDecorations(ctx, theme, size);
    const selected = this.getSelectedLayer(); if (selected) this.drawSelection(ctx, selected);
    this.drawWatermark(ctx, theme, size);
    ctx.restore();
    this.onOverflow(this.overflowLayers);
  }
  drawStudioDecorations(ctx, theme, size) {
    const design = this.project.design || {};
    if (!design.stickers || design.theme === "photo") return;
    const { width, height } = size;
    const category = this.project.content?.state?.q?.cat || "";
    const studio = this.project.studioId;
    const swastik = (x, y, scale, color) => {
      ctx.save(); ctx.translate(x, y); ctx.strokeStyle = color; ctx.lineWidth = scale * .18; ctx.lineCap = "square";
      ctx.beginPath(); ctx.moveTo(-scale,0); ctx.lineTo(scale,0); ctx.moveTo(0,-scale); ctx.lineTo(0,scale);
      ctx.moveTo(-scale,0); ctx.lineTo(-scale,-scale); ctx.moveTo(0,-scale); ctx.lineTo(scale,-scale);
      ctx.moveTo(scale,0); ctx.lineTo(scale,scale); ctx.moveTo(0,scale); ctx.lineTo(-scale,scale); ctx.stroke(); ctx.restore();
    };
    const marigold = (x, y, radius) => {
      ctx.save();
      for (let i = 0; i < 14; i += 1) { const a = i / 14 * Math.PI * 2; ctx.fillStyle = i % 2 ? "#ff9f1a" : "#ffd23f"; ctx.beginPath(); ctx.ellipse(x + Math.cos(a) * radius * .55, y + Math.sin(a) * radius * .55, radius * .45, radius * .28, a, 0, Math.PI * 2); ctx.fill(); }
      ctx.fillStyle = "#e07b00"; ctx.beginPath(); ctx.arc(x,y,radius*.35,0,Math.PI*2); ctx.fill(); ctx.restore();
    };
    const diya = (x, y, scale = .7) => {
      ctx.save(); ctx.translate(x,y); ctx.scale(scale,scale); ctx.fillStyle="#8c3a1f"; ctx.beginPath(); ctx.moveTo(-30,0); ctx.quadraticCurveTo(0,26,30,0); ctx.lineTo(24,-6); ctx.quadraticCurveTo(0,4,-24,-6); ctx.closePath(); ctx.fill();
      ctx.fillStyle="#ff9f1a"; ctx.beginPath(); ctx.moveTo(0,-44); ctx.quadraticCurveTo(12,-22,0,-8); ctx.quadraticCurveTo(-12,-22,0,-44); ctx.fill(); ctx.restore();
    };
    if (studio === "quote") {
      if (!["bhakti", "warli"].includes(design.theme)) { diya(width/2-230, height > 1400 ? height*.23 : height*.32); diya(width/2+230, height > 1400 ? height*.23 : height*.32); }
      if (design.theme === "peshwai") { marigold(width/2-250,height*.78,20); marigold(width/2+250,height*.78,20); }
      if (category === "शिवजयंती") { ctx.save(); ctx.font="60px serif"; ctx.textAlign="center"; ctx.fillStyle=theme.accent; ctx.fillText("🚩",width/2,height > 1400 ? height*.11 : 92); ctx.restore(); }
      if (["दिवाळी","गणेशोत्सव","गुढीपाडवा"].includes(category) && design.theme !== "bhakti") { swastik(width/2-320,height > 1400 ? height*.1 : 110,22,theme.accent); swastik(width/2+320,height > 1400 ? height*.1 : 110,22,theme.accent); }
    } else if (studio === "biodata") {
      swastik(95,95,16,"#d7262a"); swastik(width-95,95,16,"#d7262a");
    } else if (studio === "invitation" && design.theme !== "bhakti") {
      marigold(140,height > 1400 ? height*.5 : height/2,18); marigold(width-140,height > 1400 ? height*.5 : height/2,18);
    } else if (studio === "business" && design.theme !== "bhakti" && !this.project.document?.layers?.some((layer) => layer.id === "business-header-panel")) {
      // Poster templates draw their own header band; the old marigold corners would sit on top of it.
      marigold(100,height > 1400 ? 130 : 70,18); marigold(width-100,height > 1400 ? 130 : 70,18);
    }
  }
  drawWatermark(ctx, theme, size) {
    if (!this.project.design?.watermark) return;
    const { width, height } = size;
    ctx.save(); ctx.font = '500 22px "Noto Sans Devanagari", sans-serif'; ctx.textAlign = "center";
    ctx.fillStyle = theme.text || "#fff"; ctx.globalAlpha = .5; ctx.fillText("मराठी डिझाईन स्टुडिओ", width/2, height-20); ctx.restore();
  }
  drawLayer(ctx, layer) {
    ctx.save(); ctx.globalAlpha = Number.isFinite(layer.opacity) ? layer.opacity : 1;
    const cx = layer.x + layer.width/2, cy = layer.y + layer.height/2;
    if (layer.rotation) { ctx.translate(cx,cy); ctx.rotate(layer.rotation*Math.PI/180); ctx.translate(-cx,-cy); }
    if (layer.type === "rect") this.drawRectLayer(ctx, layer);
    else if (layer.type === "ellipse") this.drawEllipseLayer(ctx, layer);
    else if (layer.type === "text") this.drawTextLayer(ctx, layer);
    else if (layer.type === "image") this.drawImageLayer(ctx, layer);
    else if (layer.type === "sticker") this.drawStickerLayer(ctx, layer);
    ctx.restore();
  }
  drawRectLayer(ctx, layer) {
    const radius = Math.max(0, Math.min(layer.radius || 0, layer.width/2, layer.height/2));
    this.roundRectPath(ctx, layer.x, layer.y, layer.width, layer.height, radius);
    if (layer.fill) { ctx.fillStyle = layer.fill; ctx.fill(); }
    if (layer.stroke && layer.strokeWidth > 0) { ctx.strokeStyle = layer.stroke; ctx.lineWidth = layer.strokeWidth; ctx.stroke(); }
  }
  drawEllipseLayer(ctx, layer) {
    ctx.beginPath(); ctx.ellipse(layer.x+layer.width/2,layer.y+layer.height/2,Math.abs(layer.width/2),Math.abs(layer.height/2),0,0,Math.PI*2);
    if (layer.fill) { ctx.fillStyle=layer.fill; ctx.fill(); }
    if (layer.stroke && layer.strokeWidth>0) { ctx.strokeStyle=layer.stroke;ctx.lineWidth=layer.strokeWidth;ctx.stroke(); }
  }
  drawTextLayer(ctx, layer) {
    const fontScale = Number(this.project.design?.fontScale) || 1;
    const scaledLayer = { ...layer, fontSize: (Number(layer.fontSize) || 48) * fontScale };
    const layout = layoutText(ctx, scaledLayer, { minFontSize: layer.minFontSize || 12 });
    const size = getProjectSize(this.project);
    const outsideCanvas = layer.x < 0 || layer.y < 0 || layer.x + layer.width > size.width || layer.y + layer.height > size.height;
    if (layout.overflow || outsideCanvas) this.overflowLayers.push(layer.id);
    ctx.save(); ctx.fillStyle=layer.fill||"#111827";ctx.font=layout.font;ctx.textAlign=layer.align||"left";ctx.textBaseline="top";
    if (layer.shadow) { ctx.shadowColor="rgba(0,0,0,.32)";ctx.shadowBlur=7;ctx.shadowOffsetY=2; }
    const x=layer.align==="center"?layer.x+layer.width/2:layer.align==="right"?layer.x+layer.width:layer.x;
    let y=layer.y + Math.max(0,(layer.height-layout.requiredHeight)/2);
    for (const line of layout.lines) { ctx.fillText(line,x,y); y+=layout.lineHeight; }
    ctx.restore();
  }
  drawImageLayer(ctx, layer) {
    const image = this.assetImages.get(layer.assetId); if (!image) return;
    ctx.save();
    if (layer.shape === "circle") { ctx.beginPath();ctx.arc(layer.x+layer.width/2,layer.y+layer.height/2,Math.min(layer.width,layer.height)/2,0,Math.PI*2);ctx.clip(); }
    else if (layer.radius) { this.roundRectPath(ctx,layer.x,layer.y,layer.width,layer.height,layer.radius);ctx.clip(); }
    this.drawImageCover(ctx,image,layer.x,layer.y,layer.width,layer.height,layer.zoom||1,layer.px||0,layer.py||0);
    ctx.restore();
    ctx.save();
    if (layer.shape === "circle") { ctx.strokeStyle="#e8b44a";ctx.lineWidth=8;ctx.beginPath();ctx.arc(layer.x+layer.width/2,layer.y+layer.height/2,Math.min(layer.width,layer.height)/2-4,0,Math.PI*2);ctx.stroke(); }
    else if (layer.stroke || layer.radius) { this.roundRectPath(ctx,layer.x,layer.y,layer.width,layer.height,layer.radius||12);ctx.strokeStyle=layer.stroke||"#e8b44a";ctx.lineWidth=layer.strokeWidth||5;ctx.stroke(); }
    ctx.restore();
  }
  drawImageCover(ctx,image,x,y,width,height,zoom=1,px=0,py=0) {
    const ir=image.naturalWidth/image.naturalHeight, br=width/height; let dw,dh;
    if(ir>br){dh=height*zoom;dw=dh*ir;}else{dw=width*zoom;dh=dw/ir;}
    const maxX=(dw-width)/2,maxY=(dh-height)/2;const ox=Math.max(-maxX,Math.min(maxX,px*width)),oy=Math.max(-maxY,Math.min(maxY,py*height));
    ctx.drawImage(image,x+(width-dw)/2+ox,y+(height-dh)/2+oy,dw,dh);
  }
  drawStickerLayer(ctx, layer) { ctx.save();ctx.textAlign="center";ctx.textBaseline="middle";ctx.font=`${Math.min(layer.width,layer.height)*.78}px serif`;ctx.fillStyle=layer.fill||"#c9962d";ctx.fillText(layer.emoji||"✨",layer.x+layer.width/2,layer.y+layer.height/2);ctx.restore(); }
  drawSelection(ctx, layer) {
    const b=getLayerBounds(layer), handles=[[b.x,b.y],[b.x+b.width/2,b.y],[b.x+b.width,b.y],[b.x+b.width,b.y+b.height/2],[b.x+b.width,b.y+b.height],[b.x+b.width/2,b.y+b.height],[b.x,b.y+b.height],[b.x,b.y+b.height/2]];
    ctx.save();ctx.strokeStyle="#2563eb";ctx.lineWidth=3;ctx.setLineDash([12,7]);ctx.strokeRect(b.x,b.y,b.width,b.height);ctx.setLineDash([]);
    for(const [x,y] of handles){ctx.fillStyle="#fff";ctx.strokeStyle="#2563eb";ctx.lineWidth=3;ctx.fillRect(x-HANDLE_SIZE/2,y-HANDLE_SIZE/2,HANDLE_SIZE,HANDLE_SIZE);ctx.strokeRect(x-HANDLE_SIZE/2,y-HANDLE_SIZE/2,HANDLE_SIZE,HANDLE_SIZE);}
    if(layer.locked){ctx.fillStyle="#b91c1c";ctx.font="26px sans-serif";ctx.fillText("🔒",b.x+b.width-18,b.y-12);}ctx.restore();
  }
  handleWheel(event) {
    const layer = this.getSelectedLayer();
    if (!this.cropMode || !layer || layer.type !== "image" || layer.locked) return;
    event.preventDefault();
    if (!this.wheelEditOpen) { this.wheelEditOpen = true; this.onEditStart(); }
    layer.zoom = Math.max(1, Math.min(3, Number(layer.zoom || 1) + (event.deltaY < 0 ? .08 : -.08)));
    this.syncImageState(layer);
    this.onProjectChange(this.project, { preview: true });
    this.requestRender();
    clearTimeout(this.wheelCommitTimer);
    this.wheelCommitTimer = setTimeout(() => {
      this.wheelEditOpen = false;
      this.onEditEnd(this.project);
      this.onProjectChange(this.project, { preview: false });
    }, 240);
  }
  handlePointerDown(event) {
    if (event.button !== undefined && event.button !== 0) return;
    const point=this.getCanvasPoint(event), selected=this.getSelectedLayer();
    let handle=null;
    if(selected&&!selected.locked) handle=hitResizeHandle(point,selected,Math.max(18,18*(this.project.document.size.width/this.canvas.getBoundingClientRect().width)));
    if(handle){this.onEditStart();this.gesture={type:"resize",handle,pointerId:event.pointerId,start:point,original:{x:selected.x,y:selected.y,width:selected.width,height:selected.height},layerId:selected.id};this.canvas.setPointerCapture(event.pointerId);event.preventDefault();return;}
    const hit=findTopLayerAtPoint(point,getLayers(this.project));
    this.selectedLayerId=hit?.id||null;this.requestRender();this.onSelectionChange(hit||null);
    if(hit&&!hit.locked){this.onEditStart();this.gesture={type:this.cropMode&&hit.type==="image"?"crop":"move",pointerId:event.pointerId,start:point,original:{x:hit.x,y:hit.y,width:hit.width,height:hit.height,px:hit.px||0,py:hit.py||0},layerId:hit.id};this.canvas.setPointerCapture(event.pointerId);event.preventDefault();}
  }
  handlePointerMove(event) {
    if(!this.gesture||this.gesture.pointerId!==event.pointerId)return;
    const point=this.getCanvasPoint(event),dx=point.x-this.gesture.start.x,dy=point.y-this.gesture.start.y,layer=getLayers(this.project).find((item)=>item.id===this.gesture.layerId);
    if(!layer)return;
    if(this.gesture.type==="move"){layer.x=this.gesture.original.x+dx;layer.y=this.gesture.original.y+dy;layer.userMoved=true;}
    else if(this.gesture.type==="crop"){layer.px=Math.max(-1,Math.min(1,this.gesture.original.px+dx/Math.max(1,layer.width)));layer.py=Math.max(-1,Math.min(1,this.gesture.original.py+dy/Math.max(1,layer.height)));this.syncImageState(layer);}
    else this.resizeLayerFromGesture(layer,dx,dy,this.gesture.original,this.gesture.handle);
    this.onProjectChange(this.project,{preview:true});this.requestRender();
  }
  resizeLayerFromGesture(layer,dx,dy,original,handle){
    const min=20;let left=original.x,top=original.y,right=original.x+original.width,bottom=original.y+original.height;
    if(handle.includes("w"))left=Math.min(right-min,original.x+dx);if(handle.includes("e"))right=Math.max(left+min,original.x+original.width+dx);
    if(handle.includes("n"))top=Math.min(bottom-min,original.y+dy);if(handle.includes("s"))bottom=Math.max(top+min,original.y+original.height+dy);
    layer.x=left;layer.y=top;layer.width=right-left;layer.height=bottom-top;layer.userMoved=true;
  }
  syncImageState(layer){const slot=layer.slot;if(!slot)return;const key=slot==="p"?"q":slot;const obj=this.project.content.state[key];if(obj){obj.zoom=layer.zoom;obj.px=layer.px;obj.py=layer.py;}}
  handlePointerUp(event){if(!this.gesture||this.gesture.pointerId!==event.pointerId)return;this.gesture=null;this.onEditEnd(this.project);this.onProjectChange(this.project,{preview:false});}
  handleDoubleClick(){const layer=this.getSelectedLayer();if(layer?.type==="text"){document.querySelector("#layerText")?.focus();document.querySelector("#layerText")?.select();}}
  getCanvasPoint(event){const rect=this.canvas.getBoundingClientRect(),size=getProjectSize(this.project);if(rect.width<=0||rect.height<=0)return{x:0,y:0};return{x:(event.clientX-rect.left)*(size.width/rect.width),y:(event.clientY-rect.top)*(size.height/rect.height)};}
  roundRectPath(ctx,x,y,width,height,radius){ctx.beginPath();ctx.moveTo(x+radius,y);ctx.lineTo(x+width-radius,y);ctx.quadraticCurveTo(x+width,y,x+width,y+radius);ctx.lineTo(x+width,y+height-radius);ctx.quadraticCurveTo(x+width,y+height,x+width-radius,y+height);ctx.lineTo(x+radius,y+height);ctx.quadraticCurveTo(x,y+height,x,y+height-radius);ctx.lineTo(x,y+radius);ctx.quadraticCurveTo(x,y,x+radius,y);ctx.closePath();}
  async renderToCanvas({ scale = 1, includeSelection = false } = {}) {
    if (document.fonts?.ready) await document.fonts.ready;
    await this.loadProjectAssets();
    const size=getProjectSize(this.project),output=document.createElement("canvas");output.width=Math.round(size.width*scale);output.height=Math.round(size.height*scale);

    // At normal export scale, snapshot the visible renderer's own pixels. Drawing the same
    // Devanagari text into a second canvas can produce different antialiasing even when the
    // font/layout inputs match; the preview is the visual source of truth for a 1x download.
    if(scale===1&&!includeSelection){
      const previousSelection=this.selectedLayerId;
      let overflow=[];
      try{
        this.selectedLayerId=null;
        this.render();
        overflow=[...this.overflowLayers];
        const outputContext=output.getContext("2d");
        if(!outputContext)throw new Error("PNG export canvas context is unavailable.");
        outputContext.drawImage(this.canvas,0,0,output.width,output.height);
      }finally{
        this.selectedLayerId=previousSelection;
        this.render();
      }
      return {canvas:output,overflow};
    }

    const ctx=output.getContext("2d");ctx.setTransform(scale,0,0,scale,0,0);
    const bg=this.assetImages.get(this.project.content?.assetIds?.bg)||null,theme=drawThemeBackground(ctx,this.project,{bg});
    this.overflowLayers=[];
    for(const layer of sortLayersByZIndex(getLayers(this.project)))if(layer.visible!==false&&this.isLayerOnPage(layer))this.drawLayer(ctx,layer);
    this.drawStudioDecorations(ctx,theme,size);this.drawWatermark(ctx,theme,size);
    if(includeSelection&&this.getSelectedLayer())this.drawSelection(ctx,this.getSelectedLayer());
    return { canvas:output, overflow:[...this.overflowLayers] };
  }
  async renderPageToCanvas(page = 0, opts = {}) {
    const previousPage = this.page, previousSelection = this.selectedLayerId;
    this.page = Math.max(0, Math.min(this.getPageCount() - 1, Math.floor(Number(page) || 0)));
    this.selectedLayerId = null;
    try {
      return await this.renderToCanvas(opts);
    } finally {
      this.page = previousPage; this.selectedLayerId = previousSelection;
      this.requestRender();
    }
  }
}
