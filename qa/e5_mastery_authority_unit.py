"""Independent E5 weighted authority regression, synthetic data only.

Pure arithmetic vectors are not claimed as accepted E3/E4 business evidence.
The integration assertions separately exercise the real authority resolver.
"""
from fractions import Fraction
from hashlib import sha256
import unittest


def digest(value):
    return sha256(value.encode()).hexdigest()


def criterion(cid,weight):
    return dict(criterionId=cid,weight=weight,reason='Frozen independent QA rule')


def observation(kid,cid,score,state='verified'):
    return dict(criterionId=cid,receiptId=f'receipt:{kid}:{cid}',evidenceFingerprint=digest(f'{kid}:{cid}'),score=score,maxScore=4,state=state)


def weight(kid,w):
    return dict(knowledgeId=kid,weight=w,reason='Explicit confirmed QA importance')


SCORED_IDS=[f'canonical-{n:03d}' for n in range(10)]
WAITING_IDS=[f'canonical-{n:03d}' for n in range(10,100)]
EXPECTED_FULL=Fraction(100,1)
EXPECTED_MIXED=Fraction(85,1)
EXPECTED_WEIGHTED=Fraction(90,1)
EXPECTED_UNWEIGHTED=Fraction(185,2)


class E5MasteryAuthority(unittest.TestCase):
    def setUp(self):
        import e5_mastery as mastery
        self.m=mastery
        self.rule='confirmed-r9-fixture-v1'
        self.weight_rule='confirmed-r10-fixture-v1'
        self.criteria=[criterion('criterion-a',3),criterion('criterion-b',2)]

    def score(self,kid,a=4,b=4):
        return self.m.knowledge_score(kid,self.rule,self.criteria,[observation(kid,'criterion-a',a),observation(kid,'criterion-b',b)])

    def exact(self,data):
        return None if data is None else Fraction(data['numerator'],data['denominator'])

    def vector(self):
        records=[self.score(kid,4 if n<5 else 3,4) for n,kid in enumerate(SCORED_IDS)]
        weights=[weight(kid,1 if n<5 else 2) for n,kid in enumerate(SCORED_IDS)]
        self.assertEqual([self.exact(r['exact']) for r in records],[EXPECTED_FULL]*5+[EXPECTED_MIXED]*5)
        return records,weights

    def test_weighted_is_90_not_unweighted_92_5_and_coverage_does_not_dilute(self):
        records,weights=self.vector()
        result=self.m.aggregate(SCORED_IDS,records,self.weight_rule,weights)
        self.assertEqual(self.exact(result['masteryExact']),EXPECTED_WEIGHTED)
        self.assertEqual(self.exact(result['ordinaryExact']),EXPECTED_UNWEIGHTED)
        self.assertEqual((result['verifiedCount'],result['pendingCount'],result['totalCount']),(10,0,10))
        # Repeated projection/member identities and identical score records may not
        # increase the number of verified canonical knowledge items.
        expanded=self.m.aggregate(SCORED_IDS+WAITING_IDS+SCORED_IDS,records+records,self.weight_rule,weights)
        self.assertEqual(self.exact(expanded['masteryExact']),EXPECTED_WEIGHTED)
        self.assertEqual(self.exact(expanded['ordinaryExact']),EXPECTED_UNWEIGHTED)
        self.assertEqual((expanded['verifiedCount'],expanded['pendingCount'],expanded['totalCount']),(10,90,100))
        self.assertEqual(self.exact(expanded['coverageExact']),Fraction(10,1))
        self.assertEqual(len(expanded['members']),100)
        self.assertEqual(self.exact(self.m.aggregate(SCORED_IDS[:5],records,self.weight_rule,weights)['masteryExact']),100)
        self.assertEqual(self.exact(self.m.aggregate(SCORED_IDS[5:],records,self.weight_rule,weights)['masteryExact']),85)

    def test_measured_zero_and_pending_or_unapproved_rule_are_distinct(self):
        kid='zero-verified'
        zero=self.score(kid,0,0)
        self.assertEqual(zero['state'],'verified');self.assertEqual(self.exact(zero['exact']),0)
        self.assertEqual(self.m.aggregate([kid],[zero],self.weight_rule,[weight(kid,1)])['mastery'],0)
        pending=self.m.knowledge_score(kid,self.rule,self.criteria,[])
        self.assertIsNone(pending['value']);self.assertEqual(pending['state'],'pending')
        self.assertIsNone(self.m.aggregate([kid],[pending],self.weight_rule,[weight(kid,1)])['mastery'])
        no_rule=self.m.knowledge_score(kid,None,self.criteria,[observation(kid,'criterion-a',4),observation(kid,'criterion-b',4)])
        self.assertEqual(no_rule['reason'],'unconfirmed-rule');self.assertIsNone(no_rule['value'])
        no_members=self.m.aggregate([],[],self.weight_rule,[])
        self.assertIsNone(no_members['mastery']);self.assertIsNone(no_members['coveragePercent'])
        known=self.score(kid)
        unweighted=self.m.aggregate([kid],[known],None,[])
        self.assertIsNone(unweighted['mastery']);self.assertEqual(unweighted['verifiedCount'],1)
        self.assertEqual(unweighted['missingWeightIds'],[kid])

    def test_conflicting_receipts_and_weights_fail_closed_without_max_selection(self):
        kid='conflict';a=observation(kid,'criterion-a',4);b=observation(kid,'criterion-b',4)
        same=self.m.knowledge_score(kid,self.rule,self.criteria,[a,a,b])
        self.assertEqual(same['value'],100);self.assertEqual(len(same['evidenceReceiptIds']),2)
        conflict=self.m.knowledge_score(kid,self.rule,self.criteria,[a,dict(a,score=3),b])
        self.assertIsNone(conflict['value']);self.assertIn('criterion-a',conflict['missingCriterionIds'])
        reuse=self.m.knowledge_score(kid,self.rule,self.criteria,[a,dict(a,criterionId='criterion-b')])
        self.assertIsNone(reuse['value']);self.assertEqual(set(reuse['missingCriterionIds']),{'criterion-a','criterion-b'})
        invalid=self.m.knowledge_score(kid,self.rule,self.criteria,[dict(a,score=True),b])
        self.assertIsNone(invalid['value'])
        other=self.m.knowledge_score('another',self.rule,self.criteria,[a,b])
        cross=self.m.aggregate([kid,'another'],[same,other],self.weight_rule,[weight(kid,1),weight('another',2)])
        self.assertIsNone(cross['mastery']);self.assertEqual(cross['verifiedCount'],0)
        self.assertEqual(set(cross['conflictingKnowledgeIds']),{kid,'another'})
        bad_weight=self.m.aggregate([kid],[same],self.weight_rule,[weight(kid,1),weight(kid,2)])
        self.assertIsNone(bad_weight['mastery']);self.assertEqual(bad_weight['verifiedCount'],1)
        self.assertEqual(bad_weight['conflictingWeightIds'],[kid])
        with self.assertRaises(ValueError):self.m.knowledge_score(kid,self.rule,[criterion('criterion-a',0)],[a])
        with self.assertRaises(ValueError):self.m.knowledge_score(kid,self.rule,[criterion('criterion-a',True)],[a])

    def test_ordinary_risk_does_not_replace_evidence_but_withdrawal_invalidates_only_current_item(self):
        kid='risk';a=observation(kid,'criterion-a',4);b=observation(kid,'criterion-b',3)
        before=self.m.knowledge_score(kid,self.rule,self.criteria,[a,b])
        # Extra time/risk display information is not a new numeric observation.
        overdue=self.m.knowledge_score(kid,self.rule,self.criteria,[dict(a,overdue=True,forgettingRisk=1),b])
        self.assertEqual(overdue,before)
        corrected=self.m.knowledge_score(kid,self.rule,self.criteria,[a,dict(a,state='withdrawn'),b])
        self.assertIsNone(corrected['value']);self.assertIn('criterion-a',corrected['missingCriterionIds'])
        self.assertIn(b['receiptId'],corrected['evidenceReceiptIds'])
        self.assertNotIn(a['receiptId'],corrected['evidenceReceiptIds'])
        # The calculator did not rewrite the previous immutable score record.
        self.assertEqual(before['state'],'verified');self.assertIsNotNone(before['value'])

    def test_confirmed_stage_intersection_exact_and_unplanned_is_not_zero(self):
        planned=[f'plan-{i}' for i in range(100)]
        collected=planned[:60]+['formal-but-outside-plan']+planned[:60]
        candidates=[f'candidate-{i}' for i in range(50)]
        current=self.m.exploration(planned,collected)
        self.assertEqual((current['plannedCount'],current['collectedCount']),(100,60))
        self.assertEqual(self.exact(current['exact']),60)
        # Computing another stage or merely having candidate IDs does not mutate
        # the current stage; only the production confirm route may replace its set.
        separate=self.m.exploration(candidates,collected)
        self.assertEqual(separate['percent'],0);self.assertEqual(self.m.exploration(planned,collected),current)
        self.assertEqual(self.m.exploration(planned,collected+candidates),current)
        appended=self.m.exploration(planned+candidates,collected)
        self.assertEqual((appended['plannedCount'],appended['collectedCount']),(150,60))
        self.assertEqual(self.exact(appended['exact']),40)
        empty=self.m.exploration([],collected)
        self.assertEqual(empty['state'],'unplanned');self.assertIsNone(empty['percent'])

    def test_production_authority_accepts_real_e3_receipt_not_browser_score(self):
        # Existing E3 fixture executes the actual isolated subprocess MCP and
        # server route; it uses no user account and no injected grade rows.
        import copy
        import e5_progress as progress
        from qa import e3_cli_evaluation_unit
        fixture=e3_cli_evaluation_unit.E3CliRoute('test_actual_cli_route_with_skip_profile_one_use_receipts_and_replay')
        fixture.setUp()
        try:
            ask=fixture.good(fixture.turn(fixture.body('ask',0)))
            grade=fixture.good(fixture.turn(fixture.body('answer',ask['state']['revision'],answer='Independent synthetic E5 proof')))
            row=grade['state']['history'][0]
            self.assertEqual(fixture.launches,2)
            with fixture.engine.begin() as db:
                evidence=progress.observation(db,'task',fixture.task,row)
                self.assertIsNotNone(evidence)
                self.assertEqual(evidence['score'],3)
                self.assertEqual(evidence['receiptId'],grade['receiptId'])
                self.assertEqual(evidence['provider']['mode'],'cli')
                # No caller-provided receipt or old result can become a score.
                for mutate in (lambda h:h.update(score=4),lambda h:h.update(answer='changed after grading'),
                               lambda h:h['evaluationReceipt'].update(resultDigest='0'*64),
                               lambda h:h['evaluationReceipt'].update(id='invented'),
                               lambda h:h.update(mode='提示后'),lambda h:h.pop('evaluationReceipt',None)):
                    corrupt=copy.deepcopy(row);mutate(corrupt)
                    self.assertIsNone(progress.observation(db,'task',fixture.task,corrupt))
                modified=copy.deepcopy(fixture.task);modified['criteria'][0]['standard']='Different criterion after grading'
                self.assertIsNone(progress.observation(db,'task',modified,row))
        finally:fixture.tearDown()

    def test_cli_candidate_plan_is_collected_only_after_actual_c4_confirmation(self):
        from unittest.mock import patch
        from uuid import uuid4
        import cli_host, s10_grants, library_api
        import e5_progress as progress
        from cli_runner import CodexCliRunner
        from test_cli_domain import DomainFixture
        from test_cli_runner import setup,wait_for
        with DomainFixture() as f:
            grants=s10_grants.Service(f.domains.home,f.domains.active,f.domains.db,lambda:1)
            f.tools.maps.analysis.maps=f.tools.maps
            host=cli_host.Service(grants,f.domains,f.tools.maps.analysis,{'codex':('fixture',None,['fixture-model'])})
            path=str(f.root)
            def runner_factory(provider,session=None):
                runner,_=setup(f,CodexCliRunner)
                runner.session=session;runner.dispatch=host.tools;runner.preflight=host.tools.preflight
                return runner
            with patch.object(host,'make_runner',side_effect=runner_factory):
                issued=host.authorize(cli_host.Authorize(path=path,provider='codex',model='fixture-model',goal='expand',galaxyIds=[f.galaxy.id],allowUnknownBilling=True,allowDomainPreview=True))
                request=cli_host.Start(path=path,requestId=str(uuid4()),grantId=issued['grantId'],grantRevision=issued['grantRevision'],scopeId=issued['scopeId'],provider='codex',model='fixture-model',goal='expand',intent='拓展CSAPP知识',allowUnknownBilling=True,shareTitles=True)
                tid=host.start(request)['taskId'];runner=host.tasks[tid]['runner'];result=wait_for(runner,'completed')
                self.assertEqual(result['type'],'completed',result)
                graph=result['receipts'][-1]['graph'];host.publish(path,tid,graph['id'],graph['version'])
                node=graph['nodes'][0]
                # Real E5 planner confirmation generates immutable member ID,
                # identityKey and node digest/version; do not fabricate those fields.
                planner=progress.Service(f.domains.home,f.domains.active,f.domains.db,lambda:1)
                view=planner.read(progress.Path(path=path),'universe')
                revision=view['exploration']['revision'];pid=view['profileInstanceId']
                preview=planner.stages_preview(progress.StagePreview(path=path,expectedProfileInstanceId=pid,
                    scopeId='universe',revision=revision,action='new-stage',title='Synthetic confirmed stage',
                    members=[progress.PlanMember(kind='candidate',graphId=graph['id'],graphVersion=graph['version'],candidateId=node['id'],planetId=f.planet.id)]))
                self.assertIsNone(planner.read(progress.Path(path=path),'universe')['exploration']['current'])
                planner.stages_confirm(progress.StageConfirm(path=path,expectedProfileInstanceId=pid,scopeId='universe',
                    revision=revision,requestKey=str(uuid4()),previewToken=preview['previewToken']))
                def current():return planner.read(progress.Path(path=path),'universe')['exploration']['current']
                self.assertEqual(current()['collectedCount'],0)
                proposal=host.preview(path,tid,graph['id'],graph['version'],[node['id']],f.planet.id)
                host.activate(path,tid,proposal['proposalId'],proposal['version'])
                self.assertEqual(current()['collectedCount'],0)
                confirmed=f.approval_client.post('/api/v2/domain/'+proposal['proposalId']+'/confirm',json=dict(path=path,version=proposal['version'],requestKey=str(uuid4())))
                self.assertEqual(confirmed.status_code,200,confirmed.text)
                actual=confirmed.json()['createdKnowledge'][0]['knowledgeId']
                final=current()
                self.assertEqual(final['plannedCount'],1);self.assertEqual(final['collectedCount'],1)
                self.assertEqual(final['percent'],100);self.assertEqual(final['members'][0]['actualKnowledgeId'],actual)
                # Collected means present, not independently mastered.
                plots=f.client.get('/api/v2/surface',params=dict(path=path,planetId=f.planet.id)).json()['plots']
                self.assertEqual({p['status'] for p in plots},{'pending'})
