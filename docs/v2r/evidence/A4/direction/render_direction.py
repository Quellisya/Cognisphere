"""Rasterize this directory's own SVGs at 2560x1600; requires locally installed Chrome/Edge and Python websockets.
No capture of user browser sessions, no editable repo file except the two matching PNGs.
Usage: python render_direction.py
"""
import asyncio, base64, json, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from websockets.asyncio.client import connect
D=Path(__file__).resolve().parent
NAMES=['K01-first-orbit','K02-read-the-building']
async def run(p):
    link=p/'DevToolsActivePort'
    for _ in range(150):
        if link.is_file(): break
        await asyncio.sleep(.1)
    port=int(link.read_text().splitlines()[0]); targets=json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json/list',timeout=5))
    target=next(t for t in targets if t['type']=='page')
    async with connect(target['webSocketDebuggerUrl'],max_size=32<<20) as w:
        i=0
        async def cmd(method,params=None):
            nonlocal i
            i+=1; req=i; await w.send(json.dumps({'id':req,'method':method,'params':params or {}}))
            while True:
                msg=json.loads(await asyncio.wait_for(w.recv(),20))
                if msg.get('id')==req:
                    if 'error' in msg: raise RuntimeError(msg['error'])
                    return msg.get('result',{})
        await cmd('Page.enable')
        await cmd('Emulation.setDeviceMetricsOverride',{'width':1600,'height':1000,'deviceScaleFactor':1.6,'mobile':False})
        for name in NAMES:
            # Inline locally authored SVG into the current blank tab; no navigation, external font or external image.
            svg=(D/(name+'.svg')).read_text('utf8')
            html='<html><meta charset="utf-8"><style>*{margin:0;padding:0}html,body,svg{width:1600px;height:1000px;overflow:hidden;display:block}</style><body>'+svg+'</body></html>'
            frame=(await cmd('Page.getFrameTree'))['frameTree']['frame']['id']
            await cmd('Page.setDocumentContent',{'frameId':frame,'html':html})
            await cmd('Runtime.evaluate',{'expression':'Promise.all([document.fonts.ready,...Array.from(document.querySelectorAll("image"),e=>new Promise(r=>{let i=new Image();i.onload=r;i.onerror=r;i.src=e.getAttribute("href")}))]).then(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))','awaitPromise':True,'returnByValue':True})
            data=await cmd('Page.captureScreenshot',{'format':'png','captureBeyondViewport':False,'fromSurface':True})
            raw=base64.b64decode(data['data']);assert raw[:8]==b'\x89PNG\r\n\x1a\n'
            assert (int.from_bytes(raw[16:20],'big'),int.from_bytes(raw[20:24],'big'))==(2560,1600)
            (D/(name+'.png')).write_bytes(raw)
def main():
    exe=next((Path(a) for a in [os.environ.get('COGNISPHERE_CHROME',''),r'C:\Program Files\Google\Chrome\Application\chrome.exe',r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'] if a and Path(a).is_file()),None)
    if not exe: raise SystemExit('Set COGNISPHERE_CHROME to a local Chromium executable.')
    tmpbase=Path(tempfile.gettempdir()).resolve()
    import shutil
    p=Path(tempfile.mkdtemp(prefix='cog-a4-direction-',dir=str(tmpbase))).resolve()
    assert p.parent==tmpbase and p.name.startswith('cog-a4-direction-')
    proc=subprocess.Popen([str(exe),'--headless=new','--disable-gpu','--disable-background-networking','--no-first-run','--no-default-browser-check','--remote-debugging-port=0','--remote-debugging-address=127.0.0.1',f'--user-data-dir={p}','about:blank'], creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try: asyncio.run(run(p))
    finally:
        proc.terminate()
        try: proc.wait(12)
        except subprocess.TimeoutExpired: proc.kill();proc.wait()
        if p.is_dir() and p.parent==tmpbase and p.name.startswith('cog-a4-direction-'): shutil.rmtree(p,ignore_errors=True)
if __name__=='__main__': main()

