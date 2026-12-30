"""CLI #125 adapter; only E3 trusted application callbacks can authorize/finalize."""
from threading import Event
from time import monotonic
from typing import Literal
from uuid import uuid4
import json
from pydantic import Field
import evaluation_protocol as protocol
import evaluation_provider as native
import c3_changes as c3
import guide_scopes,guide_api,library_api as library,notes,s10_grants
from cli_evaluation_transport import StructuredCli,TransportFailure
from cli_runner import Fault
from fastapi import HTTPException

RUNNERS={'codex':'codex-cli-evaluation-v1','claude':'claude-cli-evaluation-v1'}

class Plan(protocol.Strict):
    provider:Literal['codex','claude']
    model:protocol.Key
    galaxyIds:list[protocol.Key]=Field(max_length=100)
    noteIds:list[protocol.Key]=Field(default_factory=list,max_length=128)
    attemptId:protocol.Key
    idempotencyKey:protocol.Key
    taskId:protocol.Key
    criterionIndex:int=Field(ge=0,le=10000)
    expectedRevision:int=Field(ge=0)
    phase:protocol.Phase
    questionLanguage:protocol.QuestionLanguage|None=None
    criterionDigest:protocol.Digest
    questionId:protocol.Key|None=None
    questionDigest:protocol.Digest|None=None
    answerId:protocol.Key|None=None
    answerMode:protocol.AnswerMode|None=None
    answerDigest:protocol.Digest|None=None
    priorReceiptId:protocol.Key|None=None
    priorReceiptDigest:protocol.Digest|None=None
    evidence:list[protocol.EvidenceRef]=Field(max_length=128)
    budget:protocol.Budget
    ttlSeconds:int=Field(default=600,ge=30,le=3600)

