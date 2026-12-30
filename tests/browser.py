from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
from statistics import median
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter
from zipfile import ZipFile

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
REPORTS = Path(os.environ.get("EARTH_BROWSER_REPORTS", ROOT / "reports"))
VERSION = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["version"]


class StaticHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


class StaticServer(ThreadingHTTPServer):
    request_queue_size = 32


@contextmanager
def serve(directory):
    server = StaticServer(("127.0.0.1", 0), partial(StaticHandler, directory=directory.parent))
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/{directory.name}/index.html"
    finally:
        server.shutdown()
        server.server_close()


def relocate(location, mode):
    if os.environ.get("TEST_ZIPS") == "1":
        name = "Portable" if mode == "offline" else "Web"
        archive = ROOT / f"dist/EarthExplorer-{name}-v{VERSION}.zip"
        with ZipFile(archive) as handle:
            assert handle.testzip() is None
            handle.extractall(location)
    else:
        shutil.copytree(ROOT / f"dist/{mode}", location)


def score_image(path):
    with Image.open(path) as image:
        width, height = image.size
        crop = image.crop((width*.28, height*.20, width*.72, height*.72)).convert("RGB")
        thumbnail = crop.resize((80, 80))
        colors = set(thumbnail.get_flattened_data())
        assert len(colors) > 900, f"Scene lacks visible image detail ({len(colors)} colors)"
        return len(colors)


def sample_frames(context, page, orbit="global"):
    cdp = context.new_cdp_session(page)
    cdp.send("Performance.enable")
    times = page.evaluate("""async orbit => {
      const canvas = document.getElementById('globe'), times = [];
      const nextFrame = () => new Promise(resolve => requestAnimationFrame(resolve));
      let last = await nextFrame();
      for (let i = 0; i < 60; i++) {
        const key = orbit === 'local' && Math.floor(i / 6) % 2 ? 'ArrowLeft' : 'ArrowRight';
        canvas.dispatchEvent(new KeyboardEvent('keydown', {key}));
        const frame = await nextFrame();
        times.push(frame - last);
        last = frame;
      }
      return times;
    }""", arg=orbit)
    heap = next(metric["value"] for metric in cdp.send("Performance.getMetrics")["metrics"]
                if metric["name"] == "JSHeapUsedSize")
    cdp.detach()
    return {"samples": len(times), "rafP50Millis": round(median(times), 2),
            "rafP95Millis": round(sorted(times)[56], 2), "jsHeapUsedMiB": round(heap / 1048576, 1)}


def compare_splat(context, page, is_offline, suffix, requests):
    canvas = page.locator("#globe")
    toggle = page.locator("#splat-toggle")
    expected = "alps-splat.pack.js" if is_offline else "aiguille-ridge.spz"
    assert not any(r.endswith(expected) for r in requests), "Splat payload loaded before opt-in"
    page.locator("[data-panel=settings]").click()
    page.locator("#weather-motion").uncheck()
    page.locator("#close-panel").click()
    page.wait_for_function("!window.__earthP0.weatherMotion")
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.wait_for_function("document.getElementById('globe').clientWidth > 1300")
    # Let the resized canvas render before using its midpoint and framing.
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    box = canvas.bounding_box()
    point = {"x": box["width"]*.53, "y": box["height"]*.60}
    canvas.click(position=point)
    ground = [page.locator(f"#{field}").inner_text() for field in ("longitude", "latitude", "altitude")]
    assert ground[-1].endswith(" m") and page.locator("#place").inner_text().endswith("采样点"), ground
    pure = canvas.screenshot(path=REPORTS/f"{suffix}-ridge-mesh.png")
    retried = suffix == "web-webgl"
    if retried:
        broken = "**/aiguille-ridge.spz"
        page.route(broken, lambda route: route.fulfill(status=200, body=b"bad splat"))
        toggle.check()
        page.wait_for_function("document.getElementById('splat-status').textContent.includes('失败')")
        assert not toggle.is_checked() and page.evaluate("window.__earthP0.splatCount") == 0
        page.unroute(broken)
    started = perf_counter()
    toggle.check()
    page.wait_for_function("""window.__earthP0.splatCount > 0 ||
        document.getElementById('splat-status').textContent.includes('失败')""")
    ready_ms = round((perf_counter() - started)*1000)
    state = page.evaluate("window.__earthP0")
    assert state["splatCount"] > 1000 and state["splatBytes"] < 15_000_000 and state["glError"] == 0, state
    assert any(r.endswith(expected) for r in requests), requests
    canvas.click(position=point)
    assert ground == [page.locator(f"#{field}").inner_text() for field in ("longitude", "latitude", "altitude")]
    hybrid = canvas.screenshot(path=REPORTS/f"{suffix}-ridge-splat.png")
    with Image.open(BytesIO(pure)) as a, Image.open(BytesIO(hybrid)) as b:
        diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).convert("L")
        changed = sum(diff.histogram()[9:])
        assert changed > 600, changed
    hybrid_perf = sample_frames(context, page, "local")
    toggle.uncheck()
    page.wait_for_function("window.__earthP0.splatCount === 0")
    mesh_perf = sample_frames(context, page, "local")
    return {"count": state["splatCount"], "bytes": state["splatBytes"], "loadUntilDrawMillis": ready_ms,
            "sameTerrainReading": ground, "changedPixels": changed, "mesh": mesh_perf, "hybrid": hybrid_perf,
            "canvasSize": [round(box["width"]), round(box["height"])], "recoveredBadAsset": retried}


