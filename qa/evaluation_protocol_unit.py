"""Schema/admission fixtures only; no actual provider or CLI invocation."""
import json
import unittest
from pydantic import ValidationError
import evaluation_protocol as p


def ref(kind,id,digest,offset=0,length=12):
    return dict(kind=kind,sourceId=id,sourceVersion=digest,offset=offset,length=length)


C,Q,A,H,N=['a'*64,'b'*64,'c'*64,'d'*64,'e'*64]


def request(mode='local',phase='grade',**patch):
    row=dict(workspaceId='ws',profileInstanceId='instance',scopeId='scope',grantId='grant',grantRevision=2,
             attemptId='attempt',idempotencyKey='request-key',taskId='task',criterionIndex=1,expectedRevision=3,phase=phase,
             provider=dict(mode=mode,runnerId='runner-'+mode,model='actual-model'),criterionDigest=C,
             evidence=[ref('criterion','task:criterion:1',C)],budget=dict(maxCalls=2,maxInputChars=100,maxOutputTokens=50,timeoutSeconds=3,maxFeeCents=4,allowPaid=mode=='online',allowSubscriptionQuota=mode=='cli'))
    if phase!='question':
        row.update(questionId='question',questionDigest=Q,answerId='answer',answerDigest=A,answerMode='独立')
        row['evidence'] += [ref('question','question',Q),ref('answer','answer',A,length=50),ref('note','note',N,offset=8,length=25)]
    if phase=='appeal':
        row.update(priorReceiptId='previous',priorReceiptDigest=H)
        row['evidence'].append(ref('assessment','previous',H))
    row.update(patch)
    return p.Request.model_validate(row)


def result(req,**patch):
    row=dict(kind=req.phase,requestBinding=req.binding(),attemptId=req.attemptId,taskId=req.taskId,
             criterionIndex=req.criterionIndex,expectedRevision=req.expectedRevision,
             usedEvidence=[ref('criterion','task:criterion:1',C,0,5)])
    if req.phase=='question':
        row['question']='How does this principle apply?'
    else:
        row['usedEvidence'].append(ref('answer','answer',A,2,5))
        row.update(score=3,reason='Independent answer with actual cited criterion',confidence='high',criticalError=False,sufficient=True)
    if req.phase=='appeal':row['usedEvidence'].append(ref('assessment','previous',H,0,5))
    row.update(patch);return row


def usage(req,**patch):
    row=dict(provider=req.provider,attemptId=req.attemptId,requestBinding=req.binding(),calls=1,inputChars=70,outputTokens=40,
             outputEstimated=req.provider.mode=='cli',elapsedMs=2000,billing='subscription-quota' if req.provider.mode=='cli' else 'paid' if req.provider.mode=='online' else 'free',feeCents=2 if req.provider.mode=='online' else 0,receiptId='runner-receipt')
    row.update(patch);return p.Usage.model_validate(row)


def live(req,**patch):
    row=dict(workspaceId=req.workspaceId,profileInstanceId=req.profileInstanceId,scopeId=req.scopeId,grantId=req.grantId,grantRevision=req.grantRevision,
             attemptId=req.attemptId,revision=req.expectedRevision,requestBinding=req.binding(),state='active',scopeActive=True,evidenceCurrent=True)
    row.update(patch);return p.LiveAttempt.model_validate(row)


