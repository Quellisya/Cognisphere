import json
import re
import secrets
import unicodedata
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from pydantic import BaseModel, Field
from uuid import uuid4, NAMESPACE_URL, uuid5

from sqlalchemy import text

import verification
import contributions

INTERVALS = (1, 3, 7, 14, 30, 60, 120, 180)


def identity(scope, dimension, standard):
    # Paraphrased questions share a frozen learning objective.
    objective = re.sub(r"^(请)?(解释|说明|阐述|描述)", "", standard.strip()).rstrip("。！？?")
    parts = [unicodedata.normalize("NFKC", x).casefold().strip()
             for x in (scope, dimension, objective or standard)]
    return str(uuid5(NAMESPACE_URL, json.dumps(parts)))


def receipt_valid(db,event):
    """Only the immutable accepted E6 record can authenticate a new review."""
    import c3_changes as c3
    receipt=event.get("evaluationReceipt")
    if not isinstance(receipt,dict) or not db.dialect.has_table(db,"e6_review_attempts"):return False
    raw=db.scalar(text("SELECT record FROM e6_review_attempts WHERE attempt_id=:id AND status='accepted'"),
                  dict(id=receipt.get("attemptId")))
    if not raw:return False
    record=json.loads(raw)
    return bool(record.get("receiptId")==receipt.get("id") and record.get("resultDigest")==receipt.get("resultDigest")
                and record.get("eventDigest")==c3.digest(event))


def task_credit_valid(db,event):
    """Exact existing independently adjudicated E3/E4 result, not a paper mark."""
    import e5_progress
    import e4_projects
    ref=event.get("sourceReceipt")
    if not isinstance(ref,dict):return False
    uid=ref.get("taskId")
    raw=db.scalar(text("SELECT snapshot FROM cognitive_tasks WHERE id=:t"),dict(t=uid))
    if not raw:return False
    task=json.loads(raw);state=verification.load(db,uid,readonly=True)
    if task.get("e4Project"):
        state=e4_projects.eligible_history(db,uid,task,state)
        if state is None:return False
    for h in state.get("history",[]):
        if h.get("index")!=ref.get("criterionIndex") or h.get("passed") is not True or h.get("evaluationReceipt")!=ref.get("receipt") or h.get("answer")!=event.get("answer") or h.get("question")!=event.get("question"):continue
        proof=e5_progress.observation(db,uid,task,h)
        if proof and proof.get("passed"):return True
    return False


def _root(db):
    from pathlib import Path
    root=db.info.get("workspace_root")
    if root:return Path(root)
    filename=getattr(db.engine.url,"database",None)
    if filename and filename!=":memory:":
        parent=Path(filename).parent
        for candidate in (parent,parent.parent):
            if (candidate/"universe.json").is_file():return candidate
    return None


