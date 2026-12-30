"""R17A: optional, local, explicitly approved bulk staging.

This module never publishes a managed generation, graph, assessment or source
write. An approved-staged job is a sealed candidate for a later publisher.
"""
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, time as day_time
from hashlib import sha256
import hmac
import json
from itertools import groupby, islice
import math
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import stat
from threading import Event, RLock, Thread, current_thread
from time import monotonic, time, sleep
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import Field

import f2_managed_index as m
import f2_managed_publish as publisher
import notes
import library_api as library
import provider_settings
from f2_compact_notes import read_bounded
from f2_summary_fence import CaptureFence, Invalidated, small_digest, identity as scope_identity

SCHEMA=1
MAX_ENTRIES=125_000
MAX_SCAN_BYTES=8*1024**3
MAX_STAGE_BYTES=2*1024**3
MAX_SECONDS=300
MIN_FREE=10*1024**3
BATCH=128
CAPTURE_READERS=8
MAX_RETAINED_JOBS=64
PARSER=m.digest(Path(notes.__file__).read_bytes())
META="CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL)"
SEEN="CREATE TABLE seen(source_id TEXT PRIMARY KEY,version TEXT NOT NULL,ordinal INTEGER NOT NULL UNIQUE)"
ROWS=("CREATE TABLE rows(source_id TEXT PRIMARY KEY,managed_id TEXT NOT NULL UNIQUE,bucket INTEGER NOT NULL,"
      "action TEXT NOT NULL,title TEXT NOT NULL,version TEXT NOT NULL,digest TEXT NOT NULL,"
      "sealed_digest TEXT NOT NULL,raw BLOB NOT NULL)")
TREE="CREATE TABLE tree(level INTEGER NOT NULL,bucket INTEGER NOT NULL,digest TEXT NOT NULL,PRIMARY KEY(level,bucket))"
INDEX="CREATE INDEX by_bucket ON rows(bucket,source_id)"
COLS="source_id,managed_id,bucket,action,title,version,digest,sealed_digest"
TABLES=sorted([("meta",META),("seen",SEEN),("rows",ROWS),("tree",TREE)])
OBJECTS=sorted([("index","by_bucket",INDEX),("index","sqlite_autoindex_meta_1",None),
    ("index","sqlite_autoindex_seen_1",None),("index","sqlite_autoindex_seen_2",None),("index","sqlite_autoindex_rows_1",None),
    ("index","sqlite_autoindex_rows_2",None),("index","sqlite_autoindex_tree_1",None)],key=lambda x:x[1])
TERMINAL={"cancelled","failed","published"}
APPROVED={"verifying","approved-staged"}
# One active capture slot across all Service instances/scopes in this
# process. Cancellation retires authority immediately, but it must not
# permit another reader pool until every old native read has joined.
_capture_slot_lock=RLock()
_capture_owner=None

def reserve_capture(owner,job):
    global _capture_owner
    with _capture_slot_lock:
        if _capture_owner is not None:reject(409,{"code":"managed-bulk-capture-retiring","message":"上一个批量捕获仍在运行或回收，请稍后重试。"})
        _capture_owner=(owner,job)

def release_capture(owner,job):
    global _capture_owner
    with _capture_slot_lock:
        if _capture_owner==(owner,job):_capture_owner=None


def reject(code=409,detail="Bulk managed stage unavailable or changed"):
    m.reject(code,detail)

def mkdir(p):
    p=m.plain(p,exists=False)
    if not p.exists():p.mkdir(mode=0o700)
    return m.plain(p)

def stamp_digest(stamp):return m.digest(m.encoded(stamp))

def entry_stream(folder,deadline):
    """Enumerate complete source tree including non-md entries for the bound."""
    count=0;queue=[folder]
    while queue:
        base=queue.pop();m.plain(base)
        with os.scandir(base) as scan:
            for e in scan:
                count+=1
                if count>MAX_ENTRIES or monotonic()>=deadline:reject(409,"Bulk census entry or time bound exceeded")
                p=Path(e.path);st=e.stat(follow_symlinks=False)
                if e.is_symlink() or getattr(st,"st_file_attributes",0)&0x400:reject(409,"Redirected source entry")
                if stat.S_ISDIR(st.st_mode):
                    queue.append(p);yield p,None
                elif p.suffix.casefold()==".md":
                    st=p.lstat()
                    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:reject(409,"Unsupported or linked source")
                    yield p,st
                else:yield p,None


def prepare_source(path,st,folder,action,registered,deadline):
    """Pure bounded read/parse/protect; never touches the writer or authority.

    Small regular sources use the stronger existing actual-handle/raw proof
    once, rather than reopen and parse them twice.  Oversize/empty sources
    still use the original bounded census parser.  They may identify skipped
    sources, never supply a selected body unless a proven small raw exists.
    """
    if monotonic()>=deadline:reject(409,"Bulk capture timeout")
    if st is None:return None
    if st.st_size>16*1024*1024:reject(409,"Bulk source byte bound exceeded")
    if 0<st.st_size<=m.MAX_BODY:
        raw=m.file_raw(path,folder)
        if len(raw)!=st.st_size:reject(409,"Source length changed during capture")
        n=notes.parse_note(raw)
    else:
        raw=None;n=read_bounded(path,folder,16*1024*1024)
    if n is None:return None
    sid=m.canonical_id(n["id"]);version=m.hash_value(n["expected_version"])
    old=registered.get(sid)
    if action=="import" and old is not None or action=="refresh" and (old is None or old[1]!="active"):
        return sid,version,None
    if raw is None:reject(409,"Selected source exceeds snapshot body bound")
    sealed=provider_settings.protect(raw);title=m.seal_title(library.title(n))
    if monotonic()>=deadline:reject(409,"Bulk capture timeout")
    return sid,version,(title,m.digest(raw),m.digest(sealed),sealed)


def source_results(readers,batch,folder,action,registered,deadline):
    """Preserve the census order; at most 8 submitted tasks, one writer.
    Larger than 256 KiB census reads run singly after draining the queue.
    No source watcher, mutable registration, ledger or SQLite object crosses
    to a reader.  On exception cancel queued work; the outer executor scope
    joins every running read before a fence can be closed or preview sealed.
    """
    pending=deque()
    def take():
        st,future=pending.popleft()
        try:return st,future.result(timeout=max(0,deadline-monotonic()))
        except FutureTimeout:reject(409,"Bulk capture timeout")
    try:
        for path,st in batch:
            if st is None or not 0<st.st_size<=m.MAX_BODY:
                while pending:yield take()
                yield st,prepare_source(path,st,folder,action,registered,deadline)
            else:
                pending.append((st,readers.submit(prepare_source,path,st,folder,action,registered,deadline)))
                if len(pending)>=CAPTURE_READERS:yield take()
        while pending:yield take()
    finally:
        for _,future in pending:future.cancel()


