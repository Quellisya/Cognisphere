import json
from pathlib import Path
from threading import Lock, Thread
from typing import Literal
from urllib.parse import unquote
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from ai import Message, complete
from budget import usage


class Request(BaseModel):
    id: UUID
    mode: Literal["local", "online"]
    endpoint: str
    model: str = Field(min_length=1, max_length=256)
    raw: str = Field(min_length=1, max_length=31000)
    style: Literal["协作", "快速记录", "自动维护"]
    auto: bool = False
    paid: bool = False


class Suggestion(BaseModel):
    keyword: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=80)


def routes(current, database, authorize, restored_guard=None):
    router = APIRouter(prefix="/api/v1/maintenance", dependencies=[Depends(authorize)])
    lock = Lock()
    active = set()

    def engine(x_workspace: str = Header()):
        root = Path(json.loads(current.read_text("utf8"))["path"])
        if str(root) != unquote(x_workspace):
            raise HTTPException(409)
        return database(root)

    def provider_for(store,mode,endpoint,model,paid):
        if restored_guard is not None:
            root=Path(store.url.database).parent.parent
            return restored_guard(root,mode,endpoint,model,paid)
        return None

    def save(db, job, event):
        job["log"].append(event)
        db.execute(text("INSERT OR REPLACE INTO maintenance(id,data) VALUES (:id,:data)"),
                   dict(id=job["id"], data=json.dumps(job)))

    def read(db, uid):
        data = db.scalar(text("SELECT data FROM maintenance WHERE id=:id"), dict(id=uid))
        if not data:
            raise HTTPException(404)
        return json.loads(data)

    def run(store, job):
        uid = job["id"]
        try:
            try:
                provider=provider_for(store,job["mode"],job["endpoint"],job["model"],job.get("paid",False))
                message = Message(mode=job["mode"], endpoint=job["endpoint"], model=job["model"],
                                  prompt='为记录建议关键词和标题。只返回 JSON {"keyword":"关键词","title":"标题"}。原文：'+job["raw"])
                usage(current.parent, message)
                result = Suggestion.model_validate_json(complete(message,provider=provider)["reply"])
            except (HTTPException, ValueError, OSError):
                result = None
            with lock, store.begin() as db:
                latest = read(db, uid)
                if latest["attempt"] != job["attempt"] or latest["state"] != "处理中":
                    return
                if not result:
                    latest["state"] = "失败"
                    save(db, latest, "检查模型、返回格式或预算")
                    return
                latest.update(state="待确认", suggestion=result.model_dump())
                if latest["auto"] and latest["style"] == "自动维护":
                    latest["keyword"] = result.keyword
                    latest["log"].append("授权自动添加 · " + result.keyword)
                save(db, latest, "生成建议")
        finally:
            with lock:
                active.discard((uid, job["attempt"]))

    def schedule(store, jobs):
        for job in jobs:
            key = (job["id"], job["attempt"])
            if job["state"] == "处理中" and key not in active:
                active.add(key)
                Thread(target=run, args=(store, job), daemon=True).start()

    def query(db):
        db.execute(text("CREATE TABLE IF NOT EXISTS maintenance(id TEXT PRIMARY KEY,data TEXT NOT NULL)"))
        return [json.loads(row) for row in db.scalars(text("SELECT data FROM maintenance ORDER BY rowid DESC"))]

    @router.on_event("startup")
    def resume():
        if not current.exists():
            return
        root = Path(json.loads(current.read_text("utf8"))["path"])
        if not (root / "database" / "cognisphere.db").is_file():
            return
        store = database(root)
        with lock, store.begin() as db:
            # A workspace that has never used maintenance has no pending work.
            # Do not create an empty table as a side effect of an ordinary reopen.
            if not db.dialect.has_table(db,"maintenance"):
                return
            jobs = query(db)
            for job in jobs:
                if job["state"] == "处理中" and job["mode"] == "online":
                    job["state"] = "暂停"
                    save(db, job, "调用中断，重试可能重复计费")
            schedule(store, jobs)

    @router.post("")
    def listing(request: Request | None = None, store=Depends(engine)):
        with lock, store.begin() as db:
            jobs = query(db)
            if request and not any(j["id"] == str(request.id) for j in jobs):
                if request.mode == "online" and not request.paid:
                    raise HTTPException(403)
                provider_for(store,request.mode,request.endpoint,request.model,request.paid)
                job = dict(**request.model_dump(mode="json"), state="处理中", attempt=1, log=[])
                save(db, job, "保存原文" if request.style != "协作" else "讨论草稿")
                jobs.insert(0, job)
            schedule(store, jobs)
            return jobs

    @router.post("/{uid}/{action}")
    def change(uid: UUID, action: str, paid: bool = False, store=Depends(engine)):
        with lock, store.begin() as db:
            job = read(db, str(uid))
            state = job["state"]
            if action == "取消" and state in ("处理中", "暂停", "待确认", "失败"):
                job["state"] = "已取消"
            elif action == "暂停" and state == "处理中":
                job["state"] = "暂停"
            elif action == "重试" and state in ("失败", "暂停"):
                if job["mode"] == "online" and not paid:
                    raise HTTPException(403)
                provider_for(store,job["mode"],job["endpoint"],job["model"],paid)
                job.update(state="处理中", attempt=job["attempt"]+1,paid=paid)
            elif action == "确认标题" and state == "待确认":
                job.update(state="已确认", title=job["suggestion"]["title"])
            elif action == "添加关键词" and state in ("待确认", "已确认") and not job.get("keyword"):
                job["keyword"] = job["suggestion"]["keyword"]
            elif action == "撤销关键词" and job.get("keyword"):
                job.pop("keyword")
                action = "关键词已撤销"
            elif action == "撤销标题" and state == "已确认":
                job.pop("title")
                job["state"] = "待确认"
            else:
                raise HTTPException(409)
            save(db, job, action)
            schedule(store, [job])
            return query(db)

    return router

