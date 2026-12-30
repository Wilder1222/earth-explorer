from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path("reports/subject")
with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium")
    t = b.new_page(viewport={"width": 1460, "height": 1000}, reduced_motion="reduce")
    t.set_default_timeout(50000)
    errors = []
    t.on("pageerror", lambda e: errors.append(str(e)))
    t.goto((out / "atlas.html").resolve().as_uri())
    assert t.locator("article img").count() == 20
    for s in t.locator("article img").evaluate_all("a=>a.map(e=>e.getAttribute('src'))"):
        assert (out / s).is_file()
    links = t.locator("a[download]").evaluate_all("a=>a.map(e=>e.getAttribute('href'))")
    assert len(links) == 1273 and all((out / l).exists() for l in links)
    t.wait_for_timeout(700)
    t.screenshot(path=out / "atlas.jpg", quality=90)
    for name, count in [
        ("depth", 1078),
        ("tracks", 5),
        ("scan", 43),
        ("ground", 52),
        ("terrain", 393),
        ("coast", 24),
        ("outline", 779),
        ("carved", 8),
        ("missing", 169),
    ]:
        t.select_option("#filter", name)
        assert t.locator("tbody tr").count() == count, (name, count)
    t.select_option("#filter", "scan")
    t.fill("#q", "圣米歇尔山")
    link = t.get_attribute('tbody tr a[href*="site=wh-80"]', "href")
    t.goto(link)
    t.wait_for_function("window.__earthP0?.editionIdLoaded===80 && __earthP0.editionFade===1")
    assert t.inner_text("#inspect-place") == "返回全景"
    assert abs(t.evaluate("__earthP0.d") - 245) < 0.01
    t.click("#inspect-place")
    t.wait_for_function("!__earthP0.flying && __earthP0.d>300")
    t.set_viewport_size({"width": 390, "height": 844})
    t.click("#heritage-open")
    t.click("#heritage-types [data-type=S]")
    assert t.locator("#heritage-types").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    t.screenshot(path=out / "new-mobile.jpg", quality=93)
    t.click('#heritage-types [data-type=""]')
    t.fill("#heritage-query", "80")
    assert t.locator("#heritage-items button").first.get_attribute("data-record") == "wh-80"
    assert not errors, errors
    print("20 images, 1273 Blender links, 9 filters, deep links, mobile tabs, numeric search passed.")
    b.close()
