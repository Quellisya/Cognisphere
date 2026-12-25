"""Isolated test fixture helpers; not imported by the product server."""
from uuid import uuid4


def fixture_relation(client,path,node,target,kind="依赖",headers=None,source_id=None):
    p={"path":str(path)}
    source=client.get("/api/v2/library/note/"+(source_id or node),params=p,headers=headers).raise_for_status().json()["note"]
    anchor=source["body"][:1000]
    assert anchor.strip()
    operation=dict(id="edge",kind="relation",action="create",reason="合成旧阶段回归夹具",
                   relation=dict(node=node,target=target,kind=kind))
    evidence=dict(id="proof",kind="evidence",action="attach",reason="实际合成原文作为隔离导航夹具",
                  evidence=dict(relationId="edge",noteId=source["id"],sourceVersion=source["expected_version"],
                                offset=0,length=len(anchor),claim="隔离样本中的路线",conditions="仅用于合成回归，不证明掌握"))
    draft=client.post("/api/v2/changes/preview",headers=headers,json={**p,"title":"合成历史阶段回归",
                       "operations":[operation,evidence]}).raise_for_status().json()
    assert not draft["blocking"],draft
    out=client.post("/api/v2/changes/"+draft["proposalId"]+"/confirm",headers=headers,
                    json={**p,"version":draft["version"],"requestKey":str(uuid4())}).raise_for_status().json()
    [relation]=out["relationStates"]
    assert relation["status"]=="confirmed" and relation["node"]==node and relation["target"]==target
    return {k:relation[k] for k in ("id","node","target","kind")}
