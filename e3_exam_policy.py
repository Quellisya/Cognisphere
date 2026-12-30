"""E3 frozen-paper policy and native result validation.

A simulation's points are not a cognitive 0..4 scale. A trusted transport echoes
the real exam/question/source binding and preserves authoritative points and keys.
No result here grants independent mastery, resources, or a formal school grade.
"""
from typing import Annotated, Literal
import re
from pydantic import BaseModel, ConfigDict, Field
from fastapi import HTTPException


class Strict(BaseModel):
    model_config=ConfigDict(strict=True,extra="forbid",str_strip_whitespace=True)


Key=Annotated[str,Field(min_length=1,max_length=160)]
Digest=Annotated[str,Field(pattern=r"^[0-9a-f]{64}$")]
Text=Annotated[str,Field(min_length=1,max_length=2000)]
Question=Annotated[str,Field(min_length=1,max_length=3000)]


class PaperPlan(Strict):
    mode: Literal["摸底卷","模拟卷"]
    scope: Annotated[str,Field(min_length=1,max_length=500)]
    kind: Literal["单选","简答","论述","计算","案例分析"]
    difficulty: Literal["基础","中等","困难"]
    minutes: int=Field(ge=1,le=600)
    points: int=Field(ge=1,le=100)
    count: int=Field(ge=1,le=50)
    materials: list[Key]=Field(default_factory=list,max_length=10)
    goal: str=Field(default="",max_length=160)
    questionLanguage:Literal["zh-CN","en"]|None=None


class Identity(Strict):
    requestBinding:Digest
    examId:Key
    revision:int=Field(ge=0)


class PaperResult(Identity):
    kind:Literal["paper"]
    questions:list[Question]=Field(min_length=1,max_length=50)
    keys:list[Literal["A","B","C","D"]]=Field(default_factory=list,max_length=50)
    modules:list[Annotated[str,Field(min_length=1,max_length=160)]]=Field(default_factory=list,max_length=50)
    objectives:list[int|None]=Field(default_factory=list,max_length=50)


class Grade(Strict):
    index:int=Field(ge=0,le=49)
    evidenceDigest:Digest
    score:int=Field(ge=0,le=100)
    basis:Text
    cause:Annotated[str,Field(max_length=100)]
    advice:Text
    confidence:Literal["high","medium","low"]
    sufficient:bool
    criticalError:bool

    def complete(self):
        return self.confidence=="high" and self.sufficient

    def grade(self):
        return dict(score=self.score,basis=self.basis,cause=self.cause,advice=self.advice,
                    confidence=self.confidence,sufficient=self.sufficient,criticalError=self.criticalError)


class GradeResult(Identity):
    kind:Literal["grade","appeal"]
    grades:list[Grade]=Field(min_length=1,max_length=50)


def require(condition,message,status=502):
    if not condition:raise HTTPException(status,message)


def _binding(result,binding,exam_id,revision):
    require((result.requestBinding,result.examId,result.revision)==(binding,exam_id,revision),
            "模型回执不匹配本次实际试卷/版本")


def paper_result(raw,binding,exam_id,plan,objectives,language=None):
    try:
        result=PaperResult.model_validate(raw)
    except ValueError:
        raise HTTPException(502,"未返回有效原生组卷回执") from None
    _binding(result,binding,exam_id,0)
    require(len(result.questions)==plan.count and len(set(result.questions))==plan.count,
            "题目数或唯一性与冻结组卷要求不一致")
    # Questions alone may not carry answers/keys/advice. In objective papers,
    # require each of the four options by label, and a separate frozen key.
    require(all("答案：" not in q and "答案:" not in q and "解析：" not in q and "解析:" not in q for q in result.questions),
            "题干包含显式答案/解析")
    if language=="zh-CN":
        require(all(re.search(r'[\u3400-\u9fff]',q) for q in result.questions),"当前试卷必须使用中文实际问题")
    if plan.kind=="单选":
        require(len(result.keys)==plan.count,"单选标答数量错误")
        require(all(all(re.search(r"(?:^|\s|[，,；;])["+option+r"][.．、:：)]",q) for option in "ABCD") for q in result.questions),"每道单选题必须明确标记四个选项")
    else:
        require(not result.keys,"非客观题不能伪造标准选项")
    require(not result.modules or len(result.modules)==plan.count,"题目模块数量错误")
    require(not result.objectives or len(result.objectives)==plan.count,"题目目标数量错误")
    require(all(i is None or 0<=i<len(objectives) for i in result.objectives),"题目目标映射超出实际冻结范围")
    return result


def grade_result(raw,binding,exam_id,revision,phase,sources,points):
    try:
        result=GradeResult.model_validate(raw)
    except ValueError:
        raise HTTPException(502,"未返回有效原生评分回执") from None
    _binding(result,binding,exam_id,revision)
    require(result.kind==phase,"评分执行阶段不匹配")
    expected={s["index"]:s for s in sources}
    require(len(result.grades)==len(expected) and {g.index for g in result.grades}==set(expected),
            "评分必须逐项对应实际题目，不能遗漏或重复")
    for g in result.grades:
        source=expected[g.index]
        require(g.evidenceDigest==source["evidenceDigest"],"评分未绑定实际答卷证据")
        require(g.score<=points,"评分超出冻结满分")
        # Blank entries should be settled deterministically by the server;
        # unreadable PDF material is never declared correct.
        require(source["answer"].strip() or source.get("pdfText","").strip()
                or g.score==0,"空白回答不得得分")
        require(not g.criticalError or g.score<points,"关键错误不得得满分")
        from verification import explanation_evidence_conflict
        require(g.score==0 or bool(source.get("pdfText","").strip()) or not explanation_evidence_conflict(source["question"],"",source["answer"]),"实际回答缺少原题要求的独立解释，不得给分")
    return result