class Service(native.Service):
    def __init__(self,home,active_workspace,database,grants,providers=None):
        super().__init__(home,active_workspace,database,grants)
        self.transport=StructuredCli(providers)

    def _provider(self,request):
        for provider,runner in RUNNERS.items():
            if request.provider.mode=='cli' and request.provider.runnerId==runner:return provider
        raise native.EvaluationFailure(422,'Invalid CLI evaluation provider')

    def authorize(self,path,plan:Plan):
        """Trusted E3 UI acceptance callback. No public arbitrary evaluator source.
        E3 must persist this exact returned Request/attempt before first dispatch.
        """
        b=plan.budget
        native._need(b.allowPaid and b.allowSubscriptionQuota and b.maxFeeCents is None and b.maxCalls==1 and 100<=b.maxInputChars<=500000 and b.maxOutputTokens<=200000,422,'Explicit unknown external usage and one bounded task required')
        native._need(set(plan.noteIds)=={r.sourceId for r in plan.evidence if r.kind=='note'},403,'Exact original note consent required')
        if plan.phase=='review':
            native._need(not plan.noteIds and len(plan.evidence)==3 and {r.kind for r in plan.evidence}=={'criterion','question','answer'},403,'Review permits only frozen criterion, current question and answer')
        try:self.transport.prepare(plan.provider,plan.model)
        except Fault as exc:raise native.EvaluationFailure(409,str(exc)) from None
        root=self.active_workspace(path);identity=guide_api.profile_id(root)
        with notes.lock,library.LOCK,guide_api.LOCK,guide_scopes.LOCK,self.grants.lock,self.lock:
            profile=guide_api.load_profile(self.home,identity)
            workspace,instance=native._profile_instance(root,identity)
            with self.database(root).begin() as db:
                ctx=library.context(self.home,root,db)
                gids=set(plan.galaxyIds)
                native._need(all(library.policy_for(ctx['policy'],gids).values()),403,'Scope does not permit sharing')
                native._need(all(uid in ctx['records'] and uid not in ctx['aliases'] and set(library.info(ctx,uid)['galaxyIds'])<=gids for uid in plan.noteIds),403,'Requested note outside complete scope')
                transport=plan.provider+'-cli'
                scope=guide_scopes.create(guide_scopes.ScopeRequest(path=path,label='Explicit CLI evaluation',galaxyIds=plan.galaxyIds,
                    noteIds=plan.noteIds,maxCalls=1,maxInputChars=b.maxInputChars),identity,profile,ctx,transport=transport)
                sid=scope['id'];grant=None
                try:
                    grant=self.grants.create_cli(s10_grants.Create(path=path,scopeId=sid,purpose='task',maxCalls=1,maxInputChars=b.maxInputChars,
                        maxOutputTokens=b.maxOutputTokens,maxFeeCents=None,ttlSeconds=plan.ttlSeconds,allowPaid=True,capabilities=['learning-eval']),
                        identity,profile,ctx,transport=transport,model=plan.model,goal='evaluation')
                    request=protocol.Request(workspaceId=workspace,profileInstanceId=instance,scopeId=sid,grantId=grant['id'],grantRevision=grant['version'],
                        provider=protocol.Provider(mode='cli',runnerId=RUNNERS[plan.provider],model=plan.model),
                        **plan.model_dump(exclude={'provider','model','galaxyIds','noteIds','ttlSeconds'},mode='json'))
                    self.grants.rows[grant['id']]['cliEvaluationBinding']=request.binding()
                    native._target_scope(db,ctx,request,identity,profile)
                    self.active_workspace(path)
                    return request
                except Exception:
                    guide_scopes.cancel(sid,identity,profile,ctx)
                    if grant:self.grants.rows[grant['id']]['revoked']=True
                    raise

    def _identity(self,path,request):
        root=self.active_workspace(path);identity=guide_api.profile_id(root)
        native._need(native._profile_instance(root,identity)==(request.workspaceId,request.profileInstanceId),409,'Evaluation workspace changed')
        profile=guide_api.load_profile(self.home,identity)
        return root,identity,profile,None,None

    def _scope_grant(self,request,identity,profile,ctx,*,initial):
        provider=self._provider(request)
        scope=self.grants.validate_scope(request.scopeId,identity,profile,ctx,transport=provider+'-cli')
        grant=self.grants.guard(request.grantId,identity,profile,ctx['policy']['revision'],request.scopeId,'learning-eval',transport=provider+'-cli',model=request.provider.model)
        native._need(grant.get('cliGoal')=='evaluation' and grant.get('cliEvaluationBinding')==request.binding()
            and grant['purpose']=='task' and grant['version']==request.grantRevision+(0 if initial else 1),409,'CLI evaluation grant binding changed')
        native._need(all(set(library.info(ctx,r.sourceId)['galaxyIds'])<=set(scope['galaxyIds']) for r in request.evidence if r.kind=='note' and r.sourceId in ctx['records']),403,'Original note scope changed')
        return scope,grant

    def _reserve_cli(self,path,request,load_attempt,cancelled):
        b=request.budget
        native._need(b.allowPaid and b.allowSubscriptionQuota and b.maxFeeCents is None and b.maxCalls==1,422,'Unknown CLI usage requires explicit consent')
        with notes.lock,library.LOCK,guide_api.LOCK,guide_scopes.LOCK,self.grants.lock,self.lock:
            root,identity,profile,_,_=self._identity(path,request)
            native._need(not native._cancelled(cancelled),409,'Evaluation cancelled')
            with self.database(root).begin() as db:
                db.exec_driver_sql('BEGIN')
                ctx=library.context(self.home,root,db)
                scope,grant=self._scope_grant(request,identity,profile,ctx,initial=True)
                live,fragments,fingerprint,_=self._resolve(db,root,ctx,request,identity,profile,load_attempt)
                payload=native._payload(request,fragments,min(grant['outputPerCall'],b.maxOutputTokens))
                body=dict(requestBinding=request.binding(),attemptId=request.attemptId,taskId=request.taskId,criterionIndex=request.criterionIndex,
                          expectedRevision=request.expectedRevision,kind=request.phase,answerMode=request.answerMode,evidence=fragments,
                          guidance=payload['messages'][0]['content'])
                if request.questionLanguage is not None:body['questionLanguage']=request.questionLanguage
                native._need(len(json.dumps(body,ensure_ascii=False))<=120000,422,'Evaluation evidence exceeds CLI transport limit')
                cost=self.transport.cost(body);cap=min(grant['outputPerCall'],b.maxOutputTokens)
                native._need(scope['calls']<scope['maxCalls'] and scope['chars']+cost<=scope['maxInputChars'] and grant['calls']<grant['maxCalls'] and
                    grant['inputChars']+cost<=grant['maxInputChars'] and grant['outputTokens']+cap<=grant['maxOutputTokens'],429,'Evaluation budget exhausted')
                reservation=protocol.Usage(provider=request.provider,attemptId=request.attemptId,requestBinding=request.binding(),calls=1,inputChars=cost,
                    outputTokens=cap,outputEstimated=True,elapsedMs=0,billing='unknown',feeCents=None,receiptId=str(uuid4()))
                protocol.preflight(request,reservation,live)
                now=monotonic();attempt=(identity,request.attemptId)
                for k,v in list(self.attempts.items()):
                    if now>=v[0]:self.attempts.pop(k,None);self.acceptable.pop(k,None)
                native._need(attempt not in self.attempts and len(self.attempts)<native.MAX_ATTEMPTS,409,'Attempt already dispatched or limit reached')
                native._need(not native._cancelled(cancelled),409,'Evaluation cancelled before admission')
                scope['calls']+=1;scope['chars']+=cost
                grant['calls']+=1;grant['inputChars']+=cost;grant['outputTokens']+=cap;grant['version']+=1;grant['feeUnknown']=True
                self.attempts[attempt]=(grant['deadline']+3600,request.binding())
                self.active_workspace(path)
                admission=native.Admission(identity,fingerprint,tuple(ctx['membershipEpoch']),
                    {'transport':self._provider(request)+'-cli','scopeChangeRevision':scope.get('changeRevision',0)},
                    reservation.receiptId,min(now+b.timeoutSeconds,grant['deadline']))
                return body,reservation,admission

    def _live(self,path,request,admission,load_attempt,cancelled,*,db=None):
        root,identity,profile,_,_=self._identity(path,request)
        native._need(identity==admission.profileId and not native._cancelled(cancelled) and monotonic()<admission.deadline,409,'Evaluation cancelled or expired')
        def current(conn):
            ctx=library.context(self.home,root,conn)
            native._need(tuple(ctx['membershipEpoch'])==admission.membershipEpoch,409,'Membership changed')
            scope,_=self._scope_grant(request,identity,profile,ctx,initial=False)
            native._need(scope.get('changeRevision',0)==admission.scopeAdmission['scopeChangeRevision'],409,'Scope changed')
            live,_,fingerprint,_=self._resolve(conn,root,ctx,request,identity,profile,load_attempt)
            native._need(fingerprint==admission.sourceFingerprint,409,'Evaluation evidence changed')
            self.active_workspace(path);return live
        if db is not None:return current(db)
        with self.database(root).begin() as conn:
            conn.exec_driver_sql('BEGIN');return current(conn)

    def evaluate(self,path,request,load_attempt,*,cancelled:Event|None=None,material_grant=None,material_purpose=None):
        native._need(isinstance(request,protocol.Request) and callable(load_attempt),422,'Invalid evaluation protocol')
        native._need(material_grant is None and material_purpose is None,422,'Native material grants cannot be reused by CLI')
        native._need(native.SLOTS.acquire(blocking=False),429,'Evaluation concurrency exhausted')
        reserved=None
        try:
            provider=self._provider(request)
            prepared=self.transport.prepare(provider,request.provider.model)
            body,reserved,admission=self._reserve_cli(path,request,load_attempt,cancelled)
            def guard():
                try:
                    with notes.lock,library.LOCK,guide_api.LOCK,guide_scopes.LOCK,self.grants.lock:
                        live=self._live(path,request,admission,load_attempt,cancelled)
                        protocol.preflight(request,reserved,live)
                    return True
                except (HTTPException,ValueError):return False
            schema=protocol.QuestionResult if request.phase=='question' else protocol.GradeResult
            def validate(raw):
                result=protocol.parse_result(raw,request)
                protocol._bound(request,result)
            result=self.transport.execute(provider,request.provider.model,body,schema,max(.001,admission.deadline-monotonic()),guard,prepared=prepared,validate=validate)
            usage=reserved.model_copy(update={'elapsedMs':result.elapsedMs,'outputTokens':reserved.outputTokens if result.outputTokens is None else result.outputTokens,
                                              'outputEstimated':result.outputTokens is None})
            native._need(result.outputTokens is None or result.outputTokens<=reserved.outputTokens,429,'External CLI output exceeded local reservation')
            with notes.lock,library.LOCK,guide_api.LOCK,guide_scopes.LOCK,self.grants.lock:
                live=self._live(path,request,admission,load_attempt,cancelled)
                parsed=protocol.parse_result(result.result,request);decision=protocol.decide(request,result.result,usage,live)
                native._need(decision.action=='accept',409,'Evaluation attempt already accepted')
                with self.lock:self.acceptable[(admission.profileId,request.attemptId)]=(request.binding(),usage.receiptId,decision.resultDigest,admission.sourceFingerprint)
            return native.EvaluationOutcome(parsed,usage,decision,admission)
        except TransportFailure as exc:
            usage=reserved.model_copy(update={'elapsedMs':exc.elapsedMs}) if reserved else None
            raise native.EvaluationFailure(409,str(exc),usage) from None
        except (Fault,protocol.ProtocolError,HTTPException,ValueError) as exc:
            if isinstance(exc,native.EvaluationFailure) and exc.usage is not None:raise
            code=getattr(exc,'status_code',409)
            usage=locals().get('usage',reserved)
            raise native.EvaluationFailure(code,'CLI evaluation rejected',usage) from None
        finally:native.SLOTS.release()
