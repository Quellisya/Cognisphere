"""Actual E4 project test workflow (candidate-specific runner after freeze)."""
from uuid import uuid4
import base64,json,struct,zlib
from e4_independent_fixture import PROJECTS,EVAL,Project,stable,PRIVATE_MARKER,UNRELATED,profile

CODE="def validation_split(samples): return samples[::2]"
ORIGINAL="Independent synthetic validation: disjoint train and validation sets."
DERIVATIVE="Synthetic quotation of the same code source, not independent evidence."
OTHER="Independent new experiment: confirm disjoint index sets by explicit comparison."
CONCLUSION="e4-validation-disjoint"
CONDITIONS="synthetic bounded dataset: distinct indices"

def locator(artifact,length=None):
    r=artifact["readRanges"][0]
    return dict(part=r["part"],offset=0,length=min(length or r["characters"],r["characters"]))

def artifact_by(p,title):
    matches=[a for a in p.detail()["artifacts"] if a["title"]==title]
    assert matches,(title,p.detail())
    return matches[-1]
def claim_by(p,statement):
    return next(x for x in p.detail()["claims"] if x["statement"]==statement)
def version_by(p,label):
    return next(x for x in p.detail()["versions"] if x["label"]==label)
def item_by(p,standard):
    return next(x for x in p.detail()["items"] if x["criterion"]["standard"].startswith(standard))

def add_claim(p,v,a,statement,method="original",origins=(),length=None,key=CONCLUSION,conditions=CONDITIONS):
    out=p.claim(v["id"],conclusionKey=key,conditions=conditions,statement=ORIGINAL if key==CONCLUSION else statement,artifactVersionId=a["versionId"],
      locator=locator(a,length),method=method,originClaimIds=list(origins),stance="support")
    cid=out["result"]["claimId"];return next(c for c in p.detail()["claims"] if c["claimId"]==cid)

def source_preview(p,a,action):
    return p.preview("/artifacts/"+a["versionId"]+"/withdraw-preview",withdrawn=action=="withdraw")

def source_confirm(p,a,action,pre):
    return p.mutate("/artifacts/"+a["versionId"]+"/withdraw",previewToken=pre["previewToken"],withdrawn=action=="withdraw")

