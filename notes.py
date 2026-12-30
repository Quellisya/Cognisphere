import json
from hashlib import sha256
from datetime import datetime,timezone
from threading import Lock
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

lock = Lock()


class Draft(BaseModel):
    body: str = Field(min_length=1)
    source: str
    id: UUID | None = None
    expected_version: str | None = None


def parse_note(raw):
    header, _, body = raw.decode("utf8").replace("\r\n", "\n").partition("\n---\n")
    if not header.startswith("---\nnode_id: "):
        return None
    identity, _, source = header.removeprefix("---\nnode_id: ").partition("\nsource: ")
    uid = str(UUID(identity))
    source,separator,meta=source.partition("\nmetadata: ")
    record=dict(id=uid,body=body,source=json.loads(source),expected_version=sha256(raw).hexdigest())
    if separator:
        metadata=json.loads(meta)
        if not isinstance(metadata,dict) or metadata.get("kind")!="ai" or metadata.get("origin")!="guide-reply":
            raise HTTPException(409,"无法读取笔记的结构化来源")
        record["metadata"]=metadata
    return record


def scan(folder):
    found={}
    for path in folder.rglob("*.md"):
        if not path.resolve().is_relative_to(folder) or path.is_symlink():
            continue
        record=parse_note(path.read_bytes())
        if record is None:
            continue
        uid=record["id"]
        if uid in found:
            raise HTTPException(409,"重复的节点 ID")
        found[uid]=(path,record)
    return found


def record_version(db,uid,raw,operation,*,existing=False):
    version=sha256(raw).hexdigest()
    db.execute(text("""CREATE TABLE IF NOT EXISTS note_versions (
        seq INTEGER PRIMARY KEY,node_id TEXT NOT NULL,version TEXT NOT NULL,raw BLOB NOT NULL,
        at TEXT NOT NULL,operation TEXT NOT NULL)"""))
    if existing and db.scalar(text("SELECT COUNT(*) FROM note_versions WHERE node_id=:id AND version=:v"),dict(id=uid,v=version)):
        return
    db.execute(text("INSERT INTO note_versions(node_id,version,raw,at,operation) VALUES (:id,:v,:raw,:at,:op)"),
        dict(id=uid,v=version,raw=raw,at=datetime.now(timezone.utc).isoformat(),op=operation))


def versions(db,record):
    rows=[]; seen=set()
    uid=record["id"];current=record["expected_version"]
    if db.dialect.has_table(db,"note_versions"):
        for row in db.execute(text("SELECT version,at,operation FROM note_versions WHERE node_id=:id ORDER BY seq DESC"),dict(id=uid)).mappings():
            if row["version"] in seen:continue
            seen.add(row["version"]);rows.append(dict(row,current=row["version"]==current))
    if current not in seen:
        rows.insert(0,dict(version=current,at=None,operation="current",current=True))
    return rows


def version_bytes(db,records,uid,version):
    path,record=records[uid]
    if record["expected_version"]==version:
        raw=path.read_bytes()
    elif db.dialect.has_table(db,"note_versions"):
        raw=db.scalar(text("SELECT raw FROM note_versions WHERE node_id=:id AND version=:v ORDER BY seq DESC LIMIT 1"),dict(id=uid,v=version))
    else:raw=None
    if raw is None or sha256(raw).hexdigest()!=version:
        raise HTTPException(404,"历史版本不存在或已失效")
    parsed=parse_note(raw)
    if not parsed or parsed["id"]!=uid:
        raise HTTPException(409,"历史版本身份无效")
    return raw,parsed


def recover(folder, engine):
    with engine.begin() as db:
        db.execute(text("""CREATE TABLE IF NOT EXISTS note_operations (
            request_id TEXT PRIMARY KEY, node_id TEXT, old_hash TEXT,
            new_hash TEXT, done INTEGER DEFAULT 0)"""))
        for row in db.execute(text("SELECT * FROM note_operations WHERE done=0")).mappings().all():
            uid = row["node_id"]
            path, note = scan(folder).get(uid, (folder / f"{uid}.md", {}))
            digest = note.get("expected_version")
            if digest != row["new_hash"]:
                staged = folder / (row["request_id"] + ".tmp")
                if (digest != row["old_hash"] or (not note and path.exists())
                        or staged.is_symlink() or sha256(staged.read_bytes()).hexdigest() != row["new_hash"]):
                    raise HTTPException(409, "待恢复笔记已变化，请检查文件")
                staged.replace(path)
            db.execute(text("UPDATE note_operations SET done=1 WHERE request_id=:request_id"), dict(row))



