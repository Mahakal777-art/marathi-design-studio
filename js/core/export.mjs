import { getProjectSize } from "./project-model.mjs";
import { INV, BIZ } from "../data/legacy-data.mjs";

export function projectFileName(project) {
  const stem={quote:"suvichar-card",biodata:"marathi-biodata",invitation:"marathi-invitation",business:"business-poster"}[project.studioId]||"marathi-design";
  const size=project.design?.sizeKey||"square";
  return `${stem}-${size}-${Date.now().toString(36)}.png`;
}
export async function exportProjectPages(renderer, project, { scale=1 } = {}) {
  const size=getProjectSize(project), pageCount=renderer.getPageCount ? renderer.getPageCount() : 1, baseName=projectFileName(project), pages=[];
  for (let page=0; page<pageCount; page+=1) {
    const result=await renderer.renderPageToCanvas ? await renderer.renderPageToCanvas(page,{scale}) : await renderer.renderToCanvas({scale});
    if(result.overflow.length) throw new Error(`काही मजकूर अजूनही पूर्ण बसत नाही: ${result.overflow.join(", ")}. कृपया आकार किंवा मजकूर बदला.`);
    const blob=await new Promise((resolve,reject)=>result.canvas.toBlob((value)=>value?resolve(value):reject(new Error("PNG export failed")),"image/png"));
    if(result.canvas.width!==Math.round(size.width*scale)||result.canvas.height!==Math.round(size.height*scale)) throw new Error("Export dimensions do not match the active document.");
    const fileName=pageCount>1?baseName.replace(/\.png$/i,`-page-${page+1}.png`):baseName;
    pages.push({blob,canvas:result.canvas,width:result.canvas.width,height:result.canvas.height,fileName,page:page+1});
  }
  return pages;
}
export async function exportProjectPng(renderer, project, opts = {}) {
  const pages=await exportProjectPages(renderer, project, opts);
  return pages[0];
}
export function downloadBlob(blob, fileName) {
  const url=URL.createObjectURL(blob),anchor=document.createElement("a");anchor.href=url;anchor.download=fileName;document.body.append(anchor);anchor.click();anchor.remove();setTimeout(()=>URL.revokeObjectURL(url),1500);
}
export function buildCaption(project) {
  const state=project.content.state||{},form=project.content.form||{};let base="";
  if(project.studioId==="quote")base=(state.q?.text||"")+(state.profile?.name?`\n- ${state.profile.name}`:"");
  if(project.studioId==="biodata")base=`${form.bdName||""} यांचा बायोडाटा`;
  if(project.studioId==="invitation"){const type=INV[state.inv?.type]||INV["लग्न"];base=`${type.title} - सस्नेह निमंत्रण\n${form.invDate||""} ${form.invTime||""}\n${form.invVenue||""}`;}
  if(project.studioId==="business"){const type=BIZ[state.biz?.type]||BIZ["खास ऑफर"];base=`${form.bizName||""}\n${form.bizHead||type.head}\n📞 ${form.bizPhone||""}`;}
  const host=location.hostname&&!["localhost","127.0.0.1"].includes(location.hostname)?location.hostname:"marathi-studio.pages.dev";
  return `${base}\n\n🪔 असे मोफत मराठी कार्ड बनवा: https://${host}`.trim();
}
export async function copyCaption(text) {
  if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(text);return "clipboard";}
  const textarea=document.createElement("textarea");textarea.value=text;textarea.style.position="fixed";textarea.style.opacity="0";document.body.append(textarea);textarea.select();
  const ok=document.execCommand("copy");textarea.remove();if(!ok)throw new Error("Clipboard copy is unavailable.");return "fallback";
}
export async function buildPagesPdf(pages, project, { quality = 0.92 } = {}) {
  const images = [];
  for (const page of pages) {
    const blob = await new Promise((resolve, reject) => page.canvas.toBlob((value) => value ? resolve(value) : reject(new Error("PDF export failed")), "image/jpeg", quality));
    images.push({ bytes: new Uint8Array(await blob.arrayBuffer()), width: page.canvas.width, height: page.canvas.height });
  }
  const count = images.length, objectCount = 2 + count * 3;
  const offsets = new Array(objectCount + 1).fill(0), chunks = [];
  let length = 0;
  const encoder = new TextEncoder();
  const push = (data) => { const bytes = typeof data === "string" ? encoder.encode(data) : data; chunks.push(bytes); length += bytes.length; };
  const beginObj = (id) => { offsets[id] = length; push(`${id} 0 obj\n`); };
  const endObj = () => push("\nendobj\n");
  push("%PDF-1.4\n%\xE2\xE3\xCF\xD3\n");
  beginObj(1); push("<< /Type /Catalog /Pages 2 0 R >>"); endObj();
  beginObj(2);
  const kids = images.map((_, index) => `${3 + index * 3} 0 R`).join(" ");
  push(`<< /Type /Pages /Kids [${kids}] /Count ${count} >>`); endObj();
  for (let index = 0; index < count; index += 1) {
    const page = images[index], pageId = 3 + index * 3, contentId = pageId + 1, imageId = pageId + 2;
    beginObj(pageId);
    push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595.28 841.89] /Resources << /XObject << /Im0 ${imageId} 0 R >> >> /Contents ${contentId} 0 R >>`);
    endObj();
    const stream = "q 595.28 0 0 841.89 0 0 cm /Im0 Do Q";
    beginObj(contentId); push(`<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`); endObj();
    beginObj(imageId);
    push(`<< /Type /XObject /Subtype /Image /Width ${page.width} /Height ${page.height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${page.bytes.length} >>\nstream\n`);
    push(page.bytes); push("\nendstream"); endObj();
  }
  const xrefOffset = length;
  push(`xref\n0 ${objectCount + 1}\n0000000000 65535 f \n`);
  for (let id = 1; id <= objectCount; id += 1) push(`${String(offsets[id]).padStart(10, "0")} 00000 n \n`);
  push(`trailer\n<< /Size ${objectCount + 1} /Root 1 0 R >>\nstartxref\n${xrefOffset}\n%%EOF\n`);
  return { blob: new Blob(chunks, { type: "application/pdf" }), fileName: projectFileName(project).replace(/\.png$/i, ".pdf"), pageCount: count };
}
export async function exportBiodataPdf(renderer, project, pages = null) {
  return buildPagesPdf(pages || await exportProjectPages(renderer, project), project);
}
export async function shareProject(renderer, project) {
  const pages = await exportProjectPages(renderer, project);
  const caption = buildCaption(project);
  if (project.studioId === "biodata" && pages.length > 1) {
    const pdf = await buildPagesPdf(pages, project);
    const pdfFile = new File([pdf.blob], pdf.fileName, { type: "application/pdf" });
    if (navigator.canShare?.({ files: [pdfFile] }) && navigator.share) {
      await navigator.share({ files: [pdfFile], title: "मराठी बायोडाटा PDF", text: caption });
      return { method: "web-share", output: pages[0], pdf, pageCount: pages.length };
    }
    downloadBlob(pdf.blob, pdf.fileName);
    return { method: "pdf-download", output: pages[0], pdf, pageCount: pages.length, message: "PDF डाउनलोड झाले. WhatsApp मध्ये हे PDF अटॅच करून पाठवा." };
  }
  const output = pages[0], file = new File([output.blob], output.fileName, { type: "image/png" });
  if (navigator.canShare?.({ files: [file] }) && navigator.share) { await navigator.share({ files: [file], title: "मराठी शुभेच्छा कार्ड", text: caption }); return { method: "web-share", output }; }
  downloadBlob(output.blob, output.fileName);
  const url = `https://wa.me/?text=${encodeURIComponent(caption)}`;
  window.open(url, "_blank", "noopener,noreferrer");
  return { method: "whatsapp-fallback", output };
}
export async function printProject(renderer, project, imageElement) {
  const pages = await exportProjectPages(renderer, project);
  const area = imageElement?.parentElement || document.createElement("div");
  const urls = [];
  try {
    const images = pages.map((output, index) => {
      const image = index === 0 ? imageElement : document.createElement("img");
      if (index > 0) { image.className = "print-page-img"; image.alt = `बायोडाटा पान ${index + 1}`; }
      const url = URL.createObjectURL(output.blob); urls.push(url);
      image.src = url;
      return image;
    });
    area.replaceChildren(...images);
    await Promise.all(images.map((image) => new Promise((resolve, reject) => {
      if (image.complete && image.naturalWidth > 0) { resolve(); return; }
      image.onload = resolve;
      image.onerror = () => reject(new Error("प्रिंट प्रतिमा लोड करता आली नाही."));
    })));
    window.print();
    setTimeout(() => urls.forEach((url) => URL.revokeObjectURL(url)), 5000);
    return pages[0];
  } catch (error) {
    urls.forEach((url) => URL.revokeObjectURL(url));
    throw error;
  }
}
