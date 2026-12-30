"""E1 local runner. The host owns grants and the isolated process launcher."""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading
from cli_process import PinnedProcess, ProcessFault
from cli_receipts import ReceiptJournal, operation_id
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, time
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

Key = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_][a-zA-Z0-9_.:/-]{0,159}$")]
REQUIRED = {"expand": ("knowledge.query", "knowledge.expand"),
            "draft": ("universe.list", "universe.draft.create"),
            "evidence": ("learning.evidence.verify",),
            "preview": ("proposal.preview",), "query": ("knowledge.query",)}


class TaskEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    version: Literal[2] = 2
    taskId: Key
    requestId: Key
    workspaceId: Key
    instance: Key
    scopeId: Key
    grantId: Key
    grantRevision: int = Field(ge=1)
    parentScopeId: Key
    parentScopeRevision: int = Field(ge=0)
    provider: Literal["codex", "claude"]
    model: Key
    skillId: Key
    skillVersion: int = Field(ge=1)
    intent: str = Field(min_length=1, max_length=4000)
    goal: Literal["expand", "draft", "evidence", "preview", "query"]
    tools: tuple[Key, ...] = Field(min_length=1, max_length=12)
    shareTitles: bool = False
    timeout: int = Field(ge=1, le=600)
    allowUnknownBilling: bool = False
    maxTokens: int | None = None
    maxFeeCents: int | None = None


class AgentRunner(Protocol):
    def capabilities(self) -> dict: ...
    def start(self, task: TaskEnvelope) -> str: ...
    def events(self, taskId: str, cursor: int = 0) -> list: ...
    def inspect(self, taskId: str) -> dict: ...
    def pause(self, taskId: str) -> None: ...
    def cancel(self, taskId: str) -> None: ...
    def resume(self, taskId: str, cursor: int) -> None: ...


class Fault(Exception):
    pass


class Session:
    """One explicit grant. Only a trusted host supplies authorize and the template."""
    def __init__(self, template, launches, tools, expires, concurrency, authorize):
        if not (1 <= launches <= 1000 and 1 <= tools <= 1000 and 1 <= concurrency <= 16):
            raise Fault("invalid_budget")
        self.template = template
        self.launches, self.tools = launches, tools
        self.expires, self.concurrency = expires, concurrency
        self.authorize = authorize
        self.active = 0
        self.revoked = False
        self.lock = threading.RLock()
        self.ids = set()
        self.requests = set()

    def revoke(self):
        with self.lock:
            self.revoked = True

    def check(self, task):
        with self.lock:
            if self.revoked or time() >= self.expires:
                raise Fault("revoked_or_expired")
            for field in TaskEnvelope.model_fields:
                if field not in ("taskId", "requestId", "intent", "goal", "tools"):
                    if getattr(task, field) != getattr(self.template, field):
                        raise Fault("scope_changed")
            if not set(task.tools) <= set(self.template.tools) or self.authorize(task) is not True:
                raise Fault("scope_changed")
            if task.maxTokens is not None or task.maxFeeCents is not None:
                raise Fault("unsupported_hard_limit")
            if not task.allowUnknownBilling:
                raise Fault("billing_consent_required")

    def begin(self, task, retry=False, reserve=None):
        with self.lock:
            self.check(task)
            if not retry and (task.taskId in self.ids or task.requestId in self.requests):
                raise Fault("duplicate")
            if self.active >= self.concurrency:
                raise Fault("busy")
            if self.launches <= 0 or (not retry and self.tools <= 0):
                raise Fault("budget")
            if reserve:
                reserve()
            self.ids.add(task.taskId)
            self.requests.add(task.requestId)
            self.active += 1
            self.launches -= 1

    def charge(self, task):
        with self.lock:
            self.check(task)
            if self.tools <= 0:
                raise Fault("budget")
            self.tools -= 1

    def end(self):
        with self.lock:
            self.active -= 1



