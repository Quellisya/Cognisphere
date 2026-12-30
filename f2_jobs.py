"""One bounded F2 worker; only a complete, revalidated shadow generation is readable."""
from __future__ import annotations
import contextlib, os, secrets, sqlite3, tempfile, threading, time
from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import JSONResponse
import d2_index as d
import f2_index as f
import notes, library_api

class Invalidated(Exception): pass

def private_connection(path, readonly=False):
    if readonly:
        resolved=str(path.resolve())
        if os.name=="nt" and resolved.startswith(chr(92)*2+"?"+chr(92)):
            resolved=resolved[4:]
            if resolved.startswith("UNC"+chr(92)): raise ValueError("private index requires a local path")
        uri=Path(resolved).as_uri()+"?mode=ro&immutable=1"
        db=sqlite3.connect(uri,uri=True,timeout=1,isolation_level=None)
        db.execute("PRAGMA query_only=ON")
    else:
        db=sqlite3.connect(path,timeout=2,isolation_level=None)
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("PRAGMA secure_delete=ON")
    db.row_factory=sqlite3.Row
    return db

def key_for(home,root,engine,activation):
    return (str(Path(home).resolve()),str(Path(root).resolve()),tuple(activation()),d.live_change_token(home,root,engine))

class Job:
    def __init__(self,key,home,root,engine,activation,factory):
        self.key,self.home,self.root,self.engine,self.activation,self.factory=key,home,root,engine,activation,factory
        self.id=secrets.token_hex(16); self.cancel=threading.Event()
        self.phase="queued";self.failed=0.;self.ready=None;self.fence=None
    def check(self, physical=True):
        if self.cancel.is_set() or key_for(self.home,self.root,self.engine,self.activation)!=self.key: raise Invalidated()
        if physical and self.fence is not None and self.fence.changed(): raise Invalidated()
    def retire(self):
        self.cancel.set()
        if self.ready is not None and self.fence is not None:
            self.fence.close();self.fence=None
        self.ready=None

class Manager:
    def __init__(self):
        self.cv=threading.Condition();self.current=None;self.next=None;self.thread=None;self.closed=False
    def submit(self,key,home,root,engine,activation,factory,force=False):
        # Caller holds notes.lock. At most one running build and one replaceable pending job.
        with self.cv:
            j=self.current
            dirty=False
            if j and j.ready:
                try: dirty=j.fence.changed()
                except OSError: dirty=True
            if j and j.key==key and not j.cancel.is_set() and not dirty and not (force and j.ready):
                if not j.failed or time.monotonic()-j.failed<5: return j
            if j:j.retire()
            if self.closed:raise HTTPException(503,"Index service stopped")
            self.current=self.next=Job(key,home,root,engine,activation,factory)
            if self.thread is None:
                self.thread=threading.Thread(target=self.loop,daemon=True,name="F2-index-worker");self.thread.start()
            self.cv.notify_all();return self.current
    def close(self):
        with self.cv:
            self.closed=True
            if self.current:self.current.retire()
            self.next=None;self.cv.notify_all()
    def join(self,timeout=3):
        if self.thread and self.thread is not threading.current_thread():self.thread.join(timeout)
    def loop(self):
        while True:
            with self.cv:
                self.cv.wait_for(lambda:self.closed or self.next is not None)
                if self.closed:return
                j=self.next;self.next=None
            try:self.build(j)
            except Invalidated:j.cancel.set()
            except Exception:j.failed=time.monotonic();j.phase="failed"
            finally:
                if not j.ready and j.fence:
                    j.fence.close();j.fence=None
    def build(self,j):
        # Category consent is rechecked against the same locks used by actual note/policy writers
        # before each small bounded source batch. Long CPU/SQLite loops never own product locks.
        @contextlib.contextmanager
        def read_window():
            with notes.lock,library_api.LOCK:
                j.check();yield
        j.phase="indexing";j.check(False)
        folder=d._folder(j.root)
        j.fence=j.factory(folder)
        if j.fence.fd is None and not j.fence.handle:
            raise RuntimeError("native source fence unavailable; use full retrieval")
        scope=d.live_scope_revision(j.root,j.engine,j.home)
        graph=d.live_graph(j.home,j.root,j.engine)
        j.check()
        if graph["pending"]:raise Invalidated()
        private=d.c3.local_state_path(Path(j.home)/"maintenance"/"f2-generations"/(d.library.instance_key(Path(j.root))+".sqlite3"))
        private.parent.mkdir(parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(prefix="stage-",suffix=".sqlite3",dir=private.parent);os.close(fd)
        stage=Path(tmp)
        try:
            with contextlib.closing(private_connection(stage)) as db:
                if private.exists():
                    with contextlib.closing(private_connection(private,True)) as prev:
                        if d.meta(prev,"f2Format")!=1:raise ValueError("unexpected private generation")
                        if d.meta(prev,"f2Scope")==scope:
                            def cp(status,remaining,total):
                                if j.cancel.is_set():raise Invalidated()
                            prev.backup(db,pages=128,progress=cp)
                db.executescript(d.SCHEMA);f.install(db)
                db.set_progress_handler(lambda: int(j.cancel.is_set()),10000)
                def progress(info):
                    if j.cancel.is_set():raise Invalidated()
                    j.phase=info.get("phase","indexing")
                stats=d.refresh(db,j.home,j.root,j.engine,source_signal=True,parallel_import=os.getenv("COGNISPHERE_F2_SERIAL_IMPORT") != "1",
                                graph_snapshot=graph,read_window=read_window,on_progress=progress)
                graph["strictTargets"]={d.surface.resolve(uid,graph["aliases"]) for uid,path in db.execute(
                    "SELECT note_id,path FROM d2_file WHERE instr(path,?)>0",("严格本地",))
                    if uid and "严格本地" in Path(path).parts}
                d.set_meta(db,"f2Scope",scope);d.set_meta(db,"f2Format",1);d.set_meta(db,"f2Generation",j.id)
            with notes.lock,library_api.LOCK:
                j.check()
                with self.cv:
                    if self.closed or self.current is not j or j.cancel.is_set():raise Invalidated()
                    os.replace(stage,private)
                    j.ready=(private,graph,(d.digest([j.key,j.id]),stats["revision"]));j.phase="ready"
        finally:
            for owned in (stage,Path(tmp+"-journal"),Path(tmp+"-wal"),Path(tmp+"-shm")):
                try:owned.unlink(missing_ok=True)
                except OSError:pass

manager=Manager()

def response(j):
    if j.failed:raise HTTPException(503,"标题索引暂不可用，可稍后重试或使用原文检索。")
    return JSONResponse(status_code=202,headers={"Retry-After":"1","Cache-Control":"no-store"},
                        content={"state":"indexing","jobId":j.id,"phase":j.phase,"retryAfterMs":700})
