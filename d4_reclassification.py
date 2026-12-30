"""D4 explicit reclassification and historical navigation.

Merging/splitting a classification group never combines note identities,
proficiency or rewards. Every formal move and environment/appearance restore
uses a fresh impact preview and the same atomic receipt boundary as D1/C3.
"""
from datetime import datetime, timezone
from hmac import compare_digest
import json
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, uuid4, uuid5

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

import c3_changes as c3
import d1_lifecycle as lifecycle
import f1_lifecycle_impact as f1
import library_api as library
import notes
import planet_environment as env
import surface_layout as surface

COMMITS="d4_reclassification_commits"
PORTS="d4_migration_ports"
ENV_HISTORY="d4_environment_history"
CANCELLED=set()
ID=Annotated[str,Field(min_length=1,max_length=180)]
Token=Annotated[str,Field(pattern=r"^[a-f0-9]{64}$")]


class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True,str_strip_whitespace=True)


class Move(Strict):
    plotId:ID
    targetPlanetId:ID
    targetX:int|None=Field(default=None,ge=-surface.X_LIMIT,le=surface.X_LIMIT)
    targetZ:int|None=Field(default=None,ge=-surface.Z_LIMIT,le=-40)


class NewPlanet(Strict):
    galaxyId:ID
    name:str=Field(min_length=1,max_length=80)
    visualType:env.VisualType


class Request(Strict):
    path:str
    mode:Literal["move","split","merge"]
    reason:str=Field(min_length=1,max_length=500)
    requestKey:ID
    moves:list[Move]=Field(min_length=1,max_length=500)
    newPlanet:NewPlanet|None=None


class Confirm(Request):
    previewToken:Token


class History(Strict):
    path:str
    planetId:ID|None=None


class Cancel(Strict):
    path:str
    requestKey:ID
    previewToken:Token


class Environment(Strict):
    path:str
    planetId:ID
    reason:str=Field(min_length=1,max_length=500)
    requestKey:ID
    targetVisualType:env.VisualType|None=None
    restoreChangeId:ID|None=None
    seed:int|None=Field(default=None,ge=0,le=4294967295)


class EnvironmentConfirm(Environment):
    previewToken:Token


class Appearance(Strict):
    path:str
    plotId:ID
    historySeq:int=Field(ge=1)
    version:Literal["before","after"]="before"
    reason:str=Field(min_length=1,max_length=500)
    requestKey:ID


class AppearanceConfirm(Appearance):
    previewToken:Token


def _at():
    return datetime.now(timezone.utc).isoformat()


def _request(data,cls):
    return data.model_dump(include=set(cls.model_fields))


def _signature(data,cls,operation):
    return surface.digest([operation,_request(data,cls)])


def _head(db,table=COMMITS):
    return db.scalar(text(f"SELECT COALESCE(MAX(rowid),0) FROM {table}")) if surface.has(db,table) else 0


def _schemas(db):
    db.execute(text(f"""CREATE TABLE IF NOT EXISTS {COMMITS}(
        change_id TEXT PRIMARY KEY,instance TEXT NOT NULL,request_key TEXT NOT NULL,
        operation TEXT NOT NULL,signature TEXT NOT NULL,receipt TEXT NOT NULL,
        UNIQUE(instance,request_key))"""))
    db.execute(text(f"""CREATE TABLE IF NOT EXISTS {PORTS}(
        id TEXT PRIMARY KEY,change_id TEXT NOT NULL,at TEXT NOT NULL,reason TEXT NOT NULL,
        plot_id TEXT NOT NULL,knowledge_id TEXT NOT NULL,note_id TEXT NOT NULL,
        from_planet TEXT NOT NULL,from_x INTEGER NOT NULL,from_z INTEGER NOT NULL,
        to_planet TEXT NOT NULL,to_x INTEGER NOT NULL,to_z INTEGER NOT NULL)"""))
    db.execute(text(f"CREATE INDEX IF NOT EXISTS d4_ports_source ON {PORTS}(from_planet,plot_id)"))
    db.execute(text(f"""CREATE TABLE IF NOT EXISTS {ENV_HISTORY}(
        change_id TEXT PRIMARY KEY,planet_id TEXT NOT NULL,at TEXT NOT NULL,
        record TEXT NOT NULL)"""))


