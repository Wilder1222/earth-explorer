"""Inspect each newly carved landmark in the shipping WebGL renderer."""

import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path("reports/subject/landmarks")
out.mkdir(parents=True, exist_ok=True)
pieces = json.loads(Path("src/engine/pieces.json").read_text(encoding="utf-8-sig"))
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chromium")
    page = browser.new_page(viewport={"width": 1344, "height": 840}, reduced_motion="reduce")
    page.set_default_timeout(24000)
    errors = []
    log = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console",
        lambda e: (
            errors.append(e.text[:500])
            if "Shader Error" in e.text or "WebGL: INVALID" in e.text or "Invalid edition" in e.text
            else None
        ),
    )
    page.add_init_script("performance.setResourceTimingBufferSize(30000)")
    page.goto("http://127.0.0.1:8810/")
    page.wait_for_function("window.__earthP0?.ready", timeout=65000)

    def state():
        return page.evaluate("window.__earthP0")

    first = state()
    for uid, key, title, *rest in pieces:
        if sys.argv[1:] and key not in sys.argv[1:]:
            continue
        page.click("#heritage-open")
        page.click("#heritage-types [data-type=D]")
        page.fill("#heritage-query", title)
        page.click("[data-record=" + key + "]")
        page.wait_for_function(
            "id=>!window.__earthP0.flying && window.__earthP0.site===id && window.__earthP0.monuments>0",
            arg=key,
        )
        if uid:
            page.wait_for_function(
                "id=>window.__earthP0.editionIdLoaded===id&&window.__earthP0.editionFade===1", arg=uid
            )
        page.wait_for_function("window.__earthP0.vectorZ >= 14", timeout=44000)
        try:
            page.wait_for_function(
                "!window.__earthP0.pending&&!window.__earthP0.fading&&!window.__earthP0.vectorPending",
                timeout=9600,
            )
        except Exception:
            pass
        page.wait_for_timeout(340)
        page.screenshot(path=out / (key + ".jpg"), quality=95)
        s = state()
        assert page.is_visible("#study-open")
        assert page.inner_text("#inspect-place") == "近看地标"
        if key in ("lotus", "gherkin", "basil", "palace", "europe", "azadi", "kinkaku"):
            page.click("#inspect-place")
            page.wait_for_function("d=>!window.__earthP0.flying&&window.__earthP0.d<d", arg=s["d"])
            page.wait_for_timeout(330)
            page.screenshot(path=out / (key + "-near.jpg"), quality=95)
            page.click("#study-open")
            assert page.is_visible("#study-credit") and page.inner_text("#study-author")
            page.keyboard.press("Escape")
            page.wait_for_selector("#study", state="hidden")
            page.click("#inspect-place")
            page.wait_for_function(
                "d=>!window.__earthP0.flying&&Math.abs(window.__earthP0.d-d)<.01", arg=s["d"]
            )
        assert not errors, errors
        assert all(s[k] == first[k] for k in ("scene", "mesh", "camera"))
        assert s["editionCache"] <= 5 and not s["editionError"]
        assert page.evaluate(
            "id=>performance.getEntriesByType('resource').some(e=>e.name.endsWith('/'+id+'.tri.gz'))", key
        )
        print(key, s["site"], s["monuments"], s.get("editionBuildings"), s["vectorZ"], flush=True)
        log.append(s)
        (out / ("pieces" + ("-partial" if sys.argv[1:] else "") + ".json")).write_text(
            json.dumps(log, indent=2)
        )
    browser.close()
print("Pass", len(log))
