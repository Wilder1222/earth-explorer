"""Re-run the exploration path on an extracted, network-disabled Portable ZIP."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json, subprocess, sys
from time import perf_counter
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from browser import relocate, score_image
OUT=ROOT/'reports/orbit/tour'
SITES=json.loads((ROOT/'src/atlas.json').read_text(encoding='utf8'))


def review(browser, entry, folder):
    movie='--movie' in sys.argv
    viewport={'width':1440,'height':900}
    capture=dict(record_video_dir=folder,record_video_size=viewport) if movie else {}
    ctx=browser.new_context(offline=True,viewport=viewport,has_touch=True,
                            reduced_motion='no-preference' if movie else 'reduce',**capture)
    errors,network=[],[]
    ctx.route('http://**/*',lambda r:r.abort())
    ctx.route('https://**/*',lambda r:r.abort())
    begin=perf_counter()
    page=ctx.new_page()
    page.on('request',lambda r: network.append(r.url) if r.url.startswith(('http:','https:')) else None)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
    def wait(expr):
        page.wait_for_function('window.__earthP0 && ('+expr+')',timeout=70000)
    def click(q):
        page.locator(q).click()
    def pause(ms):
        page.wait_for_timeout(ms if movie else 100)
    def snap(name):
        page.wait_for_timeout(220)
        target=OUT/(name+'.jpg')
        page.screenshot(path=target,quality=94)
        assert score_image(target)
        assert page.evaluate('window.__earthP0.glError')==0
        print('Captured',name,flush=True)
    def back():
        click('#view-world')
        wait("window.__earthP0.view==='world'")
    def spin(ms):
        click('#auto')
        wait("window.__earthP0.auto")
        pause(ms)
        click('#auto')
        wait("!window.__earthP0.auto")
    def go(key):
        click('#catalog')
        click('[data-destination='+key+']')
        wait("window.__earthP0.site==='"+key+"' && !window.__earthP0.flying")
    def enter(key):
        click('#enter')
        wait("window.__earthP0.regionId==='"+key+"' && window.__earthP0.sampleZoom===1")

    page.goto(entry,timeout=90000)
    wait('window.__earthP0.ready')
    start=perf_counter()-begin
    if movie:
        page.mouse.move(1,1)
        pause(1200)
        spin(1550)
        click('#reset')
        click('[data-panel=settings]')
        click('[data-angle="78"]')
        pause(1150)
        click('[data-angle="158"]')
        pause(1000)
        click('#close-panel')
        click('#home')
        enter('everest')
        spin(1750)
        click('#trace')
        chart=page.locator('#chart').bounding_box()
        for i in range(44):
            page.mouse.move(chart['x']+chart['width']*(.13+.017*i),chart['y']+40)
            pause(27)
        pause(580)
        back()
        click('[data-style=depth]')
        go('mariana')
        enter('mariana')
        spin(1700)
        back()
        click('[data-style=mini]')
        go('alps')
        enter('alps')
        spin(1540)
        click('#alps-focus')
        pause(1400)
        click('#local-sites [data-site=aiguille]')
        wait("window.__earthP0.alpineSite?.id==='aiguille'")
        spin(2500)
        pause(850)
        assert not errors and not network,(errors,network)
        video=page.video
        ctx.close()
        subprocess.run(['ffmpeg','-y','-loglevel','error','-ss',str(start),'-i',str(video.path()),'-an',
                        '-c:v','libx264','-crf','17','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',
                        str(OUT/'atlas.mp4')],check=True)
        return
    snap('earth')
    for angle in [78,158]:
        click('[data-panel=settings]')
        click('[data-angle="'+str(angle)+'"]')
        click('#close-panel')
        snap('dusk' if angle==78 else 'night')
    click('#home')
    for style in ['depth','mini','orbit']:
        click('[data-style='+style+']')
        wait("window.__earthP0.style==='"+style+"'")
        if style!='orbit':snap(style)
    for site in SITES:
        key=site['id']
        go(key)
        pose=page.evaluate("[__earthP0.yaw,__earthP0.pitch,__earthP0.zoom]")
        enter(key)
        snap(key)
        click('#trace')
        page.locator('#row').press('ArrowRight')
        wait("window.__earthP0.traceRow!=null")
        page.locator('#chart').press('ArrowRight')
        if key=='everest':
            snap('section')
            sample=page.locator('#trace-value').inner_text()
            click('[data-panel=settings]')
            page.select_option('#height-scale','1')
            wait('window.__earthP0.regionalScale===1')
            assert page.locator('#trace-value').inner_text()==sample
            click('#close-panel')
        click('#end-trace')
        if key=='alps':
            click('#local-sites [data-site=aiguille]')
            snap('station')
        back()
        assert pose==page.evaluate("[__earthP0.yaw,__earthP0.pitch,__earthP0.zoom]")
    for key in ['rome','paris']:
        click('#catalog')
        click('#landmark-guide [data-site='+key+']')
        snap(key)
    click('#home')
    page.locator('#search').fill('中国')
    page.locator('#search').press('Enter')
    wait('window.__earthP0.selected===140')
    assert page.locator('#place').inner_text()=='中国'
    snap('country')
    enter('custom')
    snap('custom')
    back()
    wait('window.__earthP0.selected===140')
    page.set_viewport_size({'width':393,'height':852})
    page.locator('#home').tap()
    snap('phone')
    # Emulate an actual two-pointer pinch. No zoom button or script state change.
    dev=ctx.new_cdp_session(page)
    for n in range(7):
        dev.send('Input.dispatchTouchEvent',{'type':'touchMove' if n else 'touchStart',
            'touchPoints':[{'x':147-8*n,'y':347,'id':1},{'x':247+8*n,'y':347,'id':2}]})
    dev.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
    wait('window.__earthP0.zoom>1.6')
    dev.detach()
    page.locator('#reset').tap()
    enter('everest')
    page.locator('#trace').tap()
    snap('phone-trace')
    page.locator('#end-trace').tap()
    back()
    page.set_viewport_size({'width':740,'height':360})
    snap('landscape')
    assert not network and not errors,(network,errors)
    data=dict(status='PASS',sites=len(SITES),search=True,returnPose=True,custom=True,pinch=True,
              network=network,errors=errors,browser=browser.version,backend=page.evaluate('__earthP0.backend'))
    (OUT/'review.json').write_text(json.dumps(data,indent=2))
    ctx.close()


if __name__=='__main__':
    import os
    os.environ['TEST_ZIPS']='1'
    OUT.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='地表 漫游 ') as temp, sync_playwright() as pw:
        root=Path(temp)/'离线 模型'
        relocate(root,'offline')
        browser=pw.chromium.launch(channel='chromium')
        try:
            review(browser,(root/'index.html').as_uri(),temp)
        finally:
            browser.close()