class MarkerFence:
    """Focused Windows native watch for current.json, not our staging writes.

    Start before CaptureFence baseline. ReadDirectoryChangesW's handle-owned
    queue covers notifications between re-arming; overflow/loss/invalid
    records fail closed. No filesystem writes or journal access.
    """
    def __init__(self,home):
        import ctypes as c
        from ctypes import wintypes as w
        self.c=c;self.w=w;self.handle=None;self.event=None;self.pending=False
        k=c.WinDLL("kernel32",use_last_error=True);self.k=k
        class Overlapped(c.Structure):
            _fields_=[("Internal",c.c_size_t),("InternalHigh",c.c_size_t),("Offset",w.DWORD),
                      ("OffsetHigh",w.DWORD),("hEvent",w.HANDLE)]
        def fn(name,restype,*args):
            f=getattr(k,name);f.restype=restype;f.argtypes=args;return f
        self.open=fn("CreateFileW",w.HANDLE,w.LPCWSTR,w.DWORD,w.DWORD,w.LPVOID,w.DWORD,w.DWORD,w.HANDLE)
        self.close_handle=fn("CloseHandle",w.BOOL,w.HANDLE)
        self.create_event=fn("CreateEventW",w.HANDLE,w.LPVOID,w.BOOL,w.BOOL,w.LPCWSTR)
        self.reset_event=fn("ResetEvent",w.BOOL,w.HANDLE)
        self.wait=fn("WaitForSingleObject",w.DWORD,w.HANDLE,w.DWORD)
        self.read=fn("ReadDirectoryChangesW",w.BOOL,w.HANDLE,w.LPVOID,w.DWORD,w.BOOL,w.DWORD,c.POINTER(w.DWORD),c.POINTER(Overlapped),w.LPVOID)
        self.result=fn("GetOverlappedResult",w.BOOL,w.HANDLE,c.POINTER(Overlapped),c.POINTER(w.DWORD),w.BOOL)
        self.cancel=fn("CancelIoEx",w.BOOL,w.HANDLE,c.POINTER(Overlapped))
        self.buffer=c.create_string_buffer(32*1024)
        self.over=Overlapped()
        try:
            self.handle=self.open(str(m.plain(home)),1,7,None,3,0x42000000,None)
            if not self.handle or self.handle==c.c_void_p(-1).value:
                self.handle=None;raise OSError("marker watch open failed")
            self.event=self.create_event(None,True,False,None)
            if not self.event:raise OSError("marker event unavailable")
            self.over.hEvent=self.event;self.arm()
        except BaseException:self.close();raise
    def arm(self):
        if not self.reset_event(self.event):raise OSError("marker event reset failed")
        self.over.Internal=0;self.over.InternalHigh=0;self.over.Offset=0;self.over.OffsetHigh=0
        if not self.read(self.handle,self.buffer,len(self.buffer),False,0x5f,None,self.c.byref(self.over),None):
            raise OSError("marker notification unavailable")
        self.pending=True
    def changed(self):
        import struct
        if not self.handle or not self.pending:raise OSError("marker notification lost")
        for _ in range(128):
            wait=self.wait(self.event,0)
            if wait==258:return False
            if wait!=0:raise OSError("marker notification wait failed")
            n=self.w.DWORD()
            if not self.result(self.handle,self.c.byref(self.over),self.c.byref(n),False):raise OSError("marker notification overflow or lost")
            self.pending=False
            if not 0<n.value<=len(self.buffer):raise OSError("marker notification overflow")
            raw=self.buffer.raw[:n.value];off=0
            while True:
                if off+12>len(raw):raise OSError("malformed marker notification")
                nxt,action,length=struct.unpack_from("<III",raw,off)
                if not 1<=action<=5 or length%2 or off+12+length>len(raw):raise OSError("malformed marker notification")
                name=raw[off+12:off+12+length].decode("utf-16-le")
                if name.casefold()=="current.json":return True
                if nxt==0:break
                if nxt<12+length or nxt%4 or off+nxt>=len(raw):raise OSError("malformed marker notification")
                off+=nxt
            self.arm()
        raise OSError("marker notification traffic exceeded bound")
    def close(self):
        if self.handle:
            if self.pending:
                self.cancel(self.handle,self.c.byref(self.over))
                # Completion/cancellation must finish before buffer is freed.
                n=self.w.DWORD()
                self.result(self.handle,self.c.byref(self.over),self.c.byref(n),True)
                self.pending=False
            self.close_handle(self.handle);self.handle=None
        if self.event:self.close_handle(self.event);self.event=None

class WarmScope:
    """Non-authoritative metadata preparation, never a source proof.

    A fresh Windows directory can emit deferred LAST_WRITE notifications on
    first metadata enumeration. Do not filter them out of the authoritative
    source watcher. Before opening that watcher, discard one bounded metadata
    walk, while holding the original activation and non-source scope fence.
    """
    def __init__(self,root,db,policies,activation,active,home,expiry,deadline):
        self.root=m.plain(root);self.folder=m.plain(root/"knowledge");self.db_path=m.plain(db,regular=True)
        self.policies=tuple(policies);self.activation=activation;self.active=active
        self.expiry=expiry;self.deadline=deadline;self.marker=None;self.db=None
        self.started=time();self.started_mono=monotonic()
        try:
            self.marker=MarkerFence(home)
            self.opened=scope_identity(self.db_path)
            self.db=sqlite3.connect(self.db_path.as_uri()+"?mode=ro",uri=True,timeout=.1,isolation_level=None)
            self.db.execute("PRAGMA query_only=ON")
            if scope_identity(self.db_path)!=self.opened:raise Invalidated("warmup database changed during open")
            self.baseline=self.token();self.check()
        except BaseException:self.close();raise

    def token(self):
        if Path(self.active(str(self.root))).resolve()!=self.root:raise Invalidated("warmup workspace changed")
        if self.db.in_transaction or scope_identity(self.db_path)!=self.opened:raise Invalidated("warmup database changed")
        manifest=small_digest(self.root/"universe.json")
        if manifest is None:raise Invalidated("warmup manifest missing")
        return (tuple(self.activation()),scope_identity(self.root),scope_identity(self.folder),scope_identity(self.db_path),
                self.db.execute("PRAGMA data_version").fetchone()[0],manifest,tuple(small_digest(p) for p in self.policies))

    def check(self):
        if monotonic()>=self.deadline:reject(409,"Bulk metadata preparation timeout")
        now=time()
        if not math.isfinite(now) or now>=self.expiry or abs((now-self.started)-(monotonic()-self.started_mono))>1:raise Invalidated("warmup clock or boundary changed")
        if self.marker is None or self.marker.changed():raise Invalidated("warmup activation changed")
        if self.token()!=self.baseline or self.marker.changed():raise Invalidated("warmup scope changed")

    def handoff(self,fence):
        # Real CaptureFence has already opened its own source/DB handle.
        # Recheck the original same-connection data_version and uninterrupted
        # marker before transfer, then the real fence before any source read.
        self.check()
        fence.marker=self.marker;self.marker=None
        fence.check()

    def close(self):
        try:
            if self.marker is not None:self.marker.close();self.marker=None
        finally:
            if self.db is not None:self.db.close();self.db=None


def warmup_metadata(prep,deadline,tick):
    """At most one metadata-only walk under the original total deadline.

    Discard every entry immediately. No open/parse of Markdown, retained
    pathname list, stage row, candidate count, approval or authority.
    """
    prep.check()
    for i,_ in enumerate(entry_stream(prep.folder,deadline),1):
        if i%BATCH==0:prep.check()
        if i%(BATCH*8)==0:tick()
    # Let deferred directory metadata notifications from this discarded walk
    # settle before subscribing the fresh authoritative source watcher.
    # No source is trusted or opened in this bounded preparation interval.
    sleep(.15);prep.check();tick()


def capture_fence(root,db,policies,activation,active,home,expiry):
    marker=MarkerFence(home);fence=None
    try:
        fence=CaptureFence(root,db,policies,activation,active,expires_at=expiry)
        fence.marker=marker
        fence.check()
        return fence
    except BaseException:
        if fence is not None:fence.close()
        else:marker.close()
        raise

