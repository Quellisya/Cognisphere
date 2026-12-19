from ai import Message, complete
import json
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
    if current.exists():
        root = Path(json.loads(current.read_text("utf8"))["path"])
        manifest = json.loads((root / "universe.json").read_text("utf8"))
        with database(root).connect() as db:
            name = db.scalar(text("SELECT name FROM workspaces WHERE id=:id"), manifest)
            if name is None:
                raise HTTPException(409)
            workspace = Workspace(name=name, path=str(root))
    return {"token": token, "workspace": workspace}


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


app.mount("/", StaticFiles(directory=Path(__file__).parent / "frontend/dist", html=True))

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8765, proxy_headers=False)
