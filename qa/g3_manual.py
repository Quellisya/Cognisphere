"""G3 creator acceptance, isolated synthetic workspace. Never signs a gate.

Explicit start/stop only; actual product APIs seed the canonical records.
A short loopback fixture provider is stopped before handoff. The service
remains offline, private to 127.0.0.1, and never opens a personal workspace.
"""
from __future__ import annotations
import argparse
import json
import os
import sys
import sysconfig
import subprocess
import threading
import socket
import time
import webbrowser
from hashlib import sha256
from pathlib import Path
from tempfile import gettempdir
from uuid import uuid4
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx

# Reuse the previously verified G2 small launcher utilities, not its data.
from g2_manual import dump,read,request,port_available,build_identity

REPO=Path(__file__).resolve().parents[1]
TEMP_BASE=(Path.home()/"AppData"/"Local"/"Temp").resolve() if os.name=="nt" else Path(gettempdir()).resolve()
AREA=TEMP_BASE/"cognisphere-g3-manual"
ACTIVE=AREA/"active.json"
GUIDE="/api/v2/guide";JOURNAL="/api/v2/journal";CHANGES="/api/v2/changes";DOMAIN="/api/v2/domain";SURFACE="/api/v2/surface"
D2="/api/v2/maintenance";D4="/api/v2/reclassification"
DEFAULT_PORT=8180
MARKER="cognisphere-G3-synthetic-manual-v1"
MODEL="G3-local-synthetic-only"


def ensure_area():
    AREA.mkdir(parents=True,exist_ok=True)
    if AREA.is_symlink() or AREA.resolve()!=AREA or AREA.parent!=TEMP_BASE:
        raise RuntimeError("拒绝使用非隔离测试目录。")


def safe_run(run):
    ensure_area();p=Path(run)
    if not p.is_absolute() or p.parent!=AREA or p.resolve()!=p or not p.name.startswith("run-"):
        raise RuntimeError("拒绝非隔离运行目录。")
    m=read(p/"run.json")
    if m.get("marker")!=MARKER or m.get("run")!=str(p) or not isinstance(m.get("nonce"),str):
        raise RuntimeError("运行标记不匹配。")
    for name in ("home","workspace"):
        x=p/name
        if x.exists() and (not x.is_dir() or x.resolve()!=x):
            raise RuntimeError("隔离目录不能是链接或联接点。")
    return p,m


def local_workspace_path(directory,value):
    try:
        path=Path(value)
        return path.is_absolute() and path.parent==directory and path.resolve()==path and not path.is_file() and path.name not in {"home","run.json","service.log","fixture.json","seed-provider.json","stop.json"}
    except (TypeError,OSError,ValueError):return False


def live(m):
    # A creator can switch to another *isolated* blank workspace. Keep the
    # original server's nonce/token ownership, not only the initial seed path.
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{m['port']}",trust_env=False,timeout=.7) as c:
            data=request(c,"GET","/api/session")
            if m.get("sessionTokenHash")!=sha256(data["token"].encode()).hexdigest():return False
            return data.get("workspace") is None or local_workspace_path(Path(m["run"]),data["workspace"].get("path"))
    except Exception:return False


def loopback_only(event,args):
    # A harness-only network fence. Uvicorn accepts on loopback; outbound
    # sockets/DNS to Internet addresses are denied before sending bytes.
    if event=="socket.connect" and len(args)>1 and isinstance(args[1],tuple):
        if args[1][0] not in ("127.0.0.1","::1","localhost"):
            raise PermissionError("G3 isolated manual service permits loopback only")
    elif event in ("socket.getaddrinfo","socket.gethostbyname","socket.gethostbyaddr") and args:
        if args[0] not in (None,"127.0.0.1","::1","localhost"):
            raise PermissionError("G3 isolated manual service prohibits external DNS")