class BulkScope(m.Scope):
    scopeToken:str=Field(min_length=64,max_length=64)
class Start(BulkScope):
    generation:str
    expectedRevision:int=Field(ge=0)
    action:Literal["import","refresh"]
    selection:Literal["all"]
class JobAction(BulkScope):
    jobId:str
class Approval(JobAction):
    generation:str
    expectedRevision:int=Field(ge=0)
    manifestDigest:str
class Resume(Approval):pass

class Ledger:
    def __init__(self,home,s):
        self.home=home;self.store=s
        self.jobs=home/"managed-bulk-jobs"/s.key
        self.path=home/"managed-bulk-authority"/(s.key+".dpapi")
        self.high=home/"managed-bulk-highwater"/(s.key+".dpapi")

    def _protected(self,path):
        if path.parent.exists():m.plain(path.parent)
        if not path.exists():return None
        return json.loads(provider_settings.protect(m.bounded(path,128*1024),True))

    def read(self):
        high=self._protected(self.high);j=self._protected(self.path)
        if high is None and j is None:
            if self.jobs.exists():reject(409,"Bulk authority missing; recovery required")
            return None
        if high is not None and j is not None and high.get("pending") is True and isinstance(high.get("finalPublication"),dict):
            target=high["finalPublication"]
            # Only a final publication transition, independently proved by the
            # committed managed anchor, can recover a pending bulk ledger.
            if high.get("schema")!=SCHEMA or high.get("scope")!=self.store.key or high.get("binding")!=self.store.binding:reject()
            if target.get("state")!="published" or target.get("scope")!=self.store.key or target.get("binding")!=self.store.binding or high.get("stateDigest")!=m.digest(m.encoded(target)):reject()
            if (target.get("jobId"),target.get("stateRevision"))!=(high.get("jobId"),high.get("stateRevision")):reject()
            old_ok=(j.get("state")=="publishing" and j.get("jobId")==target["jobId"] and j.get("stateRevision")==target["stateRevision"]-1 and m.digest(m.encoded(j))==high.get("priorDigest"))
            new_ok=(m.digest(m.encoded(j))==high["stateDigest"])
            a=self.store.anchor()
            if not (old_ok or new_ok) or not publisher.publication_matches(a,target):reject()
            with self.store.connection(a):pass
            if old_ok:self.store._write_protected(self.path,target)
            final={k:high[k] for k in ("schema","scope","binding","jobId","stateRevision","stateDigest")}
            self.store._write_protected(self.high,final|dict(pending=False))
            high=final|dict(pending=False);j=target
        if high is None or j is None or high.get("pending") is not False:
            reject(409,"Bulk high-water missing or interrupted; recovery required")
        for x in (high,j):
            if x.get("schema")!=SCHEMA or x.get("scope")!=self.store.key or x.get("binding")!=self.store.binding:
                reject(409,"Bulk authority instance changed")
        m.canonical_id(j["jobId"]);m.canonical_id(j["generation"])
        if j.get("state") not in ("capturing","preview-ready","verifying","approved-staged","publishing","published","cancelled","failed"):
            reject()
        if type(j.get("stateRevision")) is not int or j["stateRevision"]<1 or (high.get("jobId"),high.get("stateRevision"))!=(j["jobId"],j["stateRevision"]) or high.get("stateDigest")!=m.digest(m.encoded(j)):
            reject(409,"Bulk ledger rollback or state mismatch")
        return j

    def write(self,j):
        # All callers hold the same cross-process HOME mutex. Independent
        # high-water prevents replay of one old valid job ledger after cancel.
        current=self.read();rev=current["stateRevision"] if current is not None else 0
        if j.get("stateRevision",0)!=rev:reject(409,"Bulk job state changed")
        if current is not None and current["jobId"]!=j["jobId"] and (current["state"] not in TERMINAL or j["state"]!="capturing"):
            reject(409,"Bulk job replacement not allowed")
        record=dict(j);record["stateRevision"]=rev+1
        header=dict(schema=SCHEMA,scope=self.store.key,binding=self.store.binding,jobId=j["jobId"],stateRevision=rev+1)
        pending=header|dict(pending=True,priorDigest=m.digest(m.encoded(current)) if current is not None else None)
        if record["state"]=="published":
            if current is None or current["state"]!="publishing" or current["jobId"]!=j["jobId"] or not publisher.publication_matches(self.store.anchor(),record):reject()
            pending.update(finalPublication=record,stateDigest=m.digest(m.encoded(record)))
        self.store._write_protected(self.high,pending)
        self.store._write_protected(self.path,record)
        self.store._write_protected(self.high,header|dict(pending=False,stateDigest=m.digest(m.encoded(record))))
        j["stateRevision"]=rev+1
    def stage_path(self,j):
        uid=m.canonical_id(j["jobId"])
        return self.jobs/uid/"stage.sqlite"

    def make_stage(self,j):
        # Durable pending ledger already exists; no implicit reset if crash.
        mkdir(self.jobs.parent);mkdir(self.jobs)
        folder=self.jobs/j["jobId"];folder.mkdir(mode=0o700)
        p=folder/"stage.sqlite";fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        with closing(sqlite3.connect(p)) as db,db:
            db.execute("PRAGMA journal_mode=DELETE");db.execute("PRAGMA synchronous=FULL")
            for sql in (META,SEEN,ROWS,TREE,INDEX):db.execute(sql)
            db.execute("INSERT INTO meta VALUES('binding',?)",(m.encoded(stage_binding(j)).decode(),))
        return m.identity(p)

def stage_binding(j):
    return {k:j[k] for k in ("jobId","scope","binding","stampDigest","generation","baseRevision","baseRoot","action","selection")}

