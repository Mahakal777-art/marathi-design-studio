import { createTextLayer, createRectLayer, createImageLayer } from "./project-model.mjs";

const PALETTES = {
 "retail-premium":{bg:"#153e2b",accent:"#f2c94c",ink:"#173a2a",paper:"#fff8e8",soft:"#dcebdc"},
 "retail-local":{bg:"#f6e6b8",accent:"#bd3b2e",ink:"#35251b",paper:"#fffaf0",soft:"#e8c45e"},
 "food-premium":{bg:"#28160f",accent:"#e9b84e",ink:"#28160f",paper:"#fff0d2",soft:"#6e321d"},
 "food-local":{bg:"#8c2f20",accent:"#ffd36a",ink:"#442116",paper:"#fff4df",soft:"#e8a34b"},
 "salon-premium":{bg:"#f9e4e8",accent:"#9e3157",ink:"#54203a",paper:"#fff9f7",soft:"#e9a4b8"},
 "salon-local":{bg:"#203b68",accent:"#f0d18c",ink:"#172c50",paper:"#f8fbff",soft:"#477db4"}
};
const FONT='"Noto Sans Devanagari", sans-serif';
const value=v=>String(v??"").trim();
function txt(id,name,text,x,y,width,height,{fill="#172337",size=36,min=14,weight=700,align="center",line=1.25,z=10}={}){
 const content=value(text);
 return createTextLayer({id,name,text:content,x,y,width,height,zIndex:z,fill,fontFamily:FONT,fontSize:size,minFontSize:min,fontWeight:weight,align,lineHeight:line,visible:!!content,autoHeight:true});
}
function rect(id,x,y,width,height,fill,z=1){return createRectLayer({id,name:id,x,y,width,height,fill,radius:id==="business-background"?0:18,zIndex:z,locked:true});}
function image(project,slot,id,x,y,width,height,z=5){
 const assetId=project.content.assetIds?.[slot]||null;
 return createImageLayer({id,name:slot==="logo"?"व्यवसायाचा लोगो":"उत्पादनाचा फोटो",slot,assetId,x,y,width,height,zIndex:z,shape:"rect",radius:20,visible:!!assetId,locked:false,zoom:project.content.state?.[slot]?.zoom||1,px:project.content.state?.[slot]?.px||0,py:project.content.state?.[slot]?.py||0,contentKey:"asset:"+slot});
}
function categoryFor(type){const s=String(type||"").toLowerCase();if(/हॉटेल|खाद्य|टिफिन|रेस्टॉरंट|food|cafe/.test(s))return"food";if(/सलून|ब्युटी|पार्लर|beauty|salon/.test(s))return"salon";return"retail";}
export function buildBusinessPosterLayers(project){
 const f=project.content.form||{},state=project.content.state||{},biz=state.biz||{};
 const selected=String(biz.posterTemplate||"retail-premium"),requestedCategory=selected.split("-")[0];
 const category=["retail","food","salon"].includes(requestedCategory)?requestedCategory:categoryFor(biz.type),style=selected.endsWith("-local")?"local":"premium";
 const key=category+"-"+style,p=PALETTES[key]||PALETTES["retail-premium"];
 const {width:w,height:h}=project.document.size,story=h>1400,margin=Math.round(w*.065),cw=w-margin*2;
 const portrait=h>w*1.08,top=story?110:55,nameY=story?150:80,nameH=story?184:172,photoY=story?360:250,photoH=story?430:(portrait?300:220);
 const hasPhoto=!!project.content.assetIds?.biz,hasLogo=!!project.content.assetIds?.logo;
 const footerH=story?190:150,footerY=h-footerH;
 const layers=[rect("business-background",0,0,w,h,p.bg,0),
  rect("business-header-panel",42,top,w-84,nameH+18,p.paper,2),
  image(project,"logo","photo-logo",76,nameY+8,story?132:112,story?132:112,8),
  txt("business-name","दुकान / व्यवसायाचे नाव",f.bizName,hasLogo?205:90,nameY+4,hasLogo?w-285:w-180,nameH-8,{fill:(category==="salon"&&style==="premium")||key==="retail-local"?p.ink:p.bg,size:Math.round(w*.064),min:18,weight:900,line:1.18,z:10}),
  image(project,"biz","photo-biz",hasPhoto?120:margin,photoY,hasPhoto?w-240:cw,photoH,4)
 ];
 let y=hasPhoto?photoY+photoH+22:photoY;
 const headline=txt("business-headline","मुख्य हेडलाइन",f.bizHead,margin,y,cw,story?150:(portrait?130:108),{fill:p.accent,size:Math.round(w*(hasPhoto?.07:.095)),min:20,weight:900,line:1.15,z:10});
 if(headline.visible){layers.push(headline);y+=story?160:(portrait?140:116);}
 const badge=txt("business-badge","ऑफर बॅज",f.bizBadge,margin,y,cw,story?105:(portrait?90:72),{fill:p.ink,size:Math.round(w*.052),min:18,weight:900,z:11});
 if(badge.visible){layers.push(rect("business-badge-panel",margin,y,cw,story?108:(portrait?94:76),p.soft,6),badge);y+=story?124:(portrait?108:84);}
 const desc=txt("business-description","वर्णन / वस्तूंची यादी",f.bizDesc,margin+8,y,cw-16,story?210:(portrait?150:110),{fill:p.paper,size:Math.round(w*.029),min:12,weight:600,line:1.35,z:10});
 if(desc.visible){layers.push(desc);y+=story?220:(portrait?160:118);}
 const price=txt("business-price","किंमत",f.bizPrice,margin,y,cw,64,{fill:p.accent,size:Math.round(w*.05),min:18,weight:900});
 if(price.visible){layers.push(price);y+=70;}
 const valid=txt("business-validity","वैधता",f.bizValid,margin,y,cw,48,{fill:p.paper,size:Math.round(w*.025),min:14,weight:600});
 if(valid.visible){layers.push(valid);y+=54;}
 // Keep the contact band only when at least one contact field exists.
 const contact=[f.bizPhone,f.bizOwner,f.bizAddress].some(v=>value(v));
 if(contact){
  layers.push(rect("business-contact-strip",42,footerY,w-84,footerH,p.accent,18));
  const ink= p.ink;
  const phone=txt("business-phone","फोन / WhatsApp",f.bizPhone,72,footerY+18,w-144,54,{fill:ink,size:Math.round(w*.038),min:16,weight:900,z:21});
  const owner=txt("business-owner","मालकाचे नाव",f.bizOwner,72,footerY+footerH*.53,w-144,38,{fill:ink,size:Math.round(w*.023),min:14,weight:650,z:21});
  const address=txt("business-address","पत्ता",f.bizAddress,72,footerY+footerH*.76,w-144,34,{fill:ink,size:Math.round(w*.021),min:13,weight:600,z:21});
  for(const layer of [phone,owner,address])if(layer.visible)layers.push(layer);
 }
 return layers;
}
