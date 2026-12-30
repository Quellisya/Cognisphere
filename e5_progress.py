"""E5 canonical current learning proof, explicit versioned weights and stage plans.
No score, mastery, building reward or resource quantity is accepted from HTTP.
"""
from contextlib import contextmanager
from datetime import datetime,timezone
from fractions import Fraction
from hashlib import sha256
from threading import RLock
from time import monotonic
from typing import Annotated,Literal
from uuid import uuid4,uuid5,NAMESPACE_URL
import json
from fastapi import APIRouter,Depends,Header,HTTPException,Request
from pydantic import BaseModel,ConfigDict,Field
from sqlalchemy import text
import c3_changes as c3
import c4_domain as c4
import e4_projects
import e5_mastery as mastery
import echoes
import evaluation_protocol as proto
import guide_api,guide_scopes,library_api as library,notes,surface_layout as surface
import knowledge_map

LOCK=RLock(); PREVIEWS={}
STATE="e5_progress_state"
ACTIONS="e5_progress_actions"
STAGE_STATE="e5_building_stage_state"
STAGE_EVENTS="e5_building_stage_events"
DEFAULT={"识别":5,"回忆":15,"理解":30,"关联":15,"应用":25,"迁移":10}
DEFAULT_VERSION="legacy-algorithms-rules-3.2-proposal"
Key=Annotated[str,Field(min_length=1,max_length=160)]
Label=Annotated[str,Field(min_length=1,max_length=240)]
Weight=int|str

class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True,str_strip_whitespace=True)
class Path(Strict):
    path:str
    expectedProfileInstanceId:Key|None=None
class Revision(Path):
    revision:int=Field(ge=0)
class Confirm(Revision):
    requestKey:Key
    previewToken:Key
class CriterionWeight(Strict):
    criterionId:Key
    weight:Weight
    reason:str=Field(min_length=1,max_length=500)
class KnowledgeRule(Strict):
    knowledgeId:Key
    criteria:list[CriterionWeight]=Field(min_length=1,max_length=128)
class MemberWeight(Strict):
    knowledgeId:Key
    weight:Weight
    reason:str=Field(min_length=1,max_length=500)
class StageThreshold(Strict):
    stage:Literal[2,3,4]
    minimumMastery:Weight
    reason:str=Field(min_length=1,max_length=500)
class RulesPreview(Revision):
    knowledgeRules:list[KnowledgeRule]=Field(default_factory=list,max_length=1000)
    memberWeights:list[MemberWeight]=Field(default_factory=list,max_length=10000)
    stageThresholds:list[StageThreshold]|None=Field(default=None,min_length=3,max_length=3)
class PlanMember(Strict):
    kind:Literal["formal","candidate","manual"]
    knowledgeId:Key|None=None
    graphId:Key|None=None
    graphVersion:int|None=Field(default=None,ge=1)
    candidateId:Key|None=None
    title:Label|None=None
    planetId:Key|None=None
class StagePreview(Revision):
    scopeId:Key
    action:Literal["new-stage","add-current","activate"]
    stageId:Key|None=None
    title:Label|None=None
    members:list[PlanMember]=Field(default_factory=list,max_length=10000)
class StageConfirm(Confirm):
    scopeId:Key
class BindPreview(Revision):
    scopeId:Key
    stageId:Key
    memberId:Key
    knowledgeId:Key

def need(ok,code,message):
    if not ok:raise HTTPException(code,message)
def now():return datetime.now(timezone.utc).isoformat()
def setup(db):
    db.exec_driver_sql(f"CREATE TABLE IF NOT EXISTS {STATE} (id INTEGER PRIMARY KEY,revision INTEGER,snapshot TEXT NOT NULL)")
    db.exec_driver_sql(f"CREATE TABLE IF NOT EXISTS {ACTIONS} (request_key TEXT PRIMARY KEY,digest TEXT NOT NULL,result TEXT NOT NULL)")
    db.exec_driver_sql(f"CREATE TABLE IF NOT EXISTS {STAGE_STATE} (knowledge_id TEXT PRIMARY KEY,record TEXT NOT NULL)")
    db.exec_driver_sql(f"CREATE TABLE IF NOT EXISTS {STAGE_EVENTS} (id TEXT PRIMARY KEY,knowledge_id TEXT NOT NULL,record TEXT NOT NULL)")

def state(db):
    raw=db.scalar(text(f"SELECT snapshot FROM {STATE} WHERE id=1")) if surface.has(db,STATE) else None
    return json.loads(raw) if raw else dict(dbRevision=0,ruleRevision=0,ruleVersion=None,weightVersion=None,
        knowledgeRules={},memberWeights={},stageRule=None,ruleHistory=[],scopes={})
def save(db,old,new):
    new=dict(new,dbRevision=old["dbRevision"]+1)
    if old["dbRevision"]:
        n=db.execute(text(f"UPDATE {STATE} SET revision=:rev,snapshot=:snapshot WHERE id=1 AND revision=:old AND snapshot=:prior"),
            dict(rev=new["dbRevision"],snapshot=c3.canonical(new),old=old["dbRevision"],prior=c3.canonical(old))).rowcount
    else:
        n=db.execute(text(f"INSERT OR IGNORE INTO {STATE} VALUES (1,:rev,:snapshot)"),dict(rev=1,snapshot=c3.canonical(new))).rowcount
    need(n==1,409,"掌握或规划已变化，请重新确认");return new
def replay(db,data,kind):
    row=db.execute(text(f"SELECT digest,result FROM {ACTIONS} WHERE request_key=:key"),dict(key=data.requestKey)).first() if surface.has(db,ACTIONS) else None
    if row:
        need(row[0]==c3.digest([kind,data.model_dump(mode="json")]),409,"同一操作标识不得更改");return json.loads(row[1])
    return None
def write_receipt(db,data,kind,value):
    db.execute(text(f"INSERT INTO {ACTIONS} VALUES (:key,:digest,:result)"),dict(key=data.requestKey,digest=c3.digest([kind,data.model_dump(mode="json")]),result=c3.canonical(value)))
    return value
def scope_state(s,sid):
    return s["scopes"].get(sid,dict(revision=0,currentStageId=None,stages=[]))
def normalized_scope(scope_id,manifest,ctx):
    sid="universe" if scope_id in (None,"universe",manifest["id"]) else scope_id
    if sid!="universe":
        b=ctx["sky"].get(sid)
        need(b and surface.active_body(sid,ctx["sky"]) and (b.get("kind")=="星系" or surface.is_planet(b,ctx["sky"])),404,"探索或掌握范围不存在或已归档")
    return sid
def active_planet(ctx,uid):
    return uid in ctx["sky"] and surface.is_planet(ctx["sky"][uid],ctx["sky"]) and surface.active_body(uid,ctx["sky"])