def _replay(changes,root,db,data,cls,operation):
    if not surface.has(db,COMMITS):return None
    row=db.execute(text(f"SELECT operation,signature,receipt FROM {COMMITS} WHERE instance=:i AND request_key=:r"),
        dict(i=changes.identity(root),r=data.requestKey)).mappings().first()
    if not row:return None
    if row["operation"]!=operation or not compare_digest(row["signature"],_signature(data,cls,operation)):
        raise HTTPException(409,"重复确认键对应不同方案")
    return json.loads(row["receipt"])


def _record(changes,root,db,data,cls,operation,result):
    _schemas(db)
    db.execute(text(f"INSERT INTO {COMMITS} VALUES (:id,:i,:r,:op,:sig,:receipt)"),
        dict(id=result["changeId"],i=changes.identity(root),r=data.requestKey,op=operation,
             sig=_signature(data,cls,operation),receipt=json.dumps(result,ensure_ascii=False)))


def _sign(changes,root,db,data,cls,operation,revisions,report,extra):
    return surface.signed([changes.identity(root),_signature(data,cls,operation),revisions,_head(db),
        report,extra])


def _check(changes,root,data,actual):
    if (changes.identity(root),data.previewToken) in CANCELLED:
        raise HTTPException(409,"当前预览已取消，请重新提出方案")
    if not compare_digest(data.previewToken,actual["previewToken"]):
        raise HTTPException(409,"预览已变化，请重新检查影响")
    if actual["blocking"]:
        raise HTTPException(409,dict(blocking=actual["blocking"]))


def _new_body(changes,ctx,policy,root,data,blocking):
    n=data.newPlanet
    if not n:return None
    sky=ctx["sky"]
    galaxy=sky.get(n.galaxyId)
    if not galaxy or galaxy["kind"]!="星系" or not surface.active_body(n.galaxyId,sky):
        blocking.append("新行星必须在现有未归档星系内");return None
    if not c3.permitted(policy,ctx,[n.galaxyId]) or not f1.Scope(ctx["db"],ctx).body_readable(n.galaxyId):
        blocking.append("新行星目标星系禁止结构调整");return None
    identity=str(uuid5(NAMESPACE_URL,"cognisphere:d4:"+changes.identity(root)+":"+data.requestKey+":new-planet"))
    if identity in sky or identity in ctx["records"] or identity in lifecycle.retired_ids(ctx["db"]):
        blocking.append("新行星身份冲突");return None
    siblings=[x for x in sky.values() if x.get("parent")==n.galaxyId]
    if any(c3.normalize(x["name"])==c3.normalize(n.name) for x in siblings):
        blocking.append("同星系已有同名对象，请明确复用或改名");return None
    choices=sorted(((x,z) for x in range(10,100,15) for z in range(10,100,15)),
        key=lambda p:((p[0]-50)**2+(p[1]-50)**2,p))
    pos=next((p for p in choices if all((p[0]-v["x"])**2+(p[1]-v["y"])**2>=14**2 for v in siblings)),None)
    if not pos:
        blocking.append("星系内圈无经确认的空位，先明确调整布局");return None
    return changes.Body.model_validate(dict(id=identity,name=n.name,parent=n.galaxyId,kind="天体",celestial="行星",
        x=pos[0],y=pos[1],color="#88ccff",visualType=n.visualType,environmentRecipe=env.recipe(identity,n.visualType))).model_dump(exclude_none=True)


