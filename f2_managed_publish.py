"""R17B publication: prepare an authenticated successor outside the visible store.

Only the explicit publication intent can initiate this transaction. The old
generation remains the only authority until the protected high-water commits.
"""
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path
from time import monotonic,time
from uuid import uuid4
import os,sqlite3,shutil
import f2_managed_index as m
import notes,library_api as library,provider_settings

MAX_FILE=3*1024**3
MIN_FREE=10*1024**3
MAX_SECONDS=300
BATCH=128

# Conservative Win32 units including terminator/suffix allowance. Python/SQLite
# long-path configurations vary between installed runtimes. Refuse an unsafe
# new write before changing job or authority; don't reinterpret old pending.
MAX_WINDOWS_FILE_UNITS=251
MAX_WINDOWS_DIRECTORY_UNITS=247
PATH_VERSION=2

def path_units(path):
    return len(os.fspath(path).encode("utf-16-le"))//2

def publication_path(stage,j):
    attempt=m.canonical_id(j["attempt"])
    version=j.get("publicationPathVersion",1)
    if version==1:suffix=attempt
    elif version==PATH_VERSION:suffix=attempt.replace("-","")[:16]
    else:m.reject()
    return Path(stage).parent/("publish-"+suffix+".sqlite")

def preflight_paths(store,stage,successor,job_controls):
    """Lexical budget only; existing no-reparse/file-identity checks remain."""
    if not m.SUPPORTED:return
    sqlite_files=(Path(stage),Path(successor),store.db_path)
    controls=(store.anchor_path,store.authority_path,*map(Path,job_controls))
    candidates=[*sqlite_files,*[Path(str(p)+"-journal") for p in sqlite_files],*controls]
    candidates.extend(p.parent/("stage-"+"0"*32) for p in controls)
    too_long=any(path_units(p)>MAX_WINDOWS_FILE_UNITS or path_units(p.parent)>MAX_WINDOWS_DIRECTORY_UNITS for p in candidates)
    if too_long:
        m.reject(409,{"code":"managed-bulk-path-too-long","message":"受管批量索引的存储路径过长。请将知穹数据目录放到较短的路径后重试。"})

def bound(path):
    if shutil.disk_usage(path.parent).free<MIN_FREE+64*1024**2:m.reject(507,"Publication disk reserve")
    if path.exists() and path.stat().st_size>MAX_FILE:m.reject(507,"Publication database bound")

def checkpoint(deadline, path, tick=None):
    if monotonic()>=deadline:m.reject(409,"Publication timed out")
    bound(path)
    if tick:tick()

def parse(raw,title,sid,version,digest,sealed_digest):
    if not isinstance(raw,bytes) or len(raw)>m.MAX_SEALED or m.digest(raw)!=sealed_digest:m.reject()
    b=provider_settings.protect(raw,True)
    if len(b)>m.MAX_BODY or m.digest(b)!=digest:m.reject()
    n=notes.parse_note(b)
    if n is None or n["id"]!=sid or n["expected_version"]!=version or library.title(n)!=m.open_title(title):m.reject()

