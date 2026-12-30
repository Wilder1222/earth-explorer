"""Record a real-time route in the built Web app using the public controls."""

from playwright.sync_api import sync_playwright
from pathlib import Path
import sys, json, time, subprocess

out = Path("reports/subject")
out.mkdir(exist_ok=True, parents=True)
url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8810/"
with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium")
    size = {"width": 1440, "height": 900}
    context = b.new_context(viewport=size, record_video_dir=out, record_video_size=size)
    page = context.new_page()
    logs = []
    page.on("console", lambda m: logs.append(m.text[:1024]) if m.type in ("warning", "error") else None)
    page.on("pageerror", lambda e: logs.append(str(e)))
    page.goto(url)
    page.wait_for_function("window.__earthP0?.ready", timeout=60000)
    page.evaluate("""() => {
     window.route=[]
     function observe(t) {
        const {site,d,scene,mesh,camera,eye,bearing,tilt,pending,failed,detail,trees,buildings,monuments,editionIdLoaded,editionFade,vectorZ}=window.__earthP0
        route.push({site,t,d,scene,mesh,camera,eye,bearing,tilt,pending,failed,detail,trees,buildings,monuments,editionIdLoaded,editionFade,vectorZ})
        requestAnimationFrame(observe)
     }
     requestAnimationFrame(observe)
    }""")
    page.wait_for_timeout(1600)

    def capture(tag):
        page.screenshot(path=out / ("flight-" + tag + ".jpg"), quality=95)

    def travel(name, site, level):
        page.fill("#search", name)
        page.press("#search", "Enter")
        page.wait_for_function(
            "id=>window.__earthP0.site===id&&!window.__earthP0.flying", arg=site, timeout=78000
        )
        page.wait_for_function("z=>window.__earthP0.vectorZ>=z", arg=level, timeout=30000)
        page.wait_for_function(
            "id=>__earthP0.editionIdLoaded===id && __earthP0.editionFade===1", arg=int(site[3:])
        )
        page.wait_for_timeout(1150)
        capture(site)
        page.click("#auto")
        page.wait_for_timeout(1820)
        page.click("#auto")
        page.click("#inspect-place")
        page.wait_for_function("!window.__earthP0.flying")
        page.wait_for_timeout(1900)
        capture(site + "-near")

    start = page.evaluate("performance.now()/1000")
    page.wait_for_timeout(1350)
    page.click("#view-world")
    page.wait_for_function("window.__earthP0.d>15890000&&!window.__earthP0.flying", timeout=60000)
    page.wait_for_timeout(1150)
    capture("space")
    travel("圣米歇尔山", "wh-80", 14)
    travel("加德桥", "wh-344", 14)
    travel("尼姆方形神殿", "wh-1569", 14)
    page.wait_for_timeout(970)
    frames = page.evaluate("route")
    (out / "flight.json").write_text(json.dumps({"frames": frames, "logs": logs}), encoding="utf8")
    video = page.video
    context.close()
    b.close()
    path = video.path()
    print("frames", len(frames), "logs", logs[:2], flush=True)
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            str(max(0, start - 0.7)),
            "-i",
            str(path),
            "-c:v",
            "libx264",
            "-crf",
            "17",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out / "flight.mp4"),
        ],
        check=True,
    )
    path.unlink()
    assert len(set((f["scene"], f["camera"], f["mesh"]) for f in frames)) == 1
    assert (
        max(f["d"] for f in frames) >= 15900000
        and frames[-1]["site"] == "wh-1569"
        and frames[-1]["editionIdLoaded"] == 1569
        and frames[-1]["editionFade"] == 1
    )
    assert min(f["eye"] for f in frames) > 0
    assert not any("texture units" in s or "Shader Error" in s or "INVALID_OPERATION" in s for s in logs)

    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(out / "flight.mp4"),
            "-vf",
            "fps=1/2,scale=320:200,tile=4x5",
            "-q:v",
            "2",
            str(out / "review-%02d.jpg"),
        ],
        check=True,
    )
