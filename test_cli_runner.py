import json
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from time import time, sleep
from unittest.mock import patch

from cli_runner import CodexCliRunner, ClaudeCodeCliRunner
from test_cli_domain import DomainFixture, EXPANSION_ARGS, draft_args


import unittest
from cli_runner import TaskEnvelope, Session, Fault


def task(**changes):
    return TaskEnvelope(**(dict(taskId="t1", requestId="r1", workspaceId="w", instance="i",
        scopeId="s", grantId="g", parentScopeId="s", parentScopeRevision=1, grantRevision=17, provider="codex", model="test", skillId="builtin:analysis",
        skillVersion=1, intent="拓展CSAPP知识", goal="expand", allowUnknownBilling=True,
        tools=("knowledge.query", "knowledge.expand"), timeout=5) | changes))


class Authorization(unittest.TestCase):
    def test_scope_and_budget(self):
        grant = Session(task(), 1, 2, time()+60, 1, lambda t: True)
        with self.assertRaisesRegex(Fault, "scope"):
            grant.begin(task(instance="other"))
        grant.begin(task())
        grant.end()
        with self.assertRaisesRegex(Fault, "budget"):
            grant.begin(task(taskId="t2", requestId="r2"))


class Probe(unittest.TestCase):
    def test_missing_and_shell_are_not_usable(self):
        self.assertEqual(CodexCliRunner("missing.exe").capabilities()["status"], "missing")
        self.assertEqual(ClaudeCodeCliRunner(sys.executable).capabilities()["status"], "unsafe_path")


    def test_auth_diagnostics_never_return_raw_output(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as cwd:
            exe = Path(cwd) / ("claude.exe" if os.name == "nt" else "claude")
            exe.touch()
            runner = ClaudeCodeCliRunner(exe)
            self.assertEqual(runner.capabilities()["status"], "isolation_required")
            runner.isolation = object()
            self.assertFalse(runner.capabilities()["isolation"])
            runner.verify_isolation = lambda: None
            for status, auth in (("not_logged_in", '{"loggedIn":false,"user":"sensitive"}'),
                                 ("unknown", "sensitive")):
                with patch.object(runner, "probe", side_effect=[
                    (0, "2.1.318 (Claude Code)"), (0, ""), (1, auth)
                ]):
                    result = runner.capabilities()
                    self.assertEqual(result["status"], status)
                    self.assertNotIn("sensitive", str(result))

    def test_help_is_not_live_mcp_evidence(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as cwd:
            exe = Path(cwd) / ("claude.exe" if os.name == "nt" else "claude")
            exe.touch()
            runner = ClaudeCodeCliRunner(exe, isolation=object())
            runner.verify_isolation = lambda: None
            flags = ("--print --output-format stream-json --tools --verbose --no-session-persistence "
                     "--permission-mode dontAsk --model --disable-slash-commands --setting-sources "
                     "--allowedTools --strict-mcp-config --mcp-config")
            with patch.object(runner, "probe", side_effect=[
                (0, "2.1.318 (Claude Code)"), (0, flags), (0, '{"loggedIn":true}')
            ]):
                caps = runner.capabilities()
                self.assertTrue(caps["mcpFlags"] and caps["login"])
                self.assertIsNone(caps["mcp"])
                self.assertIsNone(caps["subscriptionUsage"])

    def test_logged_in_without_required_flags(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as cwd:
            exe = Path(cwd) / ("codex.exe" if os.name == "nt" else "codex")
            exe.touch()
            runner = CodexCliRunner(exe, isolation=object())
            runner.verify_isolation = lambda: None
            with patch.object(runner, "probe", side_effect=[
                (0, "codex-cli 0.1.0"), (0, "--json"), (0, ""), (0, ""), (0, "Logged in")
            ]):
                self.assertEqual(runner.capabilities()["status"], "unsupported")


def wait_for(runner, state):
    until = time() + 10
    while time() < until:
        result = runner.inspect(runner.session.template.taskId)
        if result["type"] in (state, "failed", "completed", "cancelled"):
            return result
        sleep(.02)
    raise AssertionError(result)


def setup(f, adapter, mode="normal", budget=4, timeout=5):
    draft = adapter is ClaudeCodeCliRunner
    calls = (["universe.list", "universe.draft.create"] if draft else ["knowledge.query", "knowledge.expand"])
    fields = vars(f.task(skillId="builtin:domain" if draft else "builtin:analysis",
                         intent="创建CNN星球" if draft else "拓展CSAPP知识", shareTitles=True))
    t = task(**fields, provider=adapter.provider, tools=tuple(calls), timeout=timeout,
             goal="draft" if draft else "expand")
    from uuid import uuid4
    t = t.model_copy(update=dict(taskId=str(uuid4()), requestId=str(uuid4())))
    grant = Session(t, 3, budget, time()+60, 1, lambda task: True)

    modes = iter(mode) if isinstance(mode, list) else None

    @contextmanager
    def launch(argv, cwd, env):
        assert not os.listdir(cwd) and "OPENAI_API_KEY" not in env
        if os.name == "nt":
            env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
        script = Path(__file__).with_name("cli_protocol_fixture.py")
        env["FIXTURE"] = json.dumps([next(modes) if modes else mode, draft_args(f.galaxy) if draft else EXPANSION_ARGS])
        with subprocess.Popen([sys.executable, "-I", script, *argv[1:]], cwd=cwd, env=env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as proc:
            try:
                yield proc
            finally:
                if proc.poll() is None:
                    proc.kill()
    runner = adapter("fixture", grant, f.tools, launch)
    runner.capabilities = lambda: dict(status="probe_passed", version="fixture")
    return runner, t


class ProtocolTests(unittest.TestCase):
    def test_child_retries_and_restart_preserve_c4_receipt(self):
        from uuid import uuid4
        with DomainFixture() as f:
            runner, t = setup(f, ClaudeCodeCliRunner, "repeat", budget=2)
            runner.start(t)
            result = wait_for(runner, "completed")
            self.assertEqual(result["type"], "completed", result)
            self.assertEqual(len(result["receipts"]), 2)
            self.assertEqual(result["toolsLeft"], 0)
            ref = result["receipts"][-1]["proposal"]
            runner.activate(t.taskId, ref["proposalId"], ref["version"])
            endpoint = f"/api/v2/domain/{ref['proposalId']}/confirm"
            request = dict(path=str(f.root), version=ref["version"], requestKey=str(uuid4()))
            commit = f.approval_client.post(endpoint, json=request).json()
            fresh, _ = setup(f, ClaudeCodeCliRunner)
            fresh.session = Session(t, 1, 2, time()+60, 1, lambda _: True)
            fresh.record_commit(t.taskId, commit)
            fresh.record_commit(t.taskId, commit)
            with self.assertRaisesRegex(Fault, "duplicate"):
                fresh.start(t)
            self.assertEqual(fresh.session.launches, 1)
            history = fresh.history(t.taskId)
            self.assertEqual(history["commits"][0]["changeId"], commit["changeId"])
            self.assertEqual(len(history["commits"]), 1)
            self.assertEqual(len(history["tools"]), 2)
            other = t.model_copy(update=dict(scopeId="another"))
            fresh.session = Session(other, 1, 2, time()+60, 1, lambda _: True)
            with self.assertRaises(PermissionError):
                fresh.history(t.taskId)
            self.assertNotIn("CNN", json.dumps(history, ensure_ascii=False))

    def test_pause_mid_dispatch_retains_one_unapproved_preview_for_resume(self):
        from threading import Event
        with DomainFixture() as f:
            runner, t = setup(f, ClaudeCodeCliRunner, budget=2)
            entered, release = Event(), Event()
            original = f.tools.register_draft

            def delayed(*args):
                entered.set()
                release.wait(4)
                return original(*args)

            with patch.object(f.tools, "register_draft", side_effect=delayed) as register:
                runner.start(t)
                self.assertTrue(entered.wait(3))
                runner.pause(t.taskId)
                paused = wait_for(runner, "paused")
                with self.assertRaisesRegex(Fault, "pending_tool"):
                    runner.resume(t.taskId, paused["cursor"])
                release.set()
                until = time() + 3
                while runner.history(t.taskId)["unresolved"] and time() < until:
                    sleep(.02)
                self.assertFalse(f.domains.local(f.root))
                runner.resume(t.taskId, paused["cursor"])
                result = wait_for(runner, "completed")
                self.assertEqual(result["type"], "completed")
                self.assertEqual(register.call_count, 1)

    def test_pause_and_retry_returns_original_proposal(self):
        with DomainFixture() as f:
            runner, t = setup(f, ClaudeCodeCliRunner, ["pause_after", "repeat"], budget=3)
            runner.start(t)
            ref = wait_for(runner, "proposal_ready")
            runner.pause(t.taskId)
            paused = wait_for(runner, "paused")
            runner.resume(t.taskId, paused["cursor"])
            result = wait_for(runner, "completed")
            self.assertEqual(result["type"], "completed")
            self.assertEqual(len(result["receipts"]), 2)
            self.assertEqual(result["toolsLeft"], 1)
            self.assertEqual(result["receipts"][-1]["proposal"]["proposalId"], ref["proposalId"])
            self.assertEqual(len(runner.history(t.taskId)["attempts"]), 2)
            runner.cancel(t.taskId)
            with self.assertRaises(Fault):
                runner.activate(t.taskId, ref["proposalId"], 1)

    def test_request_claim_interruption_can_be_reconciled(self):
        import cli_receipts
        with DomainFixture() as f:
            runner, t = setup(f, CodexCliRunner)
            original = cli_receipts.publish

            def interrupted(path, value):
                if path.name.startswith("request-"):
                    raise OSError("interrupted")
                original(path, value)

            with patch.object(cli_receipts, "publish", interrupted), self.assertRaises(OSError):
                runner.start(t)
            self.assertEqual(runner.history(t.taskId)["tools"], [])
            runner.start(t)
            self.assertEqual(wait_for(runner, "completed")["type"], "completed")

    def test_cli_to_product(self):
        for adapter in (CodexCliRunner, ClaudeCodeCliRunner):
            with self.subTest(adapter=adapter), DomainFixture() as f:
                runner, t = setup(f, adapter)
                with patch.dict(os.environ, OPENAI_API_KEY="not-for-child"):
                    runner.start(t)
                    result = wait_for(runner, "completed")
                self.assertEqual(result["type"], "completed", result)
                log = runner.events(t.taskId)
                self.assertEqual([e["tool"] for e in log if e["type"] == "tool_result"], list(t.tools))
                self.assertNotIn("sensitive", str(log))
                receipt = result["receipts"][-1]
                if t.goal == "draft":
                    self.assertEqual(receipt["proposal"]["draft"]["definition"], "卷积神经网络")
                    ref = receipt["proposal"]
                    self.assertNotIn(ref["proposalId"], f.domains.local(f.root))
                    runner.activate(t.taskId, ref["proposalId"], ref["version"])
                    runner.session.revoke()
                    blocked = f.approval_client.post(f"/api/v2/domain/{ref['proposalId']}/confirm",
                              json=dict(path=str(f.root), version=ref["version"], requestKey="revoked"))
                    self.assertEqual(blocked.status_code, 409)
                else:
                    self.assertEqual(receipt["graph"]["edges"][0]["kind"], "包含")


    def test_cancelled_completed_cli_cannot_publish_shared_graph(self):
        with DomainFixture() as f:
            runner, t = setup(f, CodexCliRunner)
            runner.start(t)
            graph = wait_for(runner, "completed")["receipts"][-1]["graph"]
            runner.cancel(t.taskId)
            with self.assertRaisesRegex(Fault, "missing_receipt"):
                runner.publish_graph(t.taskId, graph["id"], graph["version"])
            with f.context(t) as (root, db):
                self.assertFalse(f.tools.maps.read(root, db, t.scopeId)[0])

    def test_host_selects_a_single_returned_node_after_cli_exits(self):
        with DomainFixture() as f:
            runner, t = setup(f, CodexCliRunner)
            t = t.model_copy(update={"tools": (*t.tools, "proposal.preview")})
            runner.session = Session(t, 1, 3, time()+30, 1, lambda _: True)
            runner.start(t)
            graph = wait_for(runner, "completed")["receipts"][-1]["graph"]
            proposal = runner.preview_selection(t.taskId, graph["id"], graph["version"],
                                                [graph["nodes"][0]["id"]], f.planet.id)
            self.assertEqual(len(proposal["draft"]["knowledge"]), 1)
            again = runner.preview_selection(t.taskId, graph["id"], graph["version"],
                                             [graph["nodes"][0]["id"]], f.planet.id)
            self.assertEqual(again, proposal)
            runner.activate(t.taskId, proposal["proposalId"], proposal["version"])
            self.assertEqual(runner.inspect(t.taskId)["toolsLeft"], 0)

    def test_no_text_success_and_failures(self):
        with DomainFixture() as f:
            for mode, reason in [("forged", "missing_receipt"), ("exit", "exit"),
                                 ("invalid", "protocol"), ("sleep", "timeout"), ("normal", "budget")]:
                with self.subTest(mode=mode):
                    runner, t = setup(f, CodexCliRunner, mode, budget=1, timeout=1 if mode=="sleep" else 5)
                    runner.start(t)
                    result = wait_for(runner, "failed")
                    self.assertEqual(result["reason"], reason, result)
                    self.assertFalse(any("graph" in r for r in result["receipts"]))

    def test_stop_and_revoke(self):
        with DomainFixture() as f:
            for op in ("cancel", "pause", "revoke"):
                runner, t = setup(f, ClaudeCodeCliRunner, "sleep")
                runner.start(t)
                wait_for(runner, "started")
                with self.assertRaisesRegex(Fault, "duplicate"):
                    runner.start(t)
                if op == "revoke":
                    runner.session.revoke()
                    self.assertEqual(wait_for(runner, "failed")["reason"], "revoked_or_expired")
                elif op == "pause":
                    runner.pause(t.taskId)
                    paused = wait_for(runner, "paused")
                    with self.assertRaisesRegex(Fault, "cannot_resume"):
                        runner.resume(t.taskId, 0)
                    runner.resume(t.taskId, paused["cursor"])
                    wait_for(runner, "started")
                    runner.cancel(t.taskId)
                    self.assertEqual(wait_for(runner, "cancelled")["type"], "cancelled")
                else:
                    runner.cancel(t.taskId)
                    self.assertEqual(wait_for(runner, "cancelled")["type"], "cancelled")
                self.assertFalse(runner.inspect(t.taskId)["receipts"])


    def test_late_result_is_discarded(self):
        from threading import Event
        with DomainFixture() as f:
            runner, t = setup(f, ClaudeCodeCliRunner)
            entered, release, finished = Event(), Event(), Event()

            def delayed(*args):
                if args[1] == "universe.list":
                    return f.tools(*args)
                entered.set()
                release.wait(5)
                try:
                    return f.tools(*args)
                finally:
                    finished.set()

            runner.dispatch = delayed
            runner.start(t)
            self.assertTrue(entered.wait(4))
            runner.cancel(t.taskId)
            result = wait_for(runner, "cancelled")
            self.assertFalse(finished.is_set())
            release.set()
            self.assertTrue(finished.wait(4))
            self.assertFalse(f.domains.local(f.root))
            self.assertEqual(len(result["receipts"]), 1)
            self.assertFalse(any("proposal" in item for item in runner.inspect(t.taskId)["receipts"]))

    def test_isolation_and_hard_limits_fail_closed(self):
        with DomainFixture() as f:
            runner, t = setup(f, CodexCliRunner)
            runner.isolation = None
            with self.assertRaisesRegex(Fault, "isolation_required"):
                runner.start(t)
            no_consent = task(allowUnknownBilling=False)
            with self.assertRaisesRegex(Fault, "billing_consent_required"):
                Session(no_consent, 1, 1, time()+30, 1, lambda _: True).begin(no_consent)
            for unsupported in (task(maxTokens=5), task(maxFeeCents=0)):
                grant = Session(unsupported, 1, 1, time()+30, 1, lambda _: True)
                with self.assertRaisesRegex(Fault, "unsupported_hard_limit"):
                    grant.begin(unsupported)
                self.assertEqual(grant.launches, 1)

    def test_concurrent_sessions(self):
        with DomainFixture() as f:
            first, t = setup(f, CodexCliRunner)
            second, other = setup(f, ClaudeCodeCliRunner)
            first.start(t)
            second.start(other)
            self.assertIn("graph", wait_for(first, "completed")["receipts"][-1])
            self.assertIn("proposal", wait_for(second, "completed")["receipts"][-1])