def _impact(db,ctx,links,proofs,affected,entities):
    # Source content, answers, credentials and task bodies stay server-side.
    refs=[dict(id=e["id"],noteId=surface.resolve(e["node"],ctx["aliases"]),planetId=e["target"])
        for e in links if e["kind"]=="投影" and surface.resolve(e["node"],ctx["aliases"]) in affected]
    relations=[dict(id=e["id"],node=e["node"],target=e["target"],kind=e["kind"])
        for e in links if e["kind"]!="投影" and {surface.resolve(e["node"],ctx["aliases"]),surface.resolve(e["target"],ctx["aliases"])} & (affected|entities)]
    plans=[(uid,v) for uid,v in lifecycle.snapshot_rows(db,"long_goals") if
           any(surface.resolve(s["node"],ctx["aliases"]) in entities for s in v.get("stages",[]))]
    tasks=[(uid,v) for uid,v in lifecycle.snapshot_rows(db,"cognitive_tasks") if
           surface.resolve(v.get("body_id",""),ctx["aliases"]) in entities]
    verified=set(db.scalars(text("SELECT task FROM verification"))) if surface.has(db,"verification") else set()
    import e1_goals
    e1_plans,e1_stamp=e1_goals.affected_goal_impact(db,ctx,entities,tasks)
    plan_impact={uid:dict(id=uid,affectedStages=[i+1 for i,s in enumerate(v.get("stages",[])) if surface.resolve(s["node"],ctx["aliases"]) in entities]) for uid,v in plans}
    plan_impact.update({plan["id"]:plan for plan in e1_plans})
    impact=dict(notes=[dict(noteId=n,version=ctx["records"][n][1]["expected_version"] if n in ctx["records"] else None,
                  missing=n not in ctx["records"],references=ctx["refs"].get(n,[])) for n in sorted(affected)],
        references=refs,relationships=relations,
        plans=[plan_impact[uid] for uid in sorted(plan_impact)],
        projects=[dict(id=uid,entityId=v.get("body_id"),source=v.get("source"),difficulty=v.get("difficulty")) for uid,v in tasks],
        evidence=[dict(taskId=uid,entityId=v.get("body_id"),hasVerification=uid in verified) for uid,v in tasks],
        relationshipEvidence=[dict(relationId=r["id"],sources=sorted({p["noteId"] for p in proofs[r["id"]]["proofs"].values()}))
                              for r in relations if r["id"] in proofs])
    return impact,[plans,tasks,sorted(verified & {i for i,_ in tasks}),e1_stamp]


def _read_boundary(ctx,sky,layout,links,affected):
    # Compare real note memberships after relocation, retaining all existing
    # projections. Never make an old restricted source more readable/sendable.
    aliases=ctx["aliases"]
    for uid in affected:
        before=library.policy_for(ctx["policy"],[x for x in ctx["domain"].get(uid,[]) if ctx["sky"][x]["kind"]=="星系"])
        memberships={e["target"] for e in links if e["kind"]=="投影" and surface.resolve(e["node"],aliases)==uid}
        memberships.update(row["planetId"] for row in layout if uid in {surface.resolve(n,aliases) for n in row["noteRefs"]})
        after=library.policy_for(ctx["policy"],{a for m in memberships for a in library.ancestors(m,sky) if sky[a]["kind"]=="星系"})
        if any(after[k] and not before[k] for k in before):return False
    return True


