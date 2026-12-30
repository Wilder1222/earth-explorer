"""Live, opt-in browser verification for non-curated coordinates and POIs."""
import json,sys,time
from pathlib import Path
from playwright.sync_api import sync_playwright
url=sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8810/'
out=Path('reports/subject/landmarks')
out.mkdir(exist_ok=True,parents=True)
with sync_playwright() as p:
    b=p.chromium.launch(channel='chromium')
    page=b.new_page(viewport={'width':1440,'height':900},reduced_motion='reduce')
    page.set_default_timeout(32000)
    errors=[]; logs=[]; search=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda m:errors.append(m.text[:900]) if 'Shader Error' in m.text or 'WebGL: INVALID' in m.text or 'CONTEXT_LOST' in m.text else None)
    page.on('request',lambda r:search.append(r.url) if 'photon.komoot.io' in r.url else None)
    page.goto(url)
    page.wait_for_function('window.__earthP0?.ready')
    def state():
        return page.evaluate('window.__earthP0')
    initial=state()
    def snap(name,z=14):
        page.wait_for_function("()=>!window.__earthP0.flying")
        page.wait_for_function("z=>{const s=window.__earthP0;return s.vectorZ>=z&&s.dem>=11&&!s.vectorFading&&s.vectorVisible>0}",arg=z)
        try:page.wait_for_function("window.__earthP0.vectorPending===0 && !window.__earthP0.fading",timeout=9000)
        except Exception:pass
        page.wait_for_timeout(350)
        s=state();s['tag']=name
        s['labels']=page.locator('#cartography .slip:visible').all_text_contents()
        logs.append(s)
        print(name,{k:s[k] for k in ['lat','lon','dem','vectorZ','vectorFailed','trees','buildings','monuments','roads']},s['labels'][:2],flush=True)
        page.screenshot(path=out/('live-'+name+'.jpg'),quality=94)
        assert all(s[k]==initial[k] for k in ['mesh','camera','scene'])
        assert not errors,errors[:3]
        (out/'live.json').write_text(json.dumps(logs,indent=2,ensure_ascii=False),encoding='utf-8')
        return s
    def enter(value):
        page.fill('#search',value)
        page.press('#search','Enter')
    def arrive(lat):
        page.wait_for_function('lat=>Math.abs(window.__earthP0.lat-lat)<.01&&!window.__earthP0.flying',arg=lat)
    enter('52.3728, 4.8936')
    arrive(52.3728)
    am=snap('amsterdam')
    assert am['buildings']>400 and am['roads']>100 and not search
    page.mouse.move(902,406);page.mouse.wheel(0,-335)
    page.wait_for_function('window.__earthP0.d<1350')
    page.wait_for_timeout(700)
    assert abs(state()['lon']-am['lon'])>.00001
    page.mouse.move(826,260);page.mouse.down();page.mouse.move(530,382,steps=9);page.mouse.up()
    snap('pan')
    page.click('[data-panel=settings]');page.uncheck('#labels')
    page.wait_for_selector('#cartography',state='hidden')
    page.check('#labels');page.click('#close-panel')
    enter('melbourne')
    page.wait_for_selector('#results button.active')
    assert len(search)==1
    page.press('#search','Enter');arrive(-37.814)
    wh=snap('melbourne',12)
    assert wh['roads']>0
    enter('上海');arrive(31.2419)
    cn=snap('shanghai');assert cn['monuments']>=1 and cn['buildings']>100
    enter('伯尔尼');arrive(46.947)
    be=snap('bern');assert be['labels'] and be['trees']>0
    page.locator('#cartography .slip:visible').first.click()
    page.wait_for_function("!window.__earthP0.flying && window.__earthP0.site==='point'")
    enter('国王湖');arrive(47.547)
    al=snap('forest',12);assert al['trees']>100
    page.set_viewport_size({'width':390,'height':844})
    page.click('#search-box');page.fill('#search','东京塔');page.press('#search','Enter')
    arrive(35.65858)
    tok=snap('mobile'); assert tok['monuments']>=1 and tok['buildings']>0
    assert not errors,errors[:3]
    b.close()
    print('Passed live vector, place search, coordinates, free zoom, map pins and cross-region controls.')
