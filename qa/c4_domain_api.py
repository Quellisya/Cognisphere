"""C4 real isolated API. Explicit synthetic native protocol only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from contextlib import closing
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread
from hashlib import sha256
import sqlite3,json
from b1_workspace_api import service,ok,status,body,save
from c3_approval_api import full

BASE="/api/v2/domain"
GUIDE="/api/v2/guide"

class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        req=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append(req)
        if req.get("tools"):
            tool=req["tools"][0]["function"]["name"]
            assert tool in ("cognisphere_connection_probe","propose_domain")
            args={"challenge":"cognisphere-c1-probe"} if tool=="cognisphere_connection_probe" else self.server.draft
            m={"tool_calls":[{"id":"C4-local-call","type":"function","function":{"name":tool,"arguments":json.dumps(args)}}]}
        elif req["messages"][-1]["role"]=="tool":
            rc=json.loads(req["messages"][-1]["content"]);assert rc["writesPerformed"]==0 and rc["tool"]=="propose_domain"
            assert req["messages"][-1]["tool_call_id"]==req["messages"][-2]["tool_calls"][0]["id"]
            m={"content":"候选需创造者明确确认"}
        else:m={"content":'{"plan":"这里是普通文本，不能执行"}'}
        raw=json.dumps({"choices":[{"message":m}]}).encode()
        self.send_response(200);self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)

def main():
    provider=ThreadingHTTPServer(("127.0.0.1",0),Provider);provider.calls=[];provider.draft={}
    Thread(target=provider.serve_forever,daemon=True).start()
    try:
      with TemporaryDirectory(prefix="c4-api-") as tmp:
        base=Path(tmp);home=base/"state";ws=base/"workspace";p={"path":str(ws)}
        def post(c,part,**v):return c.post(BASE+part,json={**p,**v})
        def preview(c,**v):return ok(post(c,"/preview",**v))
        def confirm(c,plan,key=None):return post(c,"/"+plan["proposalId"]+"/confirm",version=plan["version"],requestKey=key or str(uuid4()))
        def get(c,part,**v):return ok(c.get(BASE+part,params={**p,**v}))
        def note(c,name,bodytext):
            return ok(c.post("/api/v1/capture",params=p,headers={"Idempotency-Key":str(uuid4())},
                 json=dict(body="# "+name+"\n"+bodytext,source=name+".md")))
        def place(c,planet,n):
            req={**p,"planetId":planet,"noteId":n["id"]};pre=ok(c.post("/api/v2/surface/place-preview",json=req))
            return ok(c.post("/api/v2/surface/place",json={**req,"previewToken":pre["previewToken"]}))
        with service(home) as c:
            ok(c.post("/api/workspace",json={**p,"name":"C4 隔离宇宙"}))
            g=body("计算机");old=body("历史行星",g["id"],"天体",celestial="行星")
            ok(save(c,ws,[g,old]))
            oldraw=full(ws)
            ev=get(c,"/environment",planetId=old["id"]);assert ev["legacy"] and ev["visualType"]=="temperate-coast" and full(ws)==oldraw
            assert len(get(c,"/environment")["types"])==6
            n=note(c,"局部性","局部性和直接映射缓存的隔离合成原始依据")
            place(c,old["id"],n)
            untouched=full(ws)
            evidence=dict(noteId=n["id"],sourceVersion=n["expected_version"],offset=0,length=len(n["body"]),claim="合成独立关系依据",conditions="隔离测试")
            plan=dict(mode="planet",galaxyName=g["name"],galaxyId=g["id"],planetName="CSAPP",visualType="rocky-highland",
                knowledge=[dict(id="locality",name="局部性",noteId=n["id"]),dict(id="cache",name="直接映射缓存",dependsOn=["locality"]),dict(id="other",name="虚拟内存")],
                relations=[dict(id="edge",source="locality",target="cache",kind="依赖",evidence=evidence)])
            first=preview(c,**plan);assert not first["blocking"] and full(ws)==untouched
            key=str(uuid4());r=ok(confirm(c,first,key));assert ok(confirm(c,first,key))==r
            assert r["createdKnowledge"]==[] and len(r["remainingCandidates"])==4
            planet=next(b for b in r["bodies"] if b["name"]=="CSAPP")
            assert planet["visualType"]=="rocky-highland" and planet["environmentRecipe"]["seed"]==int.from_bytes(sha256(("cognisphere:planet-env:1:"+planet["id"]).encode()).digest()[:4],"big")
            assert next(b for b in r["bodies"] if b["id"]==old["id"])==old|{"form":"自动"}
            plans=get(c,"/proposals")["proposals"];assert any(i["proposalId"]==first["proposalId"] and i["status"]=="committed" for i in plans)
            ss=full(ws);bad=preview(c,proposalId=first["proposalId"],expectedVersion=first["version"],mode="domain",selected=["planet","cache"])
            assert bad["blocking"];status(confirm(c,bad),422);assert full(ws)==ss
            selected=preview(c,proposalId=bad["proposalId"],expectedVersion=bad["version"],selected=["planet","locality","cache","edge"])
            assert not selected["blocking"],selected
            cr=ok(confirm(c,selected));assert len(cr["createdKnowledge"])==1 and len(cr["reusedKnowledge"])==1
            nid=cr["createdKnowledge"][0]["noteId"];assert cr["reusedKnowledge"][0]["noteId"]==n["id"]
            assert ok(c.get("/api/v2/library/note/"+n["id"],params=p))["note"]==n
            terrain=ok(c.get("/api/v2/surface",params={**p,"planetId":planet["id"]}))
            assert len(terrain["plots"])==1 and terrain["plots"][0]["noteId"]==nid and terrain["plots"][0]["status"]=="pending"
            edge=ok(c.get("/api/v2/changes/relations",params=p))["relations"]
            assert edge[0]["status"]=="confirmed" and edge[0]["node"]==n["id"] and edge[0]["target"]==nid
            more=preview(c,**{**plan,"mode":"domain","planetId":planet["id"],"knowledge":[*plan["knowledge"],{"id":"chapter9","name":"动态内存"}]},selected=["planet","locality","cache","chapter9"])
            assert not more["blocking"],more
            new=ok(confirm(c,more));assert len(new["createdKnowledge"])==1 and len(new["reusedKnowledge"])==2
            assert next(i for i in new["reusedKnowledge"] if i["itemId"]=="cache")["noteId"]==nid
            # Materials only attach to existing actual plots; no chapter is auto-created.
            base_graph=ok(c.get("/api/session"))["bodies"]
            mat=ok(post(c,"/material-preview",purpose="unknown",body="局部性相关教材",source="离线教材"))
            assert mat["blocking"];status(confirm(c,mat),422)
            mat=ok(post(c,"/material-preview",purpose="material",body="局部性相关教材",source="离线教材",selected=["archive","ref:"+n["id"]]))
            assert not mat["blocking"],mat;mr=ok(confirm(c,mat));assert mr["noteId"] and ok(c.get("/api/session"))["bodies"]==base_graph
            hist=ok(post(c,"/material-preview",purpose="historical",body="过去独立项目尚未验证",source="离线作业"))
            hr=ok(confirm(c,hist));assert hr["taskId"] and hr["noteId"]
            saved=ok(post(c,"/material-preview",purpose="inbox",body="# 待整理灵感\n离线私人来源",source="合成个人"))
            ir=ok(confirm(c,saved))
            inp=ok(c.get("/api/v2/library/note/"+ir["noteId"],params=p))["note"]
            classified=ok(post(c,"/material-preview",purpose="inbox",noteId=ir["noteId"],planetId=planet["id"],selected=["archive","classify"]))
            ok(confirm(c,classified));assert ok(c.get("/api/v2/library/note/"+ir["noteId"],params=p))["note"]==inp
            # Public v2 only metadata directory.
            public=dict(format="cognisphere.public.v2",nodes=[dict(id="1",name="公开星系",kind="星系",parent="")],resources=[],routes=[],
                        attachments=[dict(node="1",name="匿名参考图",kind="metadata-only",mediaType="image/png")])
            pp=ok(post(c,"/public-preview",template=public,selected=["1","metadata:0"]))
            result=ok(confirm(c,pp));assert result["publicMetadataCount"]==1
            with closing(sqlite3.connect(ws/"database"/"cognisphere.db")) as db:
                assert db.execute("SELECT name,media_type FROM public_attachment_metadata").fetchall()==[("匿名参考图","image/png")]
            # Native prompt does not execute ordinary JSON; explicitly select
            # root task and native mode to draft, then confirm independently.
            endpoint=f"http://127.0.0.1:{provider.server_port}/v1"
            ok(c.put(GUIDE+"/settings",json={**p,"mode":"local","endpoint":endpoint,"model":"synthetic-C4"}))
            assert ok(c.post(GUIDE+"/test",json={**p,"kind":"native-tools"}))["status"]=="supported"
            ordinary=ok(c.post(GUIDE+"/chat",json={**p,"prompt":"普通课程主题"}));assert "domainProposal" not in ordinary
            sc=ok(c.post(GUIDE+"/scopes",json={**p,"label":"本地建星候选","galaxyIds":[g["id"]],"noteIds":[],"maxCalls":8,"maxInputChars":100000}))
            ok(c.post("/api/v2/changes/scope-grant",json={**p,"scopeId":sc["id"],"actions":["domain"],"allowed":True}))
            provider.draft={"mode":"planet","galaxyName":g["name"],"galaxyId":g["id"],"planetName":"原生候选","visualType":"polar-ice",
                            "knowledge":[{"id":"candidate","name":"后续知识"}]}
            pre=full(ws)
            native=ok(c.post(GUIDE+"/chat",json={**p,"prompt":"请仅草拟合成星球","scopeId":sc["id"],"skillId":"builtin:domain","skillVersion":1,"domainMode":"planet"}))
            assert native["toolReceipt"]["writesPerformed"]==0 and "domainProposal" in native and full(ws)==pre
            assert native["domainProposal"]["origin"]=="native";ok(confirm(c,native["domainProposal"]))
            # A private Skill that declares only planet/knowledge cannot use
            # a domain grant as an implied permission to propose a relation.
            private=ok(c.post(GUIDE+"/skills/copy",json={**p,"sourceId":"builtin:domain","name":"无需关系的私有 Skill"}))
            private=ok(c.put(GUIDE+"/skills/"+private["id"],json={**p,"name":private["name"],"instructions":"只提建星/知识",
                      "capabilities":["inspect_scope","create_planet","create_knowledge"],"expectedVersion":private["version"]}))
            sc2=ok(c.post(GUIDE+"/scopes",json={**p,"label":"无关系能力","galaxyIds":[g["id"]],"noteIds":[n["id"],nid],"maxCalls":8,"maxInputChars":100000}))
            ok(c.post("/api/v2/changes/scope-grant",json={**p,"scopeId":sc2["id"],"actions":["domain"],"allowed":True}))
            provider.draft={**plan,"mode":"domain","planetId":planet["id"]}
            before=full(ws);count=len(provider.calls);before_plans=get(c,"/proposals")["proposals"]
            denied=c.post(GUIDE+"/chat",json={**p,"prompt":"只测试私有 Skill 能力","scopeId":sc2["id"],"skillId":private["id"],"skillVersion":private["version"],"domainMode":"domain"})
            status(denied,403);assert len(provider.calls)==count+1 and full(ws)==before and get(c,"/proposals")["proposals"]==before_plans
        with service(home) as c:
            assert any(i["proposalId"]==first["proposalId"] for i in get(c,"/proposals")["proposals"])
            assert get(c,"/environment",planetId=planet["id"])["environmentRecipe"]==planet["environmentRecipe"]
            print("C4 isolated domain, selection, repeat, materials, public and native actual API PASS",len(provider.calls))
    finally:provider.shutdown();provider.server_close()

if __name__=="__main__":main()

