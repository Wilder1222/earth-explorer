"""Check projection and label identities with real animation timings, including CSS transitions."""

import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path("reports/zoom-labels")
out.mkdir(exist_ok=True, parents=True)
baseline = "--baseline" in sys.argv
tag = "before" if baseline else "after"
monitor = """() => {
  const last = new WeakMap(), lastNodes = new Map(), sides=new Map();
  const report = window.markerReport = {frames:0, pins:0, papers:0, pinSwaps:0, paperSwaps:0,
    switches:0, maxLag:0, worst:null, duplicates:0, sideFlips:0, landing:null};
  function capture(){
    const state = window.__earthP0;
    const seen = new Set();
    report.frames++;
    for(const b of document.querySelectorAll('#pins:not([hidden]) .pin:not([hidden]),#cartography:not([hidden]) .slip:not([hidden])')){
      const pin=b.classList.contains('pin');
      const p=b.destination||b.targetSite;
      const key=(pin?'pin':'paper')+'|'+(p?.id || p?.name || b.textContent);
      if(seen.has(key))report.duplicates++;
      seen.add(key);
      if(last.has(b) && last.get(b)!==key)report[pin?'pinSwaps':'paperSwaps']++;
      if(lastNodes.has(key)&&lastNodes.get(key)!==b)report.switches++;
      last.set(b,key);
      lastNodes.set(key,b);
      if(pin){
        const rect=b.getBoundingClientRect();
        const pos=new DOMMatrix(b.style.transform);
        const lag=Math.hypot(rect.x+rect.width/2-pos.m41,rect.y+rect.height/2-pos.m42);
        if(lag>report.maxLag){
          report.maxLag=lag;
          report.worst=[b.textContent,Math.round(state.d),pos.m41,pos.m42,rect.x+12,rect.y+12];
        }
        if(sides.has(key)&&sides.get(key)!==b.classList.contains('west'))report.sideFlips++;
        sides.set(key,b.classList.contains('west'));
        report.pins++;
      }else report.papers++;
    }
    report.landing=state.d;
    if(!window.stopMonitor)requestAnimationFrame(capture);
  }
  requestAnimationFrame(capture);
}"""
with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium")
    runs = {}
    for name, w, h in [("desktop", 1360, 840), ("mobile", 390, 844)]:
        page = b.new_page(viewport={"width": w, "height": h}, reduced_motion="no-preference")
        page.set_default_timeout(60000)
        page.goto("http://127.0.0.1:8810/?view=12.49,41.9,15900000,0,56")
        page.wait_for_function(
            "window.__earthP0?.ready && document.querySelector('.heritage-pin:not([hidden])')"
        )
        page.evaluate(monitor)
        for value in [340, 590, 360, 80]:
            page.locator("#dolly").evaluate(
                "(el,v)=>{el.value=v;el.dispatchEvent(new Event('input'))}", value
            )
            page.wait_for_function(
                "v=>Math.abs(Math.log(__earthP0.d/(31500000*Math.pow(38/31500000,v/1000))))<.001", arg=value
            )
            page.wait_for_timeout(270)
        result = page.evaluate("()=>{window.stopMonitor=true;return window.markerReport}")
        if not baseline:
            # A wheel over the clickable symbol must reach the same zoom code
            # as the canvas. After zooming, click the currently displayed site.
            marker = page.locator("#pins .heritage-pin:visible").first
            marker.hover()
            before = page.evaluate("__earthP0.d")
            page.mouse.wheel(0, -100)
            page.wait_for_function("before=>__earthP0.d<before*.87", arg=before, timeout=7000)
            page.wait_for_timeout(1100)
            result["wheelDistance"] = page.evaluate("__earthP0.d")
            chosen = marker.evaluate("b=>b.destination.id")
            marker.click()
            page.wait_for_function("id=>__earthP0.site===id && !__earthP0.flying", arg=chosen)
            result["clicked"] = chosen
        runs[name] = result
        print(name, json.dumps(result, ensure_ascii=False), flush=True)
        (out / (tag + ".json")).write_text(json.dumps(runs, ensure_ascii=False, indent=2), encoding="utf8")
        page.close()
    b.close()
    if not baseline:
        for r in runs.values():
            assert r["pins"] > 10 and r["papers"] > 0 and r["maxLag"] < 0.15, r
            assert r["pinSwaps"] == r["paperSwaps"] == r["switches"] == 0, r
