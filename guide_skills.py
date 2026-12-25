"""Versioned internal skill declarations; no arbitrary command or write tools.

C1 exposes only one native, read-only capability to inspect the selected
Skill's requested scope and confirmation contract. Declaring the future
business capabilities does not execute, grant access, or approve anything.
"""
import json
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel,ConfigDict,Field
from sqlalchemy import text

CATALOG=(
    dict(id="inspect_scope",name="检查任务范围",description="读取本次明确选择的 Skill 能力与确认要求；不读取笔记，不建图。",confirmation="none",availableInC1=True),
    dict(id="create_planet",name="创建星球",description="C4 正式星球需经用户显式选择、领域预览及确认；原生调用仅草拟。",confirmation="required",availableInC1=False,availableInC4=True),
    dict(id="create_knowledge",name="收录知识",description="C4 显式建域仅批准已选闭包，收录后待核验，未选仍为候选。",confirmation="required",availableInC1=False,availableInC4=True),
    dict(id="create_relation",name="建立关系",description="正式关系需依据及两端权限确认；C3 原生调用只起草关系提案，不会提交。",confirmation="required",availableInC1=False,availableInC3=True),
    dict(id="analyze_candidates",name="分支分析候选",description="C5 只读子任务使用明确批准的原始片段，输出待确认候选和依据，不提交。",confirmation="none",availableInC1=False,availableInC5=True),
    dict(id="draft_learning_plan",name="草拟学习计划",description="学习计划须经预算、目标及锁定项校验；C1 尚不开放执行。",confirmation="required",availableInC1=False),
)
BY_CAPABILITY={item["id"]:item for item in CATALOG}
BUILTINS=(
    dict(id="builtin:domain",name="课程建域",version=1,instructions="明确课程范围，区分已有知识与新增候选，整理章节、概念及关系；先生成差异预览，等待用户确认。未核验仅待建。不要自动生成 AI 笔记。",capabilities=["inspect_scope","create_planet","create_knowledge","create_relation"],builtin=True),
    dict(id="builtin:analysis",name="章节与类比分析",version=1,instructions="按获准原文片段分解章节、概念、操作和类比；说明每项理由、依赖、依据及缺口。不同同名对象须明确选择，不提交或计分。",capabilities=["inspect_scope","analyze_candidates"],builtin=True),
    dict(id="builtin:study-plan",name="学习计划",version=1,instructions="先澄清考试或实践目标、可投入时间和既有知识，草拟候选复习范围；不得改动锁定计划或自动提交。",capabilities=["inspect_scope","draft_learning_plan"],builtin=True),
)


class Copy(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True,strict=True)
    path:str
    sourceId:str=Field(min_length=1,max_length=160)
    name:str=Field(min_length=1,max_length=80)


class Edit(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True,strict=True)
    path:str
    name:str=Field(min_length=1,max_length=80)
    instructions:str=Field(min_length=1,max_length=12000)
    capabilities:list[str]=Field(max_length=len(CATALOG))
    expectedVersion:int=Field(ge=1)


def private(db):
    if not db.dialect.has_table(db,"guide_skills"):
        return []
    return [json.loads(raw) for raw in db.scalars(text("SELECT record FROM guide_skills ORDER BY rowid"))]


def registry(db):
    return dict(skills=[*BUILTINS,*private(db)],capabilities=list(CATALOG))


def find(db,uid):
    result=next((skill for skill in (*BUILTINS,*private(db)) if skill["id"]==uid),None)
    if result is None:
        raise HTTPException(404,"Skill 不存在或不属于本工作区")
    return result


def unique_name(db,name,except_id=None):
    if any(s["name"].casefold()==name.casefold() and s["id"]!=except_id for s in (*BUILTINS,*private(db))):
        raise HTTPException(409,"Skill 名称已存在")


def write(db,record):
    db.execute(text("CREATE TABLE IF NOT EXISTS guide_skills(id TEXT PRIMARY KEY,record TEXT NOT NULL)"))
    db.execute(text("INSERT OR REPLACE INTO guide_skills VALUES(:id,:record)"),dict(id=record["id"],record=json.dumps(record,ensure_ascii=False)))
    return record


def copy(db,data):
    db.exec_driver_sql("BEGIN IMMEDIATE")
    source=find(db,data.sourceId)
    unique_name(db,data.name)
    if len(private(db))>=100:
        raise HTTPException(409,"本工作区私有 Skill 已达上限")
    return write(db,dict(id=str(uuid4()),name=data.name,version=1,instructions=source["instructions"],capabilities=list(source["capabilities"]),builtin=False,baseId=source.get("baseId",source["id"])))


def edit(db,uid,data):
    db.exec_driver_sql("BEGIN IMMEDIATE")
    prior=find(db,uid)
    if prior["builtin"]:
        raise HTTPException(403,"内置 Skill 不可编辑；先复制为私有 Skill")
    if prior["version"]!=data.expectedVersion:
        raise HTTPException(409,"Skill 版本已变化，请重新读取")
    unique_name(db,data.name,uid)
    if len(set(data.capabilities))!=len(data.capabilities) or not set(data.capabilities)<=BY_CAPABILITY.keys():
        raise HTTPException(422,"只能声明产品注册的能力，不能添加任意工具")
    updated=dict(prior,name=data.name,instructions=data.instructions,capabilities=data.capabilities)
    if updated==prior:
        return prior
    return write(db,dict(updated,version=prior["version"]+1))


def selected(db,uid,version):
    skill=find(db,uid)
    if skill["version"]!=version:
        raise HTTPException(409,"Skill 版本已变化，请重新加载")
    if "inspect_scope" not in skill["capabilities"]:
        raise HTTPException(409,"此 Skill 没有 C1 可加载的只读能力")
    return skill


def tool_definition():
    return {"type":"function","function":{"name":"inspect_scope","description":"检查用户提供的任务范围与已声明能力的确认约束。只读，不创建任何实体。",
            "parameters":{"type":"object","properties":{"scope":{"type":"string","minLength":1,"maxLength":500}},"required":["scope"],"additionalProperties":False}}}


def receipt(skill,scope,call_id):
    return dict(callId=call_id,tool="inspect_scope",status="preview-only",confirmationRequired=True,
        skillId=skill["id"],skillVersion=skill["version"],scope=scope,
        declaredCapabilities=[dict(BY_CAPABILITY[c]) for c in skill["capabilities"]],
        writesPerformed=0,message="本阶段仅返回能力声明与确认契约；不会读取资料、创建知识、建立关系或提交计划。")
