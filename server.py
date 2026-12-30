import chronicle
import tag_release
import planet_environment
import weekly
import papers
import verification
import contributions
import echoes
from budget import usage
from ai import Message, complete
from provider_settings import configure, credentials
from hashlib import sha256
from typing import Literal
from datetime import date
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
from sqlalchemy.exc import SQLAlchemyError, OperationalError
from starlette.middleware.trustedhost import TrustedHostMiddleware

port = int(os.getenv("COGNISPHERE_PORT", "8765"))
if not 1 <= port <= 65535:
    raise ValueError("COGNISPHERE_PORT must be between 1 and 65535")

F2_WORKBENCH_ENABLED = os.environ.get("COGNISPHERE_F2_CANDIDATE") == "1"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
token = secrets.token_urlsafe()
home = Path(os.getenv("COGNISPHERE_HOME", Path.home() / ".cognisphere"))
current = home / "current.json"


def active_workspace(expected: str | None = None):
    """Bind an operation to the active workspace read once, not a stale tab."""
    try:
        root = Path(json.loads(current.read_text("utf8"))["path"])
    except (FileNotFoundError, KeyError, TypeError, ValueError):
        raise HTTPException(409, "请先打开有效的工作区") from None
    if expected is not None and expected != str(root):
        raise HTTPException(409, "工作区已切换，请重新打开")
    return root


class Workspace(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80)
    path: str = Field(min_length=1)


def database(root, *, readonly=False):
    path = root / "database" / "cognisphere.db"
    if readonly:
        url = URL.create("sqlite", database=path.as_uri(), query={"mode": "ro", "uri": "true"})
    else:
        url = URL.create("sqlite", database=str(path))
    return create_engine(url, poolclass=NullPool)


@app.get("/api/session")
def session(zone: str | None = None):
    workspace = None
    workspace_id = None
    profile_instance = None
    bodies = []
    if current.exists():
        root = Path(json.loads(current.read_text("utf8"))["path"])
        manifest = json.loads((root / "universe.json").read_text("utf8"))
        workspace_id = manifest["id"]
        profile_instance = manifest.get("profileInstanceId")
        with database(root).begin() as db:
            weekly.settle(db, zone)
            if db.dialect.has_table(db, 'sky'):
                bodies = json.loads(db.scalar(text('SELECT data FROM sky WHERE id=1')))
            name = db.scalar(text("SELECT name FROM workspaces WHERE id=:id"), manifest)
            if name is None:
                raise HTTPException(409)
            workspace = Workspace(name=name, path=str(root))
    features = {"compactWorkbench":1} if F2_WORKBENCH_ENABLED else {}
    features.update(tag_release.RELEASE.session_features())
    if os.name == "nt":features.update(managedIndex=1,managedBulkCapture=1,managedBulkPublish=1)
    return {"token": token, "workspace": workspace, "workspaceId": workspace_id, "profileInstanceId":profile_instance,"bodies": bodies,
            **({"features":features} if features else {})}


def authorize(origin: str = Header(), x_session: str = Header()):
    if origin != f"http://127.0.0.1:{port}" or not secrets.compare_digest(x_session, token):
        raise HTTPException(403)


app.post("/api/v1/provider", dependencies=[Depends(authorize)])(configure)


def materials(address=None, root=None):
    if root is None:
        if not current.exists():
            return []
        root = active_workspace()
    folder = root / "knowledge"
    if folder.resolve() != folder:
        raise HTTPException(409)
    if address is None:
        address = credentials()[0]
    instance=json.loads((root/"universe.json").read_text("utf8")).get("profileInstanceId")
    def version(note):
        scope = [str(folder), address, note["expected_version"]]
        if instance:
            scope.append(instance)
        return sha256(json.dumps(scope).encode()).hexdigest()
    with notes.lock:
        return sorted([dict(id=uid, version=version(note),
                            region=str(path.parent.relative_to(folder)), source=note["source"],
                            strict="严格本地" in path.relative_to(folder).parts,
                            excerpt=note["body"][:400])
                       for uid, (path, note) in notes.scan(folder).items()],
                      key=lambda item: item["source"])


@app.get("/api/materials")
def choices(path: str | None = None):
    root=active_workspace(path) if path is not None else active_workspace() if current.exists() else None
    restored=guide_api.restored_profile(home,root) if root is not None else None
    if restored:
        identity,profile=restored
        return materials(guide_api.material_scope(profile,identity),root)
    return materials(root=root)


@app.post("/api/chat", dependencies=[Depends(authorize)])
def chat(data: Message, path: str | None = None):
    root=active_workspace(path) if path is not None else active_workspace() if current.exists() else None
    evidence=""
    provider=None
    if root is not None and data.memories and "journal" in globals() and journal.exists(root):
        raise HTTPException(403,"本工作区使用明确授权的记忆目录；旧记忆列表不能外发")
    restoration=guide_api.restored_profile(home,root) if root is not None else None
    if restoration:
        if path is None:
            raise HTTPException(409,"恢复副本须明确指定当前工作区")
        identity,profile=restoration
        provider=guide_api.restored_guard(home,root,data.mode,data.endpoint,data.model,data.allowPaid)
    if data.grant:
        # The legacy raw grant must not bypass C2 one-shot scope approval.
        raise HTTPException(403,"资料外发请使用当前向导任务的显式预览及确认")
    usage(home,data)
    return complete(data,evidence,provider=provider)


@app.get("/api/usage")
def report():
    return usage(home)


@app.post("/api/workspace", dependencies=[Depends(authorize)])
def create(data: Workspace):
    try:
        return initialize(data)
    except PermissionError as error:
        raise HTTPException(403, "not_writable") from error
    except (OSError, SQLAlchemyError, ValueError) as error:
        raise HTTPException(409, "Cannot initialize workspace") from error


def initialize(data):
    root = Path(data.path)
    if not root.is_absolute() or root.drive.startswith("\\"):
        raise HTTPException(422)
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise HTTPException(409, "not_empty")
    folders = list(portable.FOLDERS)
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
    with notes.lock:
        pending.replace(current)
    return Workspace(name=data.name, path=str(root))



