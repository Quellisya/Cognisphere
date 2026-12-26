"""Small real D2 -> C3 loopback. Isolated synthetic data, no provider/model."""
import sys,time,sqlite3
from tempfile import TemporaryDirectory
from contextlib import closing
from pathlib import Path
from uuid import uuid4
from b1_workspace_api import service,ok,status,body,save

MAINT="/api/v2/maintenance"
S=MAINT+"/suggestions"
C3="/api/v2/changes"

def main():
    with TemporaryDirectory(prefix="d2-suggestion-api-",dir=Path.home()/"AppData/Local/Temp") as raw:
      folder=Path(raw);home=folder/"home";home.mkdir();ws=folder/"workspace"
      with service(home) as client:
        def post(url,**kw):return client.post(url,json={"path":str(ws),**kw})
        def get(url,**kw):return client.get(url,params={"path":str(ws),**kw})
        ok(post("/api/workspace",name="D2 explicit suggestion test"))
        ga,gb=body("Synthetic Galaxy A"),body("Synthetic Galaxy B")
        pa,pb=body("Synthetic A",ga["id"],"天体",celestial="行星"),body("Synthetic B",gb["id"],"天体",celestial="行星")
        ok(save(client,ws,[ga,gb,pa,pb]))
        def capture(title,text):
            return ok(client.post("/api/v1/capture",params={"path":str(ws)},headers={"Idempotency-Key":str(uuid4())},
                        json={"body":"# "+title+"\n\n"+text,"source":"synthetic-"+title}))
        def place(n,p):
            d=dict(planetId=p["id"],noteId=n["id"])
            q=ok(post("/api/v2/surface/place-preview",**d));ok(post("/api/v2/surface/place",**d,previewToken=q["previewToken"]))
        target=capture("Target","Independent synthetic target observation.")
        text="My own experiment measured a repeatable application of the target in regime X."
        source=capture("Source",text+" [target](note:"+target["id"]+")")
        place(source,pa);place(target,pb)
        run=ok(post(MAINT+"/scan/start",requestId=str(uuid4()),mode="full",batchSize=2,maxItems=30))
        for _ in range(100):
            state=ok(post(MAINT+"/state"))
            job=state.get("activeJob") or state.get("job") or (state.get("jobs") or [None])[0]
            if job and job.get("status") not in ("running","indexing"):break
            time.sleep(.12)
        else:raise AssertionError(("scan timed out",state))
        print("scan",job)
        rows=ok(post(S+"/query",kind="cross-domain-reference"))["items"]
        assert len(rows)==1,rows
        item=rows[0];uid=item["id"]
        assert item["canPreview"] and item["sourceVersions"][source["id"]]==source["expected_version"],item
        assert not ok(get(C3+"/relations"))["relations"]
        draft=dict(expectedRevision=item["revision"],relationKind="应用",claim="Independent synthetic result",
                   conditions="Regime X",noteId=source["id"],sourceVersion=source["expected_version"],
                   offset=source["body"].index(text),length=len(text),confirmOriginal=True)
        first=ok(post(S+"/"+uid+"/preview",**draft));assert not first["blocking"],first
        ignored=ok(post(S+"/"+uid+"/state",expectedRevision=item["revision"],action="ignore"))
        status(post(C3+"/"+first["proposalId"]+"/confirm",version=first["version"],requestKey=str(uuid4())),409)
        assert not ok(get(C3+"/relations"))["relations"]
        restored=ok(post(S+"/"+uid+"/state",expectedRevision=ignored["revision"],action="restore"))
        draft["expectedRevision"]=restored["revision"]
        p=ok(post(S+"/"+uid+"/preview",**draft));assert not p["blocking"],p
        key=str(uuid4())
        # Simulate local ledger acknowledgement failure after actual graph commit
        # using only the explicitly owned fixture DB. No graph DB tampering.
        local=list((home/"maintenance").glob("*.sqlite3"));assert len(local)==1,local
        with closing(sqlite3.connect(local[0],isolation_level=None)) as conn:
            conn.execute("""CREATE TRIGGER d2_fixture_ack_fault BEFORE UPDATE OF receipt_id ON d2_suggestions
                            WHEN NEW.status='reviewed' BEGIN SELECT RAISE(ABORT,'synthetic one-time ack fault'); END""")
        receipt=ok(post(C3+"/"+p["proposalId"]+"/confirm",version=p["version"],requestKey=key))
        with closing(sqlite3.connect(local[0],isolation_level=None)) as conn:
            assert conn.execute("SELECT status FROM d2_suggestions WHERE id=?",(uid,)).fetchone()[0]=="pending"
            conn.execute("DROP TRIGGER d2_fixture_ack_fault")
        repaired=ok(post(S+"/query",id=uid))["items"][0]
        assert repaired["changeId"]==receipt["changeId"] and repaired["status"]=="reviewed",repaired
        repeat=ok(post(C3+"/"+p["proposalId"]+"/confirm",version=p["version"],requestKey=key))
        assert receipt==repeat and receipt["changeId"]
        assert len(ok(get(C3+"/relations"))["relations"])==1
        current=ok(post(S+"/query",id=uid))["items"][0]
        assert current["changeId"]==receipt["changeId"] and current["status"]=="reviewed",current
        print("D2 actual ignore stale approval denied, C3 durable receipt and interrupted local ack repair idempotent",receipt["changeId"])
        # Create actual pending proof-review suggestion without changing source
        # versions: withdraw existing original evidence, run local inspection,
        # then repair the same formal relation by an ordinary C3 proof-only commit.
        edge=ok(get(C3+"/relations"))["relations"][0];rid=edge["id"];proof=edge["evidence"][0]
        def manual(ops):
            plan=ok(post(C3+"/preview",title="Explicit synthetic proof change",operations=ops))
            assert not plan["blocking"],plan
            return ok(post(C3+"/"+plan["proposalId"]+"/confirm",version=plan["version"],requestKey=str(uuid4())))
        manual([dict(id="withdraw",kind="evidence",action="withdraw",reason="Synthetic evidence withdrawal",evidence=dict(id=proof["id"],relationId=rid))])
        def scan():
            ok(post(MAINT+"/scan/start",requestId=str(uuid4()),mode="full",batchSize=2,maxItems=30))
            for _ in range(100):
                state=ok(post(MAINT+"/state"));j=state.get("activeJob") or state.get("job") or (state.get("jobs") or [None])[0]
                if j and j.get("status") not in ("running","indexing"):
                    assert j["status"]=="completed",j;return
                time.sleep(.12)
            raise AssertionError("scan timed out")
        scan()
        reviews=ok(post(S+"/query",kind="evidence-review",status="pending"))["items"]
        assert reviews,reviews
        review=reviews[0];before=review["revision"]
        fragment="Independent synthetic target observation."
        manual([dict(id="fresh",kind="evidence",action="attach",reason="Synthetic independent source",
                     evidence=dict(relationId=rid,noteId=target["id"],sourceVersion=target["expected_version"],
                                   offset=target["body"].index(fragment),length=len(fragment),claim=draft["claim"],
                                   conditions=draft["conditions"],method="original",stance="support"))])
        stale=post(S+"/"+review["id"]+"/preview",expectedRevision=before,claim=draft["claim"],conditions=draft["conditions"],
                   noteId=target["id"],sourceVersion=target["expected_version"],offset=target["body"].index(fragment),
                   length=len(fragment),confirmOriginal=True)
        status(stale,409)
        assert ok(get(C3+"/relations"))["relations"][0]["id"]==rid
        print("D2 proof-only change expires old evidence-review even with identical source versions")

if __name__=="__main__": main()