def environment(cwd):
    return dict(TMP=cwd, TEMP=cwd, TMPDIR=cwd, LANG="C.UTF-8")


def pump(proc, consume, limit):
    while line := proc.stdout.readline(limit + 1):
        limit -= len(line)
        if limit < 0:
            raise Fault("output_limit")
        consume(line)


def probe(argv, isolation):
    data = bytearray()
    with TemporaryDirectory(prefix="agent-probe-") as cwd:
        with isolation(argv, cwd, environment(cwd), probing=True) as proc:
            proc.stdin.close()
            timer = threading.Timer(8, proc.kill)
            timer.start()
            try:
                pump(proc, data.extend, 131072)
                status = proc.wait(timeout=8)
            finally:
                timer.cancel()
                if proc.poll() is None:
                    proc.kill()
    return status, data.decode("utf8", "replace")


class Runner:
    def __init__(self, executable, session=None, dispatch=None, isolation=None):
        self.path = Path(executable)
        self.session, self.dispatch, self.isolation = session, dispatch, isolation
        self.preflight = dispatch.preflight if dispatch else None
        self.journal = ReceiptJournal(dispatch.domains.home) if dispatch else None
        self.observed = set()
        self.jobs = {}
        self.lock = threading.Lock()

    def probe(self, *args):
        return probe([self.path, *args], self.isolation)

    def verify_isolation(self):
        if type(self.isolation) is not PinnedProcess or Path(self.isolation.executable) != self.path:
            raise ProcessFault("isolation_required")
        self.isolation.verify()
        # An AppContainer SID and pinned binary alone do not prove that the
        # actual MCP endpoint and provider egress are correctly isolated.
        # This release has no verified deployment policy; stop before login
        # status or execution, including a statically injected real registry.
        raise ProcessFault("deployment_policy_required")

    def capabilities(self):
        result = dict(provider=self.provider, installed=self.path.is_file(), version=None, login=None,
                      mcp=None, mcpFlags=None, streamFlags=None, stream=None, status="unknown", isolation=False,
                      subscriptionUsage=None, quota=None)
        if not self.path.is_file():
            return result | dict(status="missing")
        expected = self.provider + (".exe" if os.name == "nt" else "")
        if not self.path.is_absolute() or self.path.name != expected or self.path.is_symlink():
            return result | dict(status="unsafe_path")
        if self.isolation is None:
            return result | dict(status="isolation_required")
        try:
            self.verify_isolation()
            code, version = self.probe("--version")
            result["isolation"] = True
            matched = re.search(r"\b\d+\.\d+\.\d+[-.a-zA-Z0-9]*", version)
            if code or not matched or self.provider not in version.lower():
                return result
            result["version"] = matched.group()
            self.detect(result)
            if result["login"] is False:
                result["status"] = "not_logged_in"
            elif result["streamFlags"] is False or result["mcpFlags"] is False:
                result["status"] = "unsupported"
            elif result["login"] and result["streamFlags"] and result["mcpFlags"]:
                result["status"] = "probe_passed"
                if self.session and (result["version"], self.session.template.model) in self.observed:
                    result.update(mcp=True, stream=True, status="mcp_observed")
        except ProcessFault as exc:
            result.update(status=str(exc), isolation=False)
        except (OSError, subprocess.SubprocessError, ValueError, Fault, AttributeError):
            pass
        return result

    def start(self, task):
        from cli_domain import SCHEMAS
        if task.provider != self.provider or not self.session or not self.dispatch:
            raise Fault("unauthorized")
        if not set(REQUIRED[task.goal]) <= set(task.tools) <= SCHEMAS.keys():
            raise Fault("unsupported_tool")
        self.session.check(task)
        if self.isolation is None:
            raise Fault("isolation_required")
        caps = self.capabilities()
        if caps["status"] not in ("probe_passed", "mcp_observed"):
            raise Fault(caps["status"])
        with self.lock:
            job = Job(self, task, caps["version"])
            try:
                self.session.begin(task, reserve=lambda: self.journal.begin(task, caps["version"]))
            except FileExistsError:
                raise Fault("duplicate_request_or_restart") from None
            self.jobs[task.taskId] = job
            job.launch()
        return task.taskId

    def history(self, taskId):
        """Trusted host only. Historical references never restore execution authority."""
        task = self.jobs[taskId].task if taskId in self.jobs else self.session.template
        if task.taskId != taskId:
            raise Fault("scope_changed")
        self.session.check(task)
        return self.journal.history(task, taskId)

    def record_commit(self, taskId, receipt):
        task = self.jobs[taskId].task if taskId in self.jobs else self.session.template
        history = self.history(taskId)
        if not any(row["reference"].get("proposalId") == receipt["proposalId"]
                   and row["reference"].get("version") == receipt["version"] for row in history["tools"]):
            raise Fault("missing_receipt")
        self.dispatch.check_committed(task, receipt)
        self.journal.committed(task, receipt)

    def job(self, taskId):
        if taskId not in self.jobs:
            raise Fault("unknown_task_or_restart")
        return self.jobs[taskId]

    def events(self, taskId, cursor=0):
        job = self.job(taskId)
        with job.lock:
            if cursor < 0 or cursor > len(job.log):
                raise Fault("cursor")
            return deepcopy(job.log[cursor:])

    def inspect(self, taskId):
        job = self.job(taskId)
        with job.lock:
            return dict(job.log[-1], status=job.state, receipts=deepcopy(job.receipts),
                        launchesLeft=self.session.launches, toolsLeft=self.session.tools)

    def publish_graph(self, taskId, graphId, version):
        """Explicit trusted UI action; never a model tool or automatic background write."""
        job = self.job(taskId)
        def authorized():
            try:
                self.session.check(job.task)
            except Fault:
                return False
            return job.state == "completed" and (graphId, version) in job.graphs
        with job.lock:
            if not authorized():
                raise Fault("missing_receipt")
            return self.dispatch.publish_graph(job.task, graphId, version, authorized)

    def preview_selection(self, taskId, graphId, version, selected, planetId):
        """Trusted UI handoff after the CLI has exited. Never starts another model."""
        from cli_domain import Preview
        job = self.job(taskId)
        args = Preview(graphId=graphId, version=version, selected=selected, planetId=planetId)
        with job.lock:
            if (job.state != "completed" or "proposal.preview" not in job.task.tools
                    or (graphId, version) not in job.graphs):
                raise Fault("missing_receipt")
            self.session.check(job.task)
            key = operation_id(job.task, "proposal.preview", args)
            if key in job.cache:
                public, index = job.cache[key]
                self.dispatch.revalidate(job.task, public)
                return deepcopy(job.receipts[index-1]["proposal"])
            self.session.charge(job.task)
            self.journal.reserve(job.task, key, "proposal.preview")
            public, receipt = self.dispatch(job.task, "proposal.preview", args)
            self.session.check(job.task)
            self.journal.finish(job.task, key, "proposal.preview", public)
            job.receipts.append(receipt)
            job.cache[key] = (public, len(job.receipts))
            job.proposals.add((public["proposalId"], public["version"]))
            job.emit("proposal_ready", proposalId=public["proposalId"], revision=public["version"],
                     receipt=len(job.receipts))
            return deepcopy(receipt["proposal"])

    def activate(self, taskId, proposalId, version):
        job = self.job(taskId)

        def authorized():
            try:
                self.session.check(job.task)
            except Fault:
                return False
            return job.state == "completed" and (proposalId, version) in job.proposals

        if not authorized():
            raise Fault("missing_receipt")
        return self.dispatch.activate(job.task, proposalId, version, authorized)

    def pause(self, taskId):
        self.job(taskId).stop("paused")

    def cancel(self, taskId):
        self.job(taskId).stop("cancelled")

    def resume(self, taskId, cursor):
        job = self.job(taskId)
        caps = self.capabilities()
        if caps["status"] not in ("probe_passed", "mcp_observed") or caps["version"] != job.version:
            raise Fault("capabilities_changed")
        with job.lock:
            if job.state != "paused" or cursor != len(job.log):
                raise Fault("cannot_resume")
            if self.journal.history(job.task, taskId)["unresolved"]:
                raise Fault("pending_tool")
            self.session.begin(job.task, retry=True)
            job.launch()


