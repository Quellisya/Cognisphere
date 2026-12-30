"""Explicitly approved sky changes. Markdown stays under the capture journal."""
from hashlib import sha256
import json
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

import notes


def digest(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def snapshot(db, root, records=None):
    def rows(table, sql):
        return [dict(row) for row in db.execute(text(sql)).mappings()] if db.dialect.has_table(db, table) else []

    sky = rows("sky", "SELECT data FROM sky WHERE id=1")
    bodies = json.loads(sky[0]["data"]) if sky else []
    versions = {uid: note["expected_version"] for uid, (_, note) in (notes.scan(root / "knowledge") if records is None else records).items()}
    manifest=json.loads((root/"universe.json").read_text("utf8"))
    revision = {
        "工作区": db.scalar(text("SELECT id FROM workspaces")),
        "工作区实例": digest([str(root.resolve()),manifest.get("profileInstanceId")]),
        "星图": digest(bodies),
        "关系": digest(rows("knowledge_links", "SELECT * FROM knowledge_links ORDER BY id")),
        "结构": digest(rows("structure_history", "SELECT max(revision) FROM structure_history")),
        "笔记": digest(versions),
        "审批": digest(rows("graph_changes", "SELECT id FROM graph_changes ORDER BY rowid DESC LIMIT 1")),
    }
    return bodies, versions, revision


def router(current, database, authorize, Body, persist):
    api = APIRouter(prefix="/api/v2/changes", dependencies=[Depends(authorize)])

    class Operation(BaseModel):
        model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
        action: Literal["新建", "复用", "迁移", "删除"]
        body: Body
        reason: str = Field(min_length=1, max_length=500)

    class Request(BaseModel):
        model_config = ConfigDict(extra="forbid")
        path: str
        baseRevision: dict[str, str]

    class Approval(Request):
        proposalId: str = Field(min_length=1, max_length=160)
        version: int = Field(ge=1)
        operations: list[Operation] = Field(min_length=1, max_length=500)
        selected: list[str] = Field(min_length=1, max_length=500)

    class Undo(Request):
        changeId: str
        reason: str = Field(min_length=1, max_length=500)

    def workspace(path):
        if not current.exists() or path != json.loads(current.read_text("utf8"))["path"]:
            raise HTTPException(409, "工作区已切换")
        return Path(path)

    @api.post("/read")
    def read(path: str):
        root = workspace(path)
        with notes.lock, database(root).begin() as db:
            db.exec_driver_sql("BEGIN")
            import library_api
            ctx=library_api.context(current.parent,root,db)
            bodies, _, revision = snapshot(db, root,ctx["records"])
            history = []
            if db.dialect.has_table(db, "graph_changes"):
                history = [json.loads(item) for item in db.scalars(text(
                    "SELECT summary FROM graph_changes ORDER BY rowid DESC"))]
            import c3_changes
            return dict(bodies=bodies, revision=revision, history=c3_changes.history(db,ctx)+history)

    def commit(data, key):
        root = workspace(data.path)
        signature = digest(data.model_dump(exclude_none=True))
        with notes.lock, database(root).begin() as db:
            db.exec_driver_sql("BEGIN IMMEDIATE")
            db.execute(text("""CREATE TABLE IF NOT EXISTS graph_changes (
                id TEXT PRIMARY KEY, request_key TEXT UNIQUE, signature TEXT,
                summary TEXT, delta TEXT, result TEXT)"""))
            old = db.execute(text("SELECT * FROM graph_changes WHERE request_key=:key"),
                             dict(key=key)).mappings().first()
            if old:
                if old["signature"] != signature:
                    raise HTTPException(409, "本方案已提交，请查看变更记录")
                return json.loads(old["result"])
            before, versions, revision = snapshot(db, root)
            if revision != data.baseRevision:
                raise HTTPException(409, dict(changes=[k for k in revision if revision[k] != data.baseRevision.get(k)]))
            original = {b["id"]: b for b in before}
            undo_of = None
            if isinstance(data, Undo):
                undo_of = data.changeId
                saved = db.execute(text("SELECT delta,summary FROM graph_changes WHERE id=:id"),
                                   dict(id=undo_of)).mappings().first()
                if not saved or json.loads(saved["summary"]).get("undoOf"):
                    raise HTTPException(409, "找不到可撤销记录")
                inverse = []
                for uid, (previous, applied) in json.loads(saved["delta"]).items():
                    if original.get(uid) != applied:
                        raise HTTPException(409, "目标已修改，请核对后续变更")
                    action = "删除" if previous is None else "新建" if applied is None else "迁移"
                    inverse.append(Operation(action=action, body=previous or applied, reason=data.reason))
                data = Approval(path=data.path, baseRevision=revision, proposalId=undo_of, version=1,
                                operations=inverse, selected=[op.body.id for op in inverse])
            after = original.copy()
            chosen = [op for op in data.operations if op.body.id in data.selected]
            ids = {op.body.id for op in data.operations}
            if any("id" not in op.body.model_fields_set for op in data.operations):
                raise HTTPException(422, "缺少实体 ID")
            if len(ids) != len(data.operations) or len(chosen) != len(data.selected) or not ids.issuperset(data.selected):
                raise HTTPException(422, "选择无效")
            for op in chosen:
                uid = op.body.id
                body = op.body.model_dump(exclude_none=True)
                if op.action == "新建":
                    if uid in original or uid in versions or not uid.strip():
                        raise HTTPException(409, "实体 ID 冲突")
                    after[uid] = body
                else:
                    if uid not in original:
                        raise HTTPException(409, "原实体不存在")
                    expected = original[uid].copy()
                    if op.action == "迁移":
                        expected["parent"] = body["parent"]
                        after[uid] = expected
                    if expected != body:
                        raise HTTPException(409, "原实体内容已改变")
                    if op.action == "删除":
                        del after[uid]
            checked = set()
            for uid in after:
                chain = set()
                while uid and uid not in checked:
                    if uid not in after or uid in chain:
                        raise HTTPException(409 if undo_of else 422, "存在依赖、缺少父级或归属成环，请调整选择")
                    chain.add(uid)
                    uid = after[uid]["parent"]
                checked.update(chain)
            delta = {uid: [original.get(uid), after.get(uid)] for uid in original.keys() | after.keys()
                     if original.get(uid) != after.get(uid)}
            if not delta:
                raise HTTPException(422, "没有变更")
            import c3_changes,library_api
            ctx=library_api.context(current.parent,root,db)
            policy=c3_changes.load_policy(current.parent,root)
            for uid,(previous,next_body) in delta.items():
                if (previous and not c3_changes.permitted(policy,ctx,[uid]) or next_body and
                    not c3_changes.permitted(policy,{**ctx,"sky":after},[uid if previous else next_body["parent"]])):
                    raise HTTPException(403,"原或目标归属权限禁止变更")
            persist(db, [Body.model_validate(b) for b in after.values()])
            change = str(uuid4())
            summary = dict(changeId=change, undoOf=undo_of, actor="创造者", proposalId=data.proposalId, version=data.version,
                           operations=[op.model_dump(exclude_none=True) for op in chosen])
            db.execute(text("INSERT INTO graph_changes VALUES (:id,:key,:signature,:summary,:delta,NULL)"),
                       dict(id=change, key=key, signature=signature, summary=json.dumps(summary), delta=json.dumps(delta)))
            bodies, _, revision = snapshot(db, root)
            result = dict(changeId=change, bodies=bodies, revision=revision,
                          focusId=next((op.body.id for op in chosen if op.action == "新建"), ""))
            db.execute(text("UPDATE graph_changes SET result=:result WHERE id=:id"),
                       dict(result=json.dumps(result), id=change))
            return result

    @api.post("")
    def apply(data: Approval):
        return commit(data, "plan:" + data.proposalId)

    @api.post("/undo")
    def undo(data: Undo):
        return commit(data, "undo:" + data.changeId)

    return api