def setup_project(d,f,exam=None):
    baseline=stable(d);p=Project(d)
    p.create("E4 actual isolated TensorFlow implementation")
    p.artifact(kind="code",role="evidence",title="Historical implementation source",filename="own.py",text=CODE+"\n"+PRIVATE_MARKER)
    a=artifact_by(p,"Historical implementation source")
    p.artifact(kind="text",role="background",title="Team background",text="Team artifact alone is not individual evidence.")
    team=artifact_by(p,"Team background")
    p.artifact(kind="text",role="certificate",title="Auxiliary certificate",text="Synthetic attendance certificate; does not prove understanding.")
    cert=artifact_by(p,"Auxiliary certificate")
    assert a["readStatus"]=="readable" and len(a["readRanges"])>0
    # Actual source read only returns requested code span; no adjacent private marker.
    read=d.post(p.route("/artifacts/"+a["versionId"]+"/read"),locator=locator(a,len(CODE)))
    assert read["source"]["content"]==CODE and PRIVATE_MARKER not in json.dumps(read)
    assert d.raw(p.route("/artifacts/"+a["versionId"]+"/read"),locator=dict(locator(a,len(CODE)),offset=10**8)).status_code>=400
    p.version(label="historical-v1",purpose="outcome",classification="historical",team=True,
      personalContribution="Synthetic personal code for split; independently demonstrate it.",deltaDescription="Historical baseline only.",
      artifactVersionIds=[a["versionId"],team["versionId"],cert["versionId"]])
    v1=version_by(p,"historical-v1");count=len(p.detail()["versions"])
    p.version(label="historical replay renamed",purpose="outcome",classification="historical",team=True,personalContribution=v1["personalContribution"],deltaDescription=v1["deltaDescription"],artifactVersionIds=v1["artifactVersionIds"])
    assert len(p.detail()["versions"])==count
    # Same bytes imported again do not independently count as another root.
    p.artifact(kind="code",role="evidence",title="Repeated source bytes",filename="copy.py",text=CODE+"\n"+PRIVATE_MARKER)
    copy=artifact_by(p,"Repeated source bytes")
    p.artifact(kind="text",role="evidence",title="New independent experiment",text=OTHER)
    b=artifact_by(p,"New independent experiment")
    p.artifact(kind="text",role="evidence",title="Derivative report",text=DERIVATIVE)
    dr=artifact_by(p,"Derivative report")
    from e3_independent_api import local_pdf
    pdf=local_pdf()
    p.artifact(kind="document",role="evidence",title="Local PDF report",filename="owned.pdf",mediaType="application/pdf",
      data=base64.b64encode(pdf).decode())
    doc=artifact_by(p,"Local PDF report")
    assert doc["readStatus"]=="readable" and doc["readRanges"]
    # Actual image: valid tiny PNG, no vision/read permission; no inferred text.
    def chunk(typ,body):return struct.pack(">I",len(body))+typ+body+struct.pack(">I",zlib.crc32(typ+body)&0xffffffff)
    png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(b"\x00\xff\x00\x00\xff"))+chunk(b"IEND",b"")
    p.artifact(kind="image",role="evidence",title="Image without readable proof",filename="pixel.png",mediaType="image/png",
      data=base64.b64encode(png).decode())
    image=artifact_by(p,"Image without readable proof");assert image["readStatus"]=="needs-vision" and not image["readRanges"]
    assert d.raw(p.route("/artifacts"),**p.body(),artifact=dict(kind="link",role="material",title="Rejected private token",url="https://example.invalid/private?secret=owned_fixture_only")).status_code>=400
    p.artifact(kind="link",role="material",title="Private resource pointer",url="https://example.invalid/private")
    link=artifact_by(p,"Private resource pointer");assert link["readStatus"]=="reference-only" and not link["readRanges"]
    p.artifact(kind="repository",role="background",title="Unreachable remote repository",url="https://example.invalid/repo",repositoryRevision="synthetic-v1",repositoryPath="src/train.py")
    repo=artifact_by(p,"Unreachable remote repository");assert repo["readStatus"]=="reference-only" and not repo["readRanges"]
    exam_ids=[]
    if exam:
        p.artifact(kind="exam",role="background",title="Actual synthetic exam reference",examId=exam["id"],expectedExamRevision=exam["revision"])
        exam_ids=[artifact_by(p,"Actual synthetic exam reference")["versionId"]]
    p.version(label="new-v2",purpose="outcome",classification="new",team=True,
      personalContribution="I personally added the validation split; team report is background only.",deltaDescription="Retained code; separately new disjoint validation experiment.",
      previousVersionId=v1["id"],artifactVersionIds=[a["versionId"],copy["versionId"],b["versionId"],dr["versionId"],doc["versionId"],image["versionId"],link["versionId"],team["versionId"],repo["versionId"]]+exam_ids)
    v2=version_by(p,"new-v2")
    c1=add_claim(p,v1,a,ORIGINAL,length=len(CODE))
    ccopy=add_claim(p,v2,copy,"Same original bytes duplicate",length=len(CODE))
    cd=add_claim(p,v2,dr,DERIVATIVE,"derivative",[c1["claimId"]])
    c2=add_claim(p,v2,b,OTHER)
    # Current root identities are computed from actual source, not declaration.
    assert set(c1["rootIds"])==set(ccopy["rootIds"])==set(cd["rootIds"]),p.detail()["claims"]
    assert set(c1["rootIds"]).isdisjoint(c2["rootIds"])
    other_claim=add_claim(p,v2,doc,"A PDF assertion with different conclusion","original",key="e4-other-conclusion")
    t=add_claim(p,v2,team,"Background does not prove individual",method="context",key="e4-team-only")
    assert not t["independent"]
    assert stable(d)==baseline
    return p,{"v1":v1,"v2":v2,"claimA":c1,"claimCopy":ccopy,"claimDerivative":cd,"claimB":c2,"claimUnrelated":other_claim,"claimTeam":t,
      "a":a,"copy":copy,"b":b,"team":team,"doc":doc,"image":image,"link":link,"baseline":baseline}