class FixtureProvider(BaseHTTPRequestHandler):
    """Real protocol for synthetic test answers only; no outbound traffic."""
    def log_message(self,*args):pass
    def do_POST(self):
        try:
            if self.path!="/v1/chat/completions" or self.headers.get("Authorization"):
                self.send_error(403);return
            size=int(self.headers["Content-Length"])
            if not 0<size<=1000000:self.send_error(413);return
            data=json.loads(self.rfile.read(size))
            if data.get("model")!=MODEL:self.send_error(403);return
            prompt=data["messages"][-1]["content"]
            if "只返回 JSON {\"question\"" in prompt:
                self.server.verification_calls.append("ask")
                content=json.dumps(dict(question="请解释合成示例并给出独立应用例证。"),ensure_ascii=False)
            elif "score" in prompt and ("confidence" in prompt or "sufficient" in prompt or "评分" in prompt):
                self.server.verification_calls.append("answer")
                content=json.dumps(dict(score=4,confidence="high",sufficient=True,critical_error=False,reason="G3 隔离合成证据，仅测试真实协议"),ensure_ascii=False)
            else:
                self.server.dialog_calls+=1
                content="【G3 本机合成协议回复，非正式成果】\n当前概念可以先读原文、解释适用条件，再区分正式证据与待核建议。\n\n" + (
                    "这是隔离验收的长回复，用于核对输入框、滚动和草稿。核验、关系和迁移必须有实际确认。\n"*5)
            raw=json.dumps({"choices":[{"message":{"content":content}}],"usage":{"completion_tokens":36}},ensure_ascii=False).encode()
            self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
        except (ValueError,KeyError,TypeError,OSError):pass