def tree(leaves):
    """Sparse bottom-up tree, one pass for publication and old verification."""
    result=[];cur=leaves
    for level in range(17):
        result.extend((level,b,h) for b,h in sorted(cur.items()))
        if level<16:
            cur={b:m.branch(cur.get(b*2,m.EMPTY[level]),cur.get(b*2+1,m.EMPTY[level])) for b in {x//2 for x in cur}}
    return cur.get(0,m.EMPTY[16]),result

def rows_verified(db,a,deadline,path,tick=None):
    """Complete authenticated primary membership, raw records and receipts.
    Never infer absence from a mutable SQL UNIQUE index alone."""
    count=active=0;leaves={};seen=set();mids=set();receipts={}
    for (bucket,) in db.execute("SELECT DISTINCT bucket FROM items ORDER BY bucket"):
        if type(bucket) is not int or not 0<=bucket<65536:m.reject()
        rows=m.rows(db,bucket);leaves[bucket]=m.leaf(rows)
        for r in rows:
            mid,sid,_,title,version,digest,state,rid,rd,sd=r
            if mid in mids or sid in seen:m.reject()
            mids.add(mid);seen.add(sid);count+=1;active+=state=="active"
            if count>m.capacity(a):m.reject()
            if rid not in receipts:
                q=db.execute("SELECT value FROM receipts WHERE id=?",(rid,)).fetchone()
                if q is None or not isinstance(q[0],str):m.reject()
                receipts[rid]=(m.digest(q[0].encode()),q[0])
            if receipts[rid][0]!=rd:m.reject()
            raw=db.execute("SELECT CASE WHEN length(raw)<=? THEN raw END,length(raw) FROM items WHERE managed_id=?",(m.MAX_SEALED,mid)).fetchone()
            if state=="active":
                if raw is None: m.reject()
                parse(raw[0],title,sid,version,digest,sd)
            elif raw!=(None,None) or sd!=m.digest(b"withdrawn"):m.reject()
            yield (*r,raw[0],receipts[rid][1])
            if count%BATCH==0:checkpoint(deadline,path,tick)
    root,nodes=tree(leaves)
    if root!=a["root"] or count!=a["retainedCount"] or active!=a["activeCount"] or db.execute("SELECT COUNT(*) FROM items").fetchone()[0]!=count:m.reject()
    if db.execute("SELECT level,bucket,digest FROM tree ORDER BY level,bucket").fetchall()!=nodes:m.reject()

def target_anchor(a,j,p,root,count,active,receipt,rd):
    return dict(a,schema=m.BULK_SCHEMA,dbIdentity=m.identity(p),generation=j["targetGeneration"],revision=a["revision"]+1,
        root=root,retainedCount=count,activeCount=active,lastReceiptId=j["publicationReceiptId"],lastReceiptDigest=rd,
        lastBulkPublication=dict(jobId=j["jobId"],approvalReceiptId=j["approvalReceiptId"],manifestDigest=j["manifestDigest"],
        publishIntentId=j["publishIntentId"],receiptId=j["publicationReceiptId"],targetGeneration=j["targetGeneration"],targetRevision=a["revision"]+1))

def publication_matches(a,j):
    if a is None:return False
    x=a.get("lastBulkPublication")
    return x==dict(jobId=j["jobId"],approvalReceiptId=j.get("approvalReceiptId"),manifestDigest=j.get("manifestDigest"),
        publishIntentId=j.get("publishIntentId"),receiptId=j.get("publicationReceiptId"),targetGeneration=j.get("targetGeneration"),targetRevision=j["baseRevision"]+1)

def create(p,old,stage,a,j,bulk,tick):
    """Copy only verified rows, apply immutable stage, build tree once."""
    if p.exists():m.reject(409,"Publication attempt path already exists")
    deadline=monotonic()+MAX_SECONDS;checkpoint(deadline,p)
    fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    with closing(sqlite3.connect(p,isolation_level=None,timeout=.2)) as db:
        db.execute("PRAGMA journal_mode=DELETE");db.execute("PRAGMA synchronous=FULL");db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN IMMEDIATE")
        try:
            for sql in (m.META,m.ITEM,m.TREE,m.RECEIPT,m.BUCKET_INDEX):db.execute(sql)
            # Preserve prior receipts referenced by rows, plus authenticated last
            # receipt; unreferenced historical entries are not trusted authority.
            last=old.execute("SELECT value FROM receipts WHERE id=?",(a["lastReceiptId"],)).fetchone()
            if last is None or m.digest(last[0].encode())!=a["lastReceiptDigest"]:m.reject()
            db.execute("INSERT INTO receipts VALUES(?,?)",(a["lastReceiptId"],last[0]))
            old_count=0
            for row in rows_verified(old,a,deadline,p,lambda:tick(old_count)):
                *value,receipt_text=row
                db.execute("INSERT INTO items VALUES(?,?,?,?,?,?,?,?,?,?,?)",value)
                db.execute("INSERT OR IGNORE INTO receipts VALUES(?,?)",(row[7],receipt_text));old_count+=1
            manifest=j["manifest"]
            if bulk.captured_digest(stage,deadline,lambda:tick(old_count))!=(manifest["captureDigest"],manifest["sourceIdentityCount"]):m.reject()
            if bulk.census_digest(stage,deadline,lambda:tick(old_count))!=(manifest["censusDigest"],manifest["sourceIdentityCount"]):m.reject()
            record=m.encoded(dict(receiptId=j["publicationReceiptId"],scope=a["scope"],generation=j["targetGeneration"],
                revision=a["revision"]+1,action="bulk-"+j["action"],at=j["publishAt"],baseGeneration=a["generation"],baseRevision=a["revision"],
                jobId=j["jobId"],approvalReceiptId=j["approvalReceiptId"],publishIntentId=j["publishIntentId"],manifestDigest=j["manifestDigest"],
                selected=manifest["selected"],approvedRowRoot=manifest["rowRoot"])).decode()
            rd=m.digest(record.encode());db.execute("INSERT INTO receipts VALUES(?,?)",(j["publicationReceiptId"],record))
            selected=0;leaves={};refresh_ids=set()
            if j["action"]=="import" and old_count+manifest["selected"]>m.MAX_RETAINED:m.reject(409,"Managed retained capacity exceeded")
            for (b,) in stage.execute("SELECT DISTINCT bucket FROM rows ORDER BY bucket"):
                rows=bulk.rows_for_bucket(stage,b);leaves[b]=bulk.row_leaf(rows)
                for sid,mid,_,action,title,version,digest,sd in rows:
                    rr=stage.execute("SELECT CASE WHEN length(raw)<=? THEN raw END FROM rows WHERE source_id=?",(m.MAX_SEALED,sid)).fetchone()
                    if rr is None or action!=j["action"] or stage.execute("SELECT version FROM seen WHERE source_id=?",(sid,)).fetchone()!=(version,):m.reject()
                    parse(rr[0],title,sid,version,digest,sd)
                    if action=="import":
                        if mid==sid:m.reject()
                        db.execute("INSERT INTO items VALUES(?,?,?,?,?,?,?,?,?,?,?)",(mid,sid,m.bucket(mid),title,version,digest,"active",j["publicationReceiptId"],rd,sd,rr[0]))
                    else:
                        row=db.execute("SELECT source_id,state FROM items WHERE managed_id=?",(mid,)).fetchone()
                        if row!=(sid,"active"):m.reject()
                        db.execute("UPDATE items SET title=?,version=?,digest=?,receipt_id=?,receipt_digest=?,sealed_digest=?,raw=? WHERE managed_id=?",
                            (title,version,digest,j["publicationReceiptId"],rd,sd,rr[0],mid));refresh_ids.add(mid)
                    selected+=1
                    if selected%BATCH==0:checkpoint(deadline,p,lambda:tick(old_count+selected))
            sr,nodes=tree(leaves)
            if sr!=manifest["rowRoot"] or stage.execute("SELECT level,bucket,digest FROM tree ORDER BY level,bucket").fetchall()!=nodes or selected!=manifest["selected"] or stage.execute("SELECT COUNT(*) FROM rows").fetchone()[0]!=selected:m.reject()
            if j["action"]=="refresh" and len(refresh_ids)!=a["activeCount"]:m.reject()
            leaves={}
            for (b,) in db.execute("SELECT DISTINCT bucket FROM items ORDER BY bucket"):
                leaves[b]=m.leaf(m.rows(db,b))
                if len(leaves)%BATCH==0:checkpoint(deadline,p)
            root,nodes=tree(leaves);db.executemany("INSERT INTO tree VALUES(?,?,?)",nodes)
            retained,active=db.execute("SELECT COUNT(*),COALESCE(SUM(state='active'),0) FROM items").fetchone()
            if retained>m.MAX_RETAINED or (retained,active)!=(a["retainedCount"]+(selected if j["action"]=="import" else 0),a["activeCount"]+(selected if j["action"]=="import" else 0)):m.reject()
            db.execute("DELETE FROM receipts WHERE id!=? AND id NOT IN (SELECT receipt_id FROM items)",(j["publicationReceiptId"],))
            target=target_anchor(a,j,p,root,retained,active,record,rd)
            db.execute("INSERT INTO meta VALUES(1,?)",(m.encoded(target).decode(),))
            checkpoint(deadline,p,lambda:tick(old_count+selected))
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:db.execute("ROLLBACK")
            raise
    bound(p)
    return target

@contextmanager
def sealed_file(p,expected_identity):
    """Native handle denies new writes, permits rename. Hash the exact handle.
    No reopening a path for the hash, no mutable staged bytes after hashing."""
    import ctypes as c,msvcrt
    from ctypes import wintypes as w
    k=c.WinDLL("kernel32",use_last_error=True);fn=k.CreateFileW
    fn.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,w.LPVOID,w.DWORD,w.DWORD,w.HANDLE];fn.restype=w.HANDLE
    p=m.plain(p,regular=True)
    h=fn(str(p),0x80000000,5,None,3,0x00200000,None)
    if not h or h==c.c_void_p(-1).value:raise OSError("publication immutable handle unavailable")
    try:fd=msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY)
    except BaseException:k.CloseHandle(h);raise
    with os.fdopen(fd,"rb") as f:
        st=os.fstat(f.fileno())
        if [st.st_dev,st.st_ino]!=expected_identity or st.st_size>MAX_FILE or m.identity(p)!=expected_identity:m.reject()
        digest=sha256();deadline=monotonic()+MAX_SECONDS
        for i,chunk in enumerate(iter(lambda:f.read(1024*1024),b"")):
            if monotonic()>=deadline:m.reject(409,"Publication checksum timeout")
            if i%64==0:bound(p)
            digest.update(chunk)
        if m.identity(p)!=expected_identity:m.reject()
        yield digest.hexdigest()