def in_scope(ctx,planet,sid):return sid=="universe" or sid in library.ancestors(planet,ctx["sky"])
def canonical_members(db,ctx):
    # Formal identity only: explicit primary plot and genuine projection edges.
    # A cited note shared by unrelated buildings is not a projected entity.
    records={};by_note={}
    for p in surface.rows(db):
        if not active_planet(ctx,p["planetId"]):continue
        nid=surface.resolve(p["sourceNoteId"],ctx["aliases"]);kid=p["knowledgeId"]
        by_note[nid]=kid;records[kid]=dict(knowledgeId=kid,plotId=p["id"],noteId=nid,title=p["name"],planetId=p["planetId"],
             planetIds=[p["planetId"]],sourceMissing=nid not in ctx["records"])
    for edge in c3.link_rows(db).values():
        if edge["kind"]!="投影" or not active_planet(ctx,edge["target"]):continue
        kid=by_note.get(surface.resolve(edge["node"],ctx["aliases"]))
        if kid and edge["target"] not in records[kid]["planetIds"]:records[kid]["planetIds"].append(edge["target"])
    for k in records:records[k]["planetIds"].sort()
    return records,by_note
def criterion_id(kid,c):
    # Freeze normalized standard as canonical criterion identity, separate from
    # question wording and repeat attempts/projections. Do not infer synonyms.
    return str(uuid5(NAMESPACE_URL,c3.canonical(["cognisphere-e5-criterion",kid,c["dimension"],c3.normalize(c["standard"])])))
def accepted_receipt(db,uid,task,h):
    """Verify actual canonical accepted E3 structured result and evidence hashes."""
    r=h.get("evaluationReceipt")
    if not isinstance(r,dict) or not surface.has(db,"e3_evaluation_attempts"):return None
    raw=db.scalar(text("SELECT record FROM e3_evaluation_attempts WHERE task=:task AND attempt_id=:attempt AND status='accepted'"),dict(task=uid,attempt=r.get("attemptId")))
    if not raw:return None
    try:
        v=json.loads(raw);ix=h["index"]
        if v.get("phase") not in ("grade","appeal") or v.get("receiptId")!=r.get("id") or v.get("resultDigest")!=r.get("resultDigest"):return None
        actual=proto.GradeResult(requestBinding=v["binding"],attemptId=r["attemptId"],taskId=uid,criterionIndex=ix,
             expectedRevision=v["expectedRevision"],kind=v["phase"],usedEvidence=r["usedEvidence"],score=h["score"],
             reason=h["reason"],confidence=h["confidence"],criticalError=h["critical_error"],sufficient=h["sufficient"])
        if c3.digest(actual.model_dump(mode="json"))!=r["resultDigest"]:return None
        answer=h["answer"] if v["phase"]=="grade" else c3.canonical(dict(originalAnswer=h["answer"],objection=h["objection"],supplement=h["supplement"]))
        digest=sha256(answer.encode("utf8")).hexdigest();cd=c3.digest(task["criteria"][ix])
        if not any(x.kind=="criterion" and x.sourceId==f"{uid}:criterion:{ix}" and x.sourceVersion==cd for x in actual.usedEvidence):return None
        if not any(x.kind=="answer" and x.sourceVersion==digest for x in actual.usedEvidence):return None
        passed=(measured(h) and not h["critical_error"] and h["score"]>=3)
        if h.get("passed") is not passed:return None
        return dict(receiptId=r["id"],evidenceFingerprint=c3.digest([v["binding"],r["usedEvidence"]]),score=h["score"],maxScore=4,
                    state="verified",passed=passed,at=h.get("at"),assessmentVersion=len(h.get("versions",[]))+1,
                    taskId=uid,criterionIndex=ix,provider=(v.get("usage") or {}).get("provider"))
    except (KeyError,IndexError,ValueError,TypeError,AttributeError):return None
def measured(h):
    return (h.get("mode")=="独立" and h.get("confidence")=="high" and h.get("sufficient") is True and
            type(h.get("score")) is int and 0<=h["score"]<=4 and type(h.get("critical_error")) is bool)
def observation(db,uid,task,h):
    return accepted_receipt(db,uid,task,h) if measured(h) else None
def time_key(v):
    try:return datetime.fromisoformat(v or "").timestamp()
    except (TypeError,ValueError):return -1.0
def choose(rows):
    # A later actual independent observation, not mere passage of time, may
    # change the current score. Equal-time conflicting receipts are ambiguous.
    if not rows:return None
    latest=max(time_key(r["at"]) for r in rows)
    best={r["receiptId"]:r for r in rows if time_key(r["at"])==latest}
    return next(iter(best.values())) if len(best)==1 else None
def evidence_catalog(db,ctx):
    entities,by_note=canonical_members(db,ctx);catalog={kid:{} for kid in entities}
    if not surface.has(db,"cognitive_tasks"):return entities,catalog
    q=("SELECT t.id,t.snapshot,v.state FROM cognitive_tasks t LEFT JOIN verification v ON t.id=v.task ORDER BY t.id"
       if surface.has(db,"verification") else "SELECT id,snapshot,NULL FROM cognitive_tasks ORDER BY id")
    for uid,raw,state_raw in db.execute(text(q)):
        task=json.loads(raw);target=surface.resolve(task.get("body_id") or "",ctx["aliases"])
        kid=target if target in entities else by_note.get(target)
        if not kid:continue
        original=json.loads(state_raw) if state_raw else {"history":[]};current=original
        project=None
        if task.get("e4Project"):
            current=e4_projects.eligible_history(db,uid,task,original)
            if current is None:continue
            _,project=e4_projects.bound(db,uid)
        required=task.get("criteria",[])
        historic_indices=set()
        for base in original.get("history",[]):
            for h in [base,*base.get("versions",[])]:
                if type(h.get("index")) is not int or not 0<=h["index"]<len(required) or not measured(h) or h.get("passed") is not True:continue
                if observation(db,uid,task,h) or not h.get("evaluationReceipt"):
                    historic_indices.add(h["index"])
        if required and len(historic_indices)==len(required):entities[kid]["historicalUnlocked"]=True
        for ix,c in enumerate(required):
            if not isinstance(c,dict) or c.get("dimension") not in DEFAULT or not c.get("standard"):continue
            cid=criterion_id(kid,c);bucket=catalog[kid].setdefault(cid,dict(criterionId=cid,dimension=c["dimension"],standard=c["standard"],
                taskId=uid,criterionIndex=ix,weight=DEFAULT[c["dimension"]],reason="旧算法维度权重建议，尚未批准",current=[],historical=[],legacy=[]))
            if entities[kid]["sourceMissing"]:live=[]
            else:live=[h for h in current.get("history",[]) if h.get("index")==ix]
            for h in live:
                proof=observation(db,uid,task,h)
                if proof:
                    proof.update(criterionId=cid,planetId=project["planetId"] if project else entities[kid]["planetId"],
                                 projectId=task.get("e4Project"),projectItemId=task.get("e4Item"),
                                 practice=(project["kind"]=="practice" if project else c["dimension"] in ("应用","迁移")))
                    bucket["current"].append(proof)
            for h in original.get("history",[]):
                if h.get("index")!=ix:continue
                for prior in h.get("versions",[]):
                    proof=observation(db,uid,task,prior)
                    if proof:bucket["historical"].append(dict(proof,criterionId=cid,reason="prior-assessment-version"))
                proof=observation(db,uid,task,h)
                if proof and not any(x["receiptId"]==proof["receiptId"] for x in bucket["current"]):
                    bucket["historical"].append(dict(proof,criterionId=cid,reason="current-source-unavailable"))
                elif not proof and measured(h) and not h.get("evaluationReceipt"):
                    bucket["legacy"].append(dict(taskId=uid,criterionIndex=ix,score=h["score"],passed=h.get("passed") is True,at=h.get("at"),provenance="legacy-unversioned"))
    return entities,catalog
