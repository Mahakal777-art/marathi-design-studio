import test from "node:test";
import assert from "node:assert/strict";
import { BUSINESS_TEMPLATE_PACKS, applyBusinessTemplate } from "../js/business-template-packs.mjs";
import { validateOfferInput, escapeHtml, normalizeIndianWhatsApp, createUpiPaymentUri, validateUtr } from "../worker/src/index.mjs";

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
test("UPI intent encodes test VPA, INR amount and unique reference without payee name",()=>{
 const uri=createUpiPaymentUri("merchant@example",9900,"MDS-0123456789ABCDEF01234567","Pro monthly");
 const params=new URL(uri.replace("upi://pay","https://upi.invalid")).searchParams;
 assert.equal(params.get("pa"),"merchant@example");assert.equal(params.get("am"),"99.00");
 assert.equal(params.get("cu"),"INR");assert.equal(params.get("tr"),"MDS-0123456789ABCDEF01234567");
 assert.equal(params.get("pn"),null);
});
test("UTR validation normalizes and rejects invalid references",()=>{
 assert.equal(validateUtr(" ab 123456 "),"AB123456");assert.throws(()=>validateUtr("123"),/UTR/);
});