@contextmanager
def stage_connection(p,j,*,write=False,sealed=False):
    p=m.plain(p,regular=True)
    if m.identity(p)!=j.get("stageIdentity"):reject(409,"Bulk stage replaced")
    with closing(sqlite3.connect(p.as_uri()+("?mode=rw" if write else "?mode=ro"),uri=True,timeout=.2,isolation_level=None)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if not write:db.execute("PRAGMA query_only=ON")
        else:db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            if db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()!=TABLES:reject()
            if db.execute("SELECT type,name,sql FROM sqlite_master WHERE type!='table' ORDER BY name").fetchall()!=OBJECTS:reject()
            if db.execute("SELECT value FROM meta WHERE key='binding'").fetchall()!=[(m.encoded(stage_binding(j)).decode(),)]:reject()
            if sealed:
                if j["manifest"].get("parser")!=PARSER:reject(409,"Bulk stage parser version changed")
                if db.execute("SELECT value FROM meta WHERE key='sealed'").fetchall()!=[(m.encoded(j["manifest"]).decode(),)]:reject()
                if m.digest(m.encoded(j["manifest"]))!=j["manifestDigest"] or m.node(db,16,0)!=j["manifest"]["rowRoot"]:reject()
            baseline=db.execute("PRAGMA data_version").fetchone()[0]
            yield db
            if m.identity(p)!=j["stageIdentity"]:reject()
            db.execute("COMMIT")
            if not write and db.execute("PRAGMA data_version").fetchone()[0]!=baseline:reject()
        except BaseException:
            if db.in_transaction:db.execute("ROLLBACK")
            raise

def row_leaf(rows):
    return m.digest(b"bulk-row-v1\0"+m.encoded(rows)) if rows else m.EMPTY[0]

def rows_for_bucket(db,b):
    rows=db.execute("SELECT "+COLS+" FROM rows WHERE bucket=? ORDER BY source_id LIMIT ?",(b,m.BUCKET_ROWS+1)).fetchall()
    return validated_bucket_rows(rows,b)

def validated_bucket_rows(rows,b):
    if len(rows)>m.BUCKET_ROWS:reject(409,"Bulk bucket bound exceeded")
    for r in rows:
        if m.bucket(r[0])!=b or r[2]!=b or r[3] not in ("import","refresh") or not isinstance(r[4],str) or len(r[4])>4096:reject()
        m.canonical_id(r[1])
        for h in r[5:8]:m.hash_value(h)
        if r[5]!=r[6]:reject()
    return rows

def verify_bucket(db,root,b):
    rows=rows_for_bucket(db,b);value=row_leaf(rows)
    if value!=m.node(db,0,b):reject()
    for level in range(16):
        sib=m.node(db,level,b^1)
        value=m.branch(sib,value) if b&1 else m.branch(value,sib)
        b//=2
        if value!=m.node(db,level+1,b):reject()
    if value!=root:reject()
    return rows

def build_tree(db,deadline):
    """Bottom-up once, no full verify_all per batch. Bounded 2^16 leaves."""
    leaves={}
    # One ordered index cursor instead of one SQL round-trip per nonempty bucket.
    # SQL contains no raw payload; materialize at most one capped bucket plus lookahead.
    ordered=db.execute("SELECT "+COLS+" FROM rows ORDER BY bucket,source_id")
    for b,group in groupby(ordered,key=lambda row:row[2]):
        if monotonic()>=deadline:reject(409,"Bulk tree construction timeout")
        if type(b) is not int or not 0<=b<65536:reject()
        rows=list(islice(group,m.BUCKET_ROWS+1))
        value=row_leaf(validated_bucket_rows(rows,b))
        if value!=m.EMPTY[0]:leaves[b]=value
    db.execute("DELETE FROM tree")
    cur=leaves
    for level in range(17):
        if monotonic()>=deadline:reject(409,"Bulk tree construction timeout")
        db.executemany("INSERT INTO tree VALUES(?,?,?)",((level,b,h) for b,h in cur.items()))
        if level<16:
            cur={b:m.branch(cur.get(b*2,m.EMPTY[level]),cur.get(b*2+1,m.EMPTY[level])) for b in {x//2 for x in cur}}
    return cur.get(0,m.EMPTY[16])

def census_digest(db,deadline=None,tick=None):
    h=sha256(b"bulk-census-v1\0");count=0
    for uid,version in db.execute("SELECT source_id,version FROM seen ORDER BY source_id"):
        m.canonical_id(uid);m.hash_value(version)
        h.update(m.encoded([uid,version])+b"\n");count+=1
        if count% BATCH==0:
            if deadline is not None and monotonic()>=deadline:reject(409,"Bulk verification timeout")
            if tick is not None:tick()
    return h.hexdigest(),count

def capture_record(h,ordinal,sid,version,row):
    h.update(m.encoded([ordinal,sid,version,row])+b"\n")

def captured_digest(db,deadline=None,tick=None):
    # Independent capture stream order, not a re-signing of a possibly altered
    # database. Compare against the in-memory digest of actual source reads.
    h=sha256(b"bulk-capture-v1\0");count=0
    query=("SELECT seen.ordinal,seen.source_id,seen.version,rows."+COLS.replace(",",",rows.")+
           " FROM seen LEFT JOIN rows USING(source_id) ORDER BY seen.ordinal")
    for record in db.execute(query):
        ordinal,sid,version,*row=record
        if ordinal!=count:reject(409,"Bulk captured order changed")
        capture_record(h,ordinal,sid,version,None if row[0] is None else tuple(row));count+=1
        if count%BATCH==0:
            if deadline is not None and monotonic()>=deadline:reject(409,"Bulk captured digest timeout")
            if tick is not None:tick()
    return h.hexdigest(),count

def public(j,*,state=None,reason=None):
    keys=("jobId","state","action","selection","generation","baseRevision","entries","scanned","selected","skipped","sourceBytes","stageBytes","verified")
    out={k:j[k] for k in keys}
    if state is not None:out["state"]=state
    for k in ("manifestDigest","approvalReceiptId","reason","publicationProcessed","publicationTotal"):
        if j.get(k) is not None:out[k]=j[k]
    if out["state"]=="published":
        for k in ("publishedGeneration","publishedRevision","publicationReceiptId"):
            out[k]=j[k]
    if reason is not None:out["reason"]=reason
    out.update(authority=False,promotionAvailable=out["state"]=="approved-staged")
    return out

class Service:
    def __init__(self,index):
        self.index=index;self.home=index.home
        self.instance=str(uuid4());self.lock=RLock();self.fences={};self.workers={};self.stop=False
        self.cursor_key=secrets.token_bytes(32)

    def scope(self,d,*,token=True):
        root,stamp,s,db,policies=self.index.context(d)
        if token:self.index.check_scope_token(stamp,d.scopeToken)
        return root,stamp,s,db,policies,Ledger(self.home,s)

    def same_base(self,j,stamp,s):
        a=s.anchor()
        return (a is not None and a["enabled"] and
                (a["generation"],a["revision"],a["root"])==(j["generation"],j["baseRevision"],j["baseRoot"]) and
                stamp_digest(stamp)==j["stampDigest"])

    def exact(self,j,stamp,s):
        if not self.same_base(j,stamp,s):reject(409,"Bulk base or active scope changed")

    def thread_alive(self,job):
        with self.lock:
            t=self.workers.get(job)
            return t is not None and t.is_alive()

    def view(self,j,stamp,s,ledger):
        if j["state"] in ("publishing","published"):
            same_scope=stamp_digest(stamp)==j["stampDigest"]
            high=s.authority()
            if high is not None and high.get("pending"):
                try:publisher.exact_pending(s,j)
                except Exception:return public(j,state="recovery-required",reason="unmatched-pending-authority")
                return public(j,state="recovery-required",reason="publication-interrupted")|dict(recoveryAvailable=same_scope and (j["owner"]!=self.instance or not self.thread_alive(j["jobId"])))
            a=s.anchor()
            if publisher.publication_matches(a,j):
                with s.connection(a):pass
                if j["state"]!="published":
                    j.update(state="published",publishedGeneration=j["targetGeneration"],publishedRevision=j["baseRevision"]+1)
                    ledger.write(j)
                return public(j)|dict(authority=same_scope and a["enabled"] and (a["generation"],a["revision"])==(j["targetGeneration"],j["baseRevision"]+1))
            if j["state"]=="published":return public(j)
            if not self.same_base(j,stamp,s):return public(j,state="stale",reason="base-or-active-scope-changed")
            if j["owner"]!=self.instance or not self.thread_alive(j["jobId"]):
                return public(j,state="publish-paused",reason="publication-worker-unavailable")
            return public(j)
        if not self.same_base(j,stamp,s) and j["state"] not in TERMINAL:
            return public(j,state="stale",reason="base-or-active-scope-changed")
        state=j["state"]
        if state in ("capturing","preview-ready"):
            with self.lock:fence=self.fences.get(j["jobId"])
            if j["owner"]!=self.instance or (state=="capturing" and not self.thread_alive(j["jobId"])) or (state=="preview-ready" and fence is None):
                return public(j,state="stale",reason="live-capture-owner-unavailable")
            if state=="preview-ready":
                if time()-j["previewAt"]>300:return public(j,state="stale",reason="live-preview-expired")
                try:fence.check()
                except Invalidated:return public(j,state="stale",reason="live-source-changed")
        if state in ("preview-ready","verifying","approved-staged"):
            try:
                with stage_connection(ledger.stage_path(j),j,sealed=True):pass
            except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,HTTPException):
                return public(j,state="stale",reason="sealed-stage-unavailable")
        if state=="verifying" and (j["owner"]!=self.instance or not self.thread_alive(j["jobId"])):
            return public(j,state="approved-paused",reason="verification-worker-unavailable")
        return public(j)

    def status(self,d):
        with self.index.guard():
            _,stamp,s,_,_,ledger=self.scope(d)
            j=ledger.read()
            return {"job":None if j is None else self.view(j,stamp,s,ledger)}

    def spawn(self,job,target,d):
        # Do not run any native work before Thread.start has actually returned
        # successfully. If it raises after creating a thread, the empty target
        # still retires, without racing the caller's durable failure handling.
        launch=Event();admitted=False
        def run():
            try:
                launch.wait()
                if admitted:target(d,job)
            finally:
                with self.lock:
                    if self.workers.get(job) is current_thread():self.workers.pop(job,None)
        with self.lock:
            t=None
            try:
                t=Thread(target=run,daemon=True,name="managed-bulk-"+job[:8])
                self.workers[job]=t;t.start()
                admitted=True
            except BaseException:
                if t is not None and self.workers.get(job) is t:self.workers.pop(job,None)
                raise
            finally:launch.set()

    def start(self,d):
        with self.index.guard():
            root,stamp,s,_,_,ledger=self.scope(d);a=s.anchor()
            if a is None or not a["enabled"] or (d.generation,d.expectedRevision)!=(a["generation"],a["revision"]):reject()
            old=ledger.read()
            if old is not None and old["state"] not in TERMINAL:reject(409,"Cancel current bulk job before starting another")
            if ledger.jobs.exists():
                m.plain(ledger.jobs);count=0
                for child in ledger.jobs.iterdir():
                    m.canonical_id(child.name);m.plain(child)
                    if not child.is_dir():reject()
                    count+=1
                    if count>=MAX_RETAINED_JOBS:reject(409,"Bulk retained-stage limit; explicit cleanup required")
            if shutil.disk_usage(self.home).free<MIN_FREE+64*1024**2:reject(507,"Insufficient stage disk reserve")
            # One active job pointer per scope; pending record written before stage.
            j=dict(schema=SCHEMA,scope=s.key,binding=s.binding,stampDigest=stamp_digest(stamp),jobId=str(uuid4()),
                   generation=a["generation"],baseRevision=a["revision"],baseRoot=a["root"],action=d.action,
                   selection=d.selection,state="capturing",owner=self.instance,started=time(),stateRevision=old["stateRevision"] if old is not None else 0,
                   entries=0,scanned=0,selected=0,skipped=0,sourceBytes=0,stageBytes=0,verified=0)
            stage=ledger.stage_path(j)
            prospective=publisher.publication_path(stage,{"attempt":"00000000-0000-0000-0000-000000000000","publicationPathVersion":publisher.PATH_VERSION})
            publisher.preflight_paths(s,stage,prospective,(ledger.path,ledger.high))
            # Admission precedes every durable write. Do not hold the
            # module slot lock during native I/O or the index guard.
            reserve_capture(self.instance,j["jobId"])
            try:
                ledger.write(j)
                try:j["stageIdentity"]=ledger.make_stage(j);ledger.write(j)
                except BaseException:
                    j["state"]="failed";j["reason"]="stage-creation-failed";ledger.write(j);raise
                try:self.spawn(j["jobId"],self.capture,d)
                except BaseException:
                    # We still hold the index guard, and the launch gate
                    # ensures no capture target has touched this ledger.
                    j["state"]="failed";j["reason"]="capture-worker-start-failed";ledger.write(j);raise
            except BaseException:
                release_capture(self.instance,j["jobId"]);raise
            return {"job":public(j)}

    def current_job(self,d,job,allowed,*,owner=False,token=False):
        root,stamp,s,db,policies,ledger=self.scope(d,token=token);j=ledger.read()
        if j is None or j["jobId"]!=job or j["state"] not in allowed or (owner and j["owner"]!=self.instance):reject()
        self.exact(j,stamp,s)
        if self.stop:reject(409,"Bulk worker stopping")
        return root,stamp,s,db,policies,ledger,j

    def capture_checkpoint(self,d,job,counts,fence):
        with self.index.guard():
            _,_,_,_,_,ledger,j=self.current_job(d,job,{"capturing"},owner=True)
            fence.check()
            if shutil.disk_usage(self.home).free<MIN_FREE:reject(507,"Stage disk reserve reached")
            if ledger.stage_path(j).stat().st_size>MAX_STAGE_BYTES:reject(507,"Stage storage bound exceeded")
            j.update(counts);ledger.write(j)

    def fail(self,d,job,reason,*,include_staged=False):
        # Do not override cancel, ownership transfer, or another job.
        try:
            with self.index.guard():
                _,_,_,_,_,ledger=self.scope(d,token=False);j=ledger.read()
                if j is not None and j["jobId"]==job and j["owner"]==self.instance and (j["state"] in ("capturing","verifying") or include_staged and j["state"]=="approved-staged"):
                    j["state"]="failed";j["reason"]=reason;ledger.write(j)
        except Exception:pass

    def close_fence(self,job):
        with self.lock:fence=self.fences.pop(job,None)
        if fence is not None:fence.close()

    def capture(self,d,job):
        fence=None;prep=None;kept=False
        try:
            deadline=monotonic()+MAX_SECONDS
            with self.index.guard():
                root,stamp,s,dbpath,policies,ledger,j=self.current_job(d,job,{"capturing"},owner=True)
                a=s.anchor();registered={};mids=set()
                with s.connection(a) as db:
                    for r in m.verified_all_rows(db,a):
                        registered[r[1]]=(r[0],r[6]);mids.add(r[0])
                expiry=datetime.combine(datetime.now().date()+timedelta(days=1),day_time()).timestamp()
                prep=WarmScope(root,dbpath,policies,self.index.activation,self.index.active,self.home,expiry,deadline)
            def warm_tick():
                with self.index.guard():
                    self.current_job(d,job,{"capturing"},owner=True)
            # No source proof or stage writes during preparation. Under the
            # same job and uninterrupted scope/marker, start a fresh native
            # authoritative source fence only after the discarded walk.
            warmup_metadata(prep,deadline,warm_tick)
            with self.index.guard():
                self.current_job(d,job,{"capturing"},owner=True)
                prep.check()
                fence=CaptureFence(root,dbpath,policies,self.index.activation,self.index.active,expires_at=expiry)
                prep.handoff(fence);prep.close();prep=None
            counts=dict(entries=0,scanned=0,selected=0,skipped=0,sourceBytes=0,stageBytes=0,verified=0)
            selected_refresh=set();stage=ledger.stage_path(j);capture_hash=sha256(b"bulk-capture-v1\0");ordinal=0
            with ThreadPoolExecutor(max_workers=CAPTURE_READERS,thread_name_prefix="managed-source") as readers:
                for batch in batches(entry_stream(fence.folder,deadline),BATCH):
                    fence.check()
                    if shutil.disk_usage(self.home).free<MIN_FREE+64*1024**2:reject(507,"Stage disk reserve reached")
                    # Reject the whole batch before scheduling source reads if
                    # its metadata exceeds the existing authoritative bound.
                    sizes=[st.st_size for _,st in batch if st is not None]
                    if any(size>16*1024*1024 for size in sizes) or counts["sourceBytes"]+sum(sizes)>MAX_SCAN_BYTES:
                        reject(409,"Bulk source byte bound exceeded")
                    with stage_connection(stage,j,write=True) as db:
                        for st,item in source_results(readers,batch,fence.folder,d.action,registered,deadline):
                            counts["entries"]+=1
                            if monotonic()>=deadline:reject(409,"Bulk capture timeout")
                            if st is None:continue
                            counts["scanned"]+=1;counts["sourceBytes"]+=st.st_size
                            if item is None:continue
                            sid,version,payload=item
                            try:db.execute("INSERT INTO seen VALUES(?,?,?)",(sid,version,ordinal))
                            except sqlite3.IntegrityError:reject(409,"Duplicate source note ID anywhere in census")
                            if payload is None:
                                counts["skipped"]+=1;capture_record(capture_hash,ordinal,sid,version,None);ordinal+=1;continue
                            if d.action=="refresh":
                                mid=registered[sid][0];selected_refresh.add(sid)
                            else:
                                mid=str(uuid4())
                                if mid in mids or mid==sid:reject(409,"Managed ID collision")
                                mids.add(mid)
                            title,raw_digest,sealed_digest,sealed=payload
                            counts["stageBytes"]+=len(sealed)+len(title.encode("ascii"))
                            if counts["stageBytes"]>MAX_STAGE_BYTES:reject(507,"Bulk stage byte bound exceeded")
                            row=(sid,mid,m.bucket(sid),d.action,title,version,raw_digest,sealed_digest)
                            db.execute("INSERT INTO rows VALUES(?,?,?,?,?,?,?,?,?)",(*row,sealed))
                            capture_record(capture_hash,ordinal,sid,version,row);ordinal+=1
                            counts["selected"]+=1
                        fence.check()
                    self.capture_checkpoint(d,job,counts,fence)
            if d.action=="refresh" and selected_refresh!={sid for sid,(_,state) in registered.items() if state=="active"}:
                reject(409,"A registered active source is missing; refresh aborted")
            if counts["selected"]==0:reject(409,"No source changes selected for bulk scope")
            # Seal complete staged membership and full source identity census.
            if shutil.disk_usage(self.home).free<MIN_FREE+64*1024**2:reject(507,"Stage disk reserve reached")
            with stage_connection(stage,j,write=True) as db:
                if captured_digest(db,deadline)!=(capture_hash.hexdigest(),ordinal):reject(409,"Bulk staged capture was altered before seal")
                row_root=build_tree(db,deadline)
                census,nseen=census_digest(db,deadline)
                if db.execute("SELECT COUNT(*) FROM rows").fetchone()[0]!=counts["selected"]:reject()
                manifest=dict(schema=SCHEMA,parser=PARSER,**stage_binding(j),**counts,rowRoot=row_root,
                              censusDigest=census,sourceIdentityCount=nseen,captureDigest=capture_hash.hexdigest())
                db.execute("INSERT INTO meta VALUES('sealed',?)",(m.encoded(manifest).decode(),))
                fence.check()
            with self.index.guard():
                _,_,_,_,_,ledger,current=self.current_job(d,job,{"capturing"},owner=True)
                fence.check()
                if stage.stat().st_size>MAX_STAGE_BYTES or shutil.disk_usage(self.home).free<MIN_FREE:reject(507)
                current.update(counts);current["manifest"]=manifest;current["manifestDigest"]=m.digest(m.encoded(manifest))
                current["state"]="preview-ready";current["previewAt"]=time()
                with stage_connection(stage,current,sealed=True):pass
                with self.lock:self.fences[job]=fence
                ledger.write(current);kept=True
                # The bounded executor has fully joined and stage is sealed.
                # The preview owner retains only its native fence, not a
                # reader pool; another authorized scope may start capture.
                release_capture(self.instance,job)
            # Keep original native-watch owner thread alive until the preview
            # is consumed/cancelled/expired; Windows can retire outstanding
            # directory notification I/O when the issuing thread exits.
            until=monotonic()+300
            while not self.stop and monotonic()<until:
                with self.lock:
                    if self.fences.get(job) is not fence:break
                sleep(.05)
            with self.lock:still_owned=self.fences.get(job) is fence
            if still_owned:self.close_fence(job)
        except HTTPException as exc:self.fail(d,job,exc.detail if isinstance(exc.detail,str) else "capture-rejected")
        except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,Invalidated,RuntimeError):
            self.fail(d,job,"capture-invalidated-or-unavailable")
        finally:
            try:
                if prep is not None:prep.close()
                if fence is not None and not kept:
                    fence.close()
                if not kept:
                    with self.lock:self.fences.pop(job,None)
            finally:
                # Executor context has joined all already-submitted native
                # I/O before this point. An old owner cannot release a slot
                # acquired by a later job (e.g. after a sealed preview).
                release_capture(self.instance,job)

    def approve(self,d):
        with self.index.guard():
            _,stamp,s,_,_,ledger,j=self.current_job(d,m.canonical_id(d.jobId),{"preview-ready"},owner=True,token=True)
            if (d.generation,d.expectedRevision,d.manifestDigest)!=(j["generation"],j["baseRevision"],j["manifestDigest"]):reject()
            with self.lock:fence=self.fences.get(j["jobId"])
            if fence is None or time()-j["previewAt"]>300:reject(409,"Bulk preview expired; recapture required")
            fence.check()
            with stage_connection(ledger.stage_path(j),j,sealed=True):pass
            fence.check();self.exact(j,stamp,s)
            # One explicit durable approval for the immutable candidate. No
            # external source file is opened after this state transition.
            j.update(state="verifying",approvalReceiptId=str(uuid4()),approvedAt=time(),
                     approvalManifestDigest=j["manifestDigest"],verified=0)
            ledger.write(j)
            self.close_fence(j["jobId"])
            self.spawn(j["jobId"],self.verify,d)
            return {"job":public(j)}

    def resume(self,d):
        with self.index.guard():
            _,stamp,s,_,_,ledger=self.scope(d);j=ledger.read()
            if j is not None and j["state"]=="publishing":
                self.check_publication_tuple(d,j,stamp)
                if j["owner"]==self.instance and self.thread_alive(j["jobId"]):reject(409,"Publication worker already running")
                if not (s.authority() or {}).get("pending") and publisher.publication_matches(s.anchor(),j):
                    return {"job":self.view(j,stamp,s,ledger)}
                descriptor=publisher.exact_pending(s,j)
                if descriptor is None:
                    self.exact(j,stamp,s);j["attempt"]=str(uuid4());j["publicationProcessed"]=0
                    j["publicationPathVersion"]=publisher.PATH_VERSION
                    stage=ledger.stage_path(j)
                    publisher.preflight_paths(s,stage,publisher.publication_path(stage,j),(ledger.path,ledger.high))
                j["owner"]=self.instance;ledger.write(j)
                self.spawn(j["jobId"],self.publish_worker,d)
                return {"job":public(j)}

            _,_,_,_,_,ledger,j=self.current_job(d,m.canonical_id(d.jobId),{"verifying"},token=True)
            if (d.generation,d.expectedRevision,d.manifestDigest)!=(j["generation"],j["baseRevision"],j.get("approvalManifestDigest")) or not j.get("approvalReceiptId"):reject()
            if j["owner"]==self.instance and self.thread_alive(j["jobId"]):reject(409,"Verification worker already running")
            with stage_connection(ledger.stage_path(j),j,sealed=True):pass
            # Transfer worker lease; old peer stops at next guarded read batch.
            j["owner"]=self.instance;j["verified"]=0;ledger.write(j)
            self.spawn(j["jobId"],self.verify,d)
            return {"job":public(j)}

    def check_publication_tuple(self,d,j,stamp):
        if stamp_digest(stamp)!=j["stampDigest"] or (m.canonical_id(d.jobId),d.generation,d.expectedRevision,d.manifestDigest)!=(j["jobId"],j["generation"],j["baseRevision"],j["approvalManifestDigest"]) or j["manifestDigest"]!=j["approvalManifestDigest"] or not j.get("approvalReceiptId"):reject()
    def publish(self,d):
        with self.index.guard():
            _,stamp,s,_,_,ledger,j=self.current_job(d,m.canonical_id(d.jobId),{"approved-staged"},token=True)
            self.check_publication_tuple(d,j,stamp)
            with stage_connection(ledger.stage_path(j),j,sealed=True):pass
            a=s.anchor()
            if j["action"]=="import" and a["retainedCount"]+j["selected"]>m.MAX_RETAINED:reject(409,"Managed retained capacity exceeded")
            publisher.bound(ledger.stage_path(j))
            j.update(state="publishing",owner=self.instance,publishAt=time(),publishIntentId=str(uuid4()),
                targetGeneration=str(uuid4()),publicationReceiptId=str(uuid4()),attempt=str(uuid4()),
                publicationPathVersion=publisher.PATH_VERSION,publicationProcessed=0,publicationTotal=a["retainedCount"]+j["selected"])
            stage=ledger.stage_path(j)
            publisher.preflight_paths(s,stage,publisher.publication_path(stage,j),(ledger.path,ledger.high))
            ledger.write(j)
            self.spawn(j["jobId"],self.publish_worker,d)
            return {"job":public(j)}
    def publish_checkpoint(self,d,job,count):
        with self.index.guard():
            _,_,_,_,_,ledger,j=self.current_job(d,job,{"publishing"},owner=True)
            j["publicationProcessed"]=count;ledger.write(j)
    def publish_worker(self,d,job):
        try:
            with self.index.guard():
                _,stamp,s,_,_,ledger=self.scope(d,token=False);j=ledger.read()
                if j is None or j["jobId"]!=job or j["state"]!="publishing" or j["owner"]!=self.instance:reject()
                self.check_publication_tuple(d,j,stamp)
                p=publisher.publication_path(ledger.stage_path(j),j)
                desc=publisher.exact_pending(s,j)
                if desc is not None:
                    target=publisher.install(s,j,p,desc)
                    self.index.recheck(d,stamp)
                    j.update(state="published",publishedGeneration=target["generation"],publishedRevision=target["revision"],publicationProcessed=j["publicationTotal"])
                    ledger.write(j);return
                self.exact(j,stamp,s);a=s.anchor()
                # Bound abandoned candidate files; never remove a prior attempt.
                if sum(1 for f in p.parent.iterdir() if f.name.startswith("publish-"))>=4:reject(409,"Publication attempt retention limit")
            # Do not hold global mutex for complete copy/verification.
            with stage_connection(ledger.stage_path(j),j,sealed=True) as stage:
                with m.process_guard(self.home,role="ManagedPublicationRead",wait_ms=0),s.connection(a) as old:
                    target=publisher.create(p,old,stage,a,j,__import__(__name__),lambda count:self.publish_checkpoint(d,job,count))
                # Read back the exact successor under a native immutable handle
                # before writing any durable commit intent.
                with publisher.sealed_file(p,target["dbIdentity"]) as digest:
                    publisher.verify_target(p,target)
                    with self.index.guard():
                        _,stamp,s,_,_,ledger,current=self.current_job(d,job,{"publishing"},owner=True)
                        self.check_publication_tuple(d,current,stamp)
                        if current["attempt"]!=j["attempt"] or not stage.in_transaction:reject()
                        if s.anchor()!=a:reject()
                        publisher.pending(s,current,a,target,digest)
                        publisher.install(s,current,p,publisher.exact_pending(s,current),held_digest=digest)
                        self.index.recheck(d,stamp)
                        current.update(state="published",publishedGeneration=target["generation"],publishedRevision=target["revision"],publicationProcessed=current["publicationTotal"])
                        ledger.write(current)
        except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,HTTPException,Invalidated,RuntimeError) as exc:
            # A pending high-water is NEVER overwritten or retired on failure.
            # A committed target may need only idempotent job-ledger reconciliation.
            try:
                with self.index.guard():
                    _,stamp,s,_,_,ledger=self.scope(d,token=False);j=ledger.read()
                    if j is None or j["jobId"]!=job or j["owner"]!=self.instance or j["state"]!="publishing":return
                    high=s.authority()
                    if high is not None and high.get("pending"):return
                    if publisher.publication_matches(s.anchor(),j):return
                    j["state"]="failed";j["reason"]=exc.detail if isinstance(exc,HTTPException) and isinstance(exc.detail,str) else "publication-verification-unavailable";ledger.write(j)
            except Exception:pass
    def recovery_scope(self,d):
        with self.index.guard():
            _,stamp,s,_,_=self.index.context(d)
            high=s.authority()
            if high is None or not high.get("pending") or not isinstance(high.get("publication"),dict):reject()
            return {"scopeToken":self.index.scope_token(stamp)}
    def verification_checkpoint(self,d,job,count):
        with self.index.guard():
            _,_,_,_,_,ledger,j=self.current_job(d,job,{"verifying"},owner=True)
            j["verified"]=count;ledger.write(j)

    def verify(self,d,job):
        try:
            deadline=monotonic()+MAX_SECONDS
            with self.index.guard():
                _,_,_,_,_,ledger,j=self.current_job(d,job,{"verifying"},owner=True)
                if j.get("approvalManifestDigest")!=j.get("manifestDigest") or not j.get("approvalReceiptId"):reject()
            count=0;stage=ledger.stage_path(j);manifest=j["manifest"]
            with stage_connection(stage,j,sealed=True) as db:
                if captured_digest(db,deadline,lambda:self.verification_checkpoint(d,job,count))!=(manifest["captureDigest"],manifest["sourceIdentityCount"]):reject()
                census,nseen=census_digest(db,deadline,lambda:self.verification_checkpoint(d,job,count))
                if (census,nseen)!=(manifest["censusDigest"],manifest["sourceIdentityCount"]):reject()
                for b in m.bucket_iter(db,manifest["rowRoot"],0):
                    if monotonic()>=deadline:reject(409,"Bulk sealed verification timeout")
                    for r in verify_bucket(db,manifest["rowRoot"],b):
                        sid,mid,_,action,title,version,digest,seal_digest=r
                        rawrow=db.execute("SELECT CASE WHEN length(raw)<=? THEN raw END FROM rows WHERE source_id=?",(m.MAX_SEALED,sid)).fetchone()
                        if rawrow is None or not isinstance(rawrow[0],bytes) or m.digest(rawrow[0])!=seal_digest:reject()
                        raw=provider_settings.protect(rawrow[0],True)
                        if len(raw)>m.MAX_BODY or m.digest(raw)!=digest:reject()
                        n=notes.parse_note(raw)
                        if n is None or n["id"]!=sid or n["expected_version"]!=version or library.title(n)!=m.open_title(title) or action!=j["action"]:reject()
                        if db.execute("SELECT version FROM seen WHERE source_id=?",(sid,)).fetchone()!=(version,):reject()
                        count+=1
                        if count%BATCH==0:self.verification_checkpoint(d,job,count)
                if count!=manifest["selected"] or db.execute("SELECT COUNT(*) FROM rows").fetchone()[0]!=count:reject()
                # Keep the same readonly SQLite transaction and data_version
                # through final ledger publication. No window for a different
                # committed raw row between verification and the verified claim.
                with self.index.guard():
                    _,_,_,_,_,ledger,current=self.current_job(d,job,{"verifying"},owner=True)
                    if not db.in_transaction or m.identity(stage)!=current["stageIdentity"] or (current["manifestDigest"],current["approvalReceiptId"])!=(j["manifestDigest"],j["approvalReceiptId"]):reject()
                    current.update(state="approved-staged",verified=count,verifiedAt=time())
                    ledger.write(current)
            # stage_connection rechecks data_version after COMMIT; if it fails
            # even immediately after final transition, retire that same claim.
        except HTTPException as exc:self.fail(d,job,exc.detail if isinstance(exc.detail,str) else "verification-rejected",include_staged=True)
        except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,Invalidated,RuntimeError):
            self.fail(d,job,"sealed-verification-unavailable",include_staged=True)

    def cancel(self,d):
        with self.index.guard():
            _,_,_,_,_,ledger=self.scope(d);j=ledger.read()
            if j is None or j["jobId"]!=m.canonical_id(d.jobId) or j["state"] in TERMINAL:reject()
            if j["state"]=="publishing":
                high=ledger.store.authority()
                if high is not None and high.get("pending"):reject(409,"Publication commit already started")
                if publisher.publication_matches(ledger.store.anchor(),j):reject(409,"Publication already committed")
            j["state"]="cancelled";j["reason"]="owner-cancelled";j["cancelledAt"]=time();ledger.write(j)
            self.close_fence(j["jobId"])
            return {"job":public(j)}

    def cursor(self,j,last):
        raw=m.encoded([j["scope"],j["jobId"],j["manifestDigest"],last])
        from base64 import urlsafe_b64encode
        return urlsafe_b64encode(raw+hmac.digest(self.cursor_key,raw,"sha256")).decode().rstrip("=")

    def decode_cursor(self,j,after):
        from base64 import urlsafe_b64decode
        if len(after)>512:reject()
        raw=urlsafe_b64decode(after+"="*((-len(after))%4));body,mac=raw[:-32],raw[-32:]
        if not hmac.compare_digest(mac,hmac.digest(self.cursor_key,body,"sha256")):reject()
        scope,job,digest,last=json.loads(body)
        if (scope,job,digest)!=(j["scope"],j["jobId"],j["manifestDigest"]):reject()
        return m.canonical_id(last)

    def manifest(self,d,job,limit,after):
        with self.index.guard():
            _,stamp,s,_,_,ledger=self.scope(d);j=ledger.read()
            if j is None or j["jobId"]!=m.canonical_id(job) or j["state"] not in ("preview-ready","verifying","approved-staged"):reject()
            self.exact(j,stamp,s)
            if j["state"]=="preview-ready":
                with self.lock:fence=self.fences.get(job)
                if j["owner"]!=self.instance or fence is None or time()-j["previewAt"]>300:reject()
                fence.check()
            last=self.decode_cursor(j,after) if after is not None else None;result=[]
            with stage_connection(ledger.stage_path(j),j,sealed=True) as db:
                for b in m.bucket_iter(db,j["manifest"]["rowRoot"],m.bucket(last) if last else 0):
                    for r in verify_bucket(db,j["manifest"]["rowRoot"],b):
                        if last is not None and r[0]<=last:continue
                        result.append(dict(sourceNoteId=r[0],managedId=r[1],action=r[3],title=m.open_title(r[4]),version=r[5],digest=r[6]))
                        if len(result)>limit:break
                    if len(result)>limit:break
                if j["state"]=="preview-ready":fence.check()
            self.index.recheck(d,stamp)
            return dict(jobId=job,manifestDigest=j["manifestDigest"],generation=j["generation"],baseRevision=j["baseRevision"],
                        items=result[:limit],nextCursor=self.cursor(j,result[limit-1]["sourceNoteId"]) if len(result)>limit else None)

    def shutdown(self):
        self.stop=True
        with self.lock:jobs=list(self.fences)
        for job in jobs:self.close_fence(job)

