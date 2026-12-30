"""D2 local derived knowledge catalog. No model, note, graph or reward writes.

The catalog is instance-scoped in the local application directory, never the
portable workspace database. Product note journals and actual file stats are
observed; scanning a work item never calls notes.scan/library_api.context.
"""
from __future__ import annotations

from collections import defaultdict, deque
from contextlib import nullcontext
from itertools import islice
from hashlib import sha256
from pathlib import Path
from uuid import UUID
import json
import os
import sqlite3
from typing import Any

from sqlalchemy import text

import c3_changes as c3
import library_api as library
import notes
import surface_layout as surface
from d2_scanner import extract_refs

SCHEMA = """
CREATE TABLE IF NOT EXISTS d2_meta (key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS d2_file (
 path TEXT PRIMARY KEY, stamp TEXT NOT NULL, note_id TEXT, epoch INTEGER NOT NULL,
 allowed INTEGER NOT NULL, record TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS d2_file_note ON d2_file(note_id);
CREATE TABLE IF NOT EXISTS d2_catalog (
 id TEXT PRIMARY KEY, kind TEXT NOT NULL, note_id TEXT, version TEXT,
 revision TEXT NOT NULL, row_epoch INTEGER NOT NULL, title_norm TEXT,
 source_identity TEXT, record TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS d2_catalog_note ON d2_catalog(note_id);
CREATE INDEX IF NOT EXISTS d2_catalog_title ON d2_catalog(title_norm,id);
CREATE INDEX IF NOT EXISTS d2_catalog_source ON d2_catalog(source_identity,id);
CREATE TABLE IF NOT EXISTS d2_dep (
 src TEXT NOT NULL, target_note TEXT NOT NULL, kind TEXT NOT NULL,
 PRIMARY KEY(src,target_note,kind));
CREATE INDEX IF NOT EXISTS d2_dep_target ON d2_dep(target_note,src);
CREATE TABLE IF NOT EXISTS d2_dirty (
 item_id TEXT PRIMARY KEY, revision TEXT NOT NULL, reason TEXT NOT NULL);
"""


