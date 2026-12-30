"""#125 common evaluation adapter protocol (schema/validation only).

No provider or persistence is invoked here. A trusted execution adapter supplies
measured/reserved usage; application verification transactions supply current
attempt, revision and grant state and persist one accepted receipt by CAS. CLI,
online and local transports do not acquire authority merely by emitting JSON.
"""
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

import c3_changes as c3


class ProtocolError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra='forbid', str_strip_whitespace=True, frozen=True)


Key = Annotated[str, Field(min_length=1,max_length=160)]
Digest = Annotated[str, Field(pattern=r'^[0-9a-f]{64}$')]
Text = Annotated[str, Field(min_length=1,max_length=2000)]
ProviderMode = Literal['online','local','cli']
Phase = Literal['question','grade','appeal','review']
QuestionLanguage = Literal['zh-CN','en']
AnswerMode = Literal['独立','提示后','开卷','自评']


class Provider(Strict):
    mode: ProviderMode
    runnerId: Key
    model: Key


class EvidenceRef(Strict):
    """Stable source/version and exact authorized character span, never raw text."""
    kind: Literal['note','artifact','answer','question','criterion','assessment']
    sourceId: Key
    sourceVersion: Digest
    offset: int = Field(ge=0,le=100_000_000)
    length: int = Field(ge=1,le=100_000_000)

    def contains(self, other):
        return (self.kind,self.sourceId,self.sourceVersion)==(other.kind,other.sourceId,other.sourceVersion) and self.offset<=other.offset and other.offset+other.length<=self.offset+self.length

    def key(self):
        return (self.kind,self.sourceId,self.sourceVersion,self.offset,self.length)


class Budget(Strict):
    maxCalls: int = Field(ge=1,le=100)
    maxInputChars: int = Field(ge=1,le=1_000_000)
    maxOutputTokens: int = Field(ge=1,le=1_000_000)
    timeoutSeconds: int = Field(ge=1,le=3600)
    maxFeeCents: int | None = Field(default=None,ge=0,le=100_000_000)
    allowPaid: bool = False
    allowSubscriptionQuota: bool = False


class Request(Strict):
    workspaceId: Key
    profileInstanceId: Key
    scopeId: Key
    grantId: Key
    # Immutable original authorization binding, not the mutable meter counter.
    grantRevision: int = Field(ge=0)
    attemptId: Key
    idempotencyKey: Key
    taskId: Key
    criterionIndex: int = Field(ge=0,le=10_000)
    expectedRevision: int = Field(ge=0)
    phase: Phase
    questionLanguage: QuestionLanguage | None = None
    provider: Provider
    criterionDigest: Digest
    questionId: Key | None = None
    questionDigest: Digest | None = None
    answerId: Key | None = None
    answerMode: AnswerMode | None = None
    answerDigest: Digest | None = None
    priorReceiptId: Key | None = None
    priorReceiptDigest: Digest | None = None
    evidence: list[EvidenceRef] = Field(default_factory=list,max_length=128)
    budget: Budget

    @model_validator(mode='after')
    def phase_requirements(self):
        if len({ref.key() for ref in self.evidence})!=len(self.evidence):
            raise ValueError('duplicate authorized evidence')
        def authorized(kind,source,version):
            return any(r.kind==kind and r.sourceId==source and r.sourceVersion==version for r in self.evidence)
        if not authorized('criterion',f'{self.taskId}:criterion:{self.criterionIndex}',self.criterionDigest):
            raise ValueError('exact frozen criterion must be authorized')
        if self.phase=='question':
            if any(v is not None for v in (self.questionId,self.questionDigest,self.answerId,self.answerMode,self.answerDigest,self.priorReceiptId,self.priorReceiptDigest)):
                raise ValueError('question generation is distinct from grading')
        else:
            if self.questionLanguage is not None:raise ValueError('question language only applies to new questions')
            if not all((self.questionId,self.questionDigest,self.answerId,self.answerMode,self.answerDigest)):
                raise ValueError('grade/review must bind a real question and answer')
            if not authorized('question',self.questionId,self.questionDigest):
                raise ValueError('exact question evidence must be authorized')
            if not authorized('answer',self.answerId,self.answerDigest):
                raise ValueError('exact answer evidence must be authorized')
            if self.phase=='appeal' and not (self.priorReceiptId and self.priorReceiptDigest and authorized('assessment',self.priorReceiptId,self.priorReceiptDigest)):
                raise ValueError('appeal must identify and authorize the prior receipt')
            if self.phase!='appeal' and (self.priorReceiptId or self.priorReceiptDigest):
                raise ValueError('prior receipt is for an explicit appeal')
        return self

    def binding(self):
        # Preserve the legacy digest when the optional question preference is absent.
        return c3.digest(self.model_dump(mode='json',exclude={'questionLanguage'} if self.questionLanguage is None else None))


