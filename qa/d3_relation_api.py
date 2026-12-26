"""D3 actual local approval/restore regression. No provider, no personal data."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from b1_workspace_api import service,ok,status,body,save,select
import c3_changes as c3
import library_api

APP="/api/v2/changes"
LIB="/api/v2/library"
CLAIM="同一具体矩阵结论"
COND="仅在合成实验条件 X"


def main():
    with TemporaryDirectory(prefix="cog-d3-api-") as tmp:
        root=Path(tmp).resolve();home=root/"settings";workspace=root/"workspace";p={"path":str(workspace)}
        def preview(c,ops):
            return ok(c.post(APP+"/preview",json={**p,"title":"D3 explicit review","operations":ops}))
        def confirm(c,plan,key=None):
            return c.post(APP+"/"+plan["proposalId"]+"/confirm",json={**p,"version":plan["version"],"requestKey":key or str(uuid4())})
        def note(c,title,raw):
            return ok(c.post("/api/v1/capture",params=p,headers={"Idempotency-Key":str(uuid4())},
                 json={"body":"# "+title+"\n"+raw,"source":title+".md"}))
        def edit(c,n,raw):
            rev=ok(c.get("/api/v1/structure",params=p))["revision"]
            return ok(c.post("/api/v1/capture",params=p,headers={"Idempotency-Key":str(uuid4()),"X-Revision":str(rev)},
                 json={"id":n["id"],"body":raw,"source":n["source"],"expected_version":n["expected_version"]}))
        def proof(n,relation,id):
            off=n["body"].index("\n")+1
            return dict(id=id,kind="evidence",action="attach",reason="D3 explicit independent source",
                evidence=dict(relationId=relation,noteId=n["id"],sourceVersion=n["expected_version"],
                     offset=off,length=len(n["body"])-off,claim=CLAIM,conditions=COND,method="original"))
        def op(action,evidence_id,rid):
            return dict(id=action,kind="evidence",action=action,reason="D3 creator explicit evidence review",
                        evidence={"id":evidence_id,"relationId":rid})
        def relation(c,expected_id):
            rows=ok(c.get(APP+"/relations",params=p))["relations"]
            assert len(rows)==1 and rows[0]["id"]==expected_id, rows
            return rows[0]
        def read_policy(c,g,value):
            rev=ok(c.get(LIB+"/policies",params=p))["revision"]
            ok(c.put(LIB+"/policies",json={**p,"galaxyId":g["id"],"read":value,"send":"deny","expectedRevision":rev}))
        def pending():
            engine=create_engine("sqlite:///"+str(workspace/"database"/"cognisphere.db"))
            try:
                with engine.begin() as db:
                    return c3.pending_links(db,library_api.context(home,workspace,db))
            finally: engine.dispose()
        with service(home) as client:
            ok(client.post("/api/workspace",json={**p,"name":"D3 synthetic"}))
            g1,g2,g3=body("计算系统"),body("数学"),body("原始材料第三域")
            p1,p2=(body(title,g["id"],"天体",celestial="行星") for title,g in [("系统星球",g1),("数学星球",g2)])
            p3=body("独立材料星球",g3["id"],"天体",celestial="行星")
            ok(save(client,workspace,[g1,g2,g3,p1,p2,p3]))
            a=note(client,"系统概念","仅提及矩阵乘法，不自动建立正式关系。")
            b=note(client,"数学概念","独立原文的知识点")
            x=note(client,"D3_PRIVATE_TITLE","D3_PRIVATE_EXCERPT 实验 A")
            y=note(client,"独立 B","另一实验 B 复现相同结论")
            for n,planet in [(a,p1),(b,p2),(x,p3),(y,p2)]:
                req={**p,"planetId":planet["id"],"noteId":n["id"]}
                pre=ok(client.post("/api/v2/surface/place-preview",json=req))
                ok(client.post("/api/v2/surface/place",json={**req,"previewToken":pre["previewToken"]}))
            assert not ok(client.get(APP+"/relations",params=p))["relations"]
            a=edit(client,a,a["body"]+"\n[真正引用](note:"+b["id"]+")")
            assert not ok(client.get(APP+"/relations",params=p))["relations"]
            edge=dict(id="edge",kind="relation",action="create",reason="明确关系申请",relation=dict(node=a["id"],target=b["id"],kind="应用"))
            pa,pb=proof(x,"edge","pa"),proof(y,"edge","pb")
            for opx in (pa,pb):opx["dependsOn"]=["edge"]
            plan=preview(client,[edge,pa,pb]);assert not plan["blocking"],plan
            assert not ok(client.get(APP+"/relations",params=p))["relations"]
            first_key=str(uuid4());receipt=ok(confirm(client,plan,first_key))
            rid=receipt["relationStates"][0]["id"]
            first=relation(client,rid)
            assert first["status"]=="confirmed" and first["independentCount"]==2
            ea,eb=(next(v["id"] for v in first["evidence"] if v["noteId"]==n["id"]) for n in (x,y))
            # Only the evidence domain is revoked; original relation endpoints
            # remain readable. Current GET, old receipt and history must omit
            # the source ID/version/label/excerpt while preserving relation ID.
            read_policy(client,g3,"deny")
            visible=relation(client,rid)
            assert visible["status"]=="confirmed" and visible["redactedEvidenceCount"]==1
            old_receipt=ok(confirm(client,plan,first_key))
            history=ok(client.post(APP+"/read",params=p))
            for value in (visible,old_receipt,history):
                dumped=json.dumps(value,ensure_ascii=False)
                for secret in ("D3_PRIVATE_TITLE","D3_PRIVATE_EXCERPT",x["id"],x["expected_version"]):
                    assert secret not in dumped,(secret,value)
            read_policy(client,g3,"allow")
            assert len(relation(client,rid)["evidence"])==2

            one=preview(client,[op("withdraw",ea,rid)]);assert not one["blocking"],one
            ok(confirm(client,one));assert relation(client,rid)["status"]=="confirmed"
            last=preview(client,[op("withdraw",eb,rid)]);assert not last["blocking"],last
            ok(confirm(client,last));assert relation(client,rid)["status"]=="pending"
            assert [e["id"] for e in pending()]==[rid]
            assert not any(e["id"]==rid for e in ok(client.get("/api/v1/links",params=p)))
            # Revoking either original endpoint's read access hides pending and
            # cannot restore an otherwise intact proof through old UI data.
            read_policy(client,g2,"deny")
            assert not pending()
            assert not ok(client.get(APP+"/relations",params=p))["relations"]
            assert not ok(confirm(client,plan,first_key))["relationStates"]
            denied=preview(client,[op("restore",eb,rid)]);assert denied["blocking"],denied
            assert not denied["relationsBefore"] and not denied["relationsAfter"] and not denied["targets"]
            status(confirm(client,denied),422)
            read_policy(client,g2,"allow");assert [e["id"] for e in pending()]==[rid]
            # Archive preserves evidence and history, not active navigation.
            life={**p,"planetId":p2["id"],"operation":"archive"}
            arc=ok(client.post("/api/v2/surface/lifecycle/preview",json=life))
            ok(client.post("/api/v2/surface/lifecycle/confirm",json={**life,"previewToken":arc["previewToken"]}))
            assert not pending()
            arc_rest=preview(client,[op("restore",eb,rid)])
            assert arc_rest["blocking"],arc_rest
            status(confirm(client,arc_rest),422)
            life["operation"]="restore"
            arc=ok(client.post("/api/v2/surface/lifecycle/preview",json=life))
            ok(client.post("/api/v2/surface/lifecycle/confirm",json={**life,"previewToken":arc["previewToken"]}))
            assert [e["id"] for e in pending()]==[rid]
            original=x["body"]
            x=edit(client,x,"# 实验 A\n原依据已失效，不含原锚")
            stale=preview(client,[op("restore",ea,rid)]);assert stale["blocking"],stale
            status(confirm(client,stale),422)
            x=edit(client,x,original+"\n附加不相关记录")
            restored=preview(client,[op("restore",ea,rid)]);assert not restored["blocking"],restored
            assert relation(client,rid)["status"]=="pending"
            key=str(uuid4());res=ok(confirm(client,restored,key))
            assert ok(confirm(client,restored,key))==res
            again=relation(client,rid)
            assert again["status"]=="confirmed" and again["independentCount"]==1
            assert {q["id"] for q in again["evidence"]}=={ea,eb}
            assert not pending()
            life["operation"]="archive"
            archived=ok(client.post("/api/v2/surface/lifecycle/preview",json=life))
            ok(client.post("/api/v2/surface/lifecycle/confirm",json={**life,"previewToken":archived["previewToken"]}))
            assert relation(client,rid)["status"]=="confirmed"
            assert not any(e["id"]==rid for e in ok(client.get("/api/v1/links",params=p)))
            life["operation"]="restore"
            archived=ok(client.post("/api/v2/surface/lifecycle/preview",json=life))
            ok(client.post("/api/v2/surface/lifecycle/confirm",json={**life,"previewToken":archived["previewToken"]}))
            assert any(e["id"]==rid for e in ok(client.get("/api/v1/links",params=p)))
            # A fresh restore of the same proof cannot silently duplicate it.
            duplicate=preview(client,[op("restore",ea,rid)]);assert duplicate["blocking"]
            status(confirm(client,duplicate),422)
        with service(home) as client:
            ok(select(client,workspace))
            after=relation(client,rid)
            assert after["status"]=="confirmed" and {q["id"] for q in after["evidence"]}=={ea,eb}
            assert not pending()
            # Explicit undo is still the original C3 history mechanism.
            undo=ok(client.post(APP+"/"+res["changeId"]+"/undo-preview",json={**p,"reason":"D3 explicit undo"}))
            assert not undo["blocking"],undo
            ok(confirm(client,undo));assert relation(client,rid)["status"]=="pending"
            ok(confirm(client,preview(client,[op("restore",ea,rid)])))
            # Same-source stance disagreement is a source conflict, never
            # inflated into a second independent verification.
            copied=proof(x,rid,"same-source");copied["evidence"]["stance"]="contradict"
            ok(confirm(client,preview(client,[copied])))
            state=relation(client,rid)
            assert state["status"]=="pending" and state["sourceConflict"] and not state["independentConflict"]
            assert state["independentCount"]==1
            contradiction=next(v["id"] for v in state["evidence"] if v["stance"]=="contradict")
            ok(confirm(client,preview(client,[op("withdraw",contradiction,rid)])))
            assert relation(client,rid)["status"]=="confirmed"
            z=note(client,"独立 C","独立新实验证明相同条件有相反结果")
            req={**p,"planetId":p2["id"],"noteId":z["id"]}
            pre=ok(client.post("/api/v2/surface/place-preview",json=req))
            ok(client.post("/api/v2/surface/place",json={**req,"previewToken":pre["previewToken"]}))
            conflict=proof(z,rid,"different-source");conflict["evidence"]["stance"]="contradict"
            ok(confirm(client,preview(client,[conflict])))
            state=relation(client,rid)
            assert state["status"]=="pending" and state["independentConflict"] and not state["sourceConflict"]
            unique=proof(x,rid,"unique-hidden-group")
            unique["evidence"].update(claim="D3_PRIVATE_CLAIM",conditions="D3_PRIVATE_CONDITION")
            uplan=preview(client,[unique]);ukey=str(uuid4());ok(confirm(client,uplan,ukey))
            read_policy(client,g3,"deny")
            for value in (relation(client,rid),ok(confirm(client,uplan,ukey)),ok(client.post(APP+"/read",params=p))):
                raw=json.dumps(value,ensure_ascii=False)
                for secret in ("D3_PRIVATE_CLAIM","D3_PRIVATE_CONDITION","D3_PRIVATE_TITLE","D3_PRIVATE_EXCERPT",x["id"]):
                    assert secret not in raw,(secret,value)
            read_policy(client,g3,"allow")
        print("D3 actual local API PASS: two source withdrawals, same proof restore, policy denial, stale anchor, restart, receipt idempotence and explicit undo; no auto relation from literal/reference.")


if __name__=="__main__":main()
