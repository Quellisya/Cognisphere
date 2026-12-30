import json
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import inspect, text

import echoes
from ai import Message, complete


class Plan(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    mode: Literal["摸底卷", "模拟卷"]
    scope: str = Field(min_length=1, max_length=500)
    kind: Literal["单选", "简答", "论述", "计算", "案例分析"]
    difficulty: Literal["基础", "中等", "困难"]
    minutes: int = Field(ge=1, le=600)
    points: int = Field(ge=1, le=100)
    count: int = Field(ge=1, le=50)
    endpoint: str
    model: str
    materials: list[str] = Field(max_length=10)
    goal: str


class Paper(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    questions: list[str]
    keys: list[Literal["A","B","C","D"]] = []
    modules: list[str] = []
    objectives: list[int | None] = []


def resources(db):
    if not inspect(db).has_table("resources"):
        return {}
    return dict(db.execute(text("SELECT digest, source FROM resources")).all())


def generate(db, plan):
    candidates = [u for u in echoes.units(db).values() if u["scope"] == plan.scope]
    verified = [u["standard"] for u in candidates]
    objectives = [dict(index=i, dimension=u["dimension"], standard=u["standard"])
                  for i, u in enumerate(candidates)]
    if plan.mode == "摸底卷" and not verified:
        raise HTTPException(422)
    sources = []
    for digest in plan.materials:
        body = db.scalar(text("SELECT substr(body,1,6000) FROM resources WHERE digest=:id"),
                         dict(id=digest)) if digest in resources(db) else None
        if not body:
            raise HTTPException(422)
        sources.append(body)
    goal = db.scalar(text("SELECT snapshot FROM long_goals WHERE id=:id"), dict(id=plan.goal))
    if plan.goal and not goal:
        raise HTTPException(422)
    settings = plan.model_dump(exclude={"model", "endpoint", "materials", "goal"})
    try:
        message = Message(mode="local", model=plan.model, endpoint=plan.endpoint,
                          prompt=('生成单选试卷，依据配置、目标和资料出 count 道不同题，摸底避开已通过标准。只返回 JSON {"questions":["题干含 A-D 四选项"],"keys":["A"],"modules":["所属模块"]}，题干不得提示正确项。' if plan.kind == "单选" else '依据配置、目标和资料生成试卷，严格按 count 出不同题。摸底避开已通过标准，考查剩余能力。只返回 JSON {"questions":["题干"]}，禁止答案、提示或解析。'))
        message.prompt += " JSON 增加 objectives 数组，按题序填写该题直接考查的 objectives 索引，维度或标准不符填 null。"
        reply = complete(message, dict(objectives=objectives, settings=settings, goal=goal, materials=sources, verified=verified))
        result = Paper.model_validate_json(reply["reply"])
        questions = result.questions
        if plan.kind == "单选" and len(result.keys) != plan.count:
            raise ValueError
        if result.modules and (len(result.modules) != plan.count or not all(result.modules)):
            raise ValueError
        if len(questions) != plan.count or len(set(questions)) != plan.count or any(
                not q or "答案" in q or "解析" in q for q in questions):
            raise ValueError
    except ValueError:
        raise HTTPException(502, "Invalid paper") from None
    db.execute(text("CREATE TABLE IF NOT EXISTS generated_papers (id TEXT PRIMARY KEY, data TEXT)"))
    paper = dict(id=uuid.uuid4().hex, **settings, modules=result.modules or [plan.scope]*plan.count, questions=questions, total=plan.count * plan.points)
    if len(result.objectives) == plan.count:
        paper["targets"] = [candidates[i]["id"] if i is not None and 0 <= i < len(candidates) else None
                            for i in result.objectives]
    db.execute(text("INSERT INTO generated_papers VALUES(:id,:data)"), dict(id=paper["id"], data=json.dumps(dict(**paper, keys=result.keys))))
    return paper

import time
import uuid


class Draft(BaseModel):
    answers: list[str]
    marked: list[bool]
    submit: bool = False
    revision: int


def _ensure_exams(db):
    db.execute(text("""CREATE TABLE IF NOT EXISTS exams (
        id TEXT PRIMARY KEY, snapshot TEXT NOT NULL, deadline REAL NOT NULL,
        submitted INTEGER DEFAULT 0, revision INTEGER DEFAULT 0)"""))


def _exam_row(db, uid):
    if not db.dialect.has_table(db, "exams"):
        raise HTTPException(404)
    row = db.execute(text("SELECT * FROM exams WHERE id=:id"), dict(id=uid)).mappings().first()
    if not row:
        raise HTTPException(404)
    return row


def _view(row):
    payload = json.loads(row["snapshot"])
    return graded(dict(**payload, id=row["id"], deadline=row["deadline"],
                       submitted=bool(row["submitted"]), revision=row["revision"],
                       expired=not row["submitted"] and row["deadline"] <= time.time()))


def exam(db, uid):
    """Read-only actual exam; a GET never executes a submission or reward."""
    return _view(_exam_row(db, uid))


def attempts(db, *, include_managed=False):
    if not db.dialect.has_table(db, "exams"):
        return []
    rows = [_view(row) for row in db.execute(text("SELECT * FROM exams ORDER BY rowid DESC")).mappings()]
    return rows if include_managed else [row for row in rows if not row['paper'].get('managedE3')]


def _guard_managed(snapshot, managed):
    if bool(snapshot.get("paper", snapshot).get("managedE3")) != bool(managed):
        raise HTTPException(409, "该试卷需使用对应版本的考试工作台")


def start(db, paper, *, managed=False):
    _guard_managed(paper, managed)
    _ensure_exams(db)
    size = len(paper["questions"])
    paper = dict(paper)
    snapshot = dict(keys=paper.pop("keys", []), paper=paper, answers=[""]*size, marked=[False]*size)
    db.execute(text("INSERT OR IGNORE INTO exams(id,snapshot,deadline) VALUES(:id,:data,:end)"),
               dict(id=paper["id"], data=json.dumps(snapshot), end=time.time()+60*paper["minutes"]))
    return exam(db, paper["id"])


def settle_legacy_credit(db, key):
    """Keep legacy credit behavior only at actual explicit write transitions.
    Managed E3 exams are simulations; a full mark is not a new independent
    verification receipt, and never directly credits an echo.
    """
    row = _exam_row(db, key)
    snapshot = json.loads(row["snapshot"])
    if snapshot["paper"].get("managedE3") or not row["submitted"] or "credited" in snapshot:
        return
    result = _view(row)
    targets = result["paper"].get("targets")
    if not targets or not result.get("grades"):
        return
    at = snapshot.get("submitted_at", row["deadline"])
    items = [(uid, question, answer) for uid, question, answer, grade in zip(
        targets, result["paper"]["questions"], result["answers"], result["grades"])
        if uid and answer.strip() and grade["score"] == result["paper"]["points"]]
    snapshot["credited"] = echoes.credit(db, items, at, "考试", key)
    db.execute(text("UPDATE exams SET snapshot=:data WHERE id=:id AND revision=:rev"),
               dict(data=json.dumps(snapshot), id=key, rev=row["revision"]))


def save(db, key, draft, *, managed=False):
    row = _exam_row(db, key)
    snapshot = json.loads(row["snapshot"])
    _guard_managed(snapshot, managed)
    if row["submitted"]:
        return _view(row)
    if draft.revision != row["revision"]:
        raise HTTPException(409, "试卷版本已变化，请重新载入原保存版本")
    if not len(draft.answers) == len(draft.marked) == len(snapshot["answers"]):
        raise HTTPException(422)
    if any(not isinstance(a, str) or len(a)>16000 for a in draft.answers):
        raise HTTPException(422, "单题回答过长")
    now = time.time()
    expired = now >= row["deadline"]
    if expired:
        # Explicit reconcile of a deadline uses the already frozen saved answers;
        # never incorporates a stale client's late edits.
        snapshot["submitted_at"] = row["deadline"]
    else:
        snapshot.update(answers=draft.answers, marked=draft.marked)
        if draft.submit:
            snapshot["submitted_at"] = now
    done = draft.submit or expired
    changed = db.execute(text("""UPDATE exams SET snapshot=:data, submitted=:done,
        revision=revision+1 WHERE id=:id AND submitted=0 AND revision=:revision"""),
        dict(data=json.dumps(snapshot), done=done, id=key, revision=draft.revision))
    if not changed.rowcount:
        raise HTTPException(409, "试卷版本已变化")
    if done and not managed:
        settle_legacy_credit(db, key)
    return exam(db, key)


def graded(exam):
    keys = exam.pop("keys", [])
    if exam["submitted"] and exam["paper"]["kind"] == "单选":
        exam["grades"] = []
        for answer, key in zip(exam["answers"], keys):
            correct = answer.strip().upper() == key
            exam["grades"].append(dict(
                score=exam["paper"]["points"] if correct else 0,
                basis=f"标准选项 {key}，忽略首尾空格和大小写，完全匹配得满分",
                cause="" if correct else ("选项判断有误" if answer.strip() else "漏答"),
                advice="尝试变式题" if correct else "复盘各选项并独立重做"))
    return exam

class Diagnosis(BaseModel):
    causes: list[str]
    confirm: bool


def diagnose(db, key, data):
    _guard_managed(json.loads(_exam_row(db,key)["snapshot"]), False)
    from datetime import date, timedelta
    exam = next((a for a in attempts(db) if a["id"] == key and a["submitted"]), None)
    if not exam or not exam.get("grades") or len(data.causes) != len(exam["grades"]):
        raise HTTPException(409)
    paper = exam["paper"]
    items = []
    for i, grade in enumerate(exam["grades"]):
        if grade["score"] < paper["points"]:
            cause = data.causes[i].strip()
            if not cause or len(cause) > 100:
                raise HTTPException(422)
            items.append(f"第{i+1}题 · {cause}")
    if not items:
        raise HTTPException(422)
    snapshot = json.loads(db.scalar(text("SELECT snapshot FROM exams WHERE id=:id"), dict(id=key)))
    snapshot["causes"] = data.causes
    if data.confirm and not snapshot.get("planned"):
        goal = dict(types=["考试"], scope=paper["scope"], deadline=str(date.today()+timedelta(days=7)),
                    budget="每天 15 分钟", outcome="错题专项 · 独立重做并解释错因："+"、".join(items)[:1950])
        db.execute(text("INSERT INTO long_goals VALUES (:id,:data)"), dict(id=uuid.uuid4().hex, data=json.dumps(goal)))
        snapshot["planned"] = True
    db.execute(text("UPDATE exams SET snapshot=:data WHERE id=:id"), dict(id=key, data=json.dumps(snapshot)))
    return exam(db,key)


class ModelRequest(BaseModel):
    endpoint: str
    model: str


class Grade(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_min_length=1)
    score: int = Field(ge=0, strict=True)
    basis: str
    cause: str = Field(max_length=100)
    advice: str


class Report(BaseModel):
    grades: list[Grade]


def mark(db, key, data):
    _guard_managed(json.loads(_exam_row(db,key)["snapshot"]), False)
    raw = db.scalar(text("SELECT snapshot FROM exams WHERE id=:id AND submitted=1"), dict(id=key))
    if not raw:
        raise HTTPException(409)
    snapshot = json.loads(raw)
    paper = snapshot["paper"]
    if paper["kind"] == "单选" or "grades" in snapshot:
        raise HTTPException(409)
    try:
        message = Message(mode="local", endpoint=data.endpoint, model=data.model,
                          prompt='按题序逐题批改，满分为 points，空白零分。仅返回 JSON {"grades":[{"score":整数,"basis":"判分依据","cause":"错因或无","advice":"建议"}]}')
        reply = complete(message, dict(paper=paper, answers=snapshot["answers"]))
        report = Report.model_validate_json(reply["reply"])
        if len(report.grades) != len(snapshot["answers"]) or any(
                g.score > paper["points"] or (not a.strip() and g.score)
                for a, g in zip(snapshot["answers"], report.grades)):
            raise ValueError
    except ValueError:
        raise HTTPException(502) from None
    snapshot.update(report.model_dump())
    saved = db.execute(text("UPDATE exams SET snapshot=:data,revision=revision+1 WHERE id=:id AND snapshot=:raw"),
               dict(id=key, data=json.dumps(snapshot), raw=raw))
    if not saved.rowcount:raise HTTPException(409,"评分版本已变化")
    settle_legacy_credit(db,key)
    return exam(db,key)