def plan(changes,root,db,data):
    ctx,policy,link_rows,proofs,revisions=changes.state(root,db)
    sky=dict(ctx["sky"]);aliases=ctx["aliases"];links=list(link_rows.values())
    layout=surface.rows(db);by_id={p["id"]:p for p in layout}
    blocking=[];new=_new_body(changes,ctx,policy,root,data,blocking)
    if new:sky[new["id"]]=new
    scoped={**ctx,"sky":sky}
    visibility=f1.Scope(db,scoped)
    moves=data.moves
    if len({m.plotId for m in moves})!=len(moves):blocking.append("同一个知识地块只能选择一次")
    if bool(data.newPlanet)!=any(m.targetPlanetId=="new" for m in moves):
        blocking.append("新行星选项与移动目标不一致")
    selected={m.plotId for m in moves};from_rows=[by_id[m.plotId] for m in moves if m.plotId in by_id]
    if len(from_rows)!=len(moves):blocking.append("部分知识地块已不存在，请重新选择")
    if data.mode=="split" and len({p["planetId"] for p in from_rows})!=1:
        blocking.append("拆分选择必须来自一个现有归属")
    if data.mode=="merge" and len({m.targetPlanetId for m in moves})!=1:
        blocking.append("合并分类须选择同一主归属目标")
    # All selected origins are temporary reserved footprints in the preview
    # as well; one moving group cannot overwrite another's historical harbor.
    occupied=[p for p in layout if p["id"] not in selected]
    occupied.extend(dict(id=p["id"],planetId=p["planetId"],x=p["x"],z=p["z"]) for p in from_rows)
    impacted=set();entities=set();pairs=[];migrations=[];adds=[]
    linkset={(surface.resolve(e["node"],aliases),e["target"]) for e in links if e["kind"]=="投影"}
    for m in sorted(moves,key=lambda v:v.plotId):
        plot=by_id.get(m.plotId)
        if not plot:continue
        source=plot["planetId"];target=new["id"] if m.targetPlanetId=="new" and new else m.targetPlanetId
        nid=surface.resolve(plot["sourceNoteId"],aliases)
        members={surface.resolve(n,aliases) for n in plot["noteRefs"]}
        impacted.update(members);entities.update(members|{plot["knowledgeId"],source,target})
        if source==target:
            blocking.append("同天体改址使用普通地块位置调整");continue
        if not surface.is_planet(sky.get(source),sky) or not surface.is_planet(sky.get(target),sky) or not surface.active_body(source,sky) or not surface.active_body(target,sky):
            blocking.append("旧或新归属已失效或归档");continue
        if (nid not in ctx["records"] or not c3.permitted(policy,scoped,[source,target,*members])
                or not visibility.body_readable(source) or not visibility.body_readable(target)
                or not visibility.readable(plot["id"])):
            blocking.append("原文缺失或来源/目标/共享引用权限禁止迁移");continue
        if (m.targetX is None)!=(m.targetZ is None):
            blocking.append("显式坐标必须同时给出X与Z");continue
        # Actual confirmed history ports reserve space; this plot can reclaim
        # its own port, never another building or an unrelated former address.
        active_occupied=[p for p in occupied if p["id"]!=plot["id"]]
        active_occupied=surface.layout_with_origins(db,active_occupied,plot["id"])
        x,z=plot["x"],plot["z"]
        if m.targetX is not None:x,z=m.targetX,m.targetZ
        bad=surface.collision(active_occupied,target,x,z) or surface.hydrology_guard.conflicts(sky[target],x,z)
        if bad and m.targetX is not None:
            blocking.append("选定的新位置与已有地块、原址港口或河廊安全区冲突");continue
        if bad:
            try:x,z=surface.choose_position(active_occupied,target,sky[target])
            except HTTPException:blocking.append("目标行星无安全分配位置");continue
        after=dict(plot,planetId=target,x=x,z=z,**surface.grouping(target,x,z))
        occupied.append(after);pairs.append((plot,after,nid))
        migrations.append(dict(knowledgeId=plot["knowledgeId"],plotId=plot["id"],noteId=nid,name=plot["name"],
            fromPlanetId=source,toPlanetId=target,oldPosition=dict(x=plot["x"],z=plot["z"]),position=dict(x=x,z=z),
            positionChanged=(x,z)!=(plot["x"],plot["z"]),sourceVersion=ctx["records"][nid][1]["expected_version"]))
        if (nid,target) not in linkset:
            linkset.add((nid,target))
            edge=dict(id=str(uuid5(NAMESPACE_URL,"cognisphere:d4:projection:"+changes.identity(root)+":"+data.requestKey+":"+nid+":"+target)),
                node=nid,target=target,kind="投影")
            adds.append(edge)
    final=[next((a for p,a,_ in pairs if p["id"]==r["id"]),r) for r in layout]
    if not _read_boundary(ctx,sky,final,[*links,*adds],impacted):
        blocking.append("重新归类会放宽既有原文读取或外发权限，请先明确调整授权")
    learning_scope=f1.Scope(db,scoped,entities={p["knowledgeId"] for p in from_rows},
        note_ids=impacted,plot_ids=selected)
    impact,extra=_impact(db,ctx,links,proofs,impacted,entities|learning_scope.entities)
    all_tasks=dict(lifecycle.snapshot_rows(db,"cognitive_tasks"))
    learning,learning_stamp=f1.collect(db,learning_scope,all_tasks,{r["id"] for r in impact["relationships"]},
        operation="move",migrations=migrations,goal_ids={p["id"] for p in impact["plans"]})
    legacy_restricted=f1.redact_legacy(db,learning_scope,impact,all_tasks,impact["relationships"])
    learning["restrictedCounts"].update(legacy_restricted)
    impact["learningImpact"]=learning
    if learning["unknown"]:
        blocking.append("实际项目、核验或成长依赖有未知记录：先检查再明确迁移")
    report=dict(mode=data.mode,blocking=list(dict.fromkeys(blocking)),migrations=migrations,impact=impact,newPlanet=new,
                preservesHistory=True,addsSharedReferences=[dict(noteId=e["node"],planetId=e["target"]) for e in adds])
    report["impactRevision"]=surface.signed([changes.identity(root),data.requestKey,revisions,_head(db),extra,
        learning_stamp,impact])
    report["previewToken"]=_sign(changes,root,db,data,Request,"move",revisions,report,[pairs,extra,learning_stamp])
    return report,pairs,adds,new


