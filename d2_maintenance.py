"""D2: restartable, local-only, instance-scoped maintenance jobs.

Only the private catalog/workset/suggestion database is written here. The
formal knowledge store is read through the existing canonical services.
Every worker publication is fenced by an actual active profile, activation
epoch, generation, live source-journal token, and fixed item revision.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path
from threading import RLock, Event
from time import time, monotonic
from uuid import uuid4
import json
import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

import c3_changes
import d2_index
import d2_scanner
import d2_suggestions
import guide_api
import guide_scopes
import library_api
import notes


SCHEMA = """
CREATE TABLE IF NOT EXISTS d2_job (
 id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL, profile TEXT NOT NULL,
 mode TEXT NOT NULL, status TEXT NOT NULL, revision INTEGER NOT NULL,
 generation INTEGER NOT NULL, workset_revision TEXT, total INTEGER,
 batch_size INTEGER NOT NULL, max_items INTEGER NOT NULL, run_processed INTEGER NOT NULL,
 reason TEXT, created REAL NOT NULL, updated REAL NOT NULL);
CREATE INDEX IF NOT EXISTS d2_job_recent ON d2_job(created DESC);
CREATE TABLE IF NOT EXISTS d2_work_item (
 job_id TEXT NOT NULL, ordinal INTEGER NOT NULL, item_id TEXT NOT NULL,
 item_revision TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
 reason TEXT, origin_reason TEXT, PRIMARY KEY(job_id,ordinal), UNIQUE(job_id,item_id));
CREATE INDEX IF NOT EXISTS d2_pending ON d2_work_item(job_id,status,ordinal);
CREATE TABLE IF NOT EXISTS d2_settings (
 id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL,
 auto_enabled INTEGER NOT NULL, period_minutes INTEGER NOT NULL,
 batch_size INTEGER NOT NULL, max_items INTEGER NOT NULL, next_due REAL NOT NULL);
CREATE TABLE IF NOT EXISTS d2_req (
 request_id TEXT PRIMARY KEY, digest TEXT NOT NULL, job_id TEXT NOT NULL);
