"""C2 true production API on isolated loopback + two synthetic providers.
No actual personal volume, paid/external provider or grading. Verify exact
source history, attachments, per-domain/task permission, signed grant and
public recipient preview against actual persisted records.
"""
import base64,json,sqlite3,sys
from contextlib import closing
from hashlib import sha256
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event,Lock,Thread,Barrier
from urllib.parse import quote
from uuid import uuid4
import httpx
from b1_workspace_api import service,ok,status,body,save,capture,select,session
from b3_layout_api import snapshot
from c1_model_api import Fixture


def provider():
    p=ThreadingHTTPServer(("127.0.0.1",0),Fixture);p.calls=[];p.lock=Lock();p.mode="normal";p.started=Event();p.release=Event();Thread(target=p.serve_forever,daemon=True).start();return p


def main():
    alpha,beta=provider(),provider()
    local=lambda x:f"http://127.0.0.1:{x.server_port}/v1"
    try:
        with TemporaryDirectory(prefix="cog-c2-api-") as tmp:
            root=Path(tmp).resolve();home=root/"settings";workspace=root/"原始空间";other=root/"隔离空间"
            P={"path":str(workspace)}; lib="/api/v2/library";guide="/api/v2/guide";public="/api/v2/public-template"
            with service(home) as c:
                ok(c.post("/api/workspace",json={**P,"name":"C2 隔离原始空间"}));ok(c.get("/api/session",params={"zone":"UTC"}))
                g1,g2=body("计算机"),body("数学");p1=body("计算机课",g1["id"],"天体",celestial="行星");p2=body("数学课",g2["id"],"天体",celestial="行星")
                ok(save(c,workspace,[g1,g2,p1,p2]))
                def note(bodytext,source):return ok(c.post("/api/v1/capture",params=P,headers={"Idempotency-Key":str(uuid4())},json={"body":bodytext,"source":source}))
                a=note("# 高速缓存\nA_LOCAL_ALLOWED_MARKER\n公式 $x^2$\n```c\nint a=1;\n```","A教材.md")
                b=note("# 高速缓存\nB_READ_ONLY_MARKER","B教材.md")
                shared=note("# 共享原始资料\nSHARED_ONLY_ORIGINAL","共享唯一.md")
                strict=note("# 严格本地资料\nSTRICT_PRIVATE_NEVER_SEND","仅本地.md")
                strict_dir=workspace/"knowledge"/"严格本地";strict_dir.mkdir();(workspace/"knowledge"/(strict["id"]+".md")).rename(strict_dir/(strict["id"]+".md"))
                def place(planet,n,refs=()):
                    req={**P,"planetId":planet["id"],"noteId":n["id"],"relatedNoteIds":list(refs)};pr=ok(c.post("/api/v2/surface/place-preview",json=req));return next(x for x in ok(c.post("/api/v2/surface/place",json={**req,"previewToken":pr["previewToken"]}))["plots"] if x["noteId"]==n["id"])
                pa=place(p1,a);ps=place(p1,shared);pb=place(p2,b,[shared["id"]]);pt=place(p1,strict)
                def read(n,plot=None):return ok(c.get(lib+"/note/"+n["id"],params={**P,**({"plotId":plot["id"]} if plot else {})}))
                def search(query,**kwargs):return ok(c.post(lib+"/search",json={**P,"query":query,**kwargs}))
                hits=search("高速缓存")["results"];assert {h["noteId"] for h in hits}=={a["id"],b["id"]};assert {h["source"] for h in hits}=={"A教材.md","B教材.md"}
                assert [h["noteId"] for h in search("高速缓存",scopeId=g1["id"])["results"]]==[a["id"]]
                assert read(shared,ps)==read(shared,pb) and read(shared)["note"]==shared
                status(c.get(lib+"/note/"+shared["id"],params={**P,"plotId":pa["id"]}),404)
                assert read(strict)["strict"] and not read(strict)["shareEligible"] and search("STRICT_PRIVATE")["results"][0]["noteId"]==strict["id"]
                # Actual import preserves exact original and adds no candidate.
                def attach(n,name,raw):
                    req=lib+"/note/"+n["id"];before=snapshot(workspace)
                    hdr={"X-Source":quote(name,safe=""),"Content-Type":"application/octet-stream"}
                    pre=ok(c.post("/api/v1/resources/"+n["id"],params=P,headers=hdr,content=raw));assert pre["preview"] and snapshot(workspace)==before
                    ok(c.post("/api/v1/resources/"+n["id"],params={**P,"save":"true"},headers=hdr,content=raw))
                    item=next(i for i in read(n)["attachments"] if i["source"]==name)
                    r=c.get(req+"/attachment/"+item["id"],params=P);assert r.status_code==200 and r.content==raw and item["digest"]==sha256(raw).hexdigest() and r.headers["Content-Disposition"].startswith("attachment;")
                    return item
                code=attach(shared,"私有示例.cpp.txt",b"int private_code=42;\n")
                png=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aY1kAAAAASUVORK5CYII=")
                img=attach(shared,"图表.png",png);assert img["mediaType"]=="image/png"
                approved_img=attach(a,"原私有文件名.png",png)
                assert read(shared,ps)["attachments"]==read(shared,pb)["attachments"]
                a_raw=(workspace/"knowledge"/(a["id"]+".md")).read_bytes()
                def edit(n,text):
                    rev=ok(c.get("/api/v1/structure",params=P))["revision"]
                    return ok(c.post("/api/v1/capture",params=P,headers={"Idempotency-Key":str(uuid4()),"X-Revision":str(rev)},json={"id":n["id"],"body":text,"source":n["source"],"expected_version":n["expected_version"]}))
                edited=edit(a,a["body"]+"\n新版本");assert edited["id"]==a["id"] and edited["expected_version"]!=a["expected_version"]
                assert {r["version"] for r in read(a)["versions"]}=={a["expected_version"],edited["expected_version"]}
                assert ok(c.get(lib+"/note/"+a["id"]+"/version/"+a["expected_version"],params=P))==a
                def restore(n,old,expected):return c.post(lib+"/note/"+n["id"]+"/restore",json={**P,"version":old,"expectedVersion":expected},headers={"Idempotency-Key":str(uuid4())})
                status(restore(a,a["expected_version"],a["expected_version"]),409)
                assert ok(restore(a,a["expected_version"],edited["expected_version"]))==a and (workspace/"knowledge"/(a["id"]+".md")).read_bytes()==a_raw
                # Explicit AI-origin source edit and restore remain independent.
                def cfg(endpoint):return ok(c.put(guide+"/settings",json={**P,"mode":"local","model":"fixture","endpoint":endpoint}))
                cfg(local(alpha));reply=ok(c.post(guide+"/chat",json={**P,"prompt":"生成独立 AI 验收候选"}));origin=reply["replyOrigin"]
                an=ok(c.post(guide+"/ai-note",json={**P,**origin,"body":reply["reply"],"candidateTopic":"验收候选"},headers={"Idempotency-Key":str(uuid4())}))
                ae=edit(an,an["body"]+"\n用户显式编辑");assert ae["metadata"]==an["metadata"]
                assert ok(restore(an,an["expected_version"],ae["expected_version"]))==an
                assert read(an)["note"]==an and read(an)["references"]==[]
                # Actual domain policy, read distinct from send; shared stricter.
                def policy(g,read_p,send_p):
                    rev=ok(c.get(lib+"/policies",params=P))["revision"]
                    return ok(c.put(lib+"/policies",json={**P,"galaxyId":g["id"],"read":read_p,"send":send_p,"expectedRevision":rev}))
                policy(g2,"deny","deny")
                assert not read(b)["agentReadable"] and not read(shared)["agentReadable"]
                assert search("B_READ_ONLY")["results"] # owner can read local original
                local_retrieve=ok(c.post("/api/v2/retrieve",json={**P,"query":"B_READ_ONLY"}));assert "B_READ_ONLY_MARKER" not in local_retrieve["answer"]
                policy(g2,"allow","deny")
                assert read(b)["agentReadable"] and not read(b)["shareEligible"] and not read(shared)["shareEligible"]
                def scope(label,gs,ns,calls=10,chars=50000,parent=None):
                    endpoint=guide+"/scopes"+("/"+parent["id"]+"/fork" if parent else "")
                    req={**P,"label":label,"galaxyIds":[g["id"] for g in gs],"noteIds":[n["id"] for n in ns],"maxCalls":calls,"maxInputChars":chars};return c.post(endpoint,json=req)
                parent=ok(scope("父任务",[g1,g2],[a,b,shared,strict],calls=5));sa=ok(scope("章节 A",[g1],[a,strict,shared],calls=2,parent=parent));sb=ok(scope("章节 B",[g2],[b,shared],calls=2,parent=parent))
                status(scope("越权子任务",[g2],[a],calls=1,parent=sb),403)
                def catalog(s):return ok(c.get(guide+"/materials",params={**P,"scopeId":s["id"]}))
                def item(s,n):return next(x for x in catalog(s) if x["noteId"]==n["id"])
                assert set(r["id"] for r in catalog(sa))=={a["id"],strict["id"],shared["id"]}
                assert set(r["id"] for r in catalog(sb))=={b["id"],shared["id"]}
                assert item(sa,a)["shareEligible"] and not item(sa,strict)["shareEligible"] and not item(sb,b)["shareEligible"]
                status(c.get(guide+"/scopes/"+sb["id"]+"/notes/"+a["id"],params=P),403)
                assert ok(c.get(guide+"/scopes/"+sa["id"]+"/notes/"+strict["id"],params=P))["excerpt"]==strict["body"]
                assert not ok(c.post(guide+"/scopes/"+sb["id"]+"/search",json={**P,"query":"A_LOCAL_ALLOWED"}))["results"]
                assert {x["id"] for x in ok(c.get(guide+"/scopes/"+sa["id"]+"/tools",params=P))["capabilities"]}=={"inspect_scope","search_sources","read_source"}
                def grant_req(s,n,purpose):return {**P,"scopeId":s["id"],"materialId":n["id"],"version":item(s,n)["version"],"purpose":purpose}
                def preview(r):return c.post(guide+"/grant-preview",json=r)
                def confirm(r,p):return c.post(guide+"/grant-confirm",json={**r,"previewToken":p["previewToken"]})
                def chat(s,prompt,token=None):return c.post(guide+"/chat",json={**P,"scopeId":s["id"],"prompt":prompt,**({"materialGrant":token} if token else {})})
                n=len(alpha.calls)
                for s,note_ in ((sa,strict),(sa,shared),(sb,b)):
                    status(preview(grant_req(s,note_,"禁止外发")),403)
                assert len(alpha.calls)==n
                r=grant_req(sa,a,"明确获准用途");pr=ok(preview(r));assert pr["material"]["excerpt"]==a["body"] and pr["model"]=="fixture"
                status(confirm({**r,"purpose":"篡改用途"},pr),409)
                token=ok(confirm(r,pr))["grantToken"]
                status(chat(sb,r["purpose"],token),403);status(chat(sa,"篡改用途",token),403);assert len(alpha.calls)==n
                assert ok(chat(sa,r["purpose"],token))["reply"]=="OK" and len(alpha.calls)==n+1
                sent=alpha.calls[-1];assert sent["messages"][1]["content"]==json.dumps({"资料":a["body"]},ensure_ascii=False)
                assert "STRICT_PRIVATE_NEVER_SEND" not in json.dumps(sent) and "B_READ_ONLY_MARKER" not in json.dumps(sent)
                status(chat(sa,r["purpose"],token),403)
                assert ok(c.get(guide+"/scopes/"+parent["id"],params=P))["remainingCalls"]==4
                # Revocation and budget rejection before provider invocation.
                r2=grant_req(sa,a,"撤销授权");t2=ok(confirm(r2,ok(preview(r2))))["grantToken"];ok(c.post(guide+"/grant-revoke",json={**P,"grantToken":t2}));status(chat(sa,r2["purpose"],t2),403)
                single=ok(scope("一次调用",[g1],[a],calls=1,chars=1000))
                r3=grant_req(single,a,"唯一调用");t3=ok(confirm(r3,ok(preview(r3))))["grantToken"];ok(chat(single,r3["purpose"],t3));n=len(alpha.calls)
                status(chat(single,"超过限制"),429);assert len(alpha.calls)==n
                # Current provider/endpoint change invalidates old scope and grants.
                st=grant_req(sa,a,"旧服务授权");oldtoken=ok(confirm(st,ok(preview(st))))["grantToken"]
                cfg(local(beta));status(chat(sa,st["purpose"],oldtoken),409);assert len(beta.calls)==0
                fresh=ok(scope("第二供应商",[g1],[a],calls=2));v=grant_req(fresh,a,"版本过期");pv=ok(preview(v));tv=ok(confirm(v,pv))["grantToken"]
                edited2=edit(a,a["body"]+"\n新改动");status(chat(fresh,v["purpose"],tv),403);assert len(beta.calls)==0
                assert ok(restore(a,a["expected_version"],edited2["expected_version"]))==a
                status(chat(fresh,v["purpose"],tv),403);assert len(beta.calls)==0 # ABA restore must not revive old grant
                # Legacy direct raw grant is no longer a valid export authorization.
                status(c.post("/api/chat",params=P,json=dict(mode="local",endpoint=local(beta),model="fixture",prompt="旧授权",grant=dict(id=a["id"],version="x",region=".",service=local(beta),model="fixture",purpose="旧授权"))),403)
                assert len(beta.calls)==0
                # Actual recipient preview includes only approved public DTO fields.
                before=snapshot(workspace)
                package_req={**P,"selected":[g1["id"],g2["id"]],"appearance":True,"resources":[[p1["id"],"ISBN:9780134092669"]],"routes":[[p1["id"],p2["id"]]],"rename":{g1["id"]:"匿名领域甲"},"remove":[p2["id"]]}
                status(c.post("/api/v1/public-template/export",json={k:v for k,v in package_req.items() if k!="path"},headers={"X-Workspace":quote(str(workspace),safe="")}),403)
                pkg=ok(c.post(public+"/preview-export",json=package_req));assert pkg["excluded"]["tags"] is None and not pkg["excluded"]["tagsAvailable"] and "非正式" in pkg["routeSemantics"];assert pkg["excluded"]["attachments"]==3 and all(x["reason"] for x in pkg["excluded"]["attachmentDetails"])
                assert p2["id"] not in [x["id"] for x in pkg["items"]] and not pkg["package"]["routes"]
                assert "匿名领域甲" in json.dumps(pkg["package"],ensure_ascii=False) and "A_LOCAL_ALLOWED_MARKER" not in json.dumps(pkg["package"])
                assert "私有示例" not in json.dumps(pkg["package"],ensure_ascii=False) and "STRICT_PRIVATE" not in json.dumps(pkg["package"])
                status(c.post(public+"/confirm-export",json={**package_req,"rename":{g1["id"]:"不同"},"previewToken":pkg["previewToken"]}),409)
                final=ok(c.post(public+"/confirm-export",json={**package_req,"previewToken":pkg["previewToken"]}));assert final==pkg["package"] and set(final)=={"format","nodes","resources","routes"}
                assert snapshot(workspace)==before
                attachment_req={**package_req,"attachments":[{"id":approved_img["id"],"nodeId":p1["id"],"name":"匿名公开图表"}],"attachmentAliases":{code["id"]:"排除的匿名文件"}}
                attachment_pkg=ok(c.post(public+"/preview-export",json=attachment_req));assert attachment_pkg["package"]["format"]=="cognisphere.public.v2"
                assert attachment_pkg["package"]["attachments"]==[{"node":next(i["publicId"] for i in attachment_pkg["items"] if i["id"]==p1["id"]),"name":"匿名公开图表","mediaType":"image/png","kind":"metadata-only"}]
                assert attachment_pkg["excluded"]["attachments"]==2 and any(x["name"]=="排除的匿名文件" for x in attachment_pkg["excluded"]["attachmentDetails"])
                raw_public=json.dumps(attachment_pkg["package"],ensure_ascii=False)
                assert "原私有文件名" not in raw_public and "私有示例" not in raw_public and approved_img["digest"] not in raw_public and approved_img["id"] not in raw_public
                status(c.post(public+"/preview-export",json={**attachment_req,"attachments":[{"id":code["id"],"nodeId":p1["id"],"name":"拒绝共享域权限"}]}),403)
                status(c.post(public+"/confirm-export",json={**attachment_req,"attachments":[],"previewToken":attachment_pkg["previewToken"]}),409)
                assert ok(c.post(public+"/confirm-export",json={**attachment_req,"previewToken":attachment_pkg["previewToken"]}))==attachment_pkg["package"]
                assert snapshot(workspace)==before
                # Actual domain move with both domains permitted: a real planet
                # is migrated to another galaxy; plot/note identity and body
                # version stay unchanged, old task cannot read or send it.
                policy(g2,"allow","allow")
                moving=body("迁移行星",g1["id"],"天体",celestial="行星")
                ok(save(c,workspace,[*session(c)["bodies"],moving]))
                deep="DEEP_MATCH_TARGET";moved=note("# 深层资料\n"+"x"*720+deep+"尾部","深层原文.md")
                mp=place(moving,moved)
                match=search(deep)["results"][0];assert match["noteId"]==moved["id"] and match["matchOffset"]==moved["body"].index(deep)
                assert deep in match["excerpt"] and match["excerptOffset"]<=match["matchOffset"] and len(match["excerpt"])<=400
                old_scope=ok(scope("迁移前 A",[g1],[moved],calls=2));old_req=grant_req(old_scope,moved,"旧归属授权")
                old_grant=ok(confirm(old_req,ok(preview(old_req))))["grantToken"]
                n=len(beta.calls)
                updated=[{**planet,"parent":g2["id"]} if planet["id"]==moving["id"] else planet for planet in session(c)["bodies"]]
                ok(save(c,workspace,updated));assert read(moved)["note"]==moved and read(moved)["galaxyIds"]==[g2["id"]]
                assert read(moved)["references"][0]["plotId"]==mp["id"] and not catalog(old_scope)
                assert not ok(c.post(guide+"/scopes/"+old_scope["id"]+"/search",json={**P,"query":deep}))["results"]
                assert moved["id"] not in ok(c.get(guide+"/scopes/"+old_scope["id"],params=P))["noteIds"]
                status(c.get(guide+"/scopes/"+old_scope["id"]+"/notes/"+moved["id"],params=P),403)
                status(preview(old_req),403);status(chat(old_scope,old_req["purpose"],old_grant),403);assert len(beta.calls)==n
                new_scope=ok(scope("迁移后 B",[g2],[moved],calls=2));new_req=grant_req(new_scope,moved,"新归属授权")
                new_pr=ok(preview(new_req));assert new_pr["material"]["excerpt"]==moved["body"][:400]
                assert deep not in new_pr["material"]["excerpt"] # independent explicit fixed sharing excerpt
                ok(chat(new_scope,new_req["purpose"],ok(confirm(new_req,new_pr))["grantToken"]));assert len(beta.calls)==n+1
                # Native budget uses the actual full serialized payload rather
                # than just visible prompt; second request charges again.
                assert ok(c.post(guide+"/test",json={**P,"kind":"native-tools"}))["status"]=="supported"
                built=next(s for s in ok(c.get(guide+"/skills",params=P))["skills"] if s["id"]=="builtin:domain")
                private=ok(c.post(guide+"/skills/copy",json={**P,"sourceId":built["id"],"name":"长说明验收"}))
                private=ok(c.put(guide+"/skills/"+private["id"],json={**P,"name":private["name"],"instructions":"x"*1500,"capabilities":["inspect_scope"],"expectedVersion":private["version"]}))
                chosen=dict(prompt="短问题",skillId=private["id"],skillVersion=private["version"])
                small=ok(scope("小字符预算",[g1],[a],calls=2,chars=50));n=len(beta.calls)
                status(c.post(guide+"/chat",json={**P,"scopeId":small["id"],**chosen}),429);assert len(beta.calls)==n
                sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
                import ai,guide_skills
                msg=ai.Message(mode="local",endpoint=local(beta),model="fixture",prompt=chosen["prompt"])
                wirecost=ai.wire_chars(ai.skill_first_payload(msg,private,guide_skills.tool_definition()))
                limited=ok(scope("只够首轮",[g1],[a],calls=2,chars=wirecost+1))
                status(c.post(guide+"/chat",json={**P,"scopeId":limited["id"],**chosen}),429);assert len(beta.calls)==n+1
                remaining=ok(c.get(guide+"/scopes/"+limited["id"],params=P));assert remaining["remainingCalls"]==1 and remaining["remainingInputChars"]==1
                # Real concurrent child admission shares the ancestor budget.
                both=ok(scope("父任务单次限制",[g1,g2],[a,b],calls=1,chars=5000))
                ca=ok(scope("并发甲",[g1],[a],calls=1,chars=5000,parent=both));cb=ok(scope("并发乙",[g2],[b],calls=1,chars=5000,parent=both))
                barrier=Barrier(3);results=[];n=len(beta.calls)
                def concurrent(s):
                    with httpx.Client(base_url=str(c.base_url),headers=dict(c.headers),trust_env=False,timeout=8) as separate:
                        barrier.wait();results.append(separate.post(guide+"/chat",json={**P,"scopeId":s["id"],"prompt":"并发测试"}).status_code)
                ta=Thread(target=concurrent,args=(ca,));tb=Thread(target=concurrent,args=(cb,));ta.start();tb.start();barrier.wait();ta.join();tb.join()
                assert sorted(results)==[200,429] and len(beta.calls)==n+1
                # Cancellation while actual first native call is in flight:
                # no second call, no reply receipt, no business state write.
                canceled=ok(scope("取消迟返回",[g1],[a],calls=2,chars=50000));beta.mode="block";beta.started.clear();beta.release.clear();results=[];n=len(beta.calls);unchanged=snapshot(workspace)
                def in_flight():
                    with httpx.Client(base_url=str(c.base_url),headers=dict(c.headers),trust_env=False,timeout=10) as separate:
                        results.append(separate.post(guide+"/chat",json={**P,"scopeId":canceled["id"],**chosen}))
                thread=Thread(target=in_flight);thread.start();assert beta.started.wait(4)
                ok(c.post(guide+"/scopes/"+canceled["id"]+"/cancel",json=P));beta.release.set();thread.join(timeout=8);beta.mode="normal"
                assert len(results)==1 and results[0].status_code==409 and "replyOrigin" not in results[0].text and len(beta.calls)==n+1
                assert snapshot(workspace)==unchanged
                before=snapshot(workspace)
                # Permission scope state never crosses a new workspace.
                ok(c.post("/api/workspace",json={"path":str(other),"name":"C2 另一隔离空间"}));status(c.get(guide+"/scopes/"+fresh["id"],params={"path":str(other)}),403)
                status(c.get(lib+"/note/"+a["id"],params=P),409);ok(select(c,workspace))
                assert snapshot(workspace)==before
            print("C2 actual loopback API PASS: same-name originals and stable sharing; exact attachment bytes and source/AI versions; independent local/read/send policy; parent-child scopes, source-only one-shot grant, no bypass/revoke/stale/provider/budget; exact public anonymous export and zero source write")
    finally:
        for p in (alpha,beta):p.release.set();p.shutdown();p.server_close()

if __name__=="__main__":main()