def pending(s,j,a,target,digest):
    """Protected exact successor; never re-authorize arbitrary recovery bytes."""
    if s.anchor()!=a:m.reject()
    s._write_protected(s.authority_path,dict(schema=m.BULK_SCHEMA,scope=s.key,binding=s.binding,pending=True,
        generation=target["generation"],revision=target["revision"],retainedCount=target["retainedCount"],
        priorDigest=m.digest(m.encoded(a)),publication=dict(jobId=j["jobId"],publishIntentId=j["publishIntentId"],
        approvalReceiptId=j["approvalReceiptId"],manifestDigest=j["manifestDigest"],attempt=j["attempt"],pathVersion=j.get("publicationPathVersion",1),target=target,fileDigest=digest)))

def exact_pending(s,j):
    high=s.authority()
    if high is None or not high.get("pending"):return None
    p=high.get("publication")
    if not isinstance(p,dict) or any(p.get(k)!=j.get(k) for k in ("jobId","publishIntentId","approvalReceiptId","manifestDigest","attempt")) or p.get("pathVersion",1)!=j.get("publicationPathVersion",1):m.reject()
    t=p["target"]
    if t["generation"]!=high["generation"] or t["revision"]!=high["revision"] or t["retainedCount"]!=high["retainedCount"] or not publication_matches(t,j):m.reject()
    return p

