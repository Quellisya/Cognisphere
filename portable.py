"""Portable, verified snapshots. Restoring always creates a new workspace."""
import base64
import errno
import hashlib
import io
import json
import os
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path, PureWindowsPath
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
import notes

DB = "database/cognisphere.db"
META = "universe.json"
FILE_LIMIT = 10000
PACKAGE_FILES = {META, DB, "manifest.json"}
LIMIT = 128 * 1024 * 1024
FOLDERS = ("database", "knowledge", "attachments", "assets", "indexes", "backups")

def check(condition):
    if not condition:
        raise ValueError("Invalid backup")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def allowed(name):
    parts = name.split("/")
    return name in (DB, META) or (parts[0] == "knowledge" and name.lower().endswith(".md") and
        all(p and p not in (".","..") and not p.endswith((" ", ".")) and
            not PureWindowsPath(p).is_reserved() and not any(ord(c)<32 or c in '<>:"\\|?*' for c in p)
            for p in parts))

def checked_inventory(db):
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='note_operations'").fetchone():
        check(not db.execute("SELECT 1 FROM note_operations WHERE done=0 LIMIT 1").fetchone())
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='resources'").fetchone():
        return []
    return [{"node":node,"source":source,"text_sha256":expected,"original_sha256":digest(raw)}
            for node,source,expected,raw in db.execute(
                "SELECT node,source,digest,original FROM resources ORDER BY node,source,digest")]

def verify(root,attachments):
    manifest = json.loads((root/META).read_bytes())
    check(manifest["version"] == 1 and manifest["paths"] == list(FOLDERS))
    nodes = notes.scan(root/"knowledge")
    with closing(sqlite3.connect((root/DB).as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        check(db.execute("SELECT count(*) FROM sqlite_master WHERE type IN ('trigger','view') OR upper(sql) LIKE '%VIRTUAL TABLE%'").fetchone()==(0,))
        check(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)])
        check(not db.execute("PRAGMA foreign_key_check").fetchall())
        check(db.execute("SELECT id FROM workspaces").fetchall()==[(manifest["id"],)])
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        check(attachments==checked_inventory(db))
        if "note_operations" in tables:
            check(all(uid in nodes for uid, in db.execute("SELECT DISTINCT node_id FROM note_operations")))
        if "note_versions" in tables:
            for node,expected,raw in db.execute("SELECT node_id,version,raw FROM note_versions"):
                parsed=notes.parse_note(raw)
                check(node in nodes and digest(raw)==expected and parsed and parsed["id"]==node)
        if "resources" in tables:
            for node, expected, body in db.execute("SELECT node,digest,body FROM resources"):
                check(node in nodes and expected==digest(body.encode()))
        if "verification" in tables:
            tasks={row[0] for row in db.execute("SELECT id FROM cognitive_tasks")} if "cognitive_tasks" in tables else set()
            check(all(uid in tasks for uid, in db.execute("SELECT task FROM verification")))
        if "weekly_reports" in tables:
            events={row[0] for row in db.execute("SELECT id FROM contributions")} if "contributions" in tables else set()
            for week,revision,raw in db.execute("SELECT week,revision,snapshot FROM weekly_reports"):
                report=json.loads(raw)
                check(report["start"]==week and report["revision"]==revision and set(report["event_ids"])<=events)
        sky=set()
        if "sky" in tables:
            for raw, in db.execute("SELECT data FROM sky"):
                sky.update(x["id"] for x in json.loads(raw))
        if "knowledge_links" in tables:
            for node,target,kind in db.execute("SELECT node,target,kind FROM knowledge_links"):
                check(node in nodes and target in (sky if kind=="投影" else nodes))

def pack(root):
    output=io.BytesIO()
    with tempfile.TemporaryDirectory() as scratch, notes.lock:
        root=root.resolve()
        files={META:root/META}
        for path in (root/"knowledge").rglob("*.md"):
            files[path.relative_to(root).as_posix()]=path
        check(all(p.resolve()==p and allowed(n) for n,p in files.items()))
        dbfile=root/DB
        check(dbfile.resolve()==dbfile)
        snapshot=Path(scratch)/"snapshot.db"
        with closing(sqlite3.connect(dbfile.as_uri()+"?mode=ro", uri=True)) as original, closing(sqlite3.connect(snapshot)) as dest:
            original.backup(dest)
            attachments=checked_inventory(dest)
        files[DB]=snapshot
        check(len(files.keys()-PACKAGE_FILES)<=FILE_LIMIT and sum(p.stat().st_size for p in files.values())<=LIMIT)
        with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as archive:
            sums={}
            for name,path in files.items():
                raw=path.read_bytes()
                sums[name]=digest(raw)
                archive.writestr(name,raw)
            archive.writestr("manifest.json",json.dumps({"format":"cognisphere.backup.v1","sha256":sums,"attachments":attachments}))
            check(sum(entry.file_size for entry in archive.infolist())<=LIMIT)
        # The receiving endpoint also caps the complete ZIP, including its directory.
        check(output.tell()<=LIMIT)
    return output.getvalue()