class CodexCliRunner(Runner):
    provider = "codex"
    features = ("shell_tool", "unified_exec", "hooks", "plugins", "multi_agent",
                "incremental_exec_tools")

    def detect(self, result):
        code, help_text = self.probe("exec", "--help")
        result["streamFlags"] = not code and all(x in help_text for x in (
            "--json", "--ephemeral", "--ignore-user-config", "--ignore-rules",
            "--no-subagents", "--web-search", "--disable", "--skip-git-repo-check",
            "--sandbox", "--model", "--config"))
        code, features = self.probe("features", "list")
        result["streamFlags"] &= not code and all(re.search("^"+f+r"\s", features, re.M)
                                             for f in self.features)
        code, mcp = self.probe("mcp", "add", "--help")
        result["mcpFlags"] = not code and "--bearer-token-env-var" in mcp and "--url" in mcp
        code, login = self.probe("login", "status")
        if not code and "Logged in" in login:
            result["login"] = True
        elif "not logged in" in login.lower():
            result["login"] = False

    def command(self, task, url):
        args = [self.path, "exec", "--json", "--ephemeral", "--ignore-user-config",
                "--ignore-rules", "--sandbox", "read-only", "--skip-git-repo-check",
                "--no-subagents", "--web-search", "disabled", "--model", task.model,
                "-c", 'mcp_servers.sky.url="'+url+'"',
                "-c", 'mcp_servers.sky.bearer_token_env_var="SKY_MCP_TOKEN"']
        for feature in self.features:
            args.extend(["--disable", feature])
        return args + ["-"]

    def terminal(self, event):
        kind = event["type"]
        if kind in ("error", "turn.failed") or event.get("item", {}).get("type") in (
                "command_execution", "file_change", "web_search"):
            raise Fault("provider_error")
        return kind == "turn.completed"