def install(s,j,source,descriptor,*,held_digest=None):
    """Idempotent pending completion. Source must be exact protected file.
    After replace the same target inode can be recognized on restart."""
    t=descriptor["target"];dest=s.db_path
    if m.identity(dest)!=t["dbIdentity"]:
        # The old DB must still be the exact base named by the old protected anchor.
        a=__import__("json").loads(provider_settings.protect(m.bounded(s.anchor_path,65536),True))
        if m.digest(m.encoded(a))!=s.authority()["priorDigest"] or m.identity(dest)!=a["dbIdentity"]:m.reject()
        def replace(h):
            if h!=descriptor["fileDigest"] or m.identity(source)!=t["dbIdentity"]:m.reject()
            os.replace(source,dest)
            if m.identity(dest)!=t["dbIdentity"]:m.reject()
            s.save_anchor(t);s.finish_authority(t)
        if held_digest is not None:
            # Caller retains the native deny-write handle across this replace.
            replace(held_digest)
        else:
            with sealed_file(source,t["dbIdentity"]) as h:replace(h)
    else:
        with sealed_file(dest,t["dbIdentity"]) as h:
            if h!=descriptor["fileDigest"]:m.reject()
            s.save_anchor(t);s.finish_authority(t)
    return t
def verify_target(p,a):
    with closing(sqlite3.connect(p.as_uri()+"?mode=ro",uri=True,isolation_level=None,timeout=.2)) as db:
        db.execute("PRAGMA trusted_schema=OFF");db.execute("PRAGMA query_only=ON");db.execute("BEGIN")
        if db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()!=m.TABLES:m.reject()
        expected=sorted([("index","by_bucket",m.BUCKET_INDEX),("index","sqlite_autoindex_items_1",None),("index","sqlite_autoindex_items_2",None),("index","sqlite_autoindex_receipts_1",None),("index","sqlite_autoindex_tree_1",None)],key=lambda x:x[1])
        if db.execute("SELECT type,name,sql FROM sqlite_master WHERE type!='table' ORDER BY name").fetchall()!=expected:m.reject()
        if db.execute("SELECT value FROM meta WHERE singleton=1").fetchall()!=[(m.encoded(a).decode(),)]:m.reject()
        r=db.execute("SELECT value FROM receipts WHERE id=?",(a["lastReceiptId"],)).fetchone()
        if r is None or m.digest(r[0].encode())!=a["lastReceiptDigest"]:m.reject()
        receipts={a["lastReceiptId"]}
        for row in rows_verified(db,a,monotonic()+MAX_SECONDS,p):receipts.add(row[7])
        if {r[0] for r in db.execute("SELECT id FROM receipts")}!=receipts:m.reject()
        db.execute("COMMIT")
