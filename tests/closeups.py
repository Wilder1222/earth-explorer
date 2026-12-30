"""Verify all three entry modes, including the return leg, in the actual UI."""

import json
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path("reports/subject")
with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium")
    page = b.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    errors = []
    log = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console",
        lambda m: (
            errors.append(m.text[:650])
            if "Shader Error" in m.text or "WebGL: INVALID" in m.text
            else None
        ),
    )
    page.goto("http://127.0.0.1:8810/")
    page.wait_for_function("window.__earthP0?.ready", timeout=60000)

    def state():
        return page.evaluate("window.__earthP0")

    initial = state()
    for i, caption, w in [
        (439, "近看地标", 1440),
        (311, "近看地标", 1440),
        (547, "近看地貌", 1440),
        (154, "近看地貌", 1440),
        (668, "近看地标", 390),
    ]:
        page.set_viewport_size({"width": w, "height": 900 if w > 400 else 844})
        page.click("#heritage-open")
        page.fill("#heritage-query", str(i))
        page.click("[data-record=wh-" + str(i) + "]")
        page.wait_for_function('id=>!window.__earthP0.flying && window.__earthP0.site==="wh-"+id', arg=i)
        page.wait_for_function(
            "id=>window.__earthP0.editionIdLoaded===id && window.__earthP0.editionFade===1", arg=i
        )
        first = state()
        assert page.inner_text("#inspect-place") == caption
        page.click("#study-open")
        assert page.is_visible("#study") and page.inner_text("#study-title")
        if i == 668:
            assert '墙顶压石' in page.inner_text('#study-geometry') and '窗列' not in page.inner_text('#study-photo')
        if i == 311:
            assert '逐层造型' in page.inner_text('#study-geometry')
        if i == 439:
            assert "commons.wikimedia.org/wiki/File:" in page.get_attribute("#study-credit", "href")
            assert "N509FZ" in page.inner_text("#study-author")
        if i in (439, 311, 668):
            page.screenshot(path=out / ("note-" + str(i) + ".jpg"), quality=91)
        page.keyboard.press("Escape")
        page.wait_for_selector("#study", state="hidden")
        page.click("#inspect-place")
        page.wait_for_function("d=>!window.__earthP0.flying&&window.__earthP0.d<d", arg=first["d"])
        try:
            page.wait_for_function(
                "!window.__earthP0.pending&&!window.__earthP0.fading&&!window.__earthP0.vectorPending",
                timeout=4900,
            )
        except Exception:
            pass
        page.wait_for_timeout(570)
        page.screenshot(path=out / ("inspect-" + str(i) + ".jpg"), quality=95)
        close = state()
        assert close["d"] < first["d"] and close["editionIdLoaded"] == i and not close["editionError"]
        assert page.inner_text("#inspect-place") == "返回全景"
        assert all(close[k] == initial[k] for k in ("scene", "camera", "mesh"))
        page.click("#inspect-place")
        page.wait_for_function(
            "d=>!window.__earthP0.flying&&Math.abs(window.__earthP0.d-d)<.001", arg=first["d"]
        )
        assert abs(state()["d"] - first["d"]) < 0.001
        assert not errors, errors
        log.append(close)
        print(i, caption, first["d"], close["d"], flush=True)
    (out / "inspections.json").write_text(json.dumps(log, indent=2))
    b.close()
