"""Re-run: python verify_live.py --out NEW_DIRECTORY ; use --fixture only for a clearly labelled independent pipeline boot test."""
import argparse,base64,hashlib,io,json,math,os,re,threading
from pathlib import Path
from datetime import datetime, timezone
import platform, importlib.metadata
from PIL import Image, ImageStat, ImageChops
from cdp import chrome_run,click,click_xy,coord,key,mouse,settle,viewport,wait
from serve import HERE,server
D=math.dist
def writej(p,data):p.write_bytes((json.dumps(data,indent=2,ensure_ascii=False)+'\n').encode('utf8'))
def snap(s):return s.js('window.a5?.snapshot()')
def screenshot(s,p):
    settle(s);raw=base64.b64decode(s.call('Page.captureScreenshot',{'format':'png','fromSurface':True,'captureBeyondViewport':False})['data']);p.write_bytes(raw)
    with Image.open(io.BytesIO(raw)) as im:
        sz=list(im.size);thumb=im.convert('L');thumb.thumbnail((200,130));tones=sum(v>0 for v in thumb.histogram());std=ImageStat.Stat(thumb).stddev[0]
    assert std>2 and tones>10,(p,tones,std)
    return {'path':'proof/'+p.name,'sha256':hashlib.sha256(raw).hexdigest(),'pixels':sz,'occupiedLumaBins':tones,'lumaStdDev':round(std,3)}
def apply(s,item,idx):
    s.js('window.a5.proof(false)');viewport(s,[1440,950]);settle(s);click(s,('#front','#oblique')[idx]);settle(s)
    assert snap(s)['poseId']==item['poses'][idx]['id'] and snap(s)['mode']=='preset'
def network(ev,url,denied):
    def tidy(raw):
        if raw.startswith('blob:'+url):return 'blob:<embedded local GLB image>'
        if raw.startswith(url+'/'):return '<loopback>'+raw[len(url):]
        return raw
    req=[];res=[];exc=[];console=[]
    for kind,p in ev:
        if kind=='Network.requestWillBeSent':req.append(tidy(p['request']['url']))
        if kind=='Network.responseReceived':res.append([tidy(p['response']['url']),p['response']['status']])
        if kind=='Runtime.exceptionThrown':exc.append(p['exceptionDetails']['text'])
        if kind=='Runtime.consoleAPICalled' and p['type'] in ('error','warning','warn'):
            console.append({'level':p['type'],'message':[x.get('value',x.get('description')) for x in p['args']]})
        if kind=='Log.entryAdded' and p['entry']['level'] in ('error','warning'):
            console.append({'level':p['entry']['level'],'message':p['entry']['text']})
    ext=[u for u in req if not (u.startswith(('<loopback>/','blob:<embedded','data:')) or u=='about:blank')]
    return {'requests':req,'responses':res,'offsitePageRequests':ext,'pageExceptions':exc,'warningsOrErrors':console,'isolation':'ephemeral Chrome profile, deny proxy, loopback bypass only, CSP local-only, embedded blobs local','browserBackgroundDenyCount':len(denied)}
def interact(s,item,img_out):
    apply(s,item,0);fixed=snap(s)
    a=coord(s,'#view',.45,.5);z=coord(s,'#view',.54,.52)
    mouse(s,'mouseMoved',*a);mouse(s,'mousePressed',*a,button='left',buttons=1,clickCount=1)
    for i in range(1,9):mouse(s,'mouseMoved',*(a[j]+(z[j]-a[j])*i/8 for j in (0,1)),button='left',buttons=1)
    mouse(s,'mouseReleased',*z,button='left',buttons=0,clickCount=1);settle(s);drag=snap(s);assert drag['mode']=='free' and D(fixed['eye'],drag['eye'])>.025
    mouse(s,'mouseWheel',*a,deltaX=0,deltaY=-150);settle(s);wheel=snap(s)
    radius=lambda q:D(q['eye'],q['target']);assert D(drag['eye'],wheel['eye'])>.015 and radius(wheel)<radius(drag)
    click(s,'#restore');settle(s);back=snap(s);assert D(back['eye'],fixed['eye'])<.00002 and back['poseId']==fixed['poseId']
    xy=s.js("(()=>{for(const p of [[.05,.04],[.1,0],[-.08,.04],[.03,-.1],[0,0]])if(window.a5.hitAt(p))return p;return null})()")
    assert xy is not None;click_xy(s,*coord(s,'#view',(xy[0]+1)/2,(1-xy[1])/2));settle(s);picked=snap(s)
    assert picked['selected']['mode']=='pointer' and picked['hit'] and fixed['light']==wheel['light']
    return {'orbitEyeDeltaM':round(D(fixed['eye'],drag['eye']),6),'wheelEyeDeltaM':round(D(wheel['eye'],drag['eye']),6),'radiusBeforeZoomM':round(radius(drag),6),'radiusAfterZoomM':round(radius(wheel),6),'restoredEyeDeltaM':round(D(back['eye'],fixed['eye']),7),'pickedNDC':picked['selected']['ndc'],'pickedRealMesh':picked['hit'],'lightUnchanged':fixed['light']==wheel['light']}
