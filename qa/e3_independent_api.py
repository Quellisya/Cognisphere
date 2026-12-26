"""E3 API candidate acceptance (run only after exact frozen manifest).
Real isolated backend, actual native HTTP peer, no paid or user data.
"""
from pathlib import Path
from uuid import uuid4
import base64,io
from d2_fixture import ok
from e3_independent_fixture import EXAMS,EVAL,GRANTS,auth,snapshot,profile,connect,seed
from e3_independent_provider import Expected,task_result,exam_result

def key():return str(uuid4())
def raw_put(d,route,**body):return d.c.put(route,json={**d.q,**body})
def exam_read(d,eid):return d.get(EXAMS+"/"+eid)
def unwrap_exam(x):return x.get("exam",x)
def rev(x):return unwrap_exam(x)["revision"]

def paper(d,f,scope,grant,peer,*,objective,points=None,minutes=30):
    n=50 if objective else 3
    fields={"mode":"模拟卷","scope":"E3 synthetic CSAPP","kind":"单选" if objective else "简答",
      "difficulty":"中等","minutes":minutes,"points":points or (2 if objective else 10),"count":n,"materials":[],"goal":f["examGoal"]["id"]}
    data={"questions":[f"E3 synthetic question {i+1}: choose A-D. A. alpha B. beta C. gamma D. delta" for i in range(n)],
          "keys":["A"]*n,"modules":["E3 cache"]*n,"objectives":[]} if objective else {
          "questions":["E3 derivation: state the cache mapping formula.","E3 implementation: write pseudocode for indexing.","E3 independent evidence: explain observed cache behavior."],
          "keys":[],"modules":["E3 math","E3 code","E3 evidence"],"objectives":[]}
    request=key();args={**fields,**auth(d,scope,grant),"requestKey":request}
    before=len(peer.trace)
    # Unauthorized request never reaches provider.
    bad=d.raw(EXAMS+"/generate",**fields,requestKey=key())
    assert bad.status_code>=400 and len(peer.trace)==before
    assert d.raw(EXAMS+"/generate",**{**args,"expectedProfileInstanceId":"wrong-profile","requestKey":key()}).status_code>=400 and len(peer.trace)==before
    peer.queue.append(Expected("paper",lambda b:exam_result(b,paper=data),contains=("E3 synthetic CSAPP",)))
    reply=d.post(EXAMS+"/generate",**args);assert len(peer.trace)==before+1,peer.errors
    p=reply.get("paper",reply);assert len(p["questions"])==n and not p.get("keys")
    replay=d.post(EXAMS+"/generate",**args);assert len(peer.trace)==before+1
    assert (replay.get("paper",replay))["id"]==p["id"]
    first=unwrap_exam(d.post(EXAMS+"/"+p["id"]+"/start",expectedProfileInstanceId=profile(d)))
    assert first["id"]==p["id"] and not first["submitted"] and not first.get("grades")
    return first

def submit_objective(d,e):
    eid=e["id"];url=EXAMS+"/"+eid
    payload={"answers":["A"]*39+["B"]*11,"marked":[False]*50,"submit":True,"revision":e["revision"],"requestKey":key(),"expectedProfileInstanceId":profile(d)}
    final=unwrap_exam(ok(raw_put(d,url,**payload)));assert final["submitted"]
    assert sum(x["score"] for x in final["grades"])==78 and final["paper"]["total"]==100
    again=unwrap_exam(ok(raw_put(d,url,**payload)));assert again==final
    # Different answers on a second stale tab cannot rewrite final.
    second=raw_put(d,url,**{**payload,"requestKey":key(),"answers":["A"]*50})
    assert second.status_code>=400 or unwrap_exam(ok(second))==final
    assert unwrap_exam(exam_read(d,eid))==final
    return final

