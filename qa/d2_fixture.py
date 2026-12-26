"""D2 true 10k canonical fixture, no fake SQL or generated response.

Call seed only inside an owned, isolated test service after production
candidate freeze. Source files written here are synthetic externally authored
Markdown, using the same public note header format as the production parser.
No personal source file is opened or copied.
"""
from __future__ import annotations
from pathlib import Path
from uuid import UUID,uuid4,uuid5
from hashlib import sha256
import json,time

NAMESPACE=UUID("868155af-3f15-40c8-a1dd-154c299d20c3")
TOTAL=10_000
FORMAL={201,9999,10000}

def body_id(ordinal):
    return str(uuid5(NAMESPACE,"offline-note:"+str(ordinal)))

def ok(r):
    assert r.is_success,(r.status_code,r.text[:600])
    return r.json()

def note_payload(uid,title,body,source):
    return ("---\nnode_id: "+uid+"\nsource: "+json.dumps(source,ensure_ascii=False)+"\n---\n# "+title+"\n\n"+body+"\n").encode("utf8")

def fixture_note(record,ordinal,source_version=None):
    return dict(ordinal=ordinal,noteId=record["id"],sourceVersion=source_version or record.get("expected_version"))

def seed(client,path:Path):
    """Actual workspace creation and three formal knowledge placements; no test provider."""
    from notes import parse_note
    start=time.monotonic()
    path=path.resolve()
    assert not path.exists()
    # Explicit caller-created temp volume. Refuse accidentally selecting a real
    # user's workspace even if a script argument is misconfigured.
    base=(Path.home()/"AppData/Local/Temp").resolve()
    assert path.is_relative_to(base) and path.name=="workspace"
    q={"path":str(path)}
    def post(route,**body):return ok(client.post(route,json={**q,**body}))
    def get(route,**query):return ok(client.get(route,params={**q,**query}))
    assert not client.get("/api/session").json()["workspace"]
    post("/api/workspace",name="D2 synthetic 10k canonical fixture")
    g1=dict(id=str(uuid5(NAMESPACE,"galaxy-a")),name="D2 合成计算机系统",kind="星系",parent="",x=25,y=35,color="#88ccff")
    g2=dict(id=str(uuid5(NAMESPACE,"galaxy-b")),name="D2 合成数学",kind="星系",parent="",x=72,y=65,color="#ffbb55")
    p1=dict(id=str(uuid5(NAMESPACE,"planet-a")),name="D2 合成CSAPP",kind="天体",celestial="行星",parent=g1["id"],x=36,y=42,color="#88ccff",visualType="temperate-coast")
    p2=dict(id=str(uuid5(NAMESPACE,"planet-b")),name="D2 合成线性代数",kind="天体",celestial="行星",parent=g2["id"],x=68,y=31,color="#ffbb55",visualType="rocky-highland")
    rows=ok(client.put("/api/bodies",params=q,json=[g1,g2,p1,p2]))
    assert {x["id"] for x in rows}=={x["id"] for x in (g1,g2,p1,p2)}
    result={}
    def capture(ordinal,planet,content):
        note=ok(client.post("/api/v1/capture",params=q,headers={"Idempotency-Key":uuid4().hex},json={
            "body":"# D2 独立合成知识 "+str(ordinal)+"\n\n"+content,
            "source":"D2 standalone synthetic original "+str(ordinal),
        }))
        body={"planetId":planet["id"],"noteId":note["id"]}
        token=post("/api/v2/surface/place-preview",**body)["previewToken"]
        post("/api/v2/surface/place",**body,previewToken=token)
        plot=next(x for x in get("/api/v2/surface",planetId=planet["id"])["plots"] if x["noteId"]==note["id"])
        assert plot["knowledgeId"] and plot["stage"]==0 and plot["status"]=="pending"
        result[str(ordinal)]={**fixture_note(note,ordinal), "knowledgeId":plot["knowledgeId"],"plotId":plot["id"],"planetId":planet["id"]}
        return note
    target=capture(9999,p2,"分块矩阵乘法的循环次序会改变数据复用；仅合成案例，不代表用户学习。")
    source=capture(201,p1,"高速缓存局部性与分块矩阵乘法有如下联系：矩阵分块让数据能够被重复访问，可能改善缓存局部性。相关独立原始合成资料：[明确跨星依据](note:"+target["id"]+")。")
    missing=capture(10000,p1,"此合成资料将由测试用户移至工作区外，确保保留真实正式知识 ID 并报告缺失原始来源。")
    folder=path/"knowledge"
    assert folder.exists()
    identity="node_id: "+missing["id"]
    files=[p for p in folder.rglob("*.md") if identity in p.read_text("utf8")]
    assert len(files)==1
    # Ordinary external file removal in the synthetic volume; retain bytes
    # in a sibling quarantine for reproducibility, never delete user data.
    quarantine=path.parent/"removed-original-10000.md";assert not quarantine.exists()
    files[0].rename(quarantine)
    assert sha256(quarantine.read_bytes()).hexdigest()==missing["expected_version"]
    offline=folder/"D2-synthetic-import";offline.mkdir()
    # Each actual file has its own stable source identifier. The test-only
    # expected index is kept outside the knowledge directory.
    for ordinal in range(1,TOTAL+1):
        if ordinal in FORMAL:continue
        uid=body_id(ordinal)
        if ordinal==202:
            text="本章节引用旧缓存说明：[回看](note:"+source["id"]+")。仅为反向依赖，不是独立证明。"
        elif ordinal==203:
            text="独立合成语境；引用前序：[后续](note:"+body_id(202)+")。"
        elif ordinal in (301,302):
            # Same title intentionally cannot imply identity/relationship.
            text="独立合成内容编号不同 "+str(ordinal)+"；同名不代表同一个知识。"
        else:text="唯一的合成知识原文；编号 "+str(ordinal)+"；不代表用户学习或掌握。"
        title="D2 同名负控" if ordinal in (301,302) else "D2 合成条目 "+str(ordinal)
        payload=note_payload(uid,title,text,"D2 external synthetic original "+str(ordinal))
        group=offline/f"{ordinal//250:03d}";group.mkdir(exist_ok=True)
        fp=group/(str(ordinal)+".md");fp.write_bytes(payload)
        parsed=parse_note(payload)
        assert parsed and parsed["id"]==uid and parsed["expected_version"]==sha256(payload).hexdigest()
        result[str(ordinal)]={**fixture_note(parsed,ordinal),"knowledgeId":None,"plotId":None,"planetId":None}
    assert len(result)==TOTAL and len({row["noteId"] for row in result.values()})==TOTAL
    # Production parser/API sees actual external imported originals. This is
    # not the new inspection result; the real engine must measure canonical
    # rows, including the formal node with missing source, independently.
    notes=get("/api/v1/notes")
    assert len(notes)==TOTAL-1,(len(notes),TOTAL-1)
    expected_ids={row["noteId"] for row in result.values()}-{missing["id"]}
    assert {n["id"] for n in notes}==expected_ids
    assert source["body"].find("note:"+target["id"])>=0
    metadata={"syntheticOnly":True,"elapsedFixtureSeconds":time.monotonic()-start,"physicalMarkdownCount":TOTAL-1,
              "formalPlotCount":3,"expectedCanonicalCount":TOTAL,"missingActualSource":result["10000"],"pair2019999":[result["201"],result["9999"]],
              "dependencyExpectedOrdinals":[9999,201,202,203],"entries":result}
    (path.parent/"fixture-expected.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=1),"utf8")
    return metadata

