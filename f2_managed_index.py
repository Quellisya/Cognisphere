"""Explicit, separate managed snapshot source. Never legacy Markdown authority.

The protected anchor commits to a sparse authenticated bucket tree and DB
instance. A selected row is verified independently of the external corpus.
No graph, assessment, resource, or business DB writes are performed.
"""
from base64 import urlsafe_b64encode, urlsafe_b64decode
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, time as day_time
from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
import stat
from threading import RLock
from time import monotonic, time
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

import notes
import library_api as library
import provider_settings
from f2_summary_fence import CaptureFence, Invalidated
from f2_compact_notes import fact, file_identity, read_bounded

SUPPORTED = os.name == "nt"
MAX_BODY = 256*1024
MAX_SEALED = MAX_BODY+64*1024
MAX_BATCH = 32
MAX_CENSUS = 8192
MAX_CENSUS_BYTES = 32*1024*1024
BUCKET_ROWS = 256
TOKEN_TTL = 300
SCHEMA = 1
BULK_SCHEMA = 2
MAX_RETAINED = 125_000

def capacity(a):return MAX_RETAINED if a.get('schema')==BULK_SCHEMA else MAX_CENSUS
META = "CREATE TABLE meta(singleton INTEGER PRIMARY KEY CHECK(singleton=1), value TEXT NOT NULL)"
ITEM = ("CREATE TABLE items(managed_id TEXT PRIMARY KEY, source_id TEXT NOT NULL UNIQUE, "
        "bucket INTEGER NOT NULL,title TEXT NOT NULL,version TEXT NOT NULL,digest TEXT NOT NULL, "
        "state TEXT NOT NULL,receipt_id TEXT NOT NULL,receipt_digest TEXT NOT NULL,sealed_digest TEXT NOT NULL,raw BLOB)")
TREE = "CREATE TABLE tree(level INTEGER NOT NULL, bucket INTEGER NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(level,bucket))"
RECEIPT = "CREATE TABLE receipts(id TEXT PRIMARY KEY,value TEXT NOT NULL)"
BUCKET_INDEX = "CREATE INDEX by_bucket ON items(bucket,managed_id)"
EMPTY = [sha256(b"managed-empty-v1").hexdigest()]
def branch(left,right):
    return sha256(b"managed-node-v1\0"+bytes.fromhex(left)+bytes.fromhex(right)).hexdigest()
for _ in range(16):EMPTY.append(branch(EMPTY[-1],EMPTY[-1]))
COLS = "managed_id,source_id,bucket,title,version,digest,state,receipt_id,receipt_digest,sealed_digest"
TABLES = [("items",ITEM),("meta",META),("receipts",RECEIPT),("tree",TREE)]

