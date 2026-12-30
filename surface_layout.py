"""B3 formal knowledge placement — not a note store, grader or reward ledger.

A placement is an explicit, versioned confirmation binding a new formal
knowledge identity to existing note IDs and a real planet. Reads only project
persistent placement + existing independent verification evidence; no writes.
"""
from hashlib import sha256
import hmac
import json
import math
from datetime import datetime, timezone
from typing import Annotated, Literal
import secrets
from uuid import NAMESPACE_URL, uuid5, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

import notes
import hydrology_guard


TABLE = "surface_knowledge_layout"
HISTORY = "surface_knowledge_history"
SPACING = 24
X_LIMIT, Z_LIMIT = 3200, 3200
_SECRET = secrets.token_bytes(32)


class Place(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    path: str
    planetId: str = Field(min_length=1, max_length=160)
    noteId: str = Field(min_length=1, max_length=160)
    name: str | None = Field(default=None, min_length=1, max_length=160)
    relatedNoteIds: list[Annotated[str, Field(min_length=1,max_length=160)]] = Field(default_factory=list, max_length=32)


class PlaceConfirm(Place):
    previewToken: str = Field(min_length=64, max_length=64)


class Move(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    path: str
    planetId: str = Field(min_length=1, max_length=160)
    plotId: str = Field(min_length=1, max_length=180)
    x: int = Field(ge=-X_LIMIT, le=X_LIMIT, strict=True)
    z: int = Field(ge=-Z_LIMIT, le=-40, strict=True)


class MoveConfirm(Move):
    previewToken: str = Field(min_length=64, max_length=64)


class Appearance(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    path: str
    planetId: str = Field(min_length=1,max_length=160)
    plotId: str = Field(min_length=1,max_length=180)
    style: Literal["jade","copper","slate"]
    scale: float = Field(strict=True,ge=.8,le=1.2,allow_inf_nan=False)


class AppearanceConfirm(Appearance):
    previewToken: str = Field(min_length=64,max_length=64)


class Reference(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    path: str
    planetId: str = Field(min_length=1,max_length=160)
    plotId: str = Field(min_length=1,max_length=180)
    noteId: str = Field(min_length=1,max_length=160)
    action: Literal["attach","detach"]


class ReferenceConfirm(Reference):
    previewToken: str = Field(min_length=64,max_length=64)


class HydrologyRead(BaseModel):
    model_config = ConfigDict(extra="forbid",str_strip_whitespace=True)
    path: str
    planetId: str = Field(min_length=1,max_length=160)


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def signed(value):
    return hmac.new(_SECRET, digest(value).encode(), sha256).hexdigest()


def has(db, table):
    return db.dialect.has_table(db, table)


def rows(db):
    if not has(db,TABLE):
        return []
    return [json.loads(raw) for raw in db.scalars(text(
        f"SELECT record FROM {TABLE} ORDER BY rowid"))]


def make_table(db):
    db.execute(text(f"""CREATE TABLE IF NOT EXISTS {TABLE} (
        knowledge_id TEXT PRIMARY KEY, source_note_id TEXT NOT NULL UNIQUE,
        planet_id TEXT NOT NULL, record TEXT NOT NULL)"""))


def persist(db, entry, previous=None, operation=None, *, rehome=False):
    make_table(db)
    values = dict(id=entry["knowledgeId"], note=entry["sourceNoteId"],
                  planet=entry["planetId"], record=json.dumps(entry, ensure_ascii=False))
    if previous is not None:
        if previous["planetId"]!=entry["planetId"] and not rehome:
            raise HTTPException(409,"知识主归属须明确预览")
        changed = db.execute(text(f"UPDATE {TABLE} SET planet_id=:planet,record=:record WHERE knowledge_id=:id AND planet_id=:old"),
                             dict(values,old=previous["planetId"]))
        if changed.rowcount != 1:
            raise HTTPException(409, "原地块已改变")
    else:
        db.execute(text(f"INSERT INTO {TABLE} VALUES (:id,:note,:planet,:record)"), values)
    # A monotonic layout version prevents a stale preview from being revived
    # if positions subsequently return to a previously used arrangement.
    db.execute(text(f"""CREATE TABLE IF NOT EXISTS {HISTORY} (
        seq INTEGER PRIMARY KEY, at TEXT NOT NULL, knowledge_id TEXT NOT NULL,
        operation TEXT NOT NULL, before TEXT, after TEXT NOT NULL)"""))
    db.execute(text(f"INSERT INTO {HISTORY}(at,knowledge_id,operation,before,after) VALUES (:at,:id,:op,:before,:after)"),
               dict(at=datetime.now(timezone.utc).isoformat(),id=entry["knowledgeId"],
                    op=operation or ("move" if previous is not None else "place"),
                    before=json.dumps(previous,ensure_ascii=False),after=values["record"]))


def aliases(db):
    if not has(db,"structure_history"):
        return {}
    return json.loads(db.scalar(text("SELECT aliases FROM structure_history ORDER BY revision DESC LIMIT 1")) or "{}")


def resolve(uid, redirects):
    seen=set()
    while uid in redirects:
        if uid in seen:
            raise HTTPException(409,"笔记存在无效的合并路径")
        seen.add(uid)
        uid=redirects[uid]
    return uid


def primary_index(layout, redirects):
    result = {}
    for entry in layout:
        main = resolve(entry["sourceNoteId"], redirects)
        if main in result and result[main]["knowledgeId"] != entry["knowledgeId"]:
            raise HTTPException(409,"多个正式知识共享主归属，需明确处理")
        result[main] = entry
    return result


def validate_aliases(db, redirects):
    primary_index(rows(db), redirects)


def validate_note_merge(db, node, target):
    """Merging note sources is not permission to merge two formal knowledge IDs."""
    existing = primary_index(rows(db), aliases(db))
    if node in existing and target in existing and existing[node]["knowledgeId"] != existing[target]["knowledgeId"]:
        raise HTTPException(409,"两篇笔记已分别归属于正式知识，请先确认知识迁移或合并")


def validate_planets(db, bodies):
    """Actual placement must not be orphaned by a generic celestial deletion."""
    by_id = {body.id: body.model_dump() for body in bodies}
    for entry in rows(db):
        if not is_planet(by_id.get(entry["planetId"]),by_id):
            raise HTTPException(409,"行星已有正式知识地块，请先进行明确迁移")


def is_planet(body, by_id):
    if not body or body.get("kind")!="天体" or body.get("celestial")=="卫星":
        return False
    return body.get("celestial")=="行星" or not body.get("parent") or by_id.get(body["parent"],{}).get("kind")=="星系"


def active_body(body_id, bodies):
    """Archived ancestry removes an object from active exploration, not from local history."""
    visited=set()
    while body_id in bodies:
        if body_id in visited or bodies[body_id].get("archived"):
            return False
        visited.add(body_id)
        body_id=bodies[body_id].get("parent")
    return True


def load_context(db, root, planet=None):
    raw = db.scalar(text("SELECT data FROM sky WHERE id=1")) if has(db,"sky") else None
    bodies = {body["id"]:body for body in json.loads(raw or "[]")}
    if planet is not None and not is_planet(bodies.get(planet), bodies):
        raise HTTPException(404,"行星不存在或不是可布置的行星")
    redirects=aliases(db)
    layout=rows(db)
    records=notes.scan(root/"knowledge")
    links=[dict(row) for row in db.execute(text("SELECT * FROM knowledge_links ORDER BY id")).mappings()] if has(db,"knowledge_links") else []
    all_links=links
    if has(db,"c3_relation_evidence"):
        from c3_changes import effective_links
        links=effective_links(db,records,links,redirects)
    workspace_id=db.scalar(text("SELECT id FROM workspaces"))
    actual={
        "workspaceId":workspace_id,"planetId":planet,
        "layout":layout,"bodyIds":set(bodies),"bodies":bodies,"notes":{uid:note for uid,(_,note) in records.items()},
        "links":links,"aliases":redirects,"rawLinks":all_links,"records":records,"sourceRoot":root,
        "primary":primary_index(layout,redirects),
    }
    version=db.scalar(text(f"SELECT COALESCE(MAX(seq),0) FROM {HISTORY}")) if has(db,HISTORY) else 0
    manifest=json.loads((root/"universe.json").read_text("utf8"))
    # A data-only restore keeps stable IDs and geometry, but cannot replay a
    # signed uncommitted receipt from another path or former restored instance.
    scope=digest([str(root.resolve()),manifest.get("profileInstanceId")])
    actual["revision"]=digest({"version":version,"layout":layout,"scope":scope})
    return actual


def grouping(planet,x,z):
    # Districts are spatial, not inferred knowledge taxonomy. 6x4 lots,
    # 24m between centres, 18m street gap at district boundaries.
    u=math.floor((x+72)/162)
    v=math.floor((-z-52)/114)
    district=f"district:{planet}:{u}:{v}"
    city=f"city:{planet}:{u//2}:{v//2}"
    region=f"region:{planet}:{u//8}:{v//8}"
    return dict(regionId=region,cityId=city,districtId=district)


def collision(layout, planet, x, z, ignore=None):
    return any(entry["planetId"]==planet and entry["id"]!=ignore and
               abs(entry["x"]-x)<SPACING and abs(entry["z"]-z)<SPACING for entry in layout)


def layout_with_origins(db,layout,ignore_plot=None):
    """Historical ports reserve their old footprint, never a formal knowledge.

    A plot can explicitly reclaim its own former site, without silently
    moving any unrelated building or duplicating the source.
    """
    if not has(db,"d4_migration_ports"):
        return list(layout)
    reservations=[dict(id=p["plot_id"],planetId=p["from_planet"],x=p["from_x"],z=p["from_z"])
        for p in db.execute(text("SELECT DISTINCT plot_id,from_planet,from_x,from_z FROM d4_migration_ports")).mappings()
        if p["plot_id"]!=ignore_plot]
    return [*layout,*reservations]


def choose_position(layout,planet,body=None):
    # Consider only the established bank side of the spherical local chart.
    # A nearest-district expansion adds neighbours rather than moving incumbents.
    by_cell={}
    for entry in layout:
        if entry["planetId"]==planet:
            by_cell.setdefault((entry["x"]//SPACING,entry["z"]//SPACING),[]).append(entry)
    def free(x,z):
        i,j=x//SPACING,z//SPACING
        return not any(abs(e["x"]-x)<SPACING and abs(e["z"]-z)<SPACING
                       for di in (-1,0,1) for dj in (-1,0,1)
                       for e in by_cell.get((i+di,j+dj),[]))
    for radius in range(60):
        for v in range(radius+1):
            d=radius-v
            for u in ([d,-d] if d else [0]):
                for row in range(4):
                    for col in range(6):
                        x=u*162-60+col*SPACING
                        z=-64-v*114-row*SPACING
                        if -X_LIMIT<=x<=X_LIMIT and -Z_LIMIT<=z<=-40 and free(x,z) and not hydrology_guard.conflicts(body,x,z):
                            return x,z
    raise HTTPException(409,"当前地表布置区已满")


def recipe(uid):
    # The recipe is an explicit persisted version compatible with G0's
    # ordinary archetypes, not a classifier keyed to the knowledge subject.
    raw=sha256(uid.encode()).digest()
    return dict(version=1,artRevision=2,seed=int.from_bytes(raw[:4],"big"),
                archetype=("arcade","terrace","rotunda")[raw[4]%3],
                style=("jade","copper","slate")[raw[5]%3],
                components=dict(window=raw[6]%3,roof=raw[7]%3,equipment=raw[8]%3))


def label(note):
    return next((line.strip().lstrip("#").strip()[:160] for line in note["body"].splitlines()
                 if line.strip().lstrip("#").strip()),"未命名知识")


def _independent_task_rows(db):
    if not has(db,"verification") or not has(db,"cognitive_tasks"):
        return
    for uid, snapshot, verification in db.execute(text("""SELECT t.id,t.snapshot,v.state
        FROM cognitive_tasks t JOIN verification v ON t.id=v.task ORDER BY t.id""")):
        task=json.loads(snapshot); state=json.loads(verification)
        if task.get("e4Project"):
            import e4_projects
            state=e4_projects.eligible_history(db,uid,task,state)
            if state is None:continue
        yield uid,task,state


def add_independent_task(result, context, uid, task, state):
    body_id=task.get("body_id")
    if not body_id:
        return
    criteria=task.get("criteria",[])
    if not criteria:
        return
    qualified=set()
    for item in state.get("history",[]):
        index=item.get("index")
        if (isinstance(index,int) and not isinstance(index,bool) and 0<=index<len(criteria)
                and item.get("passed") is True and item.get("mode")=="独立"
                and item.get("confidence")=="high" and item.get("sufficient") is True
                and item.get("critical_error") is False and item.get("score") in (3,4)):
            qualified.add(index)
    if len(qualified)==len(criteria):
        result.setdefault(resolve(body_id,context["aliases"]),[]).append(uid)


def independent_tasks(db, context):
    # Existing navigation and other domain callers keep their same source.
    result={}
    for uid,task,state in _independent_task_rows(db):
        add_independent_task(result,context,uid,task,state)
    return result


def decorate(entry,context,evidence):
    note_id=resolve(entry["sourceNoteId"],context["aliases"])
    note_ids=list(dict.fromkeys(resolve(n,context["aliases"]) for n in entry["noteRefs"]))
    missing=note_id not in context["notes"]
    task_ids=sorted(set(evidence.get(entry["knowledgeId"],[]))|set(evidence.get(note_id,[])))
    return dict(entry,scale=entry.get("scale",1),noteId=note_id,noteIds=note_ids,sourceMissing=missing,
                evidenceTaskIds=task_ids,status="unlocked" if task_ids else "pending",stage=1 if task_ids else 0)


def formal_edges(context):
    # The existing structure table records explicitly confirmed manual links.
    # Only these recognized relation types with two extant canonical primary
    # sources are navigable. A reference, projection, goal or text never adds
    # an edge. Respect any explicit future status if it is present; absence
    # of a status is only the legacy confirmed-link representation.
    result=[]
    for edge in context["links"]:
        if edge["kind"] not in ("依赖","应用","对比"):
            continue
        if edge.get("valid") is False or any(edge.get(key) not in (None,"confirmed","active","valid","已确认","已核验","有效")
                                             for key in ("status","state")):
            continue
        source,target=(resolve(edge[key],context["aliases"]) for key in ("node","target"))
        if not {source,target} <= context["notes"].keys():
            continue
        a,b=(context["primary"].get(uid) for uid in (source,target))
        if a and b and a["knowledgeId"]!=b["knowledgeId"]:
            result.append(dict(id=edge["id"],node=a["knowledgeId"],target=b["knowledgeId"],
                               kind=edge["kind"],sourceNoteId=source,targetNoteId=target))
    return result


def navigation_relation_scope(context,home):
    """Scope rendered relation edges, not ordinary owner-local note reading."""
    if home is None:return None
    import library_api as library
    from collections import defaultdict
    bodies=context["bodies"];domain=defaultdict(set)
    for row in context["layout"]:
        for uid in row["noteRefs"]:
            canonical=resolve(uid,context["aliases"])
            if canonical in context["notes"]:domain[canonical].update(library.ancestors(row["planetId"],bodies))
    for e in context["rawLinks"]:
        if e["kind"]=="投影":
            canonical=resolve(e["node"],context["aliases"])
            if canonical in context["notes"]:domain[canonical].update(library.ancestors(e["target"],bodies))
    return dict(sky=bodies,records=context["records"],aliases=context["aliases"],domain=domain,
                policy=library.load_policy(home,context["sourceRoot"]))


def visible_navigation_edges(context,scoped):
    rows=formal_edges(context)
    if scoped is None:return rows
    import c3_changes as c3
    return [edge for edge in rows if all(c3.readable_relation_note(scoped,edge[k]) and c3.active_relation_note(scoped,edge[k])
                                         for k in ("sourceNoteId","targetNoteId"))]


def current_stage_overlay(db,context,home,plots):
    # E5 independently verified stage projection; view only, never settle or
    # infer geometry from time/risk. Existing default 0/1 remains when E5 has
    # no approved rule. Historical maximum stays separate.
    if home is None or not has(db,"e5_progress_state"):return plots
    import e5_progress
    current=e5_progress.stage_projection(db,home,context["sourceRoot"])
    for plot in plots:
        record=current.get(plot["knowledgeId"])
        if record is None:continue
        plot.update(stage=record["stage"],historicalStage=record["historicalStage"],stageRuleVersion=record["stageRuleVersion"],
                    stageMissingReason=record["stageMissingReason"],nextStageThreshold=record["nextStageThreshold"],
                    mastery=record["value"],masteryExact=record["exact"],masteryState=record["state"],currentState=record["currentState"],
                    practiceCount=record["practiceCount"])
    return plots

def current_decoration_overlay(db,context,plots):
    # Separate wallet assets: one read-only state lookup, only actual current
    # plots. No allocation, currency, stage or new model is inferred on read.
    if not has(db,"e7_economy_state"):return plots
    import e7_economy
    eligible=[p for p in plots if active_body(p["planetId"],context["bodies"])]
    placed=e7_economy.placements_projection(db,context,[p["id"] for p in eligible])
    for plot in eligible:
        if placed.get(plot["id"]):plot["decorations"]=placed[plot["id"]]
    return plots


def view(db,context,home=None):
    planet=context["planetId"]
    evidence=independent_tasks(db,context)
    visible=[decorate(e,context,evidence) for e in context["layout"] if e["planetId"]==planet]
    current_stage_overlay(db,context,home,visible)
    current_decoration_overlay(db,context,visible)
    known={e["knowledgeId"] for e in visible}
    mapped=[edge for edge in visible_navigation_edges(context,navigation_relation_scope(context,home)) if known & {edge["node"],edge["target"]}]
    unplaced={}
    for edge in context["links"]:
        node=resolve(edge["node"],context["aliases"])
        if edge["kind"]=="投影" and edge["target"]==planet and node in context["notes"] and node not in context["primary"]:
            unplaced[node]=dict(noteId=node,name=label(context["notes"][node]))
    return dict(planetId=planet,revision=context["revision"],plots=visible,links=mapped,unplaced=list(unplaced.values()))



def recent_review_revivals(db,context,plots,planet_ids,scoped):
    """Receipt-authenticated visual events; never new navigation or rewards."""
    if not has(db,"echo_history") or not has(db,"e6_review_attempts"):return []
    import echoes
    import c3_changes as c3
    def readable(uid):
        return scoped is None or c3.readable_relation_note(scoped,uid) and c3.active_relation_note(scoped,uid)
    live_plots=[p for p in plots if not p.get("sourceMissing") and readable(p["noteId"])]
    live={p["knowledgeId"] for p in live_plots};by_note={p["noteId"]:p for p in live_plots}
    projection_map={p["knowledgeId"]:{p["planetId"]} for p in live_plots}
    links=[]
    for e in c3.effective_links(db,context["records"],context["rawLinks"],set(context["aliases"])):
        source,target=(resolve(e[k],context["aliases"]) for k in ("node","target"))
        a=by_note.get(source)
        if e["kind"]=="投影":
            if a and readable(source) and target in planet_ids:projection_map[a["knowledgeId"]].add(target)
            continue
        b=by_note.get(target)
        if a and b and a["knowledgeId"]!=b["knowledgeId"]:
            links.append(dict(id=e["id"],node=a["knowledgeId"],target=b["knowledgeId"]))
    edges={e["id"]:e for e in links}
    results=[];seen=set()
    for raw, in db.execute(text("SELECT evidence FROM echo_history ORDER BY rowid DESC LIMIT 256")):
        try:event=json.loads(raw)
        except (TypeError,ValueError):continue
        rev=event.get("revival");receipt=event.get("evaluationReceipt")
        if (not isinstance(rev,dict) or not isinstance(receipt,dict) or
            event.get("result")!="独立正确" or event.get("consumesCycle") is not True or
            event.get("rewardEligible") is not True or rev.get("eventId")!=receipt.get("id") or
            not isinstance(rev.get("eventId"),str) or rev["eventId"] in seen or
            not echoes.receipt_valid(db,event)):continue
        seen.add(rev["eventId"])
        direct=sorted(set(rev.get("directKnowledgeIds",[]))&live)
        relation=rev.get("relationId")
        if relation:
            if relation not in edges:continue
            direct=[];near=[];projections=[]
        else:
            if not direct:continue
            actual_neighbors={e["target"] if e["node"] in direct else e["node"] for e in links
                              if (e["node"] in direct or e["target"] in direct)}
            near=sorted((set(rev.get("neighborKnowledgeIds",[]))&live&actual_neighbors)-set(direct))
            projections=sorted(set(rev.get("projectionPlanetIds",[]))&set().union(*(projection_map[k] for k in direct)))
        results.append(dict(eventId=rev["eventId"],at=event.get("at"),directKnowledgeIds=direct,
                            projectionPlanetIds=projections,neighborKnowledgeIds=near,relationId=relation))
        if len(results)>=12:break
    return list(reversed(results))


def saved_routes(db,context,bodies,planet_ids,archived_plots,archived_notes,active_references,plot_by_knowledge,owner_by_note,*,compact=False):
    scheduled=set()
    if has(db,"planner"):
        raw=db.scalar(text("SELECT snapshot FROM planner WHERE id=1"))
        for task in json.loads(raw or "{}").get("tasks",[]):
            if not task.get("done"):
                scheduled.update([task.get("goal"),*task.get("shared",[])])
    routes=[]
    if has(db,"long_goals"):
        import e1_goals
        for uid,raw in db.execute(text("SELECT id,snapshot FROM long_goals ORDER BY rowid DESC")):
            managed=e1_goals._get(db,e1_goals.RECORDS,uid,'record')
            if managed and managed['state']!='active':continue
            goal=json.loads(raw)
            if goal.get("paused") is True or goal.get("status") in ("paused","archived","completed","done","暂停","已暂停","归档","已归档","已完成"):
                continue
            stages=goal.get("stages",[])
            if managed:
                real=managed['stageRecords'];ids={s['id']:s.get('nodeId') or s['id'] for s in real}
                stages=[dict(node=ids[s['id']],stageId=s['id'],free=not s.get('nodeId'),title=s['title'],done=s['done'],
                             skipped=ids.get(s['skipped'],s['skipped'])) for s in real]
            steps=[]
            for index,stage in enumerate(stages):
                node_id=stage["node"]
                # Legacy StagePath stores a deliberate prerequisite skip on
                # the following stage, not as completion or a mastery event.
                if stage.get("done") or (index+1<len(stages) and stages[index+1].get("skipped")==node_id):
                    continue
                if stage.get('free'):
                    steps.append(dict(number=index+1,nodeId=node_id,knowledgeId=None,plotId=None,planetId=None,
                        name=stage['title'],done=False,skipped=stage['skipped'],missing=False,stageId=stage.get('stageId')))
                    continue
                canonical=resolve(node_id,context["aliases"])
                # Archived nodes are no longer active study targets. A note
                # also referenced by an active domain stays independently
                # reachable without inventing a second primary plot.
                if (not active_body(node_id,bodies) or node_id in archived_plots or
                        canonical in archived_notes and canonical not in active_references):
                    continue
                plot=plot_by_knowledge.get(node_id) or owner_by_note.get(canonical)
                body=bodies.get(node_id)
                note=context["notes"].get(canonical)
                # A celestial stage may have no formal plot. Do not invent a
                # representative building or select one merely sharing a note.
                name=plot["name"] if plot else body["name"] if body else label(note) if note and not compact else None if note else "阶段节点已失效"
                steps.append(dict(number=index+1,nodeId=node_id,knowledgeId=plot["knowledgeId"] if plot else None,
                    plotId=plot["id"] if plot else None,planetId=plot["planetId"] if plot else node_id if node_id in planet_ids else None,
                    name=name,done=False,skipped=stage.get("skipped",""),missing=plot["sourceMissing"] if plot else body is None and note is None,
                    **({'stageId':stage['stageId']} if stage.get('stageId') else {})))
            if steps:
                routes.append(dict(id=uid,scope=goal["scope"],deadline=goal["deadline"],scheduled=uid in scheduled,steps=steps,
                                   **({"goalRevision":managed["revision"]} if managed else {})))
    return routes


def navigation(db,context,home=None):
    """B4 read-only actual workspace graph and explicit saved goal order.

    No planner creation, goal scheduling, relation inference, node allocation
    or reward calculation. Goal stages are stable IDs, never title matches.
    """
    bodies=context["bodies"]
    planets=[b for b in bodies.values() if is_planet(b,bodies) and active_body(b["id"],bodies)]
    planet_ids={b["id"] for b in planets}
    evidence=independent_tasks(db,context)
    plots=[decorate(row,context,evidence) for row in context["layout"] if row["planetId"] in planet_ids]
    current_stage_overlay(db,context,home,plots)
    current_decoration_overlay(db,context,plots)
    plot_by_knowledge={row["knowledgeId"]:row for row in plots}
    owner_by_note={row["noteId"]:row for row in plots}
    all_owners=primary_index(context["layout"],context["aliases"])
    archived_plots={row["knowledgeId"] for row in context["layout"] if not active_body(row["planetId"],bodies)}
    archived_notes={uid for uid,row in all_owners.items() if row["knowledgeId"] in archived_plots}
    active_references={uid for row in plots for uid in row["noteIds"]}
    active_references.update(resolve(edge["node"],context["aliases"]) for edge in context["links"]
                             if edge["kind"]=="投影" and active_body(edge["target"],bodies))
    reference_map={}
    for row in plots:
        for uid in row["noteIds"]:
            note=context["notes"].get(uid)
            owner=all_owners.get(uid)
            ref=reference_map.setdefault(uid,dict(noteId=uid,name=label(note) if note else "笔记已失效",
                source=note.get("source","") if note else "",missing=note is None,
                ownerKnowledgeId=owner["knowledgeId"] if owner else None,plotIds=[]))
            ref["plotIds"].append(row["id"])
    routes=saved_routes(db,context,bodies,planet_ids,archived_plots,archived_notes,active_references,plot_by_knowledge,owner_by_note)
    scoped=navigation_relation_scope(context,home)
    result=dict(workspaceId=context["workspaceId"],planets=planets,plots=plots,
                links=[edge for edge in visible_navigation_edges(context,scoped) if {edge["node"],edge["target"]}<=plot_by_knowledge.keys()],
                references=list(reference_map.values()),routes=routes,migrationPorts=[],pendingLinks=[])
    result["reviewRevivalEvents"]=recent_review_revivals(db,context,plots,planet_ids,scoped)
    if has(db,"d4_migration_ports"):
        from d4_reclassification import migration_ports
        result["migrationPorts"]=migration_ports(db,context,active_origins=True,read_policy=scoped["policy"] if scoped else None)
    if scoped is not None and has(db,"c3_relation_evidence"):
        import c3_changes as c3
        for edge in c3.pending_links(db,scoped,context["rawLinks"]):
            a,b=(owner_by_note.get(edge[key]) for key in ("node","target"))
            if a and b and a["knowledgeId"]!=b["knowledgeId"]:
                result["pendingLinks"].append(dict(id=edge["id"],node=a["knowledgeId"],target=b["knowledgeId"],kind=edge["kind"],
                    sourceNoteId=edge["node"],targetNoteId=edge["target"],status="pending"))
    # Reflect changes in actual links, routes, references and note versions as
    # well as persistent plot history. This is a read-side receipt only.
    result["revision"]=digest(dict(layoutRevision=context["revision"],view=result,
        noteVersions={key:note["expected_version"] for key,note in context["notes"].items() if key in reference_map}))
    return result

def writable_planet(context, planet):
    if not active_body(planet,context["bodies"]):
        raise HTTPException(409,"行星已归档，恢复后才能编辑地块")


def hydrology_protection(db,root,planet):
    """Read only relevant anonymous coordinates of an active planet.

    This endpoint is scoped to the explicit flight, not called by the default
    workbench or knowledge scans. Existing imported rows plus historical
    before/after positions are retained in the protection set. A move away
    from an old river lot therefore cannot make a river move on reopening.
    """
    raw=db.scalar(text("SELECT data FROM sky WHERE id=1")) if has(db,"sky") else None
    bodies={body["id"]:body for body in json.loads(raw or "[]")}
    body=bodies.get(planet)
    if not is_planet(body,bodies):
        raise HTTPException(404,"行星不存在或不是可布置的行星")
    if not active_body(planet,bodies):
        raise HTTPException(409,"行星已归档，恢复后才能查看自然景观")
    footprints=set()
    if hydrology_guard.family(body):
        queries=[]
        if has(db,TABLE):
            queries.append(f"SELECT json_extract(record,'$.x') AS x,json_extract(record,'$.z') AS z FROM {TABLE} WHERE planet_id=:planet")
        if has(db,HISTORY):
            for col in ("before","after"):
                queries.append(f"SELECT json_extract({col},'$.x') AS x,json_extract({col},'$.z') AS z FROM {HISTORY} WHERE json_extract({col},'$.planetId')=:planet")
        if queries:
            for x,z in db.execute(text(" UNION ".join(queries)),dict(planet=planet)):
                if type(x) is not int or type(z) is not int or not -X_LIMIT<=x<=X_LIMIT or not -Z_LIMIT<=z<=Z_LIMIT:
                    raise HTTPException(409,"历史地块坐标异常，无法安全生成水域")
                if hydrology_guard.conflicts(body,x,z):
                    footprints.add((x,z))
    positions=[dict(x=x,z=z) for x,z in sorted(footprints)]
    workspace=db.scalar(text("SELECT id FROM workspaces"))
    manifest=json.loads((root/"universe.json").read_text("utf8"))
    revision=digest(dict(workspace=workspace,instance=manifest.get("profileInstanceId"),planet=planet,
        atlasVersion=hydrology_guard.VERSION,recipe=body.get("environmentRecipe"),footprints=positions))
    return dict(workspaceId=workspace,planetId=planet,revision=revision,footprints=positions)


def plan_place(db,context,data):
    writable_planet(context,data.planetId)
    source=resolve(data.noteId,context["aliases"])
    refs=list(dict.fromkeys([source,*[resolve(n,context["aliases"]) for n in data.relatedNoteIds]]))
    if any(n not in context["notes"] for n in refs):
        raise HTTPException(404,"笔记不存在或已失效")
    if source in context["primary"]:
        existing=context["primary"][source]
        raise HTTPException(409,dict(message="原笔记已有正式知识地块，添加引用不重复建造",
                                    knowledgeId=existing["knowledgeId"],planetId=existing["planetId"]))
    uid=str(uuid5(NAMESPACE_URL,f"cognisphere:{context['workspaceId']}:formal-knowledge:{source}"))
    if uid in context["notes"] or uid in context["bodyIds"] or any(row["knowledgeId"]==uid for row in context["layout"]):
        raise HTTPException(409,"正式知识身份冲突")
    planet=context["planetId"]
    x,z=choose_position(layout_with_origins(db,context["layout"]),planet,context["bodies"][planet])
    entry=dict(id="plot:"+uid,knowledgeId=uid,sourceNoteId=source,noteRefs=refs,
               planetId=planet,x=x,z=z,scale=1,name=data.name or label(context["notes"][source]),
               recipe=recipe(uid),**grouping(planet,x,z))
    will_link=not any(edge["kind"]=="投影" and edge["node"]==source and edge["target"]==planet for edge in context["links"])
    after=decorate(entry,context,independent_tasks(db,context))
    receipt=dict(operation="place",workspace=context["workspaceId"],revision=context["revision"],after=after,
                 willLink=will_link,versions={uid:context["notes"][uid]["expected_version"] for uid in refs})
    return entry,dict(previewToken=signed(receipt),revision=context["revision"],before=None,after=after,willLink=will_link)


def plan_move(db,context,data):
    writable_planet(context,data.planetId)
    entry=next((row for row in context["layout"] if row["id"]==data.plotId and row["planetId"]==data.planetId),None)
    if not entry:
        raise HTTPException(404,"地块不存在")
    if (entry["x"],entry["z"])==(data.x,data.z):
        raise HTTPException(422,"位置没有变化")
    if collision(layout_with_origins(db,context["layout"],entry["id"]),data.planetId,data.x,data.z,entry["id"]):
        raise HTTPException(409,"新位置与其他地块重叠")
    if hydrology_guard.conflicts(context["bodies"][data.planetId],data.x,data.z):
        raise HTTPException(409,"新位置位于新增河道及安全岸带，请选择其他地块位置")
    next_entry={**entry,"x":data.x,"z":data.z,**grouping(data.planetId,data.x,data.z)}
    evidence=independent_tasks(db,context)
    before,after=decorate(entry,context,evidence),decorate(next_entry,context,evidence)
    receipt=dict(operation="move",workspace=context["workspaceId"],revision=context["revision"],before=before,after=after)
    return next_entry,dict(previewToken=signed(receipt),revision=context["revision"],before=before,after=after)


def plan_appearance(db,context,data):
    writable_planet(context,data.planetId)
    entry=next((row for row in context["layout"] if row["id"]==data.plotId and row["planetId"]==data.planetId),None)
    if not entry:
        raise HTTPException(404,"地块不存在")
    if entry["recipe"]["style"]==data.style and entry.get("scale",1)==data.scale:
        raise HTTPException(422,"外观没有变化")
    # Every lot reserves the same 24m clearance envelope, including the largest
    # supported recipe scale. Imported conflicting placement must not be edited.
    if collision(context["layout"],data.planetId,entry["x"],entry["z"],entry["id"]):
        raise HTTPException(409,"地块存在重叠，需先调整位置")
    next_entry={**entry,"recipe":{**entry["recipe"],"style":data.style},"scale":data.scale}
    evidence=independent_tasks(db,context)
    before,after=decorate(entry,context,evidence),decorate(next_entry,context,evidence)
    receipt=dict(operation="appearance",workspace=context["workspaceId"],revision=context["revision"],before=before,after=after)
    return next_entry,dict(previewToken=signed(receipt),revision=context["revision"],before=before,after=after)



def plan_reference(db,context,data):
    writable_planet(context,data.planetId)
    entry=next((row for row in context["layout"] if row["id"]==data.plotId and row["planetId"]==data.planetId),None)
    if not entry:
        raise HTTPException(404,"地块不存在")
    source=resolve(entry["sourceNoteId"],context["aliases"])
    ref=resolve(data.noteId,context["aliases"])
    if ref==source:
        raise HTTPException(409,"原笔记归属不能作为普通引用移除或重复添加")
    equivalent=[uid for uid in entry["noteRefs"] if resolve(uid,context["aliases"])==ref]
    if data.action=="attach":
        if ref not in context["notes"]:
            raise HTTPException(404,"引用笔记不存在或已失效")
        if equivalent:
            raise HTTPException(409,"该笔记已被此地块引用")
        if len(entry["noteRefs"])>=33:
            raise HTTPException(422,"该地块引用数量已达上限")
        refs=[*entry["noteRefs"],ref]
    else:
        if not equivalent:
            raise HTTPException(404,"该地块不存在此笔记引用")
        refs=[uid for uid in entry["noteRefs"] if uid not in equivalent]
    next_entry={**entry,"noteRefs":refs}
    evidence=independent_tasks(db,context)
    before,after=decorate(entry,context,evidence),decorate(next_entry,context,evidence)
    receipt=dict(operation="reference",action=data.action,workspace=context["workspaceId"],
        revision=context["revision"],before=before,after=after,reference=ref,
        referenceVersion=context["notes"].get(ref,{}).get("expected_version"))
    return next_entry,dict(previewToken=signed(receipt),revision=context["revision"],before=before,after=after)

def router(active_workspace,database,authorize,structure,record_link,home=None):
    api=APIRouter(prefix="/api/v2/surface")
    @api.get("")
    def read(path:str,planetId:str):
        with notes.lock:
            root=active_workspace(path)
            with database(root).begin() as db:
                return view(db,load_context(db,root,planetId),home=home)

    @api.get("/navigation")
    def read_navigation(path:str):
        with notes.lock:
            root=active_workspace(path)
            with database(root).begin() as db:
                return navigation(db,load_context(db,root),home)

    # POST provides the existing same-origin + X-Session authentication in
    # real browsers; the operation itself is strictly read-only.
    @api.post("/hydrology-protection",dependencies=[Depends(authorize)])
    def read_hydrology_protection(data:HydrologyRead):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:
                return hydrology_protection(db,root,data.planetId)

    @api.post("/place-preview",dependencies=[Depends(authorize)])
    def place_preview(data:Place):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:
                return plan_place(db,load_context(db,root,data.planetId),data)[1]

    @api.post("/place",dependencies=[Depends(authorize)])
    def place(data:PlaceConfirm):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE")
                context=load_context(db,root,data.planetId)
                entry,preview=plan_place(db,context,data)
                if not hmac.compare_digest(data.previewToken,preview["previewToken"]):
                    raise HTTPException(409,"预览已失效，请重新确认")
                if preview["willLink"]:
                    before=structure(db)
                    db.execute(text("INSERT INTO knowledge_links VALUES (:id,:node,:target,'投影')"),
                               dict(id=str(uuid4()),node=entry["sourceNoteId"],target=data.planetId))
                    record_link(db,before,"正式知识归属 · "+entry["name"],before["aliases"])
                persist(db,entry)
                return view(db,load_context(db,root,data.planetId),home=home)

    @api.post("/move-preview",dependencies=[Depends(authorize)])
    def move_preview(data:Move):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:
                return plan_move(db,load_context(db,root,data.planetId),data)[1]

    @api.post("/move",dependencies=[Depends(authorize)])
    def move(data:MoveConfirm):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE")
                context=load_context(db,root,data.planetId)
                entry,preview=plan_move(db,context,data)
                if not hmac.compare_digest(data.previewToken,preview["previewToken"]):
                    raise HTTPException(409,"预览已失效，请重新确认")
                previous=next(row for row in context["layout"] if row["id"]==entry["id"])
                persist(db,entry,previous=previous)
                return view(db,load_context(db,root,data.planetId),home=home)

    @api.post("/appearance-preview",dependencies=[Depends(authorize)])
    def appearance_preview(data:Appearance):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:
                return plan_appearance(db,load_context(db,root,data.planetId),data)[1]

    @api.post("/appearance",dependencies=[Depends(authorize)])
    def appearance(data:AppearanceConfirm):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE")
                context=load_context(db,root,data.planetId)
                entry,preview=plan_appearance(db,context,data)
                if not hmac.compare_digest(data.previewToken,preview["previewToken"]):
                    raise HTTPException(409,"预览已失效，请重新确认")
                previous=next(row for row in context["layout"] if row["id"]==entry["id"])
                persist(db,entry,previous=previous,operation="appearance")
                return view(db,load_context(db,root,data.planetId),home=home)
    @api.post("/reference-preview",dependencies=[Depends(authorize)])
    def reference_preview(data:Reference):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:
                return plan_reference(db,load_context(db,root,data.planetId),data)[1]

    @api.post("/reference",dependencies=[Depends(authorize)])
    def reference(data:ReferenceConfirm):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE")
                context=load_context(db,root,data.planetId)
                entry,preview=plan_reference(db,context,data)
                if not hmac.compare_digest(data.previewToken,preview["previewToken"]):
                    raise HTTPException(409,"引用预览已失效，请重新确认")
                previous=next(row for row in context["layout"] if row["id"]==entry["id"])
                persist(db,entry,previous=previous,operation="reference-"+data.action)
                return view(db,load_context(db,root,data.planetId),home=home)
    return api

