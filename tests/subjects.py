"""Review actual Web close-ups. Exercise the public controls, never substitute a render."""

import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path("reports/subject")
out.mkdir(exist_ok=True, parents=True)
with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium")
    page = b.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    page.set_default_timeout(40000)
    errors = []
    log = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console",
        lambda msg: (
            print(msg.text[:290], flush=True)
            if msg.type in ["warning", "error"]
            and any(k in msg.text for k in ["Error", "Invalid", "WebGL: INVALID"])
            else None
        ),
    )
    page.goto("http://127.0.0.1:8810/")
    page.wait_for_function("window.__earthP0?.ready", timeout=65000)

    def state():
        return page.evaluate("window.__earthP0")

    first = state()
    for key in sys.argv[1:] or [
        "344",
        "1569",
        "80",
        "601",
        "232",
        "660",
        "292",
        "64",
        "311",
        "547",
        "154",
        "81",
        "345",
    ]:
        id = "wh-" + key if key.isdigit() else key
        page.click("#heritage-open")
        if not key.isdigit():
            page.click("#heritage-types [data-type=D]")
        page.fill(
            "#heritage-query",
            next(
                x[1]
                for x in json.loads(Path("assets/heritage.json").read_bytes())["rows"]
                if x[0] == int(key)
            )
            if key.isdigit()
            else next(x[2] for x in json.loads(Path("src/engine/pieces.json").read_bytes()) if x[1] == key),
        )
        page.click('[data-record="' + id + '"]')
        page.wait_for_function("id=>window.__earthP0.site===id&&!window.__earthP0.flying", arg=id)
        if key.isdigit():
            page.wait_for_function(
                "id=>window.__earthP0.editionIdLoaded===id&&window.__earthP0.editionFade===1", arg=int(key)
            )
            assert state()["subjectFaces"] > 0
        else:
            page.wait_for_timeout(1500)
        page.wait_for_timeout(430)
        overview = state()
        page.screenshot(path=out / ("wide-" + key + ".jpg"), quality=90)
        page.click("#inspect-place")
        page.wait_for_function("d=>!window.__earthP0.flying&&window.__earthP0.d<d", arg=overview["d"])
        page.wait_for_timeout(1400)
        near = state()
        assert (
            all(near[k] == first[k] for k in ("scene", "camera", "mesh"))
            and near["eye"] > 0
            and not near["editionError"]
        )
        page.screenshot(path=out / ("near-" + key + ".jpg"), quality=95)
        page.click("#study-open")
        note = page.inner_text("#study-geometry")
        if key in ("80", "344", "292", "311"):
            page.screenshot(path=out / ("source-" + key + ".jpg"), quality=93)
        page.keyboard.press("Escape")
        page.wait_for_selector("#study", state="hidden")
        page.click("#inspect-place")
        page.wait_for_function("d=>!window.__earthP0.flying&&window.__earthP0.d>=d*.999", arg=overview["d"])
        print(key, near["d"], near.get("subjectFaces"), note[:52], flush=True)
        log.append(
            dict(
                id=id,
                d=near["d"],
                eye=near["eye"],
                method=near.get("subjectType"),
                faces=near.get("subjectFaces"),
                note=note,
            )
        )
        assert not errors, errors
    b.close()
    (out / ("check-" + sys.argv[1] + ".json" if len(sys.argv) > 1 else "closeups.json")).write_text(
        json.dumps(log, ensure_ascii=False, indent=2), encoding="utf8"
    )
