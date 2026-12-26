"""Real G3 rework synthetic fixture, no personal data. Actual production APIs;
only test-only clock for seeded overdue evidence, clearly marked. Clock restores
to system now before UI/API test. Real provider traffic is IPv4 loopback only."""
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime,timezone
from uuid import uuid4
import b1_browser
from d4_fixture import D4
from d1_domain_api import SyntheticVerifier
from http.server import ThreadingHTTPServer
from threading import Thread
from d2_fixture import ok
from d2_api_helpers import Maintenance
from c3_browser import structural_tables,delta

@contextmanager
def historical_server(root,port,attempt):
    # This modifies only an owned QA subprocess startup string, not server.py
    # or system time. Product date-dependent public endpoints are exercised
    # against real created/verified records, never fabricated SQL.
    clock=root/"settings"/"g3-qa-test-clock-offset-days"
    clock.parent.mkdir(parents=True,exist_ok=True)
    clock.write_text("0","utf8")
    prior=b1_browser.SERVE
    patch=r'''
from datetime import datetime as ActualDatetime,timedelta,timezone
from pathlib import Path
import verification,echoes,contributions,weekly
clock_path=Path(os.environ["COGNISPHERE_HOME"])/"g3-qa-test-clock-offset-days"
class SyntheticFixtureClock(ActualDatetime):
    @classmethod
    def now(cls,tz=None):
        return ActualDatetime.now(tz)+timedelta(days=int(clock_path.read_text("utf8")))
for module in (verification,echoes,contributions,weekly):
    module.datetime=SyntheticFixtureClock
'''
    b1_browser.SERVE=prior.replace("import uvicorn",patch+"\nimport uvicorn")
    try:
        with b1_browser.server(root,port,attempt) as (url,vol):
            yield url,vol,clock
    finally:
        clock.write_text("0","utf8")
        b1_browser.SERVE=prior

def partial_verification(d,plot):
    task=ok(d.c.post("/api/v1/tasks",params=d.q,json={
        "body_id":plot["knowledgeId"],"source":"学习日志","evidence":"G3 synthetic partial criterion",
        "scope":"G3合成虚拟内存","difficulty":"普通知识学习","output":"仅合成首个答题",
        "criteria":[{"dimension":"理解","standard":"明确说明"},{"dimension":"应用","standard":"独立应用"}]}))
    path="/api/v1/tasks/"+task["id"]+"/verification";status=d.get(path)
    with ThreadingHTTPServer(("127.0.0.1",0),SyntheticVerifier) as provider:
        provider.calls=[];worker=Thread(target=provider.serve_forever,daemon=True);worker.start()
        try:
            config={"endpoint":"http://127.0.0.1:"+str(provider.server_port)+"/v1","model":"G3-synthetic-only","mode":"独立"}
            status=ok(d.c.post(path,params=d.q,json={**config,"revision":status["revision"],"action":"ask"}))
            status=ok(d.c.post(path,params=d.q,json={**config,"revision":status["revision"],"action":"answer","answer":"真实协议模拟的第一个回答"}))
            assert status["history"][-1]["passed"] and provider.calls==["ask","answer"]
        finally:provider.shutdown();worker.join(5)
    return task,status

