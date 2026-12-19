import json
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from ai import Message, complete


class Turn(BaseModel):
    revision: int
    action: Literal["ask", "answer", "skip", "end"]
    mode: Literal["独立", "提示后", "开卷", "自评"] = "独立"
    endpoint: str = ""
    model: str = ""
    answer: str = Field(default="", max_length=16000)


class Assessment(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    score: int = Field(ge=0, le=4)
    reason: str = Field(min_length=1, max_length=2000)
    confidence: Literal["high", "medium", "low"]
    critical_error: bool
    sufficient: bool


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=1000)


def load(db, uid):
    db.execute(text("""CREATE TABLE IF NOT EXISTS verification (
        task TEXT PRIMARY KEY, revision INTEGER, state TEXT)"""))
    state = db.scalar(text("SELECT state FROM verification WHERE task=:id"), dict(id=uid))
    return json.loads(state) if state else dict(revision=0, history=[], current=None, count=0)


def advance(db, uid, turn):
    snapshot = db.scalar(text("SELECT snapshot FROM cognitive_tasks WHERE id=:id"), dict(id=uid))
    if not snapshot:
        raise HTTPException(404)
    task = json.loads(snapshot)
    state = load(db, uid)
    active = state["current"]
    if turn.revision != state["revision"] or (turn.action != "end" and bool(active) != (turn.action != "ask")):
        raise HTTPException(409)

    def request(schema, prompt, **context):
        try:
            data = Message(mode="local", endpoint=turn.endpoint, model=turn.model, prompt=prompt)
            return schema.model_validate_json(complete(data, dict(task=task, **context))["reply"])
        except ValueError:
            raise HTTPException(502, "Invalid model response") from None

    history = state["history"]
    criteria = task["criteria"]
    passed = {item["index"] for item in history if item["passed"]}
    if turn.action in ("skip", "end"):
        if active:
            history.append(dict(**active, passed=False, mode="跳过", at=datetime.now(timezone.utc).isoformat()))
        state["current"] = None
        if turn.action == "end":
            state["count"] = 0
    elif active:
        if not turn.answer.strip():
            raise HTTPException(422)
        grade = request(Assessment,
            '只评指定标准与本题独立回答。自述、仅有代码或照抄不足以证明理解。缺少参考、证据或有争议时 sufficient=false。'
            '只返回 JSON { "score":0,"confidence":"high","critical_error":false,"sufficient":false,"reason":"评判依据" }。'
            '0错误，1关键错误，2部分正确，3正确充分，4深入完整。confidence 为 high/medium/low。',
            criterion=criteria[active["index"]], question=active["question"], answer=turn.answer)
        qualified = turn.mode == "独立" and grade.sufficient and grade.confidence == "high" and not grade.critical_error
        history.append(dict(**active, mode=turn.mode, answer=turn.answer, **grade.model_dump(),
                            passed=qualified and grade.score >= 3, at=datetime.now(timezone.utc).isoformat()))
        state["current"] = None
    else:
        pending = set(range(len(criteria))) - passed
        if not pending:
            raise HTTPException(409)
        weights = dict(理解=30, 应用=25, 回忆=15, 关联=15, 迁移=10, 识别=5)
        index = min(pending, key=lambda i: (sum(h["index"] == i for h in history),
                                           -weights[criteria[i]["dimension"]], i))
        question = request(Question,
            '检查成果及历史回答，围绕指定标准最关键的证据缺口提出一道新的独立核验问题，迁移须用陌生情境。'
            '不得提供答案、提示或评分细节。只返回 JSON {"question":"问题"}。',
            criterion=criteria[index], previous=history[-5:])
        if not state["count"]:
            state["limit"] = max(2, min(5, len(pending)))
        state["count"] += 1
        state["current"] = dict(index=index, question=question.question)

    if not state["current"] and state["count"] == state.get("limit"):
        state["count"] = 0
    state["revision"] += 1
    result = db.execute(text("""INSERT INTO verification VALUES (:id,:revision,:state)
        ON CONFLICT(task) DO UPDATE SET revision=:revision,state=:state WHERE revision=:old"""),
        dict(id=uid, revision=state["revision"], state=json.dumps(state), old=turn.revision))
    if not result.rowcount:
        raise HTTPException(409)
    return state
class Explanation(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    mechanism: str = Field(min_length=1, max_length=4000)
    boundary: str = Field(min_length=1, max_length=4000)
    endpoint: str
    model: str


class ComparisonGrade(Assessment):
    mechanism: bool
    boundary: bool


def assess_route(route, answer):
    prompt = (
        "分别核验学习者是否独立解释共同机制(mechanism)及差异和失效边界(boundary)。"
        "仅照抄、无关或证据不足时 sufficient=false。score 为0至4整数，3为充分，4为深入。"
        '只返回 JSON {"mechanism":false,"boundary":false,"score":0,"confidence":"high",'
        '"critical_error":false,"sufficient":false,"reason":"具体依据"}'
    )
    try:
        data = Message(mode="local", endpoint=answer.endpoint, model=answer.model, prompt=prompt)
        evidence = dict(reference=route, mechanism=answer.mechanism, boundary=answer.boundary)
        grade = ComparisonGrade.model_validate_json(complete(data, evidence)["reply"])
    except ValueError:
        raise HTTPException(502, "Invalid model response") from None
    passed = (grade.mechanism and grade.boundary and grade.sufficient and grade.score >= 3
              and grade.confidence == "high" and not grade.critical_error)
    return dict(passed=passed, reason=grade.reason, mechanism=answer.mechanism, boundary=answer.boundary)