def building_stage(live,scored,rule):
    if not live:return 0,"independent-initial-evidence-required",None
    if not rule:return 1,"stage-rule-unconfirmed",None
    if scored["exact"] is None:return 1,"current-mastery-pending",None
    value=Fraction(scored["exact"]["numerator"],scored["exact"]["denominator"])
    stage=1
    for threshold in rule["thresholds"]:
        if value>=Fraction(str(threshold["minimumMastery"])):stage=threshold["stage"]
        else:return stage,"minimum-mastery-not-met",threshold
    return stage,"approved-thresholds-met",None
def building_records(db):
    return {uid:json.loads(raw) for uid,raw in db.execute(text(f"SELECT knowledge_id,record FROM {STAGE_STATE}"))} if surface.has(db,STAGE_STATE) else {}
def stage_events(db,ids=None):
    if not surface.has(db,STAGE_EVENTS):return []
    return [r for raw, in db.execute(text(f"SELECT record FROM {STAGE_EVENTS} ORDER BY rowid DESC LIMIT 3000"))
            if (r:=json.loads(raw)) and (ids is None or r["knowledgeId"] in ids)]
def projections(db,ctx,s,scope_id="universe",*,review_units=None,at=None):
    entities,catalog=evidence_catalog(db,ctx)
    stages=building_records(db);stage_rule=s.get("stageRule")
    by_note={v["noteId"]:k for k,v in entities.items()}
    member_ids=[kid for kid,k in entities.items() if any(in_scope(ctx,p,scope_id) for p in k["planetIds"])]
    unlocked=surface.independent_tasks(db,ctx)
    reviews={}
    if surface.has(db,"verification"):
        for u in (echoes.units(db,readonly=True) if review_units is None else review_units).values():
            target=surface.resolve(u.get("body_id") or "",ctx["aliases"])
            kid=target if target in entities else by_note.get(target)
            if not kid:continue
            entry=reviews.setdefault(kid,dict(knownUnits=0,due=0,overdue=0,nextDueAt=None))
            due=u["due"];entry["knownUnits"]+=1;entry["due"]+=int(due<=(at or datetime.now(timezone.utc)))
            entry["overdue"]+=int(due.astimezone().date()<(at or datetime.now()).astimezone().date())
            prior=entry["nextDueAt"]
            if not prior or time_key(prior)>due.timestamp():entry["nextDueAt"]=due.isoformat()
    rows=[];records=[]
    for kid in member_ids:
        k=entities[kid];buckets=catalog[kid];chosen=[];available=[];past=[];practices=[]
        for cid,b in buckets.items():
            current=choose(b["current"])
            if current:chosen.append(current)
            elif b["historical"]:chosen.append(dict(criterionId=cid,state="needs-evidence"))
            hist=b["historical"];past.extend(hist)
            public={x:b[x] for x in ("criterionId","dimension","standard","taskId","criterionIndex","weight","reason")}
            public.update(score=current["score"] if current else None,receiptId=current["receiptId"] if current else None,
                state="verified" if current else ("needs-evidence" if hist else "pending"),passed=current["passed"] if current else None,
                history=hist,legacyHistory=b["legacy"])
            if current:
                public.update(taskId=current["taskId"],criterionIndex=current["criterionIndex"],evidenceFingerprint=current["evidenceFingerprint"])
                for pid in {x.get("planetId") for x in b["current"] if x.get("practice") and x.get("planetId")}:
                    practice=choose([x for x in b["current"] if x.get("practice") and x.get("planetId")==pid])
                    if practice and practice.get("passed") and in_scope(ctx,pid,scope_id):
                        practices.append({a:practice.get(a) for a in ("criterionId","taskId","criterionIndex","receiptId","planetId","projectId","projectItemId","score")})
            available.append(public)
        rule=s["knowledgeRules"].get(kid)
        scored=mastery.knowledge_score(kid,rule["version"] if rule else None,rule["criteria"] if rule else [],chosen)
        records.append(scored)
        def metadata(item):
            m=next((r for r in available if r["criterionId"]==item["criterionId"]),None)
            return {**(m or {}),**item}
        criteria=[metadata(i) for i in scored["items"]]
        hist_score=None;hist_exact=None
        if rule and past:
            cut=max(time_key(h["at"]) for h in past)
            old=[]
            for cid,b in buckets.items():
                c=choose([h for h in b["current"]+b["historical"] if time_key(h["at"])<=cut])
                if c:old.append(c)
            hresult=mastery.knowledge_score(kid,rule["version"],rule["criteria"],old)
            hist_score=hresult["value"];hist_exact=hresult["exact"]
        # Source-independent prior completion is separate from numerical score;
        # actual existing initial unlock still governs building geometry.
        live=not k["sourceMissing"] and bool(set(unlocked.get(kid,[]))|set(unlocked.get(k["noteId"],[])))
        historical_pass=live or k.get("historicalUnlocked",False)
        stage,stage_reason,next_threshold=building_stage(live,scored,stage_rule)
        historical=max(stage,1 if historical_pass else 0,stages.get(kid,{}).get("historicalStage",0))
        current_state="source-missing" if k["sourceMissing"] else "unlocked" if live else "needs-evidence" if historical else "pending"
        r=reviews.get(kid,dict(knownUnits=0,due=0,overdue=0,nextDueAt=None));w=s["memberWeights"].get(kid)
        rows.append(dict(k,ruleVersion=scored["ruleVersion"],ruleDigest=scored["ruleDigest"],state=scored["state"],
            value=scored["value"],exact=scored["exact"],criteria=criteria,availableCriteria=sorted(available,key=lambda x:x["criterionId"]),
            evidenceReceiptIds=scored["evidenceReceiptIds"],missingCriterionIds=scored["missingCriterionIds"],reason=scored["reason"],
            weight=w.get("weight") if w else None,weightReason=w.get("reason") if w else None,
            stage=stage,currentState=current_state,historicalStage=historical,
            stageRuleVersion=stage_rule["version"] if stage_rule else None,stageMissingReason=stage_reason,nextStageThreshold=next_threshold,
            historicalScore=hist_score,historicalExact=hist_exact,practiceCount=len(practices),localPractices=practices,
            review=r,risk="overdue" if r["overdue"] else "due" if r["due"] else "current" if r["knownUnits"] else "not-recorded"))
    agg=mastery.aggregate(member_ids,records,s["weightVersion"],list(s["memberWeights"].values()))
    agg_map={m["knowledgeId"]:m for m in agg["members"]}
    # Do not expose a duplicate proof as a verified per-node formal score just
    # because the direct node computation was locally valid.
    for row in rows:
        member=agg_map[row["knowledgeId"]]
        if member["state"]!="verified" and row["state"]=="verified":
            row.update(state="pending",value=None,exact=None,reason=member["reason"],stage=min(row["stage"],1),
                       stageMissingReason="current-mastery-pending")
    weighted_num=Fraction(0);weight_sum=Fraction(0)
    for m in agg["members"]:
        if m["state"]=="verified" and m.get("weightExact") is not None:
            w=Fraction(m["weightExact"]["numerator"],m["weightExact"]["denominator"]);score=Fraction(m["exact"]["numerator"],m["exact"]["denominator"])
            weighted_num+=w*score;weight_sum+=w
    ratio=lambda n:dict(numerator=n.numerator,denominator=n.denominator)
    summary=dict(status="verified" if agg["mastery"] is not None else "pending",value=agg["mastery"],exact=agg["masteryExact"],
        ordinary=agg["ordinary"],ordinaryExact=agg["ordinaryExact"],weightVersion=agg["weightVersion"],weightDigest=agg["weightDigest"],
        weightedNumerator=ratio(weighted_num) if weight_sum else None,weightSum=ratio(weight_sum) if weight_sum else None,
        missingWeightIds=agg["missingWeightIds"],reason="current-formal-score" if agg["mastery"] is not None else
        "unconfirmed-member-weights" if agg["missingWeightIds"] else "no-current-verified-knowledge")
    measured_ids=[r["knowledgeId"] for r in rows if any(x["state"]=="verified" for x in r["availableCriteria"])]
    missing_rules=[r["knowledgeId"] for r in rows if r["knowledgeId"] in measured_ids and r["ruleVersion"] is None]
    if summary["value"] is None and missing_rules:summary["reason"]="unconfirmed-knowledge-rules"
    summary["missingRuleIds"]=missing_rules
    coverage=dict(verified=agg["verifiedCount"],pending=agg["pendingCount"],total=agg["totalCount"],
                  percent=agg["coveragePercent"],exact=agg["coverageExact"],measured=len(measured_ids))
    return dict(mastery=summary,coverage=coverage,knowledgeRows=sorted(rows,key=lambda r:(r["title"],r["knowledgeId"])))

