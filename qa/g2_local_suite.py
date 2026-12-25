"""G2 evidence runner: final C6 production CPU tests only, loopback fixtures."""
from pathlib import Path
from hashlib import sha256
from time import monotonic
import os,sys,subprocess,json
root=Path(__file__).resolve().parents[1];out=root/'docs/v2r/evidence/G2';out.mkdir(parents=True,exist_ok=True)
logdir=out/'local-api-logs';logdir.mkdir(exist_ok=True)
env={k:v for k,v in os.environ.items() if not k.upper().startswith(('COGNISPHERE_','OPENAI_','DEEPSEEK_','ANTHROPIC_'))}
tests=['qa/c1_model_api.py','qa/c2_library_api.py','qa/c3_approval_api.py','qa/c4_domain_api.py','qa/c5_core_api.py','qa/c6_core_api.py','qa/c6_draft_privacy_api.py','qa/b1_workspace_api.py','qa/b3_layout_api.py','qa/b4_navigation_api.py','approval_test.py','sharing_test.py','backup_e2e.py','docs/v2r/check.py']
rows=[]
for script in tests:
    then=monotonic()
    result=subprocess.run([sys.executable,'-B','-X','utf8',script],cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=150)
    data=result.stdout.decode('utf8','replace')
    # Keep complete stdout on successful isolated synthetic runs; avoid
    # copying raw exceptions if a future fixture leaks data. No user profile.
    name=script.replace('/','-')+'.log'
    if result.returncode: data='FAILED (diagnostic withheld from evidence pending review)\n'+str(result.returncode)
    path=logdir/name;path.write_text(data,'utf8')
    rows.append(dict(script=script,exitCode=result.returncode,elapsedSeconds=round(monotonic()-then,3),scriptSha256=sha256((root/script).read_bytes()).hexdigest(),log=path.relative_to(out).as_posix(),logSha256=sha256(path.read_bytes()).hexdigest()))
    print(script,result.returncode,flush=True)
    if result.returncode:
        print(result.stdout.decode('utf8','replace')[-4000:],flush=True)
        break
source=['server.py','ai.py','guide_api.py','guide_scopes.py','guide_skills.py','library_api.py','c3_changes.py','c4_domain.py','c5_analysis.py','c6_journal.py','budget.py','notes.py','qa/g2_local_api.py']
record=dict(head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),sourceSha256={x:sha256((root/x).read_bytes()).hexdigest() for x in source},tests=rows)
(out/'local-api-suite.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),'utf8')
if len(rows)!=len(tests) or any(r['exitCode']!=0 for r in rows):sys.exit(1)
