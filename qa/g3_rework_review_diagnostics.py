"""Narrow independent actual scoped review DOM/API diagnosis. Isolated synthetic only."""
import argparse,json,tempfile,re
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
from b1_browser import ROOT,spare_port,wb,ok
from g3_rework_browser import check_chat,guide,close_guide,fits
from g3_rework_global_browser import supplier_endpoint,real_review
from g3_rework_provider import provider
from g3_rework_fixture import historical_server,seed
from g3_rework_snapshot import freeze,same_candidate
from d1_browser_feedback import dist_fingerprint
from d1_browser_guard import guard
from g2_browser import Evidence
from d2_api_helpers import service_client
from d4_fixture import D4

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/G3").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False);root=Path(tempfile.mkdtemp(prefix="g3-rework-review-",dir=Path.home()/"AppData/Local/Temp"))
    e=Evidence(out,root,"G3-review-"+uuid4().hex);frozen=freeze();report={"status":"failed","indexSHA256":a.index_sha256,"retainedSyntheticRoot":str(root),"settings":[]}
    def safe(row):return {k:row.get(k) for k in ("mode","configured","model","endpoint","revision","nativeTools")}
    try:
        with guard(out/"thermal.jsonl"),historical_server(root,spare_port(),1) as (url,vol,clock),service_client(url) as c,provider() as (supplier,ep),sync_playwright() as pw:
            path=vol/"workspace";f=seed(c,path,clock);d=D4(c,path);browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
            try:
                e.segment("g3-review-actual");ctx,p=e.page(browser,url)
                p.on("response",lambda r: report["settings"].append(safe(r.json())) if r.request.method=="GET" and "/api/v2/guide/settings?" in r.url and r.status==200 else None)
                try:
                    p.goto(url,wait_until="networkidle");check_chat(p,e,d,f,supplier,ep)
                    p.reload(wait_until="networkidle");report['profileAfterReload']=safe(d.get('/api/v2/guide/settings'))
                    report['reviewDiagnostics']={}
                    report['actualReview']=real_review(p,e,d,f,supplier,report['reviewDiagnostics'])
                    p.set_viewport_size({'width':390,'height':844});p.reload(wait_until='networkidle')
                    assert p.evaluate('document.documentElement.scrollWidth-innerWidth')<=1
                    panel=guide(p);rect=fits(p,panel);fits(p,panel.locator('textarea').first);e.shot(p,'actual-final-390-guide');close_guide(p,panel)
                    report['mobile']={'viewport':rect,'overflow':0}
                except Exception:e.shot(p,"failed-review");raise
                finally:ctx.close()
            finally:browser.close()
        same_candidate(frozen,freeze());report["sameProductionHashes"]=True;report["status"]="passed"
    except BaseException as exc:report["failure"]=e.clean(str(exc));raise
    finally:e.save(report);(out/"g2-browser-result.json").rename(out/"g3-review-diagnostic-result.json")
if __name__=="__main__":main()

