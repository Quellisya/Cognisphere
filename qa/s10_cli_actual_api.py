"""Actual integrated server CLI routes with synthetic child MCP transport.

Only trusted test seam is patched in a disposable process. Every grant, scope,
route, MCP invocation, graph and C4 approval is product implementation. Real
installed discovery is a separate read-only phase; no actual CLI/key/account.
"""
import argparse,json,tempfile
from contextlib import contextmanager
from pathlib import Path
from time import monotonic,sleep
from uuid import uuid4
from b1_browser import ROOT,spare_port,server
import b1_browser
from d2_api_helpers import service_client
from d4_fixture import D4
from d34_cpu_guard import guard
from d1_browser_feedback import dist_fingerprint
from hashlib import sha256
def freeze():
    raw=(ROOT/"cli-integrated-candidate.json").read_bytes()
    assert sha256(raw).hexdigest()=="f2ef118a9b92e472caa47716acf2864c058d487685e1e49247965932b56b42b6"
    data=json.loads(raw)
    verified={}
    for group in ("productionInputs","dist"):
        for rel,expected in data[group].items():
            path=(ROOT/"frontend/dist" if group=="dist" else ROOT)/rel
            actual=sha256(path.read_bytes()).hexdigest()
            assert actual==expected,(rel,expected,actual)
            verified[rel]=actual
    return verified
def same_candidate(a,b):assert a==b
from e1_actual_api import protected

CLI="/api/v2/agent/cli"
GRANTS="/api/v2/agent/grants"
D="/api/v2/domain"
MODEL="fixture-model"
COD_TOOLS=["knowledge.query","knowledge.expand","knowledge.graph.list","proposal.preview"]
CLA_TOOLS=["universe.list","universe.draft.create","proposal.preview"]
EXPANSION={"goal":"CSAPP independent actual CLI","version":0,"expansion":{"nodes":[
 {"title":"CSAPP 独立合成候选","source":"Synthetic peer","reason":"课程范围","uncertainty":"待核验"},
 {"title":"缓存合成候选","source":"Synthetic peer","reason":"存储层级","uncertainty":"待核验"}],
 "edges":[{"sourceTitle":"CSAPP 独立合成候选","targetTitle":"缓存合成候选","kind":"包含","source":"Synthetic peer","reason":"章节","uncertainty":"待核验"}]}}

@contextmanager
def fixture_server(root,attempt):
    prior=b1_browser.SERVE
    patch=r"""
import server as _app, sys, subprocess, json, os, pathlib
from contextlib import contextmanager
from cli_runner import CodexCliRunner,ClaudeCodeCliRunner
from cli_installations import classify
host=_app.cli_host_service
host.providers={'codex':('fixture-codex.exe',None,['fixture-model']),'claude':('fixture-claude.exe',None,['fixture-model'])}
# Discovery fixture clearly scoped to test process; without the separate
# real launcher registration, selecting this alone cannot run a provider.
host.installations.list=lambda refresh=False:classify([
    dict(provider='codex',path=r'C:\SyntheticFixture\codex.exe',version='synthetic-fixture',kind='store-package',
         signature='Valid',signer='OpenAI OpCo, LLC',publisherId='2p2nqsd0c76g0')])
casefile=pathlib.Path(os.environ['COGNISPHERE_HOME'])/'owned-cli-case.json'
script=pathlib.Path.cwd()/'qa'/'s10_cli_actual_child.py'
@contextmanager
def launch(argv,cwd,env):
    # Test-only python peer, not provider CLI. No inherited account/key.
    assert not os.listdir(cwd)
    assert not any(env.get(k) for k in ('OPENAI_API_KEY','ANTHROPIC_API_KEY','DEEPSEEK_API_KEY','COGNISPHERE_HOME'))
    if os.name=='nt':env['SYSTEMROOT']=os.environ['SYSTEMROOT']
    env['S10_QA_CASE']=casefile.read_text('utf-8-sig')
    with subprocess.Popen([sys.executable,'-I',str(script),*argv[1:]],cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
        try:yield proc
        finally:
            if proc.poll() is None:proc.kill()
def make_runner(provider,session=None):
    cls=CodexCliRunner if provider=='codex' else ClaudeCodeCliRunner
    runner=cls('fixture-'+provider+'.exe',session,host.tools,launch)
    runner.capabilities=lambda:dict(provider=provider,status='probe_passed',version='synthetic-fixture',isolation=True,mcp=None,stream=None,login=True)
    return runner
host.make_runner=make_runner
"""
    b1_browser.SERVE=prior.replace("import uvicorn",patch+"\nimport uvicorn")
    try:
        with b1_browser.server(root,spare_port(),attempt) as pair:yield pair
    finally:b1_browser.SERVE=prior

