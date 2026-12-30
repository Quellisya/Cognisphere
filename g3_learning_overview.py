"""Read-only, workspace-scoped learning and construction dashboard for G3.

These are observations of the existing domain, not new growth or reward rules.
No fuzzy joins, model calls, database writes, or guessed prosperity scores.
"""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import json

from fastapi import APIRouter, HTTPException
from sqlalchemy import text

import echoes
import notes
import surface_layout as surface


RECENT_DAYS = 7
DUE_LIMIT = 5
TASK_LIMIT = 20
KNOWLEDGE_LIMIT = 8

def _empty_review():
    return dict(knownUnits=0, due=0, overdue=0, latestReviewAt=None, nextDueAt=None)


def _load_rows(db, table, sql):
    return db.execute(text(sql)) if surface.has(db, table) else ()


def _timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value)
        return stamp.astimezone(timezone.utc) if stamp.tzinfo else None
    except ValueError:
        return None


def _within(value, start, end):
    stamp = _timestamp(value)
    return stamp is not None and start <= stamp <= end


def _qualified(item, criterion_count):
    # Exactly surface_layout.independent_tasks / verification.Assessment's
    # established independent gate; self-assessment or mere reading is not mastery.
    index = item.get("index")
    return (type(index) is int and 0 <= index < criterion_count
            and item.get("passed") is True and item.get("mode") == "独立"
            and item.get("confidence") == "high" and item.get("sufficient") is True
            and item.get("critical_error") is False and item.get("score") in (3, 4))


def _context(db, root):
    # Reuse authoritative stable identities and source/existence parsing, but
    # don't build a relationship graph or expose note text in this DTO.
    raw = db.scalar(text("SELECT data FROM sky WHERE id=1")) if surface.has(db, "sky") else None
    bodies = {b["id"]: b for b in json.loads(raw or "[]")}
    return dict(workspaceId=db.scalar(text("SELECT id FROM workspaces")), bodies=bodies,
                layout=surface.rows(db), aliases=surface.aliases(db),
                notes={uid: note for uid, (_, note) in notes.scan(root / "knowledge").items()})


def _read_task_evidence(db):
    # One transaction-local pass; never retained or published as a cache.
    # Keep verification membership separate from the synthetic empty state
    # used for a task with no current verification row.
    query = ("SELECT t.id,t.snapshot,v.state,v.task FROM cognitive_tasks t LEFT JOIN verification v "
             "ON t.id=v.task ORDER BY t.id" if surface.has(db, "verification") else
             "SELECT id,snapshot,NULL,NULL FROM cognitive_tasks ORDER BY id")
    for task_id, raw, value, verified_task in _load_rows(db, "cognitive_tasks", query):
        task = json.loads(raw)
        verified = verified_task is not None
        state = json.loads(value) if verified else {"history": [], "current": None}
        if task.get("e4Project"):
            import e4_projects
            state=e4_projects.eligible_history(db,task_id,task,state)
            if state is None:continue
        yield task_id, task, state, verified


def _task_records(db, context, active_ids, archived_ids, start, end, *, formal=None):
    tasks, recent_answers, recent_passed = [], 0, 0
    for task_id, task, state, verified in _read_task_evidence(db):
        if formal is not None and verified:
            surface.add_independent_task(formal, context, task_id, task, state)
        body_id = surface.resolve(task.get("body_id") or "", context["aliases"])
        criteria = task.get("criteria", [])
        qualified = set()
        qualified_at = []
        for item in state.get("history", []):
            # A revised assessment is still the same answer record, never count
            # its historical versions as new attempts or artificial activity.
            if "score" in item and isinstance(item.get("answer"), str) and _within(item.get("at"), start, end):
                recent_answers += 1
                if _qualified(item, len(criteria)):
                    recent_passed += 1
            if _qualified(item, len(criteria)):
                qualified.add(item["index"])
                ts = _timestamp(item.get("at"))
                if ts is not None:
                    qualified_at.append(ts)
        completed = bool(criteria) and len(qualified) == len(criteria)
        active = body_id not in archived_ids or body_id in active_ids
        missing = [dict(dimension=c["dimension"], standard=c["standard"]) for i, c in enumerate(criteria) if i not in qualified]
        tasks.append(dict(id=task_id, bodyId=body_id, scope=task.get("scope", ""), active=active,
                          criterionCount=len(criteria), qualifiedCriteria=len(qualified),
                          remainingCriteria=len(missing), missingCriteria=missing,
                          currentQuestionPending=bool(state.get("current")), completed=completed,
                          recentlyCompleted=bool(completed and qualified_at and start <= max(qualified_at) <= end),
                          confirmedAt=max(qualified_at).isoformat() if completed and qualified_at else None))
    return tasks, recent_answers, recent_passed


