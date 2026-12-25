"""C3 production API, real loopback plus synthetic native protocol fixture.

Never reads a user's workspace or sends anything to an external service.
"""
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread,Lock
from uuid import uuid4

from b1_workspace_api import service,ok,status,body,save
from b3_layout_api import snapshot

APP="/api/v2/changes"
GUIDE="/api/v2/guide"
SECRET="C3_ONLY_LOCAL_SYNTHETIC_SOURCE"
CLAIM="本条件下依赖方向正确"
COND="同一实验边界"


class Model(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        assert self.path=="/v1/chat/completions" and "Authorization" not in self.headers
        request=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert SECRET not in json.dumps(request,ensure_ascii=False)
        with self.server.lock:
            self.server.calls.append(request);draft=self.server.draft
        tools=request.get("tools",[])
        if tools:
            name=tools[0]["function"]["name"]
            args={"challenge":"cognisphere-c1-probe"} if name=="cognisphere_connection_probe" else draft
            assert name in {"cognisphere_connection_probe","propose_changes"}
            assert len(tools)==1
            message={"tool_calls":[{"id":"actual-c3-fixture-call","type":"function",
                "function":{"name":name,"arguments":json.dumps(args,ensure_ascii=False)}}]}
        elif request["messages"][-1]["role"]=="tool":
            last=request["messages"][-1]
            rc=json.loads(last["content"])
            assert last["tool_call_id"]==request["messages"][-2]["tool_calls"][0]["id"]
            assert rc["confirmationRequired"] and rc["writesPerformed"]==0 and rc["tool"]=="propose_changes"
            message={"content":"已草拟关系，仍等待本地确认。"}
        else:
            message={"content":'{"operations":[{"kind":"relation","action":"create"}]}'}
        raw=json.dumps(dict(choices=[dict(message=message)]),ensure_ascii=False).encode()
        self.send_response(200);self.send_header("content-type","application/json");self.send_header("content-length",str(len(raw)))
        self.end_headers();self.wfile.write(raw)


def full(path):
    dbfile=path/"database"/"cognisphere.db"
    with closing(sqlite3.connect(dbfile.as_uri()+"?mode=ro",uri=True)) as db:
        return list(db.iterdump()),{i.name:i.read_bytes() for i in (path/"knowledge").rglob("*.md")}


def main():
    server=ThreadingHTTPServer(("127.0.0.1",0),Model);server.calls=[];server.draft={};server.lock=Lock()
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        with TemporaryDirectory(prefix="cog-c3-api-") as tmp:
            root=Path(tmp).resolve();home=root/"settings";workspace=root/"真实隔离审批";p={"path":str(workspace)}
            def post(c,route,**data):return c.post(APP+route,json={**p,**data})
            def get(c,route):return ok(c.get(APP+route,params=p))
            def preview(c,ops,**args):return ok(post(c,"/preview",title="真实隔离关系批次",operations=ops,**args))
            def confirm(c,plan,key=None):
                return post(c,"/"+plan["proposalId"]+"/confirm",version=plan["version"],requestKey=key or str(uuid4()))
            def note(c,title,raw=""):
                return ok(c.post("/api/v1/capture",params=p,headers={"Idempotency-Key":str(uuid4())},
                    json=dict(body=f"# {title}\n{raw}",source=title+".md")))
            def edit(c,n,raw):
                rev=ok(c.get("/api/v1/structure",params=p))["revision"]
                return ok(c.post("/api/v1/capture",params=p,headers={"Idempotency-Key":str(uuid4()),"X-Revision":str(rev)},
                    json=dict(id=n["id"],body=raw,source=n["source"],expected_version=n["expected_version"])))
            def link(a,b,kind="依赖",uid=None,op_id="edge",action="create"):
                r=dict(node=a["id"],target=b["id"],kind=kind)
                if uid:r["id"]=uid
                return dict(id=op_id,kind="relation",action=action,group="关系",reason="按实际路径明确调整",relation=r)
            def proof(n,relation="edge",op_id="proof",claim=CLAIM,condition=COND,method="original",roots=()):
                off=n["body"].index("\n")+1
                return dict(id=op_id,kind="evidence",action="attach",group="依据",reason="可复核原文",
                    evidence=dict(relationId=relation,noteId=n["id"],sourceVersion=n["expected_version"],
                        offset=off,length=len(n["body"])-off,claim=claim,conditions=condition,method=method,originIds=list(roots)))
            def scope(c,domains,notes,base=None):
                return ok(c.post(GUIDE+"/scopes"+("/"+base["id"]+"/fork" if base else ""),
                    json={**p,"label":"合成审批任务","galaxyIds":[g["id"] for g in domains],"noteIds":[n["id"] for n in notes],
                          "maxCalls":3 if base else 50,"maxInputChars":40000 if base else 500000}))
            def writes(c,g,allowed):
                rev=get(c,"/policy")["revision"]
                return ok(c.put(APP+"/policy",json={**p,"galaxyId":None if g is None else g["id"],
                    "write":"allow" if allowed else "deny","expectedRevision":rev}))
            def grant(c,s,allowed):
                return post(c,"/scope-grant",scopeId=s["id"],actions=["relation"],allowed=allowed)

            with service(home) as c:
                ok(c.post("/api/workspace",json={**p,"name":"C3 synthetic"}))
                g1,g2,g3=body("系统"),body("数学"),body("原始资料域")
                p1,p2,p3=(body(title,g["id"],"天体",celestial="行星") for title,g in
                          [("系统行星",g1),("数学行星",g2),("资料行星",g3)])
                ok(save(c,workspace,[g1,g2,g3,p1,p2,p3]))
                a=note(c,"共同概念","原始的系统知识点");b=note(c,"共同概念 另一来源","原始数学知识点")
                x=note(c,"独立原始A",SECRET+" 或实际测量")
                x2=note(c,"独立原始B","装置独立重复了测量")
                y=note(c,"另一适用条件","另一条件有独立结果")
                d=note(c,"转引记录","这个记录只复述实际原始资料")
                third=note(c,"第三域原始资料","来自独立第三域的实际原文证据")
                for n,planet in [(a,p1),(b,p2),(x,p1),(x2,p2),(d,p1),(y,p2),(third,p3)]:
                    req={**p,"planetId":planet["id"],"noteId":n["id"]}
                    pre=ok(c.post("/api/v2/surface/place-preview",json=req))
                    ok(c.post("/api/v2/surface/place",json={**req,"previewToken":pre["previewToken"]}))
                graph_before=full(workspace)
                denied_policy=writes(c,g2,False)
                denied=preview(c,[link(a,b),proof(x)])
                assert denied["blocking"] and not denied["items"][0]["allowed"]
                status(confirm(c,denied),422)
                rev=ok(c.get("/api/v1/structure",params=p))["revision"]
                status(c.put("/api/v1/links",params=p,headers={"X-Revision":str(rev)},json=link(a,b)["relation"]),403)
                writes(c,g2,True)
                old_create=c.put("/api/v1/links",params=p,headers={"X-Revision":str(rev)},json=link(a,b)["relation"])
                status(old_create,409)
                assert old_create.json()["detail"]["code"]=="preview-required"
                assert full(workspace)==graph_before
                status(confirm(c,denied),409)
                plan=preview(c,[link(a,b),proof(x)])
                assert plan["status"]=="preview" and not plan["blocking"] and full(workspace)==graph_before
                assert not get(c,"/relations")["relations"]
                unclosed=ok(post(c,"/preview",proposalId=plan["proposalId"],expectedVersion=plan["version"],selected=["proof"]))
                assert unclosed["blocking"] and unclosed["version"]==plan["version"]+1
                status(confirm(c,plan),409);status(confirm(c,unclosed),422)
                plan=ok(post(c,"/preview",proposalId=unclosed["proposalId"],expectedVersion=unclosed["version"],selected=["edge","proof"]))
                key=str(uuid4())
                with ThreadPoolExecutor(max_workers=2) as worker:
                    results=[ok(f.result()) for f in [worker.submit(confirm,c,plan,key) for _ in range(2)]]
                assert results[0]==results[1] and len(get(c,"/relations")["relations"])==1
                assert SECRET not in json.dumps(results[0],ensure_ascii=False)
                receipt=results[0];rid=receipt["relationStates"][0]["id"]
                status(confirm(c,denied,key),409)
                h=ok(c.post(APP+"/read",params=p))
                assert SECRET not in json.dumps(h,ensure_ascii=False) and h["history"][0]["changeId"]==receipt["changeId"]
                current=get(c,"/relations")["relations"][0]
                assert current["status"]=="confirmed" and current["evidence"][0]["excerpt"].startswith(SECRET)
                origin=current["evidence"][0]["id"]
                rev=ok(c.get("/api/v1/structure",params=p))["revision"]
                status(c.put("/api/v1/links",params={**p,"remove":True},headers={"X-Revision":str(rev)},json=link(a,b)["relation"]),409)
                more=preview(c,[proof(x2,rid,"second"),proof(y,rid,"other","另一结论","另一条件"),proof(d,rid,"quote",method="derivative",roots=[origin])])
                ok(confirm(c,more))
                current=get(c,"/relations")["relations"][0]
                assert current["independentCount"]==3 and len(current["evidence"])==4
                assert next(e for e in current["evidence"] if e["method"]=="derivative")["independent"] is False
                moved=edit(c,x,"# 更正标题\n另一段前言\n"+x["body"].split("\n",1)[1])
                current=get(c,"/relations")["relations"][0]
                live=next(e for e in current["evidence"] if e["id"]==origin)
                assert live["valid"] and live["offset"]>live["sourceOffset"] and live["currentVersion"]==moved["expected_version"]
                gone=edit(c,moved,"# 更正标题\n原材料内容不再支持")
                current=get(c,"/relations")["relations"][0]
                assert current["status"]=="confirmed" and not next(e for e in current["evidence"] if e["id"]==origin)["valid"]
                assert not next(e for e in current["evidence"] if e["method"]=="derivative")["valid"]
                edit(c,x2,"# 另一原始资料已撤失\n不再支持这个具体结论")
                current=get(c,"/relations")["relations"][0]
                assert current["id"]==rid and current["status"]=="pending"
                assert not any(e["id"]==rid for e in ok(c.get("/api/v1/links",params=p)))
                assert any(e["valid"] and e["conditions"]=="另一条件" for e in current["evidence"])
                # Real undo resists later dependent evidence on the same relation.
                blocked=ok(post(c,"/"+receipt["changeId"]+"/undo-preview",reason="保留后续内容"))
                assert blocked["blocking"];status(confirm(c,blocked),422)
                # A separate explicit approval can be safely undone after other notes are added.
                op=link(a,b,kind="应用")
                p0=preview(c,[op,proof(y)])
                added=ok(confirm(c,p0));later=note(c,"必须保留的后来笔记","不能被撤销删除")
                whole=full(workspace)[1]
                undo=ok(post(c,"/"+added["changeId"]+"/undo-preview",reason="独立安全撤回"))
                assert not undo["blocking"] and full(workspace)[1]==whole
                ok(confirm(c,undo));assert full(workspace)[1]==whole and later["id"] in {n["id"] for n in ok(c.get("/api/v1/notes",params=p))}
                # An original located in another galaxy remains part of the
                # real permission boundary for a derivative/undo.
                root_plan=preview(c,[link(a,b,kind="对比"),proof(third)])
                root_result=ok(confirm(c,root_plan))
                root_edge=root_result["relationStates"][0];root_id=root_edge["evidence"][0]["id"]
                relation_id=root_edge["id"]
                before_strict=full(workspace)
                writes(c,g3,False)
                copy_op=proof(d,relation_id,method="derivative",roots=[root_id])
                copied=preview(c,[copy_op]);assert copied["blocking"] and not copied["items"][0]["allowed"]
                status(confirm(c,copied),422)
                blocked_root=ok(post(c,"/"+root_result["changeId"]+"/undo-preview",reason="不能绕过第三域"))
                assert blocked_root["blocking"]
                assert full(workspace)==before_strict
                writes(c,g3,True)
                # Native provider can only ask the parent-approved, bounded
                # planning tool; manual confirm invokes the exact same service.
                endpoint=f"http://127.0.0.1:{server.server_port}/v1"
                ok(c.put(GUIDE+"/settings",json={**p,"mode":"local","endpoint":endpoint,"model":"C3-fixture"}))
                assert ok(c.post(GUIDE+"/test",json={**p,"kind":"native-tools"}))["status"]=="supported"
                s=scope(c,[g1,g2],[a,b,y,d]);child=scope(c,[g1,g2],[a,b,y,d],s)
                status(grant(c,child,True),403)
                status(c.post(GUIDE+"/chat",json={**p,"scopeId":child["id"],"prompt":"child","skillId":"builtin:domain","skillVersion":1,"proposalMode":True}),403)
                plain=ok(c.post(GUIDE+"/chat",json={**p,"prompt":"普通对话"}));assert "proposal" not in plain
                assert ok(grant(c,s,True))["actions"]==["relation"]
                assert ok(c.get(GUIDE+"/scopes/"+s["id"],params=p))["changeActions"]==["relation"]
                native_ops=[link(a,b,kind="应用"),proof(y)]
                native_request={**p,"scopeId":s["id"],"prompt":"用本次合成字段草拟关系","skillId":"builtin:domain","skillVersion":1,"proposalMode":True}
                with server.lock:server.draft={"title":"越权根资料","operations":[copy_op]}
                snap=full(workspace);calls=len(server.calls)
                status(c.post(GUIDE+"/chat",json=native_request),403)
                assert len(server.calls)==calls+1 and full(workspace)==snap
                with server.lock:server.draft={"title":"原生仅草拟同一关系","operations":native_ops}
                calls=len(server.calls)
                native=ok(c.post(GUIDE+"/chat",json=native_request))
                assert len(server.calls)==calls+2 and full(workspace)==snap
                assert native["toolReceipt"]["proposalId"]==native["proposal"]["proposalId"]
                assert ok(grant(c,s,False))["actions"]==[]
                assert ok(grant(c,s,True))["actions"]==["relation"]
                status(confirm(c,native["proposal"]),403)
                native=ok(c.post(GUIDE+"/chat",json=native_request))
                committed=ok(confirm(c,native["proposal"]));assert committed["relationStates"][0]["kind"]=="应用"
                assert ok(c.post(GUIDE+"/scopes/"+s["id"]+"/cancel",json=p))["active"] is False
                status(c.post(GUIDE+"/chat",json=native_request),409)
                manual_undo=ok(post(c,"/"+root_result["changeId"]+"/undo-preview",reason="已重新获得第三域权限"))
                ok(confirm(c,manual_undo))
                # Paused durable checkpoint keeps identity but never commits itself.
                paused=preview(c,[link(a,b,kind="对比"),proof(y)])
                pause=ok(post(c,"/"+paused["proposalId"]+"/pause",version=paused["version"]))
                version=pause["version"];assert pause["status"]=="paused"
                status(confirm(c,{**paused,"version":version}),409)
            with service(home) as c:
                plans=get(c,"/proposals")["proposals"]
                old=next(i for i in plans if i["proposalId"]==paused["proposalId"])
                assert old["status"]=="paused" and old["version"]==version and "items" not in old
                assert not any(r["kind"]=="对比" for r in get(c,"/relations")["relations"])
                unpause=ok(post(c,"/preview",proposalId=old["proposalId"],expectedVersion=version))
                assert not unpause["blocking"] and unpause["version"]==version+1
                assert ok(post(c,"/"+old["proposalId"]+"/cancel",version=unpause["version"]))["status"]=="cancelled"
                status(confirm(c,unpause),409)
                assert not any(r["kind"]=="对比" for r in get(c,"/relations")["relations"])
                assert ok(c.get(GUIDE+"/settings",params=p))["mode"]=="local"
                # Signed C2 template previews stay safe; review/commit history is not a public field.
                # The exact export path is separately covered by C2 regression.
                assert all(SECRET not in json.dumps(row,ensure_ascii=False) for row in ok(c.post(APP+"/read",params=p))["history"])
            print("C3 loopback approval, scope protocol, evidence, undo and restart passed",len(server.calls))
    finally:
        server.shutdown();server.server_close()


if __name__=="__main__":
    main()

