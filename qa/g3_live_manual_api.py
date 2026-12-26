"""Actual G3 live-provider harness and learning DTO smoke, isolated and no real provider.

A temporary dedicated harness instance exercises the real server and production
API route, including its profile gates. Never changes 8180 or final 8190 data.
"""
from contextlib import contextmanager
from hashlib import sha256
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
import time
from uuid import uuid4

import httpx
from b1_workspace_api import ok, status
from c1_model_api import Fixture as ConnectionFixture
from c3_approval_api import full
import g3_live_manual as live
from g3_manual import seed, FixtureProvider


@contextmanager
def serve_test(area):
    run=area / "run-synthetic"; run.mkdir()
    nonce=uuid4().hex
    with socket.socket() as s:
        s.bind(("127.0.0.1",0));port=s.getsockname()[1]
    assert port not in (8180,8190)
    live.common.dump(run/"run.json",dict(marker=live.common.MARKER,run=str(run),port=port,nonce=nonce,build={"backendOnly":True, "notCreatorCandidate":True}))
    env=dict(os.environ); env.pop("COGNISPHERE_AI_KEY",None); env.pop("COGNISPHERE_AI_URL",None)
    executable=sys.executable
    if os.name=="nt" and sys.prefix!=sys.base_prefix:
        executable=sys._base_executable;env["PYTHONPATH"]=sysconfig.get_path("purelib")
    launch="import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);import g3_live_manual as x;x.common.AREA=Path(sys.argv[2]);x.common.ACTIVE=x.common.AREA/'active.json';x.serve(sys.argv[3],sys.argv[4],int(sys.argv[5]))"
    log=run/"service.log";url=f"http://127.0.0.1:{port}"
    with log.open("w",encoding="utf8") as out:
        process=subprocess.Popen([executable,"-B","-X","utf8","-c",launch,str(live.common.REPO/"qa"),str(area),str(run),nonce,str(port)],cwd=live.common.REPO,env=env,stdout=out,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        try:
            with httpx.Client(base_url=url,trust_env=False,timeout=20) as c:
                for _ in range(100):
                    if process.poll() is not None:raise RuntimeError(log.read_text("utf8"))
                    try:
                        session=ok(c.get("/api/session"));break
                    except httpx.ConnectError:time.sleep(.15)
                else:raise RuntimeError("isolated harness startup failed")
                c.headers.update({"Origin":url,"X-Session":session["token"]});assert c.get("/").status_code==200
                yield c,run,log
        finally:
            live.common.dump(run/"stop.json",dict(nonce=nonce))
            try:process.wait(8)
            except subprocess.TimeoutExpired:
                process.terminate();process.wait(8)


def run():
    result={"syntheticOnly":True,"paidExternalCalls":0,"backendOnly":True,"notCreatorCandidate":True,"checks":[]}
    with TemporaryDirectory(prefix="g3-live-manual-smoke-",dir=live.common.TEMP_BASE) as tmp:
        area=Path(tmp).resolve()
        with serve_test(area) as (c,root,log):
            ws=root/"workspace";q={"path":str(ws)};second=root/"second"
            fixture=live.seed_live(c,ws)
            assert fixture["defaultMode"]=="skip" and not (root/"seed-provider.json").exists()
            result["checks"].append("actual synthetic seed terminated its provider and returned skip")
            def get(route,**params):return ok(c.get(route,params={**q,**params}))
            def post(route,**data):return ok(c.post(route,json={**q,**data}))
            def profile(**data):return ok(c.put("/api/v2/guide/settings",json={**q,**data}))
            def overview(**params):return get("/api/v2/learning-overview",**params)
            before=full(ws);base=overview();verified=overview(plotId=fixture["verifiedPlot"]);pending=overview(plotId=fixture["pendingPlot"])
            assert full(ws)==before
            assert base["growth"]["construction"]==2 and verified["target"]["state"]=="unlocked" and verified["target"]["remainingIndependentTasks"]==0
            assert pending["target"]["state"]=="pending" and pending["target"]["nextAction"]=="open-verification" and pending["target"]["remainingIndependentTasks"]==1
            assert base["growth"]["townThreshold"] is None and base["growth"]["recordedStageEvents"] is None and base["prosperity"]["officialScore"] is None
            assert len(base["growth"]["recentVerifiedEvidence"])==1 and len(base["prosperity"]["knowledgeRows"])<=8
            assert base["learning"]["verificationAnswers"]==3 and base["learning"]["independentPassedAnswers"]==3
            assert verified["target"]["review"]["knownUnits"]==2 and verified["target"]["review"]["nextDueAt"]
            assert pending["target"]["review"]["knownUnits"]==1 and pending["target"]["review"]["latestReviewAt"] is None
            assert pending["target"]["verificationTasks"][0]["id"]==fixture["partialTaskId"] and pending["target"]["verificationTasks"][0]["remainingCriteria"]==1
            old=overview(plotId=fixture["oldVerifiedPlot"])["target"]
            assert old["review"]["overdue"]==2 and base["learning"]["overdueReviewCount"]==2 and all(x["overdue"] and x["knowledgeId"]==old["knowledgeId"] for x in base["learning"]["dueReviews"])
            assert fixture["realClockRestored"] and not (root/"seed-clock.json").exists()
            assert any(r["id"]==fixture["learningGoalId"] for r in get("/api/v2/surface/navigation")["routes"])
            status(c.get("/api/v2/learning-overview",params={**q,"plotId":"absent"}),404)
            result["checks"].append("actual learning overview, evidence/stage/unknown thresholds, per-knowledge review, zero business writes")
            # Dummy online configuration exercises the production settings
            # permission/DPAPI path, never sends any request to this domain.
            key="G3-NOT-A-REAL-KEY-"+uuid4().hex
            online=profile(mode="online",model="not-a-model",address="https://example.invalid/v1",key=key)
            assert online["configured"] and online["onlineConfigured"] and key not in json.dumps(online)
            status(c.post("/api/v2/guide/test",json={**q,"kind":"connection","allowPaid":False}),403)
            status(c.post("/api/v2/guide/chat",json={**q,"prompt":"synthetic no-paid negative","allowPaid":False}),403)
            files=list((root/"home"/"guide-profiles").glob("*"));assert files and all(key.encode() not in p.read_bytes() for p in files)
            assert key not in log.read_text("utf8")
            blocked=root.parent/"not-our-path";status(c.get("/api/v2/learning-overview",params={"path":str(blocked)}),403)
            status(c.post("/api/workspace/open",params={"path":str(blocked)}),403)
            status(c.post("/api/v1/provider",json={"action":"status"}),403)
            ok(c.post("/api/workspace",json={"name":"Isolated test B","path":str(second)}))
            b=ok(c.get("/api/v2/guide/settings",params={"path":str(second)}));assert b["mode"]=="skip" and not b["onlineConfigured"]
            status(c.get("/api/v2/learning-overview",params=q),409)
            ok(c.post("/api/workspace/open",params=q));assert get("/api/v2/guide/settings")["mode"]=="online"
            profile(mode="skip",clearKey=True);assert not get("/api/v2/guide/settings")["onlineConfigured"]
            result["checks"].append("online dummy save, no key echo/log/plaintext, paid no-consent 403, independent second profile, outside path 403, stale path 409")
            # Native protocol fixture, genuine HTTP connection+native tool test
            # and ordinary reply; provider requests only on explicit actions.
            with ThreadingHTTPServer(("127.0.0.1",0),ConnectionFixture) as provider:
                provider.calls=[];provider.lock=Lock();provider.mode="normal";provider.started=Event();provider.release=Event()
                worker=Thread(target=provider.serve_forever,daemon=True);worker.start()
                try:
                    ep=f"http://127.0.0.1:{provider.server_port}/v1"
                    profile(mode="local",model="G3-native-synthetic-only",endpoint=ep);assert provider.calls==[]
                    assert post("/api/v2/guide/test",kind="connection",allowPaid=False)["status"]=="ok"
                    assert post("/api/v2/guide/test",kind="native-tools",allowPaid=False)["status"]=="supported"
                    conv=post("/api/v2/journal/conversations",title="G3 local protocol isolated",recording="allow")
                    chat=post("/api/v2/guide/chat",prompt="合成普通对话",conversationId=conv["id"],conversationVersion=conv["version"],allowPaid=False)
                    assert chat["reply"] and not chat.get("toolReceipt") and len(provider.calls)==3
                    result["localNativeProtocolCalls"]=len(provider.calls)
                finally:provider.shutdown();worker.join(5)
            # Actual partially verified task, model selected from the same
            # scoped local profile, no automatic model when creating/fetching.
            with ThreadingHTTPServer(("127.0.0.1",0),FixtureProvider) as provider:
                provider.verification_calls=[];provider.dialog_calls=0
                worker=Thread(target=provider.serve_forever,daemon=True);worker.start()
                try:
                    endpoint=f"http://127.0.0.1:{provider.server_port}/v1";model=live.common.MODEL
                    profile(mode="local",model=model,endpoint=endpoint)
                    other_plot=next(p for p in get("/api/v2/surface/navigation")["plots"] if p["name"]=="流水线冒险")
                    other=overview(plotId=other_plot["id"])["target"]
                    assert other["nextAction"]=="create-verification" and other["review"]["knownUnits"]==0
                    task=ok(c.post("/api/v1/tasks",params=q,json=dict(body_id=other["knowledgeId"],source="学习日志",evidence="synthetic",scope="流水线冒险合成核验",difficulty="普通知识学习",output="合成输出",criteria=[dict(dimension="理解",standard="解释流水线"),dict(dimension="应用",standard="提出实际冒险")])) )
                    uri="/api/v1/tasks/"+task["id"]+"/verification"
                    assert provider.verification_calls==[]
                    state=get(uri)
                    status(c.post(uri,params=q,json=dict(action="ask",revision=state["revision"],mode="独立",endpoint="http://127.0.0.1:9/v1",model=model)),403)
                    for action in ("ask","answer"):
                        state=ok(c.post(uri,params=q,json=dict(action=action,revision=state["revision"],mode="独立",endpoint=endpoint,model=model,answer="合成示例回答")))
                    partial=overview(plotId=other_plot["id"])["target"]
                    assert partial["state"]=="pending" and partial["nextAction"]=="open-verification" and partial["verificationTasks"][0]["id"]==task["id"]
                    assert partial["verificationTasks"][0]["remainingCriteria"]==1 and partial["remainingIndependentTasks"]==1
                    assert provider.verification_calls==["ask","answer"]
                    result["actualPartialTask"]=partial
                finally:provider.shutdown();worker.join(5)
            profile(mode="skip",clearKey=True);assert not get("/api/v2/guide/settings")["configured"]
            result["checks"].append("local native probe/chat exact 3 protocol calls, scoped legacy actual partial verification, wrong endpoint 403")
            result["overview"]={"growth":base["growth"],"learning":base["learning"],"prosperity":base["prosperity"],"verified":verified["target"],"pending":pending["target"]}
    return result

if __name__=="__main__":
    receipt=run();print(json.dumps(receipt,ensure_ascii=False,indent=2))
    if len(sys.argv)>1:
        p=Path(sys.argv[1]);p.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),"utf8")
