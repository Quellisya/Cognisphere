"""Actual configured automatic local scan after a real edit across restart."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from time import monotonic,sleep
from b1_workspace_api import service,ok
from c3_approval_api import full
from d2_api_helpers import Maintenance
import json

def run():
    with TemporaryDirectory(prefix="d2-auto-smoke-") as temp:
        root=Path(temp).resolve()/"workspace";home=root.parent/"home"
        with service(home) as c:
            ok(c.post("/api/workspace",json={"name":"synthetic auto rule","path":str(root)}))
            m=Maintenance(c,root)
            assert m.state()["job"] is None and not m.state()["settings"]["autoEnabled"]
            m.settings(batch=1,cap=10,auto=True)
            assert m.state()["job"] is None
        with service(home) as c:
            m=Maintenance(c,root)
            assert m.state()["settings"]["autoEnabled"] and m.state()["job"] is None
            captured=ok(c.post("/api/v1/capture",params={"path":str(root)},headers={"Idempotency-Key":str(uuid4())},
                          json={"body":"# actual edit after restart\nsynthetic", "source":"synthetic"}))
            before=full(root);started=monotonic()
            while monotonic()-started<40:
                job=m.state()["job"]
                if job:break
                sleep(.25)
            else:raise AssertionError("configured journal-triggered local job not observed")
            result=m.wait(job["id"],lambda row:row["status"]=="completed",timeout=30)
            assert result["mode"]=="incremental" and result["affectedIds"]==[captured["id"]] and result["scanned"]==1,result
            assert full(root)==before and m.state()["usage"]=={"modelCalls":0,"onlineCalls":0,"cost":0}
            m.settings(batch=1,cap=10,auto=False)
            print(json.dumps({"explicitOptInAcrossRestart":True,"actualJournalEditId":captured["id"],"elapsedSec":monotonic()-started,"job":result,"formalUnchanged":True},ensure_ascii=False))
if __name__=="__main__":run()
