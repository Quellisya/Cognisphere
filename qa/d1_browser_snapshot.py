"""Hash actual production served files and production inputs, excluding owners' workspaces/data."""
from pathlib import Path
from hashlib import sha256
import subprocess
from b1_browser import ROOT,DIST

def hashes(paths,base):
    return {p.relative_to(base).as_posix():sha256(p.read_bytes()).hexdigest() for p in sorted(set(paths)) if p.is_file()}

def freeze():
    base=ROOT.resolve()
    sources=[p for p in (base/'frontend/src').rglob('*') if p.is_file() and '.test.' not in p.name]
    sources+=list((base/'frontend/public').rglob('*'))+list(base.glob('*.py'))
    sources+=list((base/'frontend').glob('*.json'))+list((base/'frontend').glob('vite.config.*'))+[base/'frontend/index.html']
    sources+=[base/'hydrology_atlas.json',base/'Dockerfile',base/'.dockerignore']
    return {'head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=base,text=True).strip(),'productionInputs':hashes(sources,base),'dist':hashes(list(DIST.rglob('*')),DIST),'evidenceScripts':hashes(list((base/'qa').glob('d1_browser*.py')),base)}

def same_candidate(l,r):
    # Independently authored QA scripts may be added in a parallel stream;
    # production inputs and all runtime bytes must be identical, always.
    for key in ('head','productionInputs','dist'):
        if l[key]!=r[key]:raise AssertionError('Candidate changed while browser evidence was being recorded: '+key)