def batches(iterator,n):
    batch=[]
    for x in iterator:
        batch.append(x)
        if len(batch)>=n:yield batch;batch=[]
    if batch:yield batch

def router(index,authorize):
    api=APIRouter(prefix="/api/v2/managed-index/bulk");service=Service(index)
    api.add_event_handler("shutdown",service.shutdown)
    def response(call):
        try:return JSONResponse(call(),headers={"Cache-Control":"no-store"})
        except HTTPException as exc:raise HTTPException(exc.status_code,exc.detail,headers={"Cache-Control":"no-store"}) from None
        except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,Invalidated,RuntimeError):reject()
    def auth(request,origin,x_session):
        if not x_session:reject(401)
        authorize(origin=origin or f"{request.url.scheme}://{request.url.netloc}",x_session=x_session)
    @api.get("/status")
    def status(request:Request,path:str,workspaceId:str,scopeToken:str,profileInstanceId:str|None=None,scopeId:str="universe",
               origin:str|None=Header(None),x_session:str|None=Header(None)):
        return response(lambda:(auth(request,origin,x_session),service.status(BulkScope(path=path,workspaceId=workspaceId,scopeToken=scopeToken,profileInstanceId=profileInstanceId,scopeId=scopeId)))[1])
    @api.get("/manifest")
    def manifest(request:Request,path:str,workspaceId:str,scopeToken:str,jobId:str,profileInstanceId:str|None=None,scopeId:str="universe",
                 limit:int=25,after:str|None=None,origin:str|None=Header(None),x_session:str|None=Header(None)):
        if not 1<=limit<=50:reject(422)
        return response(lambda:(auth(request,origin,x_session),service.manifest(BulkScope(path=path,workspaceId=workspaceId,scopeToken=scopeToken,profileInstanceId=profileInstanceId,scopeId=scopeId),jobId,limit,after))[1])
    @api.post("/start",dependencies=[Depends(authorize)])
    def start(d:Start):return response(lambda:service.start(d))
    @api.post("/approve",dependencies=[Depends(authorize)])
    def approve(d:Approval):return response(lambda:service.approve(d))
    @api.get("/recovery-scope")
    def recovery_scope(request:Request,path:str,workspaceId:str,profileInstanceId:str|None=None,scopeId:str="universe",
               origin:str|None=Header(None),x_session:str|None=Header(None)):
        return response(lambda:(auth(request,origin,x_session),service.recovery_scope(m.Scope(path=path,workspaceId=workspaceId,profileInstanceId=profileInstanceId,scopeId=scopeId)))[1])
    @api.post("/publish",dependencies=[Depends(authorize)])
    def publish(d:Approval):return response(lambda:service.publish(d))
    @api.post("/resume",dependencies=[Depends(authorize)])
    def resume(d:Resume):return response(lambda:service.resume(d))
    @api.post("/cancel",dependencies=[Depends(authorize)])
    def cancel(d:JobAction):return response(lambda:service.cancel(d))
    return api
