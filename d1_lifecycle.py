"""D1 JR94: reversible planet archive and explicit, scoped owner migration.

A permanent action removes only the selected celestial record and its
projection entrances. It never deletes Markdown, verification, rewards,
plans, or an unrelated node. Unresolved children, direct history and every
primary plot without a selected existing shared destination block removal.
"""
from datetime import datetime, timezone
from hmac import compare_digest
import json
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

import c3_changes as c3
import f1_lifecycle_impact as f1
import library_api as library
import notes
import celestial_tags
import surface_layout as surface

AUDIT = "planet_lifecycle_changes"
TOMBSTONES = "retired_planet_ids"
Id = Annotated[str, Field(min_length=1, max_length=180)]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    path: str = Field(min_length=1)
    planetId: Id
    operation: Literal["archive", "restore", "delete"]
    destinationByKnowledge: dict[Id, Id] = Field(default_factory=dict, max_length=500)


class Confirm(Request):
    previewToken: str = Field(pattern=r"^[a-f0-9]{64}$")
    confirmPermanent: Literal[True] | None = None


def retired_ids(db):
    return set(db.scalars(text(f"SELECT planet_id FROM {TOMBSTONES}"))) if surface.has(db, TOMBSTONES) else set()


def guard_sky(db, bodies, old, *, lifecycle=False):
    """Ordinary sky updates cannot archive, unarchive, delete or resurrect here."""
    by_id = {body.id: body for body in bodies}
    if by_id.keys() & retired_ids(db):
        raise HTTPException(409, "永久删除的行星身份不能恢复，请创建新对象")
    celestial_tags.guard_removal(db, {b["id"] for b in old} - by_id.keys())
    if lifecycle:
        return bodies
    prior = {body["id"]: body for body in old}
    archived = {body["id"] for body in old if body.get("archived")}
    frozen = {bid for bid in prior if not surface.active_body(bid,prior)}
    removed = prior.keys() - by_id.keys()
    if frozen & removed or any(surface.is_planet(prior[bid],prior) for bid in removed):
        raise HTTPException(409, "请先归档并预览行星影响，再明确确认永久删除；归档子天体须先恢复")
    proposed = {bid:body.model_dump(exclude_none=True) for bid,body in by_id.items()}
    for bid in archived:
        proposed[bid]["archived"]=True
    result = []
    for body in bodies:
        if body.archived and body.id not in archived:
            raise HTTPException(409, "归档只可通过单独的影响预览确认")
        if body.id in frozen:
            # Compatibility: generic readers/editors may omit the marker, but
            # may not relocate/edit frozen planets or their satellites.
            saved = type(body).model_validate(prior[body.id])
            carried = {"archived": True} if body.id in archived else {}
            for field in ("celestial", "visualType", "environmentRecipe"):
                if field not in body.model_fields_set:
                    carried[field] = getattr(saved, field)
            restored = body.model_copy(update=carried)
            if saved.model_dump() != restored.model_dump():
                raise HTTPException(409, "归档行星及子天体需先恢复才能编辑")
            result.append(restored)
        elif body.parent and not surface.active_body(body.id,proposed):
            raise HTTPException(409, "不能在已归档的行星下新增或迁入天体")
        else:
            result.append(body)
    return result


def snapshot_rows(db, table):
    if table not in {"cognitive_tasks", "long_goals"}:
        raise ValueError("unsupported impact table")
    if not surface.has(db, table):
        return []
    return [(uid, json.loads(raw)) for uid, raw in db.execute(
        text(f"SELECT id,snapshot FROM {table} ORDER BY id"))]


def projections_for(links, aliases, note_id):
    return [e for e in links if e["kind"] == "投影" and
            surface.resolve(e["node"], aliases) == note_id]


