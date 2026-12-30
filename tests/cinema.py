"""Reproducible WebGL timing and image evidence against the running preview."""
import json, sys, statistics
from pathlib import Path
from playwright.sync_api import sync_playwright

tag = sys.argv[1] if len(sys.argv)>1 else 'after'
out = Path('reports/cinema') / tag
out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="chromium")
    page=browser.new_page(viewport=dict(width=1280,height=720),reduced_motion='reduce')
    page.route("https://**/*",lambda r:r.abort())
    errors=[]
    def log(msg):
        if 'Shader Error' in msg.text or 'INVALID_' in msg.text or ('Failed to load' not in msg.text and msg.type=='error'):
            if len(errors)<4: errors.append(msg.text[:4500]); print(errors[-1],flush=True)
    page.on('console',log)
    page.on('pageerror',lambda e: (print(str(e)[:600],flush=True),errors.append(str(e))))
    for name,path in [('cover',''),('palace','?site=palace&near=1'),('mountain','?site=wh-547&near=1')]:
        page.goto('http://127.0.0.1:8810/'+path,wait_until='domcontentloaded')
        page.wait_for_function('window.__earthP0?.ready && !__earthP0.flying',timeout=60000)
        page.wait_for_timeout(1250)
        assert not errors
        page.screenshot(path=out/(name+'.jpg'),quality=95)
        result=page.evaluate("""async ()=>{
          let gl=document.querySelector('#globe').getContext('webgl2'), ext=gl.getExtension('WEBGL_debug_renderer_info');
          let gpu=ext&&gl.getParameter(ext.UNMASKED_RENDERER_WEBGL);
          const frame=()=>new Promise(requestAnimationFrame);
          let dt=[],t=await frame();
          for(let i=0;i<32;i++){
            gl.canvas.dispatchEvent(new WheelEvent('wheel',{deltaY:i%16<8?-9:9,clientX:640,clientY:360}));
            let prev=__earthP0,u; do {u=await frame()} while(__earthP0===prev); if(i>=4)dt.push(u-t); t=u;
          }
          return {gpu,dt,state:__earthP0,error:gl.getError()}
        }""")
        print(name,result['gpu'],statistics.median(result['dt']),result['state'].get('cinema'),flush=True)
        (out/(name+'.json')).write_text(json.dumps(result,indent=2))
        assert not errors and not result['error']
    browser.close()

