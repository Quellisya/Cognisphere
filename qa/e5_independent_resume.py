"""Continue durable R04 accepted receipts, no test state rewriting."""
from e5_independent_api import *
from d4_fixture import D4

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);ap.add_argument('--prior',type=Path,required=True);ap.add_argument('--index-sha256',required=True);ap.add_argument('--manifest-sha256',required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/'docs/v2r/evidence/E5').resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False);prior=a.prior.resolve();raw=(prior/'e5-independent-api-result.json').read_bytes();report=json.loads(raw);assert report['status']=='failed' and report['stageProof'] and report['weighted10']
    root=Path(report['retainedSyntheticRoot']).resolve();assert root.is_relative_to((Path.home()/'cog-v2r-dot-workspaces/qa-scratch').resolve()) and root.name.startswith('e5-independent-')
    s=json.loads((prior/'fixture-identities.json').read_text('utf8'));(out/'fixture-identities.json').write_text(json.dumps(s,ensure_ascii=False,indent=2),'utf8');report['priorPartialSHA256']=sha256(raw).hexdigest();report.pop('failure');cand=freeze(a.manifest_sha256)
    try:
        with guard(out/'thermal.jsonl'):
            with server(root,spare_port(),2) as (url,vol),service_client(url) as c:
                d=D4(c,vol/'workspace');existing=d.plots(s['planet'])+d.plots(s['secondPlanet']);assert len(existing)==60 and len({x['knowledgeId'] for x in existing})==60
                report['weighted60']=coverage(snapshot(d,s['galaxy']),10,60)
                assert all(x['stage']==0 for x in existing if x['knowledgeId'] not in {p['knowledgeId'] for p in s['weightedPlots']})
                report['exploration']=exploration(d,s,existing)
                off=append_points(d,s,61,40)
                report['weighted100']=coverage(snapshot(d,s['galaxy']),10,100)
                counts(current(d,s['galaxy']),60,150,40)
                report['projection']=projection_duplicate(d,s,s['weightedPlots'][0])
                final=coverage(snapshot(d,s['galaxy']),10,100);counts(final['exploration']['current'],60,150,40)
                report['finalWeighted']=final;report['pendingOnly']=snapshot(d,s['pendingPlanet']);assert report['pendingOnly']['mastery']['value'] is None
                before=resource_guard(d);snapshot(d,s['galaxy']);assert resource_guard(d)==before
            with server(root,spare_port(),3) as (url,vol),service_client(url) as c:
                d=D4(c,vol/'workspace');final=snapshot(d,s['galaxy'])
                assert all(final[k]==report['finalWeighted'][k] for k in ('mastery','coverage','exploration'));report['coldRestart']=True
            report['actualE4Provenance']=e4_copy_fixture(out)
        assert cand==freeze(a.manifest_sha256);report['sameProductionHashes']=True;report['status']='passed'
    except BaseException as exc:report['failure']=repr(exc);raise
    finally:(out/'e5-independent-api-result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
if __name__=='__main__':main()