def write_capture(folder,engine,data,idempotency_key,checked_structure=None,*,x_revision=None,metadata=None,new_id=None):
    """Existing note journal, shared by explicit AI-note capture.

    Caller holds notes.lock and has performed workspace recovery. AI origin
    is internal-only metadata signed by the guide, never a client field on
    ordinary capture. Editing preserves existing provenance exactly.
    """
    records=scan(folder)
    request=str(idempotency_key)
    uid=str(new_id or data.id or uuid4())
    with engine.begin() as db:
        db.exec_driver_sql("BEGIN IMMEDIATE")
        previous=db.scalar(text("SELECT node_id FROM note_operations WHERE request_id=:key"),{"key":request})
        if previous:
            existing=records[previous][1]
            if metadata is not None and (previous!=uid or existing.get("metadata",{}).get("replyId")!=metadata["replyId"]):
                raise HTTPException(409,"重复请求键不属于本次 AI 回复")
            return existing
        if new_id is not None and uid in records:
            existing=records[uid][1]
            if existing.get("metadata",{}).get("replyId")!=metadata["replyId"]:
                raise HTTPException(409,"AI 笔记身份冲突")
            return existing
        if data.id:
            state=checked_structure(db,x_revision or 0)
            if uid in state["aliases"]:
                raise HTTPException(409,{"changes":["此笔记已合并"]})
            if uid not in records:
                raise HTTPException(409,"找不到原笔记")
        existing=records[uid][1] if data.id else {}
        if data.expected_version!=existing.get("expected_version"):
            raise HTTPException(409,{"current":existing})
        if data.id and (original:=existing.get("metadata")):
            if data.source!=existing["source"]:
                raise HTTPException(409,"AI 笔记来源不可改为普通笔记，原来源保留")
            metadata=original
        meta_line="\nmetadata: "+json.dumps(metadata,ensure_ascii=False) if metadata is not None else ""
        raw=f"---\nnode_id: {uid}\nsource: {json.dumps(data.source,ensure_ascii=False)}{meta_line}\n---\n{data.body}".encode()
        if existing:
            previous_raw=records[uid][0].read_bytes()
            if sha256(previous_raw).hexdigest()!=existing["expected_version"]:
                raise HTTPException(409,"原文已变化，请重新读取")
            record_version(db,uid,previous_raw,"previous",existing=True)
        record_version(db,uid,raw,"edit" if existing else "create")
        with (folder/(request+".tmp")).open("xb") as file:
            file.write(raw)
        db.execute(text("INSERT INTO note_operations VALUES (:key,:uid,:old,:new,0)"),
                   dict(key=request,uid=uid,old=data.expected_version,new=sha256(raw).hexdigest()))
    recover(folder,engine)
    return scan(folder)[uid][1]


def restore_version(folder,engine,uid,version,expected,request_id):
    records=scan(folder);request=str(request_id)
    if uid not in records:raise HTTPException(404,"笔记已失效")
    path,current=records[uid]
    with engine.begin() as db:
        db.exec_driver_sql("BEGIN IMMEDIATE")
        prior=db.execute(text("SELECT node_id,new_hash FROM note_operations WHERE request_id=:key"),dict(key=request)).first()
        if prior:
            if prior[0]!=uid or prior[1]!=version:raise HTTPException(409,"重复键不属于本次恢复")
            return current
        if current["expected_version"]!=expected:raise HTTPException(409,"当前笔记版本已改变，请重新预览")
        if db.dialect.has_table(db,"structure_history"):
            aliases=json.loads(db.scalar(text("SELECT aliases FROM structure_history ORDER BY revision DESC LIMIT 1")) or "{}")
            if uid in aliases:raise HTTPException(409,"笔记已合并，不能恢复原别名")
        raw,target=version_bytes(db,records,uid,version)
        if target.get("metadata")!=current.get("metadata") or (current.get("metadata") and target["source"]!=current["source"]):
            raise HTTPException(409,"笔记类型或来源不一致，无法恢复")
        if current["expected_version"]==version:return current
        old=path.read_bytes()
        if sha256(old).hexdigest()!=expected:raise HTTPException(409,"原文已变化，请重新读取")
        record_version(db,uid,old,"previous",existing=True)
        record_version(db,uid,raw,"restore")
        with (folder/(request+".tmp")).open("xb") as f:f.write(raw)
        db.execute(text("INSERT INTO note_operations VALUES(:key,:uid,:old,:new,0)"),dict(key=request,uid=uid,old=expected,new=version))
    recover(folder,engine)
    return scan(folder)[uid][1]

def routes(current, database, authorize, checked_structure):
    router = APIRouter(prefix="/api/v1")

    def workspace(path=None):
        root = current(path)
        folder = root / "knowledge"
        if folder.resolve() != root.resolve() / "knowledge":
            raise HTTPException(409)
        engine = database(root)
        recover(folder, engine)
        return folder, engine

    @router.get("/notes")
    def notes(path: str | None = None):
        with lock:
            folder, _ = workspace(path)
            return [note for _, note in scan(folder).values()]

    @router.post("/capture", dependencies=[Depends(authorize)])
    def capture(data: Draft,
                idempotency_key: UUID = Header(), x_revision: int | None = Header(None),
                path: str | None = None):
        with lock:
            folder, engine = workspace(path)
            return write_capture(folder,engine,data,idempotency_key,checked_structure,x_revision=x_revision)

    return router