class Identity(Strict):
    """Provider output can echo binding but cannot validate it itself."""
    requestBinding: Digest
    attemptId: Key
    taskId: Key
    criterionIndex: int = Field(ge=0,le=10_000)
    expectedRevision: int = Field(ge=0)
    usedEvidence: list[EvidenceRef] = Field(default_factory=list,max_length=128)


class QuestionResult(Identity):
    kind: Literal['question']
    question: Annotated[str,Field(min_length=1,max_length=1000)]


class GradeResult(Identity):
    kind: Literal['grade','appeal','review']
    score: int = Field(ge=0,le=4)
    reason: Text
    confidence: Literal['high','medium','low']
    criticalError: bool
    sufficient: bool

    def existing_assessment(self):
        """Exact legacy Assessment field names; no automatically claimed pass."""
        return dict(score=self.score,reason=self.reason,confidence=self.confidence,
                    critical_error=self.criticalError,sufficient=self.sufficient)


class Usage(Strict):
    """Trusted runner/transport meters or conservative reservations, not model text."""
    provider: Provider
    attemptId: Key
    requestBinding: Digest
    calls: int = Field(ge=0,le=1_000_000)
    inputChars: int = Field(ge=0,le=1_000_000_000)
    outputTokens: int = Field(ge=0,le=1_000_000_000)
    outputEstimated: bool = False
    elapsedMs: int = Field(ge=0,le=1_000_000_000)
    billing: Literal['free','paid','subscription-quota','unknown']
    feeCents: int | None = Field(default=None,ge=0,le=100_000_000)
    receiptId: Key


class LiveAttempt(Strict):
    """Authoritative transaction read; never populated from provider response."""
    workspaceId: Key
    profileInstanceId: Key
    scopeId: Key
    grantId: Key
    # Immutable original authorization binding, not the mutable meter counter.
    grantRevision: int = Field(ge=0)
    attemptId: Key
    revision: int = Field(ge=0)
    requestBinding: Digest
    state: Literal['active','paused','cancelled','failed','accepted']
    scopeActive: bool
    evidenceCurrent: bool
    acceptedDigest: Digest | None = None
    acceptedReceiptId: Key | None = None


class Decision(Strict):
    requestBinding: Digest
    usedEvidence: list[EvidenceRef] = Field(default_factory=list,max_length=128)
    action: Literal['accept','duplicate']
    resultDigest: Digest
    receiptId: Key
    assessment: dict | None = None
    question: str | None = None
    answerMode: AnswerMode | None = None


def parse_result(raw, request:Request):
    """Parse exact structured payload, not arbitrary model prose or tool wrapper."""
    schema=QuestionResult if request.phase=='question' else GradeResult
    try:
        result=schema.model_validate_json(raw) if isinstance(raw,(str,bytes,bytearray)) else schema.model_validate(raw)
    except ValueError as exc:
        raise ProtocolError('invalid-result-schema') from exc
    if result.kind!=request.phase:
        raise ProtocolError('phase-mismatch')
    return result


def _bound(request, result):
    if (result.requestBinding,result.attemptId,result.taskId,result.criterionIndex,result.expectedRevision)!=(request.binding(),request.attemptId,request.taskId,request.criterionIndex,request.expectedRevision):
        raise ProtocolError('attempt-mismatch')
    if len({r.key() for r in result.usedEvidence})!=len(result.usedEvidence):
        raise ProtocolError('duplicate-evidence')
    if any(not any(allowed.contains(ref) for allowed in request.evidence) for ref in result.usedEvidence):
        raise ProtocolError('evidence-outside-grant')
    if not any(ref.kind=='criterion' and ref.sourceId==f'{request.taskId}:criterion:{request.criterionIndex}' and ref.sourceVersion==request.criterionDigest for ref in result.usedEvidence):
        raise ProtocolError('criterion-evidence-required')
    if isinstance(result,GradeResult) and not any(ref.kind=='answer' and ref.sourceId==request.answerId and ref.sourceVersion==request.answerDigest for ref in result.usedEvidence):
        raise ProtocolError('answer-evidence-required')
    if request.phase=='appeal' and not any(ref.kind=='assessment' and ref.sourceId==request.priorReceiptId and ref.sourceVersion==request.priorReceiptDigest for ref in result.usedEvidence):
        raise ProtocolError('prior-assessment-evidence-required')