def units(db, *, readonly=False, compact_records=None, compact_links=None):
    """Canonical criterion cycles; preserve existing aliases/history without duplicate due units."""
    import surface_layout as surface
    import c3_changes as c3
    import e6_review_policy as policy
    import e4_projects
    import e5_progress
    if not readonly:
        verification.load(db, "")
        db.execute(text("CREATE TABLE IF NOT EXISTS echo_history (seq INTEGER PRIMARY KEY, unit TEXT, cycle TEXT UNIQUE, evidence TEXT)"))
        db.execute(text("CREATE TABLE IF NOT EXISTS predictions (cycle TEXT PRIMARY KEY, prediction TEXT NOT NULL)"))
    if not all(db.dialect.has_table(db,t) for t in ("verification","cognitive_tasks")):return {}
    redirects=surface.aliases(db);layout=surface.rows(db)
    plots={p["knowledgeId"]:p for p in layout};by_note=surface.primary_index(layout,redirects)
    root=_root(db);edges=None;records=None
    sky=__import__("library_api").bodies(db)
    if compact_records is not None:
        if not readonly or root is None:raise ValueError("compact review requires read-only workspace")
        records=compact_records
    elif root:
        import notes
        records=notes.scan(root/"knowledge")
    def canon(body):
        b=surface.resolve(body or "",redirects);p=plots.get(b) or by_note.get(b)
        return p["knowledgeId"] if p else b
    history=list(db.execute(text("SELECT unit,cycle,evidence FROM echo_history ORDER BY seq"))) if db.dialect.has_table(db,"echo_history") else []
    grouped={};legacy_ids={}
    for task_id,snapshot,state in db.execute(text("SELECT id,snapshot,state FROM cognitive_tasks JOIN verification ON id=task ORDER BY id")):
        task=json.loads(snapshot);actual=json.loads(state)
        body=task.get("body_id") or "";canonical=canon(body);relation=None;other=None
        if task.get("e4Project"):
            if compact_records is not None and compact_links is None:raise ValueError("compact E4 source authority unavailable")
            project,item=e4_projects.bound(db,task_id)
            if item and item["kind"]=="relation":
                relation=item.get("relationId");other=canon(item.get("relatedKnowledgeId"))
                if not relation or not canonical or not other or not root or canonical not in plots or other not in plots:continue
                if edges is None:
                    edges={r["id"]:r for r in (compact_links if compact_links is not None else c3.effective_links(db,records or {},aliases=set(redirects)))}
                edge=edges.get(relation)
                if not edge or edge["kind"]=="投影" or canon(edge["node"])!=canonical or canon(edge["target"])!=other:continue
                status,chosen=e4_projects.assessment(db,task_id,actual,item,e4_projects.binding(db,project["id"],item))
                if status!="verified" or not chosen:continue
                actual=dict(actual,history=[chosen[0]])
            else:
                actual=e4_projects.eligible_history(db,task_id,task,actual)
                if actual is None:continue
        for item in actual.get("history",[]):
            if item.get("passed") is not True or item.get("mode")!="独立" or item.get("confidence")!="high" or item.get("sufficient") is not True or item.get("critical_error") is not False:continue
            ix=item.get("index")
            if type(ix) is not int or not 0<=ix<len(task.get("criteria",[])):continue
            criterion=task["criteria"][ix]
            proof=e5_progress.observation(db,task_id,task,item) if item.get("evaluationReceipt") else None
            if item.get("evaluationReceipt") and not proof:continue
            if canonical in plots and root:
                p=plots[canonical]
                if not surface.active_body(p["planetId"],sky) or surface.resolve(p["sourceNoteId"],redirects) not in (records or {}):continue
            legacy=identity(("body:"+body) if body else task["scope"],**criterion)
            group=identity(("relation:"+relation) if relation else ("body:"+canonical) if canonical else task["scope"],**criterion)
            # Relation evidence cannot consume a knowledge criterion's historical cycle.
            ids=grouped.setdefault(group,[])
            try:passed=datetime.fromisoformat(item["at"])
            except (ValueError,TypeError):continue
            if passed.tzinfo is None:continue
            ids.append(dict(group=group,legacy=group if relation else legacy,body_id=canonical,scope=task["scope"],**criterion,
                question=item["question"],core=bool(task.get("core")),passed=passed,taskId=task_id,criterionIndex=ix,
                relationId=relation,scopeBodyIds=[canonical,other] if relation else [canonical] if canonical else [],
                sourceBinding=c3.digest([task_id,criterion,item.get("evaluationReceipt") or [item.get("at"),item["question"]],relation,canonical,other]),
                proofReceiptId=proof["receiptId"] if proof else None,legacyProof=not bool(proof)))
    result={};aliasmap={}
    for group,seeds in grouped.items():
        seeds.sort(key=lambda x:(x["passed"],x["taskId"],x["criterionIndex"]))
        first=seeds[0];aliases=set([group]+[x["legacy"] for x in seeds])
        # Preserve an existing historical unit ID instead of creating an
        # additional due cycle after an explicit formal note/plot rehome.
        old=next((u for u,_,_ in history if u in aliases),None)
        uid=old or first["legacy"]
        if uid in result:continue
        for x in aliases:aliasmap[x]=uid
        due=first["passed"]+timedelta(days=INTERVALS[0])
        unit={k:v for k,v in first.items() if k not in ("group","legacy")}
        unit.update(id=uid,knowledgeId=first["body_id"] if first["body_id"] in plots else None,aliases=sorted(aliases-{uid}),
                    sourceBindings=sorted({x["sourceBinding"] for x in seeds}),hasModernProof=any(not x["legacyProof"] for x in seeds),stage=0,due=due,minutes=2,success_stage=0,
                    cycle=identity(uid,"cycle",due.isoformat()),history=[],revision=0)
        unit["sourceBinding"]=c3.digest(unit["sourceBindings"])
        exact_criterion=dict(dimension=first["dimension"],standard=first["standard"])
        unit["approvedVariants"]=[dict(question=x["question"],receiptId=x["proofReceiptId"],criterionDigest=c3.digest(exact_criterion),confirmed=True)
            for x in seeds if x["proofReceiptId"] and dict(dimension=x["dimension"],standard=x["standard"])==exact_criterion]
        unit["target"]=("关系 · "+unit["scope"]+" · "+unit["standard"]) if unit["relationId"] else unit["scope"]
        result[uid]=unit
    for old,cycle,raw in history:
        uid=aliasmap.get(old,old);unit=result.get(uid)
        if not unit:continue
        event=json.loads(raw);receipt=event.get("evaluationReceipt")
        invalid=(bool(receipt) and not receipt_valid(db,event)) or (bool(event.get("sourceReceipt")) and not task_credit_valid(db,event))
        if invalid:
            # The old cycle was already consumed. Never reuse its UNIQUE key
            # or treat withdrawn proof as successful current retention. Keep
            # the historical marker and open a deterministic recheck cycle.
            unit["history"].append(dict(cycle=cycle,unitId=uid,at=event["at"] if isinstance(event.get("at"),str) else unit["passed"].isoformat(),result="历史依据失效·待核验",
                outcome="invalid-source",measured=False,verifiedReceipt=False,sourceVerified=False,
                consumesCycle=False,rewardEligible=False,reason="对应结构化回执或成果来源不再有效"))
            unit["revision"]+=1
            unit["cycle"]=policy.next_cycle_id(uid,cycle+":invalid-proof",unit["due"])
            continue
        actual=dict(event,cycle=cycle,unitId=uid)
        if receipt:actual["verifiedReceipt"]=True
        elif event.get("sourceReceipt"):actual["sourceVerified"]=True
        else:actual["legacy"]=True
        unit["history"].append(actual);unit["revision"]+=1
        try:unit.update(stage=event["stage"],due=datetime.fromisoformat(event["due"]),cycle=event["next"],last=actual)
        except (KeyError,ValueError,TypeError):continue
        if event.get("result")=="独立正确" and not event.get("hinted"):
            unit["passed"]=datetime.fromisoformat(event["at"]);unit["success_stage"]=event["stage"]
    predictions=db.dialect.has_table(db,"predictions")
    attempts=db.dialect.has_table(db,"e6_review_attempts")
    for unit in result.values():
        raw=db.scalar(text("SELECT prediction FROM predictions WHERE cycle=:cycle"),dict(cycle=unit["cycle"])) if predictions else None
        unit["prediction"]=json.loads(raw) if raw else None
        # Every admitted non-consuming measurement and explicit prediction
        # changes the snapshot revision, but wall time never does.
        if attempts:
            for raw, in db.execute(text("SELECT record FROM e6_review_attempts WHERE unit=:u AND status='accepted'"),dict(u=unit["id"])):
                record=json.loads(raw)
                if not record.get("event",{}).get("consumesCycle"):unit["revision"]+=1
        if predictions:
            past={h["cycle"] for h in unit["history"]}
            if unit["prediction"]:past.add(unit["cycle"])
            unit["revision"]+=sum(1 for cycle in past if db.scalar(text("SELECT 1 FROM predictions WHERE cycle=:c"),dict(c=cycle)))
        mem=policy.memory_state(unit["history"]);unit["memory"]=dict(days=set(mem["consecutiveFailureDays"]),declined=mem["declined"],requiresRelearn=mem["requiresRelearn"])
        criterion=dict(dimension=unit["dimension"],standard=unit["standard"])
        last_question=unit.get("last",{}).get("question")
        alternatives=[x for x in unit.pop("approvedVariants") if x["question"]!=last_question]
        variant=policy.variant_question(unit["cycle"],criterion,unit["question"],alternatives)
        if variant["question"]==last_question:
            for offset in range(1,18):
                other=policy.variant_question(unit["cycle"]+":variant:"+str(offset),criterion,unit["question"],alternatives)
                if other["question"]!=last_question:
                    variant=dict(other,variantId=c3.digest([unit["cycle"],criterion,other["question"]]));break
        unit["question"]=variant["question"];unit["variant"]=variant
    return result