def _plan(db, root, day):
    raw = db.scalar(text("SELECT snapshot FROM planner WHERE id=1")) if surface.has(db, "planner") else None
    plan=json.loads(raw or "{}")
    rows=plan.get("tasks", [])
    if plan.get("e1"):
        import e1_schedule
        _,_,current,gs,reviews,finished=e1_schedule.current(db,root)
        rows=[t for t in e1_schedule.overlay(current,reviews,finished,gs)["tasks"] if t.get("status") not in ("inactive","unavailable")]
    today = [task for task in rows if task.get("day") == day]
    due = [task for task in rows if not task.get("done") and isinstance(task.get("day"), str) and task["day"] <= day]
    return dict(total=len(today), done=sum(bool(task.get("done")) for task in today), due=len(due),
                overdue=sum(task["day"] < day for task in due), minutesDue=sum(task["minutes"] for task in due))


def _contribution_count(db, start, end):
    # Match contributions.events without setup() (which would create tables).
    records = [dict(id=uid, **json.loads(raw)) for uid, raw in _load_rows(db, "contributions", "SELECT id,event FROM contributions")]
    superseded = {e["correction"]["original"] for e in records if "correction" in e}
    return sum(e["id"] not in superseded and _within(e.get("at"), start, end) for e in records)


def _reviews(db, context, mappings, archived_ids, start, end, review_units=None):
    recent, correct = 0, 0
    for row in _load_rows(db, "echo_history", "SELECT evidence FROM echo_history"):
        e = json.loads(row[0])
        if _within(e.get("at"), start, end):
            # Modern E6 evidence is counted only from an authenticated immutable
            # receipt; historic legacy review events remain historical.
            if e.get("evaluationReceipt") and not echoes.receipt_valid(db,e):continue
            recent += 1
            correct += int(e.get("result") == "独立正确")
    due, future, review_stats = [], 0, {}
    local_day = end.astimezone().date()
    from e6_reviews import read_settings,current_policy
    settings=read_settings(db)
    for unit in (echoes.units(db,readonly=True) if review_units is None else review_units).values():
        ref = surface.resolve(unit.get("body_id") or "", context["aliases"])
        matches = mappings.get(unit.get("knowledgeId") or ref, [])
        if ref in archived_ids and not matches:
            continue
        # Multiple projections of the same ID are not duplicate knowledge.
        # A non-knowledge or ambiguously mapped review remains a valid review
        # unit but is not falsely attached to a plot by its title/wording.
        knowledge_ids = {p["knowledgeId"] for p in matches}
        target = min(matches, key=lambda p: p["id"]) if len(knowledge_ids) == 1 else None
        is_overdue = unit["due"].astimezone().date() < local_day
        planet=target["planetId"] if target else None
        ancestors=[];seen=set();parent=planet
        while parent and parent not in seen and parent in context["bodies"]:
            seen.add(parent);body=context["bodies"][parent]
            if body.get("kind")=="星系":ancestors.append(parent)
            parent=body.get("parent")
        cfg=current_policy(settings,planet,sorted(ancestors))
        paused=cfg["frequency"]=="暂停" or cfg["intent"]=="仅收录"
        if target:
            stats = review_stats.setdefault(target["knowledgeId"], _empty_review())
            stats["knownUnits"] += 1
            stats["due"] += int(unit["due"] <= end)
            stats["overdue"] += int(is_overdue)
            prior_due = _timestamp(stats["nextDueAt"])
            if prior_due is None or unit["due"] < prior_due:
                stats["nextDueAt"] = unit["due"].isoformat()
            at = _timestamp(unit.get("last", {}).get("at"))
            prior = _timestamp(stats["latestReviewAt"])
            if at is not None and (prior is None or at > prior):
                stats["latestReviewAt"] = at.isoformat()
        if paused:continue  # not an active queue item; raw knowledge risk above is retained
        if unit["due"] > end:
            future += 1
            continue
        due.append(dict(id=unit["id"], knowledgeId=target["knowledgeId"] if target else None,
                        plotId=target["id"] if target else None, scope=unit["scope"], dimension=unit["dimension"],
                        standard=unit["standard"], due=unit["due"].isoformat(), overdue=is_overdue, action="open-review"))
    due.sort(key=lambda d: (d["due"], d["id"]))
    return dict(reviewEvents=recent, independentCorrectReviews=correct,
                reviewDueCount=len(due), overdueReviewCount=sum(d["overdue"] for d in due),
                upcomingReviewCount=future, dueReviews=due[:DUE_LIMIT], overdueDefinition="prior-local-day"), review_stats


