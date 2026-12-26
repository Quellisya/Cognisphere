"""R02 narrow real API regression: V1 Sunday=0 and E1 Monday=0.
Only an isolated synthetic workspace, product APIs, zero model calls.
"""
from pathlib import Path
from datetime import date,timedelta
from uuid import uuid4
import argparse,json,tempfile
from b1_browser import server,spare_port
from d2_api_helpers import service_client
from d2_fixture import ok
from d4_fixture import D4
from c3_browser import structural_tables

G='/api/v2/learning/goals'
P='/api/v2/learning/plan'
V1='/api/v1/planner'

def day(n):
    today=date.today()
    return str(today+timedelta(days=(n-today.weekday())%7))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);args=ap.parse_args()
    out=args.output.resolve();assert not out.exists()
    root=Path(tempfile.mkdtemp(prefix='e1-weekday-actual-',dir=Path.home()/'AppData/Local/Temp'))
    report={'status':'failed','providerCalls':0,'externalCalls':0,'retainedSyntheticRoot':str(root)}
    try:
        with server(root,spare_port(),1) as (url,vol),service_client(url) as c:
            d=D4(c,vol/'workspace');d.post('/api/workspace',name='E1 legacy weekday synthetic')
            draft=dict(types=['能力'],scope='Synthetic weekday constraints',deadline=str(date.today()+timedelta(days=14)),outcome='explicit synthetic evidence condition',dayBudgetMinutes=60,restDays=[],conditionMode='all',conditions=[dict(kind='official-score',label='Synthetic formal evidence',operator='pass')],stageRecords=[])
            pr=d.post(G+'/preview',operation='create',draft=draft)
            goal=d.post(G+'/confirm',previewToken=pr['previewToken'],requestKey='weekday-goal')['goal']
            legacy_task={'title':'Legacy Wednesday task','goal':goal['id'],'shared':[],'day':day(2),'minutes':15,'done':False}
            legacy=ok(c.put(V1,params=d.q,json={'version':0,'budget':60,'startup':False,'rest':[0,2],'tasks':[legacy_task]}))
            assert sorted(legacy['rest'])==[0,2]
            # Reading E1 before adoption must convert but not mutate the V1 row.
            before=structural_tables(d.path);e1=d.get(P);assert sorted(e1['rest'])==[1,6] and e1['version']==legacy['version'];assert structural_tables(d.path)==before
            oid=e1['tasks'][0]['id'];assert d.get(V1)==legacy
            def preview(day_n):
                return d.post(P+'/preview',version=d.get(P)['version'],action='upsert',task={'title':'weekday candidate','goal':goal['id'],'shared':[],'day':day(day_n),'minutes':10,'done':False,'locked':False})
            for n in (1,6):
                blocked=preview(n);assert not blocked['canConfirm'] and any(x['code']=='calendar-constraint' for x in blocked['conflicts']);assert d.raw(P+'/confirm',version=blocked['version'],previewToken=blocked['previewToken'],requestKey=str(uuid4())).status_code==409
            assert preview(0)['canConfirm'] and preview(2)['canConfirm'];assert structural_tables(d.path)==before
            pre=d.post(P+'/preview',version=e1['version'],action='configure',config={'budget':60,'rest':e1['rest'],'startup':False,'autoReplan':False});assert pre['canConfirm']
            receipt=d.post(P+'/confirm',version=pre['version'],previewToken=pre['previewToken'],requestKey='weekday-adopt');assert d.post(P+'/confirm',version=pre['version'],previewToken=pre['previewToken'],requestKey='weekday-adopt')==receipt
            managed=d.get(P);projected=d.get(V1);assert managed['rest']==[1,6] and sorted(projected['rest'])==[0,2] and managed['tasks'][0]['id']==oid and projected['tasks']==[legacy_task]
            old_write=c.put(V1,params=d.q,json=projected);assert old_write.status_code==409
            for n in (1,6):assert not preview(n)['canConfirm']
            assert preview(0)['canConfirm'] and preview(2)['canConfirm']
        with server(root,spare_port(),2) as (url,vol),service_client(url) as c:
            d=D4(c,vol/'workspace');new_e1=d.get(P);new_v1=d.get(V1)
            assert new_e1==managed and sorted(new_v1['rest'])==[0,2] and new_v1['tasks']==projected['tasks']
            assert d.post(P+'/confirm',version=pre['version'],previewToken=pre['previewToken'],requestKey='weekday-adopt')==receipt
        report.update(status='passed',legacySundayZero=[0,2],e1MondayZero=[1,6],exactRestDays=['Sunday','Tuesday'],allowedDays=['Monday','Wednesday'],readNoWrite=True,conflictConfirm409=True,legacyManagedPut409=True,stableTaskId=oid,restartSamePlanAndReceipt=True)
    finally:out.write_text(json.dumps(report,indent=2),encoding='utf8')
    assert report['status']=='passed';print(json.dumps(report))

if __name__=='__main__':main()
