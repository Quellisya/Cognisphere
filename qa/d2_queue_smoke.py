"""D2 small independent real HTTP smoke, separate from the scale QA."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from b1_workspace_api import service,ok
from c3_approval_api import full
from d2_api_helpers import Maintenance
import json

def run():
    with TemporaryDirectory(prefix="d2-queue-smoke-") as temp:
        home,root=Path(temp).resolve()/"home",Path(temp).resolve()/"workspace"
        with service(home) as client:
            ok(client.post("/api/workspace",json={"path":str(root),"name":"synthetic queue smoke"}))
            api=Maintenance(client,root)
            zero=api.state()
            assert zero["job"] is None and zero["index"]["total"] is None and not zero["settings"]["autoEnabled"],zero
            entry=[]
            for i in range(9):
                entry.append(ok(client.post("/api/v1/capture",params={"path":str(root)},headers={"Idempotency-Key":str(uuid4())},
                               json={"body":f"# synthetic {i}\nindependent fixture", "source":f"synthetic {i}"})))
            before=full(root)
            api.settings(batch=2,cap=3)
            uid=str(uuid4())
            first=api.start("full",uid)
            same=api.start("full",uid)
            assert same["id"]==first["id"],(first,same)
            pause=api.wait(first["id"],lambda x:x["status"]=="paused")
            assert pause["processed"]==3 and pause["total"]==9 and pause["cursor"]==3 and pause["reason"]=="budget",pause
            assert full(root)==before
        with service(home) as client:
            api=Maintenance(client,root);cold=api.job(first["id"])
            reopened=full(root)
            assert cold["status"]=="paused" and cold["processed"]==3 and cold["worksetRevision"]==pause["worksetRevision"],cold
            api.settings(batch=2,cap=20)
            api.change(cold,"resume")
            done=api.wait(first["id"],lambda x:x["status"]=="completed")
            assert done["processed"]==done["scanned"]==done["total"]==9 and done["unvisited"]==0,done
            assert full(root)==reopened
            # An empty incremental inspection is honest about a zero workset.
            new=api.start("incremental")
            empty=api.wait(new["id"],lambda x:x["status"]=="completed")
            assert empty["total"]==empty["processed"]==0,empty
            replay=api.start("full",uid);assert replay["id"]==first["id"] and replay["worksetRevision"]==done["worksetRevision"]
            assert api.state()["job"]["id"]==new["id"]
            assert full(root)==reopened and api.state()["index"]["dirtyCount"]==0
            print(json.dumps({"zero":zero["index"],"paused":pause,"resumed":done,"empty":empty,"formalUnchanged":True},ensure_ascii=False))
if __name__=="__main__":run()
