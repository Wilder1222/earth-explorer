"""Photograph the three release views and optionally capture a full real-time mesh orbit."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from browser import serve


def capture(out, movie):
    presets = json.loads((ROOT / 'src/engine/review-views.json').read_text())
    w, h = presets['frame']
    out.mkdir(parents=True, exist_ok=True)
    with serve(ROOT / 'dist/web') as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', args=['--headless=new'])
        page = browser.new_page(viewport={'width': w, 'height': h}, reduced_motion='reduce')
        page.goto(url + '?measureCamera')
        page.wait_for_function('window.__earthP0?.ready')
        page.add_style_tag(content='#explorer > :not(#globe),#status {visibility:hidden}')
        settle = '() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))'
        page.evaluate(settle)
        canvas = page.locator('#globe')
        assert canvas.bounding_box()['width'] == w and canvas.bounding_box()['height'] == h
        canvas.screenshot(path=out/'globe.png')
        def click(selector):
            page.locator(selector).evaluate('b => b.click()')
        click('[data-destination=alps]')
        click('#enter')
        page.wait_for_function('window.__earthP0.view === "alps"')
        click('#alps-focus')
        page.wait_for_function('window.__earthP0.montBlancView')
        canvas.screenshot(path=out/'massif.png')
        click('#local-sites [data-site=aiguille]')
        page.wait_for_function('window.__earthP0.stationPixels')
        canvas.screenshot(path=out/'station.png')
        marks = page.evaluate('window.__earthP0.stationPixels')
        (out/'station.json').write_text(json.dumps(marks, indent=2))
        if movie:
            fps, frames = 24, 240
            start = 1000
            initial_yaw = page.evaluate('window.__earthP0.sampleYaw')
            page.mouse.move(start, h/2)
            page.mouse.down()
            with TemporaryDirectory() as temp:
                for frame in range(frames):
                    phase = frame / (frames-1)
                    # Ease only at the ends and return to the registered front camera.
                    angle = 2*math.pi*(phase - .82*math.sin(2*math.pi*phase)/(2*math.pi))
                    # Start with a small diagonal drag to engage the app's drag threshold.
                    if frame == 1:
                        page.mouse.move(start-6, h/2)
                    page.mouse.move(start-angle/.008, h/2)
                    page.evaluate(settle)
                    page.screenshot(path=Path(temp)/f'{frame:04d}.png')
                page.mouse.up()
                turn = page.evaluate('window.__earthP0.sampleYaw') - initial_yaw
                assert abs(turn-2*math.pi) < .012, f'Incomplete orbit: {math.degrees(turn):.2f} degrees'
                subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-framerate',str(fps),
                                '-i',str(Path(temp)/'%04d.png'),'-c:v','libx264','-crf','17',
                                '-pix_fmt','yuv420p','-movflags','+faststart',str(movie)],check=True)
        browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--movie', type=Path)
    args = parser.parse_args()
    capture(args.output, args.movie)
