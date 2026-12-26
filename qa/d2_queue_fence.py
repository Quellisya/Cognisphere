"""Exercise production scheduler's commit fence and lock order with an actual
authorized workspace; an event holds a real scanner result before publication.
No sleeps control worker behavior; the only injected seam delays publication.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
import json, sys, os
from sqlalchemy import create_engine,URL
from sqlalchemy.pool import NullPool
from fastapi import HTTPException
from b1_workspace_api import service,ok
from c3_approval_api import full
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import d2_maintenance as d2
import d2_scanner

def run():
    with TemporaryDirectory(prefix="d2-queue-fence-") as folder:
        folder=Path(folder).resolve();home=folder/"home";root=folder/"workspace"
        with service(home) as http:
            ok(http.post("/api/workspace",json={"path":str(root),"name":"synthetic concurrency fixture"}))
            ok(http.post("/api/v1/capture",params={"path":str(root)},headers={"Idempotency-Key":str(uuid4())},
                        json={"body":"# actual synthetic node\nproof", "source":"synthetic"}))
        before=full(root);current=home/"current.json"
        def active(expected=None):
            value=Path(json.loads(current.read_text("utf8"))["path"])
            if expected is not None and str(value)!=expected:raise HTTPException(409)
            return value
        def epoch():
            st=current.stat();return (st.st_ino,st.st_mtime_ns,st.st_ctime_ns)
        def change_marker(path):
            scratch=home/(str(uuid4())+".tmp")
            scratch.write_text(json.dumps({"path":str(path)}),"utf8");scratch.replace(current)
        def database(path):
            return create_engine(URL.create("sqlite",database=str(path/"database"/"cognisphere.db")),poolclass=NullPool)
        svc=d2.Service(home,active,database,epoch);p=str(root)
        original=d2_scanner.scan_item;entered=Event();release=Event()
        def gated(*args):
            result=original(*args)
            entered.set()
            if not release.wait(10):raise RuntimeError("gate timeout")
            return result
        d2_scanner.scan_item=gated
        def worker_finished(id,timeout=10):
            start=monotonic()
            while monotonic()-start<timeout:
                with svc.lock:
                    if not any(key[1]==id for key in svc.workers):return
                sleep(.02)
            raise AssertionError("worker failed to recover")
        try:
            svc.settings(p,d2.Settings(path=p,revision=0,autoEnabled=True,periodMinutes=60,batchSize=1,maxItemsPerRun=5))
            job=svc.start(p,d2.Start(path=p,mode="full",requestId=str(uuid4())))["job"]
            assert entered.wait(10)
            ready=svc.state(p)["job"];assert ready["status"]=="running" and ready["processed"]==0
            # In the actual active scan run scheduling tick and Pause concurrently.
            with ThreadPoolExecutor(max_workers=2) as pool:
                tick=pool.submit(svc.tick)
                pause=pool.submit(svc.control,p,job["id"],d2.Control(path=p,revision=ready["revision"]),"pause")
                stopped=pause.result(timeout=5)["job"];tick.result(timeout=5)
            assert stopped["status"]=="paused" and stopped["processed"]==0
            release.set();worker_finished(job["id"])
            after=svc.state(p)["job"];assert after==stopped,(after,stopped)
            # Resume the same workset. A true A -> B -> A marker replacement
            # during the next result invalidates the generation's activation.
            entered.clear();release.clear()
            svc.control(p,job["id"],d2.Control(path=p,revision=after["revision"]),"resume")
            assert entered.wait(10)
            change_marker(folder/"outside");change_marker(root)
            release.set();worker_finished(job["id"])
            interrupted=svc.state(p)["job"]
            assert interrupted["status"]=="paused" and interrupted["processed"]==0 and interrupted["worksetRevision"]==stopped["worksetRevision"]
            final=svc.control(p,job["id"],d2.Control(path=p,revision=interrupted["revision"]),"cancel")["job"]
            assert final["status"]=="cancelled" and final["processed"]==0 and final["unvisited"]==1
            assert full(root)==before
            print(json.dumps({"parallelTickPause":stopped,"lateDiscard":after,"workspaceABA":interrupted,"cancel":final,"formalUnchanged":True}))
        finally:
            release.set();d2_scanner.scan_item=original;svc.shutdown()
if __name__=="__main__":run()