def assembly_contrast(s,item,report,folder):
    inst=item['installation'];front=report['captures']['generic-front']['observation'];o=front['installation']; att=inst['marker']
    assert o['mounted'] and o['instanceId']==inst['instanceId'] and o['templateId']==item['id'] and o['marker']['sha256']==att['sha256']
    assert o['actualMount']==att['parent_node'] and o['socket']==att['socket_id'] and D(o['parentWorld'],o['realSocketWorld'])<.00002,o
    assert D(o['localPosition'],att['translation_gltf_m'])<.00002 and D(o['worldPosition'],[1.12,2.91,.114])<.0002,o
    assert o['visibleSurfaceTrace'] and o['visibleSurfaceTrace']['hit']['isResearchMarker'] and o['marker']['triangles']>0,o
    apply(s,item,0);click(s,'#mount-toggle');settle(s);assert not snap(s)['installation']['mounted'] and not snap(s)['hit']['isResearchMarker']
    sz=item['poses'][0]['pixels'];viewport(s,sz);s.js('window.a5.proof(true)');settle(s);bare=snap(s)
    assert D(bare['eye'],front['eye'])<.00002 and D(bare['target'],front['target'])<.00002 and bare['light']==front['light']
    report['images']['generic-template-front']=screenshot(s,folder/'generic-template-front.png')
    with Image.open(folder/'generic-front.png') as ia,Image.open(folder/'generic-template-front.png') as ib:
        diff=ImageChops.difference(ia.convert('RGB'),ib.convert('RGB'));channels=diff.split();mask=ImageChops.lighter(ImageChops.lighter(channels[0],channels[1]),channels[2]).point(lambda v:255 if v>=4 else 0)
        changed=mask.histogram()[255];bbox=mask.getbbox();assert changed>30 and bbox,('no distinguishable geometric instance in the held shot',changed,bbox)
    s.js('window.a5.proof(false)');viewport(s,[1440,950]);settle(s);click(s,'#mount-toggle')
    wait(lambda:snap(s)['installation'].get('mounted'),'re-mounted research marker');settle(s)
    report['installationContrast']={'instanceId':inst['instanceId'],'templateId':item['id'],'preset':inst['presetSource'],'presetSHA256':inst['presetSHA256'],'nativeParentNode':o['actualMount'],'nativeSocket':o['socket'],'actualWorldPosition':o['worldPosition'],'frontActualVisibleMesh':o['visibleSurfaceTrace']['hit'],'separateThirdGLB':att['document'],'markerSHA256':att['sha256'],'markerTriangleCount':o['marker']['triangles'],'sameCameraNoMarker':'proof/generic-template-front.png','sameCameraInstalled':'proof/generic-front.png','changedPixelsAtLeastFourCodeValues':changed,'changedPixelBoundingBox':bbox,'reversibleViaUI':True}