def migration_ports(db,context,planet=None,active_origins=False,read_policy=None,restricted_counter=None):
    if not surface.has(db,PORTS):return []
    bodies=context["bodies"];layout={p["id"]:p for p in context["layout"]}
    result=[]
    # The historic port is a separate navigation affordance, not permission
    # to redisplay a former source/target or a private classification reason.
    # Resolve the current read policy against all real source memberships,
    # both end bodies and intermediate saved destination. An inaccessible
    # record can be counted anonymously by the history screen, but cannot
    # be resolved by its old ID. Internal space reservation/recipe checks do
    # not pass a policy: removing visibility must not delete physical history.
    memberships={}
    if read_policy is not None:
        for row in context["layout"]:
            for nid in set([row["sourceNoteId"],*row["noteRefs"]]):
                memberships.setdefault(surface.resolve(nid,context["aliases"]),set()).add(row["planetId"])
        for e in context.get("rawLinks",context["links"]):
            if e["kind"]=="投影":memberships.setdefault(surface.resolve(e["node"],context["aliases"]),set()).add(e["target"])
    def readable(planet_ids):
        # Treat a disappeared historical body as unassigned (default policy)
        # rather than infer its former domain from a display name.
        for bid in planet_ids or {None}:
            domains=[a for a in library.ancestors(bid,bodies) if bodies[a]["kind"]=="星系"]
            if not library.policy_for(read_policy,domains)["read"]:return False
        return True
    for row in db.execute(text(f"SELECT * FROM {PORTS} ORDER BY rowid")).mappings():
        old=row["from_planet"]
        if planet is not None and old!=planet:continue
        gone=old not in bodies
        archived=not gone and not surface.active_body(old,bodies)
        if active_origins and (gone or archived):continue
        current=layout.get(row["plot_id"])
        note_id=surface.resolve(row["note_id"],context["aliases"])
        if read_policy is not None:
            targets={old,row["to_planet"]}
            if current:targets.add(current["planetId"])
            if not readable(targets) or not readable(memberships.get(note_id,set())):
                if restricted_counter is not None:restricted_counter[0]+=1
                continue
        if current is None or current["planetId"] not in bodies:status="target-missing"
        elif note_id not in context["notes"]:status="source-missing"
        elif not surface.active_body(current["planetId"],bodies):status="target-archived"
        elif current["planetId"]==old and (current["x"],current["z"])==(row["from_x"],row["from_z"]):status="at-current"
        else:status="available"
        result.append(dict(id=row["id"],changeId=row["change_id"],at=row["at"],reason=row["reason"],
            plotId=row["plot_id"],knowledgeId=row["knowledge_id"],noteId=note_id,fromPlanetId=old,
            **{"from":dict(x=row["from_x"],z=row["from_z"])},
            toPlanetId=row["to_planet"],to=dict(x=row["to_x"],z=row["to_z"]),
            current=dict(planetId=current["planetId"],x=current["x"],z=current["z"]) if current else None,
            sourceGone=gone,sourceArchived=archived,status=status))
    return result


