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


def units(db, *, readonly=False):
    if readonly and not db.dialect.has_table(db,"verification"):
        return {}
    if not readonly:
        verification.load(db, "")
    result = {}
    for task_id,snapshot,state in db.execute(text("""SELECT id,snapshot,state FROM cognitive_tasks
            JOIN verification ON id = task ORDER BY id""")):
        task=json.loads(snapshot);actual=json.loads(state)
        if task.get("e4Project"):
            import e4_projects
            actual=e4_projects.eligible_history(db,task_id,task,actual)
            if actual is None:continue
        for item in actual["history"]:
            if not item["passed"]:
                continue
            criterion = task["criteria"][item["index"]]
            body = task.get("body_id", "")
            uid = identity(("body:"+body) if body else task["scope"], **criterion)
            passed = datetime.fromisoformat(item["at"])
            if uid not in result or passed < result[uid]["passed"]:
                result[uid] = dict(id=uid, body_id=body, scope=task["scope"], **criterion,
                                   question=item["question"], core=task.get("core", False), passed=passed, stage=0,
                                   due=passed + timedelta(days=INTERVALS[0]), minutes=2)
    if not readonly:
        db.execute(text("""CREATE TABLE IF NOT EXISTS echo_history (
            seq INTEGER PRIMARY KEY, unit TEXT, cycle TEXT UNIQUE, evidence TEXT)"""))
    for unit in result.values():
        unit["cycle"] = identity(unit["id"], "cycle", unit["due"].isoformat())
    if not readonly:
        db.execute(text("""CREATE TABLE IF NOT EXISTS predictions (
            cycle TEXT PRIMARY KEY, prediction TEXT NOT NULL)"""))
    failures = {}
    for unit in result.values():
        relation = unit["dimension"] == "关联"
        unit["target"] = f'航线 · {unit["scope"]} · {unit["standard"]}' if relation else unit["scope"]
        target = unit["target"] if relation else unit["body_id"] or unit["target"]
        unit["memory"] = failures.setdefault((target, unit["dimension"]), dict(days=set(), declined=False))
    history=db.execute(text("SELECT unit, evidence FROM echo_history ORDER BY seq")) if db.dialect.has_table(db,"echo_history") else ()
    for uid, raw in history:
        if uid not in result:
            continue
        event = json.loads(raw)
        unit = result[uid]
        unit.update(stage=event["stage"], due=datetime.fromisoformat(event["due"]),
                    cycle=event["next"], last=event)
        memory = unit["memory"]
        if event["result"] == "独立正确":
            unit["passed"] = datetime.fromisoformat(event["at"])
            unit["success_stage"] = event["stage"]
            memory["days"].clear()
            memory["declined"] = False
        elif event["result"] == "关键失败" and not event["hinted"]:
            day = event.get("local_day") or datetime.fromisoformat(event["at"]).astimezone().date().isoformat()
            memory["declined"] = True
            memory["days"].add(day)
        elif event["result"] == "部分正确" and not event["hinted"] and len(memory["days"]) == 1:
            memory["days"].clear()
    have_predictions=db.dialect.has_table(db,"predictions")
    for unit in result.values():
        raw = db.scalar(text("SELECT prediction FROM predictions WHERE cycle=:cycle"), dict(cycle=unit["cycle"])) if have_predictions else None
        unit["prediction"] = json.loads(raw) if raw else None
        topic = unit["standard"] + unit["question"]
        if re.search(r"代码|函数|进程|算法|编程|程序", topic):
            form = "代码题 · 请用伪代码作答并解释关键步骤。"
        elif re.search(r"公式|计算|方程|推导|定理", topic):
            form = "公式题 · 请写出公式并说明适用条件。"
        else:
            form = "回忆卡 · 请用自己的话回答。"
        if "last" in unit:
            form += "等价变题 · 换一个具体例子说明同一原理。"
        if unit["prediction"]:
            form += unit["prediction"]["variant"]
        unit["question"] = form + unit["question"]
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
            level = 3 if len(memory["days"]) >= 2 else 2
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
        unit = current.get(uid)
        if not unit or unit["due"] > at:
            continue
        stage = min(unit["stage"] + 1, len(INTERVALS) - 1)
        days = INTERVALS[stage]
        event = dict(scope=unit["scope"], dimension=unit["dimension"], standard=unit["standard"],
                     source=source, source_id=key, question=question, answer=answer,
                     hinted=False, result="独立正确", stage=stage, days=days, at=at.isoformat(),
                     due=(at + timedelta(days=days)).isoformat(), next=str(uuid4()))
        count += db.execute(text("""INSERT INTO echo_history(unit,cycle,evidence)
            VALUES (:uid,:cycle,:raw) ON CONFLICT(cycle) DO NOTHING"""),
            dict(uid=uid, cycle=unit["cycle"], raw=json.dumps(event))).rowcount
    return count