def canonical(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"))


def digest(x):
    return sha256(canonical(x).encode("utf-8")).hexdigest()


def meta(conn,key,default=None):
    row=conn.execute("SELECT value FROM d2_meta WHERE key=?",(key,)).fetchone()
    return json.loads(row[0]) if row else default


def set_meta(conn,key,value):
    conn.execute("INSERT OR REPLACE INTO d2_meta VALUES(?,?)",(key,canonical(value)))


def connect(home,root):
    identity=library.instance_key(Path(root))
    file=c3.local_state_path(Path(home)/"maintenance"/f"{identity}.sqlite3")
    file.parent.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(file,timeout=10,isolation_level=None)
    conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA busy_timeout=10000")
    conn.execute("PRAGMA secure_delete=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    return conn


def _folder(root):
    root=Path(root).resolve()
    folder=root/"knowledge"
    if folder.resolve()!=folder:
        raise ValueError("invalid knowledge folder")
    return folder


def _safe_file(folder,rel):
    p=folder/rel
    if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(folder):
        return None
    return p


def _files(folder):
    """Stat enumeration (metadata only), not a complete body reparse."""
    result={}
    if not folder.is_dir():return result
    for base,dirs,files in os.walk(folder,followlinks=False):
        parent=Path(base)
        dirs[:]=[d for d in dirs if not (parent/d).is_symlink() and
            not getattr(parent/d,"is_junction",lambda:False)() and (parent/d).resolve().is_relative_to(folder)]
        for name in files:
            if not name.endswith(".md"):continue
            p=parent/name
            try:
                if p.is_symlink() or not p.resolve().is_relative_to(folder):continue
                s=p.stat()
                result[p.relative_to(folder).as_posix()]=canonical([s.st_mtime_ns,s.st_size,getattr(s,"st_ino",0)])
            except OSError:
                # A changing/missing file is represented by old-row removal;
                # the next reconciliation will rediscover it.
                continue
    return result


def _identity(f):
    # Identify source without reading denied note bodies. App metadata is a
    # bounded header before the second --- line.
    # Disable buffered read-ahead: header inspection must not consume body
    # bytes of a denied source. Stop immediately on an invalid opening line.
    start=f.readline(1024).replace(b"\r\n",b"\n")
    if start!=b"---\n":return None
    uid=f.readline(1024).replace(b"\r\n",b"\n")
    if not uid.startswith(b"node_id: "):
        return None
    return str(UUID(uid[9:].strip().decode("ascii")))


MAX_F2_SOURCE_BYTES=2*1024*1024
class SourceLimit(RuntimeError):pass


def _authorized_bytes(f,limited=False):
    # Called only after reading and authorizing this same descriptor's UID.
    f.seek(0)
    raw=f.read(MAX_F2_SOURCE_BYTES+1) if limited else f.read()
    if limited and len(raw)>MAX_F2_SOURCE_BYTES:
        raise SourceLimit("F2 source exceeds bounded indexing limit; use full search")
    return raw


def _seq(db,table,column):
    return db.scalar(text(f"SELECT COALESCE(MAX({column}),0) FROM {table}")) if db.dialect.has_table(db,table) else 0


def _graph(home,root,engine):
    """One real metadata snapshot per catalog cycle, not per item."""
    with engine.begin() as db:
        sky=library.bodies(db)
        aliases=surface.aliases(db)
        layouts=surface.rows(db)
        workspace=db.scalar(text("SELECT id FROM workspaces"))
        links=list(c3.link_rows(db).values())
        evidence=c3.evidence_rows(db)
        epochs=dict(db.execute(text("SELECT node_id,MAX(seq) FROM note_versions GROUP BY node_id")).all()) if db.dialect.has_table(db,"note_versions") else {}
        membership=[_seq(db,"structure_history","revision"),_seq(db,surface.HISTORY,"seq"),_seq(db,"chronicle_changes","seq")]
        pending=bool(db.scalar(text("SELECT 1 FROM note_operations WHERE done=0 LIMIT 1"))) if db.dialect.has_table(db,"note_operations") else False
    policy=library.load_policy(home,root)
    write_policy=c3.load_policy(home,root)
    def resolve(uid):return surface.resolve(uid,aliases)
    scopes=defaultdict(set);owner=defaultdict(list);by_note_relations=defaultdict(list)
    proof_by_note=defaultdict(set)
    def add(uid,bid):
        if bid in sky:
            scopes[resolve(uid)].update(library.ancestors(bid,sky))
    for p in layouts:
        owner[resolve(p["sourceNoteId"])].append(p)
        for uid in set([p["sourceNoteId"],*p.get("noteRefs",[])]):
            add(uid,p["planetId"])
    for l in links:
        if l["kind"]=="投影":
            add(l["node"],l["target"]);continue
        rid=l["id"]
        managed=rid in evidence
        sources=sorted({resolve(p["noteId"]) for p in evidence.get(rid,{}).get("proofs",{}).values() if p.get("noteId")})
        relation={"id":rid,"node":resolve(l["node"]),"target":resolve(l["target"]),"kind":l["kind"],
                  "status":"managed" if managed else "legacy","managed":managed,"evidenceNoteIds":sources,
                  "proofRevision":digest(evidence.get(rid)) if managed else None}
        for uid in set((relation["node"],relation["target"])):
            by_note_relations[uid].append(relation)
        for uid in sources:
            proof_by_note[uid].update((relation["node"],relation["target"]))
    for values in by_note_relations.values():values.sort(key=lambda r:r["id"])
    return dict(sky=sky,aliases=aliases,layouts=layouts,workspaceId=workspace,scopes=scopes,owner=owner,
        relations=by_note_relations,proof_by_note=proof_by_note,policy=policy,write_policy=write_policy,
        epochs=epochs,membership=membership,pending=pending,
        # Changes to actual relation/plot/permission data include both older
        # v1 edits and v2 receipts. No guess from display source alone.
        graphRevision=digest([sky,aliases,layouts,links,evidence,policy,write_policy]))


def _scope(graph,note_id,rel=None):
    canonical_id=surface.resolve(note_id,graph["aliases"])
    members=graph["scopes"].get(canonical_id,set())
    sky=graph["sky"]
    galaxies=sorted(k for k in members if sky[k]["kind"]=="星系")
    planets=sorted(k for k in members if surface.is_planet(sky[k],sky))
    owners=graph["owner"].get(canonical_id,[])
    if owners:
        archived=all(not surface.active_body(p["planetId"],sky) for p in owners)
    else:
        archived=bool(planets) and all(not surface.active_body(p,sky) for p in planets)
    allowed=library.policy_for(graph["policy"],galaxies)["read"] and canonical_id==note_id
    return dict(galaxyIds=galaxies,planetIds=planets,archived=archived,allowed=allowed,
        strict=bool(rel and "严格本地" in Path(rel).parts))


def live_scope_revision(root,engine,home):
    """Fresh policy/identity/membership authority, including ABA, no sources."""
    with engine.begin() as db:
        membership=[_seq(db,"structure_history","revision"),_seq(db,surface.HISTORY,"seq"),_seq(db,"chronicle_changes","seq")]
    return digest([library.instance_key(Path(root)),library.load_policy(home,root)["revision"],
        c3.load_policy(home,root)["revision"],membership])


def live_graph(home,root,engine):
    """A single actual metadata snapshot for one trusted bounded batch."""
    return _graph(home,root,engine)


def live_change_token(home,root,engine):
    """Cheap product-journal fence; filesystem edits use stat reconciliation."""
    with engine.begin() as db:
        marks=[_seq(db,table,col) for table,col in (("note_versions","seq"),("structure_history","revision"),
            (surface.HISTORY,"seq"),("chronicle_changes","seq"),("c3_commits","rowid"),("c4_commits","rowid"),
            ("planet_lifecycle_changes","rowid"))]
        pending=bool(db.scalar(text("SELECT 1 FROM note_operations WHERE done=0 LIMIT 1"))) if db.dialect.has_table(db,"note_operations") else False
    return digest([library.instance_key(Path(root)),library.load_policy(home,root)["revision"],
        c3.load_policy(home,root)["revision"],marks,pending])


def _read_file(folder,rel,stamp,graph,limited=False):
    p=_safe_file(folder,rel)
    uid=None; epoch=0; allowed=True
    if not p:return dict(path=rel,stamp=stamp,note_id=None,epoch=0,allowed=1,record={"error":"source-missing"})
    try:
        with p.open("rb", buffering=0) as f:
            uid=_identity(f)
            if not uid:
                record={"error":"malformed-note"}
            else:
                epoch=graph["epochs"].get(uid,0)
                scope=_scope(graph,uid,rel)
                # Archive/denial headers establish only identity. Do not read
                # or store content for the unavailable active patrol.
                allowed=scope["allowed"] and not scope["archived"]
                if not allowed:
                    record={"error":None,"version":None,"title":"","titleNorm":"","sourceIdentity":None,"refs":[]}
                else:
                    raw=_authorized_bytes(f,limited)
                    n=notes.parse_note(raw)
                    if not n or n["id"]!=uid:
                        record={"error":"invalid-note"}
                    else:
                        title=library.title(n)
                        record=dict(error=None,version=n["expected_version"],title=title,titleNorm=c3.normalize(title),
                            sourceIdentity=c3.source_identity(n.get("source")),refs=extract_refs(n["body"],graph["workspaceId"]),
                            isAI=n.get("metadata",{}).get("kind")=="ai")
    except (OSError,ValueError,UnicodeError,TypeError,KeyError) as e:
        record={"error":"invalid-note"}
    except Exception as e:
        # notes.parse_note can reject malformed structured provenance.
        from fastapi import HTTPException
        if not isinstance(e,HTTPException):raise
        record={"error":"invalid-note"}
    return dict(path=rel,stamp=stamp,note_id=uid,epoch=epoch,allowed=int(allowed),record=record)


def _row_file(row):
    return {**dict(row),"record":json.loads(row["record"])}


def _rows_by_note(files):
    result=defaultdict(list)
    for x in files.values():
        if x["note_id"]:result[x["note_id"]].append(x)
    for entries in result.values():entries.sort(key=lambda r:r["path"])
    return result


def _item(graph,uid,files,plot=None):
    rel=files[0]["path"] if len(files)==1 else None
    scope=_scope(graph,uid,rel)
    if plot is not None:
        scope["archived"]=not surface.active_body(plot["planetId"],graph["sky"])
    source=files[0]["record"] if len(files)==1 else {}
    allowed=scope["allowed"] and not scope["archived"]
    # A denied item never leaks title/refs through an otherwise valid cache.
    error=("duplicate-note-id" if len(files)>1 else "missing-source" if not files else source.get("error")) if allowed else None
    refs=[{**r,"targetNoteId":surface.resolve(r["targetNoteId"],graph["aliases"])} for r in source.get("refs",[])] if allowed else []
    return dict(id=plot["knowledgeId"] if plot else uid,kind="knowledge" if plot else "note",
        knowledgeId=plot["knowledgeId"] if plot else None,noteId=uid,
        version=source.get("version") if allowed else None,sourceEpoch=graph["epochs"].get(uid,0),
        policyRevision=graph["policy"]["revision"],title=source.get("title","") if allowed else "",
        titleNorm=source.get("titleNorm","") if allowed else "",sourceIdentity=source.get("sourceIdentity") if allowed else None,
        refs=refs,formalRelations=graph["relations"].get(uid,[]) if allowed else [],
        isAI=bool(source.get("isAI")) if allowed else False,error=error,**scope)


def _invalid(rel,record):
    # No private path string is exposed to the browser or model.
    return dict(id="invalid:"+digest(rel),kind="invalid",knowledgeId=None,noteId=None,version=None,
        sourceEpoch=0,policyRevision=0,title="",titleNorm="",sourceIdentity=None,refs=[],
        formalRelations=[],isAI=False,allowed=True,archived=False,strict=True,error=record.get("error") or "invalid-note",
        planetIds=[],galaxyIds=[])


def _records(conn,ids=None):
    if ids is None:
        return {x["id"]:dict(x) for x in conn.execute("SELECT * FROM d2_catalog")}
    result={}
    for uid in ids:
        row=conn.execute("SELECT * FROM d2_catalog WHERE id=?",(uid,)).fetchone()
        if row:result[uid]=dict(row)
    return result


def _for_note(graph,uid,files):
    if uid in graph["aliases"]:return []
    owners=graph["owner"].get(uid,[])
    if owners:
        return [_item(graph,uid,files,plot) for plot in owners]
    return [_item(graph,uid,files)] if files else []


def item(conn,id):
    row=conn.execute("SELECT record,revision FROM d2_catalog WHERE id=?",(id,)).fetchone()
    return {**json.loads(row["record"]),"revision":row["revision"]} if row else None


def _bucket(conn,column,value,limit=50):
    if not value:return {"items":[],"total":0}
    # column comes only from the two fixed wrapper methods.
    where=f"{column}=?"
    count=conn.execute(f"SELECT COUNT(*) FROM d2_catalog WHERE {where}",(value,)).fetchone()[0]
    rows=conn.execute(f"SELECT record,revision FROM d2_catalog WHERE {where} ORDER BY id LIMIT ?",(value,min(500,max(1,int(limit)))))
    return {"total":count,"items":[{**json.loads(r["record"]),"revision":r["revision"]} for r in rows]}


def _bucket_ids(conn,column,value):
    # The scanner emits a single grouped candidate at the stable first
    # readable representative, not 10,000 identical candidate records.
    return {r[0] for r in conn.execute(f"SELECT id FROM d2_catalog WHERE {column}=? ORDER BY id LIMIT 1",(value,))} if value else set()


def _neighbors(conn,id):
    row=conn.execute("SELECT note_id FROM d2_catalog WHERE id=?",(id,)).fetchone()
    found=set()
    if row and row[0]:
        found.update(r[0] for r in conn.execute("SELECT src FROM d2_dep WHERE target_note=?",(row[0],)))
    found.update(r[0] for r in conn.execute("SELECT c.id FROM d2_dep d JOIN d2_catalog c ON c.note_id=d.target_note WHERE d.src=?",(id,)))
    return found-{id}


def _affected_direct(conn,id):
    row=conn.execute("SELECT note_id FROM d2_catalog WHERE id=?",(id,)).fetchone()
    found=set()
    if row and row[0]:found.update(r[0] for r in conn.execute("SELECT src FROM d2_dep WHERE target_note=?",(row[0],)))
    # A reference's target does not depend on the referrer; formal claim
    # endpoints do share proof/relationship state.
    found.update(r[0] for r in conn.execute("SELECT c.id FROM d2_dep d JOIN d2_catalog c ON c.note_id=d.target_note WHERE d.src=? AND d.kind!='explicit-ref'",(id,)))
    return found-{id}


def _reverse_closure(conn,seeds):
    seen=set(seeds);queue=deque(seeds)
    while queue:
        uid=queue.popleft()
        row=conn.execute("SELECT note_id FROM d2_catalog WHERE id=?",(uid,)).fetchone()
        if not row or not row[0]:continue
        for r in conn.execute("SELECT DISTINCT src FROM d2_dep WHERE target_note=? AND kind IN ('explicit-ref','dependency')",(row[0],)):
            if r[0] not in seen:seen.add(r[0]);queue.append(r[0])
    return seen


def _deps(graph,row):
    result={(r["targetNoteId"],"explicit-ref") for r in row.get("refs",[])}
    uid=row.get("noteId")
    for r in row.get("formalRelations",[]):
        for n in [r["node"],r["target"],*r["evidenceNoteIds"]]:
            if n!=uid:result.add((n,"formal-evidence"))
        if r["kind"]=="依赖" and uid==r["node"]:result.add((r["target"],"dependency"))
    for n in graph["proof_by_note"].get(uid,[]):
        if n!=uid:result.add((n,"evidence-reverse"))
    return result


def _bounded_rows(rows,window):
    if not window:
        yield from rows
        return
    it=iter(rows)
    while batch:=list(islice(it,8)):
        with window():
            yield from batch

def refresh(conn,home,root,engine,*,on_progress=None,source_signal=False,parallel_import=False,graph_snapshot=None,read_window=None):
    """Reconcile stat/journal metadata once, parse only changed source files.

    Initial/index-membership changes enumerate canonical metadata; ordinary
    source edits compose only affected items. The final local publication is
    one transaction so scans never read a partially rebuilt catalog.
    """
    root=Path(root);folder=_folder(root)
    graph=graph_snapshot if graph_snapshot is not None else _graph(home,root,engine)
    previous_graph=meta(conn,"graphRevision")
    full=previous_graph!=graph["graphRevision"]
    oldfiles={r["path"]:_row_file(r) for r in conn.execute("SELECT * FROM d2_file")}
    stats=_files(folder)
    newfiles={};changed_paths=set();changed_notes=set();parsed=0;audited=0
    # A small rotating check catches external edits preserving size/mtime.
    ordered=sorted(stats)
    audit_start=meta(conn,"auditOffset",0)
    audit=set(ordered[audit_start:audit_start+32]) if ordered else set()
    # A one-shot directory signal can combine ordinary changes with edits
    # preserving size and mtime. Audit unchanged readable bytes too, but
    # only reparse and publish actual changes.
    if source_signal and oldfiles:
        audit=set(ordered)
    next_audit=0 if audit_start+32>=len(ordered) else audit_start+32
    # Only F2's initial bulk import opts in. Workers see one immutable graph
    # and no DB connection. Bound outstanding work even on pre-3.14 Python.
    if parallel_import and not oldfiles and len(stats)>=256:
        from concurrent.futures import ThreadPoolExecutor
        def read(rel):
            return _read_file(folder,rel,stats[rel],graph,bool(read_window))
        with ThreadPoolExecutor(max_workers=8) as pool:
            batch_size=8 if read_window else 128
            for start in range(0,len(ordered),batch_size):
                batch=ordered[start:start+batch_size]
                with read_window() if read_window else nullcontext():
                    newfiles.update(zip(batch,pool.map(read,batch)))
        parsed=len(newfiles)
        changed_paths.update(newfiles)
        changed_notes.update(row["note_id"] for row in newfiles.values() if row["note_id"])
    for i,(rel,stamp) in enumerate(_bounded_rows(stats.items() if not newfiles else (),read_window),1):
        old=oldfiles.get(rel)
        uid=old["note_id"] if old else None
        permitted=(_scope(graph,uid,rel) if uid else None)
        allowed=bool(permitted and permitted["allowed"] and not permitted["archived"])
        epoch=graph["epochs"].get(uid,0)
        reread=not old or old["stamp"]!=stamp or (uid and (old["epoch"]!=epoch or bool(old["allowed"])!=allowed))
        # A file can keep its stamp while its header changes identity. Never
        # authorize the current bytes using only the previous catalog UID.
        if not reread and rel in audit:
            p=_safe_file(folder,rel)
            audited+=1
            try:
                if not p:reread=True
                else:
                    with p.open("rb",buffering=0) as f:
                        fresh_uid=_identity(f)
                        if fresh_uid!=uid:
                            reread=True
                        elif fresh_uid:
                            fresh_scope=_scope(graph,fresh_uid,rel)
                            fresh_allowed=fresh_scope["allowed"] and not fresh_scope["archived"]
                            if bool(old["allowed"])!=fresh_allowed:
                                reread=True
                            elif fresh_allowed:
                                reread=sha256(_authorized_bytes(f,bool(read_window))).hexdigest()!=old["record"].get("version")
            except (OSError,ValueError,UnicodeError,TypeError,KeyError):reread=True
        if reread:
            row=_read_file(folder,rel,stamp,graph,bool(read_window));parsed+=1
        else:row=old
        newfiles[rel]=row
        if old!=row:
            changed_paths.add(rel)
            for u in (uid,row["note_id"]):
                if u:changed_notes.add(u)
        if on_progress and (i%128==0 or i==len(stats)):on_progress(dict(phase="indexing",examined=i,totalFiles=len(stats),parsedFiles=parsed))
    for rel,old in oldfiles.items():
        if rel not in newfiles:
            changed_paths.add(rel)
            if old["note_id"]:changed_notes.add(old["note_id"])
    bynote=_rows_by_note(newfiles)
    oldinvalid=set()
    candidates={}
    if full:
        oldrows=_records(conn)
        for uid in set(bynote)|set(graph["owner"]):
            for row in _for_note(graph,uid,bynote.get(uid,[])):candidates[row["id"]]=row
        for rel,f in newfiles.items():
            if not f["note_id"]:
                row=_invalid(rel,f["record"]);candidates[row["id"]]=row
    else:
        ids=set()
        for uid in changed_notes:
            ids.update(x[0] for x in conn.execute("SELECT id FROM d2_catalog WHERE note_id=?",(uid,)))
            for row in _for_note(graph,uid,bynote.get(uid,[])):
                candidates[row["id"]]=row;ids.add(row["id"])
        for rel in changed_paths:
            old=oldfiles.get(rel)
            new=newfiles.get(rel)
            if old and not old["note_id"]:ids.add("invalid:"+digest(rel))
            if new and not new["note_id"]:
                row=_invalid(rel,new["record"]);candidates[row["id"]]=row;ids.add(row["id"])
        oldrows=_records(conn,ids)
    diffs={uid for uid in oldrows.keys()|candidates.keys()
           if uid not in oldrows or uid not in candidates or json.loads(oldrows[uid]["record"])!=candidates[uid]}
    affected=set(diffs)
    # Pre-change reverse links and old bucket membership must also be dirty.
    for uid in diffs:
        old=oldrows.get(uid)
        if old:
            affected.update(_affected_direct(conn,uid))
            affected.update(_bucket_ids(conn,"title_norm",old["title_norm"]))
            affected.update(_bucket_ids(conn,"source_identity",old["source_identity"]))
    if oldrows and diffs:affected.update(_reverse_closure(conn,affected))
    if on_progress:on_progress(dict(phase="publishing",stage="before-transaction",examined=len(stats),totalFiles=len(stats),parsedFiles=parsed))
    conn.execute("BEGIN IMMEDIATE")
    try:
        for rel in changed_paths:
            f=newfiles.get(rel)
            if f:
                conn.execute("INSERT OR REPLACE INTO d2_file VALUES(?,?,?,?,?,?)",
                    (rel,f["stamp"],f["note_id"],f["epoch"],f["allowed"],canonical(f["record"])))
            else:conn.execute("DELETE FROM d2_file WHERE path=?",(rel,))
        epoch=meta(conn,"indexEpoch",0)
        if diffs:epoch+=1
        for uid in diffs:
            conn.execute("DELETE FROM d2_dep WHERE src=?",(uid,))
            row=candidates.get(uid)
            if not row:
                conn.execute("DELETE FROM d2_catalog WHERE id=?",(uid,));continue
            row_epoch=oldrows.get(uid,{}).get("row_epoch",0)+1
            revision=digest([row,row_epoch,epoch])
            conn.execute("INSERT OR REPLACE INTO d2_catalog VALUES(?,?,?,?,?,?,?,?,?)",
                 (uid,row["kind"],row["noteId"],row["version"],revision,row_epoch,
                  row["titleNorm"] or None,row["sourceIdentity"],canonical(row)))
            conn.executemany("INSERT OR IGNORE INTO d2_dep VALUES(?,?,?)",[(uid,other,kind) for other,kind in _deps(graph,row)])
        # Genuine reverse prerequisite/reference chains can affect downstream
        # users; only traverse that actual direction, not an undirected network.
        for uid in diffs:
            affected.update(_affected_direct(conn,uid))
            row=candidates.get(uid)
            if row:
                affected.update(_bucket_ids(conn,"title_norm",row["titleNorm"]))
                affected.update(_bucket_ids(conn,"source_identity",row["sourceIdentity"]))
        if diffs:affected.update(_reverse_closure(conn,affected))
        # A neighbor's unchanged raw bytes may depend on a changed source.
        # Advance its index revision too: an old batch cannot acknowledge
        # a new dirty event with a previously observed identical raw hash.
        for uid in affected-diffs:
            prior=conn.execute("SELECT row_epoch,record FROM d2_catalog WHERE id=?",(uid,)).fetchone()
            if prior:
                row_epoch=prior["row_epoch"]+1
                conn.execute("UPDATE d2_catalog SET revision=?,row_epoch=? WHERE id=?",
                    (digest([json.loads(prior["record"]),row_epoch,epoch]),row_epoch,uid))
        for uid in affected:
            seq=conn.execute("SELECT revision FROM d2_catalog WHERE id=?",(uid,)).fetchone()
            revision=seq[0] if seq else "missing:"+digest([uid,epoch])
            conn.execute("INSERT OR REPLACE INTO d2_dirty VALUES(?,?,?)",
                         (uid,revision,"source-or-scope-change" if uid in diffs else "direct-dependency-or-bucket"))
        revision=current_revision(conn)
        if diffs or not revision:
            revision=digest([epoch,[(r[0],r[1]) for r in conn.execute("SELECT id,revision FROM d2_catalog ORDER BY id")]])
            set_meta(conn,"indexRevision",revision)
        set_meta(conn,"indexEpoch",epoch)
        set_meta(conn,"auditOffset",next_audit)
        set_meta(conn,"graphRevision",graph["graphRevision"])
        set_meta(conn,"workspaceId",graph["workspaceId"])
        set_meta(conn,"sourceJournalPending",graph["pending"])
        set_meta(conn,"metrics",dict(parsedFiles=parsed,statFiles=len(stats),auditedFiles=audited,
            metadataRebuilt=full,changed=len(diffs),affectedCount=len(affected)))
        # The worker may throw on cancellation, stale authority or switched
        # workspace. This final callback is guard-only; do not write from
        # another connection while this transaction holds the local lock.
        if on_progress:on_progress(dict(phase="publishing",stage="before-commit",examined=len(stats),totalFiles=len(stats),parsedFiles=parsed))
        conn.commit()
    except BaseException:
        conn.rollback();raise
    counts={row[0]:row[1] for row in conn.execute("SELECT kind,COUNT(*) FROM d2_catalog GROUP BY kind")}
    return dict(revision=revision,total=sum(counts.values()),counts=counts,changed=len(diffs),dirtyCount=dirty_count(conn),
        parsedFiles=parsed,statFiles=len(stats),auditedFiles=audited,affectedIds=sorted(affected),indexEpoch=epoch,metadataRebuilt=full)


def current_revision(conn):return meta(conn,"indexRevision","")
def dirty_count(conn):return conn.execute("SELECT COUNT(*) FROM d2_dirty").fetchone()[0]


def snapshot(conn):
    revision=current_revision(conn)
    counts={r[0]:r[1] for r in conn.execute("SELECT kind,COUNT(*) FROM d2_catalog GROUP BY kind")} if revision else {}
    metrics=meta(conn,"metrics",{})
    return dict(revision=revision or None,total=sum(counts.values()) if revision else None,counts=counts,
        dirtyCount=dirty_count(conn),indexEpoch=meta(conn,"indexEpoch",0),**metrics)


def manifest(conn,mode="full"):
    """Stable keyset order: caller persists this manifest once before scan."""
    sql="SELECT id,revision FROM d2_catalog ORDER BY id" if mode=="full" else "SELECT item_id,revision FROM d2_dirty ORDER BY item_id"
    yield from (dict(id=r[0],revision=r[1]) for r in conn.execute(sql))


def dirty_ids(conn,limit=200):return [r[0] for r in conn.execute("SELECT item_id FROM d2_dirty ORDER BY item_id LIMIT ?",(limit,))]


def ack_dirty(conn,id,revision):
    return bool(conn.execute("DELETE FROM d2_dirty WHERE item_id=? AND revision=?",(id,revision)).rowcount)


def _lookup_note(conn,note_id):
    row=conn.execute("SELECT record,revision FROM d2_catalog WHERE note_id=? ORDER BY id LIMIT 1",(note_id,)).fetchone()
    return {**json.loads(row["record"]),"revision":row["revision"]} if row else None


def source_current(root,engine,home,note_id,expected_version,conn,*,graph=None):
    """Fresh actual source/version and live permissions, not cached assertion."""
    indexed=_lookup_note(conn,note_id)
    if not indexed or not indexed["allowed"] or indexed["archived"] or indexed["error"] or indexed["version"]!=expected_version:
        return False
    graph=graph if graph is not None else _graph(home,root,engine)
    f=list(conn.execute("SELECT path FROM d2_file WHERE note_id=?",(note_id,)))
    if len(f)!=1:return False
    scope=_scope(graph,note_id,f[0][0])
    if not scope["allowed"] or scope["archived"] or graph["epochs"].get(note_id,0)!=indexed["sourceEpoch"]:
        return False
    # Actual source move/permission withdrawal behind old index is a denial.
    p=_safe_file(_folder(root),f[0][0])
    try:
        if not p:return False
        with p.open("rb",buffering=0) as f:
            if _identity(f)!=note_id:return False
            return sha256(_authorized_bytes(f)).hexdigest()==expected_version
    except (OSError,ValueError,UnicodeError):return False


class Lookup:
    def __init__(self,conn,root,engine,home=None):
        self.conn=conn;self.root=Path(root);self.engine=engine
        dbpath=conn.execute("PRAGMA database_list").fetchone()[2]
        self.home=Path(home) if home is not None else Path(dbpath).parent.parent
        self._graph=None
    def by_note(self,note_id):return _lookup_note(self.conn,note_id)
    def graph(self):
        if self._graph is None:self._graph=_graph(self.home,self.root,self.engine)
        return self._graph
    def by_title(self,title_norm,limit=50):return _bucket(self.conn,"title_norm",title_norm,limit)
    def by_source(self,source_identity,limit=50):return _bucket(self.conn,"source_identity",source_identity,limit)
    def neighbors(self,item_id):return sorted(_neighbors(self.conn,item_id))
    def proof(self,relation_id):
        graph=self.graph()
        with self.engine.begin() as db:
            if not db.dialect.has_table(db,"c3_relation_evidence"):return None
            raw=db.scalar(text("SELECT record FROM c3_relation_evidence WHERE relation_id=:id"),dict(id=relation_id))
            if not raw:return None
            edge=db.execute(text("SELECT * FROM knowledge_links WHERE id=:id"),dict(id=relation_id)).mappings().first()
            if not edge:return None
            bundle=json.loads(raw);records={}
            needed={edge["node"],edge["target"],*(x["noteId"] for x in bundle.get("proofs",{}).values())}
            for uid in needed:
                rows=self.conn.execute("SELECT path FROM d2_file WHERE note_id=?",(uid,)).fetchall()
                if len(rows)!=1:continue
                scope=_scope(graph,uid,rows[0][0])
                if not scope["allowed"] or scope["archived"]:continue
                p=_safe_file(_folder(self.root),rows[0][0])
                if not p:continue
                try:
                    with p.open("rb",buffering=0) as f:
                        if _identity(f)!=uid:continue
                        n=notes.parse_note(_authorized_bytes(f))
                    if n and n["id"]==uid:records[uid]=(p,n)
                except (OSError,ValueError,TypeError):continue
            evaluated=c3.proof_state(db,dict(edge),bundle,records,graph["aliases"])
            evidence=[]
            for p in evaluated["evidence"]:
                evidence.append({k:p.get(k) for k in ("id","noteId","sourceVersion","currentVersion","offset","sourceOffset","length",
                    "claim","conditions","method","originIds","stance","valid","independent","withdrawn","conflict")})
            return {**{k:v for k,v in evaluated.items() if k!="evidence"},"evidence":evidence}
