"""Live World Heritage selector, georeferenced models, components and map labels."""
import json,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
out=Path('reports/subject')
out.mkdir(parents=True,exist_ok=True)
url=sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8810/'
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chromium')
    page=browser.new_page(viewport={'width':1440,'height':900},reduced_motion='reduce')
    page.set_default_timeout(21000)
    errors=[];log=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda e:errors.append(e.text[:500]) if 'Shader Error' in e.text or 'WebGL: INVALID' in e.text else None)
    page.goto(url)
    page.wait_for_function('window.__earthP0?.ready || window.__earthP0?.error',timeout=65000)
    def state():return page.evaluate('window.__earthP0')
    first=state()
    assert first['ready'],[first,errors]
    def snap(name,site=None,zoom=0):
        if site:page.wait_for_function('id=>!window.__earthP0.flying && window.__earthP0.site===id',arg=site)
        if zoom:
            page.wait_for_function('z=>window.__earthP0.vectorZ>=z',arg=zoom)
            try:page.wait_for_function('!window.__earthP0.pending&&!window.__earthP0.fading&&!window.__earthP0.vectorPending',timeout=5600)
            except Exception:pass
        page.wait_for_timeout(350)
        page.screenshot(path=out/('heritage-'+name+'.jpg'),quality=94)
        s=state()
        assert not errors,errors
        assert all(s[k]==first[k] for k in ('scene','mesh','camera'))
        print(name,s['site'],s['lat'],s['lon'],s['monuments'],s['vectorZ'],flush=True)
        log.append(dict(s,tag=name))
        (out/'heritage.json').write_text(json.dumps(log,indent=2))
        return s
    page.click('#heritage-open')
    snap('index')
    page.click('#heritage-types [data-type=S]')
    assert '51 项' in page.inner_text('#heritage-status')
    first_entry=page.locator('#heritage-items button').first
    assert '专属造型' in first_entry.inner_text()
    snap('new')
    for t,n in [('C',991),('M',42),('N',240)]:
        page.click('#heritage-types [data-type='+t+']')
        assert str(n) in page.inner_text('#heritage-status')
    page.click('#heritage-more')
    page.click('#heritage-back')
    page.click('[data-record=wh-75]')
    snap('canyon','wh-75',12)
    page.click('#view-world')
    page.wait_for_function('!window.__earthP0.flying&&window.__earthP0.d>15000000')
    assert page.locator('.heritage-pin:visible').count()
    snap('orbital')
    page.locator('.heritage-pin:visible').first.click()
    page.wait_for_function('!window.__earthP0.flying&&window.__earthP0.d<200000')
    def go(q):
        page.click('#search-box')
        page.fill('#search',q)
        page.press('#search','Enter')
    go('雅典卫城')
    assert snap('parthenon','wh-404',14)['monuments']==1
    go('奇琴伊察古城')
    assert snap('castillo','wh-483',14)['monuments']==1
    go('长城')
    assert snap('wall','wh-438',14)['monuments']==1
    page.select_option('#components','1')
    page.wait_for_function('window.__earthP0.lon>119.7&&!window.__earthP0.flying')
    snap('pass','wh-438',14)
    go('黄山')
    snap('huangshan','wh-547',12)
    page.set_viewport_size({'width':390,'height':844})
    page.click('#heritage-open')
    page.click('#heritage-types [data-type=D]')
    assert '76 项' in page.inner_text('#heritage-status')
    page.click('#heritage-near')
    snap('mobile')
    page.fill('#heritage-query','祈年')
    page.click('[data-record=heaven]')
    snap('mobile-temple','heaven',14)
    assert not errors,errors
    browser.close()
print('Passed World Heritage, components, closeups, global pins and layout checks.')