def create_items(d,f,p,x):
    k=f["plots"]["validation"]["knowledgeId"]
    items=[dict(knowledgeId=k,kind="understanding",criterion=dict(dimension="理解",standard="Explain disjoint train validation split"),
          classification="new",conclusionKey=CONCLUSION,conditions=CONDITIONS,
          claimIds=[x["claimA"]["claimId"],x["claimCopy"]["claimId"],x["claimDerivative"]["claimId"],x["claimB"]["claimId"]]),
      dict(knowledgeId=k,kind="practice",criterion=dict(dimension="应用",standard="Implement independent disjoint index test"),
          classification="new",conclusionKey=CONCLUSION,conditions=CONDITIONS,claimIds=[x["claimB"]["claimId"]],practiceMode="personal-work"),
      dict(candidateTitle="E4 unknown batch normalization",planetId=f["planet"],kind="understanding",
          criterion=dict(dimension="理解",standard="Explain unknown batch normalization"),
          classification="new",conclusionKey="e4-other-conclusion",conditions=CONDITIONS,claimIds=[x["claimUnrelated"]["claimId"]]),
      dict(candidateTitle="E4 unknown augmentation",planetId=f["planet"],kind="understanding",
          criterion=dict(dimension="理解",standard="Explain unknown augmentation"),
          classification="new",conclusionKey="e4-other-conclusion",conditions=CONDITIONS,claimIds=[x["claimUnrelated"]["claimId"]]),
      dict(knowledgeId=k,kind="relation",relatedKnowledgeId=f["plots"]["other"]["knowledgeId"],criterion=dict(dimension="理解",standard="Explain cross-domain comparison"),classification="new",conclusionKey=CONCLUSION,conditions=CONDITIONS,claimIds=[x["claimB"]["claimId"]])]
    pre=p.preview("/items/preview",versionId=x["v2"]["id"],items=items)
    assert len(pre["items"])==5
    p.mutate("/items/confirm",previewToken=pre["previewToken"],selectedIds=[i["selectionId"] for i in pre["items"]])
    results={i["criterion"]["standard"]:item_by(p,i["criterion"]["standard"]) for i in items}
    assert all(i["verification"]["status"]=="pending" for i in results.values())
    assert not results["Explain unknown augmentation"].get("knowledgeId")
    assert results["Explain disjoint train validation split"]["knowledgeId"]==k
    # Actual known candidate item plan replay cannot duplicate tasks or roots.
    duplicate=p.preview("/items/preview",versionId=x["v2"]["id"],items=items)
    assert all(i["action"]=="reuse" for i in duplicate["items"])
    return results
def attach_candidate(d,f,p,results):
    name="Explain unknown batch normalization";item=results[name]
    assert not item.get("knowledgeId")
    original=d.get("/api/v2/surface",planetId=f["planet"])["plots"]
    bodies=d.get("/api/session")["bodies"];names={b["id"]:b["name"] for b in bodies}
    proposal=d.post("/api/v2/domain/preview",mode="domain",planetId=f["planet"],planetName=names[f["planet"]],galaxyId=f["galaxy"],galaxyName=names[f["galaxy"]],
      knowledge=[dict(id="known",name="E4 unknown batch normalization"),dict(id="omitted",name="E4 unknown augmentation")],
      selected=["planet","known"])
    assert not proposal["blocking"],proposal
    assert d.get("/api/v2/surface",planetId=f["planet"])["plots"]==original
    receipt=d.post("/api/v2/domain/"+proposal["proposalId"]+"/confirm",version=proposal["version"],requestKey=str(uuid4()))
    assert len(receipt["createdKnowledge"])==1
    plots=d.get("/api/v2/surface",planetId=f["planet"])["plots"]
    target=next(z for z in plots if z["name"]=="E4 unknown batch normalization")
    assert target["stage"]==0 and target["status"]=="pending" and not any(z["name"]=="E4 unknown augmentation" for z in plots)
    # Binding must be an actual C4-created exact selected active title.
    wrong=d.raw(p.route("/items/"+(item.get("itemId") or item["id"])+"/attach-preview"),revision=p.detail()["revision"],knowledgeId=f["plots"]["other"]["knowledgeId"],expectedProfileInstanceId=profile(d))
    assert wrong.status_code>=400
    pre=p.preview("/items/"+(item.get("itemId") or item["id"])+"/attach-preview",knowledgeId=target["knowledgeId"])
    p.mutate("/items/"+(item.get("itemId") or item["id"])+"/attach-confirm",previewToken=pre["previewToken"])
    attached=item_by(p,name)
    assert attached["knowledgeId"]==target["knowledgeId"] and attached["verification"]["status"]=="pending"
    assert not item_by(p,"Explain unknown augmentation").get("knowledgeId")
    return {"C4receipt":receipt,"target":target,"attached":attached}