def _plan(changes, root, db, data):
    ctx, policy, link_rows, proofs, revisions = changes.state(root, db)
    sky, records, aliases = ctx["sky"], ctx["records"], ctx["aliases"]
    links = list(link_rows.values())
    planet_id = data.planetId
    planet = sky.get(planet_id)
    if not surface.is_planet(planet, sky):
        raise HTTPException(404, "待处理的行星不存在")
    if not f1.Scope(db,ctx).body_readable(planet_id):
        raise HTTPException(404, "待处理的行星不可见")
    if not c3.permitted(policy, ctx, [planet_id]):
        raise HTTPException(403, "当前归属禁止处理行星")
    if data.operation != "delete" and data.destinationByKnowledge:
        raise HTTPException(422, "仅永久删除前可选择共享主归属迁移")
    children = [dict(id=item["id"], name=item["name"]) for item in sky.values()
                if item.get("parent") == planet_id]
    layout = surface.rows(db)
    owned = [item for item in layout if item["planetId"] == planet_id]
    removed = [item for item in links if item["kind"] == "投影" and item["target"] == planet_id]
    direct = [item for item in links if (planet_id in (item["node"], item["target"]))
              and item not in removed]
    affected_notes = {surface.resolve(nid, aliases) for item in owned for nid in item["noteRefs"]}
    affected_notes.update(surface.resolve(item["node"], aliases) for item in removed)
    scope=f1.Scope(db,ctx,entities=({item["knowledgeId"] for item in owned}|{planet_id}),
        note_ids=affected_notes,plot_ids={item["id"] for item in owned},planet_ids={planet_id})
    affected_entities = set(scope.entities)
    relevant_relationships = [dict(id=e["id"], node=e["node"], target=e["target"], kind=e["kind"])
                              for e in links if e["kind"] != "投影" and
                              ({surface.resolve(e["node"], aliases), surface.resolve(e["target"], aliases)}
                               & (affected_entities | {planet_id}))]
    related_plans = [(gid, value) for gid, value in snapshot_rows(db, "long_goals")
                     if {step["node"] for step in value.get("stages", [])} &
                     (affected_entities | {planet_id})]
    all_tasks=dict(snapshot_rows(db,"cognitive_tasks"))
    related_tasks = [(tid, value) for tid, value in all_tasks.items()
                     if surface.resolve(value.get("body_id", ""), aliases) in
                     (affected_entities | {planet_id})]
    verified = set(db.scalars(text("SELECT task FROM verification"))) if surface.has(db, "verification") else set()
    related_evidence = [dict(taskId=tid, entityId=value.get("body_id", ""),
                             hasVerification=tid in verified)
                        for tid, value in related_tasks]
    import e1_goals
    e1_plans,e1_stamp=e1_goals.affected_goal_impact(db,ctx,affected_entities|{planet_id},related_tasks)
    plan_impact={gid:dict(id=gid,affectedStages=[i+1 for i,stage in enumerate(value.get("stages",[]))
                 if stage["node"] in (affected_entities|{planet_id})]) for gid,value in related_plans}
    plan_impact.update({plan["id"]:plan for plan in e1_plans})
    relation_evidence = [
        dict(relationId=e["id"], sources=sorted({p["noteId"] for p in proofs[e["id"]]["proofs"].values()}))
        for e in relevant_relationships if e["id"] in proofs
    ]
    impact = dict(
        children=children,
        primaryPlots=[],
        projections=[dict(id=e["id"], noteId=surface.resolve(e["node"], aliases), planetId=planet_id)
                     for e in removed],
        notes=[dict(noteId=nid, version=records[nid][1]["expected_version"] if nid in records else None,
                    references=ctx["refs"].get(nid, []), missing=nid not in records)
               for nid in sorted(affected_notes)],
        relationships=relevant_relationships,
        plans=[plan_impact[gid] for gid in sorted(plan_impact)],
        projects=[dict(id=tid, entityId=value.get("body_id", ""),
                       source=value.get("source"), difficulty=value.get("difficulty"))
                  for tid, value in related_tasks],
        evidence=related_evidence,
        relationshipEvidence=relation_evidence,
        deletesOriginalNotes=False,
        preservesHistory=True,
    )
    blocking = []
    tag_count=celestial_tags.impact(db,planet_id)
    if tag_count:
        impact["celestialTagCount"]=tag_count
        if data.operation=="delete":
            blocking.append("请先恢复这颗行星并明确移除其标签，再归档并重新预览永久删除。")
    if data.operation == "archive" and planet.get("archived"):
        blocking.append("行星已归档")
    elif data.operation != "archive" and not planet.get("archived"):
        blocking.append("恢复或永久删除仅对已归档行星开放")
    chosen = data.destinationByKnowledge
    if chosen.keys() - {item["knowledgeId"] for item in owned}:
        blocking.append("迁移选项包含非本行星主归属")
    if data.operation == "delete":
        if children:
            blocking.append("仍有子天体：必须先明确处理，不会级联删除")
        if direct:
            blocking.append("行星仍有直接关系，请先另外明确处理")
        if any(stage["node"] == planet_id for _, value in related_plans for stage in value.get("stages", [])):
            blocking.append("学习计划直接引用该行星，请先调整计划")
        if any(value.get("body_id") == planet_id for _, value in related_tasks):
            blocking.append("任务或证据直接引用该行星，不能移除历史目标")
        if not c3.permitted(policy, ctx, affected_notes) or not all(scope.note_readable(n) for n in affected_notes):
            blocking.append("有原文或投影归属禁止改动")
        # Removing the last restrictive association cannot silently make a
        # source readable / eligible for sending to a model.
        for nid in affected_notes & records.keys():
            before = library.policy_for(ctx["policy"], [
                bid for bid in ctx["domain"].get(nid, []) if sky[bid]["kind"] == "星系"])
            surviving = {
                ref["planetId"] for ref in ctx["refs"].get(nid, []) if ref["planetId"] != planet_id
            }
            surviving.update(e["target"] for e in projections_for(links, aliases, nid)
                             if e["target"] != planet_id)
            surviving.update(chosen[item["knowledgeId"]] for item in owned
                             if item["knowledgeId"] in chosen and nid in
                             {surface.resolve(ref, aliases) for ref in item["noteRefs"]})
            after = library.policy_for(ctx["policy"], [
                bid for target in sorted(surviving) for bid in library.ancestors(target, sky)
                if sky[bid]["kind"] == "星系"])
            if any(after[key] and not before[key] for key in before):
                blocking.append("删除会放宽既有原文读取或外发边界，请先调整授权")
                break
    migrations = []
    pairs = []
    for plot in owned:
        nid = surface.resolve(plot["sourceNoteId"], aliases)
        targets = {ref["planetId"] for ref in ctx["refs"].get(nid, [])}
        targets.update(e["target"] for e in projections_for(links, aliases, nid))
        destinations = [dict(id=bid, name=sky[bid]["name"]) for bid in sorted(targets - {planet_id})
                        if surface.is_planet(sky.get(bid), sky) and surface.active_body(bid,sky) and
                        c3.permitted(policy, ctx, [bid, nid]) and scope.body_readable(bid) and scope.note_readable(nid)]
        summary = dict(knowledgeId=plot["knowledgeId"], plotId=plot["id"], noteId=nid,
                       name=plot["name"], destinations=destinations)
        impact["primaryPlots"].append(summary)
        if data.operation != "delete":
            continue
        public_name=plot["name"] if scope.readable(plot["id"]) else "受限主归属"
        target = chosen.get(plot["knowledgeId"])
        if not scope.readable(plot["id"]) or nid not in records or target not in {item["id"] for item in destinations}:
            blocking.append(public_name + "：须选现有共享且可见可写的明确目标以保留主归属")
            continue
        if not c3.permitted(policy, ctx, [planet_id, target, *[
                surface.resolve(note_id, aliases) for note_id in plot["noteRefs"]]]):
            blocking.append(public_name + "：原文或目标权限不允许迁移")
            continue
        x, z = plot["x"], plot["z"]
        occupied=surface.layout_with_origins(db,layout,plot["id"])
        if surface.collision(occupied, target, x, z) or surface.hydrology_guard.conflicts(sky[target], x, z):
            x, z = surface.choose_position(occupied, target, sky[target])
        after = dict(plot, planetId=target, x=x, z=z, **surface.grouping(target, x, z))
        layout = [after if row["id"] == plot["id"] else row for row in layout]
        pairs.append((plot, after, nid))
        migrations.append(dict(knowledgeId=plot["knowledgeId"], plotId=plot["id"], noteId=nid,
            fromPlanetId=planet_id, toPlanetId=target, position=dict(x=x,z=z),
            oldPosition=dict(x=plot["x"], z=plot["z"])))
    audit_head = db.scalar(text(f"SELECT COALESCE(MAX(rowid),0) FROM {AUDIT}")) if surface.has(db, AUDIT) else 0
    learning_impact,learning_stamp=f1.collect(db,scope,all_tasks,{r["id"] for r in relevant_relationships},
        operation=data.operation,migrations=migrations,goal_ids=set(plan_impact))
    legacy_restricted=f1.redact_legacy(db,scope,impact,all_tasks,relevant_relationships)
    learning_impact["restrictedCounts"].update(legacy_restricted)
    impact["learningImpact"]=learning_impact
    if data.operation=="delete" and learning_impact["unknown"]:
        blocking.append("实际项目、核验或成长依赖有未知记录：先检查，不能静默永久删除")
    if data.operation=="delete" and learning_impact["publicTemplateReferences"]:
        blocking.append("公开模板仍直接引用该行星：须先明确处理这些非正式引用，不会级联删除")
    response = dict(operation=data.operation, planet=planet, impact=impact, migrations=migrations,
                    blocking=list(dict.fromkeys(blocking)))
    response["impactRevision"]=surface.signed([changes.identity(root),data.operation,planet_id,revisions,audit_head,
        related_plans,related_tasks,e1_stamp,learning_stamp,impact])
    # Include dependency snapshots but do not transmit task bodies, grading
    # evidence, unrestricted source text, signing secrets or provider config.
    response["previewToken"] = surface.signed(
        [data.model_dump(include=set(Request.model_fields)), revisions, audit_head,
         response, related_plans, related_tasks, sorted(verified & {i for i,_ in related_tasks}), e1_stamp,learning_stamp]
    )
    return response, pairs, removed