def run_case(browser, mode, url, temp, force, screen, save_from=None):
    is_offline = mode == "offline"
    suffix = f"{mode}-{screen}"
    viewport = {"width": 1360, "height": 880} if force else {"width": 1920, "height": 1080}
    context = browser.new_context(viewport=viewport,reduced_motion="reduce" if force else "no-preference",
                                  accept_downloads=True, offline=is_offline)
    page = context.new_page()
    errors, network, warnings, requests = [], [], [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda message: (errors if message.type == "error" else warnings).append(message.text)
            if message.type in ("error", "warning") else None)

    def watch_request(request):
        requests.append(request.url)
        if is_offline and request.url.startswith(("http:", "https:")):
            network.append(request.url)

    page.on("request", watch_request)
    if is_offline:
        context.route("http://**/*", lambda route: route.abort())
        context.route("https://**/*", lambda route: route.abort())
    checks = {"viewport": viewport}
    try:
        started = perf_counter()
        page.goto(url + ("?renderer=webgl" if force else ""),timeout=90000)
        page.wait_for_function("window.__earthP0 !== undefined",
                               timeout=90000)
        initial = page.evaluate("window.__earthP0")
        assert initial["ready"], page.locator("#detail").inner_text()
        assert initial["countries"] == 177 and initial["integrity"] == "SHA-256", initial
        assert initial["glError"] == 0 and initial["visibleTiles"] > 0 and initial["drawCalls"] > 0, initial
        assert initial["style"] == "orbit" and initial["cloudGroups"] == 1, initial
        checks["startupMillis"] = round((perf_counter() - started) * 1000)
        page.evaluate("() => new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
        checks["twoFrameMillis"] = round((perf_counter() - started) * 1000)
        if force:
            assert initial["backend"] == "WebGL2", initial
        assert initial["weatherMotion"] == (not force), initial
        if not force:
            page.emulate_media(reduced_motion="reduce")
        page.wait_for_function("!window.__earthP0.weatherMotion")
        paused = page.evaluate("window.__earthP0.weatherTime")
        page.locator("[data-panel=settings]").click()
        page.locator("#cloud-layer").uncheck()
        page.wait_for_function("window.__earthP0.cloudGroups === 0")
        assert page.evaluate("window.__earthP0.weatherTime") == paused
        page.locator("#cloud-layer").check()
        page.locator("#weather-motion").check()
        page.wait_for_function("(p) => window.__earthP0.weatherMotion && window.__earthP0.weatherTime > p + .10",arg=paused)
        page.locator("#weather-motion").uncheck()
        page.wait_for_function("!window.__earthP0.weatherMotion")
        checks["motionPreferenceAndPause"] = True
        assert all("alps" not in request for request in requests), requests
        assert any(r.endswith("scanned-nature.pack.js" if is_offline else "canopy-atlas.png") for r in requests), requests
        page.locator("#close-panel").click()
        initial_path = REPORTS / f"{suffix}-globe.png"
        page.screenshot(path=initial_path)
        checks["globeImageColors"] = score_image(initial_path)
        if not force:
            checks["orbitRotation"] = sample_frames(context, page)
            page.locator("#reset").click()
        started = perf_counter()
        page.locator("#enter").click()
        page.wait_for_function("window.__earthP0.view === 'region' && window.__earthP0.regionId==='everest'")
        checks["everestMillis"] = round((perf_counter() - started) * 1000)
        if not force:
            checks["everestOrbit"] = sample_frames(context, page, "local")
        page.locator("#trace").click()
        page.wait_for_function("window.__earthP0.traceRow === 50")
        elevation = page.locator("#trace-value").inner_text()
        assert "m" in elevation
        page.locator("#row").press("ArrowRight")
        page.wait_for_function("window.__earthP0.traceRow === 51")
        assert page.locator("#trace-value").inner_text() != elevation
        checks["profile"] = elevation
        page.screenshot(path=REPORTS / f"{suffix}-profile.png")
        page.locator("#view-world").click()
        page.locator("[data-style=depth]").click()
        page.wait_for_function("window.__earthP0.style==='depth' && window.__earthP0.glError===0")
        page.locator("[data-style=mini]").click()
        page.wait_for_function("window.__earthP0.cloudGroups > 5 && window.__earthP0.forestClusters > 500")
        page.locator("[data-panel=settings]").click()
        page.locator("#cloud-layer").uncheck()
        page.locator("#forest-layer").uncheck()
        page.wait_for_function("window.__earthP0.cloudGroups === 0 && window.__earthP0.forestClusters === 0")
        page.locator("#cloud-layer").check()
        page.locator("#forest-layer").check()
        page.wait_for_function("window.__earthP0.cloudGroups > 0 && window.__earthP0.forestClusters > 0")
        page.locator("#close-panel").click()
        page.locator("[data-style=orbit]").click()

        canvas = page.locator("#globe")
        bounds = canvas.bounding_box()
        center = {"x": bounds["width"] * .59, "y": bounds["height"] / 2}
        canvas.click(position=center)
        assert " m" in page.locator("#altitude").inner_text()
        center_lon = float(page.locator("#longitude").inner_text().split("°")[0])
        canvas.click(position={"x": center["x"] + 70, "y": center["y"]})
        east_lon = float(page.locator("#longitude").inner_text().split("°")[0])
        assert east_lon > center_lon, (center_lon, east_lon)
        # Wait for the random camera pose, which is published on the next rendered frame.
        previous_pose = page.evaluate("[window.__earthP0.yaw, window.__earthP0.pitch]")
        page.locator("#random").click()
        page.wait_for_function("""([yaw, pitch]) => window.__earthP0.selected > 0 &&
           (window.__earthP0.yaw !== yaw || window.__earthP0.pitch !== pitch)""",arg=previous_pose)
        selected = page.evaluate("window.__earthP0.selected")
        canvas.click(position=center)
        assert page.evaluate("window.__earthP0.selected") == selected
        assert int(page.locator("#count").inner_text()) >= 1
        bounds = canvas.bounding_box()
        center = {"x": bounds["width"] / 2, "y": bounds["height"] / 2}
        x, y = bounds["x"] + center["x"], bounds["y"] + center["y"]
        yaw = page.evaluate("window.__earthP0.yaw")
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + 80, y + 18, steps=5)
        page.mouse.up()
        page.wait_for_function("(yaw) => window.__earthP0.yaw !== yaw", arg=yaw)
        page.mouse.wheel(0, -460)
        page.wait_for_function("window.__earthP0.zoom > 1.6")
        for _ in range(4):
            page.locator("#zoom-in").click()
        page.wait_for_function("(level) => window.__earthP0.maxLevel > level", arg=initial["maxLevel"])
        checks["zoomLOD"] = page.evaluate("window.__earthP0.maxLevel")
        page.locator("#reset").click()
        page.wait_for_function("window.__earthP0.zoom === 1 && window.__earthP0.selected === -1")
        page.locator("[data-panel=settings]").click()
        page.select_option("#height-scale", "1")
        page.wait_for_function("window.__earthP0.heightScale === 1")
        page.select_option("#height-scale", str(initial["heightScale"]))
        page.wait_for_function("(scale) => window.__earthP0.heightScale === scale", arg=initial["heightScale"])
        assert page.evaluate("window.__earthP0.landmarkMeshes") == 2
        page.locator("#close-panel").click()
        page.locator("#catalog").click()
        assert not page.locator("#local-sites [data-site=aiguille]").is_visible()
        page.locator("[data-site=rome]").click()
        page.wait_for_function("window.__earthP0.zoom > 4")
        assert page.locator("#place").inner_text() == "罗马 · 斗兽场"
        assert "12.49" in page.locator("#longitude").inner_text()
        assert page.locator("#landmark-source").get_attribute("href").startswith("https://colosseo.it/")
        if screen == "auto":
            page.screenshot(path=REPORTS / f"{suffix}-rome.png")
        checks["globalLandmark"] = True
        page.locator("#reset").click()
        page.wait_for_function("window.__earthP0.zoom === 1")
        canvas.press("ArrowLeft")
        page.wait_for_function("(yaw) => window.__earthP0.yaw !== yaw", arg=initial["yaw"])
        if screen == "auto":
            checks["globalRotation"] = sample_frames(context, page)
            page.locator("#reset").click()

        page.locator("#catalog").click()
        page.locator("[data-destination=alps]").click()
        started = perf_counter()
        page.locator("#enter").click()
        page.wait_for_function("""window.__earthP0.view === 'alps'
             || document.getElementById('status').textContent.endsWith('失败')""", timeout=45000)
        alps = page.evaluate("window.__earthP0")
        checks["alpsMillis"] = round((perf_counter() - started) * 1000)
        assert alps["view"] == "alps", page.locator("#detail").inner_text()
        assert alps["trees"] > 1000 and alps["rocks"] > 0 and alps["glError"] == 0 and alps["drawCalls"] >= 4, alps
        assert any(r.endswith("alps-rocks.pack.js" if is_offline else "shore-stone-2.mesh") for r in requests), requests
        page.locator("[data-panel=settings]").click()
        page.locator("#cloud-layer").uncheck()
        page.wait_for_function("window.__earthP0.mistBanks === 0")
        page.locator("#cloud-layer").check()
        page.wait_for_function("window.__earthP0.mistBanks === 3")
        page.locator("#weather-motion").check()
        page.wait_for_function("(p) => window.__earthP0.weatherTime > p + .10",arg=alps["weatherTime"])
        checks["valleyMistAndMotion"] = True
        page.locator("#close-panel").click()
        page.screenshot(path=REPORTS / f"{suffix}-alps.png")
        checks["alpsImageColors"] = score_image(REPORTS / f"{suffix}-alps.png")
        canvas.click(position=center)
        assert " m" in page.locator("#altitude").inner_text()
        page.locator("#alps-focus").click()
        page.wait_for_function("window.__earthP0.montBlancView && window.__earthP0.sampleZoom > 1.5")
        if screen == "auto":
            closeup = REPORTS / f"{suffix}-mont-blanc.png"
            page.screenshot(path=closeup)
            checks["montBlancImageColors"] = score_image(closeup)
        page.locator("#alps-focus").click()
        page.wait_for_function("!window.__earthP0.montBlancView && window.__earthP0.sampleZoom === 1")
        page.locator("#local-sites [data-site=aiguille]").click()
        page.wait_for_function("window.__earthP0.alpineSite?.id === 'aiguille'")
        assert page.evaluate("window.__earthP0.landmarkMeshes") == 2
        assert page.locator("#place").inner_text() == "南针峰 · 缆车站"
        assert "6.89" in page.locator("#longitude").inner_text()
        position = page.evaluate("window.__earthP0.cabinY")
        page.wait_for_function("(p) => Math.abs(window.__earthP0.cabinY-p) > .001", arg=position)
        if screen == "auto":
            page.screenshot(path=REPORTS / f"{suffix}-aiguille.png")
        assert any(r.endswith("alps-landmarks.pack.js" if is_offline else "aiguille-station.mesh") for r in requests)
        checks["alpineLandmarkAndCableCar"] = True
        checks["splatComparison"] = compare_splat(context, page, is_offline, suffix, requests)
        page.locator("#view-world").click()
        page.wait_for_function("window.__earthP0.view === 'world' && window.__earthP0.splatBytes === 0")
        assert not page.locator("#splat-control").is_visible()

        local = temp / f"{suffix}-save.json"
        page.locator("[data-panel=book]").click()
        with page.expect_download() as event:
            page.locator("#export").click()
        event.value.save_as(local)
        imported = save_from or local
        page.locator("#import").set_input_files(imported)
        page.wait_for_function("document.getElementById('status').textContent === '存档已导入'")
        assert int(page.locator("#count").inner_text()) == len(json.loads(imported.read_text())["discoveredIds"])
        assert not errors, errors
        assert not network, network
        return {
            "mode": mode, "case": screen, "status": "PASS", "initial": initial,
            "alps": {"trees": alps["trees"], "drawCalls": alps["drawCalls"]},
            "checks": checks, "warnings": warnings, "pageErrors": errors, "offlineHttpRequests": network
        }, local
    except Exception:
        page.screenshot(path=REPORTS / f"{suffix}-failure.png")
        state=page.evaluate("""() => ({report: window.__earthP0, visibility: document.visibilityState,
          prefersReducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches,
          checked: document.getElementById('weather-motion')?.checked})""")
        print("Browser diagnostics:", json.dumps({"errors": errors, "warnings": warnings, "state": state}, ensure_ascii=True))
        raise
    finally:
        context.close()