"""
ACTIVE = ("indexing", "running")
DEFAULT = (0, False, 30, 32, 10000, 0)
class Interrupted(Exception):
    pass

class CatalogChanged(Exception):
    pass

class Base(BaseModel):
    model_config=ConfigDict(extra="forbid")
    path:str=Field(min_length=1)

class Start(Base):
    requestId:str=Field(min_length=1,max_length=160)
    mode:Literal["full","incremental"]="incremental"
    batchSize:int|None=Field(default=None,ge=1,le=256)
    maxItems:int|None=Field(default=None,ge=1,le=100000)

class Control(Base):
    revision:int=Field(ge=1)
    requestId:str|None=Field(default=None,min_length=1,max_length=160)

class Settings(Base):
    revision:int=Field(ge=0)
    autoEnabled:bool
    periodMinutes:int=Field(ge=1,le=1440)
    batchSize:int=Field(ge=1,le=256)
    maxItemsPerRun:int=Field(ge=1,le=100000)


def fingerprint(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()

@contextmanager
def tx(conn):
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
        conn.commit()
    except BaseException:
        conn.rollback()
        raise

def canonical_locks():
    # Identical order to C3's authorized suggestion confirmation.
    from contextlib import ExitStack
    stack=ExitStack()
    for lock in (notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3_changes.LOCK):
        stack.enter_context(lock)
    return stack


class Service:
    def __init__(self,home,active_workspace,database,activation):
        self.home=Path(home);self.active=active_workspace;self.database=database;self.activation=activation
        self.lock=RLock()
        self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix="d2-local")
        self.workers={};self.closed=False
    def open(self,root):
        conn=d2_index.connect(self.home,root)
        conn.executescript(SCHEMA)
        if "origin_reason" not in {r[1] for r in conn.execute("PRAGMA table_info(d2_work_item)")}:
            conn.execute("ALTER TABLE d2_work_item ADD COLUMN origin_reason TEXT")
        return conn
    def scope(self,path=None):
        root=self.active(path)
        manifest=json.loads((root/"universe.json").read_text("utf8"))
        return root,guide_api.profile_id(root),manifest["id"],self.activation()
    def same(self,root,profile,epoch):
        try:
            current,identity,_,activation=self.scope(str(root))
            return current==root and identity==profile and activation==epoch
        except (HTTPException,OSError,KeyError,ValueError):
            return False
    def settings_row(self,conn):
        row=conn.execute("SELECT revision,auto_enabled,period_minutes,batch_size,max_items,next_due FROM d2_settings WHERE id=1").fetchone()
        return tuple(row) if row else DEFAULT
    def settings_dto(self,conn):
        rev,enabled,period,batch,maximum,_=self.settings_row(conn)
        return dict(revision=rev,autoEnabled=bool(enabled),periodMinutes=period,batchSize=batch,maxItemsPerRun=maximum,
                    localOnly=True,modelCallsAllowed=False,onlineBudget=0)
    def get(self,conn,job):
        return conn.execute("SELECT * FROM d2_job WHERE id=?",(job,)).fetchone()
    def dto(self,conn,row):
        if row is None:return None
        count={r[0]:r[1] for r in conn.execute("SELECT status,COUNT(*) FROM d2_work_item WHERE job_id=? GROUP BY status",(row["id"],))}
        total=row["total"]
        cursor=conn.execute("SELECT MIN(ordinal) FROM d2_work_item WHERE job_id=? AND status='pending'",(row["id"],)).fetchone()[0]
        processed=sum(count.get(k,0) for k in ("scanned","skipped","failed"))
        details={}
        if row["mode"]=="incremental" and total is not None:
            scope=conn.execute("SELECT item_id,origin_reason FROM d2_work_item WHERE job_id=? ORDER BY ordinal LIMIT 1000",(row["id"],)).fetchall()
            details=dict(affectedIds=[r[0] for r in scope],affectedReasons={r[0]:r[1] or "catalog-change" for r in scope},affectedTruncated=total>len(scope))
        for status,field in (("failed","failures"),("skipped","skippedReasons")):
            if count.get(status,0):details[field]=[dict(id=r[0],reason=r[1]) for r in conn.execute("SELECT item_id,reason FROM d2_work_item WHERE job_id=? AND status=? ORDER BY ordinal LIMIT 100",(row["id"],status))]
        return dict(id=row["id"],mode=row["mode"],status=row["status"],revision=row["revision"],generation=row["generation"],
            worksetRevision=row["workset_revision"],total=total,cursor=cursor if cursor is not None else (total or 0),processed=processed,
            scanned=count.get("scanned",0),skipped=count.get("skipped",0),failed=count.get("failed",0),
            pending=count.get("pending",0) if total is not None else None,unvisited=count.get("pending",0) if total is not None else None,
            batchSize=row["batch_size"],maxItems=row["max_items"],runProcessed=row["run_processed"],reason=row["reason"],
            createdAt=row["created"],updatedAt=row["updated"],modelCalls=0,**details)
    def stale_workers(self,conn,profile):
        # Cold process restart does not visit the old running workset. Recover
        # it as paused, with same ID and cursor, only on this profile.
        for r in conn.execute("SELECT id,generation FROM d2_job WHERE status IN ('indexing','running') AND profile=?",(profile,)).fetchall():
            if self.workers.get((profile,r["id"]),(None,))[0]!=r["generation"]:
                conn.execute("UPDATE d2_job SET status='paused',reason='interrupted',generation=generation+1,revision=revision+1,updated=? WHERE id=?",(time(),r["id"]))
    def response(self,conn,workspace,primary=None):
        rows=conn.execute("SELECT * FROM d2_job ORDER BY created DESC,id DESC LIMIT 20").fetchall()
        jobs=[self.dto(conn,row) for row in rows]
        active=next((j for j in jobs if j["status"] in (*ACTIVE,"paused")),None)
        target=self.dto(conn,self.get(conn,primary)) if primary else (jobs[0] if jobs else None)
        if target and not any(j["id"]==target["id"] for j in jobs):jobs.append(target)
        return dict(workspaceId=workspace,settings=self.settings_dto(conn),index=d2_index.snapshot(conn),
                    job=target,activeJob=active,jobs=jobs,usage=dict(modelCalls=0,onlineCalls=0,cost=0))
    def ensure_scope(self,root,profile,epoch):
        if not self.same(root,profile,epoch):raise HTTPException(409,"workspace changed")
    def state(self,path):
        root,profile,workspace,epoch=self.scope(path)
        with self.lock, closing(self.open(root)) as conn:
            with tx(conn):
                self.ensure_scope(root,profile,epoch)
                self.stale_workers(conn,profile)
            result=self.response(conn,workspace)
            self.ensure_scope(root,profile,epoch)
            return result
    def request(self,conn,uid,digest):
        if not uid:return False
        old=conn.execute("SELECT digest,job_id FROM d2_req WHERE request_id=?",(uid,)).fetchone()
        if old:
            if old[0]!=digest:raise HTTPException(409,"request id reused")
            return old[1]
        return None
    def remember(self,conn,uid,digest,job):
        if uid:conn.execute("INSERT INTO d2_req VALUES(?,?,?)",(uid,digest,job))
    def launch(self,root,profile,epoch,job,generation):
        if self.closed:raise HTTPException(409,"local service is stopping")
        key=(profile,job)
        stop=Event()
        previous=self.workers.get(key)
        if previous:previous[1].set()
        self.workers[key]=(generation,stop)
        self.pool.submit(self.work,root,profile,epoch,job,generation,stop)
    def start(self,path,data,*,auto_epoch=None):
        root,profile,workspace,epoch=self.scope(path)
        digest=fingerprint(["start",data.mode,data.batchSize,data.maxItems])
        with self.lock,closing(self.open(root)) as conn:
            with tx(conn):
                self.ensure_scope(root,profile,epoch);self.stale_workers(conn,profile)
                if auto_epoch is not None and (auto_epoch!=epoch or not self.settings_row(conn)[1]):raise HTTPException(409,"local rule changed")
                prior_id=self.request(conn,data.requestId,digest)
                if prior_id:return self.response(conn,workspace,primary=prior_id)
                if conn.execute("SELECT 1 FROM d2_job WHERE status IN ('indexing','running','paused') LIMIT 1").fetchone():
                    raise HTTPException(409,"resume or cancel the existing inspection")
                _,_,_,batch,maximum,_=self.settings_row(conn)
                limit=data.maxItems or maximum;batch=data.batchSize or batch
                job=str(uuid4());now=time()
                conn.execute("INSERT INTO d2_job VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (job,workspace,profile,data.mode,"indexing",1,1,None,None,batch,limit,0,None,now,now))
                self.remember(conn,data.requestId,digest,job)
            self.launch(root,profile,epoch,job,1)
            return self.response(conn,workspace,primary=job)
    def control(self,path,job,data,action):
        root,profile,workspace,epoch=self.scope(path)
        digest=fingerprint([action,job,data.revision])
        with self.lock,closing(self.open(root)) as conn:
            launch=False
            with tx(conn):
                self.ensure_scope(root,profile,epoch);self.stale_workers(conn,profile)
                prior_id=self.request(conn,data.requestId,digest)
                if prior_id:return self.response(conn,workspace,primary=prior_id)
                r=self.get(conn,job)
                if not r:raise HTTPException(404,"inspection not found")
                if r["revision"]!=data.revision:raise HTTPException(409,"inspection revision changed")
                status=r["status"];gen=r["generation"]+1
                if action=="pause" and status in ACTIVE:
                    target="paused";reason="user"
                elif action=="cancel" and status in (*ACTIVE,"paused","failed"):
                    target="cancelled";reason="user"
                elif action=="resume" and status in ("paused","failed"):
                    if conn.execute("SELECT 1 FROM d2_job WHERE id<>? AND status IN ('indexing','running','paused')",(job,)).fetchone():
                        raise HTTPException(409,"another inspection is active")
                    target="indexing";reason=None;launch=True
                else:raise HTTPException(409,"inspection action unavailable")
                batch,maximum,run=r["batch_size"],r["max_items"],r["run_processed"]
                if launch:
                    _,_,_,batch,maximum,_=self.settings_row(conn);run=0
                conn.execute("UPDATE d2_job SET status=?,reason=?,generation=?,revision=revision+1,batch_size=?,max_items=?,run_processed=?,updated=? WHERE id=?",
                    (target,reason,gen,batch,maximum,run,time(),job))
                self.remember(conn,data.requestId,digest,job)
            prior=self.workers.get((profile,job))
            if prior:prior[1].set()
            if launch:self.launch(root,profile,epoch,job,gen)
            return self.response(conn,workspace,primary=job)
    def settings(self,path,data):
        root,profile,workspace,epoch=self.scope(path)
        # An explicit automatic local rule persists its last real journal
        # token so edits immediately after enabling or reopening are not lost.
        # Canonical locks first, as on tick/publication and C3.
        with canonical_locks(),self.lock,closing(self.open(root)) as conn:
            self.ensure_scope(root,profile,epoch)
            rev,old_enabled,*_=self.settings_row(conn)
            if rev!=data.revision:raise HTTPException(409,"settings revision changed")
            observed=None
            if data.autoEnabled and not old_enabled:
                engine=self.database(root)
                try:observed=d2_index.live_change_token(self.home,root,engine)
                finally:engine.dispose()
            with tx(conn):
                self.ensure_scope(root,profile,epoch)
                conn.execute("INSERT OR REPLACE INTO d2_settings VALUES(1,?,?,?,?,?,?)",
                    (rev+1,int(data.autoEnabled),data.periodMinutes,data.batchSize,data.maxItemsPerRun,time()+data.periodMinutes*60 if data.autoEnabled else 0))
                if observed is not None:d2_index.set_meta(conn,"scheduleToken",observed)
            return self.response(conn,workspace)
    def worker_scope(self,root,profile,epoch,stop):
        if stop.is_set() or self.closed or not self.same(root,profile,epoch):raise Interrupted()
    def fence(self,conn,root,profile,epoch,job,gen,stop):
        self.worker_scope(root,profile,epoch,stop)
        row=self.get(conn,job)
        if not row or row["generation"]!=gen or row["status"] not in ACTIVE:raise Interrupted()
        return row
    def refresh(self,conn,root,engine,profile,epoch,stop):
        # The catalog publishes in one transaction; no job lock while parsing.
        # Reconcile if real journal or permission changes during index reads.
        # Never acquire canonical locks from inside the final SQLite write
        # transaction; after publication, recheck before any workset/scan.
        while True:
            self.worker_scope(root,profile,epoch,stop)
            before=d2_index.live_change_token(self.home,root,engine)
            def progress(info):
                self.worker_scope(root,profile,epoch,stop)
                if info.get("stage")!="before-commit" and d2_index.live_change_token(self.home,root,engine)!=before:
                    raise CatalogChanged()
            try:d2_index.refresh(conn,self.home,root,engine,on_progress=progress)
            except CatalogChanged:continue
            self.worker_scope(root,profile,epoch,stop)
            after=d2_index.live_change_token(self.home,root,engine)
            if after==before:return after
    def work(self,root,profile,epoch,job,gen,stop):
        engine=self.database(root)
        try:
            with closing(self.open(root)) as conn:
                journal_token=self.refresh(conn,root,engine,profile,epoch,stop)
                with self.lock,tx(conn):
                    row=self.fence(conn,root,profile,epoch,job,gen,stop)
                    if row["total"] is None:
                        # Materialize only the ordered, actual persistent
                        # manifest. No fictional denominator during indexing.
                        count=0
                        workset=sha256((row["mode"]+":"+d2_index.current_revision(conn)+"\n").encode())
                        for count,item in enumerate(d2_index.manifest(conn,row["mode"]),1):
                            workset.update((json.dumps([item["id"],item["revision"]],separators=(",",":"))+"\n").encode())
                            dirty=conn.execute("SELECT reason FROM d2_dirty WHERE item_id=?",(item["id"],)).fetchone() if row["mode"]=="incremental" else None
                            conn.execute("INSERT INTO d2_work_item(job_id,ordinal,item_id,item_revision,origin_reason) VALUES(?,?,?,?,?)",
                                         (job,count-1,item["id"],item["revision"],dirty[0] if dirty else None))
                        conn.execute("UPDATE d2_job SET total=?,workset_revision=? WHERE id=?",(count,workset.hexdigest(),job))
                    conn.execute("UPDATE d2_job SET status='running',revision=revision+1,updated=? WHERE id=?",(time(),job))
                while True:
                    self.worker_scope(root,profile,epoch,stop)
                    row=self.get(conn,job)
                    if not row or row["generation"]!=gen or row["status"]!="running":raise Interrupted()
                    left=row["max_items"]-row["run_processed"]
                    pending=conn.execute("SELECT * FROM d2_work_item WHERE job_id=? AND status='pending' ORDER BY ordinal LIMIT ?",(job,min(row["batch_size"],max(1,left)))).fetchall()
                    if not pending or left<=0:
                        with self.lock,tx(conn):
                            self.fence(conn,root,profile,epoch,job,gen,stop)
                            conn.execute("UPDATE d2_job SET status=?,reason=?,revision=revision+1,updated=? WHERE id=?",
                                         ("completed" if not pending else "paused",None if not pending else "budget",time(),job))
                        break
                    before=d2_index.live_change_token(self.home,root,engine)
                    if before!=journal_token:
                        journal_token=self.refresh(conn,root,engine,profile,epoch,stop)
                        continue
                    # Discover only with a read-only catalog and proof lookup.
                    # Work outside write lock so Pause/Cancel may fence late results.
                    lookup=d2_index.Lookup(conn,root,engine,home=self.home)
                    candidates=[]
                    for p in pending:
                        self.worker_scope(root,profile,epoch,stop)
                        item=d2_index.item(conn,p["item_id"])
                        if item is None:
                            result={"status":"skipped","reason":"removed","findings":[]}
                        elif item["revision"]!=p["item_revision"]:
                            result={"status":"skipped","reason":"source-changed","findings":[]}
                        else:
                            try:result=d2_scanner.scan_item(item,lookup)
                            except Exception:result={"status":"failed","reason":"scan-error","findings":[]}
                        candidates.append((p,result))
                    with canonical_locks(),self.lock,tx(conn):
                        self.fence(conn,root,profile,epoch,job,gen,stop)
                        # Product edit/policy/structure change during discovery
                        # discards the entire uncommitted batch, not old items.
                        if d2_index.live_change_token(self.home,root,engine)!=journal_token:continue
                        store=d2_suggestions.Store(root,engine,self.home,conn)
                        lookup=d2_index.Lookup(conn,root,engine,home=self.home)
                        written=0
                        for p,result in candidates:
                            self.worker_scope(root,profile,epoch,stop)
                            status=result.get("status");reason=result.get("reason")
                            if status not in ("scanned","skipped","failed"):
                                status="failed";reason="invalid-result"
                            item=d2_index.item(conn,p["item_id"])
                            current=bool(item and item["revision"]==p["item_revision"])
                            if item and not current:status="skipped";reason="source-changed"
                            conn.execute("SAVEPOINT d2_item")
                            try:
                                if current and status=="scanned":
                                    for f in result.get("findings",[]):store.ingest(f,lookup)
                                # A known unavailable/invalid source is a terminal visit at this exact revision;
                                # its restoration creates a fresh dirty revision, not endless retries.
                                stable_failure=current and status=="failed" and (item.get("kind")=="invalid" or bool(item.get("error")))
                                if (status!="failed" or stable_failure) and (current or (item is None and reason=="removed")):
                                    d2_index.ack_dirty(conn,p["item_id"],p["item_revision"])
                                conn.execute("RELEASE d2_item")
                            except Exception:
                                conn.execute("ROLLBACK TO d2_item");conn.execute("RELEASE d2_item")
                                status="failed";reason="suggestion-publication-error"
                            wrote=conn.execute("UPDATE d2_work_item SET status=?,reason=? WHERE job_id=? AND ordinal=? AND status='pending'",
                                               (status,reason,job,p["ordinal"])).rowcount
                            written+=wrote
                        self.fence(conn,root,profile,epoch,job,gen,stop)
                        conn.execute("UPDATE d2_job SET run_processed=run_processed+?,updated=? WHERE id=?",(written,time(),job))
        except Interrupted:
            self.finish_interrupted(root,profile,job,gen,"paused","workspace-or-process-interrupted")
        except Exception:
            self.finish_interrupted(root,profile,job,gen,"failed","local-inspection-error")
        finally:
            with self.lock:
                if self.workers.get((profile,job),(None,))[0]==gen:self.workers.pop((profile,job),None)
            engine.dispose()
    def finish_interrupted(self,root,profile,job,gen,status,reason):
        # Only a current-generation worker may mark its own job. Never open
        # a restored/replaced profile just to save an old cancellation.
        try:
            if guide_api.profile_id(root)!=profile:return
            with self.lock,closing(self.open(root)) as conn,tx(conn):
                conn.execute("UPDATE d2_job SET status=?,reason=?,generation=generation+1,revision=revision+1,updated=? WHERE id=? AND generation=? AND status IN ('indexing','running')",
                             (status,reason,time(),job,gen))
        except (OSError,ValueError,KeyError,sqlite3.Error):pass
    def tick(self):
        """No model/fee. Only explicitly enabled current profile may schedule an incremental job.
        Never resume a user-paused/failed job implicitly."""
        try:
            root,profile,workspace,epoch=self.scope()
            # Avoid creating any maintenance storage for an unopened profile.
            identity=library_api.instance_key(root)
            path=self.home/"maintenance"/f"{identity}.sqlite3"
            if not path.is_file():return
            with canonical_locks(),self.lock,closing(self.open(root)) as conn:
                self.stale_workers(conn,profile)
                _,enabled,period,batch,maximum,due=self.settings_row(conn)
                if not enabled:return
                if conn.execute("SELECT 1 FROM d2_job WHERE status IN ('indexing','running','paused','failed') LIMIT 1").fetchone():return
                engine=self.database(root)
                try:token=d2_index.live_change_token(self.home,root,engine)
                finally:engine.dispose()
                previous=d2_index.meta(conn,"scheduleToken")
                changed=previous is not None and previous!=token
                if time()<due and not changed:return
                self.ensure_scope(root,profile,epoch)
                with tx(conn):
                    conn.execute("UPDATE d2_settings SET next_due=? WHERE id=1",(time()+period*60,))
                    d2_index.set_meta(conn,"scheduleToken",token)
            self.start(str(root),Start(path=str(root),requestId=f"local-{uuid4()}",mode="incremental",batchSize=batch,maxItems=maximum),auto_epoch=epoch)
        except (HTTPException,OSError,ValueError,KeyError,sqlite3.Error):pass
    def shutdown(self):
        with self.lock:
            self.closed=True
            for _,stop in self.workers.values():stop.set()
        self.pool.shutdown(wait=True,cancel_futures=False)
    def routes(self,authorize):
        api=APIRouter(prefix="/api/v2/maintenance",dependencies=[Depends(authorize)])
        @api.post("/state")
        def state(data:Base):return self.state(data.path)
        @api.post("/scan/start")
        def start(data:Start):return self.start(data.path,data)
        @api.post("/scan/{job}/pause")
        def pause(job:str,data:Control):return self.control(data.path,job,data,"pause")
        @api.post("/scan/{job}/resume")
        def resume(job:str,data:Control):return self.control(data.path,job,data,"resume")
        @api.post("/scan/{job}/cancel")
        def cancel(job:str,data:Control):return self.control(data.path,job,data,"cancel")
        @api.post("/settings")
        def settings(data:Settings):return self.settings(data.path,data)
        return api