def router(changes, authorize):
    api = APIRouter(prefix="/api/v2/surface/lifecycle", dependencies=[Depends(authorize)])

    @api.post("/preview")
    def preview(data: Request):
        # Same lock order as C4/C3, with no provider/guide invocation.
        with notes.lock, library.LOCK, c3.LOCK:
            root = changes.active(data.path)
            with changes.database(root).begin() as db:
                db.exec_driver_sql("BEGIN")
                return _plan(changes, root, db, data)[0]

    @api.post("/confirm")
    def confirm(data: Confirm):
        if data.operation == "delete" and data.confirmPermanent is not True:
            raise HTTPException(422, "必须明确确认此次永久删除")
        with notes.lock, library.LOCK, c3.LOCK:
            root = changes.active(data.path)
            with changes.database(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE")
                report, migrations, removed = _plan(changes, root, db, data)
                if not compare_digest(data.previewToken, report["previewToken"]):
                    raise HTTPException(409, "预览已变化，请重新检查影响")
                if report["blocking"]:
                    raise HTTPException(409, dict(blocking=report["blocking"]))
                bodies = library.bodies(db)
                planet_id = data.planetId
                change = str(uuid4())
                at = datetime.now(timezone.utc).isoformat()
                if data.operation == "archive":
                    bodies[planet_id] = dict(bodies[planet_id], archived=True)
                elif data.operation == "restore":
                    bodies[planet_id].pop("archived")
                else:
                    before = changes.structure(db)
                    for previous, after, note_id in migrations:
                        surface.persist(db, after, previous, operation="confirmed-owner-migration", rehome=True)
                        db.execute(text("INSERT OR IGNORE INTO knowledge_links VALUES (:id,:node,:target,'投影')"),
                                   dict(id=str(uuid4()), node=note_id, target=after["planetId"]))
                    if removed:
                        for e in removed:
                            db.execute(text("DELETE FROM knowledge_links WHERE id=:id"), {"id": e["id"]})
                    if migrations or removed:
                        # Legacy blanket undo cannot recreate past entrances
                        # (C3 label forces explicit review rather than rollback).
                        changes.record(db,before,"C3 · 已确认的归属迁移与行星永久删除",before["aliases"])
                    del bodies[planet_id]
                    db.execute(text(f"CREATE TABLE IF NOT EXISTS {TOMBSTONES}(planet_id TEXT PRIMARY KEY, change_id TEXT NOT NULL)"))
                    db.execute(text(f"INSERT INTO {TOMBSTONES} VALUES (:planet,:id)"),dict(planet=planet_id,id=change))
                result = changes.persist(db,[changes.Body.model_validate(body) for body in bodies.values()],lifecycle=True)
                db.execute(text(f"""CREATE TABLE IF NOT EXISTS {AUDIT}
                    (id TEXT PRIMARY KEY, at TEXT NOT NULL, planet_id TEXT NOT NULL,
                     operation TEXT NOT NULL, receipt TEXT NOT NULL)"""))
                db.execute(text(f"INSERT INTO {AUDIT} VALUES (:id,:at,:planet,:op,:receipt)"),
                           dict(id=change,at=at,planet=planet_id,op=data.operation,
                                receipt=json.dumps(report["migrations"],ensure_ascii=False)))
                # The active workspace is also checked immediately before
                # transaction completion, never acting on a late other tab.
                changes.active(data.path)
                return dict(changeId=change,operation=data.operation,bodies=result,
                            migrations=report["migrations"],impactRevision=report["impactRevision"])
    return api

