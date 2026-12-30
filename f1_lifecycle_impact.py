"""F1 JR94 read-only dependency previews.

No lifecycle projection is a second authority for evidence, mastery, review,
or wallet state. The caller signs the exact private dependency fingerprint
and recomputes it in its existing atomic confirmation transaction. The public
report contains only scoped identifiers and states, never original proofs,
assessment answers, artifact text/bytes, provider grants or wallet secrets.
"""
from collections import defaultdict
import json

from fastapi import HTTPException
from sqlalchemy import text

import c3_changes as c3
import library_api as library
import surface_layout as surface


class Scope:
    def __init__(self, db, ctx, entities=(), note_ids=(), plot_ids=(), planet_ids=()):
        self.ctx = ctx
        self.aliases = ctx["aliases"]
        self.sky = ctx["sky"]
        self.plots = {p["id"]: p for p in surface.rows(db)}
        self.by_knowledge = {p["knowledgeId"]: p for p in self.plots.values()}
        self.selected = set(plot_ids)
        self.planets = set(planet_ids)
        self.restricted_tasks=set()
        self.notes = {self.resolve(n) for n in note_ids if n}
        self.entities = {self.resolve(n) for n in entities if n} | self.notes | self.planets
        self.related = set()
        for p in self.plots.values():
            source = self.resolve(p["sourceNoteId"])
            refs = {self.resolve(n) for n in p["noteRefs"]}
            if p["id"] in self.selected or p["knowledgeId"] in self.entities or source in self.notes or refs & self.notes:
                self.related.add(p["id"])
                self.entities.add(p["knowledgeId"])
                if p["id"] in self.selected:
                    self.notes.update(refs)
        # One-hop shared note references, not an arbitrary graph traversal.
        self.entities.update(self.notes)
        for p in self.plots.values():
            if {self.resolve(n) for n in p["noteRefs"]} & self.notes:
                self.related.add(p["id"])
                self.entities.add(p["knowledgeId"])
        self.knowledge = {self.plots[pid]["knowledgeId"] for pid in self.related}

    def resolve(self, uid):
        return surface.resolve(uid, self.aliases) if isinstance(uid, str) and uid else None

    def touches(self, uid):
        uid = self.resolve(uid)
        return bool(uid and (uid in self.entities or uid in self.related))

    def body_readable(self, uid):
        if uid not in self.sky:
            return False
        gids = [a for a in library.ancestors(uid, self.sky) if self.sky[a]["kind"] == "星系"]
        return library.policy_for(self.ctx["policy"], gids)["read"]

    def note_readable(self, uid):
        uid = self.resolve(uid)
        if uid not in self.ctx["records"]:
            return False
        gids = [g for g in self.ctx["domain"].get(uid, ()) if self.sky.get(g, {}).get("kind") == "星系"]
        return library.policy_for(self.ctx["policy"], gids)["read"]

    def readable(self, uid):
        uid = self.resolve(uid)
        if not uid:
            return False
        if uid in self.sky:
            return self.body_readable(uid)
        p = self.plots.get(uid) or self.by_knowledge.get(uid)
        if p:
            return self.body_readable(p["planetId"]) and all(
                self.note_readable(n) for n in dict.fromkeys([p["sourceNoteId"], *p["noteRefs"]])
            )
        return self.note_readable(uid)

    def all_readable(self, ids):
        return all(self.readable(i) for i in ids if i)


def _json(raw):
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("invalid lifecycle dependency")
    return value


def _objects(db, table, query, unknown, label):
    """Fixed internal table/query names only; malformed records are explicit."""
    if not surface.has(db, table):
        return
    try:
        for uid, raw in db.execute(text(query)):
            try:
                yield uid, _json(raw), c3.digest(raw)
            except (ValueError, TypeError, KeyError):
                unknown[label] += 1
    except Exception as exc:
        # Unexpected SQLite schema cannot be silently treated as no dependencies.
        from sqlalchemy.exc import SQLAlchemyError
        if not isinstance(exc, SQLAlchemyError):
            raise
        unknown[label] += 1