class ClaudeCodeCliRunner(Runner):
    provider = "claude"

    def detect(self, result):
        code, help_text = self.probe("--help")
        result["streamFlags"] = not code and all(x in help_text for x in (
            "--print", "--output-format", "stream-json", "--tools", "--verbose",
            "--no-session-persistence", "--permission-mode", "dontAsk", "--model",
            "--disable-slash-commands", "--setting-sources", "--allowedTools"))
        result["mcpFlags"] = not code and all(x in help_text for x in ("--strict-mcp-config", "--mcp-config"))
        code, status = self.probe("auth", "status")
        login = json.loads(status).get("loggedIn")
        if isinstance(login, bool) and code == (0 if login else 1):
            result["login"] = login

    def command(self, task, url):
        config = dict(mcpServers=dict(sky=dict(type="http", url=url,
                           headers={"Authorization": "Bearer ${SKY_MCP_TOKEN}"})))
        return [self.path, "-p", "--verbose", "--output-format", "stream-json",
                "--model", task.model, "--no-session-persistence", "--tools", "",
                "--disable-slash-commands", "--setting-sources", "", "--permission-mode",
                "dontAsk", "--strict-mcp-config", "--mcp-config", json.dumps(config),
                "--allowedTools", ",".join("mcp__sky__"+x.replace(".", "_") for x in task.tools)]

    def terminal(self, event):
        if event["type"] == "result":
            if event.get("is_error") is not False or event.get("subtype") != "success":
                raise Fault("provider_error")
            return True
        return False



