"""Check the generated local catalogue, deep links, and camera continuity under manual zoom."""

import json
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path("reports/subject")
with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium")
    page = b.new_page(viewport=dict(width=1280, height=800), reduced_motion="reduce")
    page.set_default_timeout(48000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console",
        lambda m: (
            errors.append(m.text[:600])
            if any(k in m.text for k in ("Shader Error", "Invalid atelier", "WebGL: INVALID"))
            else None
        ),
    )
    page.goto((out / "atlas.html").resolve().as_uri())
    assert page.locator("tbody tr").count() == 1273
    assert page.locator("article img").count() == 20
    for value, count in [("missing", 169), ("depth", 1078), ("scan", 43), ("", 1273)]:
        page.select_option("#filter", value)
        assert page.inner_text("#total") == f"{count:,} 项"
    page.fill("#q", "黄山")
    assert page.locator("tbody tr:visible").count() > 0
    page.fill("#q", "")
    links = page.locator("a[download]").evaluate_all('els=>els.map(a=>a.getAttribute("href"))')
    assert len(links) == 1273 and all((out / f).is_file() for f in links)
    for name in ("wh-547&near=1", "londoneye"):
        link = page.get_attribute('a[href$="?site=' + name + '"]', "href")
        assert link == "http://127.0.0.1:8810/?site=" + name
        tab = b.new_page(viewport=dict(width=1280, height=800))
        tab.on("pageerror", lambda e: errors.append(str(e)))
        tab.goto(link)
        tab.wait_for_function(
            "id=>window.__earthP0?.site===id && (id==='londoneye'?__earthP0.monuments>0:__earthP0.editionFade===1)",
            arg=name.split("&")[0],
        )
        tab.click("#study-open")
        assert tab.is_visible("#study")
        tab.keyboard.press("Escape")
        tab.wait_for_selector("#study", state="hidden")
        print(name, tab.inner_text("#place"), flush=True)
        tab.close()
    page.goto("http://127.0.0.1:8810/?view=116.39072,39.91509,15900000,-21,68")
    page.wait_for_function("window.__earthP0?.ready")
    page.evaluate("""()=>{
        window.zoomLog=[];
        const collect=()=>{
            const {scene,mesh,camera,d,eye,monuments,editionIdLoaded,editionError}=window.__earthP0;
            zoomLog.push({scene,mesh,camera,d,eye,monuments,editionIdLoaded,editionError});
            requestAnimationFrame(collect);
        };collect()
    }""")
    for count, limit in [(6, 2800000), (7, 167000), (7, 15200), (6, 1780), (8, 159)]:
        for i in range(count):
            page.click("#zoom-in")
        page.wait_for_function("d=>__earthP0.d<d", arg=limit)
    page.wait_for_function(
        "__earthP0.editionIdLoaded===439&&__earthP0.editionFade===1&&__earthP0.monuments>0"
    )
    page.wait_for_timeout(620)
    assert page.inner_text("#place") == "太和殿"
    page.screenshot(path=out / "manual.jpg", quality=96)
    page.mouse.move(690, 395)
    page.mouse.wheel(0, 2200)
    page.wait_for_function("__earthP0.d>20000")
    frames = page.evaluate("zoomLog")
    (out / "zoom.json").write_text(json.dumps(frames))
    assert len({(f["scene"], f["mesh"], f["camera"]) for f in frames}) == 1
    assert max(f["d"] for f in frames) > 15000000 and min(f["d"] for f in frames) < 150
    assert all(f["eye"] > 0 and not f["editionError"] for f in frames)
    assert not errors, errors
    print("Passed manual zoom", len(frames), min(f["d"] for f in frames))
    b.close()