def local_pdf():
    # Tiny genuine PDF (not a mislabeled plain string); no third-party renderer.
    stream=b"BT /F1 12 Tf 40 700 Td (E3 synthetic PDF answer: cache index test.) Tj ET"
    objs=[b"<< /Type /Catalog /Pages 2 0 R >>",b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
      b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
      b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",b"<< /Length "+str(len(stream)).encode()+b" >>\nstream\n"+stream+b"\nendstream"]
    result=bytearray(b"%PDF-1.4\n");offsets=[0]
    for i,o in enumerate(objs,1):
        offsets.append(len(result));result.extend(str(i).encode()+b" 0 obj\n"+o+b"\nendobj\n")
    xref=len(result);result.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for pos in offsets[1:]:result.extend(f"{pos:010d} 00000 n \n".encode())
    result.extend(b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n"+str(xref).encode()+b"\n%%EOF\n")
    return bytes(result)

def save_subjective(d,e):
    url=EXAMS+"/"+e["id"]
    payload={"answers":["s=(addr >> b) & mask\nx^2","def cache_index(addr):\n    return addr & 31",""],"marked":[True,False,True],
      "submit":False,"revision":e["revision"],"requestKey":key(),"expectedProfileInstanceId":profile(d)}
    draft=unwrap_exam(ok(raw_put(d,url,**payload)));assert draft["answers"]==payload["answers"] and draft["marked"]==payload["marked"]
    # Real PDF accepted only by product's explicit route. Evidence/readability is separate from grade.
    encoded=base64.b64encode(local_pdf()).decode()
    pdf=d.post(url+"/pdf",revision=draft["revision"],index=2,filename="e3-owned.pdf",data=encoded,expectedProfileInstanceId=profile(d));assert pdf["pdfAnswers"][0]["status"]=="extracted"
    latest=unwrap_exam(exam_read(d,e["id"]))
    assert latest["revision"]>=draft["revision"] and not latest["submitted"] and not latest.get("grades")
    return latest, pdf

def task_turn(d,f,scope,grant,peer):
    tid=f["freshTask"]["id"];url=EVAL+tid
    first=d.get(url);state=first["state"]
    n=len(peer.trace)
    assert d.raw(url+"/turn",revision=state["revision"],action="ask",requestKey=key()).status_code>=400
    assert len(peer.trace)==n
    assert d.raw(url+"/turn",**auth(d,scope,grant),revision=state["revision"],action="ask",requestKey=key(),cli={"provider":"codex","model":"fixture-model","galaxyIds":[f["galaxy"]],"allowPaid":True,"allowSubscriptionQuota":True}).status_code>=400
    peer.queue.append(Expected("question",lambda b:task_result(b,question="E3 synthetic independently explain the actual technique.")))
    request={**auth(d,scope,grant),"revision":state["revision"],"action":"ask","requestKey":key()}
    ask=d.post(url+"/turn",**request);assert len(peer.trace)==n+1
    # Exact repeat may replay old receipt with current state; it must never call again.
    replay=d.post(url+"/turn",**request);assert len(peer.trace)==n+1
    assert d.raw(url+"/turn",**{**request,"requestKey":key()}).status_code>=400
    state=d.get(url)["state"]
    peer.queue.append(Expected("grade",lambda b:task_result(b,score=4),contains=("E3 independent answer marker",)))
    ans=d.post(url+"/turn",**auth(d,scope,grant),revision=state["revision"],action="answer",answer="E3 independent answer marker",mode="独立",requestKey=key())
    assert len(peer.trace)==n+2
    now=d.get(url)["state"];assert now["history"][-1]["passed"]
    assert d.c.post("/api/v1/tasks/"+tid+"/verification",params=d.q,json={"endpoint":"http://127.0.0.1:1","model":"forbidden-legacy",
      "revision":now["revision"],"action":"ask","mode":"独立"}).status_code>=400
    return {"ask":ask,"replayed":replay,"answer":ans,"state":now}

def grades_from(body,score):
    return [{"index":x["index"],"evidenceDigest":x["evidenceDigest"],"score":score if x.get("answer") or x.get("pdfText") else 0,
      "basis":"Synthetic actual submitted source","cause":"Synthetic missing detail","advice":"Retest independently","confidence":"high","sufficient":True,"criticalError":False}
      for x in body["sources"]]

def finish_native(d,f,scope,grant,peer,subject):
    from e1_actual_api import mutate,G,P
    url=EXAMS+"/"+subject["id"]
    finished=unwrap_exam(ok(raw_put(d,url,expectedProfileInstanceId=profile(d),revision=subject["revision"],requestKey=key(),
      answers=subject["answers"],marked=subject["marked"],submit=True)))
    assert finished["submitted"] and "grades" not in finished
    n=len(peer.trace)
    assert d.raw(url+"/assess",revision=finished["revision"],requestKey=key()).status_code>=400 and len(peer.trace)==n
    # Authenticated actual malformed provider result must not grade.
    peer.queue.append(Expected("grade",lambda b:exam_result(b,grades=lambda x:grades_from(x,100))))
    invalid=d.raw(url+"/assess",revision=finished["revision"],**auth(d,scope,grant),requestKey=key())
    assert invalid.status_code>=400 and "grades" not in exam_read(d,subject["id"])
    peer.queue.append(Expected("grade",lambda b:exam_result(b,grades=lambda x:grades_from(x,8)),contains=("E3 synthetic PDF answer",)))
    request={**auth(d,scope,grant),"revision":finished["revision"],"requestKey":key()}
    result=d.post(url+"/assess",**request);assert [x["score"] for x in result["grades"]]==[8,8,8]
    count=len(peer.trace)
    assert d.post(url+"/assess",**request)==result and len(peer.trace)==count
    peer.queue.append(Expected("appeal",lambda b:exam_result(b,grades=lambda x:grades_from(x,6)),contains=("E3 concrete appeal",)))
    pre=d.post(url+"/appeal/preview",**auth(d,scope,grant),revision=result["revision"],index=0,objection="E3 concrete appeal",requestKey=key())
    assert pre["proposed"]["score"]==6 and exam_read(d,subject["id"])["grades"][0]["score"]==8
    corrected=d.post(url+"/appeal/confirm",expectedProfileInstanceId=profile(d),previewId=pre["previewId"],revision=result["revision"])
    assert [v["score"] for v in corrected["gradeVersions"][0]]==[8,6] and [x["score"] for x in corrected["grades"]]==[6,8,8]
    plan=d.get(P);goals=d.get(G)
    diagnosed=d.post(url+"/diagnosis",expectedProfileInstanceId=profile(d),revision=corrected["revision"],causes=["遗漏推导","遗漏计算","证据不完整"],confirm=True)
    assert "diagnosisAction" in diagnosed and d.get(P)==plan and d.get(G)==goals
    # Managed old writer cannot override the exam.
    assert d.c.put("/api/v1/exams/"+subject["id"],params=d.q,json={"answers":["overwritten"]*3,"marked":[False]*3,"submit":True,"revision":diagnosed["revision"]}).status_code>=400
    return {"final":diagnosed,"appeal":pre,"invalidStatus":invalid.status_code}

def cli_config(d,f):
    return dict(provider="codex",model="fixture-model",galaxyIds=[f["galaxy"]],allowPaid=True,allowSubscriptionQuota=True)

def cli_auth_exam(d,f,exam,phase,index=None,objection=""):
    data=dict(**cli_config(d,f),expectedProfileInstanceId=profile(d),phase=phase,examId=exam["id"],revision=exam["revision"],
      index=index,objection=objection,requestKey=key(),noteIds=[],maxInputChars=50000,maxOutputTokens=2000,ttlSeconds=100)
    out=d.post(EXAMS+"/cli/authorize",**data);assert out["feeUnknown"]
    return {k:out[k] for k in ("scopeId","grantId","grantVersion","requestKey")}|{"expectedProfileInstanceId":profile(d),"revision":exam["revision"],"index":index}

def finish_cli_exam(d,f,exam):
    url=EXAMS+"/"+exam["id"]
    submitted=unwrap_exam(ok(raw_put(d,url,expectedProfileInstanceId=profile(d),revision=exam["revision"],requestKey=key(),
       answers=["E3 independent typed solution one","E3 independent typed solution two","E3 independent typed solution three"],marked=[False]*3,submit=True)))
    req=cli_auth_exam(d,f,submitted,"grade")
    result=d.post(url+"/assess",**req);assert [x["score"] for x in result["grades"]]==[11,11,11]
    assert d.post(url+"/assess",**req)==result
    req=cli_auth_exam(d,f,result,"appeal",0,"E3 independently reconsider rubric")
    pre=d.post(url+"/appeal/preview",**req,objection="E3 independently reconsider rubric")
    assert pre["proposed"]["score"]==7
    corrected=d.post(url+"/appeal/confirm",expectedProfileInstanceId=profile(d),revision=result["revision"],previewId=pre["previewId"])
    assert [v["score"] for v in corrected["gradeVersions"][0]]==[11,7] and [g["score"] for g in corrected["grades"]]==[7,11,11]
    return {"graded":result,"appeal":pre,"corrected":corrected}

def cli_task(d,f):
    tid=f["freshTask"]["id"];url=EVAL+tid
    now=d.get(url);assert now["provider"]["mode"]=="skip"
    state=now["state"];request=dict(revision=state["revision"],requestKey=key(),action="ask",expectedProfileInstanceId=profile(d),cli=cli_config(d,f))
    bad=d.raw(url+"/turn",**{**request,"cli":{**request["cli"],"allowPaid":False}});assert bad.status_code>=400
    q=d.post(url+"/turn",**request);assert q["usage"]["provider"]["mode"]=="cli" and q["usage"]["feeCents"] is None
    assert d.post(url+"/turn",**request)["replayed"]
    answer=dict(revision=q["state"]["revision"],requestKey=key(),action="answer",answer="Synthetic second independent application result",mode="独立",expectedProfileInstanceId=profile(d),cli=cli_config(d,f))
    g=d.post(url+"/turn",**answer);assert g["state"]["history"][-1]["passed"]
    led=d.get("/api/v1/contributions")
    assert d.post(url+"/turn",**answer)["receiptId"]==g["receiptId"] and d.get("/api/v1/contributions")==led
    from e1_actual_api import mutate,G
    goal=next(x for x in d.get(G)["goals"] if x["id"]==f["personalGoal"]["id"])
    historical=mutate(d,"record-completion",goal)
    prior_history=g["state"]["history"];target=len(prior_history)-1
    appeal=dict(revision=g["state"]["revision"],requestKey=key(),action="appeal",target=target,answer="Synthetic concrete contradictory evidence",objection="E3 actual independent correction",expectedProfileInstanceId=profile(d),cli=cli_config(d,f))
    corrected=d.post(url+"/turn",**appeal)
    assert corrected["usage"]["provider"]["mode"]=="cli" and len(corrected["state"]["history"])>=len(prior_history)
    current=next(x for x in d.get(G)["goals"] if x["id"]==goal["id"])
    assert current["state"]=="completed" and current["currentStatus"]=="needs-evidence"
    assert any(x["operation"]=="record-completion" for x in current["history"])
    return {"question":q,"grade":g,"history":historical,"corrected":corrected,"current":current}
import argparse,json,tempfile
from contextlib import contextmanager
from b1_browser import ROOT,spare_port,server
import b1_browser
from d2_api_helpers import service_client
from d34_cpu_guard import guard
from d1_browser_feedback import dist_fingerprint
from hashlib import sha256
def freeze():
    raw=(ROOT/"docs/v2r/evidence/E3/r01-candidate.json").read_bytes()
    assert sha256(raw).hexdigest()=="73dbe262ad9cabd0ed089881c4cfbe40be3d09ab642c37192ff27115e54631cc"
    manifest=json.loads(raw);verified={}
    for group in ("productionInputs","dist"):
        for rel,digest in manifest[group].items():
            path=(ROOT/"frontend/dist" if group=="dist" else ROOT)/rel
            actual=sha256(path.read_bytes()).hexdigest()
            assert actual==digest,(rel,actual,digest)
            verified[rel]=actual
    return verified
def same_candidate(a,b):assert a==b
from d4_fixture import D4
from e3_independent_provider import owned_peer
from e1_actual_api import G,P,mutate,protected

@contextmanager
def structured_cli_server(root,attempt):
    prior=b1_browser.SERVE
    patch=r"""
import server as _app, pathlib, os, json, sys, subprocess
from contextlib import contextmanager
from cli_runner import CodexCliRunner
fixtures={'codex':('fixture',None,['fixture-model'])}
_app.cli_eval_adapter.transport.providers=dict(fixtures)
_app.structured_cli.providers=dict(fixtures)
def prepare(which):
    def run(provider,model):
        assert provider=='codex' and model=='fixture-model'
        @contextmanager
        def launch(argv,cwd,env):
            assert not os.listdir(cwd)
            assert not any(env.get(k) for k in ('OPENAI_API_KEY','ANTHROPIC_API_KEY','DEEPSEEK_API_KEY','COGNISPHERE_HOME'))
            if os.name=='nt':env['SYSTEMROOT']=os.environ['SYSTEMROOT']
            if which=='task':
                child=pathlib.Path.cwd()/'qa'/'e3_independent_cli_child.py';env['EVAL_FIXTURE_MODE']='valid'
            else:
                child=pathlib.Path.cwd()/'qa'/'e3_exam_cli_child.py';env['EXAM_FIXTURE_MODE']='valid'
            with subprocess.Popen([sys.executable,'-I',str(child),*argv[1:]],cwd=cwd,env=env,
                                  stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
                try:yield proc
                finally:
                    if proc.poll() is None:proc.kill()
        return CodexCliRunner('fixture',isolation=launch),'owned-fixture-version'
    return run
_app.cli_eval_adapter.transport.prepare=prepare('task')
_app.structured_cli.prepare=prepare('exam')
"""
    b1_browser.SERVE=prior.replace("import uvicorn",patch+"\nimport uvicorn")
    try:
        with b1_browser.server(root,spare_port(),attempt) as pair:yield pair
    finally:b1_browser.SERVE=prior

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/E3").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False);root=Path(tempfile.mkdtemp(prefix="e3-independent-",dir=Path.home()/"AppData/Local/Temp"));cand=freeze()
    report={"status":"failed","indexSHA256":a.index_sha256,"retainedSyntheticRoot":str(root),"scope":"owned native HTTP and owned CLI child only; no paid or actual user provider"}
    try:
        with guard(out/"thermal.jsonl"),owned_peer() as (peer,endpoint):
            with server(root,spare_port(),1) as (url,vol),service_client(url) as c:
                d,f=seed(c,vol/"workspace");(out/"fixture-identities.json").write_text(json.dumps(f,ensure_ascii=False,indent=2),"utf8")
                opts=d.get(EXAMS+"/options");assert all(not p["canStart"] for p in opts["cliProviders"])
                scope,grant=connect(d,peer,endpoint,f["galaxy"])
                before=protected(d)
                expiry=paper(d,f,scope,grant,peer,objective=True,minutes=1)
                expiry=ok(raw_put(d,EXAMS+"/"+expiry["id"],revision=expiry["revision"],requestKey=key(),answers=["A"]*39+["B"]*11,marked=[True]+[False]*49,submit=False,expectedProfileInstanceId=profile(d)))
                report["expiryDraft"]=expiry
                objective=submit_objective(d,paper(d,f,scope,grant,peer,objective=True))
                # Explicit E1 bind makes 78/100 a failed 80-point simulation only.
                exam=f["examGoal"];cid=exam["conditions"][0]["id"]
                exam=mutate(d,"bind-exam",exam,conditionId=cid,examId=objective["id"])
                assert exam["assessment"]["metrics"]["mock"][0]["score"]==78 and exam["currentStatus"]=="not-met" and not exam["assessment"]["metrics"]["official"]
                formal=f["formalGoal"];cid=formal["conditions"][0]["id"]
                formal=mutate(d,"record-official",formal,conditionId=cid,result={"score":85,"maxScore":100},source="Synthetic school assessment evidence",proofText="Synthetic declared proof, not user's score",attested=True)
                assert formal["assessment"]["metrics"]["official"][0]["score"]==85 and not formal["assessment"]["metrics"]["mock"]
                subject,pdf=save_subjective(d,paper(d,f,scope,grant,peer,objective=False))
                cli_exam=paper(d,f,scope,grant,peer,objective=False,points=15)
                assert protected(d)==before
                report["objective"]=objective;report["separateMetrics"]={"mock":exam,"formal":formal};report["pdf"]=pdf
                report["nativeTask"]=task_turn(d,f,scope,grant,peer)
                report["nativeCalls"]=peer.trace
                # preserve valid actual draft over an isolated server process restart
                assert peer.errors==[],peer.errors
            with server(root,spare_port(),2) as (url,vol),service_client(url) as c:
                d=D4(c,vol/"workspace")
                actual=exam_read(d,subject["id"])
                assert actual["answers"]==subject["answers"] and actual["marked"]==subject["marked"] and actual["pdfAnswers"]==subject["pdfAnswers"] and actual["deadline"]==subject["deadline"]
                # stale scope/grant does not survive server restart; no call.
                count=len(peer.trace)
                assert d.raw(EXAMS+"/"+subject["id"]+"/assess",scopeId=scope["id"],grantId=grant["id"],grantVersion=grant["version"],revision=subject["revision"],requestKey=key()).status_code>=400
                assert len(peer.trace)==count
                scope,grant=connect(d,peer,endpoint,f["galaxy"])
                report["nativeExam"]=finish_native(d,f,scope,grant,peer,actual)
                report["coldResume"]=True
                ok(d.c.put("/api/v2/guide/settings",json={**d.q,"mode":"skip"}))
                report["nativeCalls"]=peer.trace;assert not peer.errors and not peer.queue,peer.errors
            with structured_cli_server(root,3) as (url,vol),service_client(url) as c:
                d=D4(c,vol/"workspace")
                assert d.get(EXAMS+"/options")["provider"]["mode"]=="skip"
                before=protected(d);report["cliExam"]=finish_cli_exam(d,f,cli_exam);assert protected(d)==before
                report["cliIndependentTask"]=cli_task(d,f)
        same_candidate(cand,freeze());report["sameProductionHashes"]=True;report["status"]="passed"
    except BaseException as exc:report["failure"]=repr(exc);raise
    finally:(out/"e3-independent-api-result.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
if __name__=="__main__":main()




