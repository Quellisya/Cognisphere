"""Owned loopback HTTP transport for isolated E2 verification workflow.
Production checker SSRF/DNS/TLS tested separately, never weakened in production.
No actual public availability is asserted by this fixture.
"""
import argparse,json,tempfile
from contextlib import contextmanager
from pathlib import Path
from threading import Thread
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from b1_browser import ROOT,spare_port
import b1_browser
from d2_api_helpers import service_client
from d4_fixture import D4
from d34_cpu_guard import guard
from d1_browser_feedback import dist_fingerprint
from g3_rework_snapshot import freeze,same_candidate
from e2_independent_fixture import seed,exercise,snapshot,R

class OwnedPeer(BaseHTTPRequestHandler):
    def do_HEAD(self):
        code=self.server.next_status
        self.server.trace.append({"status":code,"path":self.path,"headers":dict(self.headers)})
        self.send_response(code);self.end_headers()
    def log_message(self,*a):pass

@contextmanager
def fixture_server(root, attempt, peer):
    prior=b1_browser.SERVE
    # Only the owned child process sees this substitution. True HTTP HEAD
    # answers are used; no model provider or public DNS is contacted.
    injection="""
import e2_resources, http.client, urllib.parse
def owned_e2_check(url):
    p=urllib.parse.urlsplit(url)
    if p.query or p.username or p.password or p.hostname in ('localhost','127.0.0.1','169.254.169.254'):
        return _real_e2_check(url)
    c=http.client.HTTPConnection('127.0.0.1',PORT,timeout=2)
    try:
        c.request('HEAD','/owned-e2-check')
        res=c.getresponse();status=res.status
        if 200 <= status < 300:return ('reachable',status,None)
        if status in (404,410):return ('invalid',status,'not-found')
        return ('unverified',status,'permission' if status==403 else 'network')
    finally:c.close()
_real_e2_check=e2_resources.check_public_link
e2_resources.check_public_link=owned_e2_check
""".replace("PORT",str(peer.server_port))
    b1_browser.SERVE=prior.replace("import uvicorn",injection+"\nimport uvicorn")
    try:
        with b1_browser.server(root,spare_port(),attempt) as pair:yield pair
    finally:b1_browser.SERVE=prior

def verify(d,f,r,peer):
    k=f["plots"]["cache"]["knowledgeId"]
    rid=next(x["id"] for x in r["exam"]["items"] if x["kind"]=="catalog")
    prior=snapshot(d);observations=[]
    for status,expected in [(200,"reachable"),(404,"invalid"),(403,"unverified"),(410,"invalid")]:
        peer.next_status=status
        count=len(peer.trace)
        receipt=d.post(R+"/verify",knowledgeId=k,resourceId=rid)
        assert len(peer.trace)==count+1,receipt
        read=d.post(R+"/recommend",knowledgeId=k)
        card=next(x for x in read["items"] if x["id"]==rid)
        assert card["linkCheck"]["status"]==expected and card["linkCheck"]["httpStatus"]==status,card
        assert card["linkCheck"]["checkedAt"]
        assert not any(h.lower() in ("authorization","cookie","x-session") for h in peer.trace[-1]["headers"])
        assert peer.trace[-1]["path"]=="/owned-e2-check"
        observations.append(card["linkCheck"])
    count=len(peer.trace)
    p=d.raw(R+"/verify",knowledgeId=k,resourceId=r["privateLink"]["id"])
    assert len(peer.trace)==count,"private query was transmitted"
    assert snapshot(d)==prior
    return {"observations":observations,"resourceId":rid,"peer":peer.trace,"privateVerifyStatus":p.status_code}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/E2").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False);root=Path(tempfile.mkdtemp(prefix="e2-independent-",dir=Path.home()/"AppData/Local/Temp"));candidate=freeze()
    report={"status":"failed","scope":"owned actual synthetic HTTP; public live links unverified","indexSHA256":a.index_sha256,"retainedSyntheticRoot":str(root)}
    try:
        with guard(out/"thermal.jsonl"),ThreadingHTTPServer(("127.0.0.1",0),OwnedPeer) as peer:
            peer.next_status=200;peer.trace=[];worker=Thread(target=peer.serve_forever,daemon=True);worker.start()
            try:
                with fixture_server(root,1,peer) as (url,vol),service_client(url) as c:
                    d,f=seed(c,vol/"workspace")
                    (out/"fixture-identities.json").write_text(json.dumps(f,ensure_ascii=False,indent=2),"utf8")
                    r=exercise(d,f);report["api"]=r;assert not peer.trace
                    report["checker"]=verify(d,f,r,peer)
                with fixture_server(root,2,peer) as (url,vol),service_client(url) as c:
                    d=D4(c,vol/"workspace");k=f["plots"]["cache"]["knowledgeId"]
                    read=d.post(R+"/recommend",knowledgeId=k)
                    card=next(x for x in read["items"] if x["id"]==report["checker"]["resourceId"])
                    assert card["linkCheck"]==report["checker"]["observations"][-1]
                    assert any(x.get("id")==r["privateLink"]["id"] for x in read["items"]+read.get("saved",[]))
                    report["coldRestartVerified"]=True
            finally:peer.shutdown();worker.join(5)
        same_candidate(candidate,freeze());report["status"]="passed"
    except BaseException as exc:report["failure"]=repr(exc);raise
    finally:(out/"e2-independent-api-result.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
if __name__=="__main__":main()