def restore(raw,destination,current):
    dest=Path(destination)
    check(dest.is_absolute() and not dest.drive.startswith("\\") and dest.resolve()==dest and
          dest.parent.is_dir() and not dest.exists())
    with zipfile.ZipFile(io.BytesIO(raw)) as archive, tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        root=Path(tmp)/"staged"
        for folder in FOLDERS:
            (root/folder).mkdir(parents=True)
        entries=archive.infolist()
        names=[i.filename for i in entries]
        check(len(set(names)-PACKAGE_FILES)<=FILE_LIMIT and len({n.casefold() for n in names})==len(names) and
              sum(i.file_size for i in entries)<=LIMIT and all(n=="manifest.json" or allowed(n) for n in names))
        meta=json.loads(archive.read("manifest.json"))
        check(meta["format"]=="cognisphere.backup.v1" and set(meta["sha256"])==set(names)-{"manifest.json"} and {DB,META}<=set(names))
        for name,expected in meta["sha256"].items():
            data=archive.read(name)
            check(digest(data)==expected)
            target=root/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data)
        verify(root,meta["attachments"])
        # A restored data-only instance gets a fresh configuration namespace,
        # even if the same former path and stable workspace ID are reused.
        # Knowledge, note, workspace and projection identities remain intact.
        restored_manifest=json.loads((root/META).read_bytes())
        restored_manifest["profileInstanceId"]=str(uuid4())
        (root/META).write_text(json.dumps(restored_manifest,ensure_ascii=False),"utf8")
        # Restoring data does not renew permission to run background jobs.
        with closing(sqlite3.connect(root/DB)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='maintenance'").fetchone():
                for uid,raw_job in db.execute("SELECT id,data FROM maintenance").fetchall():
                    job=json.loads(raw_job)
                    changed=job["state"]=="处理中" or bool(job.get("paid")) or bool(job.get("auto"))
                    if changed:
                        if job["state"]=="处理中":
                            job["state"]="暂停"
                        # Old paid/automatic permission is historical only. A
                        # previously paused or failed job may not inherit it.
                        prior_paid,prior_auto=bool(job.get("paid")),bool(job.get("auto"))
                        job.update(paid=False,auto=False)
                        job["log"].append("恢复后重新确认（历史付费授权：%s，历史自动授权：%s）"%(prior_paid,prior_auto))
                        db.execute("UPDATE maintenance SET data=? WHERE id=?", (json.dumps(job),uid))
                db.commit()
        current.parent.mkdir(parents=True,exist_ok=True)
        temp=current.with_name(str(uuid4())+".tmp")
        try:
            temp.write_text(json.dumps({"path":str(dest)}),"utf8")
            root.rename(dest)
            try:
                temp.replace(current)
            except OSError as exc:
                # Never delete data at a published path. Report the usable copy.
                raise HTTPException(409,detail={"code":"restored_not_activated","restored_path":str(dest)}) from exc
        finally:
            temp.unlink(missing_ok=True)

def routes(current,authorize,active_workspace):
    router=APIRouter(prefix="/api/v1",dependencies=[Depends(authorize)])
    @router.post("/backup")
    def backup(preview: bool=False, path: str | None = None):
        try:
            data=pack(active_workspace(path))
            if preview:
                return {"data":base64.b64encode(data).decode("ascii")}
            return Response(data,media_type="application/zip",headers={"Content-Disposition":"attachment; filename=cognisphere.zip"})
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(409,"Backup unavailable") from exc
    @router.post("/restore")
    async def load(destination:str, request:Request):
        try:
            data=bytearray()
            async for chunk in request.stream():
                check(len(data)+len(chunk)<=LIMIT)
                data.extend(chunk)
            with notes.lock:
                restore(data,destination,current)
        except (ValueError, TypeError, KeyError, RuntimeError, EOFError, OSError, sqlite3.Error, zipfile.BadZipFile) as exc:
            if (getattr(exc, "errno", None) == errno.ENOSPC or
                    getattr(exc, "sqlite_errorcode", None) == getattr(sqlite3,"SQLITE_FULL",13)):
                raise HTTPException(507, "Insufficient space; current workspace unchanged") from exc
            raise HTTPException(422,"Invalid backup or destination; current workspace unchanged") from exc
        return {"path":destination}
    return router