def candidate_catalog(home,root,ctx,scope_id):
    file=c3.local_state_path(home/"knowledge-maps"/(library.instance_key(root)+".json"))
    graphs=c3.read_json(file,{})
    candidates=[]
    for raw in graphs.values():
        try:g=knowledge_map.Graph.model_validate(raw).model_dump(mode="json")
        except (ValueError,TypeError):continue
        gids=set(g["galaxyIds"])
        if not gids or any(x not in ctx["sky"] or ctx["sky"][x].get("kind")!="星系" or not surface.active_body(x,ctx["sky"]) for x in gids):continue
        if not library.policy_for(ctx["policy"],gids)["read"]:continue
        planets=[p for p in ctx["sky"] if active_planet(ctx,p) and gids.intersection(library.ancestors(p,ctx["sky"])) and in_scope(ctx,p,scope_id)]
        if not planets:continue
        for n in g["nodes"]:
            candidates.append(dict(graphId=g["id"],graphVersion=g["version"],candidateId=n["id"],title=n["title"],nodeVersion=n["version"],nodeDigest=c3.digest(n),
                                   planetId=planets[0] if len(planets)==1 else None,planetIds=sorted(planets)))
    return candidates
def exact_c4_mapping(db,root,member,entities,home=None,*,binding=False):
    if member["kind"]!="candidate" or not (surface.has(db,"c4_commits") and surface.has(db,"c4_blueprints")):return None
    ident=library.instance_key(root)
    for commit_id,proposal_id,commit_identity,commit_version,raw,braw in db.execute(text("""SELECT c.id,c.proposal,c.instance,c.version,c.result,b.state FROM c4_commits c JOIN c4_blueprints b ON
        b.id=c.proposal AND b.instance=c.instance WHERE c.instance=:i ORDER BY c.rowid DESC"""),dict(i=ident)):
        try:
            value=json.loads(raw);blueprint=json.loads(braw)
            guard=blueprint.get("c5Guard") or {}
            if blueprint.get("status")!="committed" or member["candidateId"] not in guard.get("selected",[]):continue
            draft=blueprint.get("draft",{})
            stable=[i for i in draft.get("knowledge",[]) if i.get("id")==member["candidateId"] and c4.norm(i.get("name",""))==c4.norm(member["title"])]
            if not stable or draft.get("planetId")!=member["planetId"] or guard.get("digest")!=c3.digest(draft):continue
            if "cliProposal" in guard:
                cli_graph=blueprint.get("cliGraph")
                if (not isinstance(cli_graph,list) or len(cli_graph)!=3 or cli_graph[0]!=member["graphId"] or type(cli_graph[1]) is not int or
                    cli_graph[2]!=c3.digest(sorted(i["id"] for i in draft["knowledge"])) or not blueprint.get("cliTask")):continue
                committed_version=cli_graph[1]
            else:
                if guard.get("graphId")!=member["graphId"] or type(guard.get("version")) is not int:continue
                committed_version=guard["version"]
            if committed_version!=member["graphVersion"]:
                # A later increment may legitimately retain this same stable
                # candidate. Prove the frozen node is in actual persistent
                # graph history and that the commit version included that ID.
                if home is None or member.get("nodeVersion") is None or committed_version<member["nodeVersion"]:continue
                expected_node=c4.uid(member["graphId"],"node",knowledge_map.normalized(member["title"]))
                if expected_node!=member["candidateId"]:continue
                graphs=c3.read_json(c3.local_state_path(home/"knowledge-maps"/(ident+".json")),{})
                actual_graph=graphs.get(member["graphId"],{})
                if actual_graph.get("version",0)<max(committed_version,member["graphVersion"]):continue
                historical=any(node.get("id")==member["candidateId"] and c3.digest(node)==member.get("nodeDigest")
                    for h in actual_graph.get("history",[]) if h.get("version")==member["nodeVersion"] for node in h.get("changes",[]))
                if not historical:continue
            expected_note=member["identityKey"].removeprefix("note:")
            for row in value.get("createdKnowledge",[])+value.get("reusedKnowledge",[]):
                kid=row.get("knowledgeId")
                if (row.get("itemId")==member["candidateId"] and kid in entities and row.get("planetId")==member["planetId"]
                    and member["planetId"] in entities[kid]["planetIds"] and row.get("noteId")==expected_note and entities[kid]["noteId"]==expected_note):
                    if binding:
                        import f1_transfer_history as transfer
                        return dict(memberDigest=transfer.member_digest(member),knowledgeId=kid,noteId=expected_note,planetId=member['planetId'],
                            commitId=commit_id,proposalId=proposal_id,originalInstance=commit_identity,commitVersion=commit_version,
                            commitDigest=c3.digest(value),blueprintDigest=c3.digest(blueprint),memberVersion=member['graphVersion'],
                            graphVersion=committed_version,graphProofDigest=member.get('nodeDigest') if committed_version!=member['graphVersion'] else None)
                    return kid
        except (ValueError,TypeError,KeyError):continue
    # A data-only restore changes runtime instance identity, not already
    # established collection facts. The independently saved original commit
    # proof is read-only and never installed in a live proposal namespace.
    import f1_transfer_history as transfer
    historical=transfer.restored_binding(db,root,member,entities)
    return historical if binding else historical.get('knowledgeId') if historical else None