class ProtocolTests(unittest.TestCase):
    def assert_code(self, code, callback):
        with self.assertRaises(p.ProtocolError) as cm:callback()
        self.assertEqual(cm.exception.code,code)

    def test_provider_independent_grade_contract_schemas_not_live_providers(self):
        grades=[]
        for mode in ('online','local','cli'):
            req=request(mode);raw=result(req);u=usage(req);l=live(req)
            self.assertEqual(p.preflight(req,u,l),req.binding())
            decision=p.decide(req,json.dumps(raw),u,l)
            self.assertEqual(decision.action,'accept');self.assertEqual(decision.receiptId,'runner-receipt');self.assertEqual(decision.answerMode,'独立');self.assertEqual(len(decision.usedEvidence),2);grades.append(decision.assessment)
        self.assertEqual(grades[0],grades[1]);self.assertEqual(grades[1],grades[2]);self.assertEqual(grades[0],dict(score=3,reason='Independent answer with actual cited criterion',confidence='high',critical_error=False,sufficient=True))

    def test_schema_requires_exact_question_answer_criterion_and_strict_phase(self):
        req=request()
        for patch in ({'criterionDigest':'f'*64},{'answerMode':None},{'answerDigest':'f'*64},{'questionDigest':'f'*64},{'questionId':None}):
            with self.assertRaises(ValidationError):request(**patch)
        self.assert_code('invalid-result-schema',lambda:p.decide(req,result(req,score=True),usage(req),live(req)))
        self.assert_code('invalid-result-schema',lambda:p.decide(req,result(req,score=5),usage(req),live(req)))
        self.assert_code('invalid-result-schema',lambda:p.decide(req,result(req,arbitrary='untrusted'),usage(req),live(req)))
        self.assert_code('invalid-result-schema',lambda:p.decide(req,'not a tool object',usage(req),live(req)))
        self.assert_code('phase-mismatch',lambda:p.decide(req,result(req,kind='review'),usage(req),live(req)))
        q=request(phase='question');d=p.decide(q,result(q),usage(q),live(q));self.assertTrue(d.question);self.assertIsNone(d.assessment)
        with self.assertRaises(ValidationError):request(phase='question',answerMode='独立')

    def test_reject_unsupported_evidence_version_offset_source_and_duplicates(self):
        req=request();good=result(req)
        for bad in (ref('note','note','f'*64,8,2),ref('note','note',N,7,2),ref('note','note',N,25,20),ref('note','other',N,8,1)):
            self.assert_code('evidence-outside-grant',lambda:p.decide(req,result(req,usedEvidence=[*good['usedEvidence'],bad]),usage(req),live(req)))
        self.assert_code('duplicate-evidence',lambda:p.decide(req,result(req,usedEvidence=[*good['usedEvidence'],good['usedEvidence'][0]]),usage(req),live(req)))
        self.assert_code('answer-evidence-required',lambda:p.decide(req,result(req,usedEvidence=good['usedEvidence'][:1]),usage(req),live(req)))
        self.assert_code('criterion-evidence-required',lambda:p.decide(req,result(req,usedEvidence=good['usedEvidence'][1:]),usage(req),live(req)))
        d=p.decide(req,result(req,usedEvidence=[*good['usedEvidence'],ref('note','note',N,9,2)]),usage(req),live(req));self.assertEqual(len(d.usedEvidence),3)

    def test_current_authority_revision_and_cancelled_paused_failed_late_results(self):
        req=request();raw=result(req);u=usage(req)
        for patch in ({'scopeActive':False},{'evidenceCurrent':False},{'grantRevision':8},{'profileInstanceId':'new-instance'},{'scopeId':'revoked'},{'workspaceId':'another'}):
            self.assert_code('authorization-changed',lambda:p.decide(req,raw,u,live(req,**patch)))
            self.assert_code('authorization-changed',lambda:p.preflight(req,u,live(req,**patch)))
        for patch in ({'state':'paused'},{'state':'cancelled'},{'state':'failed'},{'revision':4}):
            self.assert_code('late-or-inactive-attempt',lambda:p.decide(req,raw,u,live(req,**patch)))
            self.assert_code('late-or-inactive-attempt',lambda:p.preflight(req,u,live(req,**patch)))
        self.assert_code('attempt-mismatch',lambda:p.decide(req,result(req,taskId='wrong'),u,live(req)))
        self.assert_code('runner-identity-mismatch',lambda:p.decide(req,raw,usage(req,provider=request('online').provider),live(req)))

    def test_admit_before_provider_call_requires_budget_money_and_quota_grant(self):
        req=request();l=live(req)
        for patch in ({'calls':3},{'inputChars':101},{'outputTokens':51},{'elapsedMs':3001}):
            self.assert_code('budget-exceeded',lambda:p.preflight(req,usage(req,**patch),l));self.assert_code('budget-exceeded',lambda:p.decide(req,result(req),usage(req,**patch),l))
        self.assert_code('paid-not-authorized',lambda:p.preflight(req,usage(req,billing='paid',feeCents=1),l));self.assert_code('quota-not-authorized',lambda:p.preflight(req,usage(req,billing='subscription-quota',feeCents=0),l))
        paid=request('online');self.assert_code('fee-budget-exceeded-or-unknown',lambda:p.preflight(paid,usage(paid,feeCents=None),live(paid)));self.assert_code('fee-budget-exceeded-or-unknown',lambda:p.preflight(paid,usage(paid,feeCents=5),live(paid)))
        self.assert_code('meter-inconsistent',lambda:p.preflight(req,usage(req,feeCents=1),l))

    def test_repeat_receipt_is_same_and_changed_late_grade_cannot_replace(self):
        req=request();raw=result(req);first=p.decide(req,raw,usage(req),live(req))
        accepted=live(req,state='accepted',revision=4,acceptedDigest=first.resultDigest,acceptedReceiptId='original-receipt')
        duplicate=p.decide(req,raw,usage(req,receiptId='other'),accepted);self.assertEqual(duplicate.action,'duplicate');self.assertEqual(duplicate.receiptId,'original-receipt');self.assertIsNone(duplicate.assessment)
        self.assert_code('attempt-already-accepted',lambda:p.decide(req,result(req,reason='different later assessment'),usage(req),accepted))
        self.assert_code('late-or-inactive-attempt',lambda:p.preflight(req,usage(req),accepted))
        retry=request(attemptId='new-attempt',idempotencyKey='new-key');self.assert_code('attempt-mismatch',lambda:p.decide(retry,raw,usage(retry),live(retry)))

    def test_explicit_appeal_requires_original_receipt_pointer_but_never_rewrites_it(self):
        req=request(phase='appeal');self.assertEqual(p.decide(req,result(req),usage(req),live(req)).action,'accept')
        with self.assertRaises(ValidationError):request(phase='appeal',priorReceiptDigest=None)
        raw=result(req);raw['usedEvidence'].pop();self.assert_code('prior-assessment-evidence-required',lambda:p.decide(req,raw,usage(req),live(req)))
        # Hinted/open-book/self-evaluation modes survive the protocol and do not
        # become independent merely because a provider returned score 4.
        hinted=request(answerMode='提示后');decision=p.decide(hinted,result(hinted,score=4),usage(hinted),live(hinted));self.assertEqual(decision.answerMode,'提示后')

if __name__=='__main__':unittest.main()