def run(a):
    a.out.mkdir(parents=True,exist_ok=False);proof=a.out/'proof';proof.mkdir()
    srv=server(a.assets_root,0,a.fixture);threading.Thread(target=srv.serve_forever,daemon=True).start();url='http://127.0.0.1:'+str(srv.server_port)
    report={'schema':'a5-live-proof/1','startedUTC':datetime.now(timezone.utc).isoformat(),'host':{'os':platform.system(),'osBuild':platform.version(),'python':platform.python_version(),'pillow':importlib.metadata.version('Pillow'),'websockets':importlib.metadata.version('websockets')},'fixture':a.fixture,'assetPaths':{},'captures':{},'interactions':{},'images':{}};log=None;s=None
    try:
        with chrome_run(a.chrome,a.gpu) as (s,version,devices,deny):
            viewport(s,[1440,950]);s.call('Page.navigate',{'url':url+'/'})
            def ready():
                v=snap(s)
                if v and v['error']:raise RuntimeError(v['error'])
                return v and v['ready']
            wait(ready,'real webgl model should become visible');start=snap(s);gpu=start['gpu'];assert a.fixture is start['fixture'] and not re.search('swiftshader|software raster|llvmpipe|microsoft basic',gpu['renderer'],re.I),gpu
            report.update(browser=version,gpuBrowser=devices,actualCanvas=gpu,light=start['light'],harness='Fresh profile, verified WebGL2, browser compositor screenshots, no software fallback')
            for i,item in enumerate(srv.catalog['assets']):
                label=['landmark','generic'][i] if not a.fixture else 'fixture-'+str(i)
                report['assetPaths'][item['id']]={k:item[k] for k in ('glbSource','contractSource','contractSHA256','sha256') if k in item}
                if i:
                    s.js('window.a5.proof(false)');viewport(s,[1440,950]);settle(s);click(s,'#asset');key(s,'Escape',27);key(s,'End',35);key(s,'Enter',13)
                    wait(lambda:ready() and snap(s)['assetId']==item['id'],'native asset select')
                for j,q in enumerate(item['poses']):
                    apply(s,item,j);viewport(s,q['pixels']);s.js('window.a5.proof(true)');settle(s);observed=snap(s)
                    hit=observed['centerHit'];exp=q['expectedHit']
                    assert observed['renderBuffer']==q['pixels']==observed['displayCSS'] and observed['pixelRatio']==1,observed
                    assert D(observed['eye'],q['eye'])<.00002 and D(observed['target'],q['target'])<.00002 and abs(observed['fovY']-q['fovY'])<.0001
                    assert hit and observed['draw']['triangles']>0 and observed['asset']['sha256']==item['sha256'],observed
                    assert abs(D(observed['eye'],hit['point'])-hit['distance'])<.00002
                    delta=abs(exp['distance']-hit['distance']);posdelta=D(exp['point'],hit['point'])
                    assert delta<.02 and posdelta<.02,('Blender vs runtime',label,j,exp,hit)
                    assert (abs(hit['distance']-1)<.025 if i==0 else 3<=hit['distance']<=5),hit
                    k=label+'-'+('front','oblique')[j];meta=screenshot(s,proof/(k+'.png'));assert meta['pixels']==q['pixels']
                    report['images'][k]=meta;report['captures'][k]={'sourceCamera':q,'observation':observed,'distanceDifferenceM':round(delta,7),'intersectionPointDifferenceM':round(posdelta,7)}
                if not a.fixture and i==1:assembly_contrast(s,item,report,proof)
                report['interactions'][label]=interact(s,item,proof)
                if i==1:
                    apply(s,item,1);report['images']['workbench']=screenshot(s,proof/'workbench.png')
            log=network(s.events,url,deny.denied);assert not log['offsitePageRequests'] and not log['pageExceptions'] and not [x for x in log['responses'] if x[1]>=400] and not [x for x in log['warningsOrErrors'] if x['level']=='error'],log
            assert all(['<loopback>'+x['url'],200] in log['responses'] for x in srv.catalog['assets'])
            if not a.fixture:assert ['<loopback>'+srv.catalog['assets'][1]['installation']['marker']['url'],200] in log['responses']
            report['network']={'offsitePageRequests':len(log['offsitePageRequests']),'pageExceptions':len(log['pageExceptions']),'GLBResponses':[r for r in log['responses'] if r[0].endswith('.glb')]}
            report['limits']=['Two component close-ups, not G0, G1, engine selection, a full city, or promised performance.','Fixed camera, sun direction, and exposure. Offline path tracing and hardware WebGL2 differ.']
    except BaseException:
        if s:writej(a.out/'diagnostic.json',network(s.events,url,[]))
        raise
    finally:srv.shutdown();srv.server_close()
    writej(a.out/'browser-run.json',report);writej(a.out/'browser-log.json',log)
    print(version,gpu['renderer']);print({k:v['observation']['centerHit']['distance'] for k,v in report['captures'].items()})
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,required=True,help='New directory');ap.add_argument('--assets-root',type=Path,default=HERE.parent);ap.add_argument('--fixture',action='store_true');ap.add_argument('--gpu',choices=['default','discrete'],default='discrete');ap.add_argument('--chrome',type=Path,default=Path(os.getenv('ProgramFiles','C:/Program Files'))/'Google/Chrome/Application/chrome.exe');run(ap.parse_args())
