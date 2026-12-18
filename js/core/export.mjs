import { getProjectSize } from "./project-model.mjs";
import { INV, BIZ } from "../data/legacy-data.mjs";

export function projectFileName(project) {
  const stem={quote:"suvichar-card",biodata:"marathi-biodata",invitation:"marathi-invitation",business:"business-poster"}[project.studioId]||"marathi-design";
  const size=project.design?.sizeKey||"square";
  return `${stem}-${size}-${Date.now().toString(36)}.png`;
}
export async function exportProjectPng(renderer, project, { scale=1 } = {}) {
  const result=await renderer.renderToCanvas({scale});
  if(result.overflow.length) throw new Error(`काही मजकूर अजूनही पूर्ण बसत नाही: ${result.overflow.join(", ")}. कृपया आकार किंवा मजकूर बदला.`);
  const blob=await new Promise((resolve,reject)=>result.canvas.toBlob((value)=>value?resolve(value):reject(new Error("PNG export failed")),"image/png"));
  const size=getProjectSize(project);
  if(result.canvas.width!==Math.round(size.width*scale)||result.canvas.height!==Math.round(size.height*scale)) throw new Error("Export dimensions do not match the active document.");
  return {blob,canvas:result.canvas,width:result.canvas.width,height:result.canvas.height,fileName:projectFileName(project)};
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
export async function shareProject(renderer, project) {
  const output=await exportProjectPng(renderer,project),file=new File([output.blob],output.fileName,{type:"image/png"}),caption=buildCaption(project);
  if(navigator.canShare?.({files:[file]})&&navigator.share){await navigator.share({files:[file],title:"मराठी शुभेच्छा कार्ड",text:caption});return {method:"web-share",output};}
  downloadBlob(output.blob,output.fileName);
  const url=`https://wa.me/?text=${encodeURIComponent(caption)}`;
  window.open(url,"_blank","noopener,noreferrer");
  return {method:"whatsapp-fallback",output};
}
export async function printProject(renderer, project, imageElement) {
  const output = await exportProjectPng(renderer, project);
  const url = URL.createObjectURL(output.blob);
  try {
    await new Promise((resolve, reject) => {
      imageElement.onload = resolve;
      imageElement.onerror = () => reject(new Error("प्रिंट प्रतिमा लोड करता आली नाही."));
      imageElement.src = url;
      if (imageElement.complete && imageElement.naturalWidth > 0) resolve();
    });
    window.print();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
    return output;
  } catch (error) {
    URL.revokeObjectURL(url);
    throw error;
  }
}