def overview(db, root, plot_id=None, now=None, *, compact_context=None, review_units=None, include_plan=True, target_sink=None):
    end = now or datetime.now(timezone.utc)
    start = end - timedelta(days=RECENT_DAYS)
    c = _context(db,root) if compact_context is None else compact_context
    # The ordinary local reader retains archived history, while active learning
    # and construction exclude archived/deleted bodies, including ancestors.
    live_bodies = {uid for uid in c["bodies"] if surface.active_body(uid, c["bodies"])}
    active_ids = set(live_bodies)
    archived_ids = set(c["bodies"]) - live_bodies
    # Active identity membership depends on the canonical plot/source, not
    # verification state. Resolve it first, then consume each assessment once.
    for entry in c["layout"]:
        refs = {entry["knowledgeId"], surface.resolve(entry["sourceNoteId"], c["aliases"])}
        (active_ids if entry["planetId"] in live_bodies else archived_ids).update(refs)
    formal = {}
    tasks, answers, passed = _task_records(db, c, active_ids, archived_ids, start, end, formal=formal)
    groups = defaultdict(list)
    mappings = defaultdict(list)
    for entry in c["layout"]:
        # Keep validation of even archived records, as the legacy projection
        # rejected malformed secondary references rather than hiding them.
        p = surface.decorate(entry, c, formal)
        if entry["planetId"] not in live_bodies:
            continue
        refs = {p["knowledgeId"], p["noteId"]}
        groups[p["knowledgeId"]].append(p)
        if not p["sourceMissing"]:
            for ref in refs:
                mappings[ref].append(p)
    model = dict(knowledge=len(groups), plots=sum(len(g) for g in groups.values()),
                 districts=len({(p["planetId"], p["districtId"]) for g in groups.values() for p in g if p.get("districtId")}),
                 pending=0, construction=0, uncertain=0)
    states = {}
    for kid, entries in groups.items():
        if any(p["sourceMissing"] for p in entries):
            stage = "source-missing"
        elif all(p["status"] == "unlocked" and p["stage"] == 1 and p["evidenceTaskIds"] for p in entries):
            stage = "unlocked"
        elif all(p["status"] == "pending" and p["stage"] == 0 and not p["evidenceTaskIds"] for p in entries):
            stage = "pending"
        else:
            stage = "uncertain"
        states[kid] = stage
        model[{"pending": "pending", "unlocked": "construction"}.get(stage, "uncertain")] += 1
    model.update(missingIndependentUnlocks=model["pending"], completionThreshold=None,
                 townThreshold=None, resourceBalance=None)
    active_tasks = [task for task in tasks if task["active"]]
    tasks_by_body = defaultdict(list)
    for task in active_tasks:
        tasks_by_body[task["bodyId"]].append(task)
    def tasks_for(p):
        matched = {t["id"]: t for k in {p["knowledgeId"], p["noteId"]} for t in tasks_by_body.get(k, ())}
        return sorted(matched.values(), key=lambda t: (t["completed"], not t["currentQuestionPending"], t["remainingCriteria"], t["id"]))
    reviews, review_stats = _reviews(db, c, mappings, archived_ids - active_ids, start, end,review_units)
    learning = dict(recentDays=RECENT_DAYS, recentWindowStart=start.isoformat(), verificationAnswers=answers,
                    independentPassedAnswers=passed, activeTaskCount=sum(not t["completed"] for t in active_tasks),
                    completedVerifiedTaskCount=sum(t["completed"] for t in active_tasks),
                    recentCompletedVerifiedTasks=sum(t["recentlyCompleted"] for t in active_tasks),
                    dailyPlan=_plan(db,root,end.astimezone().date().isoformat()) if include_plan else None,
                    recentContributionEvents=_contribution_count(db, start, end),
                    **reviews)
    all_plots = [p for entries in groups.values() for p in entries]
    if plot_id is not None:
        selected = next((p for p in all_plots if p["id"] == plot_id), None)
        if selected is None:
            raise HTTPException(404, "活动知识地块不存在或已归档")
    else:
        rank = {"pending": 0, "unlocked": 1, "source-missing": 2, "uncertain": 3}
        selected = min(all_plots, key=lambda p: (rank[states[p["knowledgeId"]]], p["name"], p["id"]), default=None)
    def describe(selected):
        state = states[selected["knowledgeId"]]
        matches = tasks_for(selected)
        qualified = len(set(selected["evidenceTaskIds"]))
        unresolved = state in ("source-missing", "uncertain")
        action = ("review-source" if unresolved else "follow-construction" if state == "unlocked" else
                  "open-verification" if matches else "create-verification")
        target = dict(plotId=selected["id"], knowledgeId=selected["knowledgeId"], noteId=selected["noteId"],
                      name=selected["name"], planetId=selected["planetId"], state=state,
                      requiredIndependentTaskCount=None if unresolved else 1,
                      qualifiedTaskCount=None if unresolved else qualified,
                      remainingIndependentTasks=None if unresolved else max(0, 1-qualified),
                      verificationTaskCount=len(matches), verificationTasks=[{k: t[k] for k in
                         ("id", "scope", "criterionCount", "qualifiedCriteria", "remainingCriteria", "missingCriteria", "currentQuestionPending")} for t in matches[:TASK_LIMIT]],
                      review=review_stats.get(selected["knowledgeId"], _empty_review()),
                      nextAction=action)
        return target
    target = describe(selected) if selected else None
    if target_sink is not None:
        for plot in all_plots:
            target_sink(describe(plot))
    # Confirmed current evidence is not a fabricated permanent city stage event.
    # Take one actual recent verified task per active knowledge, not one per reference.
    recent_evidence = []
    seen = set()
    for task in sorted((t for t in active_tasks if t["recentlyCompleted"]), key=lambda t: (t["confirmedAt"], t["id"]), reverse=True):
        matches = mappings.get(task["bodyId"], [])
        if len({p["knowledgeId"] for p in matches}) != 1:
            continue
        p = min(matches, key=lambda p: p["id"])
        if p["knowledgeId"] in seen or states[p["knowledgeId"]] != "unlocked":
            continue
        seen.add(p["knowledgeId"])
        recent_evidence.append(dict(taskId=task["id"], knowledgeId=p["knowledgeId"], plotId=p["id"],
                                    name=p["name"], planetId=p["planetId"], confirmedAt=task["confirmedAt"]))
    model.update(recentVerifiedEvidence=recent_evidence[:5], recordedStageEvents=None)
    # Lightweight first-fold collection, one exact formal knowledge per row.
    # Overdue review beats pending construction; unavailable review mappings
    # stay absent, never infer dates/scores from title or unrelated tasks.
    def row_rank(p):
        r = review_stats.get(p["knowledgeId"], _empty_review())
        state = states[p["knowledgeId"]]
        return (0 if r["overdue"] else 1 if r["due"] else 2 if state == "pending" else 3 if state == "unlocked" else 4,
                r["nextDueAt"] or "9999", p["name"], p["id"])
    representatives = [min(entries, key=lambda p: p["id"]) for entries in groups.values()]
    knowledge_rows = []
    for p in sorted(representatives, key=row_rank)[:KNOWLEDGE_LIMIT]:
        state = states[p["knowledgeId"]]; matches = tasks_for(p)
        r = review_stats.get(p["knowledgeId"], _empty_review())
        unresolved = state in ("source-missing", "uncertain")
        knowledge_rows.append(dict(knowledgeId=p["knowledgeId"], plotId=p["id"], noteId=p["noteId"],
            name=p["name"], planetId=p["planetId"], state=state,
            qualifiedTaskCount=None if unresolved else len(set(p["evidenceTaskIds"])),
            remainingCriteria=matches[0]["remainingCriteria"] if matches and not unresolved else None,
            taskId=matches[0]["id"] if matches and not unresolved else None,
            nextDueAt=r["nextDueAt"], overdue=r["overdue"] > 0 if r["knownUnits"] else None,
            review=r, officialScore=None))
    total = model["pending"] + model["construction"]
    # Same local-owner catalogue as /api/v1/notes, deduplicated exactly
    # like indexNotes. Never send note text or aliases in this summary.
    canonical_notes = sum(1 for uid in c["notes"] if uid not in c["aliases"])
    return dict(workspaceId=c["workspaceId"], asOf=end.isoformat(), localNoteCount=canonical_notes, growth=model, learning=learning,
                target=target, prosperity=dict(verifiedKnowledge=model["construction"], totalKnowledge=total,
                    verifiedShare=model["construction"]/total if total else None, excludedUncertain=model["uncertain"], officialScore=None,
                    knowledgeRows=knowledge_rows, knowledgeRowsTotal=len(representatives)))


def router(active_workspace, database):
    api = APIRouter(prefix="/api/v2/learning-overview")

    @api.get("")
    def read(path: str, plotId: str | None = None):
        # Existing same-host local-owner read semantics, required explicit path
        # and same notes lock as surface/navigation. No API-mutation route.
        with notes.lock:
            root = active_workspace(path)
            with database(root).begin() as db:
                return overview(db, root, plotId)

    return api