def seed(c,workspace):
    q={"path":str(workspace)}
    def post(route,**data):return request(c,"POST",route,json={**q,**data})
    def get(route,**data):return request(c,"GET",route,params={**q,**data})
    def put(route,**data):return request(c,"PUT",route,json={**q,**data})
    post("/api/workspace",name="知穹 G3 创造者手验 · 隔离合成宇宙")
    def body(name,parent="",kind="星系",x=50,y=50,color="#88ccff",**extra):
        return dict(id=str(uuid4()),name=name,parent=parent,kind=kind,x=x,y=y,color=color,**extra)
    ga=body("计算机系统 · 合成",x=28,y=41)
    gb=body("数学与机器学习 · 合成",x=72,y=68,color="#ffbb55")
    coast=body("CSAPP 温带滨海",ga["id"],"天体",28,18,celestial="行星",visualType="temperate-coast")
    rocky=body("岩谷架构",ga["id"],"天体",68,39,"#de99ff",celestial="行星",visualType="rocky-highland")
    wet=body("线性代数 湿地群岛",gb["id"],"天体",41,54,"#ffbb55",celestial="行星",visualType="wetland-archipelago")
    planets=[coast,rocky,wet]
    rows=request(c,"PUT","/api/bodies",params=q,json=[ga,gb,*planets])
    assert len(rows)==5 and sum(bool(b.get("environmentRecipe")) for b in rows)==3
    def note(title,body_text,source=None):
        return request(c,"POST","/api/v1/capture",params=q,headers={"Idempotency-Key":str(uuid4())},json={
            "body":"# "+title+"\n\n【G3 隔离合成资料】\n"+body_text,"source":source or "G3 合成教材 / "+title})
    mat=note("分块矩阵乘法","在相同的合成矩阵实验中，分块使同一块数据得到反复使用。")
    prob=note("条件概率","P(A|B)=P(A∩B)/P(B)，其中 P(B)>0。")
    cache=note("高速缓存","相邻及重复访问可表现为空间局部性与时间局部性。请阅读[分块矩阵乘法](note:"+mat["id"]+")。")
    vm=note("虚拟内存","虚拟页通过页表映射。合成对照练习：[分块矩阵乘法](note:"+mat["id"]+")。此链接不是已证实关系。")
    pipeline=note("流水线冒险","结构/数据/控制冒险；此条为实际历史迁移的合成知识。")
    frag_ax="原始 A 的独立合成观察 X：相同的矩阵访问序列出现数据复用。"
    frag_ay="原始 A 的独立合成观察 Y：另一访问序列出现局部数据复用。"
    frag_b="原始 B 的独立合成复现 X：单独记录相同访问序列的复用结果。"
    frag_derivative="转引 A 的观察 X，不是独立实验。"
    frag_pending="原始合成待复核依据：此段仅用于演示撤回及恢复。"
    orig_a=note("原始依据 A",frag_ax+"\n"+frag_ay,"G3 合成原始实验A")
    orig_b=note("原始依据 B",frag_b,"G3 合成原始实验B")
    derivative=note("A 的明确转引",frag_derivative+"\n[原始来源 A](note:"+orig_a["id"]+")")
    unknown=note("来源不明的草稿","尚未确认来源，仅为待整理合成草稿。")
    pending_source=note("待撤回的原始依据",frag_pending,"G3 合成待复核原件")
    def incorporate(planet,galaxy,notes):
        pre=post(DOMAIN+"/preview",mode="domain",title=planet["name"]+" 合成建域",
            galaxyId=galaxy["id"],galaxyName=galaxy["name"],planetId=planet["id"],planetName=planet["name"],
            visualType=planet["visualType"],knowledge=[dict(id="n"+str(i),name=n["body"].splitlines()[0][2:],noteId=n["id"]) for i,n in enumerate(notes)])
        assert not pre["blocking"],pre
        return post(DOMAIN+"/"+pre["proposalId"]+"/confirm",version=pre["version"],requestKey=str(uuid4()))
    # Actual C4 confirmation, not DB-injected formal records.
    incorporated=[incorporate(coast,ga,[cache,pipeline,orig_a]),
                  incorporate(rocky,ga,[vm,cache,derivative,pending_source]),
                  incorporate(wet,gb,[mat,prob,orig_b])]
    def locate(pid,n):
        return next(x for x in get(SURFACE,planetId=pid)["plots"] if x["noteId"]==n["id"])
    cp=locate(coast["id"],cache);vp=locate(rocky["id"],vm);pp=locate(coast["id"],pipeline);mp=locate(wet["id"],mat)
    # Both building entrances genuinely access the same original without
    # adding a second formal identity. C4 also preserves the shared projection.
    ref=dict(planetId=rocky["id"],plotId=vp["id"],noteId=cache["id"],action="attach")
    ref_pre=post(SURFACE+"/reference-preview",**ref)
    post(SURFACE+"/reference",**ref,previewToken=ref_pre["previewToken"])
    assert cache["id"] in locate(rocky["id"],vm)["noteIds"]
    CLAIM="明示合成条件下，局部性改善来自数据复用"
    X="条件 X：同样的合成访问序列";Y="条件 Y：不同的合成访问序列"
    def proof(note,rid,key,claim,cond,fragment,method="original",roots=()):
        return dict(id=key,kind="evidence",action="attach",reason="明确的合成来源",
            evidence=dict(relationId=rid,noteId=note["id"],sourceVersion=note["expected_version"],offset=note["body"].index(fragment),
                length=len(fragment),claim=claim,conditions=cond,method=method,originIds=list(roots)))
    def approve(title,ops):
        plan=post(CHANGES+"/preview",title=title,operations=ops);assert not plan["blocking"],plan
        receipt=post(CHANGES+"/"+plan["proposalId"]+"/confirm",version=plan["version"],requestKey=str(uuid4()))
        return receipt
    def relation(a,b):
        return next(r for r in get(CHANGES+"/relations")["relations"] if r["node"]==a["id"] and r["target"]==b["id"])
    edge=dict(id="edge",kind="relation",action="create",reason="明确合成正式应用",relation=dict(node=cache["id"],target=mat["id"],kind="应用"))
    approve("高速缓存与分块矩阵 · 逐结论合成证据",[edge,proof(orig_a,"edge","ax",CLAIM,X,frag_ax),proof(orig_a,"edge","ay",CLAIM,Y,frag_ay)])
    r=relation(cache,mat);root_x=next(x["id"] for x in r["evidence"] if x["conditions"]==X)
    approve("同条件独立 B 与明确转引",[
        proof(orig_b,r["id"],"bx",CLAIM,X,frag_b),
        proof(derivative,r["id"],"copy",CLAIM,X,frag_derivative,"derivative",[root_x])])
    r=relation(cache,mat);assert r["status"]=="confirmed" and len(r["evidence"])==4 and r["independentCount"]>=2
    # Second actual managed relation with deliberately withdrawn source,
    # visible as pending and never a navigable/confirmed formal edge.
    pe=dict(id="edge",kind="relation",action="create",reason="合成待证例",relation=dict(node=vm["id"],target=prob["id"],kind="对比"))
    approve("虚拟内存与条件概率 · 待证样例",[pe,proof(pending_source,"edge","origin","仅示范撤回","合成适用条件",frag_pending)])
    pending=relation(vm,prob);proof_id=pending["evidence"][0]["id"]
    approve("明确撤回合成唯一原始依据",[dict(id="withdraw",kind="evidence",action="withdraw",reason="用户手验可重新复核",evidence=dict(relationId=pending["id"],id=proof_id))])
    pending=relation(vm,prob);assert pending["status"]=="pending"
    # Real cross-planet reclassification receipt and history port.
    change=dict(mode="move",reason="G3 合成课程迁移历史",requestKey=str(uuid4()),moves=[dict(plotId=pp["id"],targetPlanetId=rocky["id"])])
    draft=post(D4+"/preview",**change);assert not draft["blocking"],draft
    move_receipt=post(D4+"/confirm",**change,previewToken=draft["previewToken"])
    ports=post(D4+"/history",planetId=coast["id"])["ports"]
    harbor=next(p for p in ports if p["plotId"]==pp["id"])
    assert harbor["status"]=="available" and harbor["current"]["planetId"]==rocky["id"]
    # Explicit unapproved course continuation: the creator can preview,
    # select/cancel or confirm through the real C4 task UI while fully offline.
    course=post(DOMAIN+"/preview",mode="domain",title="CSAPP 未收录复习章节 · 合成候选",
        galaxyId=ga["id"],galaxyName=ga["name"],planetId=coast["id"],planetName=coast["name"],visualType="temperate-coast",
        knowledge=[dict(id="candidate-mapping",name="缓存映射练习",definition="合成候选，不代表掌握"),
                   dict(id="candidate-dependency",name="数据冒险练习",definition="合成待证候选",dependsOn=["candidate-mapping"])],relations=[])
    assert not course["blocking"]
    course_task=post(JOURNAL+"/tasks/domain/"+course["proposalId"]+"/pause",version=course["version"])["task"]
    # Real local synthetic provider runs for seeding ONLY. All lesson/credit
    # states use the production verification APIs, never database injection.
    provider=ThreadingHTTPServer(("127.0.0.1",0),FixtureProvider)
    provider.verification_calls=[];provider.dialog_calls=0
    marker=workspace.parent/"seed-provider.json"
    endpoint=f"http://127.0.0.1:{provider.server_port}/v1"
    dump(marker,{"nonce":read(workspace.parent/"run.json")["nonce"],"endpoint":endpoint})
    worker=threading.Thread(target=provider.serve_forever,daemon=True);worker.start()
    try:
        put(GUIDE+"/settings",mode="local",endpoint=endpoint,model=MODEL)
        task=request(c,"POST","/api/v1/tasks",params=q,json={
            "body_id":cp["knowledgeId"],"source":"学习日志","evidence":"仅用于G3合成协议","scope":"合成CSAPP学习","difficulty":"普通知识学习","output":"合成测试",
            "criteria":[{"dimension":"理解","standard":"解释局部性"},{"dimension":"应用","standard":"提出独立应用"}]})
        verification="/api/v1/tasks/"+task["id"]+"/verification"
        state=get(verification)
        for i in range(2):
            for action in ("ask","answer"):
                turn=dict(endpoint=endpoint,model=MODEL,mode="独立",revision=state["revision"],action=action)
                if action=="answer":turn["answer"]="G3合成独立回答 "+str(i+1)
                state=request(c,"POST",verification,params=q,json=turn)
            assert state["history"][-1]["passed"]
        assert provider.verification_calls==["ask","answer","ask","answer"]
        assert locate(coast["id"],cache)["stage"]==1
        assert locate(rocky["id"],vm)["stage"]==0
        settings=get(JOURNAL+"/settings")
        put(JOURNAL+"/settings",expectedRevision=settings["revision"],name="验收向导 · 青穹",style="区分事实、待证与建议",retentionDays=None)
        conversation=post(JOURNAL+"/conversations",title="G3 合成长对话 · 输入与草稿",recording="allow")
        route=JOURNAL+"/conversations/"+conversation["id"]
        for subject in ("高速缓存","虚拟内存","分块矩阵乘法","证据与转引","待核验建筑","历史迁移","巡检建议","复习计划"):
            result=post(GUIDE+"/chat",prompt="【G3 合成】请讨论"+subject+"，不代表学习完成。",conversationId=conversation["id"],conversationVersion=conversation["version"])
            assert result["conversationTurnId"]
            conversation=get(route)["conversation"]
        state=get(route+"/draft")
        put(route+"/draft",conversationVersion=conversation["version"],expectedRevision=state["revision"],
            prompt="【G3 测试未发送】请比较原始证据和转引，不要创建正式关系。",editId=uuid4().hex)
    finally:
        try:put(GUIDE+"/settings",mode="skip")
        finally:
            provider.shutdown();provider.server_close();worker.join(timeout=5);marker.unlink(missing_ok=True)
    assert get(GUIDE+"/settings")["mode"]=="skip" and not get(GUIDE+"/settings")["configured"]
    # D2 executable local inspection produces genuine candidate/status IDs.
    # Explicit manual run, not a timer and not model/provider.
    sweep=post(D2+"/scan/start",requestId=uuid4().hex,mode="full",batchSize=8,maxItems=1000)
    job_id=sweep["job"]["id"]
    deadline=time.monotonic()+60
    while time.monotonic()<deadline:
        data=post(D2+"/state")
        job=next(j for j in data["jobs"] if j["id"]==job_id)
        if job["status"] in ("completed","failed","cancelled","paused"):break
        time.sleep(.12)
    else:raise RuntimeError("实际巡检未在测试夹具内完成")
    assert job["status"]=="completed" and job["total"]==job["scanned"]+job["failed"]+job["skipped"],job
    assert data["usage"]["modelCalls"]==0 and data["usage"]["onlineCalls"]==0 and data["usage"]["cost"]==0
    page=post(D2+"/suggestions/query",limit=100)
    cross=next(item for item in page["items"] if item["kind"]=="cross-domain-reference" and {x["noteId"] for x in item["endpoints"]}=={vm["id"],mat["id"]})
    return dict(syntheticOnly=True,bodies=5,typedFamilies=[p["visualType"] for p in planets],planetIds=[p["id"] for p in planets],
        verifiedPlot=cp["id"],pendingPlot=vp["id"],unknownIntakeNote=unknown["id"],sharedOriginalNote=cache["id"],
        formalRelation=r["id"],twoSources=[orig_a["id"],orig_b["id"]],withdrawnPendingRelation=pending["id"],
        migrationChange=move_receipt["changeId"],historyPort=harbor["id"],pausedDomain=course_task["id"],
        conversation=conversation["id"],inspectionJob=job_id,inspectionCounts={k:job[k] for k in ("total","scanned","failed","skipped")},
        crossDomainSuggestion=cross["id"],defaultMode="skip",provider="stopped",syntheticVerificationProtocolCalls=provider.verification_calls,
        syntheticDialogProtocolCalls=provider.dialog_calls,paidCalls=0)