def _environment_history(db,planet=None):
    if not surface.has(db,ENV_HISTORY):return []
    return [json.loads(raw) for bid,raw in db.execute(text(f"SELECT planet_id,record FROM {ENV_HISTORY} ORDER BY rowid DESC"))
            if planet is None or bid==planet]


def _appearance_history(db,planet=None):
    if not surface.has(db,surface.HISTORY):return []
    result=[]
    for seq,at,before,after in db.execute(text(f"SELECT seq,at,before,after FROM {surface.HISTORY} WHERE operation IN ('appearance','appearance-restore') ORDER BY seq DESC")):
        a,b=json.loads(before),json.loads(after)
        if a and (planet is None or b["planetId"]==planet):
            result.append(dict(historySeq=seq,at=at,plotId=b["id"],knowledgeId=b["knowledgeId"],planetId=b["planetId"],
                before=dict(style=a["recipe"]["style"],scale=a.get("scale",1)),after=dict(style=b["recipe"]["style"],scale=b.get("scale",1))))
    return result


def _known_safe(plot,recipe):
    # The shared D1 three-family first-city terrace is measured. Do not
    # pretend arbitrary native coastline or the remaining families are safe.
    if not recipe or recipe["visualType"] not in ("temperate-coast","rocky-highland","wetland-archipelago"):return False
    x,z=plot["x"],plot["z"]
    # Full 24m footprint fits the measured stable inner district.
    return -60<=x<=60 and -136<=z<=-64


def environment_plan(changes,root,db,data):
    ctx,policy,links,proofs,revisions=changes.state(root,db)
    body=ctx["sky"].get(data.planetId)
    if not surface.is_planet(body,ctx["sky"]) or not surface.active_body(data.planetId,ctx["sky"]):
        raise HTTPException(404,"目标行星不存在或已归档")
    if not c3.permitted(policy,ctx,[data.planetId]):raise HTTPException(403,"当前归属禁止调整配方")
    if bool(data.targetVisualType)==bool(data.restoreChangeId) or data.restoreChangeId and data.seed is not None:
        raise HTTPException(422,"请选择一种新配方或精确历史恢复")
    before=dict(visualType=body.get("visualType"),recipe=body.get("environmentRecipe"))
    history=_environment_history(db,data.planetId)
    saved_positions={};saved_ports={}
    if data.restoreChangeId:
        original=next((h for h in history if h["changeId"]==data.restoreChangeId),None)
        if not original:raise HTTPException(404,"历史配方不存在或不属于当前行星")
        after=original["before"]
        saved_positions={p["plotId"]:(p["x"],p["z"]) for p in original["positions"]}
        saved_ports={p["portId"]:(p["x"],p["z"]) for p in original.get("portPositions",[])}
    else:
        recipe=env.recipe(data.planetId,data.targetVisualType)
        if data.seed is not None:recipe["seed"]=data.seed
        after=dict(visualType=data.targetVisualType,recipe=recipe)
    if before==after:raise HTTPException(422,"配方没有变化")
    selected=[p for p in surface.rows(db) if p["planetId"]==data.planetId]
    conflicts=[]
    for p in selected:
        # Returning to the exact prior recipe with the same original lot
        # is safe. New lots must pass the conservative approved inner cell.
        if data.restoreChangeId and saved_positions.get(p["id"])==(p["x"],p["z"]):continue
        if not _known_safe(p,after["recipe"]):
            conflicts.append(dict(plotId=p["id"],knowledgeId=p["knowledgeId"],x=p["x"],z=p["z"],reason="既有外圈或未实测类型地块无法证明新地貌安全"))
    positions=[dict(plotId=p["id"],x=p["x"],z=p["z"]) for p in selected]
    # Old historical ports also require a safe old address on the new planet.
    port_positions=[]
    for p in migration_ports(db,dict(bodies=ctx["sky"],layout=surface.rows(db),aliases=ctx["aliases"],notes=ctx["records"]),data.planetId):
        f=p["from"]
        port_positions.append(dict(portId=p["id"],x=f["x"],z=f["z"]))
        returning_exact=bool(data.restoreChangeId and saved_ports.get(p["id"])==(f["x"],f["z"]))
        if p["status"]!="at-current" and not returning_exact and not _known_safe(f,after["recipe"]):
            conflicts.append(dict(portId=p["id"],plotId=p["plotId"],x=f["x"],z=f["z"],reason="原址历史港口在未证安全地貌"))
    report=dict(planetId=data.planetId,before=before,after=after,positions=positions,historyRevision=len(history)+1,
        portPositions=port_positions,restoreChangeId=data.restoreChangeId,conflicts=conflicts,blocking=["既有知识或原址港口需要先明确安全安排"] if conflicts else [],
        preservesCoordinates=True,reason=data.reason)
    report["previewToken"]=_sign(changes,root,db,data,Environment,"environment",revisions,report,positions)
    return report


