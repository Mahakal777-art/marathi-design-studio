const $=id=>document.getElementById(id);
sessionStorage.removeItem("mds_owner_admin_token");
const STORAGE_KEY="mds_owner_session_token";
let token=sessionStorage.getItem(STORAGE_KEY)||"",activeStatus="pending",busy=false;
function setStatus(id,message,kind=""){const el=$(id);el.textContent=message;el.className="status"+(kind?" "+kind:"");}
async function request(path,options={}){
 const headers={Authorization:"Bearer "+token,...(options.body?{"Content-Type":"application/json"}:{}),...(options.headers||{})};
 const response=await fetch(path,{...options,headers});
 let data={};try{data=await response.json();}catch{data={error:"Invalid server response."};}
 return {response,data};
}
function fmtDate(value){if(!value)return "—";const d=new Date(Number(value));return Number.isNaN(d.getTime())?"—":d.toLocaleString("en-IN",{dateStyle:"medium",timeStyle:"short"});}
function money(paise){return new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR"}).format(Number(paise||0)/100);}
function field(parent,label,value){const wrap=document.createElement("div"),dt=document.createElement("dt"),dd=document.createElement("dd");dt.textContent=label;dd.textContent=value||"—";wrap.append(dt,dd);parent.append(wrap);}
function addAction(parent,label,kind,handler){const button=document.createElement("button");button.type="button";button.className=kind;button.textContent=label;button.addEventListener("click",handler);parent.append(button);}
async function loadGrowth(){
 if(!token)return;
 setStatus("growthStatus","Loading growth counters…");
 const {response,data}=await request("/api/admin/events");
 if(!response.ok){setStatus("growthStatus",data.error||"Unable to load growth counters.","error");return;}
 const host=$("growthTotals");host.replaceChildren();
 const totals=data.totals||{},rows=Array.isArray(data.rows)?data.rows:[];
 if(!data.has_data||!rows.length){
  const empty=document.createElement("div");empty.className="empty";empty.textContent="No data for this window. No data is not the same as zero activity.";host.append(empty);
  setStatus("growthStatus","Window "+(data.from||"?")+" to "+(data.to||"?")+". No events counted.","");return;
 }
 const summary=document.createElement("p");summary.className="muted";
 summary.textContent="Studio opens: "+(totals.studio_open||0)+" · Exports: "+(totals.export_success||0)+" · Share clicks: "+(totals.share_click||0);
 host.append(summary);
 for(const row of rows.slice(0,40)){
  const card=document.createElement("article");card.className="payment-card";
  const heading=document.createElement("h3");heading.textContent=(row.event||"—")+" × "+String(row.count||0);
  const meta=document.createElement("dl");meta.className="meta";
  field(meta,"Studio",row.studio||"not set");field(meta,"Source",row.source||"not set");field(meta,"Campaign",row.campaign||"not set");
  card.append(heading,meta);host.append(card);
 }
 setStatus("growthStatus","Window "+(data.from||"?")+" to "+(data.to||"?")+" · "+rows.length+" row(s).","success");
}
async function loadPayments(){
 if(!token||busy)return;busy=true;setStatus("dashboardStatus","Loading payments…");
 const {response,data}=await request("/api/admin/payments?status="+encodeURIComponent(activeStatus));
 busy=false;
 if(!response.ok){if(response.status===403){sessionStorage.removeItem(STORAGE_KEY);token="";showLogin();}setStatus("dashboardStatus",data.error||"Unable to load payments.","error");return;}
 const list=$("paymentList");list.replaceChildren();
 const payments=Array.isArray(data.payments)?data.payments:[];
 const utrCounts={};for(const row of payments){const key=String(row.utr||"").trim().toUpperCase();if(key)utrCounts[key]=(utrCounts[key]||0)+1;}
 if(!payments.length){const empty=document.createElement("div");empty.className="empty";empty.textContent="या filter मध्ये कोणतेही payment records नाहीत.";list.append(empty);}
 for(const payment of payments){
  const card=document.createElement("article");card.className="payment-card";
  const top=document.createElement("div");top.className="payment-top";
  const title=document.createElement("div"),heading=document.createElement("h3"),ref=document.createElement("div"),amount=document.createElement("div");
  heading.textContent=payment.business_name||"Business deleted";ref.textContent=payment.payment_ref;ref.className="muted";amount.textContent=money(payment.amount_paise);amount.className="amount";
  title.append(heading,ref);top.append(title,amount);card.append(top);
  const dup=Boolean(payment.utr)&&Number(utrCounts[String(payment.utr).trim().toUpperCase()]||0)>1;
  const status=document.createElement("span");status.className="status-pill"+(payment.expired?" expired":"")+(dup?" warn":"");status.textContent=(payment.status_label||payment.status)+(dup?" · DUPLICATE UTR WARNING":"");card.append(status);
  const meta=document.createElement("dl");meta.className="meta";
  field(meta,"Plan",payment.plan_code);field(meta,"Offer",payment.headline);field(meta,"UTR / reference",payment.utr?(payment.utr+(dup?" (duplicate in list)":"")):null);field(meta,"Merchant phone",payment.phone_e164);field(meta,"Created",fmtDate(payment.created_at));field(meta,"UTR submitted",fmtDate(payment.utr_submitted_at));field(meta,"Order expires",fmtDate(payment.expires_at));field(meta,"Verified",fmtDate(payment.verified_at));field(meta,"Late approved",fmtDate(payment.late_approved_at));field(meta,"Reversed",fmtDate(payment.reversed_at));
  if(payment.reversal_note)field(meta,"Reversal note",payment.reversal_note);
  card.append(meta);
  const actions=document.createElement("div");actions.className="actions";
  if(payment.status==="pending"){
   if(payment.expired&&payment.utr){
    addAction(actions,"Approve late payment","verify",async()=>{
     const confirmed=window.confirm("This order expired before the UTR was submitted. Confirm you independently checked the exact credit in the receiving bank/UPI account before approving this late payment.");
     if(!confirmed)return;
     await transition(payment.payment_ref,"approve-late","Owner approved late payment after order expiry.");
    });
   }else if(!payment.expired){
    addAction(actions,"Approve payment · Verify bank credit","verify",async()=>{
     const confirmed=window.confirm("Did you independently confirm the exact credit in the receiving bank/UPI account and match the amount and UTR? Choose OK only after checking the bank statement. This does not initiate a refund or payment.");
     if(!confirmed)return;
     await transition(payment.payment_ref,"verify","Owner independently confirmed bank credit against the receiving account statement.");
    });
   }
   addAction(actions,"Reject","reject",async()=>{
    const note=window.prompt("Enter the reason for rejecting this submitted UTR:");if(!note||!note.trim())return;
    await transition(payment.payment_ref,"reject",note.trim());
   });
  }else if(payment.status==="verified"){
   addAction(actions,"Reverse / revoke","reverse",async()=>{
    const note=window.prompt("Enter the reason for revoking this entitlement. This action only revokes access; it does not refund money. Process any approved refund separately outside the app and confirm the actual bank/UPI transfer before recording it as refunded:");if(!note||!note.trim())return;
    await transition(payment.payment_ref,"reverse",note.trim());
   });
  }
  if(actions.childElementCount)card.append(actions);
  list.append(card);
 }
 setStatus("dashboardStatus",payments.length+" record(s) loaded.","success");
}
async function transition(ref,action,note){
 if(busy)return;busy=true;setStatus("dashboardStatus","Applying owner action…");
 const {response,data}=await request("/api/admin/payments/"+encodeURIComponent(ref)+"/"+action,{method:"POST",body:JSON.stringify({note})});
 busy=false;
 if(!response.ok){setStatus("dashboardStatus",data.error||"Action failed.","error");return;}
 setStatus("dashboardStatus","Status updated: "+data.status,"success");await loadPayments();await loadGrowth();
}
function showLogin(){ $("dashboard").hidden=true;$("loginPanel").hidden=false;$("adminToken").value=""; }
async function login(){
 const candidate=$("adminToken").value.trim();
 if(!/^[a-f0-9]{64}$/i.test(candidate)){setStatus("loginStatus","Token must be exactly 64 hexadecimal characters.","error");return;}
 const response=await fetch("/api/admin/session",{method:"POST",headers:{Authorization:"Bearer "+candidate,"Content-Type":"application/json"}});
 const data=await response.json().catch(()=>({error:"Invalid server response."}));
 if(!response.ok){token="";setStatus("loginStatus",data.error||"Authentication failed.","error");return;}
 token=data.session_token;sessionStorage.setItem(STORAGE_KEY,token);$("adminToken").value="";$("loginPanel").hidden=true;$("dashboard").hidden=false;setStatus("loginStatus","");await loadPayments();await loadGrowth();
}
$("loginBtn").addEventListener("click",login);
$("adminToken").addEventListener("keydown",event=>{if(event.key==="Enter")login();});
$("logoutBtn").addEventListener("click",async()=>{try{await request("/api/admin/session",{method:"DELETE",body:"{}"});}finally{sessionStorage.removeItem(STORAGE_KEY);token="";showLogin();setStatus("loginStatus","Logged out.");}});
$("refreshBtn").addEventListener("click",()=>{loadPayments();loadGrowth();});
$("filters").addEventListener("click",event=>{const button=event.target.closest("button[data-status]");if(!button)return;activeStatus=button.dataset.status;for(const item of $("filters").querySelectorAll("button"))item.setAttribute("aria-pressed",String(item===button));loadPayments();});
if(token){$("loginPanel").hidden=true;$("dashboard").hidden=false;loadPayments();loadGrowth();}else showLogin();
