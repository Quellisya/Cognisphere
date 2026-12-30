"""Host-owned #129 CLI tasks; no browser-supplied binary paths or execution callbacks."""
from contextlib import contextmanager
from threading import RLock
from typing import Literal
from uuid import uuid4
import json

from fastapi import HTTPException
from pydantic import Field, field_validator
import c3_changes as c3
import c5_analysis as c5
import guide_api, guide_scopes, guide_skills, library_api, notes
import s10_grants
from cli_domain import DomainTools
from cli_installations import Discovery, native_path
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


class ExternalAuthorize(Authorize):
    userRunsAgent: Literal[True]
    installationId: c3.KEY | None = None

    @field_validator('model',mode='before')
    @classmethod
    def valid_external_model(cls,value):
        from cli_external_session import model_id
        return model_id(value)


class ExternalStart(Start):
    transport: Literal["http","stdio"] = "http"
    userRunsAgent: Literal[True]
    installationId: c3.KEY | None = None

    @field_validator('model',mode='before')
    @classmethod
    def valid_external_model(cls,value):
        from cli_external_session import model_id
        return model_id(value)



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

    def _check_real_deployment(self, root, provider, model=None):
        """Fail closed before any real profile probe or grant reservation.

        An explicit workspace install selection is necessary but insufficient.
        No production endpoint/egress verifier is installed in this release.
        Synthetic test peers use a patched runner; built-in real runners reject
        non-PinnedProcess isolation on their own.
        """
        from cli_process import PinnedProcess
        if provider not in self.providers:
            raise HTTPException(409, 'CLI execution disabled: trusted isolated provider is not configured')
        _, pinned, models = self.providers[provider]
        if model is not None and model not in models:
            raise HTTPException(403, 'Model not configured by trusted host')
        if type(pinned) is not PinnedProcess:
            return
        identity = self.domains.ident(root)
        selected = self.selected.get((identity, provider))
        if not selected:
            raise HTTPException(409, 'selection_required')
        installed = next((row for row in self.installations.list(True)
                          if row.get('provider') == provider and row.get('trusted')
                          and row.get('installId') == selected), None)
        if not installed or installed.get('sha256') != pinned.sha256:
            raise HTTPException(409, 'installation_changed')
        # Future verified deployment evidence must be bound to current
        # workspace/profile instance and policy revision here and in evaluation.
        raise HTTPException(409, 'deployment_policy_required')

    def ready(self, path):
        root=self.domains.active(path)
        identity=self.domains.ident(root)
        result=[]
        for provider in ('codex','claude'):
            if provider not in self.providers:
                result.append(dict(provider=provider,status='isolation_required', enabled=False, canStart=False, actualMcp=None))
                continue
            try:self._check_real_deployment(root,provider)
            except HTTPException as exc:
                result.append(dict(provider=provider,status=exc.detail,enabled=False,canStart=False,actualMcp=None))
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
        with self.lock:
            root=self.domains.active(path);instance=self.domains.ident(root);profile_id=guide_api.profile_id(root)
            row=next((r for r in self.installations.list(True) if r['provider']==provider and r['trusted'] and r['installId']==installation_id),None)
            if not row:raise HTTPException(409,'Installation changed or signature is not trusted')
            active=self.domains.active(path)
            if active!=root or self.domains.ident(active)!=instance or guide_api.profile_id(active)!=profile_id:
                raise HTTPException(409,'manual_installation_workspace_changed')
            self.selected[(instance,provider)]=installation_id
            return dict(row,selected=True,ready=False,required='dedicated isolated CLI profile and live MCP verification')

    def _manual_native(self,root,provider,installation_id):
        # Optional explicit metadata selection, independent of execution or login.
        # Caller holds self.lock and the existing workspace/policy/grant locks.
        if installation_id is None:return None
        identity=self.domains.ident(root)
        if self.selected.get((identity,provider))!=installation_id:
            raise HTTPException(409,'manual_installation_selection_required')
        row=next((r for r in self.installations.list(True) if r['provider']==provider and r['trusted'] and r['installId']==installation_id),None)
        if not row or native_path(row.get('path'),provider)!=row['path']:
            raise HTTPException(409,'manual_installation_changed')
        return dict(installationId=row['installId'],path=row['path'],sha256=row['sha256'],version=row['version'],signer=row['signer'],workspaceBinding=identity)

    def authorize(self,data):
        return self._authorize(data, external=False)

    def authorize_external(self,data:ExternalAuthorize):
        return self._authorize(data, external=True)

    def _authorize(self,data,*,external):
        """Issue a transport-specific root scope and single-use task grant; no API key required."""
        if not data.allowUnknownBilling or not data.allowDomainPreview:
            raise HTTPException(422,'Explicit external usage and domain-preview consent required')
        if not external:
            if data.provider not in self.providers:
                raise HTTPException(409,'CLI execution disabled: trusted isolated provider is not configured')
            if data.model not in self.providers[data.provider][2]:
                raise HTTPException(403,'Model not configured by trusted host')
            self._check_real_deployment(self.domains.active(data.path),data.provider,data.model)
            caps=self.make_runner(data.provider).capabilities()
            if caps['status'] not in ('probe_passed','mcp_observed'):
                raise HTTPException(409,caps['status'])
        transport=data.provider+'-cli'
        capabilities=['knowledge-expand','skill-preview','domain-draft'] if data.goal=='expand' else ['domain-draft','skill-preview']
        with self.lock,notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK,c5.LOCK,self.grants.lock:
            root=self.domains.active(data.path)
            identity=guide_api.profile_id(root)
            manual_native=self._manual_native(root,data.provider,data.installationId) if external else None
            if manual_native:
                active=self.domains.active(data.path)
                if active!=root or self.domains.ident(active)!=manual_native['workspaceBinding'] or guide_api.profile_id(active)!=identity:
                    raise HTTPException(409,'manual_installation_workspace_changed')
            profile=guide_api.load_profile(self.domains.home,identity)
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
                sid=scope['id'];grant=None
                try:
                    saved,_=guide_scopes.get_scope(sid,identity,profile,ctx)
                    saved.update(model=data.model,service=transport,changeActions=['domain'],changePolicyRevision=ctx['policy']['revision'],changeRevision=1)
                    grant=self.grants.create_cli(s10_grants.Create(path=data.path,scopeId=sid,purpose='task',maxCalls=1,
                        maxInputChars=data.maxInputChars,maxOutputTokens=data.maxOutputTokens,maxFeeCents=None,
                        ttlSeconds=data.ttlSeconds,allowPaid=True,capabilities=capabilities),identity,profile,ctx,transport=transport,model=data.model,goal=data.goal)
                    self.grants.rows[grant['id']]['externalSession']=external
                    saved['externalSession']=external
                    if manual_native:
                        self.grants.rows[grant['id']]['manualNativeId']=manual_native['installationId']
                        saved['manualNativeId']=manual_native['installationId']
                    scope=guide_scopes.get(sid,identity,profile,ctx)
                    if manual_native:
                        active=self.domains.active(data.path)
                        if active!=root or self.domains.ident(active)!=manual_native['workspaceBinding'] or guide_api.profile_id(active)!=identity:
                            raise HTTPException(409,'manual_installation_workspace_changed')
                except Exception:
                    if manual_native and grant is not None:
                        row=self.grants.rows[grant['id']];row['revoked']=True;row['version']+=1
                    guide_scopes.cancel(sid,identity,profile,ctx)
                    raise
                result=dict(scopeId=sid,grantId=grant['id'],grantRevision=grant['version'],scope=scope,grant=grant,usageUnknown=True,externalSession=external)
                if manual_native:result['manualNative']=dict(installationId=manual_native['installationId'],workspaceBinding=manual_native['workspaceBinding'])
                return result

    def grant_row(self, task, row):
        root=self.domains.active(row['path'])
        if self.domains.ident(root)!=task.instance:
            raise HTTPException(409,'Workspace identity changed')
        if not row.get('externalSession',False):self._check_real_deployment(root,task.provider,task.model)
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
        if bool(grant.get('externalSession',False))!=bool(row.get('externalSession',False)) or any(bool(s.get('externalSession',False))!=bool(row.get('externalSession',False)) for s in chain):
            raise HTTPException(403,'CLI session transport changed')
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
            # Match the reentrant subset of the normal lock order. Do not
            # reacquire non-reentrant notes.lock: DomainTools publication calls
            # this guard while already holding it; no note data is read here.
            with library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK,c5.LOCK,self.grants.lock:
                self.grant_row(task,row)
            return True
        except (HTTPException, KeyError, OSError, ValueError):
            return False

    def start(self,data):
        return self._start(data,external=False)

    def start_external(self,data:ExternalStart):
        if data.transport == "stdio":
            from pathlib import Path
            import ssl
            try:
                if not getattr(ssl, "HAS_PSK", False) or not Path(__file__).with_name("cli_mcp_stdio.py").is_file():
                    raise ValueError()
                ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).set_ciphers("ECDHE-PSK-CHACHA20-POLY1305")
            except (ValueError, ssl.SSLError):
                raise HTTPException(501, "stdio_unavailable") from None
        return self._start(data,external=True)

    def _start(self,data,*,external):
        if not data.allowUnknownBilling:
            raise HTTPException(422,'External CLI usage and subscription charges cannot be hard-capped; explicit consent required')
        if not external:
            if data.provider not in self.providers:
                raise HTTPException(409,'CLI execution disabled: trusted isolated provider is not configured')
            if data.model not in self.providers[data.provider][2]:
                raise HTTPException(403,'Model not configured by trusted host')
            self._check_real_deployment(self.domains.active(data.path),data.provider,data.model)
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
            def validate_start(db,profile):
                ctx=library_api.context(self.domains.home,root,db)
                scope=self.grants.validate_scope(data.scopeId,identity,profile,ctx,transport=data.provider+'-cli')
                self.analyses.maps.guard_scope(ctx,scope['galaxyIds'])
                if not all(library_api.policy_for(ctx['policy'],set(scope['galaxyIds'])).values()):
                    raise HTTPException(403,'Scope does not permit sharing')
                for capability in capabilities:
                    grant=self.grants.guard(data.grantId,identity,profile,ctx['policy']['revision'],data.scopeId,capability,transport=data.provider+'-cli',model=data.model)
                if bool(grant.get('externalSession',False))!=external or bool(scope.get('externalSession',False))!=external:
                    raise HTTPException(403,'CLI session transport mismatch')
                if grant.get('cliGoal')!=data.goal:
                    raise HTTPException(403,'Grant goal mismatch')
                if external and (grant.get('manualNativeId')!=data.installationId or scope.get('manualNativeId')!=data.installationId):
                    raise HTTPException(409,'manual_installation_grant_mismatch')
                return ctx,scope,grant
            manual_native=None
            if external and data.installationId is not None:
                # Preflight before expensive OS discovery; never keep an old DB
                # snapshot or an expired/revised grant across that operation.
                with self.domains.db(root).begin() as db:
                    _,_,preflight_grant=validate_start(db,profile)
                    if preflight_grant['version']!=data.grantRevision or preflight_grant['purpose']!='task':
                        raise HTTPException(409,'Task grant stale or unavailable')
                manual_native=self._manual_native(root,data.provider,data.installationId)
                active=self.domains.active(data.path)
                if active!=root or self.domains.ident(active)!=manual_native['workspaceBinding'] or guide_api.profile_id(active)!=identity:
                    raise HTTPException(409,'manual_installation_workspace_changed')
                profile=guide_api.load_profile(self.domains.home,identity)
                if profile.get('key') and profile['key'] in data.intent:
                    raise HTTPException(422,'Intent contains configured secret')
            # Fresh policy, active scope, grant revision/expiry and binding after
            # all expensive OS discovery. Old/fallback routes validate once.
            with self.domains.db(root).begin() as db:
                ctx,scope,grant=validate_start(db,profile)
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
                if manual_native:
                    # Both leases can expire independently. Recheck identity
                    # first, then the exact live scope and grant immediately
                    # before reservation; no further discovery, file reads or
                    # profile/DB work follows either lease check.
                    active=self.domains.active(data.path)
                    if active!=root or self.domains.ident(active)!=manual_native['workspaceBinding'] or guide_api.profile_id(active)!=identity:
                        raise HTTPException(409,'Task grant stale or unavailable')
                    fresh_scope=self.grants.validate_scope(data.scopeId,identity,profile,ctx,transport=data.provider+'-cli')
                    if fresh_scope is not scope or fresh_scope['identity']!=identity or fresh_scope['id']!=task.parentScopeId or fresh_scope.get('changeRevision',0)!=task.parentScopeRevision or fresh_scope.get('manualNativeId')!=data.installationId:
                        raise HTTPException(409,'Task scope stale or unavailable')
                    fresh=self.grants.guard(data.grantId,identity,profile,ctx['policy']['revision'],data.scopeId,capabilities[0],transport=data.provider+'-cli',model=data.model)
                    if fresh is not grant or fresh['version']!=data.grantRevision or fresh.get('manualNativeId')!=data.installationId:
                        raise HTTPException(409,'Task grant stale or unavailable')
                scope['calls']+=1;scope['chars']+=cost
                grant['calls']+=1;grant['inputChars']+=cost;grant['outputTokens']+=cap;grant['feeUnknown']=True;grant['version']+=1
                row=dict(path=data.path,task=task,capabilities=capabilities,externalSession=external)
                if manual_native:
                    # Binding is host-derived and one-task only. Never claims the
                    # external process identity; never exposed in ordinary status.
                    row['manualNative']=dict(manual_native,taskId=task.taskId,requestId=task.requestId,grantId=task.grantId,
                        grantRevision=task.grantRevision,scopeId=task.scopeId,provider=task.provider,model=task.model,goal=task.goal)
                self.tasks[task_id]=row;self.requests[request]=task_id
                session=Session(task,1,20,grant['expiresAt'],1,self.authorize_task)
                if external:
                    from cli_external_session import ExternalRunner
                    runner=ExternalRunner(data.provider,session,self.tools,data.transport)
                else:runner=self.make_runner(data.provider,session)
                row['runner']=runner
        # Never hold workspace locks while starting an external process or waiting.
        try:
            runner.start(task)
        except (Fault, OSError, ValueError) as exc:
            raise HTTPException(409,'CLI start failed; reserved usage was not restored') from exc
        result=dict(taskId=task_id,grantRevision=task.grantRevision,usageUnknown=True,status='queued',externalSession=external)
        if external:
            result.update(runner.connection(task_id))
            if 'manualNative' in row:result['manualNative']=dict(row['manualNative'])
        return result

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
        row=self.tasks.get(task_id)
        if row and row.get('externalSession'):
            # On revoke/expiry retain only minimal terminal metadata, never old scope receipts.
            runner=self.access(path,task_id,False)
            if not self.authorize_task(row['task']):
                runner.cancel(task_id)
                return dict(taskId=task_id,status='revoked-or-expired',externalSession=True,providerVerified=False,actualMcp=None,mcpInventoryObserved=None)
            self.tools.preflight(row['task'])
            return runner.inspect(task_id)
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
