export function normalizeRect(rect) {
  const x = Number(rect.x) || 0, y = Number(rect.y) || 0;
  const width = Number(rect.width) || 0, height = Number(rect.height) || 0;
  return { x: width >= 0 ? x : x + width, y: height >= 0 ? y : y + height, width: Math.abs(width), height: Math.abs(height) };
}
export function pointInRect(point, rect) {
  const b = normalizeRect(rect);
  return point.x >= b.x && point.x <= b.x + b.width && point.y >= b.y && point.y <= b.y + b.height;
}
export function pointInEllipse(point, rect) {
  const b = normalizeRect(rect), rx = b.width / 2, ry = b.height / 2;
  if (rx <= 0 || ry <= 0) return false;
  const dx = (point.x - (b.x + rx)) / rx, dy = (point.y - (b.y + ry)) / ry;
  return dx * dx + dy * dy <= 1;
}
export function getLayerBounds(layer) { return normalizeRect({ x: layer.x, y: layer.y, width: layer.width, height: layer.height }); }
export function isPointInsideLayer(point, layer, { includeLocked = false } = {}) {
  if (!layer || layer.visible === false || (!includeLocked && layer.locked === true)) return false;
  if (layer.type === "ellipse") return pointInEllipse(point, getLayerBounds(layer));
  return pointInRect(point, getLayerBounds(layer));
}
export function sortLayersByZIndex(layers) {
  return [...layers].sort((a, b) => (Number(a.zIndex) || 0) - (Number(b.zIndex) || 0) || String(a.id).localeCompare(String(b.id)));
}
export function findTopLayerAtPoint(point, layers, options) {
  const sorted = sortLayersByZIndex(layers);
  for (let i = sorted.length - 1; i >= 0; i -= 1) if (isPointInsideLayer(point, sorted[i], options)) return sorted[i];
  return null;
}
export function getResizeHandles(rect) {
  const b = normalizeRect(rect), x = b.x, y = b.y, r = x + b.width, bt = y + b.height, cx = x + b.width / 2, cy = y + b.height / 2;
  return { nw: {x,y}, n:{x:cx,y}, ne:{x:r,y}, e:{x:r,y:cy}, se:{x:r,y:bt}, s:{x:cx,y:bt}, sw:{x,y:bt}, w:{x,y:cy} };
}
export function hitResizeHandle(point, rect, tolerance = 18) {
  for (const [name, p] of Object.entries(getResizeHandles(rect))) if (Math.hypot(point.x-p.x,point.y-p.y) <= tolerance) return name;
  return null;
}