def credibility(db):
    groups = {}
    for raw, in db.execute(text("SELECT evidence FROM echo_history ORDER BY seq")):
        event = json.loads(raw)
        if "match" not in event:
            continue
        key = event["scope"], event["dimension"]
        stats = groups.setdefault(key, dict(scope=key[0], dimension=key[1], hits=0, total=0, misses=0))
        stats["total"] += 1
        stats["hits"] += int(event["match"])
        stats["misses"] = 0 if event["match"] else stats["misses"] + 1
    for stats in groups.values():
        n = stats["total"]
        level = sum(n >= minimum and stats["hits"] * 100 >= percent * n
                    for minimum, percent in [(10, 80), (30, 90), (60, 95)])
        stats["level"] = max(0, level - stats["misses"] // 2)
    return groups


class Prediction(BaseModel):
    cycle: str
    independent: bool


def predict(db, uid, turn):
    import e6_reviews
    e6_reviews.guard_legacy(db,uid)
    unit = units(db).get(uid)
    if not unit or unit["cycle"] != turn.cycle or unit["due"] > datetime.now(timezone.utc):
        raise HTTPException(409)
    stats = credibility(db).get((unit["scope"], unit["dimension"]))
    sampled = not stats or stats["level"] < 3 or secrets.randbelow(2) == 0
    variant = secrets.choice(["从一个常见误区出发，纠正后回答：", "用新的应用场景举例回答：",
                              "先给出结论，再用具体步骤验证："])
    prediction = dict(trusted=bool(stats and stats["level"] >= 2), independent=turn.independent, sampled=sampled,
                      variant=("抽查变题 · " if sampled else "常规核验 · ") + variant)
    saved = db.execute(text("""INSERT INTO predictions VALUES (:cycle,:raw)
        ON CONFLICT(cycle) DO NOTHING"""), dict(cycle=turn.cycle, raw=json.dumps(prediction)))
    if not saved.rowcount:
        raise HTTPException(409)
    return queue(db)


def queue(db):
    now = datetime.now(timezone.utc)
    due, future = [], []
    states = {}
    for unit in units(db).values():
        days = (now - unit["passed"]).total_seconds() / 86400
        retention = 0.85 ** (days / INTERVALS[unit.get("success_stage", 0)])
        risk = 0 if retention >= .85 else 1 if retention >= .65 else 2 if retention >= .40 else 3
        memory = unit.pop("memory")
        level = int(unit["due"] <= now)
        if memory["declined"]:
            level = 3 if memory.get("requiresRelearn") or len(memory["days"]) >= 2 else 2
        state = states.setdefault(unit["target"], dict(level=0, items=[]))
        state["level"] = max(state["level"], level)
        state["items"].append(dict(id=unit["id"], body_id=unit["body_id"], scope=unit["scope"], content=len(unit["standard"]), dimension=unit["dimension"], risk=risk, result=unit.get("last", {}).get("result"),
                                   due=unit["due"] <= now, level=level))
        if unit["due"] > now:
            future.append(unit["due"])
            continue
        # Importance and prerequisite value default to neutral before annotation.
        unit["priority"] = .45 * (1 - retention) + .25 * .5 + .20 * .5
        date = unit["due"]
        unit["dates"] = [date.date()]
        for interval in INTERVALS[unit["stage"] + 1:]:
            date += timedelta(days=interval)
            unit["dates"].append(date.date())
        due.append(unit)
    due.sort(key=lambda u: (-u["priority"], u["due"], u["id"]))
    return dict(states=states, trust=list(credibility(db).values()), future=len(future), upcoming=min(future, default=None), due=due, intervals=INTERVALS)


class Review(BaseModel):
    cycle: str
    answer: str = Field(min_length=1, max_length=16000)
    hinted: bool = False
    endpoint: str
    model: str


def review(db, uid, turn):
    import e6_reviews
    e6_reviews.guard_legacy(db,uid)
    unit = units(db).get(uid)
    if not unit or unit["cycle"] != turn.cycle or unit["due"] > datetime.now(timezone.utc):
        raise HTTPException(409)
    if not turn.answer.strip():
        raise HTTPException(422)
    prompt = ('根据标准评估本题回答，0无法回忆，1关键错误，2部分正确，3正确，4深入。'
              'reason 给出纠错与再学习建议。仅返回 JSON '
              '{"score":0,"confidence":"high","critical_error":false,"sufficient":true,"reason":"依据"}')
    data = verification.Message(mode="local", endpoint=turn.endpoint, model=turn.model, prompt=prompt)
    evidence = {k: unit[k] for k in ("scope", "dimension", "standard", "question")}
    evidence.update(answer=turn.answer, hinted=turn.hinted)
    try:
        grade = verification.Assessment.model_validate_json(verification.complete(data, evidence)["reply"])
    except ValueError:
        raise HTTPException(502) from None
    if not grade.sufficient or grade.confidence != "high":
        raise HTTPException(422)
    stage = unit["stage"]
    if grade.critical_error or grade.score < 2:
        result, stage = "关键失败", 0
    elif grade.score == 2:
        result = "部分正确"
    elif turn.hinted:
        result, stage = "提示后正确", max(0, stage - 1)
    else:
        result, stage = "独立正确", min(stage + 1, len(INTERVALS) - 1)
    days = INTERVALS[stage]
    if result == "部分正确":
        days = (days + 1) // 2
    now = datetime.now(timezone.utc)
    event = dict(**evidence, **grade.model_dump(), result=result, stage=stage, days=days,
                 local_day=now.astimezone().date().isoformat(),
                 at=now.isoformat(), due=(now + timedelta(days=days)).isoformat(), next=str(uuid4()))
    prediction = unit["prediction"]
    if prediction and prediction["sampled"] and not turn.hinted:
        event["match"] = prediction["independent"] == (result == "独立正确")
    saved = db.execute(text("""INSERT INTO echo_history(unit,cycle,evidence)
        VALUES (:uid,:cycle,:raw) ON CONFLICT(cycle) DO NOTHING"""),
        dict(uid=uid, cycle=turn.cycle, raw=json.dumps(event)))
    if not saved.rowcount:
        raise HTTPException(409)
    if result == "独立正确":
        contributions.retention(db, unit, event)
    return dict(event=event, queue=queue(db))


def credit(db, items, timestamp, source, key):
    """Only independently passed evidence can advance an already due cycle."""
    at = datetime.fromtimestamp(timestamp, timezone.utc)
    current = units(db)
    count = 0
    for uid, question, answer in items:
        unit = current.get(uid) or next((u for u in current.values() if uid in u.get("aliases", [])),None)
        if not unit or unit["due"] > at:
            continue
        source_receipt=None
        if source=="实践":
            raw=db.scalar(text("SELECT snapshot FROM cognitive_tasks WHERE id=:t"),dict(t=key))
            if raw:
                task=json.loads(raw);state=verification.load(db,key,readonly=True)
                for h in state.get("history",[]):
                    ix=h.get("index");receipt=h.get("evaluationReceipt")
                    if (type(ix) is int and 0<=ix<len(task["criteria"]) and isinstance(receipt,dict) and
                        h.get("passed") is True and h.get("mode")=="独立" and h.get("confidence")=="high" and h.get("sufficient") is True
                        and h.get("critical_error") is False and task["criteria"][ix]==dict(dimension=unit["dimension"],standard=unit["standard"])
                        and h.get("question")==question and h.get("answer")==answer):
                        # E3 calls this from its actual accepted-commit
                        # transaction before marking the same receipt accepted.
                        # Read projections verify that record and current proof.
                        source_receipt=dict(taskId=key,criterionIndex=ix,receipt=receipt)
                        break
        if unit.get("hasModernProof") and source_receipt is None:continue
        stage = min(unit["stage"] + 1, len(INTERVALS) - 1)
        days = INTERVALS[stage]
        event = dict(scope=unit["scope"], dimension=unit["dimension"], standard=unit["standard"],
                     source=source, source_id=key, question=question, answer=answer,mode="独立",
                     local_day=at.astimezone().date().isoformat(),hinted=False, result="独立正确", stage=stage, days=days, at=at.isoformat(),
                     due=(at + timedelta(days=days)).isoformat(), next=str(uuid4()))
        if source_receipt:event["sourceReceipt"]=source_receipt
        count += db.execute(text("""INSERT INTO echo_history(unit,cycle,evidence)
            VALUES (:uid,:cycle,:raw) ON CONFLICT(cycle) DO NOTHING"""),
            dict(uid=unit["id"], cycle=unit["cycle"], raw=json.dumps(event))).rowcount
    return count
