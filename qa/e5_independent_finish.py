"""Continue R05 proof with fresh minimal E4 evidence and recheck protected hashes."""
from e5_independent_api import *
from d4_fixture import D4

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);ap.add_argument('--prior',type=Path,required=True);ap.add_argument('--index-sha256',required=True);ap.add_argument('--manifest-sha256',required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/'docs/v2r/evidence/E5').resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False);prior=a.prior.resolve();raw=(prior/'e5-independent-api-result.json').read_bytes();report=json.loads(raw);assert report['status']=='failed' and report['coldRestart'] and report['finalWeighted']
    root=Path(report['retainedSyntheticRoot']).resolve();assert root.is_relative_to((Path.home()/'cog-v2r-dot-workspaces/qa-scratch').resolve()) and root.name.startswith('e5-independent-')
    s=json.loads((prior/'fixture-identities.json').read_text('utf8'));(out/'fixture-identities.json').write_text(json.dumps(s,ensure_ascii=False,indent=2),'utf8');report['priorExplorationSHA256']=sha256(raw).hexdigest();report.pop('failure');cand=freeze(a.manifest_sha256)
    try:
        with guard(out/'thermal.jsonl'):
            report['actualE4Provenance']=e4_copy_fixture(out)
        assert cand==freeze(a.manifest_sha256);report['sameProductionHashes']=True;report['status']='passed'
    except BaseException as exc:report['failure']=repr(exc);raise
    finally:(out/'e5-independent-api-result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
if __name__=='__main__':main()
