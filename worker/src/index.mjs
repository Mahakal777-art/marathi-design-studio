import qrcode from "./qrcode.mjs";
const PLANS=Object.freeze({pro_monthly:{amount:9900,days:30,label:"Pro monthly"},pro_yearly:{amount:49900,days:365,label:"Pro yearly"}});
const PAYMENT_ORDER_TTL_MS=24*3600000;
const LEGACY_PAYMENT_ORDER_TTL_MS=48*3600000;
const PAYMENT_SUFFIX_RESERVATION_MS=48*3600000;
const PAISE_SUFFIX_MAX=99;
const MAX_OPEN_PAYMENT_ORDERS=3;
const PAYMENT_CONFIG_KEYS=Object.freeze(["UPI_VPA","UPI_PAYEE_NAME"]);
const PAYMENT_UPI_MISSING_MR="पेमेंट सेटिंग अपूर्ण आहे. UPI आयडी किंवा प्राप्तकर्त्याचे नाव सेट केलेले नाही. कृपया नंतर प्रयत्न करा. / Payment receiving UPI is not configured (VPA or payee name missing).";
const PAYMENT_UPI_MISSING_EN="Payment receiving UPI is not configured (VPA or payee name missing).";
const PAYMENT_POOL_EXHAUSTED_MR="सध्या सर्व पेमेंट स्लॉट व्यस्त आहेत. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा. / All payment slots are busy right now. Please try again shortly.";
const EVENTS=new Set(["page_view","whatsapp_click","share","qr_scan"]);
function validEventDay(value){const s=String(value||"");if(!/^\d{4}-\d{2}-\d{2}$/.test(s))return false;const d=new Date(s+"T00:00:00.000Z");return !Number.isNaN(d.getTime())&&d.toISOString().slice(0,10)===s;}
const HEADERS={"content-type":"application/json; charset=utf-8","cache-control":"no-store","x-content-type-options":"nosniff","referrer-policy":"strict-origin-when-cross-origin","permissions-policy":"camera=(), microphone=(), geolocation=()","x-frame-options":"DENY","strict-transport-security":"max-age=31536000; includeSubDomains; preload"};
function httpError(message,status=400){const error=new Error(message);error.status=status;return error;}
export function paymentsEnabled(env){return String(env?.PAYMENTS_ENABLED??"true").trim().toLowerCase()!=="false";}
export function paymentConfig(env){
 const vpa=String(env?.UPI_VPA||env?.PAYMENT_UPI_VPA||"").trim();
 const payeeName=String(env?.UPI_PAYEE_NAME||env?.PAYMENT_PAYEE_NAME||"").replace(/\s+/g," ").trim();
 const missing=[];
 if(!vpa)missing.push("UPI_VPA");
 if(!payeeName)missing.push("UPI_PAYEE_NAME");
 return {vpa,payeeName,missing};
}
export function missingPaymentConfig(env){return paymentConfig(env).missing;}
export function orderExpiresAt(order){const explicit=Number(order?.expires_at);if(Number.isFinite(explicit)&&explicit>0)return explicit;const created=Number(order?.created_at);return Number.isFinite(created)&&created>0?created+LEGACY_PAYMENT_ORDER_TTL_MS:0;}
export function isOrderExpired(order,now=Date.now()){return order?.status==="pending"&&orderExpiresAt(order)>0&&orderExpiresAt(order)<=now;}
export function orderPublicState(order,now=Date.now()){
 if(!order)return "pending";
 if(order.status==="verified")return "approved";
 if(order.status==="rejected")return "rejected";
 if(order.status==="reversed")return "reversed";
 if(order.status==="pending"){
  if(isOrderExpired(order,now))return order.utr?"late_payable":"expired";
  return order.utr?"submitted":"pending";
 }
 return String(order.status||"pending");
}
function paymentConfigError(env){return missingPaymentConfig(env).length?httpError(PAYMENT_UPI_MISSING_MR,503):null;}
const PAYMENTS_DISABLED_MR="UPI पेमेंट सध्या बंद आहे. कृपया नंतर प्रयत्न करा.";
export function randomHex(bytes=16,api=globalThis.crypto){const a=new Uint8Array(bytes);api.getRandomValues(a);return [...a].map(v=>v.toString(16).padStart(2,"0")).join("");}
export async function sha256Hex(value,api=globalThis.crypto){const d=await api.subtle.digest("SHA-256",new TextEncoder().encode(String(value)));return [...new Uint8Array(d)].map(v=>v.toString(16).padStart(2,"0")).join("");}
export function escapeHtml(v){return String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
export function normalizeIndianWhatsApp(v){const d=String(v??"").replace(/[^0-9]/g,"");if(/^[6-9][0-9]{9}$/.test(d))return "91"+d;if(/^91[6-9][0-9]{9}$/.test(d))return d;return "";}
export function validateOfferInput(input,now=Date.now()){
 if(!input||typeof input!=="object")throw httpError("Offer payload is required.");
 const b=input.business||{},o=input.offer||{},name=String(b.name||"").trim(),headline=String(o.headline||"").trim(),phone=normalizeIndianWhatsApp(b.phone);
 if(name.length<2||name.length>100)throw httpError("Business name must be 2–100 characters.");
 if(!headline||headline.length>90)throw httpError("Offer headline must be 1–90 characters.");
 if(!phone)throw httpError("Enter a valid Indian WhatsApp mobile number.");
 const description=String(o.description||"").trim(),price=String(o.price||"").trim(),discount=String(o.discount||"").trim(),validity=String(o.validity||"").trim(),address=String(b.address||"").trim(),hours=String(b.hours||"").trim(),owner=String(b.owner||"").trim();
 if(description.length>1200||price.length>60||discount.length>80||validity.length>100||address.length>250||hours.length>140||owner.length>100)throw httpError("One or more offer fields exceed the allowed length.");
 const expires=o.expires_at?Date.parse(o.expires_at):now+30*86400000;
 if(!Number.isFinite(expires)||expires<=now||expires>now+90*86400000)throw httpError("Offer expiry must be within the next 90 days.");
 const template=/^[a-z0-9-]{2,64}$/.test(String(o.template_id||""))?String(o.template_id):"retail-new-stock";
 return {business:{name,owner,phone_e164:"+"+phone,address,hours},offer:{headline,description,price,discount,validity,expires_at:expires,template_id:template,template_version:1}};
}
export function normalizePayeeName(value){
 const name=String(value||"").replace(/\s+/g," ").trim();
 if(name.length<2||name.length>80||/[\u0000-\u001f\u007f]/.test(name))throw httpError("Payment payee name is not configured correctly.",503);
 return name;
}
export function createUpiPaymentUri(vpa,payeeName,amount,reference,description){
 if(!/^[A-Za-z0-9._-]{2,64}@[A-Za-z0-9.-]{2,64}$/.test(String(vpa||"")))throw httpError("Payment UPI VPA is not configured correctly.",503);
 const payee=normalizePayeeName(payeeName);
 if(!Number.isSafeInteger(amount)||amount<=0)throw httpError("Invalid INR amount.");
 if(!/^MDS-[A-F0-9]{24}$/.test(String(reference||"")))throw httpError("Invalid payment reference.");
 return "upi://pay?"+new URLSearchParams({pa:vpa,pn:payee,am:(amount/100).toFixed(2),cu:"INR",tr:reference,tn:String(description||"Marathi Design Studio").slice(0,80)}).toString().replace(/\+/g,"%20");
}
export function validateUtr(v){const n=String(v||"").trim().replace(/\s+/g,"");if(!/^\d{12}$/.test(n))throw httpError("Enter a valid 12-digit UTR/reference number.");return n;}
function json(d,s=200,h={}){return new Response(JSON.stringify(d),{status:s,headers:{...HEADERS,...h}});}
function page(body,type="text/html; charset=utf-8",extra={}){return new Response(body,{status:200,headers:{...HEADERS,"content-type":type,"cache-control":"public, max-age=30, s-maxage=30",...extra}});}
function fail(m,s=400,h={}){return json({error:m},s,h);}
function sameOrigin(req,url){const origin=req.headers.get("Origin");if(origin&&origin!==url.origin)throw httpError("Cross-origin requests are not allowed.",403);if(req.method!=="GET"&&!(req.headers.get("Content-Type")||"").toLowerCase().startsWith("application/json"))throw httpError("Content-Type must be application/json.");}
async function readBody(req,max=16384){
 const declared=Number(req.headers.get("Content-Length")||0);
 if(Number.isFinite(declared)&&declared>max)throw httpError("Request body is too large.",413);
 if(!req.body)throw httpError("Request body must be valid JSON.",400);
 const reader=req.body.getReader(),chunks=[];let total=0;
 try{
  for(;;){
   const {value,done}=await reader.read();
   if(done)break;
   total+=value.byteLength;
   if(total>max){try{await reader.cancel();}catch{}throw httpError("Request body is too large.",413);}
   chunks.push(value);
  }
 }finally{try{reader.releaseLock();}catch{}}
 const bytes=new Uint8Array(total);let offset=0;for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.byteLength;}
 let raw;try{raw=new TextDecoder("utf-8",{fatal:true}).decode(bytes);}catch{throw httpError("Request body must be valid JSON.",400);}
 try{return JSON.parse(raw);}catch{throw httpError("Request body must be valid JSON.",400);}
}
function bearer(req){const h=req.headers.get("Authorization")||"";return h.startsWith("Bearer ")?h.slice(7).trim():"";}
function equal(a,b){const x=new TextEncoder().encode(String(a||"")),y=new TextEncoder().encode(String(b||""));let diff=x.length^y.length;for(let i=0;i<Math.max(x.length,y.length);i++)diff|=(x[i]||0)^(y[i]||0);return diff===0;}
async function ownerHash(req){const token=(req.headers.get("X-Offer-Edit-Token")||bearer(req)).toLowerCase();if(!/^[a-f0-9]{64}$/.test(token))throw httpError("Owner token is missing or invalid.",403);return sha256Hex(token);}
async function audit(env,actor,action,type,id,details={}){await env.DB.prepare("INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) VALUES(?,?,?,?,?,?,?)").bind(randomHex(),actor,action,type,id,JSON.stringify(details),Date.now()).run();}
async function limitIdentity(env,identity,scope,max,span=60000){
 if(!env.RATE_LIMIT_SALT)throw new Error("Rate limiting is not configured.");
 const key=await sha256Hex(env.RATE_LIMIT_SALT+":"+identity+":"+scope),now=Date.now(),window=Math.floor(now/span)*span;
 const hit=await env.DB.prepare("INSERT INTO rate_limit_buckets(key_hash,window_start,hits,expires_at) VALUES(?,?,1,?) ON CONFLICT(key_hash,window_start) DO UPDATE SET hits=hits+1 RETURNING hits").bind(key,window,now+span*2).first();
 await env.DB.prepare("DELETE FROM rate_limit_buckets WHERE expires_at<?").bind(now).run();if(Number(hit?.hits||0)>max)throw httpError("Too many requests. Please try again shortly.",429);
}
async function limit(req,env,scope,max,span=60000){
 const ip=req.headers.get("CF-Connecting-IP")||"unknown";
 await limitIdentity(env,"ip:"+ip,scope,max,span);
}
async function notifyTelegram(env,text){
 const token=String(env?.TELEGRAM_BOT_TOKEN||"").trim(),chat=String(env?.TELEGRAM_CHAT_ID||"").trim();
 if(!token||!chat){try{console.log(JSON.stringify({event:"telegram.skipped",reason:"config_missing"}));}catch{}return false;}
 try{
  const response=await fetch("https://api.telegram.org/bot"+encodeURIComponent(token)+"/sendMessage",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({chat_id:chat,text,disable_web_page_preview:true})});
  if(!response.ok){try{console.log(JSON.stringify({event:"telegram.failed",status:response.status}));}catch{}return false;}
  return true;
 }catch(error){try{console.log(JSON.stringify({event:"telegram.failed",name:String(error?.name||"Error")}));}catch{}return false;}
}
function paymentIntent(order,cfg,reused){
 const amount=Number(order.amount_paise),uri=createUpiPaymentUri(cfg.vpa,cfg.payeeName,amount,order.payment_ref,order.description||"Marathi Design Studio");
 return {payment_ref:order.payment_ref,amount_paise:amount,base_amount_paise:Number(order.amount_base_paise||Math.max(0,amount-Number(order.paise_suffix||0))),paise_suffix:Number(order.paise_suffix||0),currency:"INR",upi_uri:uri,upi_vpa:cfg.vpa,payee_name:cfg.payeeName,status:"pending",utr_submitted:Boolean(order.utr),validity_days:Number(order.validity_days),expires_at:orderExpiresAt(order),...(reused?{reused:true}:{})};
}
async function getOffer(env,slug){return env.DB.prepare("SELECT o.*,b.name AS business_name,b.owner_name,b.phone_e164,b.address,b.operating_hours FROM offers o JOIN businesses b ON b.id=o.business_id WHERE o.slug=?").bind(slug).first();}
async function isActive(env,row){if(!row||row.state!=="published")return false;if(Number(row.expires_at)<=Date.now()){await env.DB.prepare("UPDATE offers SET state='expired',updated_at=? WHERE id=? AND state='published'").bind(Date.now(),row.id).run();return false;}return true;}
function wa(row,origin){const n=String(row.phone_e164||"").replace(/[^0-9]/g,"");return n?"https://wa.me/"+n+"?text="+encodeURIComponent("नमस्कार, "+row.business_name+" यांची ऑफर पाहिली: "+origin+"/o/"+row.slug):"";}
export function createOfferQrSvg(value){
 const data=String(value||"");
 if(!data||data.length>2048)throw httpError("QR payload must contain 1–2048 characters.");
 const code=qrcode(0,"M");
 code.addData(data,"Byte");
 code.make();
 return code.createSvgTag({cellSize:5,margin:20,alt:"Scan to open this offer",title:"Marathi Design Studio offer QR"});
}
function clipText(value,max){const s=String(value||"").replace(/\s+/g," ").trim();return s.length>max?s.slice(0,max-1).trimEnd()+"…":s;}
export function posterSvg(row,origin){
 const name=escapeHtml(clipText(row.business_name,32));
 const headline=escapeHtml(clipText(row.headline,32));
 const lines=String(row.description||"").split("\n").map((v)=>v.trim()).filter(Boolean).slice(0,3).map((v,i)=>'<text x="540" y="'+(560+i*52)+'" text-anchor="middle" font-size="33" fill="#4a574e">'+escapeHtml(clipText(v,46))+'</text>').join("");
 const value=escapeHtml(clipText(row.price_text||row.discount_text||"",22));
 const validity=escapeHtml(clipText(row.validity_text,42));
 const font="font-family=\"'Noto Sans Devanagari','Nirmala UI','Mangal',system-ui,sans-serif\"";
 return '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1080" viewBox="0 0 1080 1080">'
  +'<rect width="1080" height="1080" fill="#F7F0E4"/>'
  +'<rect x="36" y="36" width="1008" height="1008" rx="40" fill="#FFFAF1" stroke="#DCE3D8" stroke-width="2"/>'
  +'<path d="M36 76a40 40 0 0 1 40-40h928a40 40 0 0 1 40 40v22H36z" fill="#B94D35"/>'
  +'<text x="540" y="196" text-anchor="middle" font-size="50" font-weight="700" fill="#26372E" '+font+'>'+name+'</text>'
  +'<rect x="465" y="232" width="150" height="7" rx="3.5" fill="#E7B85B"/>'
  +'<text x="540" y="404" text-anchor="middle" font-size="74" font-weight="900" fill="#26372E" '+font+'>'+headline+'</text>'
  +lines
  +(value?'<rect x="315" y="700" width="450" height="118" rx="18" fill="#B94D35"/><text x="540" y="778" text-anchor="middle" font-size="54" font-weight="900" fill="#FFFAF1" '+font+'>'+value+'</text>':"")
  +(validity?'<text x="540" y="884" text-anchor="middle" font-size="30" fill="#6C746B" '+font+'>'+validity+'</text>':"")
  +'<text x="540" y="952" text-anchor="middle" font-size="22" fill="#8a9187" '+font+'>मराठी डिझाईन स्टुडिओ · ऑफर पेजवर QR स्कॅन करा</text>'
  +'</svg>';
}
export function offerHtml(row,url){
 const origin=url.origin,poster=origin+"/o/"+row.slug+"/poster.svg",qr=origin+"/o/"+row.slug+"/qr.svg",whatsapp=wa(row,origin),expiry=escapeHtml(new Date(Number(row.expires_at)).toLocaleDateString("mr-IN",{day:"numeric",month:"long",year:"numeric",timeZone:"Asia/Kolkata"}));
 const business=escapeHtml(row.business_name),headline=escapeHtml(row.headline),description=escapeHtml(row.description),address=escapeHtml(row.address),hours=escapeHtml(row.operating_hours),price=escapeHtml(row.price_text),discount=escapeHtml(row.discount_text),safeUrl=escapeHtml(url.href),safePoster=escapeHtml(poster),safeQr=escapeHtml(qr);
 const phoneRaw=String(row.phone_e164||"").trim();
 const phoneDisplay=phoneRaw.replace(/^\+91/,"+91 ").replace(/(\d{5})(\d{5})$/,"$1 $2");
 const validity=escapeHtml(row.validity_text||"")||expiry;
 const css="body{margin:0;background:#F7F0E4;color:#26372E;font:16px 'Noto Sans Devanagari','Nirmala UI',system-ui,sans-serif}.wrap{max-width:720px;margin:auto;padding:16px}.card{background:#FFFAF1;border:1px solid #DCE3D8;border-radius:20px;overflow:hidden;box-shadow:0 12px 30px #26372e14}.poster{width:100%;display:block;background:#F7F0E4}.body{padding:20px}h1{font-size:25px;line-height:1.4;margin:0 0 6px}h2{font-size:19px;line-height:1.5;margin:0 0 10px;font-weight:700}.muted{color:#6C746B;line-height:1.7;font-size:14px;margin:6px 0;overflow-wrap:anywhere}.price{font-size:26px;font-weight:900;color:#B94D35;margin:14px 0}.contact{display:grid;gap:6px;margin:14px 0;padding:12px 14px;border:1px solid #DCE3D8;border-radius:14px;background:#F7F0E4;font-size:14px}.contact a{color:#26372E;font-weight:700;text-decoration:none}.contact strong{color:#6C746B;font-weight:700;font-size:13px}.actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:16px 0}.actions a,.actions button{border:0;border-radius:12px;padding:13px 10px;text-align:center;text-decoration:none;font-weight:700;background:#B94D35;color:#fff;font-size:15px;font-family:inherit;cursor:pointer}.actions .wa{background:#287B57}.actions .light{background:#F1EADD;color:#26372E;border:1px solid #DCE3D8}.qr-panel{display:flex;align-items:center;gap:16px;flex-wrap:wrap;padding:14px;margin-top:16px;border:1px solid #DCE3D8;border-radius:14px;background:#F7F0E4}.qr-panel img{width:150px;height:150px;max-width:42%;background:#fff;border:8px solid #fff;border-radius:10px}.qr-panel strong{display:block;margin-bottom:6px}.qr-panel a{display:inline-block;margin-top:8px;padding:9px 13px;border-radius:10px;background:#26372E;color:#fff;text-decoration:none;font-weight:700;font-size:14px}.foot{text-align:center;color:#6C746B;font-size:13px;padding:18px}.foot a{color:#B94D35;font-weight:700}";
 return '<!doctype html><html lang="mr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+headline+' | '+business+'</title><meta name="description" content="'+description.slice(0,240)+'"><meta property="og:type" content="website"><meta property="og:title" content="'+headline+'"><meta property="og:description" content="'+description.slice(0,240)+'"><meta property="og:url" content="'+safeUrl+'"><meta property="og:image" content="'+safePoster+'"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="'+headline+'"><meta name="twitter:image" content="'+safePoster+'"><style>'+css+'</style></head><body><main class="wrap"><article class="card"><img class="poster" src="'+safePoster+'" alt="'+headline+'"><div class="body"><h1>'+business+'</h1><h2>'+headline+'</h2>'+(description?'<p class="muted">'+description.replace(/\n/g,"<br>")+'</p>':"")+(discount||price?'<p class="price">'+[discount,price].filter(Boolean).join(" · ")+'</p>':"")+'<div class="contact">'+(phoneRaw?'<div><strong>फोन</strong> <a href="tel:'+escapeHtml(phoneRaw)+'">'+escapeHtml(phoneDisplay)+'</a></div>':'')+(address?'<div><strong>पत्ता</strong> <span>'+address+'</span></div>':'')+(hours?'<div><strong>वेळ</strong> <span>'+hours+'</span></div>':'')+'<div><strong>वैधता</strong> <span>'+validity+'</span></div></div><div class="qr-panel"><img src="'+safeQr+'" alt="ऑफर उघडण्यासाठी QR कोड"><div><strong>QR स्कॅन करून ऑफर उघडा</strong><p class="muted">मोबाईल कॅमेऱ्याने स्कॅन करा किंवा QR डाउनलोड करा.</p><a href="'+safeQr+'" download="marathi-offer-'+row.slug+'-qr.svg">QR डाउनलोड</a></div></div><div class="actions">'+(whatsapp?'<a class="wa" data-event="whatsapp_click" href="'+escapeHtml(whatsapp)+'" rel="noopener">WhatsApp चौकशी</a>':'')+'<button class="light" data-copy type="button">लिंक कॉपी</button><button class="light" data-share type="button">शेअर</button><a class="light" href="'+safePoster+'" download="marathi-offer-'+row.slug+'.svg">पोस्टर डाउनलोड</a></div></div></article><p class="foot">तुमच्या व्यवसायासाठी असे मराठी पोस्टर तयार करा · <a href="/">Marathi Design Studio</a></p></main><script type="module" src="/js/offer-page.mjs"></script></body></html>';
}
async function createOffer(req,env,url){
 await limit(req,env,"offer-create",8,3600000);
 const input=await readBody(req),token=String(input.owner_token||"").toLowerCase();
 if(!/^[a-f0-9]{64}$/.test(token))throw httpError("A random 32-byte owner token is required.");
 const valid=validateOfferInput(input),now=Date.now(),idem=req.headers.get("Idempotency-Key");
 if(idem&&!/^[a-f0-9-]{16,80}$/i.test(idem))throw httpError("Invalid Idempotency-Key.");
 const digest=await sha256Hex(token);
 // Fingerprint canonical validated fields, not raw JSON key order or whitespace.
 // An omitted expiry stays null so retries of the default 30-day offer remain stable.
 const fingerprintOffer={...valid.offer,expires_at:input.offer?.expires_at?valid.offer.expires_at:null};
 const fingerprint=await sha256Hex(JSON.stringify({
  schema_version:1,owner_token_hash:digest,business:valid.business,offer:fingerprintOffer
 }));
 if(idem){
  const old=await env.DB.prepare("SELECT response_json,request_fingerprint_hash FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=? AND expires_at>?").bind(idem,now).first();
  if(old){
   if(!old.request_fingerprint_hash||!equal(old.request_fingerprint_hash,fingerprint))return fail("This idempotency key is already bound to a different or legacy request. Use a new key.",409);
   const cached=JSON.parse(old.response_json);
   if(cached?.state==="reserved")return fail("Offer creation is already in progress. Retry with the same idempotency key.",409);
   return json(cached);
  }
 }
 const count=await env.DB.prepare("SELECT COUNT(*) AS count FROM offers o JOIN businesses b ON b.id=o.business_id WHERE b.phone_e164=? AND o.state='published' AND o.expires_at>?").bind(valid.business.phone_e164,now).first();
 const pro=await env.DB.prepare("SELECT 1 AS pro FROM payment_entitlements e JOIN payment_orders p ON p.id=e.payment_order_id WHERE p.business_id IN (SELECT id FROM businesses WHERE phone_e164=?) AND e.status='active' AND e.expires_at>? LIMIT 1").bind(valid.business.phone_e164,now).first();
 if(Number(count?.count||0)>=(pro?20:3))throw httpError("This business has reached its active offer limit.");
 const id=randomHex(),businessId=randomHex(),slug=randomHex(16);
 const content={schema_version:1,template_id:valid.offer.template_id,template_version:1,business:valid.business,offer:valid.offer,poster:{schema_version:1,kind:"generated_svg",uploaded_image:false}};
 const result={slug,url:url.origin+"/o/"+slug,poster_url:url.origin+"/o/"+slug+"/poster.svg",expires_at:valid.offer.expires_at,storage:"generated-svg"};
 const statements=[];
 if(idem)statements.push(env.DB.prepare("INSERT INTO idempotency_keys(scope,idempotency_key,resource_id,request_fingerprint_hash,response_json,created_at,expires_at) VALUES('offer.create',?,?,?,'{\"state\":\"reserved\"}',?,?) ON CONFLICT(scope,idempotency_key) DO UPDATE SET resource_id=excluded.resource_id,request_fingerprint_hash=excluded.request_fingerprint_hash,response_json=excluded.response_json,created_at=excluded.created_at,expires_at=excluded.expires_at WHERE idempotency_keys.expires_at<=excluded.created_at").bind(idem,id,fingerprint,now,now+86400000));
 statements.push(env.DB.prepare(idem
  ?"INSERT INTO businesses(id,name,owner_name,phone_e164,address,operating_hours,created_at,updated_at) SELECT ?,?,?,?,?,?,?,? WHERE EXISTS(SELECT 1 FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=? AND resource_id=? AND request_fingerprint_hash=? AND response_json='{\"state\":\"reserved\"}')"
  :"INSERT INTO businesses(id,name,owner_name,phone_e164,address,operating_hours,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)"
 ).bind(...[businessId,valid.business.name,valid.business.owner,valid.business.phone_e164,valid.business.address,valid.business.hours,now,now,...(idem?[idem,id,fingerprint]:[])]));
 statements.push(env.DB.prepare(idem
  ?"INSERT INTO offers(id,business_id,slug,state,headline,description,price_text,discount_text,validity_text,template_id,template_version,schema_version,content_json,edit_token_hash,expires_at,published_at,updated_at,version) SELECT ?,?,?,'published',?,?,?,?,?,?,?,1,?,?,?,?,?,1 WHERE EXISTS(SELECT 1 FROM businesses WHERE id=?)"
  :"INSERT INTO offers(id,business_id,slug,state,headline,description,price_text,discount_text,validity_text,template_id,template_version,schema_version,content_json,edit_token_hash,expires_at,published_at,updated_at,version) VALUES(?,?,?,'published',?,?,?,?,?,?,?,1,?,?,?,?,?,1)"
 ).bind(id,businessId,slug,valid.offer.headline,valid.offer.description,valid.offer.price,valid.offer.discount,valid.offer.validity,valid.offer.template_id,1,JSON.stringify(content),digest,valid.offer.expires_at,now,now,...(idem?[businessId]:[])));
 statements.push(env.DB.prepare(idem
  ?"INSERT INTO offer_assets(id,offer_id,asset_type,storage_kind,mime_type,created_at) SELECT ?,?,?,'generated','image/svg+xml',? WHERE EXISTS(SELECT 1 FROM offers WHERE id=?)"
  :"INSERT INTO offer_assets(id,offer_id,asset_type,storage_kind,mime_type,created_at) VALUES(?,?,?,'generated','image/svg+xml',?)"
 ).bind(randomHex(),id,"poster_svg",now,...(idem?[id]:[])));
 statements.push(env.DB.prepare(idem
  ?"INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) SELECT ?,?,?,?,?,?,? WHERE EXISTS(SELECT 1 FROM offers WHERE id=?)"
  :"INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) VALUES(?,?,?,?,?,?,?)"
 ).bind(randomHex(),"merchant","offer.published","offer",id,JSON.stringify({slug}),now,...(idem?[id]:[])));
 if(idem)statements.push(env.DB.prepare("UPDATE idempotency_keys SET response_json=?,expires_at=? WHERE scope='offer.create' AND idempotency_key=? AND resource_id=? AND request_fingerprint_hash=? AND response_json='{\"state\":\"reserved\"}'").bind(JSON.stringify(result),now+86400000,idem,id,fingerprint));
 const written=await env.DB.batch(statements);
 if(idem&&Number(written[1]?.meta?.changes||0)!==1){
  const existing=await env.DB.prepare("SELECT response_json,request_fingerprint_hash FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=? AND expires_at>?").bind(idem,now).first();
  if(existing){
   if(!existing.request_fingerprint_hash||!equal(existing.request_fingerprint_hash,fingerprint))return fail("This idempotency key is already bound to a different or legacy request. Use a new key.",409);
   const cached=JSON.parse(existing.response_json);
   if(cached?.state!=="reserved")return json(cached);
   return fail("Offer creation is already in progress. Retry with the same idempotency key.",409);
  }
  return fail("Offer creation could not claim its idempotency key. Retry with the same key.",409);
 }
 return json(result,201);
}
async function updateOffer(req,env,slug){
 const row=await getOffer(env,slug);if(!row)return fail("Offer not found.",404);
 if(!equal(await ownerHash(req),row.edit_token_hash))return fail("Owner token is invalid.",403);
 await limit(req,env,"offer-update:"+slug,30);
 const v=validateOfferInput(await readBody(req)),now=Date.now(),content={schema_version:1,template_id:v.offer.template_id,template_version:1,business:v.business,offer:v.offer,poster:{schema_version:1,kind:"generated_svg",uploaded_image:false}};
 await env.DB.batch([
  env.DB.prepare("UPDATE businesses SET name=?,owner_name=?,phone_e164=?,address=?,operating_hours=?,updated_at=? WHERE id=?").bind(v.business.name,v.business.owner,v.business.phone_e164,v.business.address,v.business.hours,now,row.business_id),
  env.DB.prepare("UPDATE offers SET headline=?,description=?,price_text=?,discount_text=?,validity_text=?,template_id=?,content_json=?,expires_at=?,updated_at=?,version=version+1,state='published' WHERE id=?").bind(v.offer.headline,v.offer.description,v.offer.price,v.offer.discount,v.offer.validity,v.offer.template_id,JSON.stringify(content),v.offer.expires_at,now,row.id),
  env.DB.prepare("INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) VALUES(?,?,?,?,?,?,?)").bind(randomHex(),"merchant","offer.updated","offer",row.id,JSON.stringify({version:Number(row.version)+1}),now)
 ]);
 return json({slug,url:new URL("/o/"+slug,req.url).href,expires_at:v.offer.expires_at,state:"published"});
}
async function ownerAction(req,env,slug,action){
 const row=await getOffer(env,slug);if(!row)return fail("Offer not found.",404);
 if(!equal(await ownerHash(req),row.edit_token_hash))return fail("Owner token is invalid.",403);
 const now=Date.now();
 if(action==="disable"){await env.DB.prepare("UPDATE offers SET state='disabled',updated_at=?,version=version+1 WHERE id=?").bind(now,row.id).run();await audit(env,"merchant","offer.disabled","offer",row.id);return json({slug,state:"disabled"});}
 await env.DB.batch([
  env.DB.prepare("DELETE FROM offers WHERE id=?").bind(row.id),
  env.DB.prepare("DELETE FROM businesses WHERE id=?").bind(row.business_id),
  env.DB.prepare("INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) VALUES(?,?,?,?,?,?,?)").bind(randomHex(),"merchant","offer.deleted","offer",row.id,"{}",now)
 ]);
 return json({slug,state:"deleted"});
}
const SITE_EVENTS=new Set(["studio_open","export_success","share_click"]);
const SITE_STUDIOS=new Set(["quote","biodata","invitation","business"]);
const SITE_SOURCES=new Set(["direct","search","social","qr","whatsapp","referral","other"]);
// Keep this list equal to CAMPAIGNS in js/core/campaigns.mjs; a unit test checks it.
export const SITE_CAMPAIGN_NAMES=["shop_counter","salon_counter","tiffin_box","wedding_service","biodata_desk","general"];
const SITE_CAMPAIGNS=new Set(SITE_CAMPAIGN_NAMES);
const SITE_EVENT_KEYS=new Set(["name","studio","source","campaign"]);
function noContent(){return new Response(null,{status:204,headers:{...HEADERS,"cache-control":"no-store"}});}
async function recordSiteEvent(req,env){
 await limit(req,env,"site-event",120);
 const body=await readBody(req,1024);
 if(!body||typeof body!=="object"||Array.isArray(body))throw httpError("Event payload must be one object.",400);
 for(const key of Object.keys(body))if(!SITE_EVENT_KEYS.has(key))throw httpError("Unsupported event field.",400);
 const name=String(body.name||"");
 if(!SITE_EVENTS.has(name))throw httpError("Unsupported event name.",400);
 const studio=body.studio===undefined?"":String(body.studio);
 if(studio&&!SITE_STUDIOS.has(studio))throw httpError("Unsupported studio.",400);
 const source=SITE_SOURCES.has(String(body.source||""))?String(body.source):"other";
 const campaign=SITE_CAMPAIGNS.has(String(body.campaign||""))?String(body.campaign):"other";
 const day=new Date().toISOString().slice(0,10);
 try{
  await env.DB.prepare("INSERT INTO growth_event_daily(day,event,studio,source,campaign,count,updated_at) VALUES(?,?,?,?,?,1,?) ON CONFLICT(day,event,studio,source,campaign) DO UPDATE SET count=count+1,updated_at=excluded.updated_at").bind(day,name,studio,source,campaign,Date.now()).run();
 }catch(error){
  // Counting is optional. A missing table or a busy database must never reach the visitor.
  try{console.log(JSON.stringify({event:"growth.counter.skipped",name:String(error?.name||"Error")}));}catch{}
  return noContent();
 }
 return noContent();
}
async function adminEvents(req,env){
 const denied=await requireAdminSession(req,env);if(denied)return denied;
 const now=Date.now(),from=new Date(now-29*86400000).toISOString().slice(0,10),to=new Date(now).toISOString().slice(0,10);
 let rows=[];
 try{
  const result=await env.DB.prepare("SELECT event,studio,source,campaign,SUM(count) AS total FROM growth_event_daily WHERE day>=? AND day<=? GROUP BY event,studio,source,campaign ORDER BY total DESC").bind(from,to).all();
  rows=result.results||[];
 }catch{
  return json({window_days:30,from,to,has_data:false,totals:{},rows:[],note:"Event counters are not available in this environment."},200);
 }
 const totals={};
 for(const row of rows)totals[row.event]=(totals[row.event]||0)+Number(row.total||0);
 return json({window_days:30,from,to,has_data:rows.length>0,totals,rows:rows.map(row=>({event:row.event,studio:row.studio,source:row.source,campaign:row.campaign,count:Number(row.total||0)})),note:rows.length?null:"No events counted in this window. No data is not the same as zero."},200);
}
async function recordEvent(req,env,slug){
 const row=await getOffer(env,slug);if(!(await isActive(env,row)))return fail("Offer is not active.",410);
 await limit(req,env,"offer-event:"+slug,60);
 const item=await readBody(req,2048);if(!EVENTS.has(item.event_type))throw httpError("Unsupported offer event type.");
 await env.ANALYTICS_QUEUE.send({event_id:randomHex(),offer_id:row.id,event_type:item.event_type,event_day:new Date().toISOString().slice(0,10)});
 return json({accepted:true},202);
}
async function allocatePaiseSuffix(env,base,now){
 const stmt=env.DB.prepare("SELECT paise_suffix FROM payment_orders WHERE COALESCE(amount_base_paise,amount_paise)=? AND paise_suffix BETWEEN 1 AND ? AND status='pending' AND COALESCE(expires_at,created_at+?)+?>?").bind(base,PAISE_SUFFIX_MAX,LEGACY_PAYMENT_ORDER_TTL_MS,PAYMENT_SUFFIX_RESERVATION_MS,now);
 const result=typeof stmt.all==="function"?await stmt.all():{results:[]};
 const used=new Set((result.results||[]).map(r=>Number(r.paise_suffix)));
 for(let suffix=1;suffix<=PAISE_SUFFIX_MAX;suffix++)if(!used.has(suffix))return suffix;
 return null;
}
async function createPayment(req,env,slug){
 const row=await getOffer(env,slug);if(!row)return fail("Offer not found.",404);
 if(!equal(await ownerHash(req),row.edit_token_hash))return fail("Owner token is invalid.",403);
 if(!paymentsEnabled(env))return fail(PAYMENTS_DISABLED_MR,503);
 const cfgError=paymentConfigError(env);if(cfgError)return fail(cfgError.message,503);
 const cfg=paymentConfig(env);
 const input=await readBody(req,2048),plan=PLANS[input.plan_code];if(!plan)throw httpError("Unknown plan.");
 await limit(req,env,"payment-create:"+slug,6,3600000);
 await limitIdentity(env,"business:"+row.business_id,"payment-create-business",8,3600000);
 const now=Date.now();
 const existing=await env.DB.prepare("SELECT id,payment_ref,business_id,offer_id,plan_code,amount_paise,amount_base_paise,paise_suffix,description,validity_days,status,created_at,expires_at,utr FROM payment_orders WHERE business_id=? AND offer_id=? AND plan_code=? AND status='pending' ORDER BY created_at DESC LIMIT 1").bind(row.business_id,row.id,input.plan_code).first();
 if(existing&&!isOrderExpired(existing,now))return json(paymentIntent(existing,cfg,true),200);
 const open=await env.DB.prepare("SELECT COUNT(*) AS count FROM payment_orders WHERE business_id=? AND status='pending' AND COALESCE(expires_at,created_at+?)>?").bind(row.business_id,LEGACY_PAYMENT_ORDER_TTL_MS,now).first();
 if(Number(open?.count||0)>=MAX_OPEN_PAYMENT_ORDERS)throw httpError("Too many open payment orders. Complete an existing payment or wait for it to expire.",429);
 for(let attempt=0;attempt<3;attempt++){
  const suffix=await allocatePaiseSuffix(env,plan.amount,now);
  if(suffix===null)return fail(PAYMENT_POOL_EXHAUSTED_MR,503);
  const total=plan.amount+suffix,reference="MDS-"+randomHex(12).toUpperCase(),description="Marathi Design Studio "+plan.label,expiresAt=now+PAYMENT_ORDER_TTL_MS;
  const uri=createUpiPaymentUri(cfg.vpa,cfg.payeeName,total,reference,description);
  const written=await env.DB.batch([
   env.DB.prepare("INSERT INTO payment_orders(id,payment_ref,business_id,offer_id,plan_code,amount_paise,currency,status,description,validity_days,created_at,expires_at,amount_base_paise,paise_suffix) SELECT ?,?,?,?,?,?,'INR','pending',?,?,?,?,?,? WHERE NOT EXISTS(SELECT 1 FROM payment_orders WHERE business_id=? AND offer_id=? AND plan_code=? AND status='pending' AND COALESCE(expires_at,created_at+?)>?) AND NOT EXISTS(SELECT 1 FROM payment_orders WHERE COALESCE(amount_base_paise,amount_paise)=? AND paise_suffix=? AND status='pending' AND COALESCE(expires_at,created_at+?)+?>?)").bind(randomHex(),reference,row.business_id,row.id,input.plan_code,total,description,plan.days,now,expiresAt,plan.amount,suffix,row.business_id,row.id,input.plan_code,LEGACY_PAYMENT_ORDER_TTL_MS,now,plan.amount,suffix,LEGACY_PAYMENT_ORDER_TTL_MS,PAYMENT_SUFFIX_RESERVATION_MS,now),
   env.DB.prepare("INSERT INTO payment_events(id,payment_order_id,event_type,actor,note,created_at) SELECT ?,id,'created','merchant','UPI intent created; awaiting customer payment and owner verification',? FROM payment_orders WHERE payment_ref=?").bind(randomHex(),now,reference),
   env.DB.prepare("INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) SELECT ?,?,?,?,?,?,? WHERE EXISTS(SELECT 1 FROM payment_orders WHERE payment_ref=?)").bind(randomHex(),"merchant","payment.created","payment_order",reference,JSON.stringify({plan_code:input.plan_code,amount_paise:total,amount_base_paise:plan.amount,paise_suffix:suffix}),now,reference)
  ]);
  if(Number(written[0]?.meta?.changes||0)!==1){
   const raced=await env.DB.prepare("SELECT id,payment_ref,business_id,offer_id,plan_code,amount_paise,amount_base_paise,paise_suffix,description,validity_days,status,created_at,expires_at,utr FROM payment_orders WHERE business_id=? AND offer_id=? AND plan_code=? AND status='pending' ORDER BY created_at DESC LIMIT 1").bind(row.business_id,row.id,input.plan_code).first();
   if(raced&&!isOrderExpired(raced,now))return json(paymentIntent(raced,cfg,true),200);
   continue;
  }
  return json({payment_ref:reference,amount_paise:total,base_amount_paise:plan.amount,paise_suffix:suffix,currency:"INR",upi_uri:uri,upi_vpa:cfg.vpa,payee_name:cfg.payeeName,status:"pending",utr_submitted:false,validity_days:plan.days,created_at:now,expires_at:expiresAt},201);
 }
 return fail("Payment order could not be created. Please retry.",409);
}
async function submitUtr(req,env,ref){
 await limit(req,env,"utr-submit:"+ref,5,3600000);
 const input=await readBody(req,2048),utr=validateUtr(input.utr),now=Date.now(),url=new URL(req.url),order=await env.DB.prepare("SELECT id,payment_ref,status,utr,amount_paise,business_id,created_at,expires_at FROM payment_orders WHERE payment_ref=?").bind(ref).first();
 if(!order)return fail("Payment reference not found.",404);
 if(order.status!=="pending"||order.utr)return fail("UTR already submitted or order is not pending.",409);
 const reused=await env.DB.prepare("SELECT 1 AS used FROM payment_orders WHERE utr_normalized=? AND payment_ref<>? LIMIT 1").bind(utr,ref).first();
 if(reused)return fail("This UTR is already recorded on another payment order.",409);
 const changed=await env.DB.batch([
  env.DB.prepare("UPDATE payment_orders SET utr=?,utr_normalized=?,utr_submitted_at=? WHERE payment_ref=? AND status='pending' AND utr IS NULL AND NOT EXISTS(SELECT 1 FROM payment_orders WHERE utr_normalized=? AND payment_ref<>?)").bind(String(input.utr).trim(),utr,now,ref,utr,ref),
  env.DB.prepare("INSERT INTO payment_events(id,payment_order_id,event_type,actor,note,created_at) SELECT ?,id,'utr_submitted','merchant','Customer-submitted UTR; not verified by bank statement.',? FROM payment_orders WHERE payment_ref=? AND status='pending' AND utr_normalized=? AND utr_submitted_at=?").bind(randomHex(),now,ref,utr,now),
  env.DB.prepare("INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) SELECT ?,'merchant','payment.utr_submitted','payment_order',?,'{}',? WHERE EXISTS(SELECT 1 FROM payment_orders WHERE payment_ref=? AND utr_normalized=? AND status='pending' AND utr_submitted_at=?)").bind(randomHex(),ref,now,ref,utr,now)
 ]);
 if(Number(changed[0]?.meta?.changes||0)!==1)return fail("Payment order has already changed or this UTR was already used.",409);
 try{
  const expired=isOrderExpired(order,now),base=String(env.APP_ORIGIN||url.origin).replace(/\/$/,""),amount=Number(order.amount_paise||0);
  const message=["New UPI payment UTR submitted","Order: "+ref,"Amount: INR "+(amount/100).toFixed(2),"UTR: "+utr,"Order state: "+(expired?"EXPIRED, UTR submitted":"PENDING, UTR submitted"),"Admin: "+base+"/owner"].join("\n");
  await notifyTelegram(env,message);
 }catch(error){try{console.log(JSON.stringify({event:"telegram.failed",name:String(error?.name||"Error")}));}catch{}}
 return json({payment_ref:ref,status:"pending",message:"UTR submitted. Payment remains pending until the account owner verifies the credit independently."},202);
}
async function paymentStatus(req,env,ref){
 await limit(req,env,"payment-status:"+ref,60,60000);
 const order=await env.DB.prepare("SELECT id,payment_ref,business_id,offer_id,plan_code,amount_paise,amount_base_paise,paise_suffix,currency,status,description,validity_days,utr,utr_submitted_at,created_at,expires_at,verified_at,verified_by,late_approved_at,reversed_at,reversal_note FROM payment_orders WHERE payment_ref=?").bind(ref).first();
 if(!order)return fail("Payment reference not found.",404);
 const now=Date.now(),state=orderPublicState(order,now);
 let rejectionReason=null;
 if(order.status==="rejected"){
  const event=await env.DB.prepare("SELECT note FROM payment_events WHERE payment_order_id=? AND event_type='rejected' ORDER BY created_at DESC LIMIT 1").bind(order.id).first();
  rejectionReason=event?.note||null;
 }
 return json({payment_ref:order.payment_ref,status:order.status,state,status_label:state.replaceAll("_"," ").toUpperCase(),amount_paise:Number(order.amount_paise),base_amount_paise:Number(order.amount_base_paise||0)||null,paise_suffix:Number(order.paise_suffix||0)||null,currency:order.currency,plan_code:order.plan_code,description:order.description,validity_days:Number(order.validity_days),created_at:Number(order.created_at),expires_at:orderExpiresAt(order),utr_submitted:Boolean(order.utr),utr_submitted_at:order.utr_submitted_at||null,verified_at:order.verified_at||null,late_approved_at:order.late_approved_at||null,reversed_at:order.reversed_at||null,reversal_note:order.reversal_note||null,rejection_reason:rejectionReason,support_url:String(env.PAYMENT_SUPPORT_URL||"").trim()||null});
}
const ADMIN_SESSION_TTL_MS=15*60*1000;
async function adminSessionLogin(req,env){
 if(!env.ADMIN_VERIFICATION_TOKEN)return fail("Owner verification is not configured.",503);
 await limit(req,env,"admin-login",5,15*60*1000);
 if(!equal(bearer(req),env.ADMIN_VERIFICATION_TOKEN))return fail("Owner authorization required.",403);
 const now=Date.now(),sessionToken=randomHex(32),sessionHash=await sha256Hex(sessionToken),expiresAt=now+ADMIN_SESSION_TTL_MS;
 await env.DB.prepare("INSERT INTO admin_sessions(session_hash,created_at,expires_at,revoked_at) VALUES(?,?,?,NULL)").bind(sessionHash,now,expiresAt).run();
 await audit(env,"owner","admin.session.created","admin_session",sessionHash,{expires_at:expiresAt});
 return json({session_token:sessionToken,expires_at:expiresAt},201);
}
async function requireAdminSession(req,env){
 const sessionToken=bearer(req);
 if(!/^[a-f0-9]{64}$/i.test(sessionToken))return fail("Owner session expired or invalid. Please sign in again.",403);
 const sessionHash=await sha256Hex(sessionToken),now=Date.now();
 const active=await env.DB.prepare("SELECT 1 AS active FROM admin_sessions WHERE session_hash=? AND revoked_at IS NULL AND expires_at>?").bind(sessionHash,now).first();
 return active?null:fail("Owner session expired or invalid. Please sign in again.",403);
}
async function adminSessionLogout(req,env){
 const denied=await requireAdminSession(req,env);if(denied)return denied;
 const sessionHash=await sha256Hex(bearer(req)),now=Date.now();
 const result=await env.DB.prepare("UPDATE admin_sessions SET revoked_at=? WHERE session_hash=? AND revoked_at IS NULL AND expires_at>?").bind(now,sessionHash,now).run();
 if(Number(result.meta?.changes||0)!==1)return fail("Owner session is already expired or revoked.",403);
 await audit(env,"owner","admin.session.revoked","admin_session",sessionHash);
 return json({status:"logged_out"});
}
async function adminPayments(req,env,url){
 const denied=await requireAdminSession(req,env);if(denied)return denied;
 await limit(req,env,"admin-payments",120,60000);
 const status=String(url.searchParams.get("status")||"pending");
 if(!["pending","verified","rejected","reversed","all"].includes(status))return fail("Invalid payment status filter.",400);
 const result=await env.DB.prepare("SELECT p.payment_ref,p.plan_code,p.amount_paise,p.currency,p.status,p.description,p.utr,p.utr_submitted_at,p.created_at,p.expires_at,p.late_approved_at,p.verified_at,p.reversed_at,p.reversal_note,p.validity_days,b.name AS business_name,b.phone_e164,o.slug,o.headline FROM payment_orders p LEFT JOIN businesses b ON b.id=p.business_id LEFT JOIN offers o ON o.id=p.offer_id WHERE (?='all' OR p.status=?) ORDER BY CASE WHEN p.status='pending' AND p.utr IS NOT NULL THEN 0 WHEN p.status='pending' THEN 1 ELSE 2 END, CASE WHEN p.status='pending' AND p.utr IS NOT NULL THEN COALESCE(p.utr_submitted_at,p.created_at) ELSE -p.created_at END ASC LIMIT 100").bind(status,status).all();
 const now=Date.now(),payments=(result.results||[]).map(p=>{const expired=isOrderExpired(p,now);return {...p,expired,status_label:p.status==="pending"?(expired?(p.utr?"EXPIRED, UTR submitted":"EXPIRED"):p.utr?"PENDING, UTR submitted":"PENDING"):String(p.status).toUpperCase()};});
 return json({payments,filter:status});
}
async function adminPayment(req,env,ref,action){
 const denied=await requireAdminSession(req,env);if(denied)return denied;
 await limit(req,env,"admin-payment-action",30,60000);
 const order=await env.DB.prepare("SELECT * FROM payment_orders WHERE payment_ref=?").bind(ref).first();if(!order)return fail("Payment reference not found.",404);
 const now=Date.now(),input=await readBody(req,2048);
 if(action==="verify"){
  if(order.status!=="pending"||!order.utr)return fail("Only pending orders with a submitted UTR can be verified.",409);
  if(isOrderExpired(order,now))return fail("This order has expired. Use Approve late payment.",409);
  const expiry=now+Number(order.validity_days)*86400000;
  const note=String(input.note||"Owner independently confirmed bank credit.").trim().slice(0,240);
  const result=await env.DB.batch([
   env.DB.prepare("UPDATE payment_orders SET status='verified',verified_at=?,verified_by='owner' WHERE id=? AND status='pending' AND utr IS NOT NULL").bind(now,order.id),
   env.DB.prepare("INSERT OR IGNORE INTO payment_entitlements(id,business_id,payment_order_id,plan_code,status,starts_at,expires_at,created_at,updated_at) SELECT ?,business_id,id,plan_code,'active',?,?,?,? FROM payment_orders WHERE id=? AND status='verified' AND verified_at=?").bind(randomHex(),now,expiry,now,now,order.id,now),
   env.DB.prepare("INSERT INTO payment_events(id,payment_order_id,event_type,actor,note,created_at) SELECT ?,id,'verified','owner',?,? FROM payment_orders WHERE id=? AND status='verified' AND verified_at=?").bind(randomHex(),note,now,order.id,now),
   env.DB.prepare("INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) SELECT ?,'owner','payment.verified','payment_order',?,?,? WHERE EXISTS(SELECT 1 FROM payment_orders WHERE id=? AND status='verified' AND verified_at=?)").bind(randomHex(),ref,JSON.stringify({utr:order.utr,amount_paise:order.amount_paise}),now,order.id,now)
  ]);
  if(Number(result[0]?.meta?.changes||0)!==1)return fail("Payment could not be verified; it may already have changed.",409);
  return json({payment_ref:ref,status:"verified",entitlement_expires_at:expiry});
 }
 if(action==="approve-late"){
  if(order.status!=="pending"||!order.utr)return fail("Only pending orders with a submitted UTR can be approved as a late payment.",409);
  if(!isOrderExpired(order,now))return fail("This order has not expired. Use normal verification instead.",409);
  const expiry=now+Number(order.validity_days)*86400000;
  const note=String(input.note||"Owner independently confirmed bank credit after order expiry.").trim().slice(0,240);
  const result=await env.DB.batch([
   env.DB.prepare("UPDATE payment_orders SET status='verified',verified_at=?,verified_by='owner',late_approved_at=? WHERE id=? AND status='pending' AND utr IS NOT NULL").bind(now,now,order.id),
   env.DB.prepare("INSERT OR IGNORE INTO payment_entitlements(id,business_id,payment_order_id,plan_code,status,starts_at,expires_at,created_at,updated_at) SELECT ?,business_id,id,plan_code,'active',?,?,?,? FROM payment_orders WHERE id=? AND status='verified' AND verified_at=?").bind(randomHex(),now,expiry,now,now,order.id,now),
   env.DB.prepare("INSERT INTO payment_events(id,payment_order_id,event_type,actor,note,created_at) SELECT ?,id,'verified','owner',?,? FROM payment_orders WHERE id=? AND status='verified' AND verified_at=?").bind(randomHex(),"Late payment approved. "+note,now,order.id,now),
   env.DB.prepare("INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) SELECT ?,'owner','payment.late_approved','payment_order',?,?,? WHERE EXISTS(SELECT 1 FROM payment_orders WHERE id=? AND status='verified' AND verified_at=? AND late_approved_at=?)").bind(randomHex(),ref,JSON.stringify({utr:order.utr,amount_paise:order.amount_paise,late:true}),now,order.id,now,now)
  ]);
  if(Number(result[0]?.meta?.changes||0)!==1)return fail("Late payment could not be approved; it may already have changed.",409);
  return json({payment_ref:ref,status:"verified",late_approved:true,entitlement_expires_at:expiry});
 }
 if(action==="reject"){
  if(order.status!=="pending")return fail("Only pending orders can be rejected.",409);
  const note=String(input.note||"Rejected after owner review.").trim().slice(0,240);
  const result=await env.DB.batch([
   env.DB.prepare("UPDATE payment_orders SET status='rejected',verified_at=?,verified_by='owner' WHERE id=? AND status='pending'").bind(now,order.id),
   env.DB.prepare("INSERT INTO payment_events(id,payment_order_id,event_type,actor,note,created_at) SELECT ?,id,'rejected','owner',?,? FROM payment_orders WHERE id=? AND status='rejected' AND verified_at=?").bind(randomHex(),note,now,order.id,now),
   env.DB.prepare("INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) SELECT ?,'owner','payment.rejected','payment_order',?,'{}',? WHERE EXISTS(SELECT 1 FROM payment_orders WHERE id=? AND status='rejected' AND verified_at=?)").bind(randomHex(),ref,now,order.id,now)
  ]);
  if(Number(result[0]?.meta?.changes||0)!==1)return fail("Payment could not be rejected; it may already have changed.",409);
  return json({payment_ref:ref,status:"rejected"});
 }
 if(action==="reverse"){
  const note=String(input.note||"").trim();if(order.status!=="verified")return fail("Only verified payments can be reversed.",409);if(!note||note.length>240)throw httpError("A reversal/refund note is required (max 240 characters).");
  const result=await env.DB.batch([
   env.DB.prepare("UPDATE payment_orders SET status='reversed',reversed_at=?,reversal_note=? WHERE id=? AND status='verified'").bind(now,note,order.id),
   env.DB.prepare("UPDATE payment_entitlements SET status='revoked',updated_at=? WHERE payment_order_id=? AND status='active' AND EXISTS(SELECT 1 FROM payment_orders WHERE id=? AND status='reversed' AND reversed_at=?)").bind(now,order.id,order.id,now),
   env.DB.prepare("INSERT INTO payment_events(id,payment_order_id,event_type,actor,note,created_at) SELECT ?,id,'reversed','owner',?,? FROM payment_orders WHERE id=? AND status='reversed' AND reversed_at=?").bind(randomHex(),note,now,order.id,now),
   env.DB.prepare("INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) SELECT ?,'owner','payment.reversed','payment_order',?,?,? WHERE EXISTS(SELECT 1 FROM payment_orders WHERE id=? AND status='reversed' AND reversed_at=?)").bind(randomHex(),ref,"{}",now,order.id,now)
  ]);
  if(Number(result[0]?.meta?.changes||0)!==1)return fail("Payment could not be reversed; it may already have changed.",409);
  return json({payment_ref:ref,status:"reversed",entitlement:"revoked"});
 }
 return fail("Unknown admin action.",404);
}
function staticContentType(path){
 const ext=String(path||"").toLowerCase().split(".").pop();
 return ({html:"text/html; charset=utf-8",mjs:"text/javascript; charset=utf-8",js:"text/javascript; charset=utf-8",css:"text/css; charset=utf-8",svg:"image/svg+xml",webmanifest:"application/manifest+json",json:"application/json; charset=utf-8",png:"image/png",jpg:"image/jpeg",jpeg:"image/jpeg",webp:"image/webp",ico:"image/x-icon"})[ext]||"application/octet-stream";
}
async function serveStaticAsset(req,env){
 const assetUrl=new URL(req.url);
 let assetRequest=req;
 if(assetUrl.pathname==="/"){
  assetUrl.pathname="/index.html";
  const headers=new Headers();
  for(const name of ["accept","accept-language","if-none-match","if-modified-since","range"]){const value=req.headers.get(name);if(value)headers.set(name,value);}
  assetRequest=new Request(assetUrl.toString(),{method:req.method,headers});
 }
 const response=await env.ASSETS.fetch(assetRequest);
 const headers=new Headers(response.headers);
 if(!headers.get("content-type"))headers.set("content-type",staticContentType(assetUrl.pathname));
 if(!headers.has("x-content-type-options"))headers.set("x-content-type-options","nosniff");
 if(!headers.has("referrer-policy"))headers.set("referrer-policy","strict-origin-when-cross-origin");
 if(!headers.has("permissions-policy"))headers.set("permissions-policy","camera=(), microphone=(), geolocation=()");
 if(!headers.has("x-frame-options"))headers.set("x-frame-options","DENY");
 if(!headers.has("strict-transport-security"))headers.set("strict-transport-security","max-age=31536000; includeSubDomains; preload");
 if(assetUrl.pathname.endsWith(".html"))headers.set("content-security-policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com data:; img-src 'self' data: blob: https:; connect-src 'self' blob: https://fonts.googleapis.com https://fonts.gstatic.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests");
 if((assetUrl.pathname.endsWith(".mjs")||assetUrl.pathname.endsWith(".css"))&&!headers.has("cache-control"))headers.set("cache-control","public, max-age=3600");
 return new Response(response.body,{status:response.status,statusText:response.statusText,headers});
}
async function paymentQr(env,ref){
 if(!paymentsEnabled(env))return fail(PAYMENTS_DISABLED_MR,503);
 const order=await env.DB.prepare("SELECT payment_ref,amount_paise,description,status FROM payment_orders WHERE payment_ref=?").bind(ref).first();
 if(!order)return fail("Payment reference not found.",404);
 if(order.status!=="pending")return fail("Payment QR is available only while the order is pending.",410);
 const cfgError=paymentConfigError(env);if(cfgError)return fail(cfgError.message,503);
 const cfg=paymentConfig(env);
 const uri=createUpiPaymentUri(cfg.vpa,cfg.payeeName,Number(order.amount_paise),order.payment_ref,order.description);
 return page(createOfferQrSvg(uri),"image/svg+xml; charset=utf-8",{"cache-control":"no-store","content-disposition":'inline; filename="upi-payment-qr.svg"'});
}
function ownerConsolePage(){
 const nonce=randomHex(16);
 const script=`
 const $=id=>document.getElementById(id);
 sessionStorage.removeItem("mds_owner_admin_token");
 const key="mds_owner_session_token";
 let token=sessionStorage.getItem(key)||"",filter="pending",busy=false;
 const status=(message,error,target="status")=>{const el=$(target);el.textContent=message;el.className=error?"error":"";};
 async function api(path,options={}){
  const headers={Authorization:"Bearer "+token,...(options.body?{"Content-Type":"application/json"}:{}),...(options.headers||{})};
  const response=await fetch(path,{...options,headers});
  let data={};try{data=await response.json();}catch{data={error:"Invalid response"};}
  return {response,data};
 }
 function addField(dl,label,value){const box=document.createElement("div"),dt=document.createElement("dt"),dd=document.createElement("dd");dt.textContent=label;dd.textContent=value||"—";box.append(dt,dd);dl.append(box);}
 function action(parent,label,cls,fn){const b=document.createElement("button");b.type="button";b.textContent=label;b.className=cls;b.addEventListener("click",async()=>{if(busy||b.disabled)return;b.disabled=true;try{await fn();}finally{b.disabled=false;}});parent.append(b);}
 async function transition(ref,kind,note){
  if(busy)return;busy=true;status("Applying owner action…");
  const result=await api("/api/admin/payments/"+encodeURIComponent(ref)+"/"+kind,{method:"POST",body:JSON.stringify({note})});
  busy=false;
  if(!result.response.ok){status(result.data.error||"Action failed.",true);return;}
  status("Payment status: "+result.data.status);await load();
 }
 async function load(){
  if(!token||busy)return;busy=true;status("Loading payment records…");
  const result=await api("/api/admin/payments?status="+encodeURIComponent(filter));busy=false;
  if(!result.response.ok){if(result.response.status===403){sessionStorage.removeItem(key);token="";$("dashboard").hidden=true;$("login").hidden=false;}status(result.data.error||"Unable to load records.",true,result.response.status===403?"loginStatus":"status");return;}
  const list=$("list");list.replaceChildren();const rows=Array.isArray(result.data.payments)?result.data.payments:[];
  const utrCounts={};for(const row of rows){const u=String(row.utr||"").trim().toUpperCase();if(u)utrCounts[u]=(utrCounts[u]||0)+1;}
  if(!rows.length){const empty=document.createElement("p");empty.className="empty";empty.textContent="या filter मध्ये नोंदी नाहीत.";list.append(empty);}
  for(const p of rows){
   const card=document.createElement("article");card.className="card";
   const title=document.createElement("h3");title.textContent=p.business_name||"Business deleted";
   const ref=document.createElement("p");ref.className="ref";ref.textContent=p.payment_ref;
   const amount=document.createElement("strong");amount.className="amount";amount.textContent=new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR"}).format(Number(p.amount_paise||0)/100);
   const dup=Boolean(p.utr)&&Number(utrCounts[String(p.utr).trim().toUpperCase()]||0)>1;
   const badge=document.createElement("span");badge.className="badge"+(p.expired?" expired":"")+(dup?" warn":"");badge.textContent=(p.status_label||p.status)+(dup?" · DUPLICATE UTR WARNING":"");
   const dl=document.createElement("dl");addField(dl,"Plan",p.plan_code);addField(dl,"Offer",p.headline);addField(dl,"UTR",p.utr?p.utr+(dup?" (duplicate in list)":""):"");addField(dl,"Merchant",p.phone_e164);addField(dl,"Created",p.created_at?new Date(Number(p.created_at)).toLocaleString("en-IN"):"—");addField(dl,"UTR submitted",p.utr_submitted_at?new Date(Number(p.utr_submitted_at)).toLocaleString("en-IN"):"—");addField(dl,"Order expires",p.expires_at||p.created_at?new Date(Number(p.expires_at||(Number(p.created_at)+172800000))).toLocaleString("en-IN"):"—");addField(dl,"State",p.status_label||p.status);addField(dl,"Reversal note",p.reversal_note);
   const top=document.createElement("div");top.className="top";const left=document.createElement("div");left.append(title,ref,badge);top.append(left,amount);card.append(top,dl);
   const actions=document.createElement("div");actions.className="actions";
   if(p.status==="pending"){
    if(p.expired){
     if(p.utr)action(actions,"Approve late payment","verify",async()=>{if(!window.confirm("This order expired before the UTR was submitted. Confirm you independently checked the exact credit in the receiving bank/UPI account before approving this late payment."))return;await transition(p.payment_ref,"approve-late","Owner approved late payment after order expiry.");});
    }else{
     action(actions,"Approve payment · Verify bank credit","verify",async()=>{if(!window.confirm("Did you independently confirm the exact credit in the receiving bank/UPI account and match the amount and UTR? Continue only after checking the bank statement."))return;await transition(p.payment_ref,"verify","Owner independently confirmed bank credit against the receiving account statement.");});
    }
    action(actions,"Reject","reject",async()=>{const note=window.prompt("Reason for rejecting this submitted UTR:");if(note&&note.trim())await transition(p.payment_ref,"reject",note.trim());});
   }else if(p.status==="verified"){
    action(actions,"Reverse / revoke","reverse",async()=>{const note=window.prompt("Enter the reason for revoking this entitlement. This action only revokes access; it does not refund money. Process any approved refund separately outside the app and confirm the actual bank/UPI transfer before recording it as refunded:");if(note&&note.trim())await transition(p.payment_ref,"reverse",note.trim());});
   }
   if(actions.childElementCount)card.append(actions);list.append(card);
  }
  status(rows.length+" record(s) loaded.");
 }
 async function login(){
  const candidate=$("token").value.trim();if(!/^[a-f0-9]{64}$/i.test(candidate)){status("Token must be 64 hexadecimal characters.",true,"loginStatus");return;}
  const response=await fetch("/api/admin/session",{method:"POST",headers:{Authorization:"Bearer "+candidate,"Content-Type":"application/json"}});
  const data=await response.json().catch(()=>({error:"Invalid response"}));
  if(!response.ok){token="";status(data.error||"Authentication failed.",true,"loginStatus");return;}
  token=data.session_token;sessionStorage.setItem(key,token);$("token").value="";$("login").hidden=true;$("dashboard").hidden=false;status("",false,"loginStatus");await load();
 }
 $("loginForm").addEventListener("submit",e=>{e.preventDefault();login();});
 $("logout").addEventListener("click",async()=>{try{await api("/api/admin/session",{method:"DELETE",body:"{}"});}finally{sessionStorage.removeItem(key);token="";$("dashboard").hidden=true;$("login").hidden=false;$("token").value="";status("Logged out.",false,"loginStatus");}});
 $("refresh").addEventListener("click",load);
 $("filters").addEventListener("click",e=>{const b=e.target.closest("button[data-filter]");if(!b)return;filter=b.dataset.filter;for(const x of $("filters").querySelectorAll("button"))x.setAttribute("aria-pressed",String(x===b));load();});
 if(token){$("login").hidden=true;$("dashboard").hidden=false;load();}
 `;
 const style=`
 :root{color-scheme:light;--font-sans:'Inter','Noto Sans Devanagari',system-ui,-apple-system,'Segoe UI',sans-serif;--fs-xs:.75rem;--fs-sm:.875rem;--fs-md:1rem;--fs-lg:1.125rem;--fs-xl:1.75rem;--space-2:8px;--space-3:12px;--space-4:16px;--space-5:20px;--radius-sm:10px;--radius-md:14px;--radius-lg:20px;--radius-pill:999px;--motion-fast:160ms;--ease:cubic-bezier(.2,.7,.2,1);--bg:#F7F0E4;--surface:#FFFDF8;--surface-soft:#F2EADB;--ink:#203028;--ink-soft:#44554B;--muted:#5F6D64;--line:#D9DFD2;--line-strong:#BFC9BA;--accent:#A8422B;--accent-hover:#8E3421;--accent-ink:#FFF9EF;--accent-soft:#F7E3DA;--success:#1F6B4A;--success-soft:#DDEFE5;--warning:#8A5A08;--warning-soft:#FBEBC8;--danger:#9B332C;--danger-soft:#F9E1DD;--focus-ring:0 0 0 3px rgba(31,95,139,.35);--shadow-sm:0 1px 2px rgba(38,55,46,.06),0 4px 12px rgba(38,55,46,.05);--shadow-lg:0 18px 48px rgba(38,55,46,.12)}
 @media(prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#121A16;--surface:#1B2821;--surface-soft:#223128;--ink:#F1F4EE;--ink-soft:#D3DBD3;--muted:#A7B5AA;--line:#33443A;--line-strong:#4A5E51;--accent:#F08B6F;--accent-hover:#FFA188;--accent-ink:#23140F;--accent-soft:#3A241D;--success:#8AD6AE;--success-soft:#173527;--warning:#F2C66D;--warning-soft:#3B2D12;--danger:#F2A39B;--danger-soft:#3E1E1B;--focus-ring:0 0 0 3px rgba(155,201,235,.38);--shadow-sm:0 1px 2px rgba(0,0,0,.35),0 6px 18px rgba(0,0,0,.22);--shadow-lg:0 20px 56px rgba(0,0,0,.42)}}
 *{box-sizing:border-box}html{-webkit-text-size-adjust:100%}body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--font-sans);font-size:var(--fs-md);line-height:1.65;overflow-x:hidden}
 header{background:var(--ink);color:var(--bg);padding:22px max(18px,calc((100vw - 1000px)/2));display:flex;justify-content:space-between;gap:16px;align-items:center;border-bottom:3px solid var(--accent)}
 h1{margin:0;font-size:var(--fs-xl);line-height:1.2;letter-spacing:-.02em}header p{margin:3px 0;color:var(--line)}header a{color:var(--bg);text-underline-offset:3px}
 main{max-width:1000px;margin:28px auto;padding:0 18px 50px}.panel,.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius-lg);padding:20px;box-shadow:var(--shadow-lg)}
 #login{max-width:560px;margin:50px auto}label{display:block;font-weight:700;font-size:var(--fs-sm);margin:18px 0 7px}input{width:100%;min-height:48px;padding:11px 13px;border:1px solid var(--line-strong);border-radius:var(--radius-md);font:inherit;background:var(--surface);color:var(--ink)}
 input:focus-visible,button:focus-visible,a:focus-visible{outline:none;box-shadow:var(--focus-ring)}
 button{border:1px solid transparent;border-radius:var(--radius-md);padding:10px 14px;min-height:44px;background:var(--accent);color:var(--accent-ink);font:inherit;font-weight:750;cursor:pointer;transition:background var(--motion-fast) var(--ease),border-color var(--motion-fast) var(--ease)}button:hover{background:var(--accent-hover)}
 #loginButton{width:100%;margin-top:14px}.muted,.ref{color:var(--muted)}.error{color:var(--danger)}#status{min-height:24px;color:var(--muted)}
 .head,.top{display:flex;justify-content:space-between;gap:16px;align-items:flex-start}.head p{max-width:650px;color:var(--muted)}
 .filters,.actions{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0}.filters button{background:var(--surface-soft);color:var(--ink)}.filters button[aria-pressed=true]{background:var(--accent);color:var(--accent-ink)}
 .list{display:grid;gap:12px}.card h3{margin:0 0 3px}.ref{margin:0 0 8px;font-size:13px}.amount{font-size:20px;white-space:nowrap}.badge{display:inline-block;padding:4px 9px;border-radius:var(--radius-pill);background:var(--surface-soft);font-size:12px;text-transform:uppercase;font-weight:800}.badge.expired{background:var(--danger-soft);color:var(--danger)}.badge.warn{background:var(--warning-soft);color:var(--warning)}
 dl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px 16px;margin:16px 0}dt{font-size:12px;color:var(--muted)}dd{margin:2px 0 0;overflow-wrap:anywhere;font-weight:650}
 .verify{background:var(--success);color:#fff}.reject{background:var(--danger-soft);color:var(--danger)}.reverse{background:var(--warning-soft);color:var(--warning)}.empty{padding:24px;text-align:center;color:var(--muted)}
 @media(max-width:600px){.head,.top{display:block}.amount{display:block;margin-top:8px}dl{grid-template-columns:1fr}}
 @media(prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms !important;animation-iteration-count:1 !important;transition-duration:.01ms !important}}
 `;
 const html=`<!doctype html><html lang="mr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>Owner Console | Marathi Design Studio</title><link rel="stylesheet" href="/assets/fonts/fonts.css"><link rel="stylesheet" href="/assets/fonts/inter.css"><style nonce="${nonce}">${style}</style></head><body><header><div><h1>Owner Console</h1><p>Manual payment review · no automatic confirmations</p></div><a href="/">← Editor</a></header><main><section id="login" class="panel"><h2>Owner authentication</h2><p>Enter the private admin verification token. A 15-minute session is stored in this browser tab; the admin token is not stored.</p><form id="loginForm" novalidate><label for="token">Admin verification token</label><input id="token" name="token" type="password" autocomplete="current-password" spellcheck="false" required><button id="loginButton" type="submit">Unlock owner console</button></form><p id="loginStatus" role="status" aria-live="polite"></p></section><section id="dashboard" hidden><div class="panel head"><div><h2>Payment review</h2><p>Verify only after independently confirming the exact credit in the receiving bank/UPI account. UTR submission alone never activates an entitlement. Owner sessions expire after 15 minutes.</p></div><div><button id="refresh" type="button">Refresh</button> <button id="logout" type="button">Log out</button></div></div><nav id="filters" class="filters"><button data-filter="pending" aria-pressed="true">Pending</button><button data-filter="verified" aria-pressed="false">Verified</button><button data-filter="rejected" aria-pressed="false">Rejected</button><button data-filter="reversed" aria-pressed="false">Reversed</button><button data-filter="all" aria-pressed="false">All</button></nav><p id="status" role="status" aria-live="polite"></p><div id="list" class="list"></div></section></main><script nonce="${nonce}">${script}</script></body></html>`;
 return page(html,"text/html; charset=utf-8",{"cache-control":"no-store","x-robots-tag":"noindex, nofollow","x-frame-options":"DENY","content-security-policy":"default-src 'none'; style-src 'self' 'nonce-"+nonce+"'; font-src 'self'; script-src 'nonce-"+nonce+"'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"});
}
const API_ROUTE_METHODS=Object.freeze([
 ["/api/health","GET"],
 ["/api/admin/session","POST|DELETE"],
 ["/api/admin/payments","GET"],
 ["/api/admin/events","GET"],
 ["/api/events","POST"],
 ["/api/templates","GET"],
 ["/api/offers","POST"],
 ["/api/offers/{slug}/events","POST"],
 ["/api/offers/{slug}","PUT"],
 ["/api/offers/{slug}/{offer_action}","POST"],
 ["/api/offers/{slug}/payments","POST"],
 ["/api/payments/{payment_ref}","GET"],
 ["/api/payments/{payment_ref}/qr.svg","GET"],
 ["/api/payments/{payment_ref}/utr","POST"],
 ["/api/admin/payments/{payment_ref}/{action}","POST"]
]);
function apiRouteMethods(path){
 for(const [route,methods] of API_ROUTE_METHODS){
  const pattern=route.replaceAll("{slug}","[a-f0-9]{32}").replaceAll("{payment_ref}","MDS-[A-F0-9]{24}").replaceAll("{action}","(?:verify|reject|reverse|approve-late)").replaceAll("{offer_action}","(?:disable|delete)");
  if(new RegExp("^"+pattern+"$").test(path))return methods.split("|");
 }
 return null;
}
async function routeApi(req,env,url){
 const p=url.pathname,allowed=apiRouteMethods(p);
 if(!allowed)return fail("API route not found.",404);
 if(!allowed.includes(req.method))return fail("Method not allowed.",405,{allow:allowed.join(", ")});
 if(req.method!=="GET")sameOrigin(req,url);
 if(p==="/api/health"&&req.method==="GET"){
  const missing=missingPaymentConfig(env);
  return json({status:"ok",service:"marathi-design-studio-platform",commit_sha:env.BUILD_SHA||null,assets:typeof env.ASSETS?.fetch==="function",db:!!env.DB,analytics:!!env.ANALYTICS_QUEUE,payments_enabled:paymentsEnabled(env),payments_configured:missing.length===0,payments_config_missing:missing,telegram_configured:Boolean(String(env.TELEGRAM_BOT_TOKEN||"").trim()&&String(env.TELEGRAM_CHAT_ID||"").trim())});
 }
 if(p==="/api/admin/session"&&req.method==="POST")return adminSessionLogin(req,env);
 if(p==="/api/admin/session"&&req.method==="DELETE")return adminSessionLogout(req,env);
 if(p==="/api/admin/payments"&&req.method==="GET")return adminPayments(req,env,url);
 if(p==="/api/admin/events"&&req.method==="GET")return adminEvents(req,env);
 if(p==="/api/events"&&req.method==="POST")return recordSiteEvent(req,env);
 if(p==="/api/templates"&&req.method==="GET")return json({version:1,packs:[
 {id:"coaching-new-batch",category:"coaching",label:"नवीन बॅच",headline:"नवीन बॅच सुरू होत आहे",description:"प्रवेश सुरू आहेत. वेळ आणि अभ्यासक्रमासाठी संपर्क करा.",badge:"प्रवेश सुरू"},
 {id:"food-tiffin-menu",category:"food",label:"टिफिन सेवा",headline:"घरगुती टिफिन सेवा",description:"आजचा मेनू आणि वेळ जाणून घेण्यासाठी WhatsApp करा.",badge:"ऑर्डर सुरू"},
 {id:"retail-new-stock",category:"retail",label:"नवीन स्टॉक",headline:"नवीन माल उपलब्ध",description:"वस्तूंची उपलब्धता आणि दरांसाठी दुकानाशी संपर्क करा.",badge:"नवीन आगमन"},
 {id:"clothing-festive",category:"clothing",label:"नवीन कलेक्शन",headline:"नवीन कलेक्शन उपलब्ध",description:"डिझाईन, रंग आणि आकार पाहण्यासाठी संपर्क करा.",badge:"नवीन कलेक्शन"},
 {id:"salon-appointment",category:"salon",label:"अपॉइंटमेंट",headline:"अपॉइंटमेंट बुकिंग सुरू",description:"सेवा, वेळ आणि उपलब्ध स्लॉटसाठी संपर्क करा.",badge:"बुकिंग सुरू"},
 {id:"repair-service",category:"repair",label:"दुरुस्ती सेवा",headline:"दुरुस्ती व सेवा उपलब्ध",description:"समस्या आणि सेवा क्षेत्र सांगून अंदाजित वेळ विचारा.",badge:"संपर्क करा"}
 ]});
 if(p==="/api/offers"&&req.method==="POST")return createOffer(req,env,url);
 let m=p.match(/^\/api\/offers\/([a-f0-9]{32})\/events$/);if(m&&req.method==="POST")return recordEvent(req,env,m[1]);
 m=p.match(/^\/api\/offers\/([a-f0-9]{32})$/);if(m&&req.method==="PUT")return updateOffer(req,env,m[1]);
 m=p.match(/^\/api\/offers\/([a-f0-9]{32})\/(disable|delete)$/);if(m&&req.method==="POST")return ownerAction(req,env,m[1],m[2]);
 m=p.match(/^\/api\/offers\/([a-f0-9]{32})\/payments$/);if(m&&req.method==="POST")return createPayment(req,env,m[1]);
 m=p.match(/^\/api\/payments\/(MDS-[A-F0-9]{24})$/);if(m&&req.method==="GET")return paymentStatus(req,env,m[1]);
 m=p.match(/^\/api\/payments\/(MDS-[A-F0-9]{24})\/qr\.svg$/);if(m&&req.method==="GET")return paymentQr(env,m[1]);
 m=p.match(/^\/api\/payments\/(MDS-[A-F0-9]{24})\/utr$/);if(m&&req.method==="POST")return submitUtr(req,env,m[1]);
 m=p.match(/^\/api\/admin\/payments\/(MDS-[A-F0-9]{24})\/(verify|reject|reverse|approve-late)$/);if(m&&req.method==="POST")return adminPayment(req,env,m[1],m[2]);
 return fail("API route not found.",404);
}
export default{
 async fetch(req,env){
  const url=new URL(req.url),path=url.pathname;
  try{
   if(path.length>1&&path.endsWith("/")&&(path.startsWith("/api/")||path.startsWith("/o/")||path==="/owner/")){
    const target=new URL(req.url);target.pathname=path.replace(/\/+$/, "");
    return new Response(null,{status:308,headers:{location:target.toString(),"cache-control":"no-store"}});
   }
   if(path==="/owner")return req.method==="GET"?ownerConsolePage():fail("Method not allowed.",405,{allow:"GET"});
   if(path.startsWith("/api/"))return await routeApi(req,env,url);
   const m=path.match(/^\/o\/([a-f0-9]{32})(?:\/(poster\.svg|qr\.svg))?$/);
   if(m&&req.method!=="GET")return fail("Method not allowed.",405,{allow:"GET"});
   if(m&&req.method==="GET"){
    const row=await getOffer(env,m[1]);
    if(!row)return fail("Offer not found.",404);
    if(!(await isActive(env,row)))return page('<!doctype html><html lang="mr"><meta charset="utf-8"><title>ऑफर उपलब्ध नाही</title><h1>ही ऑफर सध्या उपलब्ध नाही.</h1><p><a href="/">मराठी पोस्टर तयार करा</a></p></html>',"text/html; charset=utf-8",{"cache-control":"no-store","x-robots-tag":"noindex, nofollow"});
    if(m[2]==="poster.svg")return page(posterSvg(row,url.origin),"image/svg+xml; charset=utf-8",{"cache-control":"no-store","content-disposition":'inline; filename="offer.svg"'});
    if(m[2]==="qr.svg")return page(createOfferQrSvg(url.origin+"/o/"+row.slug+"?src=qr"),"image/svg+xml; charset=utf-8",{"cache-control":"no-store","content-disposition":'inline; filename="offer-qr.svg"'});
    return page(offerHtml(row,url),"text/html; charset=utf-8",{"cache-control":"no-store","content-security-policy":"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'","x-frame-options":"DENY"});
   }
   if(path.startsWith("/o/")||path.startsWith("/owner/"))return fail("Route not found.",404);
   if(req.method!=="GET"&&req.method!=="HEAD")return fail("Method not allowed.",405,{allow:"GET, HEAD"});
   if(env.ASSETS&&typeof env.ASSETS.fetch==="function")return await serveStaticAsset(req,env);
   return fail("Static assets binding is unavailable.",503);
  }catch(error){
   if(error&&Number.isInteger(error.status)&&error.status>=400&&error.status<500)return fail(error.message,error.status);
   try{console.error(JSON.stringify({event:"worker.unhandled_error",name:String(error?.name||"Error"),message:String(error?.message||"").slice(0,200)}));}catch{}
   return fail("Unexpected server error.",500);
  }
 },
 async queue(batch,env){
  for(const msg of batch.messages){try{
   const item=msg.body||{};
   if(!/^[a-f0-9]{32}$/.test(item.event_id||"")||!/^[a-f0-9]{32}$/.test(item.offer_id||"")||!EVENTS.has(item.event_type)||!validEventDay(item.event_day)){msg.ack();continue;}
   // Migration 0005 attaches an AFTER INSERT trigger to offer_events that increments
   // daily_offer_metrics in the same SQLite statement. Duplicate event IDs are ignored
   // by INSERT OR IGNORE and do not fire the trigger, so retries are exactly-once.
   await env.DB.prepare("INSERT OR IGNORE INTO offer_events(event_id,offer_id,event_type,event_day,created_at) SELECT ?,?,?,?,? WHERE EXISTS(SELECT 1 FROM offers WHERE id=?)").bind(item.event_id,item.offer_id,item.event_type,item.event_day,Date.now(),item.offer_id).run();
   msg.ack();
  }catch{msg.retry();}}
 }
};