def _task_readable(scope, task, tid=None):
    return bool(tid not in scope.restricted_tasks and task and scope.readable(task.get("body_id")))


def _goal_readable(scope, goal, tasks):
    refs = []
    for row in goal.get("stages", []) + goal.get("stageRecords", []) + goal.get("conditions", []):
        refs.extend(row.get(k) for k in ("node", "nodeId", "knowledgeId") if row.get(k))
        if row.get("taskId") and not _task_readable(scope, tasks.get(row["taskId"]),row["taskId"]):
            return False
    for row in goal.get("evidence", []):
        if row.get("taskId") and not _task_readable(scope, tasks.get(row["taskId"]),row["taskId"]):
            return False
    return bool(refs or goal.get("stageRecords") or goal.get("conditions")) and scope.all_readable(refs)


def redact_legacy(db, scope, impact, tasks, relation_rows):
    """Preserve previous DTO keys while hiding non-readable identifiers."""
    restricted = defaultdict(int)
    relation_map = {r["id"]: r for r in relation_rows}
    goals = {}
    ignored = defaultdict(int)
    for table,query in (("long_goals", "SELECT id,snapshot FROM long_goals ORDER BY id"),
                        ("e1_goal_records", "SELECT goal_id,record FROM e1_goal_records ORDER BY goal_id")):
        for gid,g,_ in _objects(db,table,query,ignored,"plans"):
            goals[gid] = g
    def relation_visible(r):
        return bool(r and scope.all_readable([r.get("node"),r.get("target")]))
    def ref_visible(r):
        return scope.all_readable([r.get("noteId"),r.get("plotId"),r.get("planetId")])
    for key in ("children", "primaryPlots", "projections", "notes", "references",
                "relationships", "plans", "projects", "evidence", "relationshipEvidence"):
        if key not in impact:
            continue
        visible = []
        for row in impact[key]:
            row = dict(row)
            if key == "children":
                allowed = scope.readable(row.get("id"))
            elif key == "primaryPlots":
                allowed = ref_visible(row) and scope.readable(row.get("knowledgeId"))
                if allowed:
                    destinations = [d for d in row.get("destinations", []) if scope.readable(d.get("id"))]
                    hidden = len(row.get("destinations", [])) - len(destinations)
                    if hidden:row["restrictedDestinationCount"] = hidden
                    row["destinations"] = destinations
            elif key in ("projections", "references"):
                allowed = ref_visible(row)
            elif key == "notes":
                allowed = scope.note_readable(row.get("noteId"))
                if allowed:
                    refs = [r for r in row.get("references", []) if ref_visible(r)]
                    hidden = len(row.get("references", [])) - len(refs)
                    if hidden:row["restrictedReferenceCount"] = hidden
                    row["references"] = refs
            elif key == "relationships":
                allowed = relation_visible(row)
            elif key == "plans":
                allowed = _goal_readable(scope, goals.get(row.get("id"), {}), tasks)
            elif key == "projects":
                allowed = _task_readable(scope, tasks.get(row.get("id")),row.get("id"))
            elif key == "evidence":
                allowed = _task_readable(scope, tasks.get(row.get("taskId")),row.get("taskId"))
            else:
                allowed = relation_visible(relation_map.get(row.get("relationId")))
                if allowed:
                    sources = [n for n in row.get("sources", []) if scope.note_readable(n)]
                    hidden = len(row.get("sources", [])) - len(sources)
                    if hidden:row["restrictedSourceCount"] = hidden
                    row["sources"] = sources
            if allowed:
                visible.append(row)
            else:
                restricted[key] += 1
        impact[key] = visible
    return dict(restricted)


def _receipt_refs_readable(scope, used):
    return isinstance(used, list) and all(
        isinstance(x,dict) and (x.get("kind") != "note" or scope.note_readable(x.get("sourceId")))
        for x in used
    )


