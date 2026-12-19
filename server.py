from ai import Message, complete
from typing import Literal
import json
import notes
import os
import secrets
from pathlib import Path
from uuid import uuid4

import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import URL, create_engine, text
from sqlalchemy.pool import NullPool
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.trustedhost import TrustedHostMiddleware

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
token = secrets.token_urlsafe()
home = Path(os.getenv("COGNISPHERE_HOME", Path.home() / ".cognisphere"))
current = home / "current.json"


class Workspace(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80)
    path: str = Field(min_length=1)


def database(root):
    url = URL.create("sqlite", database=str(root / "database" / "cognisphere.db"))
    return create_engine(url, poolclass=NullPool)


@app.get("/api/session")
def session():
    workspace = None
    bodies = []
    if current.exists():
        root = Path(json.loads(current.read_text("utf8"))["path"])
        manifest = json.loads((root / "universe.json").read_text("utf8"))
        with database(root).connect() as db:
            if db.dialect.has_table(db, 'sky'):
                bodies = json.loads(db.scalar(text('SELECT data FROM sky WHERE id=1')))
            name = db.scalar(text("SELECT name FROM workspaces WHERE id=:id"), manifest)
            if name is None:
                raise HTTPException(409)
            workspace = Workspace(name=name, path=str(root))
    return {"token": token, "workspace": workspace, "bodies": bodies}


def authorize(origin: str = Header(), x_session: str = Header()):
    if origin != "http://127.0.0.1:8765" or not secrets.compare_digest(x_session, token):
        raise HTTPException(403)


@app.post("/api/chat", dependencies=[Depends(authorize)])
def chat(data: Message):
    return complete(data)


@app.post("/api/workspace", dependencies=[Depends(authorize)])
def create(data: Workspace):
    try:
        return initialize(data)
    except (OSError, SQLAlchemyError, ValueError) as error:
        raise HTTPException(409, "Cannot initialize workspace") from error


def initialize(data):
    root = Path(data.path)
    if not root.is_absolute() or root.drive.startswith("\\"):
        raise HTTPException(422)
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise HTTPException(409)
    folders = ["database", "knowledge", "attachments", "assets", "indexes", "backups"]
    for folder in folders:
        (root / folder).mkdir()
    uid = str(uuid4())
    with database(root).begin() as db:
        db.execute(text("CREATE TABLE workspaces (id TEXT PRIMARY KEY, name TEXT NOT NULL)"))
        db.execute(text("INSERT INTO workspaces VALUES (:id, :name)"), {"id": uid, "name": data.name})
    manifest = {"id": uid, "version": 1, "paths": folders}
    (root / "universe.json").write_text(json.dumps(manifest), "utf8")
    home.mkdir(parents=True, exist_ok=True)
    pending = home / f"{uid}.tmp"
    pending.write_text(json.dumps({"path": str(root)}), "utf8")
    pending.replace(current)
    return data


app.include_router(notes.routes(lambda: Path(json.loads(current.read_text("utf8"))["path"]), database, token))
class Body(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str = Field(min_length=1, max_length=80)
    kind: Literal["星系", "天体"]
    parent: str
    x: int = Field(ge=0, le=100)
    y: int = Field(ge=0, le=100)
    color: Literal["#88ccff", "#ffbb55", "#de99ff"]


@app.put("/api/bodies")
def save_bodies(path: str, bodies: list[Body], origin: str = Header(), x_session: str = Header()):
    if origin != "http://127.0.0.1:8765" or not secrets.compare_digest(x_session, token):
        raise HTTPException(403)
    root = Path(json.loads(current.read_text("utf8"))["path"])
    if str(root) != path:
        raise HTTPException(409)
    parents = {body.id: body.parent for body in bodies}
    if "" in parents or len(parents) != len(bodies):
        raise HTTPException(422)
    checked = set()
    for node in parents:
        chain = set()
        while node and node not in checked:
            if node in chain or node not in parents:
                raise HTTPException(422, "Invalid hierarchy")
            chain.add(node)
            node = parents[node]
        checked.update(chain)
    with database(root).begin() as db:
        db.execute(text("CREATE TABLE IF NOT EXISTS sky (id INTEGER PRIMARY KEY, data TEXT NOT NULL)"))
        db.execute(text("INSERT OR REPLACE INTO sky VALUES (1,:data)"),
                   {"data": json.dumps([body.model_dump() for body in bodies])})
    return bodies




class Link(BaseModel):
    node: str
    target: str
    kind: Literal["投影", "依赖", "应用", "对比"]


def link_table(db):
    db.execute(text("""CREATE TABLE IF NOT EXISTS knowledge_links (
        id TEXT PRIMARY KEY, node TEXT NOT NULL, target TEXT NOT NULL,
        kind TEXT NOT NULL, UNIQUE(node, target, kind))"""))


def links(db):
    return db.execute(text("SELECT * FROM knowledge_links")).mappings().all()


@app.get("/api/v1/links")
def read_links():
    root = Path(json.loads(current.read_text("utf8"))["path"])
    with database(root).begin() as db:
        link_table(db)
        return links(db)


@app.put("/api/v1/links", dependencies=[Depends(authorize)])
def change_link(link: Link, remove: bool = False):
    root = Path(json.loads(current.read_text("utf8"))["path"])
    with notes.lock, database(root).begin() as db:
        link_table(db)
        if remove:
            db.execute(text("""DELETE FROM knowledge_links
                WHERE node=:node AND target=:target AND kind=:kind"""), link.model_dump())
        else:
            nodes = notes.scan(root / "knowledge")
            targets = nodes.keys() - {link.node}
            if link.kind == "投影":
                if not db.dialect.has_table(db, "sky"):
                    raise HTTPException(422)
                sky = db.scalar(text("SELECT data FROM sky WHERE id=1"))
                targets = {b["id"] for b in json.loads(sky) if b["kind"] == "星系"}
            if link.node not in nodes or link.target not in targets:
                raise HTTPException(422)
            db.execute(text("""INSERT OR IGNORE INTO knowledge_links VALUES
                (:id,:node,:target,:kind)"""), dict(id=str(uuid4()), **link.model_dump()))
        return links(db)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "frontend/dist", html=True))

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8765, proxy_headers=False)