def create(d):
    assert not d.path.exists()
    d.post("/api/workspace",name="S10 actual isolated synthetic CLI")
    a=d.capture("S10 real existing CSAPP","Synthetic owned local context")
    b=d.capture("S10 other scope","E3_UNAUTHORIZED_OTHER_SCOPE_RAW_MARKER")
    pc,_,_=d.domain("S10 CSAPP","temperate-coast",[a])
    po,_,_=d.domain("S10 unrelated","rocky-highland",[b])
    bodies=d.get("/api/session")["bodies"];galaxy=next(x["parent"] for x in bodies if x["id"]==pc)
    other=next(x["parent"] for x in bodies if x["id"]==po)
    galaxy_name=next(x["name"] for x in bodies if x["id"]==galaxy)
    return {"planet":pc,"galaxy":galaxy,"galaxyName":galaxy_name,"otherGalaxy":other,"notes":[a,b]}

def case(root,provider,goal,f,mode="normal",browser=False):
    args=EXPANSION
    if browser:args={**args,"goal":"CSAPP independent browser CLI"}
    if goal=="draft":
        args=dict(mode="domain",galaxyId=f["galaxy"],galaxyName=f["galaxyName"],planetName="CNN synthetic fixture",definition="卷积神经网络",
                   scope="卷积与池化",route="从卷积到池化",knowledge=[{"id":"conv","name":"卷积"},{"id":"pool","name":"池化","dependsOn":["conv"]}],
                   relations=[{"id":"edge","source":"conv","target":"pool","kind":"依赖"}])
    names=COD_TOOLS if provider=="codex" else CLA_TOOLS
    calls=[{"tool":names[0],"args":{}}]+([{"tool":"knowledge.graph.list","args":{"goal":args["goal"],"nodeLimit":1}}] if goal=="expand" else [])+[{"tool":names[1],"args":args}]
    payload={"provider":provider,"intent":"拓展CSAPP知识" if goal=="expand" else "创建CNN星球","mode":mode,"allowedTools":names,"calls":calls,
             "denyPayloadMarkers":["E3_UNAUTHORIZED_OTHER_SCOPE_RAW_MARKER"]}
    (root/"settings"/"owned-cli-case.json").write_text(json.dumps(payload,ensure_ascii=False),"utf8")

def authorize(d,f,provider,goal,**kwargs):
    return d.post(CLI+"/authorize",provider=provider,model=MODEL,goal=goal,galaxyIds=[f["galaxy"]],allowUnknownBilling=True,allowDomainPreview=True,**kwargs)

def start_args(g,provider,goal):
    return dict(requestId=str(uuid4()),grantId=g["grantId"],grantRevision=g["grantRevision"],scopeId=g["scopeId"],provider=provider,model=MODEL,
        goal=goal,intent="拓展CSAPP知识" if goal=="expand" else "创建CNN星球",allowUnknownBilling=True,shareTitles=True,timeout=20)

def wait(d,tid):
    until=monotonic()+30
    while monotonic()<until:
        state=d.post(CLI+"/"+tid+"/status")
        if state["status"] in ("completed","failed","cancelled"):return state
        sleep(.1)
    raise AssertionError("CLI did not reach terminal")

def grant_query(d,g):return d.post(GRANTS+"/"+g["grantId"]+"/query")
def revoke(d,g):
    x=grant_query(d,g);return d.post(GRANTS+"/"+g["grantId"]+"/revoke",version=x["version"])

