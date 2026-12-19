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
    kind: Literal["简答", "论述", "计算", "案例分析"]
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


def resources(db):
    if not inspect(db).has_table("resources"):
        return {}
    return dict(db.execute(text("SELECT digest, source FROM resources")).all())


def generate(db, plan):
    verified = [u["standard"] for u in echoes.units(db).values() if u["scope"] == plan.scope]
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
                          prompt='依据配置、目标和资料生成试卷，严格按 count 出不同题。摸底避开已通过标准，考查剩余能力。只返回 JSON {"questions":["题干"]}，禁止答案、提示或解析。')
        reply = complete(message, dict(settings=settings, goal=goal, materials=sources, verified=verified))
        questions = Paper.model_validate_json(reply["reply"]).questions
        if len(questions) != plan.count or len(set(questions)) != plan.count or any(
                not q or "答案" in q or "解析" in q for q in questions):
            raise ValueError
    except ValueError:
        raise HTTPException(502, "Invalid paper") from None
    return dict(**settings, questions=questions, total=plan.count * plan.points)
