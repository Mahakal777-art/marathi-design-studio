import test from "node:test";
import { buildBusinessPosterLayers } from "../js/core/business-poster-layouts.mjs";
import { createStudioProject } from "../js/core/studio-content.mjs";
import assert from "node:assert/strict";
import { BUSINESS_TEMPLATE_PACKS, applyBusinessTemplate } from "../js/business-template-packs.mjs";
import worker, { validateOfferInput, escapeHtml, normalizeIndianWhatsApp, createUpiPaymentUri, validateUtr, createOfferQrSvg, sha256Hex, paymentsEnabled } from "../worker/src/index.mjs";
import { MESSAGES } from "../js/i18n.mjs";

test("six business template packs preserve business identity fields",()=>{
 assert.equal(BUSINESS_TEMPLATE_PACKS.length,6);
 const form={bizName:"महालक्ष्मी",bizHead:"जुनी",bizPhone:"9876543210"};
 const next=applyBusinessTemplate(form,"coaching-new-batch");
 assert.equal(next.bizName,form.bizName);assert.equal(next.bizPhone,form.bizPhone);
 assert.equal(next.bizTemplateVersion,1);assert.match(next.bizHead,/बॅच/);
 assert.throws(()=>applyBusinessTemplate(form,"clinic-claims"),/Unknown/);
});
test("offer validation bounds text, Indian phone and expiry",()=>{
 const v=validateOfferInput({business:{name:"महालक्ष्मी",phone:"9876543210"},offer:{headline:"नवीन ऑफर"}});
 assert.equal(v.business.phone_e164,"+919876543210");
 assert.throws(()=>validateOfferInput({business:{name:"महालक्ष्मी",phone:"12345"},offer:{headline:"ऑफर"}}),/Indian WhatsApp/);
 assert.throws(()=>validateOfferInput({business:{name:"महालक्ष्मी",phone:"9876543210"},offer:{headline:"ऑफर",expires_at:new Date(Date.now()+100*86400000).toISOString()}}),/90 days/);
});
test("HTML escapes merchant-controlled text",()=>{
 assert.equal(escapeHtml("<tag>&"),"&lt;tag&gt;&amp;");
 assert.equal(normalizeIndianWhatsApp("+91 98765-43210"),"919876543210");
});
test("UPI intent encodes test VPA, payee name, INR amount and unique reference",()=>{
 const uri=createUpiPaymentUri("merchant@example","QA Payee",9900,"MDS-0123456789ABCDEF01234567","Pro monthly");
 const params=new URL(uri.replace("upi://pay","https://upi.invalid")).searchParams;
 assert.equal(params.get("pa"),"merchant@example");assert.equal(params.get("pn"),"QA Payee");assert.equal(params.get("am"),"99.00");
 assert.equal(params.get("cu"),"INR");assert.equal(params.get("tr"),"MDS-0123456789ABCDEF01234567");
 assert.ok(!uri.includes("+"),"UPI intent must encode spaces as %20, not plus");
 assert.match(uri,/tn=Pro%20monthly/);
});
test("UTR validation requires exactly 12 digits",()=>{
 assert.equal(validateUtr(" 123456789012 "),"123456789012");
 assert.throws(()=>validateUtr("123"),/12-digit/);
 assert.throws(()=>validateUtr("12345678901A"),/12-digit/);
});

import { readFileSync } from "node:fs";
const workerSource=readFileSync(new URL("../worker/src/index.mjs",import.meta.url),"utf8");
const editorSource=readFileSync(new URL("../js/app.mjs",import.meta.url),"utf8");
const offerPageSource=readFileSync(new URL("../js/offer-page.mjs",import.meta.url),"utf8");
const htmlSource=readFileSync(new URL("../index.html",import.meta.url),"utf8");
const serviceWorker=readFileSync(new URL("../sw.js",import.meta.url),"utf8");
const registerSource=readFileSync(new URL("../js/register-sw.js",import.meta.url),"utf8");
const ownerHtml=readFileSync(new URL("../owner.html",import.meta.url),"utf8");
const ownerSource=readFileSync(new URL("../js/owner.mjs",import.meta.url),"utf8");
const checkoutHtml=readFileSync(new URL("../checkout.html",import.meta.url),"utf8");
const checkoutSource=readFileSync(new URL("../js/checkout.mjs",import.meta.url),"utf8");
const i18nSource=readFileSync(new URL("../js/i18n.mjs",import.meta.url),"utf8");
const migration=readFileSync(new URL("../worker/migrations/0001_model3.sql",import.meta.url),"utf8");
const adminSessionMigration=readFileSync(new URL("../worker/migrations/0003_admin_sessions.sql",import.meta.url),"utf8");
const idempotencyMigration=readFileSync(new URL("../worker/migrations/0004_idempotency_request_fingerprint.sql",import.meta.url),"utf8");
const suffixMigration=readFileSync(new URL("../worker/migrations/0007_payment_order_unique_paise_suffix.sql",import.meta.url),"utf8");

test("offer INSERT placeholder count matches its 15 bound values",()=>{
 const sql=workerSource.match(/INSERT INTO offers[^"]+VALUES\(([^"]+)\)/)?.[1];
 assert.ok(sql,"Offer INSERT SQL must exist");
 assert.equal((sql.match(/\?/g)||[]).length,15,sql);
});