def main():
    results = []
    REPORTS.mkdir(exist_ok=True)
    use_hardware = os.environ.get("TEST_HARDWARE") == "1"
    flags = [] if use_hardware else ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"]
    if os.environ.get("TEST_WEBGPU") == "1":
        flags += ["--enable-unsafe-webgpu", "--enable-dawn-features=allow_unsafe_apis"]
    alternate = os.environ.get("CHROMIUM_PATH")
    channel = os.environ.get("EARTH_CHROMIUM_CHANNEL")
    if channel == "msedge":
        flags.append("--headless=new")
    try:
        with sync_playwright() as playwright, TemporaryDirectory(prefix="earth test ") as folder:
            temporary = Path(folder)
            offline = temporary / "地球 探索"
            webroot = temporary / "deploy"
            web = webroot / "nested-path"
            relocate(offline, "offline")
            relocate(web, "web")
            browser = playwright.chromium.launch(executable_path=alternate or None, channel=channel, args=flags)
            gpu = browser.new_browser_cdp_session().send("SystemInfo.getInfo")["gpu"]
            results.append({"browser": browser.version,
                            "graphics": "Default browser flags" if use_hardware else "SwiftShader / software",
                            "gpuDevices": [device["deviceString"] for device in gpu["devices"]],
                            "glRenderer": gpu.get("auxAttributes", {}).get("glRenderer"),
                            "zipExtracted": os.environ.get("TEST_ZIPS") == "1"})
            with serve(web) as web_url:
                results.append(run_case(browser, "offline", (offline / "index.html").as_uri(),
                                        temporary, True, "webgl")[0])
                source = temporary / "offline-webgl-save.json"
                results.append(run_case(browser, "web", web_url, temporary, True, "webgl", source)[0])
                results.append(run_case(browser, "web", web_url, temporary, False, "auto", source)[0])
                results.append(run_case(browser, "offline", (offline / "index.html").as_uri(),
                                        temporary, False, "auto", source)[0])
            browser.close()
    except Exception as error:
        results.append({"status": "FAIL", "reason": str(error)})
        raise
    finally:
        (REPORTS / "browser.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
