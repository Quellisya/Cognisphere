import json
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from sqlalchemy import create_engine,text
import c3_changes as c3
from d2_scanner import extract_refs, scan_item


def item(uid, galaxy="a", title="concept", **changes):
    return dict(id="knowledge:"+uid, kind="knowledge", noteId=uid,
                titleNorm=title, version=sha256(uid.encode()).hexdigest(), galaxyIds=[galaxy],
                allowed=True, archived=False, refs=[], formalRelations=[], **changes)


class Lookup:
    def __init__(self, rows, proof=None):
        self.rows = {r["noteId"]:r for r in rows}
        self.proof_func = proof
        self.proof_calls = []
    def by_note(self, uid):
        return self.rows.get(uid)
    def by_title(self, title, limit=50):
        rows = sorted((r for r in self.rows.values() if r["titleNorm"]==title and r["allowed"]),
                      key=lambda r:r["id"])
        return dict(items=rows[:limit],total=len(rows))
    def by_source(self, source, limit=50): return dict(items=[],total=0)
    def neighbors(self, uid): return []
    def proof(self, uid):
        self.proof_calls.append(uid)
        return self.proof_func(uid) if self.proof_func else None


class ScanTests(unittest.TestCase):
    def test_precise_markdown_references_only(self):
        body=("中文🌠 [名称](note:a) and [same](/?workspace=w&note=b)\n"
              "[outside](/?workspace=other&note=c) [remote](https://example.test/?workspace=w&note=no)\n"
              "[duplicate](note:a) [bad](note:../x) [two](?workspace=w&note=x&note=y)\n"
              "`[inline](note:hidden)`\n```md\n[code](note:hidden2)\n```\n    [indent](note:hidden3)")
        refs=extract_refs(body,"w")
        self.assertEqual([r["targetNoteId"] for r in refs],["a","b"])
        self.assertEqual([body[r["offset"]:r["offset"]+r["length"]] for r in refs],
                         ["[名称](note:a)","[same](/?workspace=w&note=b)"])

    def test_explicit_cross_page_with_original_pointer_not_semantic_link(self):
        raw="来源链接 [另一知识](note:remote-stable-id)"
        source=item("actual-local","math","first")
        source["refs"]=extract_refs(raw,"world")
        target=item("remote-stable-id","systems","second")
        lookup=Lookup([source,target])
        result=scan_item(source,lookup)
        self.assertEqual(result["status"],"scanned")
        findings=[r for r in result["findings"] if r["kind"]=="cross-domain-reference"]
        self.assertEqual(len(findings),1)
        self.assertEqual(findings[0]["evidence"],[dict(noteId=source["noteId"],
          sourceVersion=source["version"],offset=raw.index("["),length=len(raw)-raw.index("["))])
        self.assertEqual(findings[0]["endpointIds"],sorted([source["id"],target["id"]]))
        self.assertNotIn("raw",json.dumps(result))
        self.assertEqual(lookup.proof_calls,[])

    def test_hidden_source_and_malformed_item_fail_closed(self):
        a=item("a","one","t");b=item("b","two","t");b["allowed"]=False
        a["refs"]=extract_refs("[x](note:b)","w")
        lookup=Lookup([a,b])
        result=scan_item(a,lookup)
        self.assertNotIn("cross-domain-reference",[r["kind"] for r in result["findings"]])
        self.assertEqual(scan_item(b,lookup)["status"],"skipped")
        a["error"]="private raw text"
        self.assertEqual(scan_item(a,lookup)["status"],"failed")
        self.assertNotIn("private",json.dumps(scan_item(a,lookup)))

    def test_same_name_group_not_all_pairs(self):
        rows=[item("n"+str(i),"s","shared") for i in range(80)]
        lookup=Lookup(rows)
        groups=[f for r in rows for f in scan_item(r,lookup)["findings"] if f["kind"]=="same-name"]
        self.assertEqual(len(groups),1)
        self.assertEqual(groups[0]["details"]["total"],80)
        self.assertEqual(len(groups[0]["endpointIds"]),50)

    def test_actual_index_stable_source_cross_domain_and_reverse_dependency(self):
        import d2_index
        with TemporaryDirectory() as temp:
            home=Path(temp)/"local-app"
            root=Path(temp)/"workspace"
            folder=root/"knowledge";folder.mkdir(parents=True);home.mkdir()
            w,a,b=[str(uuid4()) for _ in range(3)]
            (root/"universe.json").write_text(json.dumps(dict(id=w,profileInstanceId=str(uuid4()))),encoding="utf8")
            engine=create_engine("sqlite://")
            body1="# 概念 A\n[来源B](note:"+b+")"
            body2="# 概念 B\n原始资料"
            def write(uid,body):
                raw=("---\nnode_id: "+uid+"\nsource: \"local-source\"\n---\n"+body).encode()
                (folder/(uid+".md")).write_bytes(raw)
                return sha256(raw).hexdigest()
            version=write(a,body1);write(b,body2)
            sky=[dict(id="ga",kind="星系",name="A"),dict(id="gb",kind="星系",name="B"),
                 dict(id="pa",kind="天体",celestial="行星",parent="ga",name="PA"),
                 dict(id="pb",kind="天体",celestial="行星",parent="gb",name="PB")]
            with engine.begin() as db:
                db.execute(text("CREATE TABLE workspaces (id TEXT PRIMARY KEY)"))
                db.execute(text("INSERT INTO workspaces VALUES (:id)"),dict(id=w))
                db.execute(text("CREATE TABLE sky (id INTEGER PRIMARY KEY,data TEXT)"))
                db.execute(text("INSERT INTO sky VALUES (1,:data)"),dict(data=json.dumps(sky)))
                db.execute(text("CREATE TABLE knowledge_links(id TEXT PRIMARY KEY,node TEXT,target TEXT,kind TEXT)"))
                db.execute(text("INSERT INTO knowledge_links VALUES (:id,:node,:target,:kind)"),
                 [dict(id="a",node=a,target="pa",kind="投影"),dict(id="b",node=b,target="pb",kind="投影")])
            conn=d2_index.connect(home,root)
            try:
                stats=d2_index.refresh(conn,home,root,engine)
                self.assertEqual(stats["total"],2)
                api=d2_index.Lookup(conn,root,engine,home)
                entry=api.by_note(a)
                result=scan_item(entry,api)
                cross=[f for f in result["findings"] if f["kind"]=="cross-domain-reference"]
                self.assertEqual(len(cross),1)
                self.assertEqual(cross[0]["evidence"],[dict(noteId=a,sourceVersion=version,
                    offset=body1.index("["),length=len(body1)-body1.index("["))])
                self.assertIn(a,api.neighbors(b))
                write(b,body2+"\n更新")
                changed=d2_index.refresh(conn,home,root,engine)
                self.assertIn(a,changed["affectedIds"])
                self.assertEqual(changed["parsedFiles"],1)
            finally:conn.close();engine.dispose()

    def test_real_c3_claim_specific_original_and_derivatives(self):
        edge=dict(id="relation-proof",node="left",target="right",kind="依赖")
        records={}
        rows=[item("left","a","left"),item("right","b","right")]
        rows[0]["formalRelations"]=[{**edge,"managed":True,"status":"managed"}]
        rows[1]["formalRelations"]=[{**edge,"managed":True,"status":"managed"}]
        proofs={}
        def proof(pid,nid,body,source,conditions,method="original",origins=(),withdrawn=False):
            if nid not in records:
                row=item(nid,"a",nid)
                rows.append(row)
                rec=dict(id=nid,body=body,source=source,expected_version=row["version"])
                records[nid]=(Path("isolated-"+nid),rec)
            record=records[nid][1]
            proofs[pid]=dict(noteId=nid,sourceVersion=record["expected_version"],
              offset=0,length=len(body),anchorDigest=c3.digest(body),
              normalizedDigest=c3.digest(c3.normalize(body)),originKey=c3.source_identity(source),
              claim="明确结论",conditions=conditions,method=method,originIds=list(origins),
              stance="support",relation=c3.edge_key(edge),withdrawn=withdrawn,ordinal=len(proofs)+1)
        for r in rows:
            records[r["noteId"]]=(Path("isolated-"+r["noteId"]),dict(id=r["noteId"],body="endpoint",
                source="local evidence",expected_version=r["version"]))
        proof("AX","original-A","A source text","https://example.test/original-a","条件X",withdrawn=True)
        proof("AY","original-A","A source text","https://example.test/original-a","条件Y",withdrawn=True)
        proof("BX","original-B","Independent B text","https://example.test/original-b","条件X")
        for i in range(10):
            proof("copy"+str(i),"copy"+str(i),"derived A text "+str(i),"https://example.test/original-a",
                  "条件Y",method="derivative",origins=("AY",))
        proof("unknown","unknown","Unidentified source","", "条件Y")
        bundle=dict(proofs=proofs,requiredClaims=[["明确结论","条件x"],["明确结论","条件y"]])
        engine=create_engine("sqlite://")
        with engine.begin() as db:
            lookup=Lookup(rows,lambda uid:c3.proof_state(db,edge,bundle,records))
            state=lookup.proof(edge["id"])
            self.assertEqual(state["status"],"pending")
            groups={r["conditions"]:r["supported"] for r in state["claimStates"]}
            self.assertEqual(groups,{"条件x":True,"条件y":False})
            lookup.proof_calls.clear()
            result=scan_item(rows[0],lookup)
            self.assertEqual(lookup.proof_calls,[edge["id"]])
            review=[r for r in result["findings"] if r["kind"]=="evidence-review"]
            self.assertEqual(len(review),1)
            self.assertEqual(review[0]["conditions"],"条件y")
            self.assertEqual(review[0]["details"]["independentSupport"],0)
            self.assertEqual(review[0]["relationId"],edge["id"])
            self.assertEqual(len(review[0]["details"]["sourceStates"]),12)
            self.assertFalse(any(p["independent"] for p in review[0]["details"]["sourceStates"]))
            self.assertEqual(review[0]["evidence"],[])
            self.assertNotIn("A source text",json.dumps(result))
            self.assertEqual(len([f for f in result["findings"] if f["kind"]=="prerequisite-gap"]),1)


if __name__=="__main__":
    unittest.main()
