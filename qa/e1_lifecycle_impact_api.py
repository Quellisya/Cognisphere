"""Actual E1 condition/evidence-only impacts in D1/D4 product API.
No model calls, no direct DB writes, synthetic isolated loopback workspace.
"""
import argparse,json,tempfile
from pathlib import Path
from uuid import uuid4
from datetime import date,timedelta
from b1_browser import server,spare_port
from d2_api_helpers import service_client
from d4_fixture import D4,LIFE,RECLASS
from d2_fixture import ok

GOALS='/api/v2/learning/goals'

def change(d,operation,goal=None,**fields):
    if goal:fields.update(goalId=goal['id'],expectedRevision=goal['revision'])
    preview=d.post(GOALS+'/preview',operation=operation,**fields)
    return d.post(GOALS+'/confirm',previewToken=preview['previewToken'],requestKey=str(uuid4()))['goal']

def plan(d):return {r['id']:r for r in d.get(GOALS)['goals']}

def impacts(result):return {r['id']:r for r in result['impact']['plans']}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);a=parser.parse_args()
    out=a.output.resolve();out.parent.mkdir(parents=True,exist_ok=True);assert not out.exists()
    root=Path(tempfile.mkdtemp(prefix='e1-impact-actual-',dir=Path.home()/'AppData/Local/Temp'))
    report={'status':'failed','retainedSyntheticRoot':str(root),'providerCalls':0,'externalCalls':0}
    try:
        with server(root,spare_port(),1) as (url,volume),service_client(url) as c:
            path=volume/'workspace';d=D4(c,path);d.post('/api/workspace',name='E1 actual D1/D4 cross-impact synthetic')
            na=d.capture('A actual source','Independent synthetic A original.');nb=d.capture('B unrelated source','Independent synthetic B original.')
            pa,_,_=d.domain('A', 'temperate-coast',[na]);pb,_,_=d.domain('B','rocky-highland',[nb]);plot=d.plot(pa,na['id']);other=d.plot(pb,nb['id'])
            legacy=ok(c.post('/api/v1/goals',params=d.q,json=dict(types=['探索'],scope='legacy actual route',deadline=str(date.today()+timedelta(days=9)),budget='not parsed',outcome='actual stage',stages=[dict(node=plot['knowledgeId'])])))
            task=ok(c.post('/api/v1/tasks',params=d.q,json=dict(body_id=plot['knowledgeId'],source='外部成果',evidence='PRIVATE TASK ORIGINAL',scope='synthetic A independent',difficulty='普通知识学习',output='actual planned proof',criteria=[dict(dimension='理解',standard='actual synthetic standard')])))
            life=dict(operation='archive',planetId=pa);move=dict(mode='move',reason='Explicit synthetic reclassification',requestKey=str(uuid4()),moves=[dict(plotId=plot['id'],targetPlanetId=pb)])
            original_life=d.post(LIFE+'/preview',**life);original_move=d.post(RECLASS+'/preview',**move)
            assert impacts(original_life)==impacts(original_move)=={legacy['id']:dict(id=legacy['id'],affectedStages=[1])}
            draft=dict(types=['能力'],scope='A outcome without route',deadline=str(date.today()+timedelta(days=7)),outcome='real agreed conditions',dayBudgetMinutes=None,restDays=[],conditionMode='all',stageRecords=[])
            goal=change(d,'create',draft={**draft,'conditions':[dict(kind='independent-criterion',label='A actual knowledge',operator='verified',knowledgeId=plot['knowledgeId']),dict(kind='official-score',label='External official pass',operator='pass')]})
            g1=goal['conditions'][0]['id'];goal=change(d,'record-official',goal,conditionId=goal['conditions'][1]['id'],result={'passed':True},source='synthetic external source',proofText='PRIVATE OFFICIAL PROOF SENTINEL',attested=True)
            bound=change(d,'create',draft={**draft,'scope':'task-only proof','conditions':[dict(kind='independent-criterion',label='actual criterion',operator='verified')]})
            bound=change(d,'bind-task',bound,conditionId=bound['conditions'][0]['id'],taskId=task['id'],criterionIndex=0)
            unrelated=change(d,'create',draft={**draft,'scope':'B unrelated condition','conditions':[dict(kind='independent-criterion',label='B',operator='verified',knowledgeId=other['knowledgeId'])]})
            first_life=d.post(LIFE+'/preview',**life);first_move=d.post(RECLASS+'/preview',**move)
            for p in (first_life,first_move):
                impacted=impacts(p);assert set(impacted)=={legacy['id'],goal['id'],bound['id']},impacted
                assert impacted[legacy['id']]==dict(id=legacy['id'],affectedStages=[1]);assert impacted[goal['id']]['affectedStages']==[] and impacted[goal['id']]['affectedConditionIds']==[g1]
                assert impacted[bound['id']]['affectedConditionIds']==[bound['conditions'][0]['id']] and impacted[bound['id']]['affectedEvidenceIds']==[bound['evidence'][0]['id']]
                payload=json.dumps(p,ensure_ascii=False);assert 'PRIVATE OFFICIAL PROOF SENTINEL' not in payload and 'PRIVATE TASK ORIGINAL' not in payload
            # Same actual impact IDs, changed agreement revision: old D1 and D4
            # tokens must both fail; no geometry/identity/history loss.
            revised_draft={**draft,'scope':'A revised title/scope','conditions':goal['conditions']}
            goal=change(d,'edit',goal,draft=revised_draft);before=plan(d)
            assert d.raw(LIFE+'/confirm',**life,previewToken=first_life['previewToken']).status_code==409
            assert d.raw(RECLASS+'/confirm',**move,previewToken=first_move['previewToken']).status_code==409
            assert d.plot(pa,na['id'])==plot and plan(d)==before
            # Actual legacy write route cannot overwrite managed E1 identities.
            r=c.put('/api/v1/goals/'+goal['id'],params=d.q,json=dict(types=['探索'],scope='unsafe old write',deadline=draft['deadline'],budget='1',outcome='forged',stages=[]));assert r.status_code==409
            bound=change(d,'withdraw-evidence',bound,evidenceId=bound['evidence'][0]['id'],reason='explicit current evidence withdrawal')
            fresh_life=d.post(LIFE+'/preview',**life);fresh_move=d.post(RECLASS+'/preview',**move)
            assert set(impacts(fresh_life))==set(impacts(fresh_move))=={legacy['id'],goal['id']}
            assert bound['evidence'][0]['state']=='withdrawn' and any(h['operation']=='bind-task' for h in bound['history'])
            before=plan(d);d.post(LIFE+'/confirm',**life,previewToken=fresh_life['previewToken']);rest=dict(operation='restore',planetId=pa);restore=d.post(LIFE+'/preview',**rest)
            assert set(impacts(restore))=={legacy['id'],goal['id']};d.post(LIFE+'/confirm',**rest,previewToken=restore['previewToken'])
            assert plan(d)==before
            newmove={**move,'requestKey':str(uuid4())};newpre=d.post(RECLASS+'/preview',**newmove);assert not newpre['blocking'],newpre
            d.post(RECLASS+'/confirm',**newmove,previewToken=newpre['previewToken']);after=d.plot(pb,na['id'])
            assert after['knowledgeId']==plot['knowledgeId'] and after['id']==plot['id'] and after['noteId']==plot['noteId']
            assert plan(d)==before
            report.update(status='passed',legacyPlanId=legacy['id'],conditionOnlyGoalId=goal['id'],taskOnlyGoalId=bound['id'],unrelatedGoalId=unrelated['id'],
                          beforeE1=impacts(original_life),bothPreviewImpact=impacts(first_life),afterWithdraw=impacts(fresh_life),staleLifeAndMove409=True,
                          managedLegacyPut409=True,privacyProofNotReturned=True,archiveRestoreHistoryUnchanged=True,actualMoveStableIdentities=True)
    finally:out.write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
    assert report['status']=='passed';print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':main()