def stage_view(db,root,ctx,scope_id,stage,entities=None,home=None):
    if entities is None:entities,_=canonical_members(db,ctx)
    members=[];collected=[];seen=set()
    for member in stage["members"]:
        kid=member.get("knowledgeId") or exact_c4_mapping(db,root,member,entities,home)
        found=kid in entities and any(in_scope(ctx,p,scope_id) for p in entities[kid]["planetIds"])
        # A duplicate actual identity can never expand the numerator.
        if found and kid not in seen:
            seen.add(kid);collected.append(member["id"])
        else:found=False
        members.append(dict(member,collected=found,actualKnowledgeId=kid if found else None))
    metric=mastery.exploration([m["id"] for m in members],collected)
    status="completed" if metric["plannedCount"] and metric["plannedCount"]==metric["collectedCount"] else "in-progress" if metric["plannedCount"] else "unplanned"
    return dict(stage,**metric,members=members,status=status,
                historicalCompleted=bool(stage.get("completedHistory")),completedHistory=stage.get("completedHistory",[]))
def exploration_view(db,root,ctx,s,sid,home=None):
    scope=scope_state(s,sid);entities,_=canonical_members(db,ctx)
    stages=[stage_view(db,root,ctx,sid,g,entities,home) for g in scope["stages"]]
    return dict(revision=scope["revision"],currentStageId=scope["currentStageId"],stages=stages,
                current=next((g for g in stages if g["id"]==scope["currentStageId"]),None))
def snapshot(db,home,root,scope_id="universe"):
    manifest=json.loads((root/"universe.json").read_text("utf8"))
    ctx=library.context(home,root,db);sid=normalized_scope(scope_id,manifest,ctx);s=state(db)
    p=projections(db,ctx,s,sid)
    return dict(workspaceId=manifest["id"],profileInstanceId=manifest.get("profileInstanceId"),scopeId=sid,
        ruleRevision=s["ruleRevision"],ruleVersion=s["ruleVersion"],weightVersion=s["weightVersion"],
        ruleHistory=s["ruleHistory"],stageRule=s.get("stageRule"),stageEvents=stage_events(db,{r["knowledgeId"] for r in p["knowledgeRows"]}),
        defaultDimensionWeights=DEFAULT,defaultWeightVersion=DEFAULT_VERSION,
        exploration=exploration_view(db,root,ctx,s,sid,home),
        candidateOptions=candidate_catalog(home,root,ctx,sid),
        planetOptions=[dict(planetId=k,title=v["name"]) for k,v in ctx["sky"].items() if active_planet(ctx,k) and in_scope(ctx,k,sid)],**p)