def appearance_plan(changes,root,db,data):
    ctx,policy,links,proofs,revisions=changes.state(root,db)
    row=next((r for r in surface.rows(db) if r["id"]==data.plotId),None)
    if not row or not surface.active_body(row["planetId"],ctx["sky"]):raise HTTPException(404,"地块不存在或已归档")
    if not c3.permitted(policy,ctx,[row["planetId"],*row["noteRefs"]]):raise HTTPException(403,"当前归属禁止修改建筑外观")
    old=next((r for r in _appearance_history(db) if r["historySeq"]==data.historySeq and r["plotId"]==data.plotId),None)
    if not old:raise HTTPException(404,"找不到当前地块的外观历史")
    before=dict(style=row["recipe"]["style"],scale=row.get("scale",1));after=old[data.version]
    if before==after:raise HTTPException(422,"外观没有变化")
    if after["style"] not in ("jade","copper","slate") or not 0.8<=after["scale"]<=1.2:raise HTTPException(409,"历史外观不在安全有限范围")
    if surface.collision(surface.layout_with_origins(db,surface.rows(db),row["id"]),row["planetId"],row["x"],row["z"],row["id"]):
        raise HTTPException(409,"原地块存在位置冲突，须先明确调整")
    p=dict(row,recipe={**row["recipe"],"style":after["style"]},scale=after["scale"])
    report=dict(plotId=row["id"],planetId=row["planetId"],historySeq=data.historySeq,before=before,after=after,
        position=dict(x=row["x"],z=row["z"]),blocking=[],preservesCoordinates=True)
    report["previewToken"]=_sign(changes,root,db,data,Appearance,"appearance",revisions,report,[row,p])
    return report,row,p


