"""User-initiated local MCP session. Never starts a process or probes login."""
from threading import Event
from pathlib import Path
import json
import sys
import re
from pydantic import BaseModel, ConfigDict
from cli_runner import Runner, Job, Fault, REQUIRED
from cli_mcp import bridge, OUTPUTS, InventoryObservation
from cli_domain import SCHEMAS

READ='external.task.read'
FINISH='external.task.finish'
VERSION='external-user-session-v1'

class Empty(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)

class TaskRead(Empty):
    intent:str
    goal:str
    tools:list[str]
    instruction:str

class Finish(Empty):
    complete:bool


def model_id(value):
    """A displayed shell command must never contain caller-controlled syntax."""
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}",value):
        raise ValueError("invalid_external_model")
    return value


def instructions(provider,url,model,tools):
    """Token supplied separately from command/history, never embed it in config."""
    model=model_id(model)
    match=re.fullmatch(r"http://127[.]0[.]0[.]1:([0-9]{1,5})/mcp",url) if type(url) is str else None
    if provider not in ('codex','claude') or not match or not 1<=int(match[1])<=65535:
        raise ValueError("invalid_external_endpoint")
    if type(tools) is not tuple or not tools or any(type(t) is not str or t not in SCHEMAS for t in tools):
        raise ValueError("invalid_external_tools")
    if provider=='codex':
        command=("codex --sandbox read-only --ask-for-approval never --model '"+model+"' -c 'mcp_servers.sky.url=\""+url+"\"' "
                 "-c 'mcp_servers.sky.bearer_token_env_var=\"SKY_MCP_TOKEN\"'")
    else:
        config=json.dumps({'mcpServers':{'sky':{'type':'http','url':url,'headers':{'Authorization':'Bearer ${SKY_MCP_TOKEN}'}}}},separators=(',',':'))
        allowed=",".join("mcp__sky__"+n.replace(".","_") for n in (*tools,READ,FINISH))
        command="claude --model '"+model+"' --tools '' --permission-mode dontAsk --allowedTools '"+allowed+"' --strict-mcp-config --mcp-config '"+config+"'"
    return dict(shell='PowerShell',tokenSetup='$env:SKY_MCP_TOKEN = [System.Net.NetworkCredential]::new("", (Read-Host "Paste this expiring task token" -AsSecureString)).Password',
                command=command,prompt='Call sky external_task_read first. Use only its allowed sky tools to complete this task. Call external_task_finish after all required tool receipts.',
                cleanup='Remove-Item Env:SKY_MCP_TOKEN',
                warning='Run yourself in a trusted signed-in CLI. Product does not start, inspect or sandbox this process; its local permissions and billing are yours. Do not share the token.')


class ExternalJob(Job):
    def __init__(self,runner,task):
        super().__init__(runner,task,VERSION)
        self.ready=Event();self.finished=Event();self.setup=None;self.read=False;self.mcpSeen=False
        self.inventory=InventoryObservation()

    def execute(self):
        t=self.task;attempt=self.attempt
        names=(*t.tools,READ,FINISH)
        ins={**SCHEMAS,READ:Empty,FINISH:Empty}
        outs={**OUTPUTS,READ:TaskRead,FINISH:Finish}
        def invoke(name,args):
            self.guard()
            if name==READ:
                Empty.model_validate(args)
                with self.lock:
                    self.read=True;self.mcpSeen=True
                    return dict(intent=t.intent,goal=t.goal,tools=[n.replace('.','_') for n in t.tools],
                               instruction='Use only the supplied tools. Candidate previews are not approved writes. Finish after required receipts; user approval is separate.')
            if name==FINISH:
                Empty.model_validate(args)
                with self.lock:
                    required=set(REQUIRED[t.goal])
                    if t.goal=='expand' and 'knowledge.graph.list' in t.tools:required.add('knowledge.graph.list')
                    if not self.read or not required<=set(self.called):raise Fault('missing_receipt')
                    self.finished.set()
                    return dict(complete=True)
            if name not in t.tools or not self.read or self.finished.is_set():raise Fault('read_required_or_late')
            return self.call(name,args,attempt)
        try:
            with bridge(names,invoke,input_schemas=ins,output_schemas=outs,guard=self.guard,inventory=self.inventory,
                        stdio_task=t.taskId if self.runner.transport=="stdio" else None,
                        disconnected=lambda: self.stop("cancelled") if not self.finished.is_set() else None) as (url,token):
                with self.lock:
                    self.guard();self.setup=dict(mcpUrl=url,token=token,instructions=instructions(t.provider,url,t.model,t.tools),
                        providerVerified=False,actualMcp=None,mcpInventoryObserved=None,autoLaunch=False);self.state='started';self.emit('started')
                    if self.runner.transport=="stdio":
                        self.setup["instructions"]["command"]=""
                        self.setup["stdio"]=dict(
                            python=Path(sys.executable).absolute().as_posix(),
                            adapter=Path(__file__).resolve().with_name("cli_mcp_stdio.py").as_posix(),
                            taskId=t.taskId,requestId=t.requestId,grantId=t.grantId,scopeId=t.scopeId,
                            provider=t.provider,model=t.model,goal=t.goal)
                    self.ready.set()
                while not self.finished.wait(.05):self.guard()
                self.guard()
        finally:
            self.ready.set()
            with self.lock:self.setup=None


class ExternalRunner(Runner):
    def __init__(self,provider,session,dispatch,transport="http"):
        self.transport=transport
        super().__init__(Path('external-user-session'),session,dispatch)
        self.provider=provider

    def start(self,task):
        if task.provider!=self.provider or not set(REQUIRED[task.goal])<=set(task.tools)<=SCHEMAS.keys():raise Fault('unauthorized')
        self.session.check(task)
        with self.lock:
            job=ExternalJob(self,task)
            try:self.session.begin(task,reserve=lambda:self.journal.begin(task,VERSION))
            except FileExistsError:raise Fault('duplicate_request_or_restart') from None
            self.jobs[task.taskId]=job;job.launch()
        return task.taskId

    def connection(self,tid):
        job=self.job(tid)
        if not job.ready.wait(3):
            job.stop('timeout');raise Fault('external_endpoint_unavailable')
        with job.lock:
            if job.setup is None:raise Fault('external_endpoint_unavailable')
            setup=job.setup;job.setup=None
            return setup

    def inspect(self,tid):
        result=super().inspect(tid);job=self.job(tid)
        return dict(result,externalSession=True,providerVerified=False,autoLaunch=False,
                    actualMcp=True if job.mcpSeen else None,mcpInventoryObserved=job.inventory.observed(),usageUnknown=True)

    def resume(self,*args):raise Fault('external_session_once_only')