def _runner_identity(request, usage):
    if (usage.provider,usage.attemptId,usage.requestBinding)!=(request.provider,request.attemptId,request.binding()):
        raise ProtocolError('runner-identity-mismatch')


def _budget(request, usage):
    _runner_identity(request,usage)
    budget=request.budget
    if usage.calls<1 or usage.calls>budget.maxCalls or usage.inputChars>budget.maxInputChars or usage.outputTokens>budget.maxOutputTokens or usage.elapsedMs>budget.timeoutSeconds*1000:
        raise ProtocolError('budget-exceeded')
    if usage.billing in ('paid','unknown') and not budget.allowPaid:
        raise ProtocolError('paid-not-authorized')
    if usage.billing=='subscription-quota' and not budget.allowSubscriptionQuota:
        raise ProtocolError('quota-not-authorized')
    if usage.billing in ('free','subscription-quota') and usage.feeCents not in (None,0):
        raise ProtocolError('meter-inconsistent')
    if budget.maxFeeCents is not None and (usage.billing in ('paid','unknown') and usage.feeCents is None or usage.feeCents is not None and usage.feeCents>budget.maxFeeCents):
        raise ProtocolError('fee-budget-exceeded-or-unknown')


def _live_identity(request,live):
    if (live.workspaceId,live.profileInstanceId,live.scopeId,live.grantId,live.grantRevision,live.attemptId,live.requestBinding)!=(request.workspaceId,request.profileInstanceId,request.scopeId,request.grantId,request.grantRevision,request.attemptId,request.binding()) or not live.scopeActive or not live.evidenceCurrent:
        raise ProtocolError('authorization-changed')


def preflight(request:Request, reservation:Usage, live:LiveAttempt):
    """Before any provider call: check the trusted total planned reservation.

    Usage-shaped reservation is internal, not proof that calls occurred; use a
    server-reserved ID and conservative output/elapsed/fee upper bounds. Caller
    must atomically reserve shared grant counters, then record real usage later.
    """
    _live_identity(request,live)
    if live.state!='active' or live.revision!=request.expectedRevision:
        raise ProtocolError('late-or-inactive-attempt')
    _budget(request,reservation)
    return request.binding()


def decide(request:Request, raw, usage:Usage, live:LiveAttempt):
    """Pure admission decision for an atomic application-level CAS transaction.

    Caller must persist returned receipt exactly once only if `accept`; duplicate
    is a replay of the same accepted receipt, not a second grade/contribution.
    Failed/paused/cancelled/late answers are rejected; caller separately retains
    actual usage and attempt metadata even when no grade is admitted.
    """
    result=parse_result(raw,request)
    _bound(request,result)
    # Trust boundary: live is fetched by core under its DB/scope locks, not by runner.
    _live_identity(request,live)
    _runner_identity(request,usage)
    result_digest=c3.digest(result.model_dump(mode='json'))
    if live.state=='accepted':
        if live.acceptedDigest==result_digest and live.acceptedReceiptId:
            return Decision(requestBinding=request.binding(),action='duplicate',resultDigest=result_digest,receiptId=live.acceptedReceiptId)
        raise ProtocolError('attempt-already-accepted')
    if live.state!='active' or live.revision!=request.expectedRevision:
        raise ProtocolError('late-or-inactive-attempt')
    _budget(request,usage)
    return Decision(requestBinding=request.binding(),usedEvidence=result.usedEvidence,action='accept',resultDigest=result_digest,receiptId=usage.receiptId,
                    assessment=result.existing_assessment() if isinstance(result,GradeResult) else None,
                    question=result.question if isinstance(result,QuestionResult) else None,answerMode=request.answerMode)