test("offer pages, posters and unavailable responses are not cacheable",()=>{
 assert.match(workerSource,/cache-control":"no-store"/);
 assert.match(workerSource,/if\(!\(await isActive\(env,row\)\)\).*cache-control/);
});

test("UTR submission is rate limited and its ledger writes are batched",()=>{
 const fn=workerSource.slice(workerSource.indexOf("async function submitUtr"),workerSource.indexOf("async function adminPayment"));
 assert.match(fn,/await limit\(req,env,"utr-submit:/);
 assert.match(fn,/env\.DB\.batch\(/);
 assert.match(fn,/Customer-submitted UTR; not verified by bank statement/);
});

test("offer management code is revealed once with a copy control and recovery guidance",()=>{
 assert.match(htmlSource,/id="offerOwnerTokenPanel"/);
 assert.match(htmlSource,/id="btnCopyOfferOwnerToken"/);
 assert.match(editorSource,/navigator\.clipboard\.writeText\(token\)/);
 assert.match(editorSource,/offerOwnerTokenPanel.*hidden=true/);
 assert.ok(htmlSource.includes("कोड हरवल्यास पुनर्प्राप्ती उपलब्ध नाही; या ब्राउझरमधून ऑफर व्यवस्थापित करता येणार नाही"));
});

test("UPI checkout reads VPA and payee name from env config and copies the receiving VPA",()=>{
 assert.match(workerSource,/env\?\.UPI_VPA\|\|env\?\.PAYMENT_UPI_VPA/);
 assert.match(workerSource,/env\?\.UPI_PAYEE_NAME\|\|env\?\.PAYMENT_PAYEE_NAME/);
 assert.match(checkoutHtml,/id="upiId"/);
 assert.match(checkoutHtml,/id="payeeName"/);
 assert.match(checkoutHtml,/id="copyUpiButton"/);
 assert.match(checkoutHtml,/id="exactAmount"/);
 assert.match(checkoutSource,/navigator\.clipboard\.writeText/);
 assert.match(editorSource,/location\.href="\/checkout\.html\?plan="/);
 assert.doesNotMatch(workerSource,/ptaxis/);
});

test("service worker excludes API and offer pages from every cache strategy",()=>{
 assert.match(serviceWorker,/url\.pathname\.startsWith\("\/api\/"\) \|\| url\.pathname\.startsWith\("\/o\/"\)/);
});

test("payment schema enforces globally unique normalized UTR values",()=>{
 assert.match(migration,/utr_normalized TEXT UNIQUE/);
});
test("offer-create idempotency migration adds nullable request fingerprint without rewriting existing rows",()=>{
 assert.match(idempotencyMigration,/ALTER TABLE idempotency_keys ADD COLUMN request_fingerprint_hash TEXT/);
 assert.match(idempotencyMigration,/VALUES\(4,'offer-create-request-fingerprint'/);
 assert.match(workerSource,/request_fingerprint_hash/);
});



test("Worker maps the canonical site root to the uploaded index asset through ASSETS",()=>{
 assert.ok(workerSource.includes('if(assetUrl.pathname==="/"){'));
 assert.ok(workerSource.includes('assetRequest=new Request(assetUrl.toString(),{method:req.method,headers});'));
 assert.ok(workerSource.includes("const response=await env.ASSETS.fetch(assetRequest);"));
 assert.ok(workerSource.includes('if(env.ASSETS&&typeof env.ASSETS.fetch==="function")return await serveStaticAsset(req,env);'));
});


test("static asset dispatch maps root to index and assigns strict MIME types",async()=>{
 let requestedPath="";
 const env={ASSETS:{fetch:async request=>{requestedPath=new URL(request.url).pathname;return new Response(new Uint8Array([97,115,115,101,116,45,98,111,100,121]),{status:200});}}};
 const moduleResponse=await worker.fetch(new Request("https://studio.test/js/app.mjs"),env);
 assert.equal(requestedPath,"/js/app.mjs");
 assert.equal(moduleResponse.headers.get("content-type"),"text/javascript; charset=utf-8");
 assert.equal(moduleResponse.headers.get("x-content-type-options"),"nosniff");
 assert.equal(moduleResponse.headers.get("cache-control"),"public, max-age=3600");
 assert.equal(moduleResponse.headers.get("permissions-policy"),"camera=(), microphone=(), geolocation=()");
 assert.equal(moduleResponse.headers.get("strict-transport-security"),"max-age=31536000; includeSubDomains; preload");
 assert.equal(await moduleResponse.text(),"asset-body");
 const rootResponse=await worker.fetch(new Request("https://studio.test/"),env);
 assert.equal(requestedPath,"/index.html");
 assert.equal(rootResponse.headers.get("content-type"),"text/html; charset=utf-8");
 assert.ok(rootResponse.headers.get("content-security-policy").includes("frame-ancestors 'none'"));
 assert.ok(rootResponse.headers.get("content-security-policy").includes("connect-src 'self' blob:"));
 assert.ok(!rootResponse.headers.get("content-security-policy").includes("connect-src 'self';"));
});


test("offer and payment QR generator emits a standards-compliant SVG matrix",()=>{
 const svg=createOfferQrSvg("upi://pay?pa=merchant%40example&am=99.00&cu=INR&tr=MDS-0123456789ABCDEF01234567");
 assert.ok(svg.startsWith("<svg"));
 assert.ok(svg.includes('xmlns="http://www.w3.org/2000/svg"'));
 assert.ok(svg.includes("<path"));
 assert.ok(svg.includes("Scan to open this offer"));
 assert.throws(()=>createOfferQrSvg(""),/QR payload/);
});

test("offer and UPI checkout expose QR links and record QR-origin visits",()=>{
 assert.ok(workerSource.includes("poster\\.svg|qr\\.svg"));
 assert.ok(workerSource.includes('if(m[2]==="qr.svg")return page(createOfferQrSvg(url.origin+"/o/"+row.slug+"?src=qr")'));
 assert.ok(workerSource.includes("paymentQr(env,m[1])"));
 assert.match(checkoutHtml,/id="qrImage"/);
 assert.match(checkoutSource,/\/qr\.svg/);
 assert.match(workerSource,/\/api\/payments\/\{payment_ref\}\\\.svg|qr\\.svg/);
 assert.ok(offerPageSource.includes('track("qr_scan")'));
});


test("public offer QR panel uses a defined escaped QR asset URL",()=>{
 assert.ok(workerSource.includes("safeQr=escapeHtml(qr)"));
 assert.ok(workerSource.includes("src=\"'+safeQr+'\""));
});


test("owner console uses expiring server-side sessions instead of persisting the admin token",()=>{
 assert.ok(workerSource.includes('if(p==="/api/admin/session"&&req.method==="POST")return adminSessionLogin(req,env);'));
 assert.ok(workerSource.includes('if(p==="/api/admin/session"&&req.method==="DELETE")return adminSessionLogout(req,env);'));
 assert.ok(workerSource.includes("async function requireAdminSession"));
 assert.ok(workerSource.includes("expires_at>?"));
 assert.ok(workerSource.includes("ADMIN_SESSION_TTL_MS=15*60*1000"));
 assert.ok(adminSessionMigration.includes("CREATE TABLE IF NOT EXISTS admin_sessions"));
 assert.ok(ownerHtml.includes('id="adminToken"'));
 assert.ok(ownerHtml.includes('id="paymentList"'));
 assert.ok(ownerSource.includes("sessionStorage.setItem(STORAGE_KEY,token)"));
 assert.ok(ownerSource.includes("independently confirm the exact credit"));
 assert.ok(ownerSource.includes('"/api/admin/payments?status="'));
 assert.ok(ownerSource.includes('sessionStorage.removeItem("mds_owner_admin_token")'));
});

test("owner console login password field is inside a submitting form",async()=>{
 const response=await worker.fetch(new Request("https://studio.test/owner"),{});
 const html=await response.text();
 assert.ok(html.includes('<form id="loginForm" novalidate>'));
 assert.ok(html.includes('<input id="token" name="token" type="password" autocomplete="current-password" spellcheck="false" required>'));
 assert.ok(html.includes('<button id="loginButton" type="submit">Unlock owner console</button>'));
 assert.ok(html.includes('$("loginForm").addEventListener("submit",e=>{e.preventDefault();login();});'));
 assert.ok(!html.includes('$("token").addEventListener("keydown"'));
 const formStart=html.indexOf('<form id="loginForm"');
 const formEnd=html.indexOf('</form>',formStart);
 const inputAt=html.indexOf('<input id="token"');
 assert.ok(formStart>=0&&formEnd>formStart&&inputAt>formStart&&inputAt<formEnd,"password input must be inside the form");
});

test("owner payment transitions write events only after a conditional state change",()=>{
 assert.ok(workerSource.includes("if(Number(result[0]?.meta?.changes||0)!==1)return fail(\"Payment could not be verified"));
 assert.ok(workerSource.includes("WHERE id=? AND status='verified' AND verified_at=?"));
 assert.ok(workerSource.includes("WHERE id=? AND status='rejected' AND verified_at=?"));
 assert.ok(workerSource.includes("WHERE id=? AND status='reversed' AND reversed_at=?"));
});


test("owner payment list requires an active server session and validates status filters",async()=>{
 const admin="a".repeat(64),session="b".repeat(64);let queried=false;
 const env={ADMIN_VERIFICATION_TOKEN:admin,RATE_LIMIT_SALT:"admin-list-rate-limit-salt",DB:{prepare(sql){return{bind(...values){return{
  first:async()=>sql.includes("INSERT INTO rate_limit_buckets")?{hits:1}:sql.includes("FROM admin_sessions")?{active:1}:null,
  run:async()=>({meta:{changes:1}}),
  all:async()=>{queried=true;assert.deepEqual(values,["pending","pending"]);return{results:[{payment_ref:"MDS-0123456789ABCDEF01234567",status:"pending",amount_paise:9900}]};}
 };}};}}};
 const denied=await worker.fetch(new Request("https://studio.test/api/admin/payments?status=pending"),env);assert.equal(denied.status,403);
 const allowed=await worker.fetch(new Request("https://studio.test/api/admin/payments?status=pending",{headers:{Authorization:"Bearer "+session}}),env);
 assert.equal(allowed.status,200);assert.equal((await allowed.json()).payments.length,1);assert.equal(queried,true);
 const invalid=await worker.fetch(new Request("https://studio.test/api/admin/payments?status=anything",{headers:{Authorization:"Bearer "+session}}),env);assert.equal(invalid.status,400);
});

test("owner console is private, no-store and uses a per-response CSP nonce",async()=>{
 const response=await worker.fetch(new Request("https://studio.test/owner"),{});
 assert.equal(response.status,200);
 assert.equal(response.headers.get("cache-control"),"no-store");
 assert.equal(response.headers.get("x-frame-options"),"DENY");
 assert.equal(response.headers.get("permissions-policy"),"camera=(), microphone=(), geolocation=()");
 assert.equal(response.headers.get("strict-transport-security"),"max-age=31536000; includeSubDomains; preload");
 assert.match(response.headers.get("content-security-policy"),/script-src 'nonce-[a-f0-9]+'/);
 const html=await response.text();
 assert.ok(html.includes("Owner Console"));
 assert.ok(html.includes("Verify bank credit"));
 assert.ok(html.includes("sessionStorage"));
 assert.ok(html.includes("15-minute session"));
 assert.ok(html.includes('sessionStorage.removeItem("mds_owner_admin_token")'));
 assert.ok(html.includes('id="loginStatus"'));
});

test("admin sessions expire, reject tampering and revoke on logout",async()=>{
 const adminSecret="d".repeat(64),sessions=new Map(),auditRows=[];
 const env={ADMIN_VERIFICATION_TOKEN:adminSecret,RATE_LIMIT_SALT:"session-test-salt",DB:{
  prepare(sql){return{sql,bind(...values){return{sql,values,
   first:async()=>{
    if(sql.includes("INSERT INTO rate_limit_buckets"))return{hits:1};
    if(sql.includes("FROM admin_sessions")){const row=sessions.get(values[0]);return row&&!row.revoked_at&&row.expires_at>Date.now()?{active:1}:null;}
    return null;
   },
   run:async()=>{
    if(sql.startsWith("INSERT INTO admin_sessions"))sessions.set(values[0],{created_at:values[1],expires_at:values[2],revoked_at:null});
    else if(sql.startsWith("UPDATE admin_sessions")){const row=sessions.get(values[1]);if(row&&!row.revoked_at&&row.expires_at>values[2])row.revoked_at=values[0];}
    else if(sql.startsWith("INSERT INTO audit_events"))auditRows.push(values);
    return{meta:{changes:1}};
   },
   all:async()=>({results:[]})
  };}};}}
 };
 const login=await worker.fetch(new Request("https://studio.test/api/admin/session",{method:"POST",headers:{Origin:"https://studio.test","Content-Type":"application/json",Authorization:"Bearer "+adminSecret}}),env);
 assert.equal(login.status,201);const data=await login.json();assert.match(data.session_token,/^[a-f0-9]{64}$/);assert.ok(data.expires_at>Date.now());assert.ok(data.expires_at<=Date.now()+15*60*1000+1000);
 const auth={Authorization:"Bearer "+data.session_token};
 const valid=await worker.fetch(new Request("https://studio.test/api/admin/payments?status=pending",{headers:auth}),env);assert.equal(valid.status,200);
 const tampered=data.session_token.slice(0,-1)+(data.session_token.endsWith("0")?"1":"0");
 const altered=await worker.fetch(new Request("https://studio.test/api/admin/payments?status=pending",{headers:{Authorization:"Bearer "+tampered}}),env);assert.equal(altered.status,403);
 const hash=await sha256Hex(data.session_token);sessions.get(hash).expires_at=Date.now()-1;
 const expired=await worker.fetch(new Request("https://studio.test/api/admin/payments?status=pending",{headers:auth}),env);assert.equal(expired.status,403);
 const login2=await worker.fetch(new Request("https://studio.test/api/admin/session",{method:"POST",headers:{Origin:"https://studio.test","Content-Type":"application/json",Authorization:"Bearer "+adminSecret}}),env);
 const session2=await login2.json();
 const logout=await worker.fetch(new Request("https://studio.test/api/admin/session",{method:"DELETE",headers:{Origin:"https://studio.test","Content-Type":"application/json",Authorization:"Bearer "+session2.session_token},body:"{}"}),env);
 assert.equal(logout.status,200);
 const revoked=await worker.fetch(new Request("https://studio.test/api/admin/payments?status=pending",{headers:{Authorization:"Bearer "+session2.session_token}}),env);assert.equal(revoked.status,403);
 assert.ok(auditRows.length>=3);
});

test("manual verification rejects a concurrent state change without reporting success",async()=>{
 const token="b".repeat(64),session="c".repeat(64),sqls=[];
 const env={
  ADMIN_VERIFICATION_TOKEN:token,
  RATE_LIMIT_SALT:"manual-verify-rate-limit-salt",
  DB:{
   prepare(sql){
    return {
     sql,
     bind(...values){
      return {
       sql,
       values,
       first:async()=>sql.includes("INSERT INTO rate_limit_buckets")?{hits:1}:({id:"22222222222222222222222222222222",status:"pending",utr:"123456789012",validity_days:30,amount_paise:9900}),
       run:async()=>({meta:{changes:1}})
      };
     }
    };
   },
   batch:async statements=>{
    sqls.push(...statements.map(x=>x.sql));
    return [{meta:{changes:0}}];
   }
  }
 };
 const request=new Request("https://studio.test/api/admin/payments/MDS-0123456789ABCDEF01234567/verify",{
  method:"POST",
  headers:{Origin:"https://studio.test",Authorization:"Bearer "+session,"Content-Type":"application/json"},
  body:JSON.stringify({note:"synthetic test"})
 });
 const response=await worker.fetch(request,env);
 assert.equal(response.status,409);
 assert.ok(sqls[1].includes("status='verified' AND verified_at=?"));
 assert.ok(sqls[2].includes("status='verified' AND verified_at=?"));
 assert.ok(sqls[3].includes("status='verified' AND verified_at=?"));
});


test("UTR submission remains pending and writes audit rows only for its winning update",()=>{
 const source=workerSource.slice(workerSource.indexOf("async function submitUtr"),workerSource.indexOf("async function adminPayments"));
 assert.ok(source.includes("status='pending' AND utr_normalized=? AND utr_submitted_at=?"));
 assert.ok(source.includes("status='pending' AND utr_submitted_at=?"));
 assert.ok(source.includes("Payment remains pending until the account owner verifies"));
 assert.ok(!source.includes("payment_entitlements"));
});


test("health endpoint reports the actual ASSETS, D1 and queue bindings",async()=>{
 const response=await worker.fetch(new Request("https://studio.test/api/health"),{BUILD_SHA:"b".repeat(40),ASSETS:{fetch:async()=>new Response("ok")},DB:{},ANALYTICS_QUEUE:{send:async()=>{}}});
 assert.equal(response.status,200);
 const health=await response.json();assert.equal(health.commit_sha,"b".repeat(40));assert.equal(health.assets,true);assert.equal(health.db,true);assert.equal(health.analytics,true);
});


test("concurrent offer retries reserve one D1 idempotency key and create one offer",async()=>{
 const ownerToken="c".repeat(64),idem="12345678-1234-1234-1234-123456789abc";
 let storedResponse=null,storedFingerprint=null,row=null,createBatches=0,updateBatches=0;
 const db={
  prepare(sql){return{sql,bind(...values){return{sql,values,
   first:async()=>{
    if(sql.includes("INSERT INTO rate_limit_buckets"))return{hits:1};
    if(sql.includes("SELECT COUNT(*) AS count FROM offers"))return{count:0};
    if(sql.includes("SELECT 1 AS pro"))return null;
    if(sql.includes("SELECT response_json,request_fingerprint_hash FROM idempotency_keys"))return storedResponse?{response_json:storedResponse,request_fingerprint_hash:storedFingerprint}:null;
    if(sql.includes("SELECT o.*,b.name AS business_name"))return row;
    return null;
   },
   run:async()=>{if(sql.startsWith("UPDATE offers SET state='disabled'")&&row)row.state="disabled";return{meta:{changes:1}};},
   all:async()=>({results:[]})
  };}};},
  batch:async statements=>{
   const claim=statements[0].sql.includes("INSERT INTO idempotency_keys");
   const winner=claim&&!storedResponse;
   if(winner){
    storedResponse='{"state":"reserved"}';storedFingerprint=statements[0].values[2];createBatches++;
    const v=statements[2].values;
    row={id:v[0],business_id:v[1],slug:v[2],state:"published",headline:v[3],description:v[4],price_text:v[5],discount_text:v[6],validity_text:v[7],template_id:v[8],content_json:v[10],edit_token_hash:v[11],expires_at:v[12],published_at:v[13],updated_at:v[14],version:1,business_name:"QA Merchant",owner_name:"QA Owner",phone_e164:"+919876543210",address:"",operating_hours:""};
    storedResponse=statements[5].values[0];
   }else if(!claim){updateBatches++;if(row){row.headline="Updated QA offer";row.version+=1;row.state="published";}}
   return statements.map((_,i)=>({meta:{changes:winner?1:(!claim?1:0)}}));
  }
 };
 const env={DB:db,RATE_LIMIT_SALT:"qa-only-rate-limit-salt"};
 const payload={owner_token:ownerToken,business:{name:"QA Merchant",owner:"QA Owner",phone:"9876543210",address:"",hours:""},offer:{headline:"Initial QA offer",description:"Synthetic test",price:"₹99",discount:"",validity:"7 days",template_id:"retail-new-stock",expires_at:new Date(Date.now()+7*86400000).toISOString()}};
 const makeRequest=(path,method,body,headers={})=>new Request("https://studio.test"+path,{method,headers:{Origin:"https://studio.test","Content-Type":"application/json",...headers},body:JSON.stringify(body)});
 const responses=await Promise.all(Array.from({length:6},()=>worker.fetch(makeRequest("/api/offers","POST",payload,{"Idempotency-Key":idem}),env)));
 const bodies=await Promise.all(responses.map(r=>r.json()));
 assert.equal(responses.filter(r=>r.status===201).length,1);
 assert.ok(responses.every(r=>r.status===200||r.status===201));
 assert.equal(new Set(bodies.map(x=>x.slug)).size,1);
 assert.equal(createBatches,1);
 const first=bodies[0];assert.match(first.slug,/^[a-f0-9]{32}$/);assert.equal(row.state,"published");
 const replay=await worker.fetch(makeRequest("/api/offers","POST",payload,{"Idempotency-Key":idem}),env);
 assert.equal(replay.status,200);assert.deepEqual(await replay.json(),first);
 const changedPayload={...payload,offer:{...payload.offer,headline:"Different headline for same key"}};
 const beforeMismatch={createBatches,updateBatches,storedResponse,storedFingerprint,rowId:row.id,slug:row.slug};
 const mismatch=await worker.fetch(makeRequest("/api/offers","POST",changedPayload,{"Idempotency-Key":idem}),env);
 assert.equal(mismatch.status,409);assert.match((await mismatch.json()).error,/different or legacy request/);
 assert.equal(createBatches,beforeMismatch.createBatches);assert.equal(updateBatches,beforeMismatch.updateBatches);
 assert.equal(storedResponse,beforeMismatch.storedResponse);assert.equal(storedFingerprint,beforeMismatch.storedFingerprint);
 assert.equal(row.id,beforeMismatch.rowId);assert.equal(row.slug,beforeMismatch.slug);
 const updated=await worker.fetch(makeRequest("/api/offers/"+first.slug,"PUT",{...payload,offer:{...payload.offer,headline:"Updated QA offer"}},{"X-Offer-Edit-Token":ownerToken}),env);
 assert.equal(updated.status,200);assert.equal((await updated.json()).state,"published");assert.equal(updateBatches,1);
 const disabled=await worker.fetch(makeRequest("/api/offers/"+first.slug+"/disable","POST",{},{"X-Offer-Edit-Token":ownerToken}),env);
 assert.equal(disabled.status,200);assert.equal((await disabled.json()).state,"disabled");assert.equal(row.state,"disabled");
 const unauthorized=await worker.fetch(makeRequest("/api/offers/"+first.slug+"/disable","POST",{},{"X-Offer-Edit-Token":"d".repeat(64)}),env);
 assert.equal(unauthorized.status,403);
});

test("UPI order creation and UTR submission never activate an entitlement",async()=>{
 const ownerToken="e".repeat(64),slug="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",ref="MDS-0123456789ABCDEF01234567";
 const digest=await sha256Hex(ownerToken);let order=null;const batchSql=[];
 const offer={id:"11111111111111111111111111111111",business_id:"22222222222222222222222222222222",slug,state:"published",edit_token_hash:digest,business_name:"QA Merchant",phone_e164:"+919876543210",version:1};
 const db={
  prepare(sql){return{sql,bind(...values){return{sql,values,first:async()=>{
   if(sql.includes("INSERT INTO rate_limit_buckets"))return{hits:1};
   if(sql.includes("SELECT o.*,b.name AS business_name"))return offer;
   if(sql.includes("FROM payment_orders WHERE payment_ref"))return order;
   return null;
  },run:async()=>({meta:{changes:1}})};}};},
  batch:async statements=>{
   batchSql.push(...statements.map(x=>x.sql));
   if(statements[0].sql.startsWith("INSERT INTO payment_orders")){
    const v=statements[0].values;order={id:v[0],payment_ref:v[1],business_id:v[2],offer_id:v[3],plan_code:v[4],amount_paise:v[5],status:"pending",description:v[6],validity_days:v[7],created_at:v[8],utr:null};
   }else if(statements[0].sql.startsWith("UPDATE payment_orders SET utr=")){
    const v=statements[0].values;order.utr=v[0];order.utr_normalized=v[1];order.utr_submitted_at=v[2];
   }
   return statements.map(()=>({meta:{changes:1}}));
  }
 };
 const env={DB:db,RATE_LIMIT_SALT:"qa-only-rate-limit-salt",UPI_VPA:"qa@example",UPI_PAYEE_NAME:"QA Merchant"};
 const make=(path,body,headers={})=>new Request("https://studio.test"+path,{method:"POST",headers:{Origin:"https://studio.test","Content-Type":"application/json",...headers},body:JSON.stringify(body)});
 const created=await worker.fetch(make("/api/offers/"+slug+"/payments",{plan_code:"pro_monthly"},{"X-Offer-Edit-Token":ownerToken}),env);
 assert.equal(created.status,201);const intent=await created.json();assert.equal(intent.status,"pending");assert.equal(intent.amount_paise,9901);assert.ok(intent.upi_uri.startsWith("upi://pay?"));assert.equal(order.status,"pending");
 const submitted=await worker.fetch(make("/api/payments/"+ref+"/utr",{utr:"123456789012"}),env);
 assert.equal(submitted.status,202);const result=await submitted.json();assert.equal(result.status,"pending");assert.equal(order.status,"pending");assert.equal(order.utr_normalized,"123456789012");
 const duplicate=await worker.fetch(make("/api/payments/"+ref+"/utr",{utr:"123456789012"}),env);
 assert.equal(duplicate.status,409);assert.ok(!batchSql.some(sql=>sql.includes("payment_entitlements")));
 assert.ok(batchSql.some(sql=>sql.includes("utr_submitted")));
});


test("manual owner verification activates entitlement only after pending UTR and reversal revokes it",async()=>{
 const token="f".repeat(64),session="e".repeat(64),sqlBatches=[];
 const order={id:"33333333333333333333333333333333",payment_ref:"MDS-0123456789ABCDEF01234567",status:"pending",utr:null,amount_paise:9900,validity_days:30};
 const env={ADMIN_VERIFICATION_TOKEN:token,RATE_LIMIT_SALT:"owner-verify-rate-limit-salt",DB:{
  prepare(sql){return{sql,bind(...values){return{sql,values,first:async()=>sql.includes("INSERT INTO rate_limit_buckets")?{hits:1}:order,run:async()=>({meta:{changes:1}})};}};},
  batch:async statements=>{sqlBatches.push(statements.map(x=>x.sql));return statements.map(()=>({meta:{changes:1}}));}
 }};
 const request=(action,auth,body)=>new Request("https://studio.test/api/admin/payments/"+order.payment_ref+"/"+action,{method:"POST",headers:{Origin:"https://studio.test","Content-Type":"application/json",...(auth?{Authorization:"Bearer "+auth}:{})},body:JSON.stringify(body||{})});
 const denied=await worker.fetch(request("verify","",{}),env);assert.equal(denied.status,403);assert.equal(sqlBatches.length,0);
 const missingUtr=await worker.fetch(request("verify",session,{}),env);assert.equal(missingUtr.status,409);assert.equal(sqlBatches.length,0);
 order.utr="123456789012";
 const verified=await worker.fetch(request("verify",session,{note:"Synthetic unit-test bank-credit attestation"}),env);
 assert.equal(verified.status,200);assert.equal((await verified.json()).status,"verified");
 assert.ok(sqlBatches[0][1].includes("INSERT OR IGNORE INTO payment_entitlements"));
 assert.ok(sqlBatches[0][1].includes("status='verified' AND verified_at=?"));
 assert.ok(sqlBatches[0][2].includes("payment_events"));
 assert.ok(sqlBatches[0][3].includes("audit_events"));
 order.status="verified";
 const reversed=await worker.fetch(request("reverse",session,{note:"Synthetic unit-test reversal reference QA-1"}),env);
 assert.equal(reversed.status,200);assert.equal((await reversed.json()).status,"reversed");
 assert.ok(sqlBatches[1][1].includes("UPDATE payment_entitlements SET status='revoked'"));
 assert.ok(sqlBatches[1][2].includes("payment_events"));
 assert.ok(sqlBatches[1][3].includes("payment.reversed"));
});


test("an ASSETS object without fetch fails closed and is reported unhealthy",async()=>{
 const env={ASSETS:{},DB:{},ANALYTICS_QUEUE:{}};
 const health=await worker.fetch(new Request("https://studio.test/api/health"),env);
 assert.equal((await health.json()).assets,false);
 const root=await worker.fetch(new Request("https://studio.test/"),env);
 assert.equal(root.status,503);
 assert.match((await root.json()).error,/Static assets binding is unavailable/);
});


test("disabled offer renders a noindex unavailable page without publishing offer content",async()=>{
 const slug="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
 const row={id:"44444444444444444444444444444444",business_id:"55555555555555555555555555555555",slug,state:"disabled",headline:"Secret disabled offer",expires_at:Date.now()+86400000,business_name:"QA Merchant"};
 const DB={prepare(sql){return{bind(){return{first:async()=>row,run:async()=>({meta:{changes:1}})}}}}};
 const response=await worker.fetch(new Request("https://studio.test/o/"+slug),{DB});
 assert.equal(response.status,200);assert.equal(response.headers.get("x-robots-tag"),"noindex, nofollow");
 const html=await response.text();assert.match(html,/ऑफर उपलब्ध नाही/);assert.ok(!html.includes("Secret disabled offer"));
});


test("deleted offer public URL returns 404",async()=>{
 const DB={prepare(){return{bind(){return{first:async()=>null}}}}};
 const response=await worker.fetch(new Request("https://studio.test/o/cccccccccccccccccccccccccccccccc"),{DB});
 assert.equal(response.status,404);assert.match(await response.text(),/Offer not found/);
});

test("Worker enforces source-declared route methods and fails closed for unknown paths",async()=>{
 const env={ASSETS:{fetch:async()=>new Response("missing",{status:404,headers:{"content-type":"text/plain","cache-control":"no-store"}})}};
 const call=(path,method="GET",body=undefined)=>worker.fetch(new Request("https://studio.test"+path,{method,...(body===undefined?{}:{headers:{"Content-Type":"application/json",Origin:"https://studio.test"},body:JSON.stringify(body)})}),env);
 const healthWrong=await call("/api/health","POST",{});
 assert.equal(healthWrong.status,405);assert.equal(healthWrong.headers.get("allow"),"GET");
 const offerWrong=await call("/api/offers/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","GET");
 assert.equal(offerWrong.status,405);assert.equal(offerWrong.headers.get("allow"),"PUT");
 const sessionWrong=await call("/api/admin/session","GET");
 assert.equal(sessionWrong.status,405);assert.equal(sessionWrong.headers.get("allow"),"POST, DELETE");
 const ownerWrong=await call("/owner","POST",{});
 assert.equal(ownerWrong.status,405);assert.equal(ownerWrong.headers.get("allow"),"GET");
 const publicWrong=await call("/o/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","POST",{});
 assert.equal(publicWrong.status,405);assert.equal(publicWrong.headers.get("allow"),"GET");
 assert.equal((await call("/api/not-a-route")).status,404);
 assert.equal((await call("/api/not-a-route","POST",{})).status,404);
 assert.equal((await call("/o/not-a-valid-slug")).status,404);
 assert.equal((await call("/__route_audit_unknown__")).status,404);
 assert.equal((await call("/__route_audit_unknown__","POST",{})).status,405);
 const trailing=await call("/api/health/");
 assert.equal(trailing.status,308);assert.equal(trailing.headers.get("location"),"https://studio.test/api/health");
 const ownerTrailing=await call("/owner/");
 assert.equal(ownerTrailing.status,308);assert.equal(ownerTrailing.headers.get("location"),"https://studio.test/owner");
});

test("disabled offer route and poster/QR assets never expose disabled merchant content",async()=>{
 const slug="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
 const row={id:"44444444444444444444444444444444",business_id:"55555555555555555555555555555555",slug,state:"disabled",headline:"Secret disabled offer",expires_at:Date.now()+86400000,business_name:"QA Merchant"};
 const DB={prepare(){return{bind(){return{first:async()=>row,run:async()=>({meta:{changes:1}})}}}}};
 for(const path of ["/o/"+slug,"/o/"+slug+"/poster.svg","/o/"+slug+"/qr.svg"]){
  const response=await worker.fetch(new Request("https://studio.test"+path),{DB});
  assert.equal(response.status,200);assert.equal(response.headers.get("x-robots-tag"),"noindex, nofollow");
  const html=await response.text();assert.match(html,/ऑफर उपलब्ध नाही/);assert.ok(!html.includes("Secret disabled offer"));
 }
});

test("API method inventory is declared once in Worker source",()=>{
 assert.ok(workerSource.includes("const API_ROUTE_METHODS=Object.freeze(["));
 assert.equal(workerSource.split("\n").filter(line=>line.trim().startsWith('["/api/')).length,15);
 assert.ok(workerSource.includes('["/api/events","POST"]'));
 assert.ok(workerSource.includes('["/api/admin/events","GET"]'));
});

test("service worker update and offline fallback are route-safe",()=>{
 assert.match(serviceWorker,/v44-occasions/);
 assert.ok(serviceWorker.includes('"/posters.html"'));
 assert.ok(serviceWorker.includes('"/css/poster-gallery.css"'));
 assert.ok(serviceWorker.includes('"/js/poster-gallery.mjs"'));
 assert.ok(serviceWorker.includes('"/js/core/poster-templates.mjs"'));
 assert.ok(serviceWorker.includes('url.pathname === "/" || url.pathname === "/index.html"'));
 assert.ok(serviceWorker.includes('url.pathname === "/owner" || url.pathname.startsWith("/owner/")'));
 assert.ok(serviceWorker.includes('await cache.match(request, { ignoreSearch: true })') && serviceWorker.includes('? await cache.match("/index.html") : null') && serviceWorker.includes('if (!cached.redirected) return cached;') && serviceWorker.includes('return new Response(await cached.blob()') && !serviceWorker.includes('? (await cache.match("/index.html")) : Response.error()'));
 assert.match(registerSource,/mds-sw-reload-v22/);
});


test("business poster variants produce six distinct palette layouts and omit empty optional content", () => {
  const project = createStudioProject("business");
  project.content.form = { ...project.content.form, bizName: "श्री गणेश किराणा स्टोअर्स आणि सुपरमार्केट", bizHead: "", bizDesc: "", bizBadge: "", bizPrice: "", bizValid: "", bizPhone: "", bizOwner: "", bizAddress: "" };
  const variants = ["retail-premium","retail-local","food-premium","food-local","salon-premium","salon-local"];
  const backgrounds = new Set();
  for (const posterTemplate of variants) {
    project.content.state.biz.posterTemplate = posterTemplate;
    const layers = buildBusinessPosterLayers(project);
    const byId = new Map(layers.map(layer => [layer.id, layer]));
    assert.ok(byId.has("business-name"));
    assert.equal(byId.get("business-name").text, project.content.form.bizName);
    assert.equal(byId.has("business-headline"), false, "empty headline leaves no layer");
    assert.equal(byId.has("business-description"), false, "empty description leaves no layer");
    assert.equal(byId.has("business-badge"), false, "empty badge leaves no layer");
    assert.equal(byId.has("business-price"), false, "empty price leaves no layer");
    assert.equal(byId.has("business-validity"), false, "empty validity leaves no layer");
    assert.equal(byId.has("photo-biz"), false, "no empty photo placeholder is rendered");
    assert.equal(byId.has("business-contact-strip"), false, "empty contact fields remove the footer band");
    backgrounds.add(byId.get("business-background").fill);
  }
  assert.equal(backgrounds.size, 6, "each category/style combination has its own palette");
});

test("business poster photo and contact rows appear only when their fields exist", () => {
  const project = createStudioProject("business");
  project.content.form = { ...project.content.form, bizName: "हॉटेल महाराष्ट्र", bizHead: "घरगुती चव", bizPhone: "9876543210", bizAddress: "पुणे" };
  project.content.state.biz.type = "हॉटेल";
  project.content.assetIds.biz = "food-photo";
  const layers = buildBusinessPosterLayers(project);
  const byId = new Map(layers.map(layer => [layer.id, layer]));
  assert.equal(byId.get("photo-biz").visible, true);
  assert.equal(byId.get("business-phone").visible, true);
  assert.equal(byId.get("business-address").visible, true);
  assert.equal(byId.get("business-headline").visible, true);
});

const atomicMigration=readFileSync(new URL("../worker/migrations/0005_offer_event_daily_metrics_atomic.sql",import.meta.url),"utf8");

test("request body limit is enforced on streamed bytes without Content-Length",async()=>{
 const slug="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
 const offer={id:"11111111111111111111111111111111",business_id:"22222222222222222222222222222222",slug,state:"published",expires_at:Date.now()+86400000,business_name:"QA Merchant"};
 const env={RATE_LIMIT_SALT:"body-limit-test-salt",DB:{prepare(sql){return{sql,bind(){return{
  first:async()=>sql.includes("SELECT o.*")?offer:{hits:1},
  run:async()=>({meta:{changes:1}}),
  all:async()=>({results:[]})
 };}};}}};
 const makeStreamRequest=(payload)=>{
  const bytes=new TextEncoder().encode(payload);
  const stream=new ReadableStream({start(controller){controller.enqueue(bytes);controller.close();}});
  return new Request("https://studio.test/api/offers/"+slug+"/events",{method:"POST",headers:{Origin:"https://studio.test","Content-Type":"application/json"},body:stream,duplex:"half"});
 };
 const oversized=makeStreamRequest(JSON.stringify({event_type:"page_view",padding:"x".repeat(4096)}));
 assert.equal(oversized.headers.get("Content-Length"),null,"test must not rely on Content-Length");
 const tooLarge=await worker.fetch(oversized,env);
 assert.equal(tooLarge.status,413);
 assert.match((await tooLarge.json()).error,/too large/i);
 const multibyte=makeStreamRequest(JSON.stringify({event_type:"page_view",padding:"म".repeat(700)}));
 assert.equal(multibyte.headers.get("Content-Length"),null);
 const tooManyBytes=await worker.fetch(multibyte,env);
 assert.equal(tooManyBytes.status,413,"UTF-8 bytes, not UTF-16 characters, must count toward the limit");
});

test("origin checks reject hostile browser origins and allow server-to-server requests",async()=>{
 const admin="a".repeat(64);
 const env={ADMIN_VERIFICATION_TOKEN:admin,RATE_LIMIT_SALT:"origin-test-salt",DB:{prepare(sql){return{sql,bind(){return{
  first:async()=>sql.includes("INSERT INTO rate_limit_buckets")?{hits:1}:null,
  run:async()=>({meta:{changes:1}}),
  all:async()=>({results:[]})
 };}};}}};
 const call=(headers)=>worker.fetch(new Request("https://studio.test/api/admin/session",{method:"POST",headers:{"Content-Type":"application/json",...headers},body:"{}"}),env);
 const hostile=await call({Origin:"https://evil.example"});
 assert.equal(hostile.status,403);
 assert.match((await hostile.json()).error,/Cross-origin/);
 const serverToServer=await call({});
 assert.equal(serverToServer.status,403);
 assert.match((await serverToServer.json()).error,/Owner authorization required/);
 const sameOrigin=await call({Origin:"https://studio.test"});
 assert.equal(sameOrigin.status,403);
 assert.match((await sameOrigin.json()).error,/Owner authorization required/);
 const wrongType=await worker.fetch(new Request("https://studio.test/api/admin/session",{method:"POST",headers:{Origin:"https://studio.test","Content-Type":"text/plain"},body:"{}"}),env);
 assert.equal(wrongType.status,400);
 assert.match((await wrongType.json()).error,/Content-Type must be application\/json/);
});

test("unexpected internal errors return a generic message without leaking details",async()=>{
 const env={DB:{prepare(){throw new Error("SQLITE_ERROR: no such table: internal_secret_table");}}};
 const original=console.error;const logged=[];console.error=(...args)=>logged.push(args.join(" "));
 try{
  const response=await worker.fetch(new Request("https://studio.test/o/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),env);
  assert.equal(response.status,500);
  const text=await response.text();
  assert.equal(text.includes("SQLITE"),false);
  assert.equal(text.includes("internal_secret_table"),false);
  assert.deepEqual(JSON.parse(text),{error:"Unexpected server error."});
  assert.equal(logged.length,1);
 }finally{console.error=original;}
});

test("admin payment endpoints are rate limited",async()=>{
 const admin="a".repeat(64),session="b".repeat(64);
 const env={ADMIN_VERIFICATION_TOKEN:admin,RATE_LIMIT_SALT:"admin-rate-limit-salt",DB:{prepare(sql){return{sql,bind(){return{
  first:async()=>sql.includes("INSERT INTO rate_limit_buckets")?{hits:121}:sql.includes("FROM admin_sessions")?{active:1}:null,
  run:async()=>({meta:{changes:1}}),
  all:async()=>({results:[]})
 };}};}}};
 const list=await worker.fetch(new Request("https://studio.test/api/admin/payments?status=pending",{headers:{Authorization:"Bearer "+session}}),env);
 assert.equal(list.status,429);
 const action=await worker.fetch(new Request("https://studio.test/api/admin/payments/MDS-0123456789ABCDEF01234567/verify",{method:"POST",headers:{Origin:"https://studio.test","Content-Type":"application/json",Authorization:"Bearer "+session},body:"{}"}),env);
 assert.equal(action.status,429);
 assert.match(workerSource,/await limit\(req,env,"admin-payments",120,60000\)/);
 assert.match(workerSource,/await limit\(req,env,"admin-payment-action",30,60000\)/);
});

test("payments honor PAYMENTS_ENABLED=false while preview defaults to enabled",async()=>{
 assert.equal(paymentsEnabled({}),true);
 assert.equal(paymentsEnabled({PAYMENTS_ENABLED:"false"}),false);
 assert.equal(paymentsEnabled({PAYMENTS_ENABLED:"true"}),true);
 const ownerToken="e".repeat(64),slug="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
 const offer={id:"11111111111111111111111111111111",business_id:"22222222222222222222222222222222",slug,state:"published",edit_token_hash:await sha256Hex(ownerToken),business_name:"QA Merchant",phone_e164:"+919876543210",version:1};
 const env={RATE_LIMIT_SALT:"payments-gate-salt",UPI_VPA:"qa@example",UPI_PAYEE_NAME:"QA Merchant",PAYMENTS_ENABLED:"false",DB:{prepare(sql){return{sql,bind(){return{
  first:async()=>sql.includes("SELECT o.*")?offer:{hits:1},
  run:async()=>({meta:{changes:1}}),
  all:async()=>({results:[]})
 };}};}}};
 const created=await worker.fetch(new Request("https://studio.test/api/offers/"+slug+"/payments",{method:"POST",headers:{Origin:"https://studio.test","Content-Type":"application/json","X-Offer-Edit-Token":ownerToken},body:JSON.stringify({plan_code:"pro_monthly"})}),env);
 assert.equal(created.status,503);
 const qr=await worker.fetch(new Request("https://studio.test/api/payments/MDS-0123456789ABCDEF01234567/qr.svg"),env);
 assert.equal(qr.status,503);
});

test("queue consumer persists all four event types once and retries on failure",async()=>{
 const calls=[];let fail=false;
 const env={DB:{prepare(sql){calls.push(sql);return{sql,bind(){return{run:async()=>{if(fail)throw new Error("D1 unavailable");return{meta:{changes:1}};}};}};}}};
 const acked=[],retried=[];
 const message=(body)=>({body,ack:()=>acked.push(body.event_id),retry:()=>retried.push(body.event_id)});
 const base={offer_id:"b".repeat(32),event_day:"2026-12-16"};
 const valid=["page_view","whatsapp_click","share","qr_scan"].map((event_type,index)=>({...base,event_id:String(index+1).repeat(32),event_type}));
 const invalid=[
  {...base,event_id:"a".repeat(32),event_type:"page_view",event_day:"2026-02-30"},
  {...base,event_id:"c".repeat(32),event_type:"bogus"},
  {...base,event_id:"d".repeat(32),offer_id:"not-hex",event_type:"share"},
  {...base,event_id:"e".repeat(32),event_type:"share",event_day:"2026-12-16T00:00:00Z"}
 ];
 await worker.queue({messages:[...valid,...invalid].map(message)},env);
 assert.deepEqual(acked,[...valid,...invalid].map(item=>item.event_id));
 assert.equal(calls.length,4,"only valid events reach the database");
 assert.ok(calls.every(sql=>sql.startsWith("INSERT OR IGNORE INTO offer_events")));
 assert.ok(!calls.some(sql=>sql.includes("daily_offer_metrics")),"metrics must be updated by the atomic trigger, not a second statement");
 assert.match(atomicMigration,/CREATE TRIGGER IF NOT EXISTS trg_offer_events_daily_metrics/);
 assert.match(atomicMigration,/AFTER INSERT ON offer_events/);
 assert.match(atomicMigration,/ON CONFLICT\(offer_id,event_day\) DO UPDATE SET/);
 assert.match(atomicMigration,/VALUES\(5,'offer-event-daily-metrics-atomic'/);
 fail=true;
 const retryMessage=message(valid[0]);
 await worker.queue({messages:[retryMessage]},env);
 assert.deepEqual(retried,[valid[0].event_id]);
 fail=false;
 await worker.queue({messages:[message(valid[0])]},env);
 assert.equal(acked.filter(id=>id===valid[0].event_id).length,2,"duplicate delivery is acknowledged after the database ignores it");
 assert.equal(retried.length,1);
});


test("active public offer route renders Marathi details, WhatsApp CTA, poster and QR assets",async()=>{
 const slug="1234567890abcdef1234567890abcdef";
 const row={id:"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",business_id:"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",slug,state:"published",expires_at:Date.now()+7*86400000,business_name:"महालक्ष्मी <दुकान>",headline:"दिवाळी विशेष ऑफर",description:"निवडक वस्तूंवर सवलत & भेट",price_text:"₹९९",discount_text:"१०% सूट",validity_text:"७ दिवस",phone_e164:"+919876543210",address:"पुणे",operating_hours:"सकाळी ९ ते रात्री ९"};
 const queries=[];
 const DB={prepare(sql){queries.push(sql);return{bind(){return{first:async()=>row,run:async()=>({meta:{changes:1}})}}}}};
 const pageResponse=await worker.fetch(new Request("https://studio.test/o/"+slug),{DB});
 assert.equal(pageResponse.status,200);
 assert.equal(pageResponse.headers.get("cache-control"),"no-store");
 const html=await pageResponse.text();
 assert.match(html,/<html lang="mr">/);
 assert.match(html,/दिवाळी विशेष ऑफर/);
 assert.match(html,/निवडक वस्तूंवर सवलत &amp; भेट/);
 assert.match(html,/महालक्ष्मी &lt;दुकान&gt;/);
 assert.match(html,/href="https:\/\/wa\.me\/919876543210\?text=/);
 assert.match(html,/WhatsApp चौकशी/);
 assert.match(html,/पोस्टर डाउनलोड/);
 assert.match(html,/QR डाउनलोड/);
 assert.match(html,/वैधता/);
 assert.doesNotMatch(html,/<script[^>]*>[^<]*<दुकान>/);
 const poster=await worker.fetch(new Request("https://studio.test/o/"+slug+"/poster.svg"),{DB});
 assert.equal(poster.status,200);assert.match(poster.headers.get("content-type"),/image\/svg\+xml/);
 assert.match(await poster.text(),/दिवाळी विशेष ऑफर/);
 const qr=await worker.fetch(new Request("https://studio.test/o/"+slug+"/qr.svg"),{DB});
 assert.equal(qr.status,200);assert.match(qr.headers.get("content-type"),/image\/svg\+xml/);
 assert.match(await qr.text(),/<svg/);
 assert.ok(queries.some(sql=>sql.includes("SELECT o.*,b.name AS business_name")));
});

test("expired published offer is atomically marked expired and never renders merchant content",async()=>{
 const slug="fedcba0987654321fedcba0987654321";
 const row={id:"cccccccccccccccccccccccccccccccc",business_id:"dddddddddddddddddddddddddddddddd",slug,state:"published",expires_at:Date.now()-1000,business_name:"Expired QA Merchant",headline:"Expired private headline"};
 const updates=[];
 const DB={prepare(sql){return{sql,bind(...values){return{first:async()=>row,run:async()=>{updates.push({sql,values});return{meta:{changes:1}}}}}}}};
 const response=await worker.fetch(new Request("https://studio.test/o/"+slug),{DB});
 assert.equal(response.status,200);
 assert.equal(response.headers.get("x-robots-tag"),"noindex, nofollow");
 const html=await response.text();
 assert.match(html,/ऑफर उपलब्ध नाही/);
 assert.doesNotMatch(html,/Expired QA Merchant|Expired private headline/);
 assert.equal(updates.length,1);
 assert.match(updates[0].sql,/UPDATE offers SET state='expired'/);
 assert.deepEqual(updates[0].values[1],row.id);
});


test("monthly and annual UPI plans use exact INR amounts and unique server references",async()=>{
 const ownerToken="a".repeat(64),slug="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
 const digest=await sha256Hex(ownerToken),created=[];
 const offer={id:"11111111111111111111111111111111",business_id:"22222222222222222222222222222222",slug,state:"published",edit_token_hash:digest};
 const DB={
  prepare(sql){
   return {
    sql,
    bind(...values){
     return {
      sql,
      values,
      run:async()=>({meta:{changes:1}}),
      first:async()=>{
       if(sql.includes("INSERT INTO rate_limit_buckets"))return{hits:1};
       if(sql.includes("SELECT o.*,b.name AS business_name"))return offer;
       return null;
      }
     };
    }
   };
  },
  batch:async statements=>{
   created.push(statements[0].values);
   return statements.map(()=>({meta:{changes:1}}));
  }
 };
 const env={DB,RATE_LIMIT_SALT:"plan-amount-test-salt",UPI_VPA:"merchant@example",UPI_PAYEE_NAME:"QA Merchant"};
 const make=plan=>new Request("https://studio.test/api/offers/"+slug+"/payments",{method:"POST",headers:{Origin:"https://studio.test","Content-Type":"application/json","X-Offer-Edit-Token":ownerToken},body:JSON.stringify({plan_code:plan})});
 const monthly=await worker.fetch(make("pro_monthly"),env),annual=await worker.fetch(make("pro_yearly"),env);
 assert.equal(monthly.status,201);assert.equal(annual.status,201);
 const m=await monthly.json(),a=await annual.json();
 assert.equal(m.amount_paise,9901);assert.equal(a.amount_paise,49901);
 assert.equal(m.paise_suffix,1);assert.equal(a.paise_suffix,1);assert.equal(m.base_amount_paise,9900);assert.equal(a.base_amount_paise,49900);
 assert.equal(m.currency,"INR");assert.equal(a.currency,"INR");
 assert.notEqual(m.payment_ref,a.payment_ref);
 for(const [item,amount] of [[m,"99.01"],[a,"499.01"]]){
  const params=new URL(item.upi_uri.replace("upi://pay","https://upi.invalid")).searchParams;
  assert.equal(params.get("pa"),"merchant@example");
  assert.equal(params.get("pn"),"QA Merchant");
  assert.equal(params.get("am"),amount);
  assert.equal(params.get("cu"),"INR");
  assert.equal(params.get("tr"),item.payment_ref);
  assert.match(item.payment_ref,/^MDS-[A-F0-9]{24}$/);
  assert.equal(item.status,"pending");
 }
 assert.equal(created.length,2);
 assert.equal(created[0][4],"pro_monthly");assert.equal(created[0][5],9901);
 assert.equal(created[1][4],"pro_yearly");assert.equal(created[1][5],49901);
 assert.equal(created[0][10],9900);assert.equal(created[0][11],1);
 assert.match(migration,/payment_ref TEXT NOT NULL UNIQUE/);
 assert.match(migration,/payment_order_id TEXT NOT NULL UNIQUE REFERENCES payment_orders/);
});

test("UTR uniqueness is enforced in the conditional write to close concurrent submission races",async()=>{
 const ref="MDS-0123456789ABCDEF01234567";
 let updateSql="",updateValues=[];
 const order={id:"33333333333333333333333333333333",status:"pending",utr:null};
 const DB={
  prepare(sql){
   return {
    sql,
    bind(...values){
     return {
      sql,
      values,
      run:async()=>({meta:{changes:1}}),
      first:async()=>{
       if(sql.includes("INSERT INTO rate_limit_buckets"))return{hits:1};
       if(sql.includes("FROM payment_orders WHERE payment_ref"))return order;
       if(sql.includes("SELECT 1 AS used FROM payment_orders"))return null;
       return null;
      }
     };
    }
   };
  },
  batch:async statements=>{
   updateSql=statements[0].sql;updateValues=statements[0].values;
   return statements.map(()=>({meta:{changes:0}}));
  }
 };
 const response=await worker.fetch(new Request("https://studio.test/api/payments/"+ref+"/utr",{method:"POST",headers:{Origin:"https://studio.test","Content-Type":"application/json"},body:JSON.stringify({utr:"123456789012"})}),{DB,RATE_LIMIT_SALT:"utr-race-test-salt"});
 assert.equal(response.status,409);
 assert.match(updateSql,/AND NOT EXISTS\(SELECT 1 FROM payment_orders WHERE utr_normalized=\? AND payment_ref<>\?\)/);
 assert.deepEqual(updateValues.slice(-2),["123456789012",ref]);
 assert.match(migration,/utr_normalized TEXT UNIQUE/);
});


test("deployed owner console template exposes all payment filters and actions",async()=>{
 const response=await worker.fetch(new Request("https://studio.test/owner"),{});
 assert.equal(response.status,200);
 const html=await response.text();
 for(const value of ['id="filters"','id="list"',"Pending","Verified","Rejected","Reversed","All","Verify bank credit","Reject","Reverse / revoke"]){
  assert.ok(html.includes(value),"owner console must expose "+value);
 }
});

test("owner reject transition records payment/audit events and refuses a second transition",async()=>{
 const session="e".repeat(64),sqlBatches=[];
 const order={id:"44444444444444444444444444444444",payment_ref:"MDS-0123456789ABCDEF01234567",status:"pending",utr:"123456789012",amount_paise:9900};
 const env={
  RATE_LIMIT_SALT:"owner-reject-unit-test-salt",
  DB:{
   prepare(sql){return{sql,bind(...values){return{sql,values,
    first:async()=>{
     if(sql.includes("INSERT INTO rate_limit_buckets"))return{hits:1};
     if(sql.includes("FROM admin_sessions"))return{active:1};
     if(sql.includes("FROM payment_orders WHERE payment_ref"))return order;
     return null;
    },
    run:async()=>({meta:{changes:1}})
   };}};},
   batch:async statements=>{sqlBatches.push(statements.map(statement=>statement.sql));return statements.map(()=>({meta:{changes:1}}));}
  }
 };
 const submit=()=>worker.fetch(new Request("https://studio.test/api/admin/payments/"+order.payment_ref+"/reject",{
  method:"POST",
  headers:{Origin:"https://studio.test",Authorization:"Bearer "+session,"Content-Type":"application/json"},
  body:JSON.stringify({note:"Synthetic owner rejection test"})
 }),env);
 const rejected=await submit();
 assert.equal(rejected.status,200);
 assert.deepEqual(await rejected.json(),{payment_ref:order.payment_ref,status:"rejected"});
 assert.equal(sqlBatches.length,1);
 assert.equal(sqlBatches[0].length,3);
 assert.match(sqlBatches[0][0],/UPDATE payment_orders SET status='rejected'/);
 assert.match(sqlBatches[0][0],/WHERE id=\? AND status='pending'/);
 assert.match(sqlBatches[0][1],/payment_events/);
 assert.match(sqlBatches[0][1],/'rejected','owner'/);
 assert.match(sqlBatches[0][2],/payment\.rejected/);
 assert.ok(!sqlBatches[0].some(sql=>sql.includes("payment_entitlements")));
 order.status="rejected";
 const repeated=await submit();
 assert.equal(repeated.status,409);
 assert.equal(sqlBatches.length,1,"a repeated reject must not write payment or audit events");
});

const PAYMENT_OFFER={id:"11111111111111111111111111111111",business_id:"22222222222222222222222222222222",slug:"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",state:"published",business_name:"QA Merchant"};
async function paymentOffer(ownerToken){return {...PAYMENT_OFFER,edit_token_hash:await sha256Hex(ownerToken)};}
function paymentRequest(slug,ownerToken,plan="pro_monthly"){return new Request("https://studio.test/api/offers/"+slug+"/payments",{method:"POST",headers:{Origin:"https://studio.test","Content-Type":"application/json","X-Offer-Edit-Token":ownerToken},body:JSON.stringify({plan_code:plan})});}

test("repeated payment start reuses the existing open order for the same offer and plan",async()=>{
 const ownerToken="a".repeat(64),slug=PAYMENT_OFFER.slug,offer=await paymentOffer(ownerToken);
 let existing=null,batches=0,simulateRace=false,hideExistingOnce=false;
 const DB={
  prepare(sql){return{sql,bind(...values){return{sql,values,first:async()=>{
   if(sql.includes("INSERT INTO rate_limit_buckets"))return{hits:1};
   if(sql.includes("SELECT o.*,b.name AS business_name"))return offer;
   if(sql.includes("SELECT id,payment_ref,business_id,offer_id,plan_code,amount_paise")){
    if(hideExistingOnce){hideExistingOnce=false;return null;}
    return existing;
   }
   if(sql.includes("SELECT COUNT(*) AS count FROM payment_orders"))return{count:0};
   return null;
  },run:async()=>({meta:{changes:1}})};}};},
  batch:async statements=>{
   batches++;
   if(statements[0].sql.startsWith("INSERT INTO payment_orders")){
    const v=statements[0].values;
    if(simulateRace){simulateRace=false;existing={id:v[0],payment_ref:"MDS-ABABABABABABABABABABABAB",business_id:v[2],offer_id:v[3],plan_code:v[4],amount_paise:v[5],description:v[6],validity_days:v[7],created_at:v[8],expires_at:v[9],status:"pending",utr:null};return statements.map(()=>({meta:{changes:0}}));}
    existing={id:v[0],payment_ref:v[1],business_id:v[2],offer_id:v[3],plan_code:v[4],amount_paise:v[5],description:v[6],validity_days:v[7],created_at:v[8],expires_at:v[9],status:"pending",utr:null};
   }
   return statements.map(()=>({meta:{changes:1}}));
  }
 };
 const env={DB,RATE_LIMIT_SALT:"payment-reuse-salt",UPI_VPA:"merchant@example",UPI_PAYEE_NAME:"QA Merchant"};
 const first=await worker.fetch(paymentRequest(slug,ownerToken),env);assert.equal(first.status,201);const intent=await first.json();
 const second=await worker.fetch(paymentRequest(slug,ownerToken),env);assert.equal(second.status,200);const reused=await second.json();
 assert.equal(reused.payment_ref,intent.payment_ref);assert.equal(reused.reused,true);assert.equal(reused.upi_vpa,"merchant@example");assert.equal(batches,1);
 hideExistingOnce=true;simulateRace=true;
 const raced=await worker.fetch(paymentRequest(slug,ownerToken),env);assert.equal(raced.status,200);const raceBody=await raced.json();
 assert.equal(raceBody.reused,true);assert.equal(raceBody.payment_ref,"MDS-ABABABABABABABABABABABAB");
 assert.match(workerSource,/WHERE NOT EXISTS\(SELECT 1 FROM payment_orders WHERE business_id=\? AND offer_id=\? AND plan_code=\? AND status='pending'/);
 assert.match(workerSource,/limitIdentity\(env,"business:"\+row\.business_id,"payment-create-business",8,3600000\)/);
});

test("open payment order cap blocks new orders per business",async()=>{
 const ownerToken="a".repeat(64),slug=PAYMENT_OFFER.slug,offer=await paymentOffer(ownerToken);
 let batches=0;
 const DB={prepare(sql){return{sql,bind(){return{
  first:async()=>{
   if(sql.includes("INSERT INTO rate_limit_buckets"))return{hits:1};
   if(sql.includes("SELECT o.*,b.name AS business_name"))return offer;
   if(sql.includes("SELECT COUNT(*) AS count FROM payment_orders"))return{count:3};
   return null;
  },
  run:async()=>({meta:{changes:1}})
 };}};},batch:async()=>{batches++;return[];}};
 const env={DB,RATE_LIMIT_SALT:"payment-cap-salt",UPI_VPA:"merchant@example",UPI_PAYEE_NAME:"QA Merchant"};
 const response=await worker.fetch(paymentRequest(slug,ownerToken),env);
 assert.equal(response.status,429);assert.match((await response.json()).error,/Too many open payment orders/);assert.equal(batches,0);
 assert.match(workerSource,/const MAX_OPEN_PAYMENT_ORDERS=3;/);
});

function utrEnv(order,extra={}){
 const DB={prepare(sql){return{sql,bind(){return{
  first:async()=>{
   if(sql.includes("INSERT INTO rate_limit_buckets"))return{hits:1};
   if(sql.includes("FROM payment_orders WHERE payment_ref"))return order;
   if(sql.includes("SELECT 1 AS used FROM payment_orders"))return null;
   return null;
  },
  run:async()=>({meta:{changes:1}})
 };}};},batch:async statements=>statements.map(()=>({meta:{changes:1}}))};
 return {DB,RATE_LIMIT_SALT:"telegram-test-salt",...extra};
}
function utrRequest(ref,utr="123456789012"){return new Request("https://studio.test/api/payments/"+ref+"/utr",{method:"POST",headers:{Origin:"https://studio.test","Content-Type":"application/json"},body:JSON.stringify({utr})});}

test("Telegram notification is sent on UTR submission and never blocks when config is missing",async()=>{
 const ref="MDS-0123456789ABCDEF01234567";
 const order=()=>({id:"33333333333333333333333333333333",payment_ref:ref,status:"pending",utr:null,amount_paise:9900,business_id:"22222222222222222222222222222222",created_at:Date.now(),expires_at:Date.now()+3600000});
 const originalFetch=globalThis.fetch,originalLog=console.log;const logs=[];let calls=[];console.log=(...args)=>logs.push(args.join(" "));
 try{
  globalThis.fetch=async()=>{calls.push("unexpected");return new Response("{}",{status:200});};
  const missing=await worker.fetch(utrRequest(ref),utrEnv(order()));
  assert.equal(missing.status,202);assert.equal(calls.length,0);
  assert.ok(logs.some(line=>line.includes("telegram.skipped")),"missing config must be logged and continue");
  globalThis.fetch=async(url,options)=>{calls.push({url:String(url),body:JSON.parse(options.body)});return new Response("{\"ok\":true}",{status:200});};
  const sent=await worker.fetch(utrRequest(ref),utrEnv(order(),{TELEGRAM_BOT_TOKEN:"synthetic-bot-token",TELEGRAM_CHAT_ID:"synthetic-chat"}));
  assert.equal(sent.status,202);assert.equal(calls.length,1);
  assert.match(calls[0].url,/^https:\/\/api\.telegram\.org\/bot.+\/sendMessage$/);
  assert.equal(calls[0].body.chat_id,"synthetic-chat");
  for(const part of [ref,"INR 99.00","123456789012","https://studio.test/owner"])assert.ok(calls[0].body.text.includes(part),"Telegram text must include "+part);
  globalThis.fetch=async()=>{throw new Error("network down");};
  const failedSend=await worker.fetch(utrRequest(ref,"123456789013"),utrEnv({...order(),utr:null},{TELEGRAM_BOT_TOKEN:"synthetic-bot-token",TELEGRAM_CHAT_ID:"synthetic-chat"}));
  assert.equal(failedSend.status,202);assert.ok(logs.some(line=>line.includes("telegram.failed")));
 }finally{globalThis.fetch=originalFetch;console.log=originalLog;}
});

test("expired order with UTR shows as EXPIRED, UTR submitted and needs explicit late approval",async()=>{
 const token="f".repeat(64),session="e".repeat(64),sqlBatches=[];
 const ref="MDS-0123456789ABCDEF01234567";
 const expiredOrder=()=>({id:"33333333333333333333333333333333",payment_ref:ref,status:"pending",utr:"123456789012",amount_paise:9900,validity_days:30,created_at:Date.now()-3*86400000,expires_at:Date.now()-3600000});
 let order=expiredOrder(),listRows=[];
 const env={ADMIN_VERIFICATION_TOKEN:token,RATE_LIMIT_SALT:"late-approval-salt",DB:{
  prepare(sql){return{sql,bind(){return{
   sql,
   first:async()=>{
    if(sql.includes("INSERT INTO rate_limit_buckets"))return{hits:1};
    if(sql.includes("FROM admin_sessions"))return{active:1};
    if(sql.includes("FROM payment_orders WHERE payment_ref"))return order;
    return null;
   },
   run:async()=>({meta:{changes:1}}),
   all:async()=>({results:listRows})
  };}};},
  batch:async statements=>{sqlBatches.push(statements.map(x=>x.sql));return statements.map(()=>({meta:{changes:1}}));}
 }};
 const call=(action)=>new Request("https://studio.test/api/admin/payments/"+ref+"/"+action,{method:"POST",headers:{Origin:"https://studio.test",Authorization:"Bearer "+session,"Content-Type":"application/json"},body:JSON.stringify({note:"Synthetic late approval"})});
 const normal=await worker.fetch(call("verify"),env);assert.equal(normal.status,409);assert.match((await normal.json()).error,/expired/);
 const late=await worker.fetch(call("approve-late"),env);assert.equal(late.status,200);const result=await late.json();assert.equal(result.status,"verified");assert.equal(result.late_approved,true);
 assert.ok(sqlBatches[0][0].includes("late_approved_at=?"));
 assert.ok(sqlBatches[0][1].includes("INSERT OR IGNORE INTO payment_entitlements"));
 assert.ok(sqlBatches[0][3].includes("payment.late_approved"));
 order={...expiredOrder(),expires_at:Date.now()+3600000};
 const notExpired=await worker.fetch(call("approve-late"),env);assert.equal(notExpired.status,409);assert.match((await notExpired.json()).error,/not expired/);
 listRows=[{payment_ref:ref,status:"pending",utr:"123456789012",amount_paise:9900,created_at:Date.now()-3*86400000,expires_at:Date.now()-3600000},{payment_ref:"MDS-FFFFFFFFFFFFFFFFFFFFFFFF",status:"pending",utr:null,amount_paise:9900,created_at:Date.now(),expires_at:Date.now()+3600000}];
 const listed=await worker.fetch(new Request("https://studio.test/api/admin/payments?status=pending",{headers:{Authorization:"Bearer "+session}}),env);
 assert.equal(listed.status,200);const payments=(await listed.json()).payments;
 assert.equal(payments[0].expired,true);assert.equal(payments[0].status_label,"EXPIRED, UTR submitted");
 assert.equal(payments[1].expired,false);assert.equal(payments[1].status_label,"PENDING");
 const pageResponse=await worker.fetch(new Request("https://studio.test/owner"),{});const html=await pageResponse.text();
 assert.ok(html.includes("Approve late payment"));assert.ok(html.includes("p.status_label||p.status"));
});

test("health lists missing config names only and checkout fails closed with Marathi and English",async()=>{
 const secrets={UPI_VPA:"secret-vpa"+"@"+"okaxis",UPI_PAYEE_NAME:"Secret Payee Name",ADMIN_VERIFICATION_TOKEN:"synthetic-admin-token",TELEGRAM_BOT_TOKEN:"synthetic-bot-token",TELEGRAM_CHAT_ID:"synthetic-chat-id",RATE_LIMIT_SALT:"synthetic-rate-limit-salt"};
 const env={...secrets,BUILD_SHA:"b".repeat(40),ASSETS:{fetch:async()=>new Response("ok")},DB:{},ANALYTICS_QUEUE:{}};
 const response=await worker.fetch(new Request("https://studio.test/api/health"),env);const text=await response.text();
 assert.equal(response.status,200);
 for(const value of Object.values(secrets))assert.equal(text.includes(value),false,"health must never echo secret or config values");
 const health=JSON.parse(text);assert.equal(health.payments_configured,true);assert.deepEqual(health.payments_config_missing,[]);assert.equal(health.telegram_configured,true);
 const missingEnv={...env,UPI_VPA:""};
 const missingResponse=await worker.fetch(new Request("https://studio.test/api/health"),missingEnv);const missingText=await missingResponse.text();
 const missingHealth=JSON.parse(missingText);assert.equal(missingHealth.payments_configured,false);assert.deepEqual(missingHealth.payments_config_missing,["UPI_VPA"]);
 const missingPayee={...env,UPI_PAYEE_NAME:""};
 const missingPayeeHealth=await (await worker.fetch(new Request("https://studio.test/api/health"),missingPayee)).json();
 assert.equal(missingPayeeHealth.payments_configured,false);assert.deepEqual(missingPayeeHealth.payments_config_missing,["UPI_PAYEE_NAME"]);
 const ownerToken="a".repeat(64),offer=await paymentOffer(ownerToken);
 const DB={prepare(sql){return{sql,bind(){return{
  first:async()=>{
   if(sql.includes("INSERT INTO rate_limit_buckets"))return{hits:1};
   if(sql.includes("SELECT o.*,b.name AS business_name"))return offer;
   return null;
  },run:async()=>({meta:{changes:1}})
 };}};}};
 const blocked=await worker.fetch(paymentRequest(PAYMENT_OFFER.slug,ownerToken),{DB,RATE_LIMIT_SALT:"missing-config-salt"});
 assert.equal(blocked.status,503);const error=(await blocked.json()).error;
 assert.match(error,/पेमेंट सेटिंग अपूर्ण आहे/);assert.match(error,/Payment receiving UPI is not configured/);
});

function suffixEnv(offerToken, usedSuffixes, insertResponse=1){
 const offer={...PAYMENT_OFFER,edit_token_hash:offerToken};
 let captured=null;
 const env={RATE_LIMIT_SALT:"suffix-test-salt",UPI_VPA:"merchant@example",UPI_PAYEE_NAME:"QA Merchant",DB:{
  prepare(sql){return{sql,bind(...values){return{sql,values,
   first:async()=>{
    if(sql.includes("INSERT INTO rate_limit_buckets"))return{hits:1};
    if(sql.includes("SELECT o.*,b.name AS business_name"))return offer;
    if(sql.includes("SELECT COUNT(*) AS count FROM payment_orders"))return{count:0};
    return null;
   },
   run:async()=>({meta:{changes:1}}),
   all:async()=>sql.includes("SELECT paise_suffix")?{results:usedSuffixes.map(n=>({paise_suffix:n}))}:{results:[]}
  };}}},
  batch:async statements=>{
   if(statements[0].sql.startsWith("INSERT INTO payment_orders"))captured=statements[0].values;
   return statements.map(()=>({meta:{changes:insertResponse}}));
  }
 }};
 return {env,get captured(){return captured;}};
}

test("open payment orders get a unique 1-99 paise suffix and a 24h order window",async()=>{
 const ownerToken=await sha256Hex("a".repeat(64)),fixture=suffixEnv(ownerToken,[1,2,3]);
 const response=await worker.fetch(paymentRequest(PAYMENT_OFFER.slug,"a".repeat(64)),fixture.env);
 assert.equal(response.status,201);const data=await response.json();
 assert.equal(data.base_amount_paise,9900);assert.equal(data.paise_suffix,4);assert.equal(data.amount_paise,9904);
 assert.equal(data.expires_at-data.created_at,24*3600000);
 const params=new URL(data.upi_uri.replace("upi://pay","https://upi.invalid")).searchParams;
 assert.equal(params.get("am"),"99.04");assert.equal(params.get("pn"),"QA Merchant");
 assert.equal(data.upi_uri.includes("+"),false);
 assert.equal(fixture.captured[5],9904);assert.equal(fixture.captured[10],9900);assert.equal(fixture.captured[11],4);
 assert.match(workerSource,/PAYMENT_SUFFIX_RESERVATION_MS=48\*3600000/);
 assert.ok(workerSource.includes("COALESCE(expires_at,created_at+?)+?>?"));
 assert.match(workerSource,/paise_suffix BETWEEN 1 AND \? AND status='pending'/);
 assert.match(suffixMigration,/ALTER TABLE payment_orders ADD COLUMN paise_suffix INTEGER/);
 assert.match(suffixMigration,/VALUES\(7,'payment-order-unique-paise-suffix'/);
});

test("exhausted paise suffix pool fails closed with a friendly bilingual message",async()=>{
 const ownerToken=await sha256Hex("a".repeat(64)),fixture=suffixEnv(ownerToken,Array.from({length:99},(_,i)=>i+1));
 const response=await worker.fetch(paymentRequest(PAYMENT_OFFER.slug,"a".repeat(64)),fixture.env);
 assert.equal(response.status,503);const error=(await response.json()).error;
 assert.match(error,/सध्या सर्व पेमेंट स्लॉट व्यस्त आहेत/);assert.match(error,/All payment slots are busy right now/);
 assert.equal(fixture.captured,null,"no order may be inserted when the pool is exhausted");
});

test("public order status maps pending, submitted, late-payable, approved and rejected with reason",async()=>{
 const ref="MDS-0123456789ABCDEF01234567",now=Date.now();
 const base={id:"33333333333333333333333333333333",payment_ref:ref,plan_code:"pro_monthly",amount_paise:9904,amount_base_paise:9900,paise_suffix:4,currency:"INR",description:"QA order",validity_days:30,created_at:now-1000,expires_at:now+3600000,utr_submitted_at:null};
 let current=null,reason=null;
 const env={RATE_LIMIT_SALT:"status-test-salt",PAYMENT_SUPPORT_URL:"https://support.invalid/help",DB:{prepare(sql){return{sql,bind(){return{
  first:async()=>{
   if(sql.includes("FROM rate_limit_buckets")||sql.includes("INSERT INTO rate_limit_buckets"))return{hits:1};
   if(sql.includes("FROM payment_orders WHERE payment_ref"))return current;
   if(sql.includes("FROM payment_events WHERE payment_order_id"))return{note:reason};
   return null;
  },
  run:async()=>({meta:{changes:1}})
 };}};}}};
 const check=async(expected,override,expectedReason=null)=>{
  current={...base,...override};reason=expectedReason;
  const response=await worker.fetch(new Request("https://studio.test/api/payments/"+ref),env);
  assert.equal(response.status,200);assert.equal(response.headers.get("cache-control"),"no-store");
  const data=await response.json();assert.equal(data.state,expected);assert.equal(data.amount_paise,9904);assert.equal(data.support_url,"https://support.invalid/help");
  if(expectedReason)assert.equal(data.rejection_reason,expectedReason);
 };
 await check("pending",{status:"pending",utr:null});
 await check("submitted",{status:"pending",utr:"123456789012",utr_submitted_at:now-500});
 await check("late_payable",{status:"pending",utr:"123456789012",utr_submitted_at:now-500,expires_at:now-1000});
 await check("expired",{status:"pending",utr:null,expires_at:now-1000});
 await check("approved",{status:"verified",utr:"123456789012",utr_submitted_at:now-500,verified_at:now});
 await check("rejected",{status:"rejected",utr:"123456789012",utr_submitted_at:now-500},"UTR did not match the bank credit");
 await check("reversed",{status:"reversed",utr:"123456789012",reversal_note:"Refund handled outside app"});
});

test("admin queue is oldest-first for submitted orders and warns about duplicate UTRs",async()=>{
 assert.ok(workerSource.includes("CASE WHEN p.status='pending' AND p.utr IS NOT NULL THEN COALESCE(p.utr_submitted_at,p.created_at)"));
 assert.ok(workerSource.includes("DUPLICATE UTR WARNING"));
 assert.ok(workerSource.includes("Approve late payment"));
 assert.ok(workerSource.includes("payment.late_approved"));
});

test("checkout i18n dictionaries have key parity and every checkout key exists in mr and en",()=>{
 assert.deepEqual(Object.keys(MESSAGES.mr).sort(),Object.keys(MESSAGES.en).sort());
 const htmlKeys=[...checkoutHtml.matchAll(/data-i18n(?:-placeholder|-aria-label)?="([a-z0-9_]+)"/g)].map(match=>match[1]);
 const jsKeys=[...checkoutSource.matchAll(/(?:\bt\(|"|')state_(?:pending|submitted|approved|rejected|expired|late_payable|reversed|note_)(?:[a-z_]+)?/g)].map(match=>match[0].replace(/^t\(["']/,"").replace(/^["']/,""));
 for(const key of [...htmlKeys,...["state_pending","state_submitted","state_approved","state_rejected","state_expired","state_late_payable","state_reversed","state_note_pending","state_note_submitted","state_note_approved","state_note_rejected","state_note_expired","state_note_late_payable","state_note_reversed"]]){
  assert.ok(key in MESSAGES.mr,"missing mr key "+key);assert.ok(key in MESSAGES.en,"missing en key "+key);
 }
 assert.equal(htmlKeys.length>20,true);assert.equal(jsKeys.length>0,true);
});

test("checkout page includes visible QR, 12-digit UTR form and status timeline",()=>{
 for(const marker of ['id="qrImage"','id="exactAmount"','id="copyAmountButton"','id="upiPayLink"','id="countdown"','id="stepper"','id="utrInput"','id="utrError"','data-i18n="utr_help_summary"','id="statusTimeline"','id="supportLink"']){
  assert.ok(checkoutHtml.includes(marker),"checkout must include "+marker);
 }
 assert.match(checkoutHtml,/maxlength="12" pattern="\[0-9\]\{12\}"/);
 assert.match(checkoutSource,/\/\^\\d\{12\}\$\//);
 assert.match(workerSource,/reused:true/);
 assert.match(checkoutSource,/navigator\.clipboard\.writeText/);
 assert.match(checkoutSource,/\/api\/payments\/" \+ encodeURIComponent\(ref\)/);
 assert.ok(i18nSource.includes('normalizeLanguage'));
 assert.ok(checkoutSource.includes('prefers-reduced-motion')===false,"motion media query belongs in CSS");
});