def native_verify(d,f,p,item,scope,grant,peer,selected=(CODE,OTHER)):
    from e4_independent_fixture import auth
    from e4_independent_provider import Expected,task_result
    tid=item["taskId"];url=EVAL+tid
    state=d.get(url)["state"];n=len(peer.trace)
    assert d.raw(url+"/turn",revision=state["revision"],action="ask",requestKey=str(uuid4()),includeArtifact=True).status_code>=400
    assert len(peer.trace)==n
    # The actual task's selected source spans may be included only if explicitly
    # authorized. Unrelated raw markers are rejected by the owned peer.
    peer.queue.append(Expected("question",lambda b:task_result(b,question="Explain the independent data-set disjointness claim."),contains=selected))
    q=d.post(url+"/turn",**auth(d,scope,grant),revision=state["revision"],action="ask",requestKey=str(uuid4()),includeArtifact=True)
    peer.queue.append(Expected("grade",lambda b:task_result(b,score=4),contains=("E4 owned independent answer",*selected)))
    req=dict(**auth(d,scope,grant),revision=q["state"]["revision"],action="answer",answer="E4 owned independent answer",mode="独立",requestKey=str(uuid4()),includeArtifact=True)
    passed=d.post(url+"/turn",**req);assert passed["state"]["history"][-1]["passed"]
    before=d.get("/api/v1/contributions")
    assert d.post(url+"/turn",**req)["replayed"] and d.get("/api/v1/contributions")==before
    result=item_by(p,item["criterion"]["standard"])
    assert result["verification"]["status"]=="verified",result
    return {"actual":passed,"item":result}

def revoke_restore(d,p,x,standard):
    # Withdraw real A and duplicate physical source; derivative loses its
    # original support. Independent B retains the same conclusion's evidence.
    before=item_by(p,standard);ledger=d.get("/api/v1/contributions")
    snapshots=[]
    for a in (x["a"],x["copy"]):
        stable_before=p.detail();pre=source_preview(p,a,"withdraw");assert p.detail()==stable_before
        source_confirm(p,a,"withdraw",pre)
        stale=d.raw(p.route("/artifacts/"+a["versionId"]+"/withdraw"),**p.body(),previewToken=pre["previewToken"],withdrawn=True);assert stale.status_code>=400
        snapshots.append(item_by(p,standard))
    partial=snapshots[-1];assert partial["verification"]["status"]=="verified",partial
    assert set(partial["verification"]["currentEvidenceRoots"])==set(x["claimB"]["rootIds"])
    pre=source_preview(p,x["b"],"withdraw")
    source_confirm(p,x["b"],"withdraw",pre)
    last=item_by(p,standard)
    assert last["verification"]["status"]=="needs-evidence" and not last["verification"]["currentEvidenceRoots"]
    pre=source_preview(p,x["b"],"restore")
    source_confirm(p,x["b"],"restore",pre)
    restored=item_by(p,standard)
    assert restored["verification"]["historyCount"]==before["verification"]["historyCount"]
    assert set(restored["verification"]["currentEvidenceRoots"])==set(x["claimB"]["rootIds"])
    assert d.get("/api/v1/contributions")==ledger
    return {"before":before,"partial":partial,"last":last,"restored":restored,"noDuplicateCredit":True}