class Service:
    def __init__(self,home,active_workspace,database,activation=None):
        self.home=home;self.active=active_workspace;self.database=database;self.activation=activation or (lambda:None)
    @contextmanager
    def locked(self,data,*,write=False):
        with notes.lock,library.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK,LOCK:
            root=self.active(data.path);identity=guide_api.profile_id(root);epoch=self.activation()
            m=json.loads((root/"universe.json").read_text("utf8"))
            if "expectedProfileInstanceId" in data.model_fields_set:need(data.expectedProfileInstanceId==m.get("profileInstanceId"),409,"工作区实例已变化")
            with self.database(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE" if write else "BEGIN")
                if write:setup(db)
                yield root,identity,epoch,m,db,library.context(self.home,root,db)
                self.active(data.path);need(guide_api.profile_id(root)==identity and self.activation()==epoch,409,"工作区已切换")
    def envelope(self,m,**data):return dict(workspaceId=m["id"],profileInstanceId=m.get("profileInstanceId"),**data)
    def read(self,data,scope_id="universe",kid=None):
        with self.locked(data) as (root,_i,_e,m,db,ctx):
            sid=normalized_scope(scope_id,m,ctx);result=snapshot(db,self.home,root,sid)
            if kid:
                row=next((r for r in result["knowledgeRows"] if r["knowledgeId"]==kid),None);need(row,404,"知识不在该范围")
                result.update(knowledge=row,knowledgeRows=[row])
            return result
    def preview(self,identity,epoch,kind,revision,payload):
        t=monotonic()
        for k,v in list(PREVIEWS.items()):
            if t>=v["deadline"]:PREVIEWS.pop(k,None)
        need(len(PREVIEWS)<128,429,"预览过多")
        token=str(uuid4());PREVIEWS[token]=dict(identity=identity,epoch=epoch,kind=kind,revision=revision,payload=payload,deadline=t+600);return token
    def get_preview(self,identity,epoch,kind,revision,token):
        p=PREVIEWS.get(token)
        need(p and p["identity"]==identity and p["epoch"]==epoch and p["kind"]==kind and p["revision"]==revision and monotonic()<p["deadline"],409,"实际预览失效或发生变化")
        return p["payload"]
    def build_rules(self,db,ctx,s,data):
        need(data.knowledgeRules or data.memberWeights or data.stageThresholds,422,"请选择真实权重规则")
        need(data.revision==s["ruleRevision"],409,"掌握规则已变化")
        entities,catalog=evidence_catalog(db,ctx)
        need(len({r.knowledgeId for r in data.knowledgeRules})==len(data.knowledgeRules) and
             len({r.knowledgeId for r in data.memberWeights})==len(data.memberWeights),422,"重复规则")
        proposed=json.loads(c3.canonical(s));rv=s["ruleRevision"]+1
        version=f"rule:{rv}";wversion=f"weights:{rv}"
        changed=False;rule_changed=False;weight_changed=False;public_rules=[]
        for r in data.knowledgeRules:
            need(r.knowledgeId in entities,404,"正式知识不存在或归档")
            available=catalog[r.knowledgeId]
            ids=[i.criterionId for i in r.criteria]
            need(len(ids)==len(set(ids)) and set(ids)==set(available),422,"须确认该知识全部当前适用的冻结判据；不能选择性遗漏")
            criteria=sorted([c.model_dump(mode="json") for c in r.criteria],key=lambda x:x["criterionId"])
            try:mastery.knowledge_score(r.knowledgeId,version,criteria,[])
            except ValueError as e:raise HTTPException(422,str(e)) from None
            previous=s["knowledgeRules"].get(r.knowledgeId)
            if not previous or previous["criteria"]!=criteria:
                proposed["knowledgeRules"][r.knowledgeId]=dict(knowledgeId=r.knowledgeId,version=version,criteria=criteria)
                changed=True;rule_changed=True
            public_rules.append(dict(knowledgeId=r.knowledgeId,criteria=criteria,
               availableCriteria=[{k:b[k] for k in ("criterionId","dimension","standard","taskId","criterionIndex")} for b in available.values()]))
        for r in data.memberWeights:
            need(r.knowledgeId in entities,404,"只能为实际正式知识设置权重")
            row=r.model_dump(mode="json")
            try:mastery.aggregate([r.knowledgeId],[],wversion,[row])
            except ValueError as e:raise HTTPException(422,str(e)) from None
            if proposed["memberWeights"].get(r.knowledgeId)!=row:
                proposed["memberWeights"][r.knowledgeId]=row;changed=True;weight_changed=True
        if data.stageThresholds is not None:
            thresholds=sorted([x.model_dump(mode="json") for x in data.stageThresholds],key=lambda x:x["stage"])
            try:values=[mastery._weight(x["minimumMastery"]) for x in thresholds]
            except ValueError as exc:raise HTTPException(422,str(exc)) from None
            need([x["stage"] for x in thresholds]==[2,3,4] and values[0]<values[1]<values[2]<=100,422,
                 "Stage thresholds must be distinct, positive, ascending and no greater than 100")
            if (s.get("stageRule") or {}).get("thresholds")!=thresholds:
                proposed["stageRule"]=dict(version=f"stage:{rv}",thresholds=thresholds);changed=True
        if changed:proposed["ruleRevision"]=rv
        if rule_changed:proposed["ruleVersion"]=version
        if weight_changed:proposed["weightVersion"]=wversion
        before=projections(db,ctx,s);after=projections(db,ctx,proposed)
        compact=lambda p:dict(mastery=p["mastery"],coverage=p["coverage"])
        value=dict(knowledgeRules=public_rules,memberWeights=[x.model_dump(mode="json") for x in data.memberWeights],
                   before=compact(before),after=compact(after),changed=changed,
                   stageRuleBefore=s.get("stageRule"),stageRuleAfter=proposed.get("stageRule"),
                   stageChanges=[dict(knowledgeId=a["knowledgeId"],before=b["stage"],after=a["stage"]) for a,b in
                        zip(after["knowledgeRows"],before["knowledgeRows"]) if a["knowledgeId"]==b["knowledgeId"] and a["stage"]!=b["stage"]])
        # Bind actual criterion scope and receipt IDs, not a score asserted by
        # the browser. If a receipt/criterion/weight changes while preview is
        # open, the server asks to review the actual new difference.
        stamp=c3.digest([value,[(r["knowledgeId"],r["ruleDigest"],r["evidenceReceiptIds"]) for r in after["knowledgeRows"]]])
        return proposed,value,stamp
    def rules_preview(self,data):
        with self.locked(data) as (_r,identity,epoch,m,db,ctx):
            old=state(db);_proposed,view,stamp=self.build_rules(db,ctx,old,data)
            payload=dict(input=data.model_dump(mode="json"),stamp=stamp)
            return self.envelope(m,revision=old["ruleRevision"],previewToken=self.preview(identity,epoch,"rules",data.revision,payload),**view)
    def rules_confirm(self,data):
        with self.locked(data,write=True) as (root,identity,epoch,m,db,ctx):
            prior=replay(db,data,"rules")
            if prior is not None:return dict(snapshot(db,self.home,root),result=prior)
            old=state(db);need(data.revision==old["ruleRevision"],409,"掌握规则已变化")
            p=self.get_preview(identity,epoch,"rules",data.revision,data.previewToken)
            proposed,view,stamp=self.build_rules(db,ctx,old,RulesPreview.model_validate(p["input"]))
            need(stamp==p["stamp"],409,"实际判据或证据已变化，请重新预览")
            if view["changed"]:
                need(len(old["ruleHistory"])<256,409,"规则版本记录达到上限")
                at=now();proposed["ruleHistory"].append(dict(revision=proposed["ruleRevision"],ruleVersion=proposed["ruleVersion"],
                    weightVersion=proposed["weightVersion"],at=at,knowledgeRules=view["knowledgeRules"],memberWeights=view["memberWeights"],
                    before=view["before"],after=view["after"],stageRule=proposed.get("stageRule"),stageChanges=view["stageChanges"]))
                previous=projections(db,ctx,old)["knowledgeRows"]
                save(db,old,proposed)
                record_stage_events(db,self.home,root,data.requestKey,"stage-rules-confirmed",prior_rows=previous)
            value=write_receipt(db,data,"rules",dict(ruleRevision=proposed["ruleRevision"],ruleVersion=proposed["ruleVersion"],weightVersion=proposed["weightVersion"],changed=view["changed"]))
            return dict(snapshot(db,self.home,root),result=value)
    def parse_members(self,root,db,ctx,m,sid,inputs):
        entities,_=canonical_members(db,ctx);candidates=candidate_catalog(self.home,root,ctx,sid);lookup={(r["graphId"],r["candidateId"]):r for r in candidates}
        rows=[]
        for item in inputs:
            if item.kind=="formal":
                need(item.knowledgeId and not any((item.graphId,item.candidateId,item.graphVersion,item.title,item.planetId)),422,"正式成员请选择真实知识")
                k=entities.get(item.knowledgeId)
                need(k and any(in_scope(ctx,p,sid) for p in k["planetIds"]),403,"知识不属于活动范围")
                identity="note:"+k["noteId"]
                row=dict(kind="formal",title=k["title"],planetId=k["planetId"],knowledgeId=k["knowledgeId"],identityKey=identity)
            elif item.kind=="candidate":
                need(item.graphId and item.candidateId and item.graphVersion and item.planetId and not (item.knowledgeId or item.title),422,"候选须来自实际图和目标星球")
                c=lookup.get((item.graphId,item.candidateId))
                need(c and c["graphVersion"]==item.graphVersion and item.planetId in c["planetIds"],409,"候选已变化或不属于授权范围")
                identity="note:"+c4.uid(m["id"],"knowledge",c4.norm(c["title"]))
                row=dict(kind="candidate",title=c["title"],planetId=item.planetId,graphId=item.graphId,graphVersion=item.graphVersion,
                         candidateId=item.candidateId,nodeVersion=c["nodeVersion"],nodeDigest=c["nodeDigest"],identityKey=identity,knowledgeId=None)
            else:
                need(item.title and item.planetId and not any((item.knowledgeId,item.graphId,item.graphVersion,item.candidateId)),422,"手工规划须明确名称与实际目标星球")
                need(active_planet(ctx,item.planetId) and in_scope(ctx,item.planetId,sid),403,"目标星球不属于范围")
                identity="manual:"+item.planetId+":"+c4.norm(item.title)
                row=dict(kind="manual",title=item.title,planetId=item.planetId,knowledgeId=None,identityKey=identity)
            row["id"]=str(uuid5(NAMESPACE_URL,c3.canonical(["e5-planned",m["id"],identity])));rows.append(row)
        need(len({r["identityKey"] for r in rows})==len(rows),422,"同一规划知识重复")
        return rows
    def stage_entry(self,scope,uid):
        row=next((g for g in scope["stages"] if g["id"]==uid),None);need(row is not None,404,"阶段不存在");return row
    def build_stage(self,db,root,ctx,m,s,data,stage_uid=None,record_at=None):
        sid=normalized_scope(data.scopeId,m,ctx);old=scope_state(s,sid)
        need(old["revision"]==data.revision,409,"阶段规划已变化")
        proposed=json.loads(c3.canonical(old));current=old["currentStageId"];before=None
        at=record_at or now()
        if data.action=="new-stage":
            need(data.title and data.members and not data.stageId,422,"新阶段需要标题和明确规划成员")
            need(len(old["stages"])<128,409,"阶段数量达到上限")
            member_rows=self.parse_members(root,db,ctx,m,sid,data.members)
            g=dict(id=stage_uid or str(uuid4()),title=data.title,revision=1,createdAt=at,members=member_rows,history=[])
            proposed["stages"].append(g)
            if current is None:proposed["currentStageId"]=g["id"]
        elif data.action=="add-current":
            need(current and (not data.stageId or data.stageId==current) and data.members and not data.title,422,"仅向当前阶段明确追加")
            g=self.stage_entry(proposed,current);before=stage_view(db,root,ctx,sid,g,home=self.home)
            new=self.parse_members(root,db,ctx,m,sid,data.members)
            need(not {r["identityKey"] for r in g["members"]}&{r["identityKey"] for r in new},422,"规划成员已存在，不能重复扩大范围")
            need(len(g["members"])+len(new)<=10000,409,"阶段规划成员超过上限")
            g["history"].append(dict(revision=g["revision"],at=at,action="append",before={k:before[k] for k in ("memberIds","capturedIds","plannedCount","collectedCount","percent","exact","status")}))
            g["members"].extend(new);g["revision"]+=1
        else:
            need(data.stageId and not data.members and not data.title,422,"激活阶段不得改成员")
            g=self.stage_entry(proposed,data.stageId)
            before=stage_view(db,root,ctx,sid,self.stage_entry(old,current),home=self.home) if current else None
            proposed["currentStageId"]=g["id"]
        proposed["revision"]=old["revision"]+1
        after=stage_view(db,root,ctx,sid,g,home=self.home)
        view=dict(scopeId=sid,revision=old["revision"],action=data.action,before=before,after=after,currentStageIdBefore=current,currentStageIdAfter=proposed["currentStageId"])
        return sid,proposed,view,at
    def stages_preview(self,data):
        with self.locked(data) as (root,identity,epoch,m,db,ctx):
            old=state(db);sid,scope,v,at=self.build_stage(db,root,ctx,m,old,data)
            payload=dict(input=data.model_dump(mode="json"),stageId=v["after"]["id"],at=at,stamp=c3.digest(v))
            return self.envelope(m,previewToken=self.preview(identity,epoch,"stage:"+sid,data.revision,payload),**v)
    def stages_confirm(self,data):
        with self.locked(data,write=True) as (root,identity,epoch,m,db,ctx):
            sid=normalized_scope(data.scopeId,m,ctx);kind="stage:"+sid
            prior=replay(db,data,kind)
            if prior is not None:return dict(snapshot(db,self.home,root,sid),result=prior)
            old=state(db);need(scope_state(old,sid)["revision"]==data.revision,409,"阶段规划已变化")
            p=self.get_preview(identity,epoch,kind,data.revision,data.previewToken)
            actual,scope,v,_=self.build_stage(db,root,ctx,m,old,StagePreview.model_validate(p["input"]),p["stageId"],p["at"])
            need(actual==sid and c3.digest(v)==p["stamp"],409,"规划成员或当前范围已变化，请重新预览")
            new=json.loads(c3.canonical(old));new["scopes"][sid]=scope;save(db,old,new)
            record_collections(db,self.home,root,data.requestKey)
            r=write_receipt(db,data,kind,dict(scopeId=sid,stageId=v["after"]["id"],revision=scope["revision"],action=v["action"]))
            return dict(snapshot(db,self.home,root,sid),result=r)
    def build_bind(self,db,root,ctx,m,s,data,at=None):
        sid=normalized_scope(data.scopeId,m,ctx);old=scope_state(s,sid)
        need(old["revision"]==data.revision,409,"阶段规划已变化")
        proposed=json.loads(c3.canonical(old));g=self.stage_entry(proposed,data.stageId)
        member=next((i for i in g["members"] if i["id"]==data.memberId),None)
        need(member and member["kind"]=="manual" and not member["knowledgeId"],422,"仅未收录手工规划成员可选择正式知识")
        entities,_=canonical_members(db,ctx);k=entities.get(data.knowledgeId)
        need(k and member["planetId"] in k["planetIds"] and c4.norm(k["title"])==c4.norm(member["title"]),409,"实际正式知识名称或目标范围不匹配")
        before=stage_view(db,root,ctx,sid,g,entities,self.home)
        need(not any(x.get("actualKnowledgeId")==data.knowledgeId for x in before["members"]),422,"正式知识已经对应本阶段其他成员")
        at=at or now()
        g["history"].append(dict(revision=g["revision"],at=at,action="bind",before={k:before[k] for k in ("memberIds","capturedIds","plannedCount","collectedCount","percent","exact","status")}))
        member["knowledgeId"]=data.knowledgeId;member["boundAt"]=at
        g["revision"]+=1;proposed["revision"]+=1
        after=stage_view(db,root,ctx,sid,g,entities,self.home)
        return sid,proposed,dict(scopeId=sid,revision=old["revision"],stageId=data.stageId,memberId=data.memberId,knowledgeId=data.knowledgeId,
                                 action="bind",before=before,after=after,currentStageIdBefore=old["currentStageId"],currentStageIdAfter=proposed["currentStageId"]),at
    def bind_preview(self,data):
        with self.locked(data) as (root,identity,epoch,m,db,ctx):
            old=state(db);sid,_scope,v,at=self.build_bind(db,root,ctx,m,old,data)
            payload=dict(input=data.model_dump(mode="json"),at=at,stamp=c3.digest(v))
            return self.envelope(m,previewToken=self.preview(identity,epoch,"bind:"+sid,data.revision,payload),**v)
    def bind_confirm(self,data):
        with self.locked(data,write=True) as (root,identity,epoch,m,db,ctx):
            sid=normalized_scope(data.scopeId,m,ctx);kind="bind:"+sid
            prior=replay(db,data,kind)
            if prior is not None:return dict(snapshot(db,self.home,root,sid),result=prior)
            old=state(db);need(scope_state(old,sid)["revision"]==data.revision,409,"阶段规划已变化")
            p=self.get_preview(identity,epoch,kind,data.revision,data.previewToken)
            actual,scope,v,_=self.build_bind(db,root,ctx,m,old,BindPreview.model_validate(p["input"]),p["at"])
            need(actual==sid and c3.digest(v)==p["stamp"],409,"实际规划或正式知识已变化")
            new=json.loads(c3.canonical(old));new["scopes"][sid]=scope;save(db,old,new)
            record_collections(db,self.home,root,data.requestKey)
            r=write_receipt(db,data,kind,dict(scopeId=sid,stageId=v["stageId"],memberId=v["memberId"],knowledgeId=v["knowledgeId"],revision=scope["revision"],action="bind"))
            return dict(snapshot(db,self.home,root,sid),result=r)
    def routes(self,authorize):
        api=APIRouter(prefix="/api/v2/learning/mastery",route_class=guide_api.RedactedRoute)
        dep=[Depends(authorize)]
        def read_auth(request,origin,token):authorize(origin=origin or f"{request.url.scheme}://{request.url.netloc}",x_session=token)
        @api.get("")
        def get(path:str,request:Request,scopeId:str="universe",origin:str|None=Header(None),x_session:str=Header()):
            read_auth(request,origin,x_session);return self.read(Path(path=path),scopeId)
        @api.get("/knowledge/{kid}")
        def detail(kid:str,path:str,request:Request,scopeId:str="universe",origin:str|None=Header(None),x_session:str=Header()):
            read_auth(request,origin,x_session);return self.read(Path(path=path),scopeId,kid)
        @api.post("/rules/preview",dependencies=dep)
        def rp(data:RulesPreview):return self.rules_preview(data)
        @api.post("/rules/confirm",dependencies=dep)
        def rc(data:Confirm):return self.rules_confirm(data)
        @api.post("/stages/preview",dependencies=dep)
        def sp(data:StagePreview):return self.stages_preview(data)
        @api.post("/stages/confirm",dependencies=dep)
        def sc(data:StageConfirm):return self.stages_confirm(data)
        @api.post("/stages/bind-preview",dependencies=dep)
        def bp(data:BindPreview):return self.bind_preview(data)
        @api.post("/stages/bind-confirm",dependencies=dep)
        def bc(data:StageConfirm):return self.bind_confirm(data)
        return api

def router(home,active_workspace,database,authorize,activation=None):
    return Service(home,active_workspace,database,activation).routes(authorize)
def record_stage_events(db,home,root,eventId,source,*,taskId=None,prior_rows=None):
    """Read actual accepted score inside caller's existing business transaction.
    Never runs on GET or clock advance; one logical transition receipt per stage.
    """
    if not surface.has(db,STATE):return []
    s=state(db)
    # With neither a confirmed rubric nor an explicit stage rule there is no
    # E5 event vocabulary to create on behalf of old E3 users.
    if not s["ruleRevision"]:return []
    setup(db);ctx=library.context(home,root,db);rows=projections(db,ctx,s)["knowledgeRows"]
    if taskId:
        raw=db.scalar(text("SELECT snapshot FROM cognitive_tasks WHERE id=:id"),dict(id=taskId)) if surface.has(db,"cognitive_tasks") else None
        target=surface.resolve(json.loads(raw).get("body_id",""),ctx["aliases"]) if raw else None
        rows=[r for r in rows if target in (r["knowledgeId"],r["noteId"])]
    previous={r["knowledgeId"]:r for r in (prior_rows or [])};existing=building_records(db);events=[]
    for row in rows:
        kid=row["knowledgeId"];prior=existing.get(kid);baseline=previous.get(kid)
        old_stage=prior["stage"] if prior else baseline["stage"] if baseline else 0
        historical=max(row["historicalStage"],prior["historicalStage"] if prior else 0,old_stage,row["stage"])
        current=dict(knowledgeId=kid,stage=row["stage"],historicalStage=historical,stageRuleVersion=row["stageRuleVersion"],
                     value=row["value"],exact=row["exact"],receiptIds=row["evidenceReceiptIds"])
        if current!=prior:
            db.execute(text(f"INSERT INTO {STAGE_STATE} VALUES (:kid,:record) ON CONFLICT(knowledge_id) DO UPDATE SET record=:record"),
                       dict(kid=kid,record=c3.canonical(current)))
        if old_stage==row["stage"]:continue
        uid=str(uuid5(NAMESPACE_URL,c3.canonical(["e5-stage",kid,eventId,source,old_stage,row["stage"],row["stageRuleVersion"]])))
        event=dict(id=uid,knowledgeId=kid,plotId=row["plotId"],before=old_stage,after=row["stage"],fromStage=old_stage,toStage=row["stage"],
             historicalStage=historical,at=now(),source=source,sourceEventId=eventId,stageRuleVersion=row["stageRuleVersion"],
             masteryExact=row["exact"],receiptIds=row["evidenceReceiptIds"],
             receiptId=row["evidenceReceiptIds"][0] if row["evidenceReceiptIds"] else None)
        if db.execute(text(f"INSERT OR IGNORE INTO {STAGE_EVENTS} VALUES (:id,:kid,:record)"),
                      dict(id=uid,kid=kid,record=c3.canonical(event))).rowcount:events.append(event)
    return events

def stage_projection(db,home,root):
    """Authoritative lightweight building overlay; surface view never writes."""
    if not surface.has(db,STATE):return {}
    s=state(db)
    if not s["ruleRevision"]:return {}
    ctx=library.context(home,root,db);rows=projections(db,ctx,s)["knowledgeRows"]
    return {r["knowledgeId"]:{k:r[k] for k in ("stage","historicalStage","stageRuleVersion","stageMissingReason","nextStageThreshold",
                                                "value","exact","state","currentState","practiceCount")} for r in rows}

def record_collections(db,home,root,eventId):
    """Persist completed confirmed exploration-stage snapshot only at real edits.
    Candidate suggestions and GET never call this; recording is not replanning.
    """
    if not surface.has(db,STATE):return
    old=state(db);new=json.loads(c3.canonical(old));ctx=library.context(home,root,db)
    manifest=json.loads((root/"universe.json").read_text("utf8"));changed=False
    for sid,scope in new["scopes"].items():
        try:normalized_scope(sid,manifest,ctx)
        except HTTPException:continue
        for stage in scope["stages"]:
            actual=stage_view(db,root,ctx,sid,stage,home=home)
            if actual["status"]!="completed":continue
            history=stage.setdefault("completedHistory",[])
            if any(h["revision"]==stage["revision"] for h in history):continue
            history.append(dict(revision=stage["revision"],completedAt=now(),sourceEventId=eventId,plannedCount=actual["plannedCount"],
                                collectedCount=actual["collectedCount"],memberIds=actual["memberIds"],capturedIds=actual["capturedIds"],
                                actualKnowledgeIds=[x["actualKnowledgeId"] for x in actual["members"]],exact=actual["exact"]))
            changed=True
    if changed:save(db,old,new)