def router(changes,authorize):
    api=APIRouter(prefix="/api/v2/reclassification",dependencies=[Depends(authorize)])

    @api.post("/preview")
    def preview(data:Request):
        with notes.lock,library.LOCK,c3.LOCK:
            root=changes.active(data.path)
            with changes.database(root).begin() as db:
                db.exec_driver_sql("BEGIN")
                return plan(changes,root,db,data)[0]

    @api.post("/cancel")
    def cancel(data:Cancel):
        with notes.lock,library.LOCK,c3.LOCK:
            root=changes.active(data.path)
            CANCELLED.add((changes.identity(root),data.previewToken))
            return dict(cancelled=True,requestKey=data.requestKey)

    @api.post("/confirm")
    def confirm(data:Confirm):
        with notes.lock,library.LOCK,c3.LOCK:
            root=changes.active(data.path)
            with changes.database(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE")
                replay=_replay(changes,root,db,data,Request,"move")
                if replay:return replay
                report,pairs,adds,new=plan(changes,root,db,data)
                _check(changes,root,data,report)
                _schemas(db)
                change=str(uuid4());at=_at();before=changes.structure(db)
                for previous,after,nid in pairs:
                    surface.persist(db,after,previous,operation="d4-reclassification",rehome=True)
                    db.execute(text(f"""INSERT INTO {PORTS} VALUES
                        (:id,:change,:at,:reason,:plot,:knowledge,:note,:old,:x,:z,:new,:nx,:nz)"""),
                       dict(id=str(uuid5(NAMESPACE_URL,"cognisphere:d4:port:"+change+":"+previous["id"])),
                            change=change,at=at,reason=data.reason,plot=previous["id"],knowledge=previous["knowledgeId"],note=nid,
                            old=previous["planetId"],x=previous["x"],z=previous["z"],new=after["planetId"],nx=after["x"],nz=after["z"]))
                for e in adds:db.execute(text("INSERT INTO knowledge_links VALUES (:id,:node,:target,:kind)"),e)
                bodies=list(library.bodies(db).values())
                if new:bodies=changes.persist(db,[changes.Body.model_validate(b) for b in [*bodies,new]])
                # Legacy broad undo cannot alter these durable identities.
                changes.record(db,before,"C3 · 已确认知识重新归类",before["aliases"])
                result=dict(changeId=change,mode=data.mode,bodies=bodies,migrations=report["migrations"],impactRevision=report["impactRevision"])
                _record(changes,root,db,data,Request,"move",result)
                changes.active(data.path)
                return result

    @api.post("/history")
    def history(data:History):
        with notes.lock,library.LOCK,c3.LOCK:
            root=changes.active(data.path)
            with changes.database(root).begin() as db:
                context=surface.load_context(db,root)
                hidden=[0]
                ports=migration_ports(db,context,data.planetId,read_policy=library.load_policy(changes.home,root),restricted_counter=hidden)
                return dict(ports=ports,restrictedPortCount=hidden[0],environmentHistory=_environment_history(db,data.planetId),
                            appearanceHistory=_appearance_history(db,data.planetId))

    @api.post("/environment/preview")
    def env_pre(data:Environment):
        with notes.lock,library.LOCK,c3.LOCK:
            root=changes.active(data.path)
            with changes.database(root).begin() as db:
                db.exec_driver_sql("BEGIN")
                return environment_plan(changes,root,db,data)

    @api.post("/environment/confirm")
    def env_confirm(data:EnvironmentConfirm):
        with notes.lock,library.LOCK,c3.LOCK:
            root=changes.active(data.path)
            with changes.database(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE")
                replay=_replay(changes,root,db,data,Environment,"environment")
                if replay:return replay
                report=environment_plan(changes,root,db,data);_check(changes,root,data,report)
                _schemas(db)
                sky=library.bodies(db);body=sky[data.planetId];after=report["after"]
                for field,value in (("visualType",after["visualType"]),("environmentRecipe",after["recipe"])):
                    if value is None:body.pop(field,None)
                    else:body[field]=value
                bodies=changes.persist(db,[changes.Body.model_validate(b) for b in sky.values()],
                    environment_change=dict(planetId=data.planetId,recipe=after["recipe"],visualType=after["visualType"]))
                change=str(uuid4());record={**{k:v for k,v in report.items() if k!="previewToken"}, "changeId":change,"at":_at()}
                db.execute(text(f"INSERT INTO {ENV_HISTORY} VALUES (:id,:p,:at,:record)"),dict(id=change,p=data.planetId,at=record["at"],record=json.dumps(record,ensure_ascii=False)))
                result=dict(changeId=change,historyId=change,bodies=bodies,planetId=data.planetId,recipe=after["recipe"],historyRevision=report["historyRevision"])
                _record(changes,root,db,data,Environment,"environment",result);changes.active(data.path)
                return result

    @api.post("/appearance/preview")
    def art_pre(data:Appearance):
        with notes.lock,library.LOCK,c3.LOCK:
            root=changes.active(data.path)
            with changes.database(root).begin() as db:
                db.exec_driver_sql("BEGIN")
                return appearance_plan(changes,root,db,data)[0]

    @api.post("/appearance/confirm")
    def art_confirm(data:AppearanceConfirm):
        with notes.lock,library.LOCK,c3.LOCK:
            root=changes.active(data.path)
            with changes.database(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE")
                replay=_replay(changes,root,db,data,Appearance,"appearance")
                if replay:return replay
                report,previous,after=appearance_plan(changes,root,db,data);_check(changes,root,data,report)
                surface.persist(db,after,previous,operation="appearance-restore")
                result=dict(changeId=str(uuid4()),plotId=previous["id"],planetId=previous["planetId"],appearance=report["after"],
                            bodies=list(library.bodies(db).values()))
                _record(changes,root,db,data,Appearance,"appearance",result);changes.active(data.path)
                return result
    return api