def serve(run,nonce,port):
    directory,m=safe_run(run)
    if nonce!=m["nonce"] or port!=m["port"]:raise RuntimeError("运行nonce不匹配。")
    os.environ["COGNISPHERE_HOME"]=str(directory/"home")
    os.environ["COGNISPHERE_PORT"]=str(port)
    # Closed loopback instead of DNS to any external name.
    os.environ["COGNISPHERE_AI_URL"]="http://127.0.0.1:9/v1"
    os.environ.pop("COGNISPHERE_AI_KEY",None)
    os.environ["COGNISPHERE_VOLUME"]=str(directory)
    sys.path.insert(0,str(REPO))
    sys.addaudithook(loopback_only)
    import server,uvicorn
    from fastapi.responses import JSONResponse

    def local_workspace(value):
        return local_workspace_path(directory,value)
    def denied(message="隔离验收仅允许本次合成运行目录。"):
        return JSONResponse({"detail":message},status_code=403)
    def provider_endpoint():
        try:
            data=read(directory/"seed-provider.json")
            return data["endpoint"] if data["nonce"]==nonce else None
        except (OSError,ValueError,KeyError,TypeError):return None
    def safe_provider_fields(value,endpoint):
        # Generic legacy task/quiz/maintenance request models can contain
        # their own endpoints. Do not let a manual test reach a real model.
        if isinstance(value,list):return all(safe_provider_fields(v,endpoint) for v in value)
        if not isinstance(value,dict):return True
        for k,v in value.items():
            if k=="mode" and v=="online":return False
            if k=="allowPaid" and v is True:return False
            if k=="endpoint" and isinstance(v,str) and v and v!=endpoint:return False
            if not safe_provider_fields(v,endpoint):return False
        return True

    @server.app.middleware("http")
    async def isolated_manual_guard(req,call_next):
        if server.current.is_file():
            try:
                if not local_workspace(read(server.current).get("path")):return denied()
            except (OSError,ValueError):return denied()
        if req.query_params.get("path") and not local_workspace(req.query_params.get("path")):return denied()
        payload=None
        if req.method in ("POST","PUT","PATCH") and "application/json" in req.headers.get("content-type",""):
            try:payload=await req.json()
            except Exception:return denied()
            if isinstance(payload,dict) and payload.get("path") and not local_workspace(payload["path"]):return denied()
            if not safe_provider_fields(payload,provider_endpoint()):return denied("隔离手验禁止真实在线或其他本地模型。")
        if req.method=="POST" and req.url.path=="/api/workspace" and not local_workspace((payload or {}).get("path")):return denied()
        if req.method=="POST" and req.url.path=="/api/workspace/open" and not local_workspace(req.query_params.get("path")):return denied()
        # No restore of a user-selected archive, or legacy arbitrary API setup.
        if req.url.path in ("/api/v1/restore","/api/chat","/api/v1/provider"):return denied("隔离手验不读取个人备份或真实模型配置。")
        if req.method=="PUT" and req.url.path==GUIDE+"/settings":
            mode=(payload or {}).get("mode")
            if (payload or {}).get("key") or (payload or {}).get("useLegacy") or (payload or {}).get("address"):
                return denied("隔离手验不接收真实密钥、在线地址或既有服务配置。")
            if mode=="local":
                if provider_endpoint() is None or payload.get("endpoint")!=provider_endpoint() or payload.get("model")!=MODEL:
                    return denied("隔离手验仅离线；本地合成模拟器已停止。")
            elif mode!="skip":return denied("隔离手验禁止外部模型；真实模型验收另行授权。")
        if req.method=="POST" and req.url.path.startswith("/api/v1/tasks/") and req.url.path.endswith("/verification") and provider_endpoint() is None:
            return denied("当前合成协议已停止；不使用真实模型核验。")
        return await call_next(req)

    service=uvicorn.Server(uvicorn.Config(server.app,host="127.0.0.1",port=port,proxy_headers=False))
    def monitor():
        while not service.should_exit:
            try:
                if read(directory/"stop.json").get("nonce")==nonce:service.should_exit=True;return
            except (OSError,ValueError):pass
            time.sleep(.25)
    threading.Thread(target=monitor,daemon=True).start()
    service.run()


