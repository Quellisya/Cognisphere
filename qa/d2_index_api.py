"""Small actual production API catalog/dirty chain check; no model/GPU."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import argparse
import json
import sys
from sqlalchemy import create_engine,URL
from sqlalchemy.pool import NullPool

from b1_workspace_api import service,ok,body,save
from c3_approval_api import full
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import d2_scanner as scanner
import d2_index as idx


def main(output=None):
    checks=[]
    with TemporaryDirectory(prefix="d2-index-api-") as temp:
        temp=Path(temp)
        home,root=temp/"home",temp/"workspace"
        p={"path":str(root)}
        with service(home) as c:
            ok(c.post("/api/workspace",json={**p,"name":"D2 合成目录实际 API"}))
            ga,gb=body("D2 A 星系"),body("D2 B 星系")
            pa,pb=body("D2 A 领域",parent=ga["id"],kind="天体",celestial="行星"),body("D2 B 领域",parent=gb["id"],kind="天体",celestial="行星")
            ok(save(c,root,[ga,gb,pa,pb]))
            def note(title,content):
                return ok(c.post("/api/v1/capture",params=p,headers={"Idempotency-Key":str(uuid4())},
                    json=dict(body="# "+title+"\n"+content,source="D2 合成来源 "+title)))
            def place(n,planet):
                params=dict(planetId=planet["id"],noteId=n["id"])
                pre=ok(c.post("/api/v2/surface/place-preview",json={**p,**params}))
                ok(c.post("/api/v2/surface/place",json={**p,**params,"previewToken":pre["previewToken"]}))
                rows=ok(c.get("/api/v2/surface",params={**p,"planetId":planet["id"]}))["plots"]
                return next(x for x in rows if x["noteId"]==n["id"])
            target=note("9999目标","真实局部性解释。")
            tp=place(target,pb)
            a=note("201来源","具体结论：[跨域](note:"+target["id"]+")")
            ap=place(a,pa)
            b=note("202后继","[回看201](note:"+a["id"]+")")
            cnote=note("203后继","[回看202](note:"+b["id"]+")")
            other=note("独立无关","不链接任何其它笔记。")
            missing=note("已缺原文","正式地块保留。")
            mp=place(missing,pa)
            original=next(f for f in (root/"knowledge").rglob("*.md") if ("node_id: "+missing["id"]) in f.read_text("utf8"))
            original.rename(temp/"quarantine-original.md")
            engine=create_engine(URL.create("sqlite",database=str(root/"database"/"cognisphere.db")),poolclass=NullPool)
            before=full(root)
            with closing(idx.connect(home,root)) as index:
                initial=idx.refresh(index,home,root,engine)
                assert initial["total"]==6 and initial["counts"]=={"knowledge":3,"note":3}
                assert full(root)==before
                lookup=idx.Lookup(index,root,engine,home=home)
                source=lookup.by_note(a["id"])
                targetrow=lookup.by_note(target["id"])
                assert source["id"]==ap["knowledgeId"] and targetrow["id"]==tp["knowledgeId"]
                result=scanner.scan_item(source,lookup)
                cross=next(x for x in result["findings"] if x["kind"]=="cross-domain-reference")
                assert set(cross["endpointIds"])=={ap["knowledgeId"],tp["knowledgeId"]}
                pointer=cross["evidence"][0]
                assert pointer["noteId"]==a["id"] and pointer["sourceVersion"]==a["expected_version"]
                assert "note:"+target["id"] in a["body"][pointer["offset"]:pointer["offset"]+pointer["length"]]
                assert scanner.scan_item(idx.item(index,mp["knowledgeId"]),lookup)["status"]=="failed"
                prev={m["id"]:m["revision"] for m in idx.manifest(index)}
                for uid,version in prev.items():assert idx.ack_dirty(index,uid,version)
                assert idx.dirty_count(index)==0
                checks.append(dict(test="actual canonical and missing source; no duplicate notes/projections; exact cross-domain pointer",
                    report=initial,endpoints=cross["endpointIds"],pointer=pointer))
                # Actual committed product note edit, not just touching a cache.
                token=idx.live_change_token(home,root,engine)
                structure=ok(c.get("/api/v1/structure",params=p))
                edited=ok(c.post("/api/v1/capture",params=p,headers={"Idempotency-Key":str(uuid4()),"X-Revision":str(structure["revision"])},
                    json={"id":target["id"],"body":target["body"]+"\n新增证据版本。","source":target["source"],"expected_version":target["expected_version"]}))
                assert idx.live_change_token(home,root,engine)!=token
                assert not idx.source_current(root,engine,home,target["id"],target["expected_version"],index)
                after=full(root)
                delta=idx.refresh(index,home,root,engine)
                wanted={tp["knowledgeId"],ap["knowledgeId"],b["id"],cnote["id"]}
                assert set(delta["affectedIds"])==wanted,delta
                assert delta["parsedFiles"]==1 and not delta["metadataRebuilt"],delta
                assert full(root)==after
                assert idx.item(index,other["id"])["revision"]==prev[other["id"]]
                assert idx.item(index,ap["knowledgeId"])["revision"]!=prev[ap["knowledgeId"]]
                # Exact old workset acknowledgement cannot delete new dirty.
                assert not idx.ack_dirty(index,ap["knowledgeId"],prev[ap["knowledgeId"]])
                assert idx.source_current(root,engine,home,target["id"],edited["expected_version"],index)
                progress=idx.snapshot(index)
                assert progress["dirtyCount"]==4
                checks.append(dict(test="product edit parses one file; exact reverse dependency chain; stale ack rejected",report=delta))
                # Permission policy changes must be respected even before refresh,
                # and a later regrant does not revive a prior scope token.
                scope=idx.live_scope_revision(root,engine,home)
                policy=ok(c.get("/api/v2/library/policies",params=p))
                deny=ok(c.put("/api/v2/library/policies",json={**p,"galaxyId":gb["id"],"read":"deny","send":"deny","expectedRevision":policy["revision"]}))
                assert not idx.source_current(root,engine,home,target["id"],edited["expected_version"],index)
                idx.refresh(index,home,root,engine)
                protected=idx.Lookup(index,root,engine,home=home).by_note(target["id"])
                assert not protected["allowed"] and not protected["title"] and protected["refs"]==[] and protected["version"] is None
                ok(c.put("/api/v2/library/policies",json={**p,"galaxyId":gb["id"],"read":"allow","send":"allow","expectedRevision":deny["revision"]}))
                assert idx.live_scope_revision(root,engine,home)!=scope
                idx.refresh(index,home,root,engine)
                end=idx.current_revision(index)
                checks.append(dict(test="live revoked source denial, local metadata purged; regrant old authority not revived"))
            with closing(idx.connect(home,root)) as index:
                assert idx.current_revision(index)==end and idx.snapshot(index)["total"]==6
                checks.append(dict(test="derived index survives connection restart",revision=end))
            engine.dispose()
    result=dict(status="pass",boundary="actual isolated production API and local index, no external model/GPU",checks=checks)
    if output:Path(output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    print("D2 actual catalog checks pass:",len(checks))


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--output")
    main(parser.parse_args().output)
