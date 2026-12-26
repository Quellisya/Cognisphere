"""Host-owned #129 CLI tasks; no browser-supplied binary paths or execution callbacks."""
from contextlib import contextmanager
from threading import RLock
from typing import Literal
from uuid import uuid4
import json

from fastapi import HTTPException
from pydantic import Field
import c3_changes as c3
import c5_analysis as c5
import guide_api, guide_scopes, guide_skills, library_api, notes
import s10_grants
from cli_domain import DomainTools
from cli_installations import Discovery
from cli_runner import (CodexCliRunner, ClaudeCodeCliRunner, Session, TaskEnvelope, Fault)


class Start(c3.PathRequest):
    requestId: c3.KEY
    grantId: c3.KEY
    grantRevision: int = Field(ge=1)
    scopeId: c3.KEY
    provider: Literal['codex','claude']
    model: c3.KEY
    goal: Literal['expand','draft']
    intent: str = Field(min_length=1,max_length=4000)
    timeout: int = Field(default=120, ge=1, le=600)
    shareTitles: bool = False
    allowUnknownBilling: bool = False


class Authorize(c3.PathRequest):
    provider: Literal['codex','claude']
    model: c3.KEY
    goal: Literal['expand','draft']
    galaxyIds: list[c3.KEY] = Field(max_length=100)
    noteIds: list[c3.KEY] = Field(default_factory=list,max_length=1000)
    maxInputChars: int = Field(default=50000,ge=100,le=500000)
    maxOutputTokens: int = Field(default=4096,ge=1,le=200000)
    ttlSeconds: int = Field(default=600,ge=30,le=3600)
    allowUnknownBilling: bool = False
    allowDomainPreview: bool = False



