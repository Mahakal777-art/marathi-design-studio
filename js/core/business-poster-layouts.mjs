import { createTextLayer, createRectLayer, createImageLayer } from "./project-model.mjs";

const PALETTES = {
  "retail-premium": { bg:"#153e2b", accent:"#f2c94c", ink:"#173a2a", paper:"#fff8e8", soft:"#dcebdc" },
  "retail-local": { bg:"#f6e6b8", accent:"#bd3b2e", ink:"#35251b", paper:"#fffaf0", soft:"#e8c45e" },
  "food-premium": { bg:"#28160f", accent:"#e9b84e", ink:"#28160f", paper:"#fff0d2", soft:"#6e321d" },
  "food-local": { bg:"#8c2f20", accent:"#ffd36a", ink:"#442116", paper:"#fff4df", soft:"#e8a34b" },
  "salon-premium": { bg:"#f9e4e8", accent:"#9e3157", ink:"#54203a", paper:"#fff9f7", soft:"#e9a4b8" },
  "salon-local": { bg:"#203b68", accent:"#f0d18c", ink:"#172c50", paper:"#f8fbff", soft:"#477db4" }
};
const TEXT = '"Noto Sans Devanagari", sans-serif';
const trim = value => String(value ?? "").trim();
function text(id,name,value,x,y,width,height,opts={}) {
  const content=trim(value);
  if(!content) return null;
  return createTextLayer({id,name,text:content,x,y,width,height,zIndex:opts.z??10,fill:opts.fill||"#172337",fontFamily:opts.font||TEXT,fontSize:opts.size||40,minFontSize:opts.min||16,fontWeight:opts.weight||700,align:opts.align||"left",lineHeight:opts.line||1.25,visible:true,autoHeight:true,shadow:!!opts.shadow});
}
function rect(id,x,y,width,height,fill,radius=0,z=1){return createRectLayer({id,name:id,x,y,width,height,fill,radius,zIndex:z,locked:true});}
function photo(project,slot,x,y,width,height,radius=0,z=4){
 const assetId=project.content.assetIds?.[slot]; if(!assetId)return null;
 return createImageLayer({id:"business-photo-"+slot,name:slot==="logo"?"व्यवसायाचा लोगो":"उत्पादनाचा फोटो",slot,assetId,x,y,width,height,zIndex:z,shape:radius?"rect":"rect",radius,visible:true,locked:false,zoom:project.content.state?.[slot]?.zoom||1,px:project.content.state?.[slot]?.px||0,py:project.content.state?.[slot]?.py||0,contentKey:"asset:"+slot});
}
function categoryFor(type){const s=String(type||"").toLowerCase();if(/हॉटेल|खाद्य|टिफिन|रेस्टॉरंट|food|cafe/.test(s))return "food";if(/सलून|ब्युटी|पार्लर|beauty|salon/.test(s))return "salon";return "retail";}
export function buildBusinessPosterLayers(project){
 const form=project.content.form||{},state=project.content.state||{},biz=state.biz||{};
 const category=categoryFor(biz.type),style=String(biz.posterTemplate||"").endsWith("-local")?"local":"premium";
 const key=category+"-"+style,p=PALETTES[key]||PALETTES["retail-premium"];
 const {width:w,height:h}=project.document.size,story=h>1400,portrait=h>w*1.08;
 const margin=Math.round(w*.065),contentW=w-margin*2;
 const layers=[rect("business-background",0,0,w,h,p.bg,0,0)];
 let y=Math.round(h*(story?.055:portrait?.045:.045));
 const logo=photo(project,"logo",margin,y,Math.round(w*.14),Math.round(w*.14),80,8);
 if(logo)layers.push(logo);
 const nameX=logo?margin+Math.round(w*.17):margin;
 const nameW=logo?contentW-Math.round(w*.18):contentW;
 const name=text("business-name","व्यवसायाचे नाव",form.bizName,nameX,y,nameW,Math.round(h*.14),{fill:p.paper,size:Math.round(w*.064),min:24,weight:900,align:logo?"left":"center",line:1.16});
 if(name)layers.push(name);
 y+=Math.round(h*.16);
 const owner=text("business-owner","मालकाचे नाव",form.bizOwner,margin,y,contentW,Math.round(h*.045),{fill:p.soft,size:Math.round(w*.026),min:14,align:"center",weight:600});
 if(owner){layers.push(owner);y+=Math.round(h*.05);}
 const photoId=project.content.assetIds?.biz;
 const heroH=photoId?Math.round(h*(story?.29:portrait?.28:.25)):0;
 if(photoId){layers.push(photo(project,"biz",margin,y,contentW,heroH,22,4));y+=heroH+Math.round(h*.025);}
 else {
   const heroText=text("business-headline","मुख्य हेडलाइन",form.bizHead||"तुमच्या व्यवसायाची खास ओळख",margin,y,contentW,Math.round(h*(story?.23:.21)),{fill:p.accent,size:Math.round(w*.105),min:25,weight:900,align:"center",line:1.15});
   if(heroText)layers.push(heroText);
   y+=Math.round(h*(story?.24:.22));
 }
 if(photoId){
   const headline=text("business-headline","मुख्य हेडलाइन",form.bizHead,margin,y,contentW,Math.round(h*.13),{fill:p.accent,size:Math.round(w*.075),min:22,weight:900,align:"center",line:1.15});
   if(headline)layers.push(headline);y+=Math.round(h*.14);
 }
 const badge=text("business-badge","ऑफर बॅज",form.bizBadge,margin,y,contentW,Math.round(h*.075),{fill:p.paper,size:Math.round(w*.055),min:18,weight:900,align:"center"});
 if(badge){layers.push(rect("business-badge-panel",margin,y,contentW,Math.round(h*.078),p.soft,18,6),badge);y+=Math.round(h*.095);}
 const desc=text("business-description","वर्णन",form.bizDesc,margin+8,y,contentW-16,Math.round(h*(story?.15:.12)),{fill:p.paper,size:Math.round(w*.031),min:15,weight:600,align:"center",line:1.42});
 if(desc){layers.push(desc);y+=Math.round(h*(story?.16:.13));}
 const price=text("business-price","किंमत",form.bizPrice,margin,y,contentW,Math.round(h*.06),{fill:p.accent,size:Math.round(w*.052),min:18,weight:900,align:"center"});
 if(price){layers.push(price);y+=Math.round(h*.065);}
 const validity=text("business-validity","वैधता",form.bizValid,margin,y,contentW,Math.round(h*.045),{fill:p.paper,size:Math.round(w*.025),min:14,align:"center"});
 if(validity){layers.push(validity);y+=Math.round(h*.05);}
 const footerH=Math.round(h*(story?.15:.14)),footerY=h-footerH;
 layers.push(rect("business-contact-strip",0,footerY,w,footerH,p.accent,0,18));
 const phone=text("business-phone","फोन / WhatsApp",form.bizPhone,margin,footerY+Math.round(footerH*.12),contentW,Math.round(footerH*.38),{fill:key.includes("salon")&&style==="premium"?"#fff":p.bg,size:Math.round(w*.043),min:17,weight:900,align:"center"});
 if(phone)layers.push({...phone,zIndex:20});
 const address=text("business-address","पत्ता",form.bizAddress,margin,footerY+Math.round(footerH*.56),contentW,Math.round(footerH*.28),{fill:key.includes("salon")&&style==="premium"?"#fff":p.bg,size:Math.round(w*.027),min:14,weight:600,align:"center"});
 if(address)layers.push({...address,zIndex:20});
 return layers;
}
