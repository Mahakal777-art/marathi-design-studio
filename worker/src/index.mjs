import qrcode from "./qrcode.mjs";
const PLANS=Object.freeze({pro_monthly:{amount:9900,days:30,label:"Pro monthly"},pro_yearly:{amount:49900,days:365,label:"Pro yearly"}});
const EVENTS=new Set(["page_view","whatsapp_click","share","qr_scan"]);
const HEADERS={"content-type":"application/json; charset=utf-8","cache-control":"no-store","x-content-type-options":"nosniff","referrer-policy":"strict-origin-when-cross-origin"};
export function randomHex(bytes=16,api=globalThis.crypto){const a=new Uint8Array(bytes);api.getRandomValues(a);return [...a].map(v=>v.toString(16).padStart(2,"0")).join("");}
export async function sha256Hex(value,api=globalThis.crypto){const d=await api.subtle.digest("SHA-256",new TextEncoder().encode(String(value)));return [...new Uint8Array(d)].map(v=>v.toString(16).padStart(2,"0")).join("");}
export function escapeHtml(v){return String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
export function normalizeIndianWhatsApp(v){const d=String(v??"").replace(/[^0-9]/g,"");if(/^[6-9][0-9]{9}$/.test(d))return "91"+d;if(/^91[6-9][0-9]{9}$/.test(d))return d;return "";}
export function validateOfferInput(input,now=Date.now()){
 if(!input||typeof input!=="object")throw new Error("Offer payload is required.");
 const b=input.business||{},o=input.offer||{},name=String(b.name||"").trim(),headline=String(o.headline||"").trim(),phone=normalizeIndianWhatsApp(b.phone);
 if(name.length<2||name.length>100)throw new Error("Business name must be 2–100 characters.");
 if(!headline||headline.length>90)throw new Error("Offer headline must be 1–90 characters.");
 if(!phone)throw new Error("Enter a valid Indian WhatsApp mobile number.");
 const description=String(o.description||"").trim(),price=String(o.price||"").trim(),discount=String(o.discount||"").trim(),validity=String(o.validity||"").trim(),address=String(b.address||"").trim(),hours=String(b.hours||"").trim(),owner=String(b.owner||"").trim();
 if(description.length>1200||price.length>60||discount.length>80||validity.length>100||address.length>250||hours.length>140||owner.length>100)throw new Error("One or more offer fields exceed the allowed length.");
 const expires=o.expires_at?Date.parse(o.expires_at):now+30*86400000;
 if(!Number.isFinite(expires)||expires<=now||expires>now+90*86400000)throw new Error("Offer expiry must be within the next 90 days.");
 const template=/^[a-z0-9-]{2,64}$/.test(String(o.template_id||""))?String(o.template_id):"retail-new-stock";
 return {business:{name,owner,phone_e164:"+"+phone,address,hours},offer:{headline,description,price,discount,validity,expires_at:expires,template_id:template,template_version:1}};
}
export function createUpiPaymentUri(vpa,amount,reference,description){
 if(!/^[A-Za-z0-9._-]{2,64}@[A-Za-z0-9.-]{2,64}$/.test(String(vpa||"")))throw new Error("Payment UPI VPA is not configured correctly.");
 if(!Number.isSafeInteger(amount)||amount<=0)throw new Error("Invalid INR amount.");
 if(!/^MDS-[A-F0-9]{24}$/.test(String(reference||"")))throw new Error("Invalid payment reference.");
 return "upi://pay?"+new URLSearchParams({pa:vpa,am:(amount/100).toFixed(2),cu:"INR",tr:reference,tn:String(description||"Marathi Design Studio").slice(0,80)}).toString().replace(/\+/g,"%20");
}
export function validateUtr(v){const n=String(v||"").trim().toUpperCase().replace(/\s+/g,"");if(!/^[A-Z0-9]{6,40}$/.test(n))throw new Error("Enter a valid UTR/reference number (6–40 letters or digits).");return n;}
function json(d,s=200,h={}){return new Response(JSON.stringify(d),{status:s,headers:{...HEADERS,...h}});}
function page(body,type="text/html; charset=utf-8",extra={}){return new Response(body,{status:200,headers:{"content-type":type,"cache-control":"public, max-age=30, s-maxage=30","x-content-type-options":"nosniff","referrer-policy":"strict-origin-when-cross-origin",...extra}});}
function fail(m,s=400){return json({error:m},s);}
function sameOrigin(req,url){const origin=req.headers.get("Origin");if(origin&&origin!==url.origin)throw new Error("Cross-origin requests are not allowed.");if(req.method!=="GET"&&!(req.headers.get("Content-Type")||"").toLowerCase().startsWith("application/json"))throw new Error("Content-Type must be application/json.");}
async function readBody(req,max=16384){const size=Number(req.headers.get("Content-Length")||0);if(size>max)throw new Error("Request body is too large.");const raw=await req.text();if(raw.length>max)throw new Error("Request body is too large.");try{return JSON.parse(raw);}catch{throw new Error("Request body must be valid JSON.");}}
function bearer(req){const h=req.headers.get("Authorization")||"";return h.startsWith("Bearer ")?h.slice(7).trim():"";}
function equal(a,b){const x=new TextEncoder().encode(String(a||"")),y=new TextEncoder().encode(String(b||""));let diff=x.length^y.length;for(let i=0;i<Math.max(x.length,y.length);i++)diff|=(x[i]||0)^(y[i]||0);return diff===0;}
async function ownerHash(req){const token=(req.headers.get("X-Offer-Edit-Token")||bearer(req)).toLowerCase();if(!/^[a-f0-9]{64}$/.test(token))throw new Error("Owner token is missing or invalid.");return sha256Hex(token);}
async function audit(env,actor,action,type,id,details={}){await env.DB.prepare("INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) VALUES(?,?,?,?,?,?,?)").bind(randomHex(),actor,action,type,id,JSON.stringify(details),Date.now()).run();}
async function limit(req,env,scope,max,span=60000){
 if(!env.RATE_LIMIT_SALT)throw new Error("Rate limiting is not configured.");
 const ip=req.headers.get("CF-Connecting-IP")||"unknown",key=await sha256Hex(env.RATE_LIMIT_SALT+":"+ip+":"+scope),now=Date.now(),window=Math.floor(now/span)*span;
 const hit=await env.DB.prepare("INSERT INTO rate_limit_buckets(key_hash,window_start,hits,expires_at) VALUES(?,?,1,?) ON CONFLICT(key_hash,window_start) DO UPDATE SET hits=hits+1 RETURNING hits").bind(key,window,now+span*2).first();
 await env.DB.prepare("DELETE FROM rate_limit_buckets WHERE expires_at<?").bind(now).run();if(Number(hit?.hits||0)>max)throw new Error("Too many requests. Please try again shortly.");
}
async function getOffer(env,slug){return env.DB.prepare("SELECT o.*,b.name AS business_name,b.owner_name,b.phone_e164,b.address,b.operating_hours FROM offers o JOIN businesses b ON b.id=o.business_id WHERE o.slug=?").bind(slug).first();}
async function isActive(env,row){if(!row||row.state!=="published")return false;if(Number(row.expires_at)<=Date.now()){await env.DB.prepare("UPDATE offers SET state='expired',updated_at=? WHERE id=? AND state='published'").bind(Date.now(),row.id).run();return false;}return true;}
function wa(row,origin){const n=String(row.phone_e164||"").replace(/[^0-9]/g,"");return n?"https://wa.me/"+n+"?text="+encodeURIComponent("नमस्कार, "+row.business_name+" यांची ऑफर पाहिली: "+origin+"/o/"+row.slug):"";}
export function createOfferQrSvg(value){
 const data=String(value||"");
 if(!data||data.length>2048)throw new Error("QR payload must contain 1–2048 characters.");
 const code=qrcode(0,"M");
 code.addData(data,"Byte");
 code.make();
 return code.createSvgTag({cellSize:5,margin:20,alt:"Scan to open this offer",title:"Marathi Design Studio offer QR"});
}
export function posterSvg(row,origin){
 const lines=String(row.description||"").split("\n").slice(0,4).map((v,i)=>'<text x="540" y="'+(570+i*54)+'" text-anchor="middle" font-size="34" fill="#302747" font-family="sans-serif">'+escapeHtml(v)+'</text>').join("");
 return '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1080" viewBox="0 0 1080 1080"><defs><linearGradient id="g"><stop stop-color="#2b1e6b"/><stop offset="1" stop-color="#8a3d82"/></linearGradient></defs><rect width="1080" height="1080" rx="64" fill="url(#g)"/><rect x="65" y="65" width="950" height="950" rx="44" fill="#fffdf8"/><text x="540" y="185" text-anchor="middle" font-size="52" fill="#2b1e6b" font-family="sans-serif">'+escapeHtml(row.business_name)+'</text><text x="540" y="410" text-anchor="middle" font-size="76" font-weight="700" fill="#8b2448" font-family="sans-serif">'+escapeHtml(row.headline)+'</text>'+lines+'<text x="540" y="850" text-anchor="middle" font-size="68" fill="#b7791f" font-family="sans-serif">'+escapeHtml(row.price_text||row.discount_text||"")+'</text><text x="540" y="940" text-anchor="middle" font-size="25" fill="#55486d" font-family="sans-serif">'+escapeHtml(origin+"/o/"+row.slug)+'</text></svg>';
}
function offerHtml(row,url){
 const origin=url.origin,poster=origin+"/o/"+row.slug+"/poster.svg",qr=origin+"/o/"+row.slug+"/qr.svg",whatsapp=wa(row,origin),expiry=escapeHtml(new Date(Number(row.expires_at)).toLocaleDateString("mr-IN",{day:"numeric",month:"long",year:"numeric",timeZone:"Asia/Kolkata"}));
 const business=escapeHtml(row.business_name),headline=escapeHtml(row.headline),description=escapeHtml(row.description),address=escapeHtml(row.address),hours=escapeHtml(row.operating_hours),price=escapeHtml(row.price_text),discount=escapeHtml(row.discount_text),safeUrl=escapeHtml(url.href),safePoster=escapeHtml(poster),safeQr=escapeHtml(qr);
 return '<!doctype html><html lang="mr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+headline+' | '+business+'</title><meta name="description" content="'+description.slice(0,240)+'"><meta property="og:type" content="website"><meta property="og:title" content="'+headline+'"><meta property="og:description" content="'+description.slice(0,240)+'"><meta property="og:url" content="'+safeUrl+'"><meta property="og:image" content="'+safePoster+'"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="'+headline+'"><meta name="twitter:image" content="'+safePoster+'"><style>body{margin:0;background:#f8f3e8;color:#211c35;font:16px system-ui,sans-serif}.wrap{max-width:720px;margin:auto;padding:20px}.card{background:white;border-radius:22px;overflow:hidden;box-shadow:0 10px 34px #2b1e6b18}.poster{width:100%;display:block}.body{padding:22px}.muted{color:#665d78;line-height:1.65}.price{font-size:24px;color:#8b2448;font-weight:800}.actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:18px 0}.qr-panel{display:flex;align-items:center;gap:16px;flex-wrap:wrap;padding:16px;margin-top:18px;border-radius:14px;background:#f8f3e8}.qr-panel img{width:164px;height:164px;max-width:45%;background:#fff;border:8px solid #fff;border-radius:10px}.qr-panel strong{display:block;margin-bottom:6px}.qr-panel a{display:inline-block;margin-top:8px;padding:10px 14px;border-radius:10px;background:#2b1e6b;color:#fff;text-decoration:none;font-weight:700}.actions a,.actions button{border:0;border-radius:12px;padding:14px;text-align:center;text-decoration:none;font-weight:700;background:#2b1e6b;color:white;font-size:15px}.actions .wa{background:#16834a}.actions .light{background:#f0ebfa;color:#2b1e6b}.foot{text-align:center;color:#756d85;font-size:13px;padding:22px}</style></head><body><main class="wrap"><article class="card"><img class="poster" src="'+safePoster+'" alt="'+headline+'"><div class="body"><h1>'+business+'</h1><h2>'+headline+'</h2>'+(description?'<p class="muted">'+description.replace(/\n/g,"<br>")+'</p>':"")+(discount||price?'<p class="price">'+[discount,price].filter(Boolean).join(" · ")+'</p>':"")+'<p class="muted">वैधता: '+expiry+'</p>'+(address?'<p class="muted">पत्ता: '+address+'</p>':"")+(hours?'<p class="muted">वेळ: '+hours+'</p>':"")+'<div class="qr-panel"><img src="'+safeQr+'" alt="ऑफर उघडण्यासाठी QR कोड"><div><strong>QR स्कॅन करून ऑफर उघडा</strong><p class="muted">मोबाईल कॅमेऱ्याने स्कॅन करा किंवा QR डाउनलोड करा.</p><a href="'+safeQr+'" download="marathi-offer-'+row.slug+'-qr.svg">QR डाउनलोड</a></div></div><div class="actions">'+(whatsapp?'<a class="wa" data-event="whatsapp_click" href="'+escapeHtml(whatsapp)+'" rel="noopener">WhatsApp चौकशी</a>':"")+'<button class="light" data-copy type="button">लिंक कॉपी</button><button class="light" data-share type="button">शेअर</button><a class="light" href="'+safePoster+'" download="marathi-offer-'+row.slug+'.svg">पोस्टर डाउनलोड</a></div></div></article><p class="foot">तुमच्या व्यवसायासाठी असे मराठी पोस्टर तयार करा · <a href="/">Marathi Design Studio</a></p></main><script type="module" src="/js/offer-page.mjs"></script></body></html>';
}
async function createOffer(req,env,url){
 await limit(req,env,"offer-create",8,3600000);
 const input=await readBody(req),token=String(input.owner_token||"").toLowerCase();if(!/^[a-f0-9]{64}$/.test(token))throw new Error("A random 32-byte owner token is required.");
 const valid=validateOfferInput(input),now=Date.now();
 const count=await env.DB.prepare("SELECT COUNT(*) AS count FROM offers o JOIN businesses b ON b.id=o.business_id WHERE b.phone_e164=? AND o.state='published' AND o.expires_at>?").bind(valid.business.phone_e164,now).first();
 const pro=await env.DB.prepare("SELECT 1 AS pro FROM payment_entitlements e JOIN payment_orders p ON p.id=e.payment_order_id WHERE p.business_id IN (SELECT id FROM businesses WHERE phone_e164=?) AND e.status='active' AND e.expires_at>? LIMIT 1").bind(valid.business.phone_e164,now).first();
 if(Number(count?.count||0)>=(pro?20:3))throw new Error("This business has reached its active offer limit.");
 const id=randomHex(),businessId=randomHex(),slug=randomHex(16),digest=await sha256Hex(token);
 const content={schema_version:1,template_id:valid.offer.template_id,template_version:1,business:valid.business,offer:valid.offer,poster:{schema_version:1,kind:"generated_svg",uploaded_image:false}};
 const result={slug,url:url.origin+"/o/"+slug,poster_url:url.origin+"/o/"+slug+"/poster.svg",expires_at:valid.offer.expires_at,storage:"generated-svg"};
 const idem=req.headers.get("Idempotency-Key");
 if(idem){if(!/^[a-f0-9-]{16,80}$/i.test(idem))throw new Error("Invalid Idempotency-Key.");const old=await env.DB.prepare("SELECT response_json FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=? AND expires_at>?").bind(idem,now).first();if(old)return json(JSON.parse(old.response_json));}
 await env.DB.batch([
  env.DB.prepare("INSERT INTO businesses(id,name,owner_name,phone_e164,address,operating_hours,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)").bind(businessId,valid.business.name,valid.business.owner,valid.business.phone_e164,valid.business.address,valid.business.hours,now,now),
  env.DB.prepare("INSERT INTO offers(id,business_id,slug,state,headline,description,price_text,discount_text,validity_text,template_id,template_version,schema_version,content_json,edit_token_hash,expires_at,published_at,updated_at,version) VALUES(?,?,?,'published',?,?,?,?,?,?,?,1,?,?,?,?,?,1)").bind(id,businessId,slug,valid.offer.headline,valid.offer.description,valid.offer.price,valid.offer.discount,valid.offer.validity,valid.offer.template_id,1,JSON.stringify(content),digest,valid.offer.expires_at,now,now),
  env.DB.prepare("INSERT INTO offer_assets(id,offer_id,asset_type,storage_kind,mime_type,created_at) VALUES(?,?,?,'generated','image/svg+xml',?)").bind(randomHex(),id,"poster_svg",now),
  env.DB.prepare("INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) VALUES(?,?,?,?,?,?,?)").bind(randomHex(),"merchant","offer.published","offer",id,JSON.stringify({slug}),now),
  ...(idem?[env.DB.prepare("INSERT OR IGNORE INTO idempotency_keys(scope,idempotency_key,resource_id,response_json,created_at,expires_at) VALUES('offer.create',?,?,?,?,?)").bind(idem,id,JSON.stringify(result),now,now+86400000)]:[])
 ]);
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
async function recordEvent(req,env,slug){
 const row=await getOffer(env,slug);if(!(await isActive(env,row)))return fail("Offer is not active.",410);
 await limit(req,env,"offer-event:"+slug,60);
 const item=await readBody(req,2048);if(!EVENTS.has(item.event_type))throw new Error("Unsupported offer event type.");
 await env.ANALYTICS_QUEUE.send({event_id:randomHex(),offer_id:row.id,event_type:item.event_type,event_day:new Date().toISOString().slice(0,10)});
 return json({accepted:true},202);
}
async function createPayment(req,env,slug){
 const row=await getOffer(env,slug);if(!row)return fail("Offer not found.",404);
 if(!equal(await ownerHash(req),row.edit_token_hash))return fail("Owner token is invalid.",403);
 const input=await readBody(req,2048),plan=PLANS[input.plan_code];if(!plan)throw new Error("Unknown plan.");
 if(!env.PAYMENT_UPI_VPA)return fail("Direct UPI receiving VPA is not configured.",503);
 await limit(req,env,"payment-create:"+slug,4,3600000);
 const now=Date.now(),reference="MDS-"+randomHex(12).toUpperCase(),description="Marathi Design Studio "+plan.label,uri=createUpiPaymentUri(env.PAYMENT_UPI_VPA,plan.amount,reference,description);
 await env.DB.batch([
  env.DB.prepare("INSERT INTO payment_orders(id,payment_ref,business_id,offer_id,plan_code,amount_paise,currency,status,description,validity_days,created_at) VALUES(?,?,?,?,?,?,'INR','pending',?,?,?)").bind(randomHex(),reference,row.business_id,row.id,input.plan_code,plan.amount,description,plan.days,now),
  env.DB.prepare("INSERT INTO payment_events(id,payment_order_id,event_type,actor,note,created_at) SELECT ?,id,'created','merchant','UPI intent created; awaiting customer payment and owner verification',? FROM payment_orders WHERE payment_ref=?").bind(randomHex(),now,reference),
  env.DB.prepare("INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) VALUES(?,?,?,?,?,?,?)").bind(randomHex(),"merchant","payment.created","payment_order",reference,JSON.stringify({plan_code:input.plan_code,amount_paise:plan.amount}),now)
 ]);
 return json({payment_ref:reference,amount_paise:plan.amount,currency:"INR",upi_uri:uri,upi_vpa:env.PAYMENT_UPI_VPA,status:"pending",validity_days:plan.days},201);
}
async function submitUtr(req,env,ref){
 await limit(req,env,"utr-submit:"+ref,5,3600000);
 const input=await readBody(req,2048),utr=validateUtr(input.utr),now=Date.now(),order=await env.DB.prepare("SELECT id,status,utr FROM payment_orders WHERE payment_ref=?").bind(ref).first();
 if(!order)return fail("Payment reference not found.",404);
 if(order.status!=="pending"||order.utr)return fail("UTR already submitted or order is not pending.",409);
 const changed=await env.DB.batch([
  env.DB.prepare("UPDATE payment_orders SET utr=?,utr_normalized=?,utr_submitted_at=? WHERE payment_ref=? AND status='pending' AND utr IS NULL").bind(String(input.utr).trim(),utr,now,ref),
  env.DB.prepare("INSERT INTO payment_events(id,payment_order_id,event_type,actor,note,created_at) SELECT ?,id,'utr_submitted','merchant','Customer-submitted UTR; not verified by bank statement.',? FROM payment_orders WHERE payment_ref=? AND utr_normalized=?").bind(randomHex(),now,ref,utr),
  env.DB.prepare("INSERT INTO audit_events(id,actor,action,entity_type,entity_id,details_json,created_at) SELECT ?,'merchant','payment.utr_submitted','payment_order',?,'{}',? WHERE EXISTS(SELECT 1 FROM payment_orders WHERE payment_ref=? AND utr_normalized=? AND status='pending')").bind(randomHex(),ref,now,ref,utr)
 ]);
 if(Number(changed[0]?.meta?.changes||0)!==1)return fail("Payment order has already changed or this UTR was already used.",409);
 return json({payment_ref:ref,status:"pending",message:"UTR submitted. Payment remains pending until the account owner verifies the credit independently."},202);
}
async function adminPayments(req,env,url){
 if(!env.ADMIN_VERIFICATION_TOKEN)return fail("Owner verification is not configured.",503);
 if(!equal(bearer(req),env.ADMIN_VERIFICATION_TOKEN))return fail("Owner authorization required.",403);
 const status=String(url.searchParams.get("status")||"pending");
 if(!["pending","verified","rejected","reversed","all"].includes(status))return fail("Invalid payment status filter.",400);
 const result=await env.DB.prepare("SELECT p.payment_ref,p.plan_code,p.amount_paise,p.currency,p.status,p.description,p.utr,p.utr_submitted_at,p.created_at,p.verified_at,p.reversed_at,p.reversal_note,p.validity_days,b.name AS business_name,b.phone_e164,o.slug,o.headline FROM payment_orders p LEFT JOIN businesses b ON b.id=p.business_id LEFT JOIN offers o ON o.id=p.offer_id WHERE (?='all' OR p.status=?) ORDER BY p.created_at DESC LIMIT 100").bind(status,status).all();
 return json({payments:result.results||[],filter:status});
}
async function adminPayment(req,env,ref,action){
 if(!env.ADMIN_VERIFICATION_TOKEN)return fail("Owner verification is not configured.",503);
 if(!equal(bearer(req),env.ADMIN_VERIFICATION_TOKEN))return fail("Owner authorization required.",403);
 const order=await env.DB.prepare("SELECT * FROM payment_orders WHERE payment_ref=?").bind(ref).first();if(!order)return fail("Payment reference not found.",404);
 const now=Date.now(),input=await readBody(req,2048);
 if(action==="verify"){
  if(order.status!=="pending"||!order.utr)return fail("Only pending orders with a submitted UTR can be verified.",409);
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
  const note=String(input.note||"").trim();if(order.status!=="verified")return fail("Only verified payments can be reversed.",409);if(!note||note.length>240)throw new Error("A reversal/refund note is required (max 240 characters).");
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
 if(assetUrl.pathname==="/")assetUrl.pathname="/index.html";
 const response=await env.ASSETS.fetch(new Request(assetUrl,req));
 const headers=new Headers(response.headers);
 if(!headers.get("content-type"))headers.set("content-type",staticContentType(assetUrl.pathname));
 if(!headers.has("x-content-type-options"))headers.set("x-content-type-options","nosniff");
 if(!headers.has("referrer-policy"))headers.set("referrer-policy","strict-origin-when-cross-origin");
 return new Response(response.body,{status:response.status,statusText:response.statusText,headers});
}
async function paymentQr(env,ref){
 const order=await env.DB.prepare("SELECT payment_ref,amount_paise,description,status FROM payment_orders WHERE payment_ref=?").bind(ref).first();
 if(!order)return fail("Payment reference not found.",404);
 if(order.status!=="pending")return fail("Payment QR is available only while the order is pending.",410);
 if(!env.PAYMENT_UPI_VPA)return fail("Direct UPI receiving VPA is not configured.",503);
 const uri=createUpiPaymentUri(env.PAYMENT_UPI_VPA,Number(order.amount_paise),order.payment_ref,order.description);
 return page(createOfferQrSvg(uri),"image/svg+xml; charset=utf-8",{"cache-control":"no-store","content-disposition":'inline; filename="upi-payment-qr.svg"'});
}
async function routeApi(req,env,url){
 const p=url.pathname;
 if(p==="/api/health"&&req.method==="GET")return json({status:"ok",service:"marathi-design-studio-platform",db:!!env.DB,analytics:!!env.ANALYTICS_QUEUE});
 if(p==="/api/admin/payments"&&req.method==="GET")return adminPayments(req,env,url);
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
 m=p.match(/^\/api\/payments\/(MDS-[A-F0-9]{24})\/qr\.svg$/);if(m&&req.method==="GET")return paymentQr(env,m[1]);
 m=p.match(/^\/api\/payments\/(MDS-[A-F0-9]{24})\/utr$/);if(m&&req.method==="POST")return submitUtr(req,env,m[1]);
 m=p.match(/^\/api\/admin\/payments\/(MDS-[A-F0-9]{24})\/(verify|reject|reverse)$/);if(m&&req.method==="POST")return adminPayment(req,env,m[1],m[2]);
 return fail("API route not found.",404);
}
export default{
 async fetch(req,env){
  const url=new URL(req.url);
  try{
   if(url.pathname.startsWith("/api/")){if(req.method!=="GET")sameOrigin(req,url);return await routeApi(req,env,url);}
   const m=url.pathname.match(/^\/o\/([a-f0-9]{32})(?:\/(poster\.svg|qr\.svg))?$/);
   if(m&&req.method==="GET"){
    const row=await getOffer(env,m[1]);
    if(!(await isActive(env,row)))return page('<!doctype html><html lang="mr"><meta charset="utf-8"><title>ऑफर उपलब्ध नाही</title><h1>ही ऑफर सध्या उपलब्ध नाही.</h1><p><a href="/">मराठी पोस्टर तयार करा</a></p></html>',"text/html; charset=utf-8",{"cache-control":"no-store"});
    if(m[2]==="poster.svg")return page(posterSvg(row,url.origin),"image/svg+xml; charset=utf-8",{"cache-control":"no-store","content-disposition":'inline; filename="offer.svg"'});
    if(m[2]==="qr.svg")return page(createOfferQrSvg(url.origin+"/o/"+row.slug+"?src=qr"),"image/svg+xml; charset=utf-8",{"cache-control":"no-store","content-disposition":'inline; filename="offer-qr.svg"'});
    return page(offerHtml(row,url),"text/html; charset=utf-8",{"cache-control":"no-store","content-security-policy":"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'","x-frame-options":"DENY"});
   }
   if(url.pathname.startsWith("/api/")||url.pathname.startsWith("/o/"))return fail("Method not allowed.",405);
   if(env.ASSETS)return await serveStaticAsset(req,env);
   return fail("Static assets binding is unavailable.",503);
  }catch(error){const status=/Owner token|Owner authorization/.test(error.message)?403:/Too many requests/.test(error.message)?429:/not found/i.test(error.message)?404:400;return fail(error.message||"Unexpected server error.",status);}
 },
 async queue(batch,env){
  for(const msg of batch.messages){try{
   const item=msg.body||{};
   if(!/^[a-f0-9]{32}$/.test(item.event_id||"")||!/^[a-f0-9]{32}$/.test(item.offer_id||"")||!EVENTS.has(item.event_type)||!/^\d{4}-\d{2}-\d{2}$/.test(item.event_day||"")){msg.ack();continue;}
   const now=Date.now(),insert=await env.DB.prepare("INSERT OR IGNORE INTO offer_events(event_id,offer_id,event_type,event_day,created_at) SELECT ?,?,?,?,? WHERE EXISTS(SELECT 1 FROM offers WHERE id=?)").bind(item.event_id,item.offer_id,item.event_type,item.event_day,now,item.offer_id).run();
   if(Number(insert.meta?.changes||0)===1){const col={page_view:"page_views",whatsapp_click:"whatsapp_clicks",share:"shares",qr_scan:"qr_scans"}[item.event_type];await env.DB.prepare("INSERT INTO daily_offer_metrics(offer_id,event_day,"+col+",updated_at) VALUES(?,?,1,?) ON CONFLICT(offer_id,event_day) DO UPDATE SET "+col+"="+col+"+1,updated_at=excluded.updated_at").bind(item.offer_id,item.event_day,now).run();}
   msg.ack();
  }catch{msg.retry();}}
 }
};