def seed(c,path,clock):
    assert clock.parent.name=="settings" and clock.parent.parent.name.startswith("g3-rework-")
    d=D4(c,path);assert not path.exists()
    d.post("/api/workspace",name="G3整改独立合成学习库")
    cache=d.capture("CSAPP 高速缓存","合成模拟原文：高速缓存利用时间和空间局部性减少访存代价。这里不是用户学习证明。")
    matrix=d.capture("分块矩阵乘法","合成原文：分块使数据复用，条件是明确的数据布局和访问模式。")
    vm=d.capture("CSAPP 虚拟内存","合成待建原文：地址翻译与页表。")
    io=d.capture("CSAPP 输入输出","合成未核验知识：文件描述符与缓冲区。")
    arithmetic=d.capture("整数运算","合成待核知识：机器整数与溢出。")
    cacheplanet,_,_=d.domain("CSAPP 湾岸","temperate-coast",[cache,vm,io])
    matplanet,_,_=d.domain("线性代数 湿地","wetland-archipelago",[matrix])
    numberplanet,_,_=d.domain("计算机结构 高地","rocky-highland",[arithmetic])
    plots={name:d.plot(pid,n["id"]) for name,pid,n in (
        ("cache",cacheplanet,cache),("matrix",matplanet,matrix),("vm",cacheplanet,vm),
        ("io",cacheplanet,io),("arithmetic",numberplanet,arithmetic))}
    # A recent actual synthetic verification, an older actual synthetic
    # verification now >1 day overdue, and two pending/untested controls.
    now=datetime.now(timezone.utc).isoformat()
    clock.write_text("-21","utf8")
    old_task,old_ver=d.unlock(plots["matrix"])
    clock.write_text("0","utf8")
    fresh_task,fresh_ver=d.unlock(plots["cache"])
    partial_task,partial_ver=partial_verification(d,plots["vm"])
    for name,pid,n in (("cache",cacheplanet,cache),("matrix",matplanet,matrix),("vm",cacheplanet,vm),("io",cacheplanet,io),("arithmetic",numberplanet,arithmetic)):
        plots[name]=d.plot(pid,n["id"])
    assert plots["cache"]["stage"]==1 and plots["matrix"]["stage"]==1
    assert all(plots[n]["stage"]==0 and plots[n]["status"]=="pending" for n in ("vm","io","arithmetic"))
    relation,_=d.approve_relation(cache,matrix,"高速缓存利用时间和空间局部性减少访存代价。")
    invalid,_=d.approve_relation(vm,arithmetic,"地址翻译与页表。")
    eid=invalid["evidence"][0]["id"]
    ops=[dict(id="withdraw",kind="evidence",action="withdraw",reason="G3 synthetic stale evidence warning",evidence={"id":eid,"relationId":invalid["id"]})]
    plan=d.post("/api/v2/changes/preview",title="实际撤回合成依据",operations=ops)
    assert not plan["blocking"]
    d.post("/api/v2/changes/"+plan["proposalId"]+"/confirm",version=plan["version"],requestKey=str(uuid4()))
    assert next(r for r in d.get("/api/v2/changes/relations")["relations"] if r["id"]==invalid["id"])["status"]=="pending"
    goal=ok(c.post("/api/v1/goals",params=d.q,json={"types":["探索"],"scope":"G3 CSAPP合成学习路线","deadline":"2031-01-01","budget":"模拟三阶段","outcome":"按保存顺序理解系统知识","stages":[{"node":plots["cache"]["knowledgeId"]},{"node":plots["vm"]["knowledgeId"]},{"node":plots["matrix"]["knowledgeId"]}]}))
    # One real local inspection creates existing evidence-review warning without
    # operating automatically on future UI load.
    m=Maintenance(c,path);job=m.start("full")
    inspected=m.wait(job["id"],lambda x:x["status"]=="completed",timeout=120)
    todo=m.query(kind="evidence-review",limit=100,status="pending")["items"]
    warning=next(x for x in todo if x.get("relationId")==invalid["id"])
    echoes=d.get("/api/v1/echoes")
    old_rows=[u for u in echoes["due"] if u.get("body_id")==plots["matrix"]["knowledgeId"]]
    fresh_rows=[u for state in echoes["states"].values() for u in state["items"] if u.get("body_id")==plots["cache"]["knowledgeId"] and not u["due"]]
    assert old_rows and fresh_rows,(echoes.keys(),len(old_rows),len(fresh_rows))
    assert int(clock.read_text("utf8"))==0
    return {"clockFixture":{"oldDays":-21,"restored":0,"actualNowAtSeed":now,"noSQLInjection":True,"oldVerification":old_ver,"newVerification":fresh_ver},
            "notes":{"cache":cache,"matrix":matrix,"vm":vm,"io":io,"arithmetic":arithmetic},"plots":plots,
            "planets":{"cache":cacheplanet,"matrix":matplanet,"arithmetic":numberplanet},
            "plan":goal,"recentTask":fresh_task,"oldTask":old_task,"partialTask":partial_task,"partialVerification":partial_ver,"oldDue":old_rows,"freshFuture":fresh_rows,
            "formal":relation,"pending":invalid,"warning":warning,"inspection":inspected,
            "seedLoopbackVerificationCalls":10,"modelCost":0}