def _public_template_refs(db,scope,unknown,stamp):
    """Nonformal imported template references; never cascade-delete them."""
    counts={}
    queries=(
        ("public_refs","SELECT node,ref FROM public_refs ORDER BY node,ref",1),
        ("public_routes","SELECT source,target FROM public_routes ORDER BY source,target",2),
        ("public_attachment_metadata","SELECT node,name,media_type FROM public_attachment_metadata ORDER BY node,name,media_type",1),
        ("public_relation_refs","SELECT source,target,kind FROM public_relation_refs ORDER BY source,target,kind",2),
    )
    if not scope.planets:return counts
    for table,query,endpoints in queries:
        if not surface.has(db,table):continue
        try:
            affected=[list(r) for r in db.execute(text(query)) if set(r[:endpoints])&scope.planets]
        except Exception as exc:
            from sqlalchemy.exc import SQLAlchemyError
            if not isinstance(exc,SQLAlchemyError):raise
            unknown["publicTemplateReferences"]+=1
            continue
        if affected:
            counts[table]=len(affected)
            stamp.append(["public-template",table,c3.digest(affected)])
    return counts


def collect(db, scope, tasks, relation_ids=(), *, operation, migrations=(), goal_ids=()):
    """Actual relevant dependency metadata plus a private CAS fingerprint.

    All source rows remain in the authoritative tables. A relation/project
    with missing current evidence is preserved as a history/needs-evidence
    dependency, never silently deleted or declared verified.
    """
    import e4_projects as e4
    import e5_progress as e5
    import echoes
    import e7_economy as wallet
    import verification
    unknown = defaultdict(int)
    restricted = defaultdict(int)
    stamp = []
    report = dict(outcomeProjects=[], assessmentReceipts=[], examinationReceipts=[],
                  buildings=[], reviews=[], growthAssets=[], growthAwards=[])
    relation_ids = set(relation_ids)
    affected_tasks = {tid: task for tid, task in tasks.items() if scope.touches(task.get("body_id"))}
    actual_migrations = {m["plotId"]: m for m in migrations}
    task_states = {}
    task_receipts = {}
    restricted_tasks=scope.restricted_tasks
    restricted_receipts=set()
    retired=set(db.scalars(text("SELECT planet_id FROM retired_planet_ids"))) if surface.has(db,"retired_planet_ids") else set()
    template_refs=_public_template_refs(db,scope,unknown,stamp)

    for pid, project, pd in _objects(db, e4.PROJECTS, f"SELECT id,snapshot FROM {e4.PROJECTS} ORDER BY id",unknown,"outcomeProjects"):
        rows = []
        artifacts = set()
        claims = set()
        if not isinstance(project.get("versions"),list) or not isinstance(project.get("items"),list):
            unknown["outcomeProjects"]+=1
            stamp.append(["project-unresolved",pid,pd])
            continue
        versions = {v["id"]: v for v in project["versions"] if isinstance(v,dict) and v.get("id")}
        found = False
        for item in project.get("items", []):
            if not isinstance(item, dict):
                unknown["projectItems"] += 1
                continue
            refs = [item.get("knowledgeId"), item.get("relatedKnowledgeId"), item.get("planetId")]
            if not (any(scope.touches(x) for x in refs) or item.get("relationId") in relation_ids or item.get("taskId") in affected_tasks):
                continue
            found = True
            tid = item.get("taskId")
            if tid in tasks:
                affected_tasks[tid] = tasks[tid]
            else:
                unknown["projectTasks"] += 1
            item_versions = item.get("versionIds") or []
            item_claims = item.get("claimIds") or []
            for vid in item_versions:
                if vid not in versions:
                    unknown["projectVersions"] += 1
                else:
                    artifacts.update(versions[vid].get("artifactVersionIds", []))
            claims.update(item_claims)
            frozen_location=item.get("planetId")
            # A deleted historical location is not a current source. Allow
            # the actual canonical item only if the old ID is an explicit
            # lifecycle tombstone and the surviving stable plot is readable.
            # A still-existing private domain is never bypassed this way.
            historical_retired=bool(frozen_location in retired and frozen_location not in scope.sky
                and item.get("knowledgeId") in scope.by_knowledge and scope.readable(item.get("knowledgeId")))
            if historical_retired:
                refs=[item.get("knowledgeId"),item.get("relatedKnowledgeId")]
            elif frozen_location and frozen_location not in scope.sky:
                unknown["projectLocations"]+=1
            if not scope.all_readable(refs) or not _task_readable(scope, tasks.get(tid)):
                restricted["projectItems"] += 1
                if tid:restricted_tasks.add(tid)
                continue
            try:
                actual = e4.view_item(db,project,item)["verification"]
            except (HTTPException, ValueError, TypeError, KeyError):
                unknown["projectEvidence"] += 1
                actual = dict(status="unknown",receiptId=None,taskRevision=None)
            detail=dict(itemId=item.get("id"),knowledgeId=item.get("knowledgeId"),relatedKnowledgeId=item.get("relatedKnowledgeId"),
                planetId=None if historical_retired else frozen_location,taskId=tid,versionIds=sorted(item_versions),claimIds=sorted(item_claims),
                receiptId=actual.get("receiptId"),status=actual["status"],taskRevision=actual.get("taskRevision"),
                action="preserved-evidence")
            if historical_retired:detail["historicalLocationState"]="retired"
            rows.append(detail)
        if not found:
            continue
        stamp.append(["project",pid,pd])
        # Read metadata only, no uploaded binary or extracted artifact parts.
        artifact_rows = {}
        if surface.has(db,"e4_artifact_versions"):
            for vid,mid,withdrawn,meta in db.execute(text(
                "SELECT version_id,artifact_id,withdrawn,meta FROM e4_artifact_versions WHERE project_id=:p ORDER BY version_id"),dict(p=pid)):
                if vid in artifacts:
                    artifact_rows[vid] = [mid,int(withdrawn),c3.digest(meta)]
        claim_rows = {}
        if surface.has(db,"e4_provenance_claims"):
            for cid,raw in db.execute(text("SELECT claim_id,data FROM e4_provenance_claims WHERE project_id=:p ORDER BY claim_id"),dict(p=pid)):
                if cid in claims:
                    claim_rows[cid] = c3.digest(raw)
        unknown["artifactVersions"] += len(artifacts - artifact_rows.keys())
        unknown["evidenceClaims"] += len(claims - claim_rows.keys())
        stamp.append(["project-evidence",pid,artifact_rows,claim_rows])
        if rows:
            visible_artifacts = {aid for row in rows for vid in row["versionIds"] if vid in versions for aid in versions[vid].get("artifactVersionIds",[]) if aid in artifact_rows}
            report["outcomeProjects"].append(dict(projectId=pid,revision=project.get("revision"),items=rows,
                artifactVersionIds=sorted(visible_artifacts),claimCount=len({cid for r in rows for cid in r["claimIds"]})))
        else:
            restricted["outcomeProjects"] += 1

    def task_visible(tid):
        return tid not in restricted_tasks and _task_readable(scope,tasks.get(tid))
    for tid,task in sorted(affected_tasks.items()):
        state = verification.load(db,tid,readonly=True)
        task_states[tid] = state
        stamp.append(["task",tid,c3.digest(task),c3.digest(state)])
        receipt_map = {}
        for h in state.get("history", []):
            for entry in [h,*(h.get("versions") or [])]:
                r = entry.get("evaluationReceipt")
                if isinstance(r,dict) and r.get("attemptId"):
                    receipt_map[r["attemptId"]] = (entry,r)
                    if r.get("id") and (not task_visible(tid) or not _receipt_refs_readable(scope,r.get("usedEvidence",[]))):
                        restricted_receipts.add(r["id"])
        task_receipts[tid] = receipt_map
    for project in report["outcomeProjects"]:
        for item in project["items"]:
            if item.get("receiptId") in restricted_receipts:
                item["receiptId"]=None
                item["restrictedReceiptCount"]=1
    if surface.has(db,"e3_evaluation_attempts"):
        for tid,attempt,status,raw in db.execute(text("SELECT task,attempt_id,status,record FROM e3_evaluation_attempts ORDER BY task,attempt_id")):
            if tid not in affected_tasks:
                continue
            stamp.append(["evaluation",tid,attempt,status,c3.digest(raw)])
            try:
                row = _json(raw)
            except (ValueError,TypeError):
                unknown["assessmentReceipts"] += 1
                continue
            h,r = task_receipts[tid].get(attempt, (None,None))
            if not task_visible(tid) or (r and not _receipt_refs_readable(scope,r.get("usedEvidence",[]))):
                restricted["assessmentReceipts"] += 1
                continue
            proof = e5.observation(db,tid,affected_tasks[tid],h) if h else None
            report["assessmentReceipts"].append(dict(taskId=tid,attemptId=attempt,receiptId=row.get("receiptId"),
                phase=row.get("phase"),status=status,criterionIndex=h.get("index") if h else None,
                taskRevision=row.get("resultRevision",row.get("expectedRevision")),
                proofState="verified-observation" if proof else "historical-record" if status=="accepted" else "not-accepted"))
    # Include real managed exams/receipts only when their frozen objectives,
    # materials or learning goal actually refer to affected identities.
    exam_papers = {}
    exam_state = {}
    goal_ids=set(goal_ids)
    def paper_scope(paper):
        targets=(paper.get("scopeTarget") or {}).get("noteIds",[])
        objectives=[r for r in paper.get("objectiveRefs",[]) if isinstance(r,dict)]
        touched=(any(scope.touches(n) for n in targets) or any(scope.touches(r.get("bodyId")) or r.get("taskId") in affected_tasks for r in objectives)
                 or paper.get("goalId") in goal_ids)
        readable=scope.all_readable([*targets,*(paper.get("scopeTarget") or {}).get("galaxyIds",[]),*[r.get("bodyId") for r in objectives]]) and all(
            not r.get("taskId") or r["taskId"] not in restricted_tasks for r in objectives)
        return touched,readable
    for uid,paper,d in _objects(db,"generated_papers","SELECT id,data FROM generated_papers ORDER BY id",unknown,"exams"):
        if not paper.get("managedE3"):
            continue
        touched,allowed=paper_scope(paper)
        if not touched:
            continue
        stamp.append(["paper",uid,d])
        exam_papers[uid] = (paper,allowed)
    if surface.has(db,"exams"):
        for uid,revision,submitted,raw in db.execute(text("SELECT id,revision,submitted,snapshot FROM exams ORDER BY id")):
            try:snapshot=_json(raw)
            except (ValueError,TypeError):
                unknown["exams"]+=1
                stamp.append(["exam-unresolved",uid,c3.digest(raw)])
                continue
            frozen=snapshot.get("paper")
            if isinstance(frozen,dict) and frozen.get("managedE3") and uid not in exam_papers:
                touched,allowed=paper_scope(frozen)
                if touched:
                    unknown["examGenerationSource"]+=1
                    exam_papers[uid]=(frozen,allowed)
            if uid not in exam_papers:
                continue
            grades=[]
            if exam_papers[uid][1]:
                for versions in snapshot.get("gradeVersions",[]):
                    for v in versions or []:
                        r=v.get("receipt") if isinstance(v,dict) else None
                        if isinstance(r,dict) and r.get("id"):grades.append(r["id"])
            exam_state[uid]=(revision,bool(submitted),sorted(set(grades)))
            stamp.append(["exam",uid,revision,submitted,c3.digest(raw)])
    if surface.has(db,"e3_exam_receipts"):
        for key,uid,phase,status,result in db.execute(text("SELECT request_key,exam_id,phase,state,result FROM e3_exam_receipts ORDER BY exam_id,request_key")):
            if uid not in exam_papers:
                continue
            stamp.append(["exam-receipt",uid,key,phase,status,c3.digest(result)])
            if not exam_papers[uid][1]:
                restricted["examinationReceipts"] += 1
                continue
            paper=exam_papers[uid][0];rev,submitted,grades=exam_state.get(uid,(None,None,[]))
            report["examinationReceipts"].append(dict(examId=uid,phase=phase,status=status,assessmentType="simulation",
                examRevision=rev,submitted=submitted,generationReceiptId=(paper.get("generationReceipt") or {}).get("id"),gradeReceiptIds=grades))

    # E5 live authority and preserved historical stage records are separate.
    buildings = e5.building_records(db)
    projected = {}
    if scope.knowledge and (surface.has(db,e5.STATE) or surface.has(db,"verification")):
        state = e5.state(db)
        stamp.append(["mastery-rules",c3.digest(state)])
        projected = {r["knowledgeId"]:r for r in e5.projections(db,scope.ctx,state)["knowledgeRows"] if r["knowledgeId"] in scope.knowledge}
    for pid in sorted(scope.related):
        p = scope.plots[pid];kid=p["knowledgeId"]
        history=buildings.get(kid,{})
        current=projected.get(kid,{})
        stamp.append(["building",kid,c3.digest(p),c3.digest(history),
                      current.get("stage"),current.get("historicalStage"),current.get("ruleVersion"),current.get("evidenceReceiptIds",[])])
        if not scope.readable(pid):
            restricted["buildings"] += 1
            continue
        receipts=current.get("evidenceReceiptIds",history.get("receiptIds",[]))
        detail=dict(knowledgeId=kid,plotId=pid,planetId=p["planetId"],
            stage=current.get("stage"),historicalStage=current.get("historicalStage",history.get("historicalStage")),
            stageRuleVersion=current.get("stageRuleVersion",history.get("stageRuleVersion")),
            receiptIds=[r for r in receipts if r not in restricted_receipts],state=current.get("currentState","not-recorded"),
            action="follows-stable-plot" if pid in actual_migrations else "hidden-while-archived" if operation=="archive" and pid in scope.selected else "preserved")
        if len(detail["receiptIds"])!=len(receipts):
            detail["restrictedReceiptCount"]=len(receipts)-len(detail["receiptIds"])
        report["buildings"].append(detail)
    if surface.has(db,e5.STAGE_EVENTS):
        for eid,kid,raw in db.execute(text(f"SELECT id,knowledge_id,record FROM {e5.STAGE_EVENTS} ORDER BY id")):
            if kid in scope.knowledge:
                stamp.append(["building-history",eid,kid,c3.digest(raw)])

    # Current E6 units plus archived historical cycles. A computed alias from
    # an actual frozen task is only used to find an existing stored cycle, not
    # to manufacture a due unit or successful review.
    unit_refs = {}
    seed_candidates={}
    for tid,task in affected_tasks.items():
        target=scope.resolve(task.get("body_id"))
        p=scope.by_knowledge.get(target) or next((p for p in scope.plots.values() if scope.resolve(p["sourceNoteId"])==target),None)
        kid=p["knowledgeId"] if p else target
        project,item=e4.bound(db,tid)
        relation=item.get("relationId") if item else None
        for ix,criterion in enumerate(task.get("criteria",[])):
            if not isinstance(criterion,dict) or not isinstance(criterion.get("standard"),str) or not isinstance(criterion.get("dimension"),str):
                continue
            keys=["relation:"+relation] if relation else ["body:"+x for x in {target,kid,task.get("body_id")} if x] or [task.get("scope","")]
            aliases=set()
            for key in keys:
                uid=echoes.identity(key,criterion["dimension"],criterion["standard"])
                unit_refs[uid]=(tid,kid,relation)
                aliases.add(uid)
            # No persisted/current cycle is created here. An archived plot
            # can have a real accepted independent seed without ever having
            # consumed a review; retain only its actual proof metadata.
            if not p or surface.active_body(p["planetId"],scope.sky) or not task_visible(tid):
                continue
            state=task_states[tid]
            if item:
                if item.get("kind")=="relation":
                    if not relation or not item.get("relatedKnowledgeId") or not scope.readable(item["relatedKnowledgeId"]):
                        continue
                    status,chosen=e4.assessment(db,tid,state,item,e4.binding(db,project["id"],item))
                    if status!="verified" or not chosen:continue
                    state=dict(state,history=[chosen[0]])
                else:
                    state=e4.eligible_history(db,tid,task,state)
                    if state is None:continue
            group=echoes.identity("relation:"+relation if relation else "body:"+kid,criterion["dimension"],criterion["standard"])
            for h in state.get("history",[]):
                if h.get("index")!=ix:continue
                proof=e5.observation(db,tid,task,h)
                if not proof or not proof.get("passed") or proof["receiptId"] in restricted_receipts:continue
                key=(e5.time_key(proof.get("at")),tid,ix)
                if key[0]<0:continue
                old=seed_candidates.get(group)
                if old is None or key<old["order"]:
                    seed_candidates[group]=dict(order=key,taskId=tid,criterionIndex=ix,knowledgeId=kid,relationId=relation,
                        receiptId=proof["receiptId"],aliases=aliases|{group}|(old["aliases"] if old else set()))
                elif old:
                    old["aliases"].update(aliases)
    active={};canonical_units={}
    if affected_tasks and surface.has(db,"verification"):
        for uid,u in echoes.units(db,readonly=True).items():
            if not (u.get("taskId") in affected_tasks or any(scope.touches(k) for k in u.get("scopeBodyIds",[])) or u.get("relationId") in relation_ids):
                continue
            active[uid]=u
            for alias in [uid,*u.get("aliases",[])]:
                unit_refs[alias]=(u.get("taskId"),u.get("knowledgeId"),u.get("relationId"))
                canonical_units[alias]=uid
    saved=defaultdict(list)
    if surface.has(db,"echo_history"):
        for uid,cycle,raw in db.execute(text("SELECT unit,cycle,evidence FROM echo_history ORDER BY seq")):
            if uid not in unit_refs:
                continue
            stamp.append(["review-history",uid,cycle,c3.digest(raw)])
            try:
                event=_json(raw)
            except (ValueError,TypeError):
                unknown["reviews"]+=1
                continue
            saved[canonical_units.get(uid,uid)].append((cycle,event))
    if surface.has(db,"e6_review_attempts"):
        for uid,attempt,status,raw in db.execute(text("SELECT unit,attempt_id,status,record FROM e6_review_attempts ORDER BY unit,attempt_id")):
            if uid in unit_refs:
                stamp.append(["review-attempt",uid,attempt,status,c3.digest(raw)])
    readable_cycles=set()
    for uid in sorted(set(active)|set(saved)):
        u=active.get(uid);tid,kid,relation=unit_refs[uid];events=saved.get(uid,[])
        if u:
            stamp.append(["review-current",uid,u.get("cycle"),u.get("revision"),u.get("sourceBinding"),u["due"].isoformat()])
        if not scope.readable(kid) or not task_visible(tid) or u and not scope.all_readable(u.get("scopeBodyIds",[])):
            restricted["reviews"]+=1
            continue
        receipts=[]
        readable_cycles.update(cycle for cycle,_ in events)
        if u:readable_cycles.add(u["cycle"])
        for _,ev in events:
            r=ev.get("evaluationReceipt")
            if isinstance(r,dict) and r.get("id") and echoes.receipt_valid(db,ev) and _receipt_refs_readable(scope,r.get("usedEvidence",[])):
                receipts.append(r["id"])
            ref=ev.get("sourceReceipt")
            if (isinstance(ref,dict) and echoes.task_credit_valid(db,ev) and isinstance(ref.get("receipt"),dict)
                    and ref["receipt"].get("id") and _receipt_refs_readable(scope,ref["receipt"].get("usedEvidence",[]))):
                receipts.append(ref["receipt"]["id"])
        last=events[-1][1] if events else {}
        report["reviews"].append(dict(unitId=uid,knowledgeId=kid,relationId=relation,cycle=u["cycle"] if u else last.get("next"),
            revision=u["revision"] if u else None,dueAt=u["due"].isoformat() if u else last.get("due"),
            historyCount=len(events),receiptIds=sorted(set(receipts)),state="current" if u else "historical-only",action="preserved"))
    for group,seed in sorted(seed_candidates.items()):
        if any(canonical_units.get(alias,alias) in active or canonical_units.get(alias,alias) in saved for alias in seed["aliases"]):
            continue
        stamp.append(["archived-review-seed",group,seed["taskId"],seed["criterionIndex"],seed["receiptId"]])
        report["reviews"].append(dict(unitId=None,seedId=seed["receiptId"],taskId=seed["taskId"],criterionIndex=seed["criterionIndex"],
            knowledgeId=seed["knowledgeId"],relationId=seed["relationId"],cycle=None,revision=None,dueAt=None,historyCount=0,
            receiptIds=[seed["receiptId"]],state="archived-seed-proof",action="preserved"))

    w=wallet.load(db)
    relevant_wallet=[]
    for placement in w.get("placements",{}).values():
        pid=placement.get("targetId")
        if pid not in scope.related:
            continue
        asset=w.get("assets",{}).get(placement.get("assetId"))
        relevant_wallet.append([placement,asset])
        if not asset:
            unknown["growthAssets"]+=1
            continue
        if not scope.readable(pid):
            restricted["growthAssets"]+=1
            continue
        m=actual_migrations.get(pid)
        report["growthAssets"].append(dict(assetId=asset["id"],placementId=placement["id"],plotId=pid,kind=asset["kind"],
            action="follows-stable-plot" if m else "hidden-while-archived" if operation=="archive" and pid in scope.selected else "preserved",
            fromPlanetId=m["fromPlanetId"] if m else scope.plots[pid]["planetId"],toPlanetId=m["toPlanetId"] if m else None))
    relevant_cycles={cycle for rows in saved.values() for cycle,_ in rows} | {u["cycle"] for u in active.values()}
    live_links=c3.link_rows(db)
    for classification,rows in (("new",w.get("awards",{})),("historical",w.get("historicalProofs",{}))):
        for lid,r in sorted(rows.items()):
            a=r.get("authority",{});tid=a.get("taskId")
            if not (tid in affected_tasks or a.get("cycle") in relevant_cycles or a.get("relationId") in relation_ids):
                continue
            relevant_wallet.append([classification,lid,r])
            edge=live_links.get(a.get("relationId"))
            if ((tid and not task_visible(tid)) or
                (a.get("cycle") and a["cycle"] not in readable_cycles) or
                (a.get("relationId") and (not edge or not scope.all_readable([edge["node"],edge["target"]])))):
                restricted["growthAwards"]+=1
                continue
            report["growthAwards"].append(dict(lineageId=lid,classification=classification,taskId=tid,ruleVersion=r.get("ruleVersion"),
                  sourceKind=r.get("sourceKind"),action="preserved-no-remint"))
    if relevant_wallet:
        stamp.append(["wallet",w.get("revision"),c3.digest(relevant_wallet)])
    report.update(publicTemplateReferences=template_refs,restrictedCounts=dict(restricted),unknown=[dict(category=k,count=v) for k,v in sorted(unknown.items()) if v],
                  preservesHistory=True,noDuplicateRewards=True)
    return report,stamp