class Body(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str = Field(min_length=1, max_length=80)
    kind: Literal["星系", "天体"]
    parent: str
    x: int = Field(ge=0, le=100)
    y: int = Field(ge=0, le=100)
    form: Literal["自动", "星云", "星团", "双星"] = "自动"
    color: Literal["#88ccff", "#ffbb55", "#de99ff"]
    celestial: Literal["行星", "卫星"] | None = None
    visualType: planet_environment.VisualType | None = None
    environmentRecipe: planet_environment.Recipe | None = None
    archived: Literal[True] | None = None


def bind_celestial_types(bodies, old, *, environment_change=None):
    """Type new planet/moon objects without reclassifying legacy hierarchies."""
    previous = {body["id"]: body for body in old}
    approved_id=None
    if environment_change is not None:
        # Internal, exact D4 environment approval only; ordinary /api/bodies
        # and all pre-existing callers never receive this override. No broader
        # sky edit may ride along on a recipe confirmation.
        if not isinstance(environment_change,dict) or set(environment_change)!={"planetId","visualType","recipe"}:
            raise HTTPException(422,"invalid environment approval")
        approved_id=environment_change["planetId"]
        approved_visual=environment_change["visualType"]
        prior=previous.get(approved_id)
        parent=previous.get(prior.get("parent")) if prior else None
        if (not prior or prior.get("archived") or not parent or parent.get("archived") or
            parent.get("kind")!="星系" or prior.get("kind")!="天体" or
            prior.get("celestial") not in (None,"行星")):
            raise HTTPException(409,"environment approval target is not an active existing planet")
        if {body.id for body in bodies}!=set(previous) or len(bodies)!=len(previous):
            raise HTTPException(409,"environment approval cannot change sky membership")
        approved_recipe=environment_change["recipe"]
        try:
            approved_recipe=planet_environment.Recipe.model_validate(approved_recipe).model_dump() if approved_recipe is not None else None
        except ValueError as exc:raise HTTPException(422,"invalid environment recipe") from exc
        if ((approved_visual is not None and approved_visual not in planet_environment.TYPES) or
            (approved_recipe is not None and approved_recipe["visualType"]!=approved_visual)):
            raise HTTPException(422,"environment recipe and visual type disagree")
        for body in bodies:
            saved=Body.model_validate(previous[body.id])
            if body.id==approved_id:
                current_recipe=body.environmentRecipe.model_dump() if body.environmentRecipe is not None else None
                if body.visualType!=approved_visual or current_recipe!=approved_recipe or body.model_dump(exclude={"visualType","environmentRecipe"})!=saved.model_dump(exclude={"visualType","environmentRecipe"}):
                    raise HTTPException(409,"environment approval does not match exact reviewed planet")
            elif body.model_dump()!=saved.model_dump():
                raise HTTPException(409,"environment approval cannot modify another body")
    result = []
    for body in bodies:
        saved = previous.get(body.id)
        if saved:
            if body.kind != saved["kind"]:
                raise HTTPException(409, "不能直接变更既有天体类型")
            old_type = saved.get("celestial")
            if old_type is not None:
                if "celestial" not in body.model_fields_set:
                    # Older clients can edit ordinary fields without dropping the type.
                    body = body.model_copy(update={"celestial": old_type})
                elif body.celestial != old_type:
                    raise HTTPException(409, "不能直接变更既有天体类型")
            # Existing explicit recipes are part of the stable identity;
            # an ordinary editor that omits these fields cannot erase them
            # or use a knowledge edit to change their type.
            prior_type=saved.get("visualType")
            prior_recipe=saved.get("environmentRecipe")
            if body.id==approved_id:
                pass # exact reviewed recipe pair was checked above
            elif prior_type is not None:
                if body.visualType not in (None,prior_type) or (body.environmentRecipe is not None and body.environmentRecipe.model_dump()!=prior_recipe):
                    raise HTTPException(409,"既有行星类型须保留；当前版本不支持静默重置环境")
                body=body.model_copy(update={"visualType":prior_type,
                      "environmentRecipe":planet_environment.Recipe.model_validate(prior_recipe) if prior_recipe else None})
            elif body.visualType is not None or body.environmentRecipe is not None:
                raise HTTPException(409,"历史行星使用兼容配方，不通过普通编辑暗改历史")
        elif body.visualType is not None or body.environmentRecipe is not None:
            if body.celestial!="行星":
                raise HTTPException(422,"只有明确的行星可选择环境配方")
            typ=body.visualType or planet_environment.DEFAULT
            expected=planet_environment.recipe(body.id,typ)
            if body.environmentRecipe is not None and body.environmentRecipe.model_dump()!=expected:
                raise HTTPException(422,"环境配方的类型或稳定种子不一致")
            body=body.model_copy(update={"visualType":typ,"environmentRecipe":planet_environment.Recipe.model_validate(expected)})
        result.append(body)

    by_id = {body.id: body for body in result}
    for body in result:
        if body.celestial is None:
            continue
        if body.kind != "天体":
            raise HTTPException(422, "只有天体可以标记为行星或卫星")
        parent = by_id.get(body.parent)
        if body.celestial == "行星":
            if parent is None or parent.kind != "星系":
                raise HTTPException(422, "行星的上级必须是星系")
        else:
            grandparent = by_id.get(parent.parent) if parent else None
            legacy_planet = (parent is not None and parent.celestial is None
                             and grandparent is not None and grandparent.kind == "星系")
            if (parent is None or parent.kind != "天体"
                    or not (parent.celestial == "行星" or legacy_planet)):
                raise HTTPException(422, "卫星的上级必须是行星")
    return result


def validate_projections(edges, galaxies):
    if any(e["kind"] == "投影" and e["target"] not in galaxies for e in edges):
        raise HTTPException(409, "投影目标不存在，请先移除对应投影")


def persist_sky(db, bodies, *, lifecycle=False, environment_change=None):
    if db.dialect.has_table(db, "knowledge_links"):
        validate_projections(links(db), {b.id for b in bodies})
    raw = db.scalar(text("SELECT data FROM sky WHERE id=1")) if db.dialect.has_table(db, "sky") else None
    old = json.loads(raw or "[]")
    bodies = d1_lifecycle.guard_sky(db,bodies,old,lifecycle=lifecycle)
    bodies = bind_celestial_types(bodies, old, environment_change=environment_change)
    surface_layout.validate_planets(db,bodies)
    rows = [body.model_dump(exclude_none=True) for body in bodies]
    db.execute(text("CREATE TABLE IF NOT EXISTS sky (id INTEGER PRIMARY KEY, data TEXT NOT NULL)"))
    chronicle.capture(db,"sky",old,rows)
    contributions.remember(db, bodies)
    db.execute(text("INSERT OR REPLACE INTO sky VALUES (1,:data)"), {"data": json.dumps(rows)})
    return rows


@app.put("/api/bodies")
def save_bodies(path: str, bodies: list[Body], origin: str = Header(), x_session: str = Header()):
    authorize(origin, x_session)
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
    with notes.lock,c3_changes.LOCK:
        root = active_workspace(path)
        with database(root).begin() as db:
            db.exec_driver_sql("BEGIN IMMEDIATE")
            ctx=library_api.context(home,root,db)
            old=ctx["sky"];new={body.id:body.model_dump(exclude_none=True) for body in bodies}
            p=c3_changes.load_policy(home,root)
            for uid in old.keys()|new.keys():
                if old.get(uid)==new.get(uid):continue
                if (uid in old and not c3_changes.permitted(p,ctx,[uid]) or uid in new and
                    not c3_changes.permitted(p,{**ctx,"sky":new},[uid if uid in old else new[uid]["parent"]])):
                    raise HTTPException(403,"当前归属禁止调整天体结构")
            if parents.keys() & ctx["records"].keys():
                raise HTTPException(409, "实体 ID 冲突")
            return persist_sky(db, bodies)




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


def structure(db, readonly=False):
    if not readonly:
        link_table(db)
        db.execute(text("""CREATE TABLE IF NOT EXISTS structure_history (
            revision INTEGER PRIMARY KEY, label TEXT, aliases TEXT, previous TEXT)"""))
    has_history=db.dialect.has_table(db,"structure_history")
    history=(db.execute(text("SELECT revision,label FROM structure_history ORDER BY revision DESC")).mappings().all()
             if has_history else [])
    aliases=db.scalar(text("SELECT aliases FROM structure_history ORDER BY revision DESC LIMIT 1")) if has_history else None
    return dict(links=[dict(row) for row in links(db)] if db.dialect.has_table(db,"knowledge_links") else [],
                aliases=json.loads(aliases or "{}"),history=history,revision=len(history))


def public_structure(db,root,state=None):
    state=structure(db,readonly=True) if state is None else state
    if db.dialect.has_table(db,"c3_relation_evidence"):
        state={**state,"links":c3_changes.effective_links(db,notes.scan(root/"knowledge"),state["links"],state["aliases"])}
    return state


def checked_structure(db, revision):
    current_state = structure(db)
    if revision != current_state["revision"]:
        changes = [item["label"] for item in current_state["history"] if item["revision"] > revision]
        raise HTTPException(409, dict(revision=current_state["revision"], changes=changes))
    return current_state


def record(db, before, label, aliases):
    chronicle.capture(db, "link", before["links"], links(db))
    chronicle.capture(db, "alias", [dict(id=k,target=v) for k,v in before["aliases"].items()],
                      [dict(id=k,target=v) for k,v in aliases.items()])
    previous = json.dumps({key: before[key] for key in ("links", "aliases")})
    db.execute(text("INSERT INTO structure_history(label,aliases,previous) VALUES (:label,:aliases,:previous)"),
               dict(label=label, aliases=json.dumps(aliases), previous=previous))
    return structure(db)


class Lookup(BaseModel):
    path: str
    query: str = Field(min_length=1, max_length=32000)
    scopeId:str|None=None
    mode: Literal["full", "title", "note", "knowledge"] = "full"
    limit: int = Field(default=20, ge=1, le=50)
    cursor: str | None = Field(default=None, max_length=100)
    refresh: bool = False


@app.post("/api/v2/retrieve", dependencies=[Depends(authorize)])
def retrieve(data: Lookup):
    if data.mode != "full":
        from f2_navigation import navigate
        with notes.lock:
            root = active_workspace(data.path)
            return navigate(data, home, root, database(root), d2_activation)
    from retrieval import search
    root=active_workspace(data.path)
    with notes.lock,database(root).begin() as db:
        ctx=library_api.context(home,root,db)
        allowed_notes={uid for uid in ctx["records"] if uid not in ctx["aliases"] and library_api.info(ctx,uid)["agentReadable"]}
        allowed_bodies={uid for uid in ctx["sky"] if library_api.policy_for(ctx["policy"],[g for g in library_api.ancestors(uid,ctx["sky"]) if ctx["sky"][g]["kind"]=="星系"])["read"]}
        if data.scopeId:
            identity=guide_api.profile_id(root);profile=guide_api.load_profile(home,identity)
            note_ids,galaxies=guide_scopes.allowed(data.scopeId,identity,profile,ctx)
            allowed_notes &= note_ids
            allowed_bodies={uid for uid in allowed_bodies if galaxies.intersection(library_api.ancestors(uid,ctx["sky"]))}
        return search(data.query,list(ctx["sky"].values()),db,root,public_structure(db,root),allowed_notes=allowed_notes,allowed_bodies=allowed_bodies)


@app.get("/api/v2/neighborhood")
def neighborhood(path: str, entityId: str, projectionId: str | None = None):
    if not current.exists() or json.loads(current.read_text("utf8"))["path"] != path:
        raise HTTPException(409)
    root = Path(path)
    with notes.lock, database(root).begin() as db:
        state = public_structure(db,root)
        nodes = notes.scan(root / "knowledge")
        sky = db.scalar(text("SELECT data FROM sky WHERE id=1")) if db.dialect.has_table(db, "sky") else None
        bodies = {b["id"]: b for b in json.loads(sky or "[]")}
        uid = surface_layout.resolve(entityId,state["aliases"])
        if uid not in nodes and uid not in bodies:
            raise HTTPException(404)
        if uid in nodes and uid in bodies:
            raise HTTPException(409, "实体 ID 冲突")
        edges = [edge for edge in state["links"] if uid in (edge["node"], edge["target"])]
        if projectionId is not None and not any(
                edge["kind"] == "投影" and edge["id"] == projectionId and edge["node"] == uid
                for edge in edges):
            raise HTTPException(404)
        nearby = {uid}
        for edge in edges:
            nearby.update((edge["node"], edge["target"]))
        nearby.update(b["id"] for b in bodies.values() if b["parent"] == uid)
        # Include ancestor paths for every visible projection.
        pending = list(nearby)
        while pending:
            parent = bodies.get(pending.pop(), {}).get("parent")
            if parent and parent not in nearby:
                nearby.add(parent)
                pending.append(parent)
        aliases = {k: v for k, v in state["aliases"].items() if v in nearby}
        identities = {uid} | {k for k, v in aliases.items() if v == uid}
        if uid in nodes:
            formal=surface_layout.primary_index(surface_layout.rows(db),state["aliases"]).get(uid)
            if formal:
                identities.add(formal["knowledgeId"])
        evidence, reviews = [], []
        if db.dialect.has_table(db, "cognitive_tasks"):
            for task_id, raw in db.execute(text("SELECT id,snapshot FROM cognitive_tasks ORDER BY id")):
                task = json.loads(raw)
                if task.get("body_id") in identities:
                    evidence.append(dict(id=task_id, **task, verification=verification.load(db,task_id,readonly=True)))
            if evidence:
                reviews = [unit for unit in echoes.units(db,readonly=True).values() if unit["body_id"] in identities]
        return dict(entityId=uid, projectionId=projectionId, revision=state["revision"],
                    bodies=[b for key, b in bodies.items() if key in nearby],
                    notes=[note for key, (_, note) in nodes.items() if key in nearby],
                    links=edges, aliases=aliases, evidence=evidence, reviews=reviews)


@app.get("/api/v1/structure")
def read_structure(path: str | None = None):
    with notes.lock:
        root = active_workspace(path)
        with database(root).begin() as db:
            return public_structure(db,root)


@app.post("/api/v1/undo", dependencies=[Depends(authorize)])
def undo(x_revision: int = Header(), path: str | None = None):
    root = active_workspace(path)
    with notes.lock,c3_changes.LOCK,database(root).begin() as db:
        db.exec_driver_sql("BEGIN IMMEDIATE")
        before = checked_structure(db, x_revision)
        if not before["history"]:
            raise HTTPException(409)
        if before["history"][0]["label"].startswith("C3 · "):
            raise HTTPException(409,"此正式变更请从维护中心预览安全撤销")
        previous = json.loads(db.scalar(text("SELECT previous FROM structure_history ORDER BY revision DESC LIMIT 1")))
        surface_layout.validate_aliases(db,previous["aliases"])
        old_links={e["id"]:e for e in before["links"]}; prior_links={e["id"]:e for e in previous["links"]}
        for rid in old_links.keys()|prior_links.keys():
            if old_links.get(rid)==prior_links.get(rid):continue
            if c3_changes.managed(db,rid):raise HTTPException(409,"受维护保护的关系只能用安全撤销")
            edges=[e for e in (old_links.get(rid),prior_links.get(rid)) if e and e["kind"]!="投影"]
            if edges:
                ctx=library_api.context(home,root,db)
                if not c3_changes.permitted(c3_changes.load_policy(home,root),ctx,[e[k] for e in edges for k in ("node","target")]):
                    raise HTTPException(403,"当前权限禁止撤销关系")
                raise HTTPException(409,"正式关系只能从维护中心预览撤销")
        sky = db.scalar(text("SELECT data FROM sky WHERE id=1")) if db.dialect.has_table(db, "sky") else None
        validate_projections(previous["links"], {b["id"] for b in json.loads(sky or "[]")})
        db.execute(text("DELETE FROM knowledge_links"))
        if previous["links"]:
            db.execute(text("INSERT INTO knowledge_links VALUES (:id,:node,:target,:kind)"), previous["links"])
        return record(db, before, "撤销 · " + before["history"][0]["label"], previous["aliases"])


class Merge(BaseModel):
    node: str
    target: str


@app.post("/api/v1/merge", dependencies=[Depends(authorize)])
def merge(data: Merge, x_revision: int = Header(), path: str | None = None):
    root = active_workspace(path)
    with notes.lock,c3_changes.LOCK,database(root).begin() as db:
        db.exec_driver_sql("BEGIN IMMEDIATE")
        before = checked_structure(db, x_revision)
        nodes = notes.scan(root / "knowledge")
        active = nodes.keys() - before["aliases"].keys()
        if data.node == data.target or not {data.node, data.target} <= active:
            raise HTTPException(409)
        if any(nodes[uid][1].get("metadata",{}).get("kind")=="ai" for uid in (data.node,data.target)):
            raise HTTPException(409,"AI 笔记须保留独立来源与身份，请使用引用，不合并为普通笔记")
        surface_layout.validate_note_merge(db,data.node,data.target)
        ctx=library_api.context(home,root,db)
        affected=[e for e in before["links"] if e["kind"]!="投影" and data.node in (e["node"],e["target"])]
        if not c3_changes.permitted(c3_changes.load_policy(home,root),ctx,[data.node,data.target,*[e[k] for e in affected for k in ("node","target")]]):
            raise HTTPException(403,"至少一端权限不允许合并")
        if affected:
            raise HTTPException(409,"合并会改写正式关系，请先在维护中心明确处理该关系")
        for link in before["links"]:
            if link["node"] != data.node and (link["kind"] == "投影" or link["target"] != data.node):
                continue
            db.execute(text("DELETE FROM knowledge_links WHERE id=:id"), link)
            updated = dict(link)
            for key in ("node", "target"):
                if updated[key] == data.node:
                    updated[key] = data.target
            if updated["node"] != updated["target"]:
                db.execute(text("INSERT OR IGNORE INTO knowledge_links VALUES (:id,:node,:target,:kind)"), updated)
        aliases = {k: data.target if v == data.node else v for k,v in before["aliases"].items()}
        aliases[data.node] = data.target
        titles = [nodes[k][1]["body"].splitlines()[0][:36] for k in (data.node, data.target)]
        return record(db, before, "合并 · " + " → ".join(titles), aliases)


@app.get("/api/v1/links")
def read_links(path: str | None = None):
    root = active_workspace(path)
    with notes.lock,database(root).begin() as db:
        return public_structure(db,root)["links"]


@app.put("/api/v1/links", dependencies=[Depends(authorize)])
def change_link(link: Link, x_revision: int = Header(), remove: bool = False, path: str | None = None):
    root = active_workspace(path)
    with notes.lock,c3_changes.LOCK,database(root).begin() as db:
        db.exec_driver_sql("BEGIN IMMEDIATE")
        before = checked_structure(db, x_revision)
        if link.node in before["aliases"] or link.target in before["aliases"]:
            raise HTTPException(409)
        if link.kind!="投影":
            ctx=library_api.context(home,root,db)
            if not c3_changes.permitted(c3_changes.load_policy(home,root),ctx,[link.node,link.target]):
                raise HTTPException(403,"关系两端较严的权限禁止本次写入")
            raise HTTPException(409,{"code":"preview-required","message":"正式关系须在维护中心预览、明确依据并确认；旧直写已关闭"})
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
                targets = {b["id"] for b in json.loads(sky)}
            if link.node not in nodes or link.target not in targets:
                raise HTTPException(422)
            db.execute(text("""INSERT OR IGNORE INTO knowledge_links VALUES
                (:id,:node,:target,:kind)"""), dict(id=str(uuid4()), **link.model_dump()))
        if before["links"] == links(db):
            return before
        return record(db, before, ("移除" if remove else "添加") + link.kind, before["aliases"])


class Criterion(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    dimension: Literal["识别", "回忆", "理解", "关联", "应用", "迁移"]
    standard: str = Field(min_length=1, max_length=2000)


class Task(BaseModel):
    core: bool = False
    body_id: str = Field(default="", max_length=128)
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    source: Literal["外部成果", "学习日志"]
    evidence: str = Field(min_length=1, max_length=32000)
    scope: str = Field(min_length=1, max_length=500)
    difficulty: Literal["简单概念核验", "普通知识学习", "核心原理理解", "综合实践任务", "高难度综合项目"]
    output: str = Field(min_length=1, max_length=2000)
    criteria: list[Criterion] = Field(min_length=1, max_length=32)


def task_database(path: str | None = None):
    root = active_workspace(path)
    with database(root).begin() as db:
        db.info["workspace_root"] = root
        db.execute(text("CREATE TABLE IF NOT EXISTS cognitive_tasks (id TEXT PRIMARY KEY, snapshot TEXT NOT NULL)"))
        yield db


class GoalStage(BaseModel):
    node: str = Field(min_length=1, max_length=128)
    done: bool = False
    skipped: str = Field(default="", max_length=128)


class Goal(BaseModel):
    stages: list[GoalStage] = Field(default_factory=list, max_length=500)
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    types: list[Literal["考试", "实践", "知识", "能力", "探索"]] = Field(min_length=1, max_length=5)
    scope: str = Field(min_length=1, max_length=500)
    deadline: date
    budget: str = Field(min_length=1, max_length=500)
    outcome: str = Field(min_length=1, max_length=2000)


def goal_database(db=Depends(task_database)):
    db.execute(text("CREATE TABLE IF NOT EXISTS long_goals (id TEXT PRIMARY KEY, snapshot TEXT NOT NULL)"))
    return db


@app.get("/api/v1/goals")
def goals(db=Depends(goal_database)):
    return [dict(id=uid, **json.loads(snapshot)) for uid, snapshot in db.execute(
        text("SELECT id, snapshot FROM long_goals ORDER BY rowid DESC"))]


class PlannedTask(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    goal: str
    shared: list[str] = Field(default_factory=list, max_length=128)
    day: date
    minutes: int = Field(ge=1, le=1440)
    done: bool = False


class Planner(BaseModel):
    budget: int = Field(default=60, ge=1, le=1440)
    rest: set[Literal[0, 1, 2, 3, 4, 5, 6]] = Field(default_factory=set, max_length=6)
    startup: bool = False
    version: int = 0
    tasks: list[PlannedTask] = []


def planner_database(db=Depends(goal_database)):
    db.execute(text("CREATE TABLE IF NOT EXISTS planner (id INTEGER PRIMARY KEY, snapshot TEXT NOT NULL)"))
    return db


@app.get("/api/v1/planner")
def read_plan(db=Depends(planner_database)):
    row = db.scalar(text("SELECT snapshot FROM planner WHERE id=1"))
    if row and json.loads(row).get('e1'):
        import e1_schedule
        _,_,plan,gs,reviews,finished=e1_schedule.current(db,db.info["workspace_root"])
        projected=e1_schedule.overlay(plan,reviews,finished,gs)
        projected['tasks']=[x for x in projected['tasks'] if x.get('status') not in ('inactive','unavailable')]
        # Legacy JavaScript getDay() is Sunday=0; canonical E1 weekdays are Monday=0.
        projected['rest']=sorted((n+1)%7 for n in projected['rest'])
        return Planner.model_validate(projected)
    return Planner.model_validate_json(row) if row else Planner()


@app.put("/api/v1/planner", dependencies=[Depends(authorize)])
def write_plan(plan: Planner, db=Depends(planner_database)):
    import e1_schedule
    db.exec_driver_sql("BEGIN IMMEDIATE")
    if e1_schedule.managed(db):raise HTTPException(409,"计划已采用E1稳定身份，请通过学习计划预览确认修改")
    if read_plan(db).version != plan.version:
        raise HTTPException(409)
    if {gid for task in plan.tasks for gid in [task.goal, *task.shared]} - {goal["id"] for goal in goals(db)}:
        raise HTTPException(422)
    plan.version += 1
    db.execute(text("INSERT OR REPLACE INTO planner VALUES (1,:snapshot)"),
               dict(snapshot=plan.model_dump_json()))
    return plan


@app.post("/api/v1/goals", dependencies=[Depends(authorize)])
def create_goal(goal: Goal, db=Depends(goal_database)):
    uid = str(uuid4())
    db.execute(text("INSERT INTO long_goals VALUES (:id, :snapshot)"),
               dict(id=uid, snapshot=goal.model_dump_json()))
    return dict(id=uid, **goal.model_dump())


@app.put("/api/v1/goals/{uid}", dependencies=[Depends(authorize)])
def update_goal(uid: str, goal: Goal, db=Depends(goal_database)):
    import e1_goals
    db.exec_driver_sql("BEGIN IMMEDIATE")
    if e1_goals.is_managed(db,uid):raise HTTPException(409,"目标已采用E1生命周期，请通过目标预览确认修改")
    result = db.execute(text("UPDATE long_goals SET snapshot=:snapshot WHERE id=:id"),
                        dict(id=uid, snapshot=goal.model_dump_json()))
    if not result.rowcount:
        raise HTTPException(404, "目标不存在")
    return dict(id=uid, **goal.model_dump())


@app.get("/api/v1/tasks")
def tasks(db=Depends(task_database)):
    return [dict(id=uid, **json.loads(snapshot)) for uid, snapshot in db.execute(
        text("SELECT id, snapshot FROM cognitive_tasks ORDER BY rowid DESC"))]


@app.post("/api/v1/tasks", dependencies=[Depends(authorize)])
def freeze(task: Task, db=Depends(task_database)):
    uid = str(uuid4())
    db.execute(text("INSERT INTO cognitive_tasks VALUES (:id, :snapshot)"),
               dict(id=uid, snapshot=task.model_dump_json()))
    return dict(id=uid, **task.model_dump())


from fastapi import Body as Payload
from hashlib import sha256


@app.post("/api/v1/resources/{node}", dependencies=[Depends(authorize)])
def resources(node: str, x_source: str = Header(""), save: bool = False,
              raw: bytes = Payload(b"", media_type="application/octet-stream"),
              path: str | None = None):
    root = active_workspace(path)
    with notes.lock, database(root).begin() as db:
        if save:db.exec_driver_sql("BEGIN IMMEDIATE")
        if node not in notes.scan(root / "knowledge"):
            raise HTTPException(404)
        exists=db.dialect.has_table(db,"resources")
        if save and x_source and not exists:
            db.execute(text("""CREATE TABLE IF NOT EXISTS resources (
                node TEXT,digest TEXT,source TEXT,body TEXT,original BLOB,
                PRIMARY KEY(node,digest,source))"""));exists=True
        from urllib.parse import unquote
        source = unquote(x_source)
        preview = None
        if source:
            try:
                body = extract(source, raw).strip()
                if not body or len(body) > 2000000:
                    raise ValueError
            except Exception:
                raise HTTPException(422, "无法提取文本")
            digest = sha256(body.encode()).hexdigest()
            duplicate = db.scalar(text("SELECT source FROM resources WHERE digest=:digest LIMIT 1"),dict(digest=digest)) if exists else None
            if save:
                db.execute(text("INSERT OR IGNORE INTO resources VALUES (:node,:digest,:source,:body,:raw)"),
                           dict(node=node, digest=digest, source=source, body=body, raw=raw))
            else:
                preview = dict(source=source, body=body, duplicate=duplicate)
        rows=db.execute(text("SELECT source,body FROM resources WHERE node=:node ORDER BY rowid DESC"),dict(node=node)).mappings() if exists else []
        return dict(items=[dict(row) for row in rows],preview=preview)


def extract(source, raw):
    if len(raw) > 10000000:
        raise ValueError
    if source.startswith(("https://", "http://")) or source.lower().endswith((".html", ".htm")):
        return raw.decode("utf-8-sig")
    if source.lower().endswith(".pdf"):
        from io import BytesIO
        from pypdf import PdfReader
        return "\n".join(page.extract_text() for page in PdfReader(BytesIO(raw)).pages)
    if source.lower().endswith((".md", ".markdown", ".txt")):
        return raw.decode("utf-8-sig")
    lower=source.lower()
    if (lower.endswith(".png") and raw.startswith(b"\x89PNG\r\n\x1a\n") or
        lower.endswith((".jpg",".jpeg")) and raw.startswith(b"\xff\xd8\xff") or
        lower.endswith(".gif") and raw[:6] in (b"GIF87a",b"GIF89a") or
        lower.endswith(".webp") and raw.startswith(b"RIFF") and raw[8:12]==b"WEBP"):
        return "图像附件（未提取文字；可查看原件） SHA256:"+sha256(raw).hexdigest()
    raise ValueError

@app.get("/api/v1/tasks/{uid}/verification")
def verification_state(uid: str, db=Depends(task_database)):
    return verification.load(db, uid)


def committed_learning_feedback(db,root,activation,reason,event_id):
    # The recorded learning result must survive even if automatic scheduling
    # conflicts or a later workspace change prevents scheduling. Never run on GET.
    db.commit()
    try:
        if d2_activation()!=activation or active_workspace(str(root))!=root:
            return dict(status="scope-changed",reason=reason)
        report=e1_schedule.replan_on_change(root,database,reason,event_id)
        return report if report.get("status")!="not-authorized" else None
    except Exception:
        return dict(status="failed",reason=reason)

@app.post("/api/v1/tasks/{uid}/verification", dependencies=[Depends(authorize)])
def verify(uid: str, turn: verification.Turn, db=Depends(task_database)):
    if e3_evaluation.managed(db,uid):raise HTTPException(409,"已采用受授权的统一核验，请使用当前入口")
    root=db.info["workspace_root"];activation=d2_activation()
    if turn.action == "appeal":
        weekly.settle(db)
    state = verification.advance(db, uid, turn)
    target = turn.target if turn.action == "appeal" else -1
    if turn.action == "appeal" or turn.action == "answer" and state["history"][target]["passed"]:
        task = db.scalar(text("SELECT snapshot FROM cognitive_tasks WHERE id=:id"), dict(id=uid))
        task = json.loads(task)
        contributions.mastery(db, uid, task, state["history"], state["history"][target]["at"], turn.objection)
        if turn.action == "appeal":
            report=committed_learning_feedback(db,root,activation,"assessment-corrected",uid+":"+str(state["revision"]))
            if report is not None:state["planFeedback"]=report
            return state
        item = state["history"][-1]
        target = "body:" + task["body_id"] if task.get("body_id") else task["scope"]
        unit = echoes.identity(target, **task["criteria"][item["index"]])
        state["credited"] = echoes.credit(
            db, [(unit, item["question"], item["answer"])],
            echoes.datetime.fromisoformat(item["at"]).timestamp(), "实践", uid)
    if turn.action=="answer":
        report=committed_learning_feedback(db,root,activation,"verification-recorded",uid+":"+str(state["revision"]))
        if report is not None:state["planFeedback"]=report
    return state


@app.post("/api/v1/contributions", dependencies=[Depends(authorize)])
def confirm_discovery(data: contributions.Discovery, db=Depends(task_database)):
    return contributions.discover(db, data)


@app.post("/api/v1/contributions/connection", dependencies=[Depends(authorize)])
def confirm_connection(data: contributions.Connection, db=Depends(task_database)):
    # Use exactly the same workspace for the relation and its Markdown endpoints.
    root = db.info["workspace_root"]
    link_table(db)
    edge=db.execute(text("SELECT node,target FROM knowledge_links WHERE id=:id AND kind!='投影'"),dict(id=data.link)).first()
    source=notes.scan(root/"knowledge")
    if edge:
        ctx=library_api.context(home,root,db)
        if not any(row["id"]==data.link for row in c3_changes.effective_links(db,source,aliases=ctx["aliases"])):
            raise HTTPException(409,"该关系的原始依据待复核，不能当作正式学习证据")
        if not all(library_api.info(ctx,uid)["shareEligible"] for uid in edge):raise HTTPException(403,"来源权限不允许模型核验")
    return contributions.connect(db, data, source)


@app.get("/api/v1/chronicle")
def timeline(db=Depends(task_database)):
    return chronicle.changes(db)

@app.get("/api/v1/weekly/{week}/{revision}/{fmt}")
def export_report(week: date, revision: int, fmt: Literal["json","csv","md"], preview: bool=False, db=Depends(task_database)):
    from fastapi.responses import Response
    snapshot = None
    if db.dialect.has_table(db, "weekly_reports"):
        snapshot = db.scalar(text("SELECT snapshot FROM weekly_reports WHERE week=:week AND revision=:revision"),
                             dict(week=week.isoformat(),revision=revision))
    if not snapshot:
        raise HTTPException(404, "Settled revision not found")
    content = chronicle.export_revision(json.loads(snapshot),fmt)
    if preview:
        return {"content":content}
    return Response(content,
                    media_type={"json":"application/json","csv":"text/csv","md":"text/markdown"}[fmt],
                    headers={"Content-Disposition": f'attachment; filename="weekly-{week}-r{revision}.{fmt}"'})

@app.get("/api/v1/weekly")
def reports(zone: str, db=Depends(task_database)):
    try:
        return weekly.settle(db, zone)
    except (KeyError, ValueError):
        raise HTTPException(422, "工作区时区无效")


@app.get("/api/v1/contributions")
def contribution_history(path: str | None = None):
    root = active_workspace(path)
    try:
        connection = database(root, readonly=True).connect()
    except OperationalError:
        raise HTTPException(409, "工作区数据库无法打开") from None
    with connection as db:
        return contributions.events(db, readonly=True)


app.include_router(notes.routes(active_workspace, database, authorize, checked_structure))
@app.post("/api/v1/echoes/{uid}/prediction", dependencies=[Depends(authorize)])
def predict_review(uid: str, turn: echoes.Prediction, db=Depends(task_database)):
    e6_reviews.guard_legacy(db,uid)
    return echoes.predict(db, uid, turn)


@app.get("/api/v1/echoes")
def daily_echoes(db=Depends(task_database)):
    return echoes.queue(db)


@app.post("/api/v1/exams/{key}", dependencies=[Depends(authorize)])
def start_exam(key: str, db=Depends(goal_database)):
    data = db.scalar(text("SELECT data FROM generated_papers WHERE id=:key"), dict(key=key))
    if not data:
        raise HTTPException(404)
    return papers.start(db, json.loads(data))


@app.put("/api/v1/exams/{key}", dependencies=[Depends(authorize)])
def save_exam(key: str, draft: papers.Draft, db=Depends(goal_database)):
    return papers.save(db, key, draft)


@app.post("/api/v1/exams/{key}/diagnosis", dependencies=[Depends(authorize)])
def diagnose_exam(key: str, data: papers.Diagnosis, db=Depends(goal_database)):
    return papers.diagnose(db, key, data)


@app.post("/api/v1/exams/{key}/mark", dependencies=[Depends(authorize)])
def mark_exam(key: str, data: papers.ModelRequest, db=Depends(goal_database)):
    return papers.mark(db, key, data)


@app.get("/api/v1/papers")
def paper_options(db=Depends(goal_database)):
    return dict(scopes=sorted({u["scope"] for u in echoes.units(db).values()}),
                attempts=papers.attempts(db), materials=papers.resources(db), goals=goals(db))


@app.post("/api/v1/papers", dependencies=[Depends(authorize)])
def create_paper(plan: papers.Plan, db=Depends(goal_database)):
    if plan.materials:
        # Legacy explicit paper-material selection is a local model pathway;
        # the same source policy still vetoes strict/denied attachments.
        ctx=library_api.context(home,db.info["workspace_root"],db)
        for digest in plan.materials:
            owners=list(db.scalars(text("SELECT DISTINCT node FROM resources WHERE digest=:id"),dict(id=digest))) if db.dialect.has_table(db,"resources") else []
            if not owners or not all(library_api.info(ctx,uid)["shareEligible"] for uid in owners):raise HTTPException(403,"附件来源权限不允许模型使用")
    return papers.generate(db, plan)


class Analogy(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    source: str = Field(min_length=1, max_length=80)
    target: str = Field(min_length=1, max_length=80)
    shared: str = Field(min_length=1, max_length=500)
    difference: str = Field(min_length=1, max_length=500)
    limit: str = Field(min_length=1, max_length=500)


def analogy_database(x_workspace: str = Header()):
    root = Path(json.loads(current.read_text("utf8"))["path"])
    from urllib.parse import unquote
    if str(root) != unquote(x_workspace):
        raise HTTPException(409)
    with database(root).begin() as db:
        db.execute(text("""CREATE TABLE IF NOT EXISTS analogies (
            id TEXT PRIMARY KEY, pair TEXT UNIQUE, comparison TEXT NOT NULL)"""))
        db.execute(text("CREATE TABLE IF NOT EXISTS analogy_reviews (id TEXT PRIMARY KEY, review TEXT)"))
        yield db


@app.get("/api/v1/analogies")
def analogies(db=Depends(analogy_database)):
    return [dict(id=uid, review=json.loads(review) if review else None, **json.loads(comparison)) for uid, comparison, review in
            db.execute(text("SELECT id, comparison, review FROM analogies LEFT JOIN analogy_reviews USING(id) ORDER BY analogies.rowid DESC"))]


@app.post("/api/v1/analogies", dependencies=[Depends(authorize)])
def confirm_analogy(route: Analogy, db=Depends(analogy_database)):
    pair = sorted([route.source.casefold(), route.target.casefold()])
    if pair[0] == pair[1]:
        raise HTTPException(422)
    db.execute(text("INSERT INTO analogies VALUES (:id,:pair,:comparison) ON CONFLICT(pair) DO NOTHING"),
               dict(id=str(uuid4()), pair=json.dumps(pair), comparison=route.model_dump_json()))
    return analogies(db)


@app.post("/api/v1/analogies/{uid}/verify", dependencies=[Depends(authorize)])
def verify_route(uid: str, answer: verification.Explanation, db=Depends(analogy_database)):
    row = db.scalar(text("SELECT comparison FROM analogies WHERE id=:id"), dict(id=uid))
    if not row:
        raise HTTPException(404)
    review = verification.assess_route(json.loads(row), answer)
    db.execute(text("INSERT OR REPLACE INTO analogy_reviews VALUES (:id,:review)"),
               dict(id=uid, review=json.dumps(review)))
    return analogies(db)
@app.post("/api/v1/echoes/{uid}", dependencies=[Depends(authorize)])
def submit_review(uid: str, turn: echoes.Review, db=Depends(task_database)):
    e6_reviews.guard_legacy(db,uid)
    root=db.info["workspace_root"];activation=d2_activation()
    result=echoes.review(db,uid,turn)
    report=committed_learning_feedback(db,root,activation,"review-recorded",uid+":"+str(turn.cycle))
    if report is not None:result["planFeedback"]=report
    return result


import public_sharing
app.include_router(public_sharing.router(current, database, authorize, lambda db, rows: persist_sky(db, [Body.model_validate(row) for row in rows])))

import guide_api
import maintenance
app.include_router(maintenance.routes(current, database, authorize,lambda root,mode,endpoint,model,paid: guide_api.restored_guard(home,root,mode,endpoint,model,paid)))

import portable
app.include_router(portable.routes(current, authorize, active_workspace,home=home,activation=lambda:d2_activation(),managed_backup_guard=lambda root:f2_managed_index.backup_state(home,root)))
import workspace_picker
def recover_pending(root):
    engine=database(root)
    with engine.begin() as db:
        pending=db.dialect.has_table(db,"note_operations") and db.scalar(text("SELECT 1 FROM note_operations WHERE done=0 LIMIT 1"))
    if pending:notes.recover(root/"knowledge",engine)
    # Reserved C4 journal staging files can remain after a terminated
    # pre-commit process. Only recognized regular orphan staging paths are
    # removed; committed sources and all normal user files stay untouched.
    import re
    folder=root/"knowledge"
    with engine.begin() as db:
        issued=set(db.scalars(text("SELECT request_id FROM note_operations"))) if db.dialect.has_table(db,"note_operations") else set()
    if folder.is_dir() and folder.resolve()==root.resolve()/"knowledge":
        for stage in folder.glob("c4-*.tmp"):
            if (re.fullmatch(r"c4-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",stage.stem)
                and stage.stem not in issued and not stage.is_symlink() and stage.is_file()
                and stage.resolve().parent==folder.resolve()):
                stage.unlink()

@app.on_event("startup")
def recover_domain_stages():
    if current.exists():
        with notes.lock:
            recover_pending(active_workspace())

app.include_router(workspace_picker.routes(current, authorize,recover_pending))

import approval
app.include_router(approval.router(current, database, authorize, Body, persist_sky))

import surface_layout
app.include_router(surface_layout.router(active_workspace,database,authorize,structure,record,home=home))
import g3_learning_overview
app.include_router(g3_learning_overview.router(active_workspace,database))

import library_api
import guide_scopes
import c3_changes
changes=c3_changes.Service(home,active_workspace,database,Body,persist_sky,structure,record)
app.include_router(changes.routes(authorize))
import d1_lifecycle
app.include_router(d1_lifecycle.router(changes,authorize))
import d4_reclassification
app.include_router(d4_reclassification.router(changes,authorize))
import c4_domain
domains=c4_domain.Service(changes)
app.include_router(domains.routes(authorize))
import c5_analysis
analyses=c5_analysis.Service(domains,usage)
domains.c5_guard=analyses.check_handoff
import knowledge_map
analyses.maps = knowledge_map.Service(analyses)
app.include_router(analyses.maps.routes(authorize))
app.include_router(analyses.routes(authorize))
import c6_journal
journal=c6_journal.Service(home,active_workspace,database,changes,domains,analyses)
changes.journal_hook=lambda root,p:journal.note_plan(root,"approval",p)
domains.journal_hook=lambda root,p:journal.note_plan(root,"domain",p)
changes.journal_cleaned=lambda root,uid:journal.cleaned(root,"approval",uid)
domains.journal_cleaned=lambda root,uid:journal.cleaned(root,"domain",uid)
def journal_read_auth(x_session: str | None=Header(None), origin: str | None=Header(None)):
    if not x_session or not secrets.compare_digest(x_session,token) or origin is not None and origin!=f"http://127.0.0.1:{port}":
        raise HTTPException(403,"当前会话无权读取私人历史")
app.include_router(journal.routes(authorize,journal_read_auth))

# D2 local-only maintenance uses the current marker's replacement identity as
# an activation fence (A -> B -> A cannot publish results from the first A).
def d2_activation():
    st=current.stat()
    return (st.st_dev,st.st_ino,st.st_mtime_ns,st.st_ctime_ns,st.st_size)

import d2_maintenance
import d2_suggestions
inspection=d2_maintenance.Service(home,active_workspace,database,d2_activation)
suggestions=d2_suggestions.Service(home,active_workspace,database,changes)
changes.suggestion_context=suggestions.approval_context
changes.suggestion_guard=suggestions.guard
changes.suggestion_committed=suggestions.committed
app.include_router(inspection.routes(authorize))
app.include_router(suggestions.routes(authorize))

# A configured local retention rule is honored automatically on active
# workspace startup, on every journal/guide access, and during open sessions.
import asyncio
_journal_periodic=None
_inspection_periodic=None
def sweep_journal():
    if not current.exists():return
    with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3_changes.LOCK,c5_analysis.LOCK,c6_journal.LOCK:
        try:root=active_workspace()
        except HTTPException:return
        if journal.exists(root):
            if journal.draft_mode(root) or journal.has_conversations(root):journal.activate_drafts(root)
            journal.cleanup_due(root)
@app.on_event("startup")
async def start_journal_sweep():
    global _journal_periodic
    await asyncio.to_thread(sweep_journal)
    async def loop():
        while True:
            await asyncio.sleep(60)
            try:await asyncio.to_thread(sweep_journal)
            except (HTTPException,OSError):pass
    _journal_periodic=asyncio.create_task(loop())
@app.on_event("shutdown")
async def stop_journal_sweep():
    if _journal_periodic:_journal_periodic.cancel()

@app.on_event("startup")
async def start_inspection_schedule():
    global _inspection_periodic
    async def loop():
        while True:
            # Scope and local-opt-in are checked by tick; no implicit scan
            # when the user has not set an automatic local rule.
            await asyncio.sleep(15)
            await asyncio.to_thread(inspection.tick)
    _inspection_periodic=asyncio.create_task(loop())

@app.on_event("shutdown")
async def stop_inspection_schedule():
    if _inspection_periodic:_inspection_periodic.cancel()
    await asyncio.to_thread(inspection.shutdown)
    import f2_jobs
    with notes.lock:f2_jobs.manager.close()
    await asyncio.to_thread(f2_jobs.manager.join)

import e1_goals,e1_schedule,s10_grants,s10_agent_actions,e2_resources,cli_host,cli_http,e3_evaluation,e3_exam_service,cli_evaluation_provider,cli_evaluation_transport,e4_projects,e5_progress,e6_reviews,e6_exam_bridge,e7_growth_rules,e7_economy
agent_grants=s10_grants.Service(home,active_workspace,database,d2_activation)
analyses.agent_grants=agent_grants
app.include_router(agent_grants.routes(authorize,usage))
app.include_router(s10_agent_actions.Service(agent_grants,domains,analyses).routes(authorize))
cli_host_service=cli_host.Service(agent_grants,domains,analyses)
app.include_router(cli_http.router(cli_host_service,authorize))
cli_eval_adapter=cli_evaluation_provider.Service(home,active_workspace,database,agent_grants,providers=cli_host_service.providers)
structured_cli=cli_evaluation_transport.StructuredCli(cli_host_service.providers)
app.include_router(e3_evaluation.router(home,active_workspace,database,authorize,agent_grants,d2_activation,cli_adapter=cli_eval_adapter))
e3_exams=e3_exam_service.Service(home,active_workspace,database,agent_grants,cli=structured_cli)
app.include_router(e3_exams.routes(authorize))
app.include_router(e4_projects.router(home,active_workspace,database,authorize,d2_activation))
app.include_router(e5_progress.router(home,active_workspace,database,authorize,d2_activation))
app.include_router(e6_reviews.router(home,active_workspace,database,authorize,agent_grants,d2_activation,cli_adapter=cli_eval_adapter))
app.include_router(e6_exam_bridge.router(home,active_workspace,database,authorize))
app.include_router(e7_growth_rules.router(home,active_workspace,database,authorize,d2_activation))
app.include_router(e7_economy.router(home,active_workspace,database,authorize,d2_activation))
app.include_router(e1_goals.router(active_workspace,database,authorize))
app.include_router(e1_schedule.Service().routes(authorize,active_workspace,database))
app.include_router(e2_resources.router(home,active_workspace,database,authorize))
app.include_router(guide_api.router(home,active_workspace,database,authorize,usage,materials,changes,domains,journal,agent_grants))
app.include_router(library_api.router(home,active_workspace,database,authorize))
# JR101 private authority is always available, including public-transfer rollback.
if tag_release.RELEASE.private_tags:
    import celestial_tags
    app.include_router(celestial_tags.router(home,active_workspace,database,authorize,d2_activation))
app.include_router(public_sharing.c2_router(home,active_workspace,database,authorize))
import f2_managed_index
if f2_managed_index.SUPPORTED:
    import f2_managed_bulk
    managed_index_service=f2_managed_index.Service(home,active_workspace,d2_activation)
    app.include_router(f2_managed_index.router(home,active_workspace,authorize,d2_activation,service=managed_index_service))
    app.include_router(f2_managed_bulk.router(managed_index_service,authorize))

if F2_WORKBENCH_ENABLED:
    import f2_workbench_summary
    app.include_router(f2_workbench_summary.router(home, active_workspace, authorize, d2_activation))

app.mount("/", StaticFiles(directory=Path(__file__).parent / "frontend/dist", html=True))

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=port, proxy_headers=False)
