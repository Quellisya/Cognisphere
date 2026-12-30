"""Static release-context check, no network/build/model, fixed Git source only.

Run after integration:
 python qa/release_static.py --checkout . --revision HEAD
Draft comparison:
 python release_static.py --checkout <repo> --revision <fixed SHA> --dockerfile Dockerfile --dockerignore .dockerignore

This handles the project's current exact-file COPY/allowlist convention. It
fails closed for source paths outside the frontend and does not claim to parse
all arbitrary Docker grammar or computed runtime asset URLs. Browser/package
verification remains required.
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path, PurePosixPath
import ast, json, posixpath, re, shlex, subprocess

REF = re.compile(r'''(?:\bfrom\s*|\bimport\s*|\bimport\s*\(\s*|\bnew\s+URL\s*\(\s*)["'](\.[^"']+)["']''')
TEXT_EXT = {'.ts','.tsx','.js','.jsx','.mjs','.cjs'}
DESKTOP_ONLY_ENTRY_POINTS = {'cli_mcp_stdio.py'}

class AuditError(ValueError): pass

class Tree:
    def __init__(self,root,revision):
        self.root=root;self.rev=self.git('rev-parse',revision).decode().strip()
        self.names=set(self.git('ls-tree','-r','--name-only',self.rev).decode().splitlines())
    def git(self,*args):return subprocess.check_output(['git','-C',str(self.root),*args])
    def data(self,name):
        if name not in self.names:raise AuditError(f'missing tracked release source: {name}')
        return self.git('show',f'{self.rev}:{name}')
    def grep_candidates(self):
        # Every static parent-relative import/new URL may leave frontend.
        command=['git','-C',str(self.root),'grep','-I','-l','-E',r"(from|import|URL).*[\"']\.\./",self.rev,'--','frontend/src']
        result=subprocess.run(command,capture_output=True)
        if result.returncode not in (0,1):raise AuditError('git grep failed')
        return [x.split(':',1)[1] for x in result.stdout.decode().splitlines() if ':' in x]


def relative(origin,ref):
    name=posixpath.normpath(posixpath.join(posixpath.dirname(origin),ref))
    if name=='..' or name.startswith('../') or name.startswith('/'):raise AuditError(f'outside source tree: {origin}: {ref}')
    return name


def dependencies(tree):
    external=set();stack=[]
    for filename in tree.grep_candidates():
        if PurePosixPath(filename).suffix not in TEXT_EXT or re.search(r'\.(?:test|spec)\.',filename):continue
        for ref in REF.findall(tree.data(filename).decode('utf8')):
            name=relative(filename,ref)
            if name.startswith('frontend/'):continue
            if name not in external:external.add(name);stack.append(name)
    while stack:
        filename=stack.pop();raw=tree.data(filename)
        if PurePosixPath(filename).suffix not in TEXT_EXT:continue
        for ref in REF.findall(raw.decode('utf8')):
            name=relative(filename,ref)
            if name.startswith('frontend/'):continue
            if name not in external:external.add(name);stack.append(name)
    return external


def context_names(dockerfile):
    copied={}
    for line in dockerfile.splitlines():
        line=line.strip()
        if not line.upper().startswith('COPY '):continue
        fields=shlex.split(line[5:]);sources=fields[:-1]
        if any(x.startswith('--from=') for x in fields) or not sources:continue
        destination=fields[-1]
        for source in sources:
            if source.startswith('--'):continue
            name=source.lstrip('./')
            copied.setdefault(name,set()).add(posixpath.normpath(posixpath.join(destination,posixpath.basename(name)) if destination.endswith('/') else destination))
    return copied


def may_include(path,rules):
    # This repository uses root-relative patterns and explicit negated ancestor
    # paths. Check order, not merely the presence of an older allow line.
    allowed=True
    for raw in rules:
        if not raw or raw.startswith('#'):continue
        negate=raw.startswith('!');pattern=raw[1:] if negate else raw
        pattern=pattern.strip('/')
        expr='';i=0
        while i<len(pattern):
            c=pattern[i]
            if c=='*':
                if i+1<len(pattern) and pattern[i+1]=='*':expr+='.*';i+=1
                else:expr+='[^/]*'
            elif c=='?':expr+='[^/]'
            else:expr+=re.escape(c)
            i+=1
        if re.fullmatch(expr,path):allowed=negate
    return allowed


def python_closure(tree,copied,rules):
    """Tracked root modules reachable through static Python imports.
    Explicit whitelist must agree with Windows pack and Docker context.
    Client-side desktop entry points are required only in the Windows and source archives.
    Dynamic imports with literal module names are checked too.
    """
    tracked={n[:-3]:n for n in tree.names if n.endswith('.py') and '/' not in n}
    listed=tree.data('release/modules.txt').decode('utf-8').splitlines()
    failures=[]; checked=set(); seen=set(); queue=list(listed)
    if len(listed)!=len(set(listed)):failures.append('Duplicate Windows module list entry')
    for entry in {'server.py'} | DESKTOP_ONLY_ENTRY_POINTS:
        if entry not in listed:failures.append(f'Missing Windows entry point: {entry}')
    while queue:
        name=queue.pop()
        if name in seen:continue
        seen.add(name)
        if name not in tracked.values():failures.append(f'Invalid or missing module: {name}');continue
        checked.add(name)
        if name not in listed:failures.append(f'Windows runtime module not listed: {name}')
        if name not in DESKTOP_ONLY_ENTRY_POINTS:
            if name not in copied.get(name,set()):failures.append(f'Dockerfile missing runtime module COPY: {name}')
            if '!'+name not in rules or not may_include(name,rules):failures.append(f'.dockerignore missing runtime module: {name}')
        for node in ast.walk(ast.parse(tree.data(name).decode('utf-8'),filename=name)):
            imports=[]
            if isinstance(node,ast.Import):imports=[x.name for x in node.names]
            elif isinstance(node,ast.ImportFrom) and not node.level and node.module:imports=[node.module]
            elif isinstance(node,ast.Call) and node.args and isinstance(node.args[0],ast.Constant) and isinstance(node.args[0].value,str):
                f=node.func
                if (isinstance(f,ast.Name) and f.id in ('__import__','import_module')) or (isinstance(f,ast.Attribute) and f.attr=='import_module'):
                    imports=[node.args[0].value]
            for module in imports:
                root=module.split('.')[0]
                if root in tracked:
                    imported=tracked[root]
                    if name not in DESKTOP_ONLY_ENTRY_POINTS and imported in DESKTOP_ONLY_ENTRY_POINTS:
                        failures.append(f'Docker runtime module imports desktop-only entry point: {name}: {imported}')
                    queue.append(imported)
    return checked, failures


def audit(checkout,revision,dockerfile=None,dockerignore=None):
    tree=Tree(checkout,revision)
    df=dockerfile.read_text('utf-8-sig') if dockerfile else tree.data('Dockerfile').decode('utf-8-sig')
    di=dockerignore.read_text('utf-8-sig') if dockerignore else tree.data('.dockerignore').decode('utf-8-sig')
    copied=context_names(df);rules=[x.strip() for x in di.splitlines()]
    assets=dependencies(tree)
    if not assets:raise AuditError('No external dependencies detected; cannot certify empty closure')
    failures=[];report={}
    for asset in sorted(assets):
        raw=tree.data(asset)
        if '/'+asset not in copied.get(asset,set()):failures.append(f'Dockerfile missing exact COPY to /{asset}')
        if '!'+asset not in rules or not may_include(asset,rules):failures.append(f'.dockerignore missing allow: {asset}')
        for parent in PurePosixPath(asset).parents:
            if str(parent)!='.' and ('!'+str(parent) not in rules or not may_include(str(parent),rules)):failures.append(f'.dockerignore missing parent allow: {parent}')
        report[asset]=dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
    modules, module_failures=python_closure(tree,copied,rules)
    failures.extend(module_failures)
    return dict(revision=tree.rev,assets=report,pythonModules=sorted(modules),failures=sorted(set(failures)),passed=not failures)


def main():
    p=ArgumentParser();p.add_argument('--checkout',type=Path,default=Path('.'));p.add_argument('--revision',default='HEAD');p.add_argument('--dockerfile',type=Path);p.add_argument('--dockerignore',type=Path);a=p.parse_args()
    result=audit(a.checkout,a.revision,a.dockerfile,a.dockerignore);print(json.dumps(result,indent=2));return 0 if result['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