def cli_verify(d,f,p,item):
    url=EVAL+item["taskId"];now=d.get(url);assert now["provider"]["mode"]=="skip"
    cli={"provider":"codex","model":"fixture-model","galaxyIds":[f["galaxy"]],"allowPaid":True,"allowSubscriptionQuota":True}
    req=dict(revision=now["state"]["revision"],action="ask",requestKey=str(uuid4()),expectedProfileInstanceId=profile(d),cli=cli,includeArtifact=True)
    bad=d.raw(url+"/turn",**{**req,"cli":{**cli,"galaxyIds":[f["otherGalaxy"]]}});assert bad.status_code>=400
    q=d.post(url+"/turn",**req)
    assert q["usage"]["provider"]["mode"]=="cli" and q["usage"]["feeCents"] is None
    answer=dict(revision=q["state"]["revision"],action="answer",requestKey=str(uuid4()),answer="E4 independently demonstrate personal code",mode="独立",expectedProfileInstanceId=profile(d),cli=cli,includeArtifact=True)
    result=d.post(url+"/turn",**answer);ledger=d.get("/api/v1/contributions");assert d.post(url+"/turn",**answer)["replayed"] and d.get("/api/v1/contributions")==ledger
    assert result["state"]["history"][-1]["passed"]
    actual=item_by(p,item["criterion"]["standard"])
    assert actual["verification"]["status"]=="verified"
    return {"grade":result,"item":actual}



import argparse,tempfile

from contextlib import contextmanager
from pathlib import Path
from hashlib import sha256
from b1_browser import ROOT,spare_port,server
import b1_browser
from d2_api_helpers import service_client
from d2_fixture import ok
from d34_cpu_guard import guard
from d1_browser_feedback import dist_fingerprint
from d4_fixture import D4
from e4_independent_fixture import seed,connect,auth
from e4_independent_provider import owned_peer,Expected,exam_result

def freeze(manifest_sha):
    raw=(ROOT/"docs/v2r/evidence/E4/r01-candidate.json").read_bytes()
    assert sha256(raw).hexdigest()==manifest_sha
    manifest=json.loads(raw);verified={}
    for group in ("productionInputs","dist"):
        for rel,digest in manifest[group].items():
            p=(ROOT/"frontend/dist" if group=="dist" else ROOT)/rel
            actual=sha256(p.read_bytes()).hexdigest()
            assert actual==digest,(rel,actual,digest)
            verified[group+"/"+rel]=actual
    return verified

@contextmanager
def cli_server(root,attempt):
    prior=b1_browser.SERVE
    patch=r"""
import server as _app, pathlib, os, subprocess, sys
from contextlib import contextmanager
from cli_runner import CodexCliRunner
_app.cli_eval_adapter.transport.providers={'codex':('fixture',None,['fixture-model'])}
def prepare(provider,model):
    assert provider=='codex' and model=='fixture-model'
    @contextmanager
    def launch(argv,cwd,env):
        assert not os.listdir(cwd)
        assert not any(env.get(k) for k in ('OPENAI_API_KEY','ANTHROPIC_API_KEY','DEEPSEEK_API_KEY','COGNISPHERE_HOME'))
        if os.name=='nt':env['SYSTEMROOT']=os.environ['SYSTEMROOT']
        env['EVAL_FIXTURE_MODE']='valid'
        child=pathlib.Path.cwd()/'qa'/'e4_independent_cli_child.py'
        with subprocess.Popen([sys.executable,'-I',str(child),*argv[1:]],cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
            try:yield proc
            finally:
                if proc.poll() is None:proc.kill()
    return CodexCliRunner('fixture',isolation=launch),'E4-owned-fixture-version'
_app.cli_eval_adapter.transport.prepare=prepare
"""
    b1_browser.SERVE=prior.replace("import uvicorn",patch+"\nimport uvicorn")
    try:
        with b1_browser.server(root,spare_port(),attempt) as pair:yield pair
    finally:b1_browser.SERVE=prior

