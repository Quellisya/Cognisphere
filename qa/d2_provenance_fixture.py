"""D2 JR93 actual authority fixture; use only a separate isolated product volume.

This code requests real C3 preview/confirmation and real source edit. It does
not simulate verification or declare D2 scanner behavior; callers run actual
D2 inspection before/after and verify stale suggestion/receipt state.
"""
from __future__ import annotations
from uuid import uuid4
from pathlib import Path
from d2_fixture import ok

C3="/api/v2/changes"
CLAIM="合成声明：在明示条件下，局部性改善来自数据复用"
X="条件 X：同样的合成访问序列"
Y="条件 Y：不同的合成访问序列"

def create(client,path:Path):
    path=path.resolve();q={"path":str(path)}
    assert path.name=="workspace" and path.is_relative_to((Path.home()/"AppData/Local/Temp").resolve()) and not path.exists()
    def post(route,**data):return ok(client.post(route,json={**q,**data}))
    def get(route,**data):return ok(client.get(route,params={**q,**data}))
    def note(title,text):
        return ok(client.post("/api/v1/capture",params=q,headers={"Idempotency-Key":str(uuid4())},json={"body":"# "+title+"\n\n"+text,"source":title+".md"}))
    def preview(ops):return post(C3+"/preview",title="D2 独立来源逐结论合成核验",operations=ops)
    def confirm(plan):
        assert not plan["blocking"]
        return post(C3+"/"+plan["proposalId"]+"/confirm",version=plan["version"],requestKey=str(uuid4()))
    def proof(n,relation,key,cond,fragment,method="original",roots=()):
        offset=n["body"].index(fragment)
        return dict(id=key,kind="evidence",action="attach",group="依据",reason="实际独立合成来源",
            evidence=dict(relationId=relation,noteId=n["id"],sourceVersion=n["expected_version"],offset=offset,length=len(fragment),
                          claim=CLAIM,conditions=cond,method=method,originIds=list(roots)))
    post("/api/workspace",name="D2 source authority synthetic")
    def body(name,parent="",kind="星系",**extra):return dict(id=str(uuid4()),name=name,kind=kind,parent=parent,x=25,y=30,color="#88ccff",**extra)
    ga,gb=body("D2 合成源域A"),body("D2 合成源域B")
    pa,pb=body("D2 A行星",ga["id"],"天体",celestial="行星"),body("D2 B行星",gb["id"],"天体",celestial="行星")
    ok(client.put("/api/bodies",params=q,json=[ga,gb,pa,pb]))
    left=note("D2 合成缓存左","左实体原文；不构成额外证明。")
    right=note("D2 合成矩阵右","右实体原文；不构成额外证明。")
    frag_ax="原始 A 的独立合成观测 X：在明示条件 X 下数据得到复用。"
    frag_ay="原始 A 的独立合成观测 Y：在明示条件 Y 下数据得到复用。"
    frag_b="原始 B 的独立合成复现 X：独立记录同样的数据复用。"
    a=note("D2 原始A",frag_ax+"\n"+frag_ay+"\n[右实体原文](note:"+right["id"]+")")
    b=note("D2 原始B",frag_b)
    c=note("D2 来源不明C","未确认来源；引用明确两实体之一，但不视作独立证明：[关联](note:"+right["id"]+")。")
    copies=[note("D2 从A转引 "+str(i),"明确转述 A 观点，非独立的合成复述 X "+str(i)+ " [来源](note:"+a["id"]+")。") for i in range(1,11)]
    for n,planet in [(left,pa),(right,pb),(a,pa),(b,pb),(c,pa),*[(n,pa) for n in copies]]:
        payload=dict(planetId=planet["id"],noteId=n["id"])
        pre=post("/api/v2/surface/place-preview",**payload)
        post("/api/v2/surface/place",**payload,previewToken=pre["previewToken"])
    rel=dict(id="edge",kind="relation",action="create",reason="用户明确批准的合成关系",
             relation=dict(node=left["id"],target=right["id"],kind="应用"))
    first=preview([rel,proof(a,"edge","ax",X,frag_ax),proof(a,"edge","ay",Y,frag_ay)])
    first_receipt=confirm(first)
    relation=get(C3+"/relations")["relations"][0];rid=relation["id"]
    roots={e["conditions"]:e["id"] for e in relation["evidence"] if e["noteId"]==a["id"]}
    next_ops=[proof(b,rid,"bx",X,frag_b)]
    for i,n in enumerate(copies,1):
        next_ops.append(proof(n,rid,"derivative-"+str(i),X,n["body"].split("\n",2)[-1],method="derivative",roots=[roots[X]]))
    second=preview(next_ops);second_receipt=confirm(second)
    relation=get(C3+"/relations")["relations"][0]
    assert relation["id"]==rid and relation["status"]=="confirmed"
    assert len(relation["evidence"])==13
    assert len([e for e in relation["evidence"] if e["method"]=="derivative" and not e["independent"]])==10
    assert all(e["noteId"]!=c["id"] for e in relation["evidence"])
    return {"relation":rid,"left":left,"right":right,"originalA":a,"originalB":b,"unknownC":c,"derivatives":copies,
            "before":relation,"firstChange":first_receipt["changeId"],"secondChange":second_receipt["changeId"],"conditions":{"X":X,"Y":Y}}

def withdraw_source(client,path:Path,fixture):
    q={"path":str(path)}
    a=fixture["originalA"]
    rev=ok(client.get("/api/v1/structure",params=q))["revision"]
    edited=ok(client.post("/api/v1/capture",params=q,headers={"Idempotency-Key":str(uuid4()),"X-Revision":str(rev)},json={
        "id":a["id"],"body":"# D2 原始A 已经更正\n\n原合成实验的原材料撤回，不再支持原声明。","source":a["source"],"expected_version":a["expected_version"]
    }))
    relation=next(x for x in ok(client.get(C3+"/relations",params=q))["relations"] if x["id"]==fixture["relation"])
    conditions={x["conditions"]:x for x in relation["claimStates"] if x["claim"]==CLAIM}
    assert conditions[X.casefold()]["supported"] and not conditions[Y.casefold()]["supported"],conditions
    assert relation["status"]=="pending"
    assert all(not e["valid"] for e in relation["evidence"] if e["noteId"]==a["id"] or e["method"]=="derivative")
    assert any(e["valid"] and e["independent"] for e in relation["evidence"] if e["noteId"]==fixture["originalB"]["id"])
    assert not any(link["id"]==fixture["relation"] for link in ok(client.get("/api/v1/links",params=q)))
    return {"editedA":edited,"relationAfter":relation,"conditionsAfter":conditions,"stableRelation":fixture["relation"]}