def start(port,no_open,fresh,*,runner=None,reset_profile=True,seed_fn=None):
    ensure_area();build=build_identity()
    if ACTIVE.exists():
        p,m=safe_run(read(ACTIVE)["run"])
        if live(m):
            if fresh:raise RuntimeError("请先停止已有独立手验服务，再创建新样例。")
            url=f"http://127.0.0.1:{m['port']}/";print("已运行 G3 独立合成验收：",url,"\n目录：",p)
            if not no_open:webbrowser.open(url)
            return
    if ACTIVE.exists() and not fresh:
        p,m=safe_run(read(ACTIVE)["run"])
        if not (p/"fixture.json").exists():raise RuntimeError("上一运行未完整准备。请 --fresh 建立新的独立副本，不删除原目录。")
        port=m["port"]
        if (p/"stop.json").exists():(p/"stop.json").unlink()
    else:
        port_available(port);p=AREA/("run-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid4().hex[:8]);p.mkdir()
        m={"marker":MARKER,"run":str(p),"port":port,"nonce":uuid4().hex,"build":build};dump(p/"run.json",m);dump(ACTIVE,{"run":str(p)})
    port_available(port)
    m["build"]=build;dump(p/"run.json",m)
    child_env=dict(os.environ)
    child_env["COGNISPHERE_HOME"]=str(p/"home");child_env["COGNISPHERE_PORT"]=str(port);child_env["COGNISPHERE_AI_URL"]="http://127.0.0.1:9/v1"
    for key in ("COGNISPHERE_AI_KEY","COGNISPHERE_VOLUME"):child_env.pop(key,None)
    executable=sys.executable
    if os.name=="nt" and sys.prefix!=sys.base_prefix:
        executable=sys._base_executable;child_env["PYTHONPATH"]=sysconfig.get_path("purelib")
    with (p/"service.log").open("a",encoding="utf8") as log:
        proc=subprocess.Popen([executable,"-B","-X","utf8",str(Path(runner or __file__).resolve()),"serve","--run",str(p),"--nonce",m["nonce"],"--port",str(port)],cwd=REPO,env=child_env,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    url=f"http://127.0.0.1:{port}"
    try:
        with httpx.Client(base_url=url,trust_env=False,timeout=25) as c:
            for _ in range(120):
                if proc.poll() is not None:raise RuntimeError(f"服务进程已退出，请检查 {p/'service.log'}")
                try:session=request(c,"GET","/api/session");break
                except (httpx.HTTPError,RuntimeError):time.sleep(.15)
            else:raise RuntimeError("隔离本机服务未能启动。")
            c.headers.update({"Origin":url,"X-Session":session["token"]})
            assert session["workspace"] is None or local_workspace_path(p,session["workspace"]["path"])
            if not (p/"fixture.json").exists():
                assert session["workspace"] is None
                dump(p/"fixture.json",(seed_fn or seed)(c,p/"workspace"))
            session=request(c,"GET","/api/session");assert session["workspace"] and local_workspace_path(p,session["workspace"]["path"])
            chosen=session["workspace"]["path"]
            profile=request(c,"GET",GUIDE+"/settings",params={"path":chosen})
            if reset_profile and profile["mode"]!="skip":request(c,"PUT",GUIDE+"/settings",json={"path":chosen,"mode":"skip"})
            m["sessionTokenHash"]=sha256(session["token"].encode()).hexdigest();m["pid"]=proc.pid;dump(p/"run.json",m)
        print("知穹 G3 独立合成验收已启动：",url+"/","\n工作区：",chosen,"\n默认 AI：仅离线；无联网模型。" if reset_profile else "\n真实模型须由本人明确配置并调用，启动未调用真实模型。")
        if not no_open:webbrowser.open(url+"/")
    except Exception:
        dump(p/"stop.json",{"nonce":m["nonce"]});raise


def stop():
    if not ACTIVE.exists():print("无已记录的 G3 验收服务。");return
    p,m=safe_run(read(ACTIVE)["run"])
    dump(p/"stop.json",{"nonce":m["nonce"]})
    deadline=time.monotonic()+15
    while live(m) and time.monotonic()<deadline:time.sleep(.25)
    if live(m):raise RuntimeError("已请求停止但仍运行；请查看独立日志，勿终止其他程序。")
    print("G3 验收服务已停止或未运行；隔离工作区完整保留：",p)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["start","stop","status","serve"])
    parser.add_argument("--port",type=int,default=DEFAULT_PORT);parser.add_argument("--no-open",action="store_true")
    parser.add_argument("--fresh",action="store_true");parser.add_argument("--run");parser.add_argument("--nonce")
    args=parser.parse_args()
    if not 1024<=args.port<=65535:parser.error("请选择1024–65535之间的端口")
    if args.action=="serve":serve(args.run,args.nonce,args.port)
    elif args.action=="start":start(args.port,args.no_open,args.fresh)
    elif args.action=="stop":stop()
    elif ACTIVE.exists():
        p,m=safe_run(read(ACTIVE)["run"]);print("运行中" if live(m) else "未运行",f"http://127.0.0.1:{m['port']}/",p)
    else:print("未准备 G3 隔离验收工作区。")
if __name__=="__main__":main()
