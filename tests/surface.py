"""Web regression test. Run against a build or an extracted release."""
import argparse, functools, json, threading, time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

parser=argparse.ArgumentParser()
parser.add_argument('root',nargs='?',default='dist/web')
parser.add_argument('--out',default='reports/zoom-labels/browser')
args=parser.parse_args()
out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
http=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=args.root))
threading.Thread(target=http.serve_forever,daemon=True).start()
url='http://127.0.0.1:%d/'%http.server_port
report={}
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chromium')
    for name,w,h,mobile in [('desktop',1366,820,False),('portrait',390,844,True),('landscape',740,360,True)]:
        print('Checking',name,flush=True)
        context=browser.new_context(viewport={'width':w,'height':h},has_touch=mobile,reduced_motion='reduce')
        page=context.new_page()
        page.set_default_timeout(25000)
        errors=[];records=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('console',lambda m:errors.append(m.text[:500]) if ('Shader Error' in m.text or 'WebGL: INVALID' in m.text or 'texture units' in m.text or 'CONTEXT_LOST' in m.text or m.type=='error' and 'Failed to load resource' not in m.text) else None)
        # One isolated replay deliberately denies all third-party data requests.
        if mobile:page.route('https://**/*',lambda r:r.abort())
        page.goto(url,wait_until='domcontentloaded')
        page.wait_for_function('window.__earthP0?.ready')
        def state():return page.evaluate('window.__earthP0')
        def snap(tag):
            page.wait_for_timeout(220)
            s=state()
            records.append(s)
            assert s['ready'] and s['triangles']>=294912 and s['eye']>0
            assert (s['scene'],s['camera'],s['mesh'])==(records[0]['scene'],records[0]['camera'],records[0]['mesh'])
            page.screenshot(path=out/(name+'-'+tag+'.jpg'),quality=88)
            assert not errors,errors[:3]
        def land(site):
            page.wait_for_function("id=>window.__earthP0.site===id&&!window.__earthP0.flying",arg=site)
            page.wait_for_timeout(550)
        snap('start')
        assert state()['style']=='mini' and state()['site']=='cover' and state()['d']==16900
        assert state()['trees']>250
        if not mobile:
            page.click('#voyage')
            page.wait_for_function('window.__earthP0.flying && window.__earthP0.d>20500')
            page.click('#voyage')
            page.wait_for_function('!window.__earthP0.flying')
            assert page.get_attribute('#voyage','aria-pressed')=='false'
            page.click('#home');land('cover')
            page.click('#cartography button:text("霞慕尼")')
            land('chamonix');snap('village')
            page.click('#home');land('cover')
        page.click('#view-world')
        page.wait_for_function('window.__earthP0.d===15900000 && !window.__earthP0.flying')
        snap('globe')
        if not mobile:
            page.mouse.move(810,440)
            page.mouse.wheel(0,-750)
            page.wait_for_function('window.__earthP0.d<5000000')
            page.mouse.wheel(0,440)
            page.wait_for_function('window.__earthP0.d>5800000')
        page.click('#enter')
        land('cover')
        assert state()['d']==16900
        if name=='landscape':
            page.click('#catalog')
            page.click('[data-destination="everest"]')
        else:
            page.click('#local-sites [data-site="everest"]')
        land('everest');snap('summit')
        assert state()['d']==4250 and state()['detail']==13
        if mobile:
            assert state()['failed']>0
            client=context.new_cdp_session(page)
            for i in range(8):
                client.send('Input.dispatchTouchEvent',{'type':'touchStart' if not i else 'touchMove','touchPoints':[{'x':w*.5-28-i*7,'y':h*.41,'id':1},{'x':w*.5+28+i*7,'y':h*.41,'id':2}]})
            client.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
            page.wait_for_function('window.__earthP0.d<2300')
            if name=='portrait':
                page.click('#local-sites [data-site="arve"]');land('arve');snap('river')
                assert state()['trees']>1000
        else:
            page.mouse.click(738,420)
            page.wait_for_selector('#altitude:visible')
            print('Sample',page.inner_text('#readout'),flush=True)
            assert '27.98' in page.inner_text('#latitude')
            page.click('#dismiss')
            page.click('#trace');page.wait_for_selector('#chart')
            page.focus('#chart');page.keyboard.press('ArrowRight')
            assert 'km' in page.inner_text('#range')
            page.click('#end-trace')
            page.click('#local-sites [data-site="arve"]');land('arve');snap('river')
            assert state()['trees']>1000 and state()['detail']>=17
            page.click('[data-panel=settings]');page.uncheck('#forest-layer')
            page.wait_for_function('window.__earthP0.trees===0')
            page.check('#forest-layer');page.click('#close-panel')
            page.mouse.move(740,340);page.mouse.down(button='right');page.mouse.move(840,320,steps=8);page.mouse.up(button='right')
            page.wait_for_function('Math.abs(window.__earthP0.bearing+46)>15')
            page.fill('#search','埃菲尔');page.press('#search','Enter')
            land('paris');snap('city')
            assert state()['city'] and state()['trees']>10000
            page.focus('#dolly');page.keyboard.press('End')
            page.wait_for_function('window.__earthP0.d<=39')
            snap('close')
            page.focus('#dolly');page.keyboard.press('Home')
            page.wait_for_function('window.__earthP0.d>30000000')
            page.click('[data-style=depth]')
            page.wait_for_function("window.__earthP0.style==='depth'")
            page.click('[data-panel=settings]');page.click('[data-angle="158"]');page.click('#close-panel')
            page.click('[data-style=orbit]');snap('night')
            page.click('#home');page.wait_for_function('window.__earthP0.d===16900 && window.__earthP0.lightAngle===46 && !window.__earthP0.flying')
            page.fill('#search','法国');page.press('#search','Enter')
            page.wait_for_function("document.querySelector('#count').textContent!=='0'")
            page.wait_for_function("!window.__earthP0.flying")
            snap('country')
        assert not errors,errors[:3]
        report[name]=records
        context.close()
    browser.close()
http.shutdown()
(out/'browser.json').write_text(json.dumps(report,indent=2))
print('Passed Web controls, continuous camera/mesh, local and remote data, mobile gestures and failure fallback.')
