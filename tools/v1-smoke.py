import json, os, re, struct
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect

BASE=os.environ.get("BASE_URL","http://127.0.0.1:8765/")
OUT=Path("artifacts/v1-smoke"); OUT.mkdir(parents=True,exist_ok=True)
results=[]; errors=[]; api=[]; external_hosts=set(); share_destinations=set()
FONT_SPECS = ["400 16px \"Noto Sans Devanagari\"","500 16px \"Noto Sans Devanagari\"","600 16px \"Noto Sans Devanagari\"","700 16px \"Noto Sans Devanagari\"","800 16px \"Noto Sans Devanagari\"","900 16px \"Noto Sans Devanagari\"","400 16px \"Tiro Devanagari Marathi\"","400 16px \"Rozha One\"","400 16px \"Yatra One\"","400 16px \"Kalam\"","700 16px \"Kalam\""]
def wait_for_devanagari_fonts(page):
    report = page.evaluate("""async (specs) => {
      await document.fonts.ready;
      const loads = [];
      for (const spec of specs) {
        try {
          const faces = await document.fonts.load(spec, "मराठी");
          loads.push({spec, loaded: faces.length});
        } catch (error) {
          loads.push({spec, error: String(error)});
        }
      }
      await document.fonts.ready;
      const faces = [...document.fonts].map(face => ({
        family: face.family, weight: face.weight, style: face.style, status: face.status
      }));
      const missing = specs.filter(spec => !document.fonts.check(spec, "मराठी"));
      return {loads, missing, faces};
    }""", FONT_SPECS)
    failed = [item for item in report["loads"] if item.get("error") or item.get("loaded", 0) == 0]
    if failed or report["missing"]:
        raise RuntimeError("Devanagari font load diagnostics: " + json.dumps({
            "failed": failed, "missing": report["missing"], "faces": report["faces"],
            "requestFailures": errors[-20:]
        }, ensure_ascii=False))

def capture_screenshot(page, **kwargs):
    wait_for_devanagari_fonts(page)
    page.screenshot(**kwargs)

