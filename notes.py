import json
import secrets
from hashlib import sha256
from threading import Lock
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

lock = Lock()


class Draft(BaseModel):
    body: str = Field(min_length=1)
    source: str
    id: UUID | None = None
    expected_version: str | None = None


def scan(folder):
    found = {}
    for path in folder.rglob("*.md"):
        if not path.resolve().is_relative_to(folder) or path.is_symlink():
            continue
        raw = path.read_bytes()
        header, _, body = raw.decode("utf8").replace("\r\n", "\n").partition("\n---\n")
        if not header.startswith("---\nnode_id: "):
            continue
        identity, _, source = header.removeprefix("---\nnode_id: ").partition("\nsource: ")
        uid = str(UUID(identity))
        if uid in found:
            raise HTTPException(409, "重复的节点 ID")
        found[uid] = (path, dict(id=uid, body=body, source=json.loads(source),
                                 expected_version=sha256(raw).hexdigest()))
    return found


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


def routes(current, database, token, checked_structure):
    router = APIRouter(prefix="/api/v1")

    def workspace():
        root = current()
        folder = root / "knowledge"
        if folder.resolve() != root.resolve() / "knowledge":
            raise HTTPException(409)
        engine = database(root)
        recover(folder, engine)
        return folder, engine

    @router.get("/notes")
    def notes():
        with lock:
            folder, _ = workspace()
            return [note for _, note in scan(folder).values()]

    @router.post("/capture")
    def capture(data: Draft, origin: str = Header(), x_session: str = Header(),
                idempotency_key: UUID = Header(), x_revision: int | None = Header(None)):
        if origin != "http://127.0.0.1:8765" or not secrets.compare_digest(x_session, token):
            raise HTTPException(403)
        with lock:
            folder, engine = workspace()
            records = scan(folder)
            request = str(idempotency_key)
            uid = str(data.id or uuid4())
            with engine.begin() as db:
                previous = db.scalar(text("SELECT node_id FROM note_operations WHERE request_id=:key"),
                                     {"key": request})
                if previous:
                    return records[previous][1]
                if data.id:
                    state = checked_structure(db, x_revision or 0)
                    if uid in state["aliases"]:
                        raise HTTPException(409, {"changes": ["此笔记已合并"]})
                if data.id and uid not in records:
                    raise HTTPException(409, "找不到原笔记")
                existing = records[uid][1] if data.id else {}
                if data.expected_version != existing.get("expected_version"):
                    raise HTTPException(409, {"current": existing})
                raw = f"---\nnode_id: {uid}\nsource: {json.dumps(data.source, ensure_ascii=False)}\n---\n{data.body}".encode()
                with (folder / (request + ".tmp")).open("xb") as file:
                    file.write(raw)
                db.execute(text("INSERT INTO note_operations VALUES (:key,:uid,:old,:new,0)"),
                           dict(key=request, uid=uid, old=data.expected_version, new=sha256(raw).hexdigest()))
            recover(folder, engine)
            return scan(folder)[uid][1]

    return router

