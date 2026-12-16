import { PRODUCTION_BUILD } from "./core/build-mode.mjs";
const slug=location.pathname.split("/")[2];
const track=(eventType)=>{if(PRODUCTION_BUILD||!slug)return;void fetch("/api/offers/"+encodeURIComponent(slug)+"/events",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({event_type:eventType}),keepalive:true}).catch(()=>{});};
track("page_view");if(new URLSearchParams(location.search).get("src")==="qr")track("qr_scan");
document.addEventListener("click",async(event)=>{
 const copy=event.target.closest("[data-copy]"),share=event.target.closest("[data-share]"),whatsapp=event.target.closest('[data-event="whatsapp_click"]');
 if(whatsapp)track("whatsapp_click");
 if(copy){try{await navigator.clipboard.writeText(location.href);copy.textContent="कॉपी झाले";}catch{copy.textContent="लिंक निवडा व कॉपी करा";}}
 if(share){try{if(navigator.share){await navigator.share({title:document.title,url:location.href});track("share");}else{await navigator.clipboard.writeText(location.href);share.textContent="लिंक कॉपी झाली";}}catch(error){if(error.name!=="AbortError")share.textContent="शेअर करता आले नाही";}}
});