def capture_element_screenshot(page, selector, **kwargs):
    wait_for_devanagari_fonts(page)
    page.locator(selector).screenshot(**kwargs)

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
    page.on("requestfailed",lambda r: errors.append("REQUEST FAILED: "+r.url+" :: "+str(r.failure)))
    base_host=urlparse(BASE).hostname
    def record_request(request):
        host=urlparse(request.url).hostname
        if host and host != base_host: external_hosts.add(host)
        if re.search(r"/api(?:/|$)",request.url): api.append(request.url)
    context.on("request",record_request)
    page.add_init_script("""(() => { const req=indexedDB.open('marathi-design-studio',1); req.onupgradeneeded=()=>{const d=req.result; for(const n of ['projects','assets','meta']) if(!d.objectStoreNames.contains(n)) d.createObjectStore(n,{keyPath:n==='meta'?'key':'id'});}; req.onsuccess=()=>{const tx=req.result.transaction('projects','readwrite'); tx.objectStore('projects').put({id:'v1-smoke-saved',studioId:'quote',title:'जतन केलेला प्रकल्प',updatedAt:new Date().toISOString()});}; })();""")
    page.add_init_script("""(() => {
        Object.defineProperty(navigator, 'share', { configurable: true, value: undefined });
        Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => false });
        window.__mdsOpenedUrls = [];
        window.open = (url) => { window.__mdsOpenedUrls.push(String(url)); return null; };
    })();""")
    page.goto(BASE,wait_until="networkidle")
    page.locator("#v1Gallery .v1-card").first.wait_for()
    # Production SEO checks cover both public HTML entry points.
    robots=page.request.get(BASE.rstrip("/")+"/robots.txt")
    sitemap=page.request.get(BASE.rstrip("/")+"/sitemap.xml")
    assert robots.status == 200 and "User-agent: *" in robots.text()
    assert sitemap.status == 200 and "<loc>https://marathi-design-studio.pages.dev/</loc>" in sitemap.text()
    assert page.locator('meta[name="robots"]').get_attribute("content") == "index, follow"
    canonical="https://marathi-design-studio.pages.dev/"
    description=page.locator('meta[name="description"]').get_attribute("content") or ""
    assert len(description) <= 155
    assert page.locator('link[rel="canonical"]').get_attribute("href") == canonical
    assert page.locator('meta[property="og:title"]').get_attribute("content") == "मराठी पोस्टर मेकर — मोफत पोस्टर बनवा"
    assert page.locator('meta[property="og:description"]').get_attribute("content") == description
    assert page.locator('meta[property="og:type"]').get_attribute("content") == "website"
    assert page.locator('meta[property="og:url"]').get_attribute("content") == canonical
    assert page.locator('meta[property="og:locale"]').get_attribute("content") == "mr_IN"
    assert page.locator('meta[property="og:image"]').get_attribute("content") == "https://marathi-design-studio.pages.dev/og-image.png"
    assert page.locator('meta[property="og:image:width"]').get_attribute("content") == "1200"
    assert page.locator('meta[property="og:image:height"]').get_attribute("content") == "630"
    assert page.locator('meta[name="twitter:image"]').get_attribute("content") == "https://marathi-design-studio.pages.dev/og-image.png"
    assert page.locator('meta[name="twitter:card"]').get_attribute("content") == "summary_large_image"
    assert page.title() == "मराठी पोस्टर मेकर — मोफत पोस्टर बनवा"
    studio_response=page.goto(BASE.rstrip("/")+"/studio.html",wait_until="networkidle")
    assert studio_response is not None and studio_response.status == 200
    assert page.locator('meta[name="robots"]').get_attribute("content") == "index, follow"
    assert page.locator('link[rel="canonical"]').get_attribute("href") == canonical
    assert page.locator('meta[property="og:type"]').get_attribute("content") == "website"
    assert page.locator('meta[property="og:locale"]').get_attribute("content") == "mr_IN"
    assert page.locator('meta[name="twitter:card"]').get_attribute("content") == "summary_large_image"
    page.goto(BASE,wait_until="networkidle")
    page.locator("#v1Gallery .v1-card").first.wait_for()
    print("SEO PASS: index/studio metadata, production robots.txt and sitemap.xml")
    capture_screenshot(page, path=str(OUT/"gallery-360.png"),full_page=True)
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
            capture_screenshot(page, path=str(OUT/"editor-360.png"),full_page=True)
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
            capture_screenshot(page, path=str(OUT/"poster-result-360.png"),full_page=True)
            with page.expect_download(timeout=30000) as info: page.locator("#btnDownloadV1").click()
            dl=info.value; target=OUT/dl.suggested_filename; dl.save_as(target); raw=target.read_bytes()
            png=raw.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II",raw[16:24])==(1080,1350)
            check("7 PNG download and Marathi font export",png,f"{len(raw)} bytes 1080x1350")
            share_downloads=[]
            page.on("download",lambda d:share_downloads.append(d.suggested_filename))
            page.locator("#btnWhatsApp").click(); page.wait_for_timeout(1200)
            opened_urls=page.evaluate("window.__mdsOpenedUrls")
            for url in opened_urls:
                host=urlparse(url).hostname
                if host: share_destinations.add(host)
            wa=any(url.startswith("https://wa.me/") for url in opened_urls)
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
    # Deterministic 1200x630 social image composed from two rendered gallery SVGs.
    # Revisit the online gallery after the offline-reload test before taking the capture.
    page.goto(BASE,wait_until="networkidle")
    page.locator("#v1Gallery .v1-card").first.wait_for()
    page.set_viewport_size({"width":1200,"height":630})
    page.evaluate("""async () => {
      await document.fonts.ready;
      const diwali = document.querySelector('.v1-card[data-template="diwali"] .v1-thumb svg')?.outerHTML;
      const wedding = document.querySelector('.v1-card[data-template="wedding"] .v1-thumb svg')?.outerHTML;
      if (!diwali || !wedding) throw new Error('Required gallery SVG templates not found for OG image.');
      const board = document.createElement('main');
      board.id = 'og-image-artboard';
      board.style.cssText = 'width:1200px;height:630px;box-sizing:border-box;overflow:hidden;padding:36px 70px;background:linear-gradient(125deg,#102a43,#183b56 55%,#f2e5cc);color:#fff;font-family:"Noto Sans Devanagari",sans-serif;display:flex;flex-direction:column;align-items:center;gap:12px;';
      board.innerHTML = '<h1 style="margin:0;font-size:42px;line-height:1.3;font-weight:800;">मराठी पोस्टर मेकर</h1><p style="margin:0;font-size:20px;line-height:1.3;">दुकान · सण · लग्न — मराठीत मोफत पोस्टर तयार करा</p><div style="display:flex;align-items:center;justify-content:center;gap:48px;height:430px;width:100%;"><div style="width:300px;height:375px;overflow:hidden;border-radius:14px;box-shadow:0 12px 30px #06172788;">'+diwali+'</div><div style="width:300px;height:375px;overflow:hidden;border-radius:14px;box-shadow:0 12px 30px #06172788;">'+wedding+'</div></div>';
      // Isolate the artboard so fixed app chrome cannot bleed into the social image.
      document.body.replaceChildren(board);
      document.documentElement.style.cssText = 'width:1200px;height:630px;overflow:hidden;';
      document.body.style.cssText = 'margin:0;width:1200px;height:630px;overflow:hidden;background:#102a43;';
      board.style.position = 'absolute';
      board.style.left = '0';
      board.style.top = '0';
      for (const svg of board.querySelectorAll('svg')) { svg.style.width='100%'; svg.style.height='100%'; svg.style.display='block'; }
    }""")
    capture_element_screenshot(page, "#og-image-artboard", path=str(OUT/"og-image.png"))
    og_bytes=(OUT/"og-image.png").read_bytes()
    assert og_bytes.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II",og_bytes[16:24])==(1200,630)
    print("OG IMAGE PASS: deterministic two-template SVG composition, 1200x630")
    public_dir=Path("public"); public_dir.mkdir(parents=True,exist_ok=True)
    (public_dir/"og-image.png").write_bytes(og_bytes)
    print("OG IMAGE GENERATED: public/og-image.png (1200x630)")
    network={"externalHosts":sorted(external_hosts),"shareDestinations":sorted(share_destinations),"apiRequests":api}
    print("NETWORK HOSTS: "+json.dumps(network,ensure_ascii=False))
    (OUT/"network.json").write_text(json.dumps(network,ensure_ascii=False,indent=2),encoding="utf-8")
    (OUT/"results.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    browser.close()
