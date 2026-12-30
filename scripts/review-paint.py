"""Record a real-time route in the built Web app using the public controls."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import sys,json,time,subprocess
out=Path('reports/paint'); out.mkdir(exist_ok=True,parents=True)
url=sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8810/'
with sync_playwright() as p:
    b=p.chromium.launch(channel="chromium")
    size={'width':1440,'height':900}
    context=b.new_context(viewport=size,record_video_dir=out,record_video_size=size)
    page=context.new_page()
    logs=[]
    page.on('console',lambda m:logs.append(m.text[:1024]) if m.type in ('warning','error') else None)
    page.on('pageerror',lambda e:logs.append(str(e)))
    page.goto(url)
    page.wait_for_function('window.__earthP0?.ready')
    page.evaluate("""() => {
     window.route=[]
     function observe(t) {
        const {site,d,scene,mesh,camera,eye,bearing,tilt,pending,failed,detail,trees}=window.__earthP0
        route.push({site,t,d,scene,mesh,camera,eye,bearing,tilt,pending,failed,detail,trees})
        requestAnimationFrame(observe)
     }
     requestAnimationFrame(observe)
    }""")
    page.wait_for_timeout(550)
    start=page.evaluate('performance.now()/1000')
    def capture(name):
        page.screenshot(path=out/(name+'.jpg'),quality=95)
    page.wait_for_timeout(1350)
    capture('cover')
    page.click('#voyage')
    page.wait_for_function('window.__earthP0.flying')
    page.wait_for_function('window.__earthP0.d>15890000',timeout=60000)
    capture('space')
    page.wait_for_function('!window.__earthP0.flying',timeout=90000)
    page.wait_for_timeout(900)
    capture('river')
    page.click('#auto')
    page.wait_for_timeout(2100)
    page.click('#auto')
    page.wait_for_timeout(550)
    frames=page.evaluate('route')
    (out/'flight.json').write_text(json.dumps({'frames':frames,'logs':logs}),encoding='utf8')
    video=page.video
    context.close(); b.close()
    path=video.path()
    print('frames',len(frames),'logs',logs[:2],flush=True)
    subprocess.run(['ffmpeg','-loglevel','error','-y','-ss',str(max(0,start-.7)),'-i',str(path),'-c:v','libx264','-crf','17','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'flight.mp4')],check=True)
    path.unlink()
    assert len(set((f['scene'],f['camera'],f['mesh']) for f in frames))==1
    assert max(f['d'] for f in frames)>=15900000 and frames[-1]['d']==293
    assert min(f['eye'] for f in frames)>0
    assert not any('Shader Error' in s or 'INVALID_OPERATION' in s for s in logs)

    subprocess.run(['ffmpeg','-loglevel','error','-y','-i',str(out/'flight.mp4'),'-vf','fps=1,scale=320:200,tile=4x5','-q:v','2',str(out/'review-%02d.jpg')],check=True)