def actual_exam(d,f,scope,grant,peer):
    # Actual E3 exam context as background, not a second grade or proof.
    route="/api/v2/exams"
    peer.queue.append(Expected("paper",lambda b:exam_result(b,paper={"questions":["E4 synthetic practice question A. yes B. no C. maybe D. unknown","E4 synthetic second question A. yes B. no C. maybe D. unknown"],
      "keys":["A","A"],"modules":["synthetic","synthetic"],"objectives":[]})))
    paper=d.post(route+"/generate",**auth(d,scope,grant),requestKey=str(uuid4()),mode="模拟卷",scope="E4 context exam",
      kind="单选",difficulty="中等",minutes=20,points=5,count=2,materials=[],goal="")
    e=d.post(route+"/"+paper["id"]+"/start",expectedProfileInstanceId=profile(d))
    complete=ok(d.c.put(route+"/"+e["id"],json={**d.q,"revision":e["revision"],"requestKey":str(uuid4()),"expectedProfileInstanceId":profile(d),
      "answers":["A","B"],"marked":[False,False],"submit":True}))
    assert sum(g["score"] for g in complete["grades"])==5
    return complete

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--manifest-sha256",required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/E4").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False);root=Path(tempfile.mkdtemp(prefix="e4-independent-",dir=Path.home()/"AppData/Local/Temp"));cand=freeze(a.manifest_sha256)
    report={"status":"failed","indexSHA256":a.index_sha256,"manifestSHA256":a.manifest_sha256,"retainedSyntheticRoot":str(root),
      "scope":"actual product with owned native HTTP and owned CLI child; no user model/account/network"}
    try:
        with guard(out/"thermal.jsonl"),owned_peer() as (peer,endpoint):
            with server(root,spare_port(),1) as (url,vol),service_client(url) as c:
                d,f=seed(c,vol/"workspace");scope,grant=connect(d,peer,endpoint,f["galaxy"])
                exam=actual_exam(d,f,scope,grant,peer)
                p,x=setup_project(d,f,exam);report["projectId"]=p.id;report["projectInitial"]=p.detail();report["examContext"]=exam
                initialLedger=d.get("/api/v1/contributions");results=create_items(d,f,p,x);report["initialItems"]=results;assert d.get("/api/v1/contributions")==initialLedger
                (out/"fixture-identities.json").write_text(json.dumps(f,ensure_ascii=False,indent=2),"utf8")
                historicalSpec=dict(knowledgeId=f["plots"]["preprocessing"]["knowledgeId"],kind="understanding",criterion=dict(dimension="理解",standard="Explain historical implementation scope"),classification="historical",conclusionKey=CONCLUSION,conditions=CONDITIONS,claimIds=[x["claimA"]["claimId"]])
                pre=p.preview("/items/preview",versionId=x["v1"]["id"],items=[historicalSpec]);p.mutate("/items/confirm",previewToken=pre["previewToken"],selectedIds=[pre["items"][0]["selectionId"]])
                historicalItem=item_by(p,"Explain historical implementation scope");ledger=d.get("/api/v1/contributions")
                report["historicalProof"]=native_verify(d,f,p,historicalItem,scope,grant,peer,selected=(CODE,));assert d.get("/api/v1/contributions")==ledger
                relation=results["Explain cross-domain comparison"];relationURL=EVAL+relation["taskId"];state=d.get(relationURL)["state"];calls=len(peer.trace)
                assert d.raw(relationURL+"/turn",**auth(d,scope,grant),revision=state["revision"],action="ask",requestKey=str(uuid4()),includeArtifact=True).status_code>=400 and len(peer.trace)==calls
                assert not relation["verification"]["formalEligible"] and d.get("/api/v2/changes/relations")==x["baseline"]["formal"]["relations"]
                report["crossDomainDenied"]=True
                item=results["Explain disjoint train validation split"]
                report["nativeProof"]=native_verify(d,f,p,item,scope,grant,peer)
                report["partialEvidence"]=revoke_restore(d,p,x,item["criterion"]["standard"])
                report["selectiveAttach"]=attach_candidate(d,f,p,results)
                # Revocation/restoration must not credit evidence anew; independent
                # evaluation receipt remains historical and physical C4 plot pending.
                report["beforeColdRestart"]=p.detail()
                assert not peer.errors and not peer.queue,peer.errors
                report["actualNativeCalls"]=peer.trace
                ok(d.c.put("/api/v2/guide/settings",json={**d.q,"mode":"skip"}))
            with cli_server(root,2) as (url,vol),service_client(url) as c:
                d=D4(c,vol/"workspace");p=Project(d);p.id=report["projectId"]
                assert p.detail()==report["beforeColdRestart"]
                assert d.get("/api/v2/guide/settings")["mode"]=="skip"
                item=item_by(p,"Implement independent disjoint index test")
                report["cliProof"]=cli_verify(d,f,p,item)
                report["finalProject"]=p.detail();report["coldRestart"]=True
        assert cand==freeze(a.manifest_sha256);report["sameProductionHashes"]=True;report["status"]="passed"
    except BaseException as exc:report["failure"]=repr(exc);raise
    finally:(out/"e4-independent-api-result.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
if __name__=="__main__":main()