class Service:
    """Providers are configured by trusted deployment code, never by HTTP payload.

    A provider entry is (pinned executable path, PinnedProcess, allowed model names).
    Empty by default: no external executable or account is accessible. A completed
    offline fixture is not an actual provider installation or capability proof.
    """
    def __init__(self, grants, domains, analyses, providers=None):
        self.grants, self.domains, self.analyses = grants, domains, analyses
        self.providers = dict(providers or {})
        self.lock = RLock()
        self.tasks = {}
        self.requests = {}
        self.installations = Discovery()
        self.selected = {}
        self.tools = DomainTools(self.context, domains, analyses.maps)
        domains.c5_guard = self.tools.guard_with(analyses.check_handoff)

    @contextmanager
    def context(self, task):
        row = self.tasks.get(task.taskId)
        if not row:
            raise HTTPException(409,'CLI task does not belong to this process')
        with notes.lock, library_api.LOCK, guide_api.LOCK, guide_scopes.LOCK, c3.LOCK, c5.LOCK:
            root = self.domains.active(row['path'])
            with self.domains.db(root).begin() as db:
                yield root, db

    def make_runner(self, provider, session=None):
        executable, process, _ = self.providers[provider]
        cls = CodexCliRunner if provider == 'codex' else ClaudeCodeCliRunner
        return cls(executable, session, self.tools, process)

    def ready(self, path):
        root=self.domains.active(path)
        identity=self.domains.ident(root)
        result=[]
        for provider in ('codex','claude'):
            if provider not in self.providers:
                result.append(dict(provider=provider,status='isolation_required', enabled=False, canStart=False, actualMcp=None))
                continue
            runner=self.make_runner(provider)
            caps=runner.capabilities()
            if caps['status']=='probe_passed':
                models=self.providers[provider][2]
                observed=any(row['task'].instance==identity and row['task'].provider==provider and
                    (caps['version'],row['task'].model) in row['runner'].observed and row['task'].model in models
                    for row in tuple(self.tasks.values()) if 'runner' in row)
                if observed:caps.update(status='mcp_observed',mcp=True,stream=True)
            result.append(dict(caps,enabled=caps['status']=='mcp_observed',canStart=caps['status'] in ('probe_passed','mcp_observed'),
                               actualMcp=caps.get('mcp'),models=list(self.providers[provider][2])))
        return result

    def discover(self, path, refresh=False):
        root=self.domains.active(path)
        identity=self.domains.ident(root)
        return [dict(row,selected=self.selected.get((identity,row['provider']))==row['installId'] and row['installId'] is not None)
                for row in self.installations.list(refresh)]

    def select_installation(self,path,provider,installation_id):
        """Explicit selection of verified discovery metadata, not permission to execute.

        Only a separately provisioned pinned profile can populate self.providers.
        This never invokes an executable, copies login or changes the OS.
        """
        root=self.domains.active(path)
        row=next((r for r in self.installations.list(True) if r['provider']==provider and r['trusted'] and r['installId']==installation_id),None)
        if not row:raise HTTPException(409,'Installation changed or signature is not trusted')
        self.selected[(self.domains.ident(root),provider)]=installation_id
        return dict(row,selected=True,ready=False,required='dedicated isolated CLI profile and live MCP verification')

    def authorize(self,data):
        """Issue a transport-specific root scope and single-use task grant; no API key required."""
        if not data.allowUnknownBilling or not data.allowDomainPreview:
            raise HTTPException(422,'Explicit external usage and domain-preview consent required')
        if data.provider not in self.providers:
            raise HTTPException(409,'CLI execution disabled: trusted isolated provider is not configured')
        if data.model not in self.providers[data.provider][2]:
            raise HTTPException(403,'Model not configured by trusted host')
        caps=self.make_runner(data.provider).capabilities()
        if caps['status'] not in ('probe_passed','mcp_observed'):
            raise HTTPException(409,caps['status'])
        transport=data.provider+'-cli'
        capabilities=['knowledge-expand','skill-preview','domain-draft'] if data.goal=='expand' else ['domain-draft','skill-preview']
        with self.lock,notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK,c5.LOCK,self.grants.lock:
            root=self.domains.active(data.path)
            identity=guide_api.profile_id(root);profile=guide_api.load_profile(self.domains.home,identity)
            with self.domains.db(root).begin() as db:
                ctx=library_api.context(self.domains.home,root,db)
                self.analyses.maps.guard_scope(ctx,data.galaxyIds)
                if any(uid not in ctx["records"] or uid in ctx["aliases"] or not set(library_api.info(ctx,uid)["galaxyIds"])<=set(data.galaxyIds) for uid in data.noteIds):
                    raise HTTPException(403,"Requested note is outside the complete authorized scope")
                if not all(library_api.policy_for(ctx['policy'],set(data.galaxyIds)).values()):
                    raise HTTPException(403,'Scope does not permit sharing')
                scope=guide_scopes.create(guide_scopes.ScopeRequest(path=data.path,label='External CLI task',
                    galaxyIds=data.galaxyIds,noteIds=data.noteIds,maxCalls=1,maxInputChars=data.maxInputChars),
                    identity,profile,ctx,transport=transport)
                sid=scope['id']
                try:
                    saved,_=guide_scopes.get_scope(sid,identity,profile,ctx)
                    saved.update(model=data.model,service=transport,changeActions=['domain'],changePolicyRevision=ctx['policy']['revision'],changeRevision=1)
                    grant=self.grants.create_cli(s10_grants.Create(path=data.path,scopeId=sid,purpose='task',maxCalls=1,
                        maxInputChars=data.maxInputChars,maxOutputTokens=data.maxOutputTokens,maxFeeCents=None,
                        ttlSeconds=data.ttlSeconds,allowPaid=True,capabilities=capabilities),identity,profile,ctx,transport=transport,model=data.model,goal=data.goal)
                    scope=guide_scopes.get(sid,identity,profile,ctx)
                except Exception:
                    guide_scopes.cancel(sid,identity,profile,ctx)
                    raise
                return dict(scopeId=sid,grantId=grant['id'],grantRevision=grant['version'],scope=scope,grant=grant,usageUnknown=True)

    def grant_row(self, task, row):
        root=self.domains.active(row['path'])
        if self.domains.ident(root)!=task.instance:
            raise HTTPException(409,'Workspace identity changed')
        identity=guide_api.profile_id(root)
        profile=guide_api.load_profile(self.domains.home,identity)
        policy=library_api.load_policy(self.domains.home,root)
        for capability in row['capabilities']:
            grant=self.grants.guard(task.grantId,identity,profile,policy['revision'],task.scopeId,capability,transport=task.provider+'-cli',model=task.model)
        scope, chain=guide_scopes.get_scope(task.scopeId,identity,profile,{'policy':policy})
        if any(s.get('transport','native')!=task.provider+'-cli' for s in chain):
            raise HTTPException(403,'Scope transport changed')
        if chain[-1]['id']!=task.parentScopeId or chain[-1].get('changeRevision',0)!=task.parentScopeRevision:
            raise HTTPException(409,'Parent scope changed')
        if grant.get('cliGoal')!=task.goal:
            raise HTTPException(403,'Grant goal mismatch')
        if grant['version'] != task.grantRevision:
            raise HTTPException(409,'Grant revision changed')
        return grant

    def authorize_task(self, task):
        # Scope is separately checked before each domain read or publication;
        # grant guard checks profile, active workspace, policy, expiry, capabilities.
        try:
            row=self.tasks[task.taskId]
            with self.grants.lock:
                self.grant_row(task,row)
            return True
        except (HTTPException, KeyError, OSError, ValueError):
            return False

    def start(self,data):
        if data.provider not in self.providers:
            raise HTTPException(409,'CLI execution disabled: trusted isolated provider is not configured')
        if data.model not in self.providers[data.provider][2]:
            raise HTTPException(403,'Model not configured by trusted host')
        if not data.allowUnknownBilling:
            raise HTTPException(422,'External CLI usage and subscription charges cannot be hard-capped; explicit consent required')
        caps=self.make_runner(data.provider).capabilities()
        if caps['status'] not in ('probe_passed','mcp_observed'):
            raise HTTPException(409,caps['status'])
        capabilities=('knowledge-expand','skill-preview','domain-draft') if data.goal=='expand' else ('domain-draft','skill-preview')
        tools=('knowledge.query','knowledge.expand','knowledge.graph.list','proposal.preview') if data.goal=='expand' else ('universe.list','universe.draft.create','proposal.preview')
        with self.lock, notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK,c5.LOCK,self.grants.lock:
            root=self.domains.active(data.path)
            identity=guide_api.profile_id(root);profile=guide_api.load_profile(self.domains.home,identity)
            if profile.get('key') and profile['key'] in data.intent:
                raise HTTPException(422,'Intent contains configured secret')
            with self.domains.db(root).begin() as db:
                ctx=library_api.context(self.domains.home,root,db)
                scope=self.grants.validate_scope(data.scopeId,identity,profile,ctx,transport=data.provider+'-cli')
                self.analyses.maps.guard_scope(ctx,scope['galaxyIds'])
                if not all(library_api.policy_for(ctx['policy'],set(scope['galaxyIds'])).values()):
                    raise HTTPException(403,'Scope does not permit sharing')
                for capability in capabilities:
                    grant=self.grants.guard(data.grantId,identity,profile,ctx['policy']['revision'],data.scopeId,capability,transport=data.provider+'-cli',model=data.model)
                if grant.get('cliGoal')!=data.goal:
                    raise HTTPException(403,'Grant goal mismatch')
                if grant['version'] != data.grantRevision or grant['purpose']!='task':
                    raise HTTPException(409,'Task grant stale or unavailable')
                if not grant['allowPaid'] or grant['maxFeeCents'] is not None:
                    raise HTTPException(409,'External CLI cannot honor a finite fee cap')
                skillId='builtin:analysis' if data.goal=='expand' else 'builtin:domain'
                guide_skills.selected(db,skillId,1)
                # This is a local grant reservation, NOT a guarantee of external token metering.
                cap=grant['outputPerCall'];cost=len(data.intent)
                if scope['calls']>=scope['maxCalls'] or scope['chars']+cost>scope['maxInputChars']:
                    raise HTTPException(429,'Parent scope budget exhausted')
                if grant['calls']>=grant['maxCalls'] or grant['inputChars']+cost>grant['maxInputChars'] or grant['outputTokens']+cap>grant['maxOutputTokens']:
                    raise HTTPException(429,'Task budget exhausted')
                request=(self.domains.ident(root),data.requestId)
                if request in self.requests:
                    raise HTTPException(409,'Duplicate request')
                if len(self.tasks)>=100:
                    raise HTTPException(429,'CLI task limit reached')
                task_id=str(uuid4())
                task=TaskEnvelope(taskId=task_id,requestId=data.requestId,workspaceId=json.loads((root/'universe.json').read_text('utf8'))['id'],
                    instance=self.domains.ident(root),scopeId=data.scopeId,grantId=data.grantId,grantRevision=grant['version']+1,
                    parentScopeId=scope['id'],parentScopeRevision=scope.get('changeRevision',0),provider=data.provider,model=data.model,
                    skillId=skillId,skillVersion=1,intent=data.intent,goal=data.goal,tools=tools,shareTitles=data.shareTitles,
                    timeout=data.timeout,allowUnknownBilling=True)
                scope['calls']+=1;scope['chars']+=cost
                grant['calls']+=1;grant['inputChars']+=cost;grant['outputTokens']+=cap;grant['feeUnknown']=True;grant['version']+=1
                row=dict(path=data.path,task=task,capabilities=capabilities)
                self.tasks[task_id]=row;self.requests[request]=task_id
                session=Session(task,1,20,grant['expiresAt'],1,self.authorize_task)
                runner=self.make_runner(data.provider,session);row['runner']=runner
        # Never hold workspace locks while starting an external process or waiting.
        try:
            runner.start(task)
        except (Fault, OSError, ValueError) as exc:
            raise HTTPException(409,'CLI start failed; reserved usage was not restored') from exc
        return dict(taskId=task_id,grantRevision=task.grantRevision,usageUnknown=True,status='queued')

    def access(self,path,task_id,require_live=True):
        row=self.tasks.get(task_id)
        if not row or self.domains.ident(self.domains.active(path)) != row['task'].instance:
            raise HTTPException(404,'CLI task unavailable')
        if require_live:
            if not self.authorize_task(row['task']):
                raise HTTPException(409,'CLI grant revoked, expired or changed')
            self.tools.preflight(row['task'])
        return row['runner']

    def status(self,path,task_id):
        return self.access(path,task_id).inspect(task_id)

    def cancel(self,path,task_id):
        self.access(path,task_id,False).cancel(task_id)
        return dict(taskId=task_id,status='cancel-requested')

    def publish(self,path,task_id,graph_id,version):
        return self.access(path,task_id).publish_graph(task_id,graph_id,version)

    def preview(self,path,task_id,graph_id,version,selected,planet_id):
        return self.access(path,task_id).preview_selection(task_id,graph_id,version,selected,planet_id)

    def activate(self,path,task_id,proposal_id,version):
        return self.access(path,task_id).activate(task_id,proposal_id,version)