def encoded(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf8")
def digest(value):
    return sha256(value).hexdigest()
def reject(code=409, message="Managed snapshot unavailable or changed"):
    raise HTTPException(code,message,headers={"Cache-Control":"no-store"})
def canonical_id(value):
    if not isinstance(value,str) or len(value)!=36 or str(UUID(value))!=value:raise ValueError("id")
    return value
def hash_value(value):
    if not isinstance(value,str) or len(value)!=64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("digest")
    return value
def bucket(uid):return int(canonical_id(uid)[:4],16)

def plain(path,*,exists=True,regular=False):
    p=Path(path)
    if not p.is_absolute() or p.resolve(strict=exists)!=p:raise OSError("redirected path")
    for x in (p,*p.parents):
        try:
            st=x.lstat()
        except FileNotFoundError:
            if x==p and not exists:continue
            raise
        if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400:raise OSError("reparse")
    if exists and regular:
        st=p.stat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:raise OSError("unsafe regular file")
    return p

def identity(p):
    st=plain(p,regular=True).stat()
    return [st.st_dev,st.st_ino]

def root_identity(p):
    st=plain(p).stat()
    if not stat.S_ISDIR(st.st_mode):raise OSError("not directory")
    return [st.st_dev,st.st_ino]

def bounded(p,limit=1024*1024):
    p=plain(p,regular=True)
    with p.open("rb") as f:
        before=os.fstat(f.fileno());raw=f.read(limit+1)
        if len(raw)>limit or file_identity(before)!=file_identity(os.fstat(f.fileno())):raise OSError("unstable file")
    if identity(p)!=[before.st_dev,before.st_ino]:raise OSError("replaced file")
    return raw

def file_raw(path,folder):
    # Open/read the actual source handle, never an arbitrary client path.
    import ctypes,msvcrt
    from f2_compact_notes import _final
    path=plain(path,regular=True)
    if not path.is_relative_to(folder):raise OSError("outside source")
    with path.open("rb") as stream:
        b=ctypes.create_unicode_buffer(32768)
        n=_final(msvcrt.get_osfhandle(stream.fileno()),b,len(b),0)
        if not 0<n<len(b) or Path(b.value.removeprefix("\\\\?\\"))!=path:raise OSError("wrong handle")
        s=os.fstat(stream.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or not 0<s.st_size<=MAX_BODY:raise OSError("invalid source size")
        raw=stream.read(s.st_size+1)
        if len(raw)!=s.st_size or file_identity(s)!=file_identity(os.fstat(stream.fileno())):raise OSError("source changed")
    if identity(path)!=[s.st_dev,s.st_ino]:raise OSError("source identity changed")
    return raw

@contextmanager
def process_guard(home,*,role="ManagedIndex",wait_ms=15000):
    """One Windows kernel mutex per private HOME, across server processes.

    No filesystem lock/lockfile recreation race. Other sessions use the
    global namespace; access unavailable or abandoned means fail closed.
    """
    import ctypes as c
    from ctypes import wintypes as w
    k=c.WinDLL("kernel32",use_last_error=True)
    create=k.CreateMutexW;create.argtypes=[w.LPVOID,w.BOOL,w.LPCWSTR];create.restype=w.HANDLE
    wait=k.WaitForSingleObject;wait.argtypes=[w.HANDLE,w.DWORD];wait.restype=w.DWORD
    release=k.ReleaseMutex;release.argtypes=[w.HANDLE];release.restype=w.BOOL
    close=k.CloseHandle;close.argtypes=[w.HANDLE];close.restype=w.BOOL
    name="Global\\Cognisphere"+role+"-"+digest(os.path.normcase(str(plain(home))).encode("utf8"))
    h=create(None,False,name)
    if not h:reject(409,"Managed synchronization unavailable")
    acquired=False
    try:
        result=wait(h,wait_ms)
        acquired=result in (0,0x80)
        if result!=0:reject(409,"Managed synchronization busy or interrupted")
        yield
    finally:
        if acquired:release(h)
        close(h)

def strict_source_paths(source,deadline):
    count=0;queue=[source]
    while queue:
        base=queue.pop();plain(base)
        with os.scandir(base) as scan:
            for e in scan:
                count+=1
                if count>MAX_CENSUS or monotonic()>=deadline:reject(409,"Managed import requires a larger verified census job")
                p=Path(e.path);st=e.stat(follow_symlinks=False)
                if e.is_symlink() or getattr(st,"st_file_attributes",0)&0x400:reject(409,"Redirected source entry")
                if stat.S_ISDIR(st.st_mode):queue.append(p)
                elif p.suffix.casefold()==".md":
                    # Windows DirEntry.stat may leave st_nlink zero; use full lstat.
                    st=p.lstat()
                    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:reject(409,"Unsupported source file")
                    yield p

def initial():return dict(enabled=False,generation=None,revision=0,activeCount=0)
def state_public(a):
    return {k:a[k] for k in initial()} | {"mode":"managed-snapshots" if a["enabled"] else "external-markdown","portableBackupIncludesManagedSnapshots":False}

class Scope(BaseModel):
    model_config=ConfigDict(extra="forbid")
    path:str=Field(min_length=1,max_length=1024)
    workspaceId:str=Field(max_length=128)
    profileInstanceId:str|None=Field(default=None,max_length=128)
    scopeId:str="universe"

class Preview(Scope):
    scopeToken:str=Field(min_length=64,max_length=64)
    action:Literal["enable","disable","import","refresh","withdraw"]
    expectedRevision:int=Field(ge=0)
    generation:str|None=None
    sourceNoteIds:list[str]=Field(default_factory=list,max_length=MAX_BATCH)
    managedIds:list[str]=Field(default_factory=list,max_length=MAX_BATCH)

class SourceQuery(Scope):
    scopeToken:str=Field(min_length=64,max_length=64)
    expectedRevision:int=Field(ge=0)
    generation:str
    query:str=Field(default="",max_length=160)
    limit:int=Field(default=25,ge=1,le=50)

class Confirm(Scope):
    previewToken:str=Field(min_length=20,max_length=128)

class Store:
    def __init__(self,folder,key,binding):
        self.folder=folder
        self.db_path=folder/"content.sqlite"
        self.anchor_path=folder/"state.dpapi"
        self.key=key;self.binding=binding
        self.authority_path=folder.parent.parent/"managed-authority"/(key+".dpapi")

    def authority(self):
        p=self.authority_path
        if not p.parent.exists():return None
        plain(p.parent)
        if not p.exists():return None
        a=json.loads(provider_settings.protect(bounded(p,65536),True))
        if a.get("schema") not in (SCHEMA,BULK_SCHEMA) or a.get("scope")!=self.key or a.get("binding")!=self.binding:
            reject(409,"Managed authority instance changed")
        if type(a.get("pending")) is not bool:reject()
        return a

    def _write_protected(self,p,a):
        p=Path(p);parent=plain(p.parent,exists=False)
        if not parent.exists():parent.mkdir(mode=0o700)
        plain(parent)
        raw=provider_settings.protect(encoded(a))
        stage=parent/("stage-"+uuid4().hex)
        fd=os.open(stage,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        try:
            with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
            plain(parent)
            if p.exists():plain(p,regular=True)
            os.replace(stage,p)
        finally:stage.unlink(missing_ok=True)

    def begin_pending(self,prior,generation,revision):
        current=self.authority()
        pd=digest(encoded(prior)) if prior is not None else None
        if prior is None:
            if current is not None or self.folder.exists():reject()
        elif current is None or current.get("pending") or current.get("stateDigest")!=pd:
            reject()
        self._write_protected(self.authority_path,dict(schema=prior["schema"] if prior else SCHEMA,scope=self.key,binding=self.binding,pending=True,
                generation=generation,revision=revision,priorDigest=pd,retainedCount=prior["retainedCount"] if prior else 0))

    def require_pending(self,generation,revision,prior=None,*,new=False):
        a=self.authority()
        if a is None or a.get("pending") is not True or (a.get("generation"),a.get("revision"))!=(generation,revision):reject()
        if (new or prior is not None) and a.get("priorDigest")!=(None if new else digest(encoded(prior))):reject()

    def finish_authority(self,a):
        self.require_pending(a["generation"],a["revision"])
        self._write_protected(self.authority_path,dict(schema=a["schema"],scope=self.key,binding=self.binding,pending=False,
                generation=a["generation"],revision=a["revision"],retainedCount=a["retainedCount"],stateDigest=digest(encoded(a))))

    def anchor(self):
        authority=self.authority()
        if not self.folder.exists():
            if authority is not None:reject(409,"Managed content missing; recovery required")
            return None
        if authority is None or authority.get("pending") is not False:reject(409,"Managed authority missing or interrupted; recovery required")
        plain(self.folder)
        # Unknown / interrupted storage is not treated as empty or disabled.
        paths={x.name for x in self.folder.iterdir()}
        if paths!={"content.sqlite","state.dpapi"}:reject(409,"Managed store incomplete; recovery required")
        raw=provider_settings.protect(bounded(self.anchor_path,65536),True)
        a=json.loads(raw)
        if a.get("schema") not in (SCHEMA,BULK_SCHEMA) or a.get("scope")!=self.key or a.get("binding")!=self.binding or a.get("dbIdentity")!=identity(self.db_path):
            reject()
        canonical_id(a["generation"]);hash_value(a["root"]);canonical_id(a["lastReceiptId"]);hash_value(a["lastReceiptDigest"])
        if type(a["enabled"]) is not bool or type(a["activeCount"]) is not int or type(a["retainedCount"]) is not int or not 0<=a["activeCount"]<=a["retainedCount"]<=capacity(a) or type(a["revision"]) is not int or a["revision"]<1:
            reject()
        if a["schema"]==BULK_SCHEMA:
            pub=a["lastBulkPublication"]
            if set(pub)!={"jobId","approvalReceiptId","manifestDigest","publishIntentId","receiptId","targetGeneration","targetRevision"}:reject()
            for k in ("jobId","approvalReceiptId","publishIntentId","receiptId","targetGeneration"):canonical_id(pub[k])
            hash_value(pub["manifestDigest"])
            if type(pub["targetRevision"]) is not int or not 1<=pub["targetRevision"]<=a["revision"] or pub["targetGeneration"]!=a["generation"]:reject()
        if authority["schema"]!=a["schema"] or authority.get("stateDigest")!=digest(encoded(a)) or (authority.get("generation"),authority.get("revision"),authority.get("retainedCount"))!=(a["generation"],a["revision"],a["retainedCount"]):
            reject(409,"Managed authority rollback or state mismatch")
        return a

    def save_anchor(self,a):
        self.require_pending(a["generation"],a["revision"])
        self._write_protected(self.anchor_path,a)

    def make(self,generation):
        self.require_pending(generation,1,new=True)
        parent=plain(self.folder.parent,exists=False)
        if not parent.exists():parent.mkdir(mode=0o700)
        plain(parent)
        self.folder.mkdir(mode=0o700)
        fd=os.open(self.db_path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        with closing(sqlite3.connect(self.db_path)) as db,db:
            db.execute("PRAGMA journal_mode=DELETE");db.execute("PRAGMA synchronous=FULL")
            for sql in (META,ITEM,TREE,RECEIPT,BUCKET_INDEX):db.execute(sql)
        return dict(schema=SCHEMA,scope=self.key,binding=self.binding,dbIdentity=identity(self.db_path),generation=generation,
                    enabled=False,revision=0,root=EMPTY[16],activeCount=0,retainedCount=0,lastReceiptId=None,lastReceiptDigest=None)

    @contextmanager
    def connection(self,a,*,write=False,new=False):
        p=plain(self.db_path,regular=True)
        if identity(p)!=a["dbIdentity"]:reject()
        with closing(sqlite3.connect(p.as_uri()+("?mode=rw" if write else "?mode=ro"),uri=True,timeout=.2,isolation_level=None)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            if write:db.execute("PRAGMA synchronous=FULL")
            else:db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            got=db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
            if got!=TABLES:reject()
            # Only implicit unique/PK indexes and the known explicit index.
            objects=db.execute("SELECT type,name,sql FROM sqlite_master WHERE type!='table' ORDER BY name").fetchall()
            expected=sorted([("index","by_bucket",BUCKET_INDEX),
                 ("index","sqlite_autoindex_items_1",None),("index","sqlite_autoindex_items_2",None),
                 ("index","sqlite_autoindex_receipts_1",None),("index","sqlite_autoindex_tree_1",None)],key=lambda x:x[1])
            if objects!=expected:reject()
            # Check protected state INSIDE actual transaction and global mutex.
            if not new:
                if self.anchor()!=a:reject()
                meta=db.execute("SELECT value FROM meta WHERE singleton=1").fetchall()
                if meta!=[(encoded(a).decode("utf8"),)]:reject()
                receipt=db.execute("SELECT value FROM receipts WHERE id=?",(a["lastReceiptId"],)).fetchone()
                if receipt is None or digest(receipt[0].encode("utf8"))!=a["lastReceiptDigest"]:reject()
            if new:self.require_pending(a["generation"],1,new=True)
            baseline=db.execute("PRAGMA data_version").fetchone()[0]
            try:
                yield db
                if identity(p)!=a["dbIdentity"]:reject()
                if write:self.require_pending(a["generation"],a["revision"]+1,prior=None if new else a,new=new)
                db.execute("COMMIT")
                if not write and (db.execute("PRAGMA data_version").fetchone()[0]!=baseline or self.anchor()!=a):
                    reject()
            except BaseException:
                if db.in_transaction:db.execute("ROLLBACK")
                raise

def node(db,level,number):
    row=db.execute("SELECT digest FROM tree WHERE level=? AND bucket=?",(level,number)).fetchone()
    return hash_value(row[0]) if row else EMPTY[level]

def rows(db,b):
    r=db.execute("SELECT "+COLS+" FROM items WHERE bucket=? ORDER BY managed_id LIMIT ?",(b,BUCKET_ROWS+1)).fetchall()
    if len(r)>BUCKET_ROWS:reject(409,"Managed bucket exceeds safety bound")
    for x in r:
        if bucket(x[0])!=b or x[2]!=b or not isinstance(x[3],str) or len(x[3])>4096 or x[6] not in ("active","withdrawn"):
            reject()
        canonical_id(x[1]);canonical_id(x[7])
        for v in x[4:6]+x[8:10]:hash_value(v)
    return r

def leaf(r):
    return digest(b"managed-leaf-v1\0"+encoded(r)) if r else EMPTY[0]

def verified_bucket(db,a,b):
    result=rows(db,b);current=leaf(result)
    if current!=node(db,0,b):reject()
    for lev in range(16):
        sibling=node(db,lev,b^1)
        current=branch(sibling,current) if b&1 else branch(current,sibling)
        b//=2
        if current!=node(db,lev+1,b):reject()
    if current!=a["root"]:reject()
    return result

def update_bucket(db,b):
    current=leaf(rows(db,b))
    for lev in range(17):
        if current==EMPTY[lev]:
            db.execute("DELETE FROM tree WHERE level=? AND bucket=?",(lev,b))
        else:db.execute("INSERT OR REPLACE INTO tree VALUES(?,?,?)",(lev,b,current))
        if lev<16:
            sib=node(db,lev,b^1);current=branch(sib,current) if b&1 else branch(current,sib);b//=2
    return current

def verified_row(db,a,uid):
    r=verified_bucket(db,a,bucket(uid))
    return next((x for x in r if x[0]==uid),None)

def seal_title(title):
    return urlsafe_b64encode(provider_settings.protect(title.encode("utf8"))).decode("ascii")

def open_title(sealed):
    title=provider_settings.protect(urlsafe_b64decode(sealed),True).decode("utf8")
    if len(title)>160:reject()
    return title

def row_public(x):
    return dict(managedId=x[0],sourceNoteId=x[1],title=open_title(x[3]),version=x[4],digest=x[5],state=x[6],receiptId=x[7])

def bucket_iter(db,root,start):
    """Walk only authenticated nonempty branches; cannot silently omit one."""
    def walk(level,num,expected):
        if expected==EMPTY[level] or ((num+1)<<level)-1<start:return
        if level==0:
            yield num
            return
        left,right=node(db,level-1,num*2),node(db,level-1,num*2+1)
        if branch(left,right)!=expected:reject()
        yield from walk(level-1,num*2,left)
        yield from walk(level-1,num*2+1,right)
    yield from walk(16,0,root)

def verified_all_rows(db,a):
    """Complete membership in one bounded, bottom-up pass. Exhaust before use.

    Single-body paths are still verified independently in verified_bucket;
    full explicit mutations/capture no longer repeat 16 path SQL lookups per
    populated leaf. This pass does not authenticate raw bodies itself.
    """
    count=active=0;ids=set();leaves={}
    for (b,) in db.execute("SELECT DISTINCT bucket FROM items ORDER BY bucket"):
        if type(b) is not int or not 0<=b<65536:reject()
        rr=rows(db,b);leaves[b]=leaf(rr)
        for r in rr:
            count+=1
            if count>capacity(a) or r[1] in ids:reject()
            ids.add(r[1]);active+=r[6]=="active"
            yield r
    nodes=[];cur=leaves
    for level in range(17):
        nodes.extend((level,b,h) for b,h in sorted(cur.items()))
        if level<16:
            cur={b:branch(cur.get(b*2,EMPTY[level]),cur.get(b*2+1,EMPTY[level])) for b in {x//2 for x in cur}}
    if cur.get(0,EMPTY[16])!=a["root"] or db.execute("SELECT level,bucket,digest FROM tree ORDER BY level,bucket").fetchall()!=nodes:reject()
    if count!=a["retainedCount"] or active!=a["activeCount"] or db.execute("SELECT COUNT(*) FROM items").fetchone()[0]!=count:reject()


def verify_all(db,a):
    return {r[1] for r in verified_all_rows(db,a)}

class Service:
    def __init__(self,home,active,activation):
        self.home=Path(home);self.active=active;self.activation=activation
        self.lock=RLock();self.tokens={};self.cursor_key=secrets.token_bytes(32)

    def context(self,data):
        if data.scopeId!="universe":reject(403)
        root=plain(Path(self.active(data.path)))
        home=plain(self.home)
        if home==root or home.is_relative_to(root) or root.is_relative_to(home):reject()
        manifest_raw=bounded(root/"universe.json")
        m=json.loads(manifest_raw)
        if (m["id"],m.get("profileInstanceId"))!=(data.workspaceId,data.profileInstanceId):reject()
        db=root/"database"/"cognisphere.db"
        binding=[os.path.normcase(str(root.resolve())),data.workspaceId,data.profileInstanceId,root_identity(root),identity(db)]
        key=digest(encoded(binding[:3]));binding_digest=digest(encoded(binding))
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=.1)) as business:
            business.execute("PRAGMA query_only=ON")
            if business.execute("SELECT id FROM workspaces LIMIT 2").fetchall()!=[(data.workspaceId,)]:reject()
        policy_file=home/"library-policies"/(library.manifest_instance_key(root,m)+".json")
        approval_file=home/"approval-policy"/(library.manifest_instance_key(root,m)+".json")
        policy_bytes=bounded(policy_file) if policy_file.exists() else None
        policy=json.loads(policy_bytes) if policy_bytes is not None else {"default":dict(read="allow",send="deny"),"domains":{}}
        # Conservative owner-wide scope, never cached approval or send authority.
        if any(v["read"]!="allow" for v in (policy["default"],*policy["domains"].values())):reject(403)
        stamp=(key,binding_digest,digest(manifest_raw),tuple(self.activation()),digest(policy_bytes) if policy_bytes is not None else None)
        return root,stamp,Store(home/"managed-snapshots"/key,key,binding_digest),db,[policy_file,approval_file]

    def recheck(self,data,stamp):
        if self.context(data)[1]!=stamp:reject()

    @contextmanager
    def guard(self):
        with notes.lock,library.LOCK,self.lock,process_guard(self.home):yield

    def scope_token(self,stamp):return hmac.digest(self.cursor_key,encoded(stamp),"sha256").hex()
    def check_scope_token(self,stamp,token):
        if not isinstance(token,str) or not hmac.compare_digest(self.scope_token(stamp),token):reject(409,"Managed scope changed; refresh status")
    def with_scope(self,a,stamp):return state_public(a)|dict(scopeToken=self.scope_token(stamp))

    def status(self,data):
        with self.guard():
            _,stamp,s,_,_=self.context(data)
            a=s.anchor()
            if a is None:return self.with_scope(initial(),stamp)
            with s.connection(a):self.recheck(data,stamp)
            return self.with_scope(a,stamp)

    def _selected(self,data,ids,stamp):
        root,now,_,db,policies=self.context(data)
        if now!=stamp:reject()
        expiry=datetime.combine(datetime.now().date()+timedelta(days=1),day_time()).timestamp()
        # Import is explicitly bounded to a verified complete small census;
        # no preexisting shadow index and no partial enumeration authority.
        deadline=monotonic()+12
        with CaptureFence(root,db,policies,self.activation,self.active,expires_at=expiry,activation_folder=self.home) as fence:
            source=fence.folder;seen=set();selected={};total=0
            for i,path in enumerate(strict_source_paths(source,deadline)):
                if i>=MAX_CENSUS or monotonic()>=deadline:reject(409,"Managed import requires a larger verified census job")
                if i%32==0:fence.check()
                st=path.stat();total+=st.st_size
                if st.st_size>16*1024*1024 or total>MAX_CENSUS_BYTES:reject(409,"Managed import exceeds census byte limit")
                f=fact(path,source,16*1024*1024)
                if f is None:continue
                if f.noteId in seen:reject(409,"Duplicate source note ID")
                seen.add(f.noteId)
                if f.noteId in ids:
                    raw=file_raw(path,source);n=notes.parse_note(raw)
                    if n is None or n["id"]!=f.noteId or n["expected_version"]!=f.version:reject()
                    # AI-generated/local-strict metadata is retained in exact raw
                    # bytes; never exported or sent to any provider.
                    selected[f.noteId]=dict(sourceNoteId=f.noteId,title=library.title(n),version=f.version,
                                            digest=digest(raw),raw=raw,state="active")
            fence.check();self.recheck(data,stamp)
            if set(selected)!=set(ids):reject(404,"Selected source unavailable")
            return selected

    def sources(self,d):
        with self.guard():
            root,stamp,s,db,policies=self.context(d);self.check_scope_token(stamp,d.scopeToken)
            a=s.anchor()
            if a is None or not a["enabled"] or a["generation"]!=d.generation or a["revision"]!=d.expectedRevision:reject()
            with s.connection(a) as store:registered=verify_all(store,a)
            q=d.query.strip().casefold();seen=set();matches=[];total=0;deadline=monotonic()+12
            expiry=datetime.combine(datetime.now().date()+timedelta(days=1),day_time()).timestamp()
            with CaptureFence(root,db,policies,self.activation,self.active,expires_at=expiry,activation_folder=self.home) as fence:
                source=fence.folder
                for i,path in enumerate(strict_source_paths(source,deadline)):
                    if i%32==0:fence.check()
                    size=path.stat().st_size;total+=size
                    if size>16*1024*1024 or total>MAX_CENSUS_BYTES:reject(409,"Managed source search exceeds census byte limit")
                    n=read_bounded(path,source,16*1024*1024)
                    if n is None:continue
                    uid=n["id"]
                    if uid in seen:reject(409,"Duplicate source note ID")
                    seen.add(uid);title=library.title(n)
                    if not q or q in title.casefold() or q in uid:
                        matches.append(dict(sourceNoteId=uid,title=title,version=n["expected_version"],digest=n["expected_version"],
                                            registered=uid in registered,selectable=uid not in registered and 0<size<=MAX_BODY))
                fence.check();self.recheck(d,stamp)
            if s.anchor()!=a:reject()
            matches.sort(key=lambda x:(x["title"].casefold(),x["sourceNoteId"]))
            return dict(generation=a["generation"],revision=a["revision"],items=matches[:d.limit],truncated=len(matches)>d.limit)

    def validate_preview(self,d,a,db=None):
        pub=a or initial()
        if d.generation!=pub["generation"] or d.expectedRevision!=pub["revision"]:reject()
        src=[canonical_id(x) for x in d.sourceNoteIds];mids=[canonical_id(x) for x in d.managedIds]
        if len(src)!=len(set(src)) or len(mids)!=len(set(mids)):reject()
        if d.action in ("enable","disable"):
            if src or mids or (d.action=="enable")==pub["enabled"]:reject()
            return []
        if not pub["enabled"]:reject(409,"Managed snapshots are disabled")
        if d.action=="import":
            if not src or mids:reject()
            existing_ids=verify_all(db,a)
            if len(existing_ids)+len(src)>capacity(a):reject(409,"Managed index capacity requires a bulk job upgrade")
            if any(uid in existing_ids for uid in src):reject(409,"Source is already registered; use refresh")
            for uid in src:
                # For source uniqueness, verify the actual existing indexed row.
                existing=db.execute("SELECT managed_id FROM items WHERE source_id=?",(uid,)).fetchone()
                if existing is not None:
                    r=verified_row(db,a,existing[0])
                    if r is None or r[1]!=uid:reject()
                    reject(409,"Source is already registered; use refresh")
            return [dict(sourceNoteId=x) for x in src]
        if src or not mids:reject()
        result=[]
        for uid in mids:
            r=verified_row(db,a,uid)
            if r is None or r[6]!="active":reject(404)
            result.append(row_public(r))
        return result

    def preview(self,d):
        if not SUPPORTED:reject(409,"Managed snapshots unavailable on this platform")
        with self.guard():
            _,stamp,s,_,_=self.context(d);self.check_scope_token(stamp,d.scopeToken);a=s.anchor()
            if a is None:
                if d.action!="enable":reject()
                chosen=self.validate_preview(d,a)
            else:
                with s.connection(a) as db:chosen=self.validate_preview(d,a,db)
            if d.action in ("import","refresh"):
                fresh=self._selected(d,[x["sourceNoteId"] for x in chosen],stamp)
                chosen=[{**x,**{k:v for k,v in fresh[x["sourceNoteId"]].items() if k!="raw"}} for x in chosen]
            self.recheck(d,stamp)
            now=monotonic();self.tokens={k:v for k,v in self.tokens.items() if v[0]>now}
            if len(self.tokens)>=128:reject(409,"Too many pending previews")
            token=secrets.token_urlsafe(32);self.tokens[token]=(now+TOKEN_TTL,d,stamp,chosen)
            return dict(previewToken=token,action=d.action,generation=d.generation,revision=d.expectedRevision,
                        expiresInSeconds=TOKEN_TTL,items=chosen,warning="managed-snapshot-not-live-source")

    def confirm(self,data):
        with self.guard(),process_guard(self.home,role="ManagedPublicationRead",wait_ms=0):
            pending=self.tokens.pop(data.previewToken,None)
            if pending is None:reject(409,"Preview expired or consumed")
            _,stamp,s,_,_=self.context(data)
            # A durable publishing lease prevents long successor-build readers
            # from blocking a legitimate small writer AFTER its pending marker.
            from f2_managed_bulk import Ledger
            bulk=Ledger(self.home,s).read()
            if bulk is not None and bulk["state"]=="publishing":
                reject(409,"Bulk publication in progress; cancel or finish before changing managed snapshots")
            until,d,expected,chosen=pending
            if monotonic()>=until or d.path!=data.path or d.workspaceId!=data.workspaceId or d.profileInstanceId!=data.profileInstanceId or d.scopeId!=data.scopeId or stamp!=expected:reject()
            a=s.anchor();new=a is None
            if new:
                if d.action!="enable":reject()
                self.validate_preview(d,None)
            else:
                with s.connection(a) as db:self.validate_preview(d,a,db)
            fresh={}
            if d.action in ("import","refresh"):
                fresh=self._selected(d,[x["sourceNoteId"] for x in chosen],stamp)
                for x in chosen:
                    y=fresh[x["sourceNoteId"]]
                    if (x["digest"],x["version"],x["title"])!=(y["digest"],y["version"],y["title"]):reject(409,"Selected source changed; preview again")
            self.recheck(data,stamp)
            if new:
                generation=str(uuid4());s.begin_pending(None,generation,1);a=s.make(generation)
            b=dict(a);b["revision"]+=1;receipt=str(uuid4())
            receipt_items=[]
            for x in chosen:
                mid=x.get("managedId") or str(uuid4())
                receipt_items.append(dict(managedId=mid,sourceNoteId=x["sourceNoteId"],digest=x["digest"],version=x["version"]))
            record=encoded(dict(receiptId=receipt,scope=s.key,generation=b["generation"],revision=b["revision"],
                                action=d.action,at=time(),items=receipt_items)).decode("utf8")
            rd=digest(record.encode("utf8"))
            with s.connection(a,write=True,new=new) as db:
                # Validate every bucket before modifying its current committed state.
                if not new:
                    verify_all(db,a)
                    self.validate_preview(d,a,db)
                touched=set()
                # First verify all paths against original root; each later
                # update uses the already verified evolving root.
                for x in receipt_items:
                    n=bucket(x["managedId"])
                    if n not in touched:verified_bucket(db,a,n);touched.add(n)
                if not new:s.begin_pending(a,b["generation"],b["revision"])
                for x in receipt_items:
                    uid=x["managedId"];sid=x["sourceNoteId"];n=bucket(uid)
                    if d.action=="import":
                        y=fresh[sid];sealed=provider_settings.protect(y["raw"])
                        db.execute("INSERT INTO items VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                         (uid,sid,n,seal_title(y["title"]),y["version"],y["digest"],"active",receipt,rd,digest(sealed),sealed))
                        b["activeCount"]+=1;b["retainedCount"]+=1
                    elif d.action=="refresh":
                        y=fresh[sid];sealed=provider_settings.protect(y["raw"])
                        db.execute("UPDATE items SET title=?,version=?,digest=?,receipt_id=?,receipt_digest=?,sealed_digest=?,raw=? WHERE managed_id=?",
                         (seal_title(y["title"]),y["version"],y["digest"],receipt,rd,digest(sealed),sealed,uid))
                    elif d.action=="withdraw":
                        # Withdrawn item has audit metadata but no readable raw.
                        db.execute("UPDATE items SET state='withdrawn',receipt_id=?,receipt_digest=?,sealed_digest=?,raw=NULL WHERE managed_id=?",(receipt,rd,digest(b"withdrawn"),uid))
                        b["activeCount"]-=1
                for n in sorted(touched):b["root"]=update_bucket(db,n)
                if d.action in ("enable","disable"):b["enabled"]=d.action=="enable"
                b["lastReceiptId"]=receipt;b["lastReceiptDigest"]=rd
                db.execute("INSERT INTO receipts VALUES(?,?)",(receipt,record))
                db.execute("INSERT OR REPLACE INTO meta VALUES(1,?)",(encoded(b).decode("utf8"),))
                self.recheck(data,stamp)
            # Between commit and anchor replacement an interruption fails closed.
            s.save_anchor(b);s.finish_authority(b)
            self.recheck(data,stamp)
            return self.with_scope(b,stamp)|dict(receiptId=receipt)

    def read_context(self,data,generation,scope_token):
        _,stamp,s,_,_=self.context(data);self.check_scope_token(stamp,scope_token);a=s.anchor()
        if a is None or not a["enabled"] or a["generation"]!=generation:reject(409)
        return stamp,s,a

    def cursor(self,a,last):
        raw=encoded([a["scope"],a["generation"],a["revision"],last])
        return urlsafe_b64encode(raw+hmac.digest(self.cursor_key,raw,"sha256")).decode("ascii").rstrip("=")

    def decode_cursor(self,a,c):
        if not isinstance(c,str) or len(c)>512:reject()
        raw=urlsafe_b64decode(c+"="*((-len(c))%4));body,mac=raw[:-32],raw[-32:]
        if not hmac.compare_digest(mac,hmac.digest(self.cursor_key,body,"sha256")):reject()
        scope,gen,rev,last=json.loads(body)
        if (scope,gen,rev)!=(a["scope"],a["generation"],a["revision"]):reject()
        return canonical_id(last)

    def items(self,data,generation,scope_token,limit,after):
        with self.guard():
            stamp,s,a=self.read_context(data,generation,scope_token)
            last=self.decode_cursor(a,after) if after is not None else None
            result=[]
            with s.connection(a) as db:
                for b in bucket_iter(db,a["root"],bucket(last) if last else 0):
                    for x in verified_bucket(db,a,b):
                        if last is not None and x[0]<=last:continue
                        result.append(row_public(x))
                        if len(result)>limit:break
                    if len(result)>limit:break
                self.recheck(data,stamp)
            return dict(generation=generation,revision=a["revision"],items=result[:limit],
                        nextCursor=self.cursor(a,result[limit-1]["managedId"]) if len(result)>limit else None)

    def body(self,data,gen,scope_token,uid):
        canonical_id(uid)
        with self.guard():
            stamp,s,a=self.read_context(data,gen,scope_token)
            with s.connection(a) as db:
                row=verified_row(db,a,uid)
                if row is None or row[6]!="active":reject(404)
                sealed=db.execute("SELECT CASE WHEN length(raw)<=? THEN raw END FROM items WHERE managed_id=?",(MAX_SEALED,uid)).fetchone()[0]
                if not isinstance(sealed,bytes) or digest(sealed)!=row[9]:reject()
                raw=provider_settings.protect(sealed,True)
                if len(raw)>MAX_BODY or digest(raw)!=row[5]:reject()
                n=notes.parse_note(raw)
                if n is None or n["id"]!=row[1] or n["expected_version"]!=row[4] or library.title(n)!=open_title(row[3]):reject()
                r=db.execute("SELECT value FROM receipts WHERE id=?",(row[7],)).fetchone()
                if r is None or digest(r[0].encode("utf8"))!=row[8]:reject()
                self.recheck(data,stamp)
            return row_public(row)|dict(body=n["body"],sourceState="confirmed-managed-snapshot",generation=gen,revision=a["revision"])

def backup_state(home,root):
    """Current private managed backup binding; no ACL/body disclosure.

    Invalid authority fails closed (no consent receipt). A valid independent
    ledger still binds explicit source-only consent if content is missing.
    """
    if not SUPPORTED:return dict(retained=False,stamp="unsupported")
    with notes.lock,library.LOCK:
        try:
            home=plain(Path(home));root=plain(Path(root));m=json.loads(bounded(root/"universe.json"))
            binding=[os.path.normcase(str(root.resolve())),m["id"],m.get("profileInstanceId"),root_identity(root),identity(root/"database"/"cognisphere.db")]
            key=digest(encoded(binding[:3]));s=Store(home/"managed-snapshots"/key,key,digest(encoded(binding)))
            with process_guard(home):
                high=s.authority()
                if high is None:
                    return dict(retained=s.folder.exists(),stamp=None if s.folder.exists() else digest(encoded([key,"initial"])))
                # Any protected authority change invalidates consent. Bind
                # stable ledger revision/generation and content availability.
                try:
                    a=s.anchor()
                    with s.connection(a):pass
                    status="complete";retained=a["retainedCount"]>0
                except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,HTTPException):
                    status="recovery";retained=True
                stamp=digest(encoded([key,digest(encoded(high)),status]))
                return dict(retained=retained,stamp=stamp)
        except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,HTTPException):
            return dict(retained=True,stamp=None)

def router(home,active,authorize,activation,*,service=None):
    api=APIRouter(prefix="/api/v2/managed-index")
    service=service or Service(home,active,activation)
    def response(call):
        try:return JSONResponse(call(),headers={"Cache-Control":"no-store"})
        except HTTPException as exc:
            raise HTTPException(exc.status_code,exc.detail,headers={"Cache-Control":"no-store"}) from None
        except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,Invalidated,RuntimeError):
            reject()
    def auth(request,origin,x_session):
        if not x_session:reject(401)
        authorize(origin=origin or f"{request.url.scheme}://{request.url.netloc}",x_session=x_session)
    def query(path,workspaceId,profileInstanceId,scopeId):
        return Scope(path=path,workspaceId=workspaceId,profileInstanceId=profileInstanceId,scopeId=scopeId)
    @api.get("/status")
    def status(request:Request,path:str,workspaceId:str,profileInstanceId:str|None=None,scopeId:str="universe",
               origin:str|None=Header(None),x_session:str|None=Header(None)):
        return response(lambda:(auth(request,origin,x_session),service.status(query(path,workspaceId,profileInstanceId,scopeId)))[1])
    @api.get("/items")
    def items(request:Request,path:str,workspaceId:str,generation:str,scopeToken:str,profileInstanceId:str|None=None,scopeId:str="universe",
              limit:int=25,after:str|None=None,origin:str|None=Header(None),x_session:str|None=Header(None)):
        if not 1<=limit<=50:reject(422)
        return response(lambda:(auth(request,origin,x_session),service.items(query(path,workspaceId,profileInstanceId,scopeId),generation,scopeToken,limit,after))[1])
    @api.get("/note/{managedId}")
    def note(request:Request,managedId:str,path:str,workspaceId:str,generation:str,scopeToken:str,profileInstanceId:str|None=None,scopeId:str="universe",
             origin:str|None=Header(None),x_session:str|None=Header(None)):
        return response(lambda:(auth(request,origin,x_session),service.body(query(path,workspaceId,profileInstanceId,scopeId),generation,scopeToken,managedId))[1])
    @api.post("/sources",dependencies=[Depends(authorize)])
    def sources(data:SourceQuery):return response(lambda:service.sources(data))
    @api.post("/preview",dependencies=[Depends(authorize)])
    def preview(data:Preview):return response(lambda:service.preview(data))
    @api.post("/confirm",dependencies=[Depends(authorize)])
    def confirm(data:Confirm):return response(lambda:service.confirm(data))
    return api