class Job:
    def __init__(self, runner, task, version):
        self.runner, self.task, self.version = runner, task, version
        self.lock = threading.RLock()
        self.log, self.receipts = [], []
        self.attempt_number = 0
        self.cache = {}
        self.created = monotonic()
        self.usage = None
        self.state = "accepted"
        self.emit("accepted")

    def emit(self, kind, **extra):
        with self.lock:
            t = self.task
            self.log.append(dict(type=kind, taskId=t.taskId, requestId=t.requestId,
                                 provider=t.provider, model=t.model, version=self.version,
                                 cursor=len(self.log)+1, grantRevision=t.grantRevision,
                                 parentScopeRevision=t.parentScopeRevision, attempt=self.attempt_number,
                                 elapsedMs=int((monotonic()-self.created)*1000),
                                 usage=self.usage, **extra))

    def launch(self):
        self.attempt_number += 1
        self.state = "queued"
        self.reason = None
        self.usage = None
        self.proc = None
        self.progress = False
        self.terminal = False
        self.called = []
        self.graphs = set()
        self.proposals = set()
        self.attempt = object()
        self.deadline = monotonic() + self.task.timeout
        self.emit("queued")
        self.worker = threading.Thread(target=self.run, daemon=True)
        self.worker.start()

    def stop(self, reason):
        with self.lock:
            if self.state in ("completed", "paused") and reason == "cancelled":
                self.state = reason
                self.runner.journal.terminal(self.task, reason, None, self.attempt_number + 1)
                self.emit(reason)
            elif self.state in ("queued", "started") and not self.reason:
                self.reason = reason
                if self.proc:
                    try:
                        self.proc.kill()
                    except OSError:
                        self.reason = "termination_failed"

    def guard(self):
        if self.reason or self.state not in ("queued", "started"):
            raise Fault(self.reason or "late")
        if monotonic() >= self.deadline:
            raise Fault("timeout")
        self.runner.session.check(self.task)

    def watch(self, done):
        while not done.wait(.05):
            try:
                self.guard()
            except Fault as exc:
                self.stop(str(exc))
                return
            except Exception:
                self.stop("scope_error")
                return

    def call(self, name, args, attempt):
        from cli_domain import SCHEMAS
        from cli_mcp import OUTPUTS
        try:
            validated = SCHEMAS[name].model_validate(args, strict=True)
            key = operation_id(self.task, name, validated)
            with self.lock:
                if self.attempt is not attempt:
                    raise Fault("late")
                self.guard()
                required = REQUIRED[self.task.goal]
                if name == required[-1] and (not set(required[:-1]) <= set(self.called) or
                        self.task.goal == "expand" and "knowledge.graph.list" in self.task.tools and "knowledge.graph.list" not in self.called):
                    raise Fault("read_required")
                cached = self.cache.get(key)
                if cached is None:
                    self.runner.session.charge(self.task)
                    self.runner.journal.reserve(self.task, key, name)
                self.emit("tool_request", tool=name, operationId=key)
            if cached is None:
                public, receipt = self.runner.dispatch(self.task, name, validated)
                OUTPUTS[name].model_validate(public)
            else:
                public, index = cached
                # Reads must still be visible and unchanged. Never replay stale titles.
                if name in ("knowledge.query", "universe.list", "learning.evidence.verify", "knowledge.graph.list"):
                    current, _ = self.runner.dispatch(self.task, name, validated)
                    if current != public:
                        raise Fault("scope_changed")
                else:
                    self.runner.dispatch.revalidate(self.task, public)
            with self.lock:
                if self.attempt is not attempt:
                    raise Fault("late")
                if self.reason == "paused" and monotonic() < self.deadline:
                    self.runner.session.check(self.task)
                else:
                    self.guard()
                if cached is None:
                    self.runner.journal.finish(self.task, key, name, public)
                    self.receipts.append(receipt)
                    index = len(self.receipts)
                    self.cache[key] = (public, index)
                if self.reason == "paused":
                    # Quarantine the result. Only a fresh authorized replay can offer it for approval.
                    raise Fault("paused")
                self.called.append(name)
                self.emit("tool_result", tool=name, result=public, receipt=index,
                          operationId=key, replayed=cached is not None)
                if "graphId" in public:
                    self.graphs.add((public["graphId"], public["version"]))
                if "proposalId" in public:
                    self.proposals.add((public["proposalId"], public["version"]))
                    if cached is None:
                        self.emit("proposal_ready", proposalId=public["proposalId"], revision=public["version"])
                return public
        except Fault as exc:
            if self.attempt is attempt:
                self.stop(str(exc))
            raise
        except Exception:
            if self.attempt is attempt:
                self.stop("tool_rejected")
            raise

    def consume(self, line):
        event = json.loads(line)
        if not isinstance(event, dict) or not isinstance(event.get("type"), str):
            raise Fault("protocol")
        if self.terminal:
            raise Fault("protocol")
        if self.runner.terminal(event):
            self.terminal = True
            usage = event.get("usage") or {}
            self.usage = {k: v for k, v in dict(inputTokens=usage.get("input_tokens"),
                           outputTokens=usage.get("output_tokens"), feeUsd=event.get("total_cost_usd")).items()
                          if type(v) in (float, int) and 0 <= v < 10**12}

        elif not self.progress:
            self.progress = True
            self.emit("progress")

    def execute(self):
        from cli_mcp import bridge
        task = self.task
        prompt = ("Use only sky MCP tools in order: " +
                  ", ".join(n.replace(".", "_") for n in REQUIRED[task.goal]) +
                  ". Never claim a write. For drafts use mode domain, include definition, scope, "
                  "route, galaxy, planet, knowledge and candidate relations. For expansion supply "
                  "connected nodes and edges, honest source, reason and uncertainty. User intent: " + task.intent)
        if "knowledge.graph.list" in task.tools:
            prompt += " Before knowledge_expand call knowledge_graph_list. If a shared graph exists for this goal, use its actual graphId/version and focus IDs; otherwise start version 0. Do not duplicate the graph."
        if self.attempt_number > 1:
            refs = self.runner.journal.history(task, task.taskId)["tools"]
            prompt += "\nPrior tool references (revalidate before use): " + json.dumps(
                [r["reference"] for r in refs if "version" in r["reference"]][-10:])
        attempt = self.attempt

        def invoke(name, args):
            return self.call(name, args, attempt)

        with TemporaryDirectory(prefix="sky-task-") as cwd, bridge(task.tools, invoke) as (url, token):
            argv = self.runner.command(task, url)
            env = dict(environment(cwd), SKY_MCP_TOKEN=token)
            self.guard()
            with self.runner.isolation(argv, cwd, env) as proc:
                with self.lock:
                    self.proc = proc
                    self.guard()
                    self.state = "started"
                    self.emit("started")
                self.runner.preflight(task)
                self.guard()
                proc.stdin.write(prompt.encode("utf8"))
                proc.stdin.close()
                pump(proc, self.consume, 2**20)
                if proc.wait():
                    raise Fault("exit")
                if not self.terminal:
                    raise Fault("protocol")
                if not set(REQUIRED[task.goal]) <= set(self.called):
                    raise Fault("missing_receipt")

    def run(self):
        done = threading.Event()
        watcher = threading.Thread(target=self.watch, args=(done,), daemon=True)
        watcher.start()
        try:
            self.execute()
            self.guard()
        except Fault as exc:
            self.stop(str(exc))
        except (ValueError, KeyError, TypeError, AttributeError):
            self.stop("protocol")
        except Exception:
            self.stop("execution_error")
        finally:
            done.set()
            with self.lock:
                self.proc = None
                self.runner.session.end()
                self.state = ("completed" if not self.reason else self.reason if
                              self.reason in ("paused", "cancelled") else "failed")
                try:
                    self.runner.journal.terminal(self.task, self.state, self.usage, self.attempt_number)
                except OSError:
                    self.state, self.reason = "failed", "receipt_unavailable"
                if self.state == "completed":
                    self.runner.observed.add((self.version, self.task.model))
                self.emit(self.state, reason=self.reason)