def run_actual(d,f,root):
    ready=d.post(CLI+"/ready");assert all(r["canStart"] and not r["enabled"] and r["actualMcp"] is None for r in ready)
    profile=d.get("/api/v2/guide/settings");assert profile["mode"]=="skip" and not profile["configured"]
    baseline=protected(d)
    assert d.raw(CLI+"/authorize",provider="codex",model=MODEL,goal="expand",galaxyIds=[f["galaxy"]],allowUnknownBilling=False,allowDomainPreview=True).status_code>=400
    g=authorize(d,f,"codex","expand");assert g["scope"]["transport"]=="codex-cli" and g["grant"]["transport"]=="codex-cli"
    req=start_args(g,"codex","expand")
    # A Claude process may not consume a Codex grant.
    assert d.raw(CLI+"/start",**{**req,"provider":"claude"}).status_code>=400
    case(root,"codex","expand",f)
    tid=d.post(CLI+"/start",**req)["taskId"];assert d.raw(CLI+"/start",**req).status_code>=400
    done=wait(d,tid);assert done["status"]=="completed",done
    graph=done["receipts"][-1]["graph"];assert len(graph["nodes"])==2 and len(graph["edges"])==1
    assert protected(d)==baseline
    published=d.post(CLI+"/"+tid+"/publish",graphId=graph["id"],version=graph["version"]);assert published==graph
    selected=[graph["nodes"][-1]["id"]]
    proposal=d.post(CLI+"/"+tid+"/preview",graphId=graph["id"],version=graph["version"],selected=selected,planetId=f["planet"])
    d.post(CLI+"/"+tid+"/activate",proposalId=proposal["proposalId"],version=proposal["version"])
    revoke(d,g)
    assert d.raw(CLI+"/"+tid+"/publish",graphId=graph["id"],version=graph["version"]).status_code>=400
    assert d.raw(D+"/"+proposal["proposalId"]+"/confirm",version=proposal["version"],requestKey=str(uuid4())).status_code>=400
    assert protected(d)==baseline
    # Second provider with real structured domain proposal, preapproval only.
    h=authorize(d,f,"claude","draft");case(root,"claude","draft",f)
    t2=d.post(CLI+"/start",**start_args(h,"claude","draft"))["taskId"];done2=wait(d,t2)
    assert done2["status"]=="completed",done2
    pr=done2["receipts"][-1]["proposal"]
    d.post(CLI+"/"+t2+"/activate",proposalId=pr["proposalId"],version=pr["version"])
    receipt=d.post(D+"/"+pr["proposalId"]+"/confirm",version=pr["version"],requestKey=str(uuid4()))
    plots=d.plots(receipt["focusId"]);assert plots and all(x["status"]=="pending" and x["stage"]==0 for x in plots)
    assert d.get("/api/v2/changes/relations")==baseline["relations"]
    assert d.get("/api/v1/contributions")==baseline["contributions"]
    return {"codexGraph":graph,"codexReceipt":done,"revokedProposal":proposal,"claudeReceipt":done2,"actualApprovedPendingPlots":plots,"actualPendingReceipt":receipt,"zeroRealProviderCalls":True}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/S10-CLI").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False);root=Path(tempfile.mkdtemp(prefix="cli-independent-",dir=Path.home()/"AppData/Local/Temp"));cand=freeze()
    report={"status":"failed","indexSHA256":a.index_sha256,"retainedSyntheticRoot":str(root)}
    try:
        with guard(out/"thermal.jsonl"):
            with server(root,spare_port(),1) as (url,vol),service_client(url) as c:
                d=D4(c,vol/"workspace");f=create(d)
                (out/"fixture-identities.json").write_text(json.dumps(f,ensure_ascii=False,indent=2),"utf8")
                actual=d.post(CLI+"/ready");assert all(not r["enabled"] and not r["canStart"] for r in actual)
                discovery=d.post(CLI+"/discover",refresh=True);assert all(not x["canStart"] and x["actualMcp"] is None for x in discovery)
                report["actualReadOnlyDiscovery"]=[{k:v for k,v in row.items() if k!="path"} for row in discovery]
                for row in discovery:
                    if row["trusted"]:
                        chosen=d.post(CLI+"/select",provider=row["provider"],installationId=row["installId"]);assert chosen["selected"] and not chosen["ready"]
                assert d.raw(CLI+"/authorize",provider="codex",model=MODEL,goal="expand",galaxyIds=[f["galaxy"]],allowUnknownBilling=True,allowDomainPreview=True).status_code>=400
            with fixture_server(root,2) as (url,vol),service_client(url) as c:
                d=D4(c,vol/"workspace");report["syntheticTransport"]=run_actual(d,f,root)
        same_candidate(cand,freeze());report["status"]="passed"
    except BaseException as exc:report["failure"]=repr(exc);raise
    finally:(out/"cli-independent-api-result.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
if __name__=="__main__":main()





