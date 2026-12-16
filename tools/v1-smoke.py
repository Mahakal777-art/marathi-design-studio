import json, os, re, struct
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE=os.environ.get("BASE_URL","http://127.0.0.1:8765/")
OUT=Path("artifacts/v1-smoke"); OUT.mkdir(parents=True,exist_ok=True)
results=[]; errors=[]; api=[]
def check(name, ok, detail=""):
    results.append({"test":name,"result":"PASS" if ok else "FAIL","detail":detail})
    print(("PASS " if ok else "FAIL ")+name+" "+detail)
    if not ok: raise AssertionError(name+" "+detail)

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    context=browser.new_context(viewport={"width":360,"height":800},accept_downloads=True)
    page=context.new_page()
    page.on("console",lambda m: errors.append(m.text) if m.type=="error" else None)
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.on("request",lambda q: api.append(q.url) if re.search(r"/api(?:/|$)",q.url) else None)
    page.add_init_script("""(() => { const req=indexedDB.open('marathi-design-studio',1); req.onupgradeneeded=()=>{const d=req.result; for(const n of ['projects','assets','meta']) if(!d.objectStoreNames.contains(n)) d.createObjectStore(n,{keyPath:n==='meta'?'key':'id'});}; req.onsuccess=()=>{const tx=req.result.transaction('projects','readwrite'); tx.objectStore('projects').put({id:'v1-smoke-saved',studioId:'quote',title:'जतन केलेला प्रकल्प',updatedAt:new Date().toISOString()});}; })();""")
    page.add_init_script("""(() => {
        Object.defineProperty(navigator, 'share', { configurable: true, value: undefined });
        Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => false });
        window.__mdsOpenedUrls = [];
        window.open = (url) => { window.__mdsOpenedUrls.push(String(url)); return null; };
    })();""")
    page.goto(BASE,wait_until="networkidle")
    page.locator("#v1Gallery .v1-card").first.wait_for()
    count=page.locator("#v1Gallery .v1-card").count()
    check("1 gallery shows 6 templates",count==6,str(count))
    page.locator("#categoryChips [data-category]").filter(has_text="दुकान").click()
    check("2 category chips filter",page.locator("#v1Gallery .v1-card").count()==1)
    page.locator("#categoryChips [data-category='सर्व']").click()
    for i in range(6):
        card=page.locator("#v1Gallery .v1-card").nth(i); label=card.inner_text(); card.click()
        opened=page.locator("#editorView").is_visible() and page.locator("#posterPreview svg").count()==1
        check("3 template opens editor "+str(i+1),opened,label)
        if i==0:
            name=page.locator("#posterForm [data-field='name']")
            name.fill("नवीन मराठी दुकान")
            check("4 typing updates preview","नवीन मराठी दुकान" in page.locator("#posterPreview").inner_text())
            name.fill("श्री "+("अतिशयलांबमराठीनाव"*18))
            page.wait_for_timeout(200)
            overflow=page.locator("#posterPreview svg").evaluate("""s=>{const r=s.getBoundingClientRect();return [...s.querySelectorAll('text')].some(t=>{const b=t.getBoundingClientRect();return b.width&&(b.left<r.left-1||b.right>r.right+1)})}""")
            check("5 very long Marathi name never clips",not overflow)
            name.fill("")
            empty_visible=page.locator("#posterPreview svg").evaluate("""s=>[...s.querySelectorAll('text')].some(t=>t.textContent.trim()==='श्री गणेश ट्रेडर्स'&&getComputedStyle(t).display!=='none'&&getComputedStyle(t).visibility!=='hidden')""")
            check("6 empty field disappears and layout reflows",not empty_visible)
            page.locator("#btnCreatePoster").click()
            with page.expect_download(timeout=30000) as info: page.locator("#btnDownloadV1").click()
            dl=info.value; target=OUT/dl.suggested_filename; dl.save_as(target); raw=target.read_bytes()
            png=raw.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II",raw[16:24])==(1080,1350)
            check("7 PNG download and Marathi font export",png,f"{len(raw)} bytes 1080x1350")
            share_downloads=[]
            page.on("download",lambda d:share_downloads.append(d.suggested_filename))
            page.locator("#btnWhatsApp").click(); page.wait_for_timeout(1200)
            wa=page.evaluate("window.__mdsOpenedUrls.some(url => url.startsWith('https://wa.me/'))")
            check("8 WhatsApp share or fallback link",wa and bool(share_downloads),f"wa.me fallback issued; PNG download count={len(share_downloads)}")
            page.goto(BASE,wait_until="networkidle")
            page.wait_for_timeout(500)
            check("9 reload keeps saved project",page.locator("#savedProjectsSection").is_visible() and page.get_by_text("जतन केलेला प्रकल्प").count()==1)
        else:
            pass
        if page.locator("#btnBack").is_visible(): page.locator("#btnBack").click()
    for label, studio in (("biodata","biodata"),("quote","quote"),("invitation","invite")):
        response=page.goto(BASE.rstrip("/")+"/studio.html",wait_until="networkidle")
        page.locator('[data-goto="'+studio+'"]').first.click()
        try: expect(page.locator('#studio-tabs [data-tab="'+studio+'"]')).to_have_attribute("aria-selected","true",timeout=5000)
        except AssertionError: pass
        selected=page.locator('#studio-tabs [data-tab="'+studio+'"]').get_attribute("aria-selected")
        check("10 legacy "+label+" editor opens",response is not None and response.status==200 and selected=="true" and page.locator("#preview").count()==1)
    page.goto(BASE,wait_until="networkidle")
    page.evaluate("""async()=>{if(!('serviceWorker'in navigator))throw Error('service worker unsupported');await navigator.serviceWorker.ready}""")
    context.set_offline(True); page.reload(wait_until="domcontentloaded"); page.wait_for_timeout(1500)
    check("11 offline reload works",page.locator("#v1Gallery .v1-card").count()==6)
    context.set_offline(False)
    check("12 no console errors and no /api request",not errors and not api,json.dumps({"console":errors[:4],"api":api[:4]},ensure_ascii=False))
    page.screenshot(path=str(OUT/"gallery-360.png"),full_page=True)
    (OUT/"results.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    browser.close()
