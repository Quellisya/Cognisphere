"""J11 supplement: true held native model responses across an actual workspace switch.

This module is called by the serial, thermal-guarded QA runner; it never launches
Chrome, touches the real user's workspaces, or calls a commercial service.
"""
from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from threading import Event
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import expect

from b1_browser import button, create, ok, select, server, spare_port, state, wb
from b3_browser import active_links, local_notes, response_is, session_headers
from c1_browser import close_guide, guide_api, new_workspace, open_guide, proof_no_gpu, reopen_workspace
from c2_browser import access_panel, create_task_ui, note_capture, project_note_ui
from c3_browser import (
    c3_enable_native_model, fixture, loaded_domain_skill, plans, relation_operation,
    remote_json, source_operation, structural_tables, CLAIM_X, COND_X, BODY_X,
)
from c6_browser import (
    await_draft, conv_detail, draft_state, journal, new_conversation_ui, select_conversation_ui,
    task_list,
)

CHAT = "/api/v2/guide/chat"
SCOPES = "/api/v2/guide/scopes/"
OPEN = "/api/workspace/open"
A_NAME = "J11-A 源宇宙（合成）"
B_NAME = "J11-B 独立宇宙（合成）"
A_PROMPT = "@Skill builtin:domain J11-A-UI-HELD 请按本任务范围生成本机合成候选关系"
A_TCP_PROMPT = "@Skill builtin:domain J11-A-TCP-HELD 请按本任务范围生成本机合成候选关系"
A_TITLE = "J11-A-LATE-CANDIDATE 旧宇宙迟到候选绝不注册"
A_FOLLOWUP = "J11-A-LATE-FOLLOWUP 不应发生的后续模型调用"
B_NOTE = "J11-B-ORIGINAL 独立宇宙自己的合成原笔记"
B_DRAFT = "J11-B-DRAFT 独立会话自己的未发送草稿"
A_SCOPE = "J11-A-SCOPE 仅限原宇宙的关系候选任务"


def moment():
    return time.monotonic()


def identity(page, url, root):
    actual = ok(page.request.get(url + "/api/session"))
    manifest = json.loads((root / "universe.json").read_text("utf8"))
    assert Path(actual["workspace"]["path"]).resolve() == root.resolve()
    assert actual["workspaceId"] == manifest["id"]
    assert actual.get("profileInstanceId") == manifest.get("profileInstanceId")
    keys = [str(root.resolve()), manifest["id"]]
    if manifest.get("profileInstanceId"):
        keys.append(manifest["profileInstanceId"])
    return dict(workspaceId=manifest["id"], restoreInstance=manifest.get("profileInstanceId"),
                profileKeySha256=sha256(json.dumps(keys, ensure_ascii=False).encode()).hexdigest())


def close_workspace(page):
    close = button(wb(page), "关闭工作区")
    if not close.is_visible():
        wb(page).get_by_text("更多", exact=True).click()
    close.click()
    expect(page.get_by_test_id("v2r-entry")).to_be_visible()


def current_scope_absent(panel):
    for tid in ("v2r-guide-current-scope", "v2r-guide-active-grant", "v2r-guide-open-proposal"):
        expect(panel.get_by_test_id(tid)).to_have_count(0)


def snapshot(page, url, root, conv):
    # Freeze independently at the HTTP and all formal SQLite/Markdown layers.
    policies = ok(page.request.get(url + "/api/v2/library/policies", params={"path": str(root)}))
    return dict(
        workspace=structural_tables(root),
        bodies=state(page, url)[1], notes=local_notes(page, url), links=active_links(page, url),
        policy=policies, guideProfile=guide_api(page, url, root, "settings"),
        guideState=guide_api(page, url, root, "state"), plans=plans(page, url, root),
        tasks=task_list(page, url, root), conversation=conv_detail(page, url, root, conv),
        draft=draft_state(page, url, root, conv),
    )


def hashed(value):
    # No raw prompts, session headers or paths in the standalone receipt.
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


class HeldNative:
    def __init__(self, operations):
        self.payload = {"title": A_TITLE, "operations": operations}
        self.entered = {label: Event() for label in ("ui", "tcp")}
        self.staged = {label: Event() for label in self.entered}
        self.release = Event()
        self.timeline = {}
        self.unexpected_followups = []
        self.call_ids = {label: f"j11-held-{label}-{uuid4().hex}" for label in self.entered}

    def reply(self, body, row):
        messages = body["messages"]
        tool_rows = [m for m in messages if m.get("role") == "tool"]
        if tool_rows:
            self.unexpected_followups.extend(m.get("tool_call_id") for m in tool_rows)
            return dict(role="assistant", content=A_FOLLOWUP)
        content = "\n".join(str(m.get("content", "")) for m in messages if m.get("role") == "user")
        label = "ui" if A_PROMPT in content else "tcp" if A_TCP_PROMPT in content else None
        assert label and row["toolNames"] == ["propose_changes"], row["toolNames"]
        assert not self.entered[label].is_set(), "replayed native dispatch"
        assert B_NOTE not in content and B_DRAFT not in content
        row.update(j11Lane=label, j11ActualFirstNativeOnly=True)
        self.timeline[label] = {"entered": moment()}
        self.entered[label].set()
        released = self.release.wait(27)
        self.timeline[label]["released"] = moment()
        row["j11ExplicitlyReleased"] = released
        self.staged[label].set()
        assert released, "fixture expired before actual workspace switch/release"
        return dict(role="assistant", content=None, tool_calls=[{
            "id": self.call_ids[label], "type": "function",
            "function": {"name": "propose_changes", "arguments": json.dumps(self.payload, ensure_ascii=False)},
        }])

    def still_held(self):
        return all(e.is_set() for e in self.entered.values()) and not self.release.is_set() and not any(e.is_set() for e in self.staged.values())


def run(browser, evidence, temp, supplier):
    # Production UI and backend; one actual first native tool call from a user
    # button, and a second true TCP transport left connected as a control. The
    # latter proves server-side stale-workspace rejection despite the UI mount
    # itself intentionally aborting its old fetch during navigation.
    with server(temp, spare_port(), 1) as (url, volume):
        context, page = evidence.page(browser, url)
        held = None
        try:
            page.goto(url, wait_until="domcontentloaded")
            b = new_workspace(page, evidence, url, volume, B_NAME)
            bg = create(page, "新建星系", "J11-B 隔离星系", 70, 55, parent="", evidence=evidence, url=url)
            select(page, bg)
            bp = create(page, "新建行星", "J11-B 隔离行星", 47, 58, parent=bg["id"], evidence=evidence, url=url)
            page.reload(wait_until="domcontentloaded")
            proof_no_gpu(page)
            bn = note_capture(page, "# J11-B 独立原文\n\n" + B_NOTE, "J11-B 合成原作者")
            project_note_ui(page, bn, bp)
            bc, panel = new_conversation_ui(page, evidence, url, b, "J11-B 本地独立会话", "allow")
            panel.get_by_role("textbox", name="消息", exact=True).fill(B_DRAFT)
            assert await_draft(page, url, b, bc, B_DRAFT)["prompt"] == B_DRAFT
            current_scope_absent(panel)
            close_guide(page, panel)
            b_identity = identity(page, url, b)
            b_initial = snapshot(page, url, b, bc)
            assert b_initial["guideProfile"]["mode"] == "skip" and not b_initial["guideProfile"]["configured"]
            assert not b_initial["plans"] and not b_initial["tasks"]
            evidence.shot(page, "actual-J11-B-initial-isolated-own-original")
            close_workspace(page)
            a = new_workspace(page, evidence, url, volume, A_NAME)
            a_identity = identity(page, url, a)
            assert a != b and a_identity["workspaceId"] != b_identity["workspaceId"]
            assert a_identity["profileKeySha256"] != b_identity["profileKeySha256"]
            fixture_a = fixture(page, evidence, url, a)
            c3_enable_native_model(page, evidence, url, a, supplier)
            ac, panel = new_conversation_ui(page, evidence, url, a, "J11-A 原宇宙会话", "allow")
            prompt = panel.get_by_role("textbox", name="消息", exact=True)
            access = access_panel(panel)
            scope = create_task_ui(page, access, url, a, A_SCOPE, [fixture_a["g1"]], 6, 60000)
            access.get_by_text("关系提案权限", exact=True).click()
            with page.expect_response(response_is("POST", "/api/v2/changes/scope-grant")) as grant:
                button(access, "授权本任务生成关系提案").click()
            ok(grant.value)
            loaded_domain_skill(page, panel)
            prompt.fill(A_PROMPT)
            assert await_draft(page, url, a, ac, A_PROMPT)["prompt"] == A_PROMPT
            a_initial = snapshot(page, url, a, ac)
            assert not a_initial["plans"] and not a_initial["conversation"]["turns"]
            edge = relation_operation("j11-edge", fixture_a["a"]["id"], fixture_a["b"]["id"], kind="依赖")
            source = source_operation("j11-proof", edge["id"], fixture_a["paper_a"], CLAIM_X, COND_X)
            source["dependsOn"] = [edge["id"]]
            source["evidence"]["length"] = len(BODY_X)
            held = HeldNative([edge, source])
            n_calls = len(supplier["calls"])
            assert n_calls == 1 and supplier["calls"][0]["toolNames"] == ["cognisphere_connection_probe"]
            supplier["behavior"] = "skill-native"
            supplier["skillResponder"] = held.reply
            ui_outcomes = []
            ui_cancel_actions = []

            def sent_by_test(request):
                return request.method == "POST" and urlsplit(request.url).path == CHAT

            def request_seen(request):
                target = urlsplit(request.url).path
                if request.method == "POST" and target.endswith("/cancel"):
                    ui_cancel_actions.append(target)

            def request_failed(request):
                if sent_by_test(request):
                    ui_outcomes.append({"kind": "transport-failed", "failure": request.failure, "at": moment()})

            def response_seen(response):
                if sent_by_test(response.request):
                    ui_outcomes.append({"kind": "http", "status": response.status, "at": moment()})

            page.on("request", request_seen)
            page.on("requestfailed", request_failed)
            page.on("response", response_seen)
            target = panel.get_by_test_id("v2r-guide-propose-changes")
            expect(target).to_be_enabled()
            with page.expect_request(sent_by_test) as browser_post:
                target.click()
            posted = browser_post.value.post_data_json
            assert posted["prompt"] == A_PROMPT and posted["scopeId"] == scope["id"]
            assert posted["skillId"] == "builtin:domain" and posted["proposalMode"] is True
            assert posted["conversationId"] == ac["id"] and not posted.get("allowPaid")
            expect(panel).to_contain_text("正在连接…")
            assert held.entered["ui"].wait(5), "actual browser native call did not reach provider"
            evidence.shot(page, "actual-J11-A-native-request-in-flight")

            headers = session_headers(page, url)  # Only stays in runtime memory.
            tcp_post = {k: posted[k] for k in ("path", "scopeId", "skillId", "skillVersion", "proposalMode")}
            tcp_post["prompt"] = A_TCP_PROMPT  # No conversation or draft replay.
            with ThreadPoolExecutor(max_workers=1) as pool:
                waiting = pool.submit(remote_json, url, headers, CHAT, "POST", tcp_post, None, 32)
                try:
                    assert held.entered["tcp"].wait(5), "independent native call did not reach provider"
                    assert held.still_held() and not waiting.done()
                    evidence.mark("J11_two_real_model_requests_held_in_A", aIdentity=a_identity,
                                  bIdentity=b_identity, scopeId=scope["id"], providerLanes=["ui", "tcp"],
                                  browserRecordedConversation=ac["id"], initialModelCalls=n_calls)
                    # Closing the drawer is the normal UI route to the workspace
                    # chooser. In particular it is not '取消发送'/'取消当前任务'.
                    close_guide(page, panel)
                    assert held.still_held() and not ui_outcomes and not ui_cancel_actions
                    close_workspace(page)
                    with page.expect_response(response_is("POST", "/api/workspace/browse")):
                        button(page, "打开工作区").click()
                    choose_b = page.get_by_test_id("v2r-entry").get_by_role("button", name=B_NAME, exact=True)
                    expect(choose_b).to_be_visible()
                    assert Path(choose_b.get_attribute("title")).resolve() == b.resolve()
                    assert held.still_held() and not waiting.done() and not ui_cancel_actions
                    evidence.shot(page, "actual-J11-product-workspace-picker-while-provider-held")
                    with page.expect_navigation(wait_until="domcontentloaded", timeout=18000):
                        with page.expect_response(response_is("POST", OPEN)) as switch:
                            choose_b.click()
                    # Chrome may evict the old response body after navigation.
                    # The observed workspace-open HTTP status is independent of
                    # the new document's actual server-backed workspace identity.
                    switch_status = switch.value.status
                    assert switch_status == 200
                    current, _ = state(page, url)
                    assert current["name"] == B_NAME and Path(current["path"]).resolve() == b.resolve()
                    assert identity(page, url, b) == b_identity
                    switched = moment()
                    assert held.still_held() and not waiting.done() and not ui_cancel_actions
                    proof_no_gpu(page)
                    evidence.shot(page, "actual-J11-B-activated-before-releasing-A")
                    # No plan/candidate or provider reply may be injected by the
                    # runner. The genuine model HTTP workers return their normal
                    # native responses only now, while B is the real active root.
                    released = moment()
                    held.release.set()
                    tcp_status, tcp_json = waiting.result(timeout=12)
                    assert all(e.is_set() for e in held.staged.values())
                    assert tcp_status == 409 and isinstance(tcp_json.get("detail"), str)
                    assert "工作区" in tcp_json["detail"] and "proposal" not in tcp_json, (tcp_status, tcp_json)
                finally:
                    held.release.set()

            # Playwright's genuine old fetch outcome (normally ERR_ABORTED
            # on chooser/unmount). A canceled browser transport cannot prove
            # the independent backend result; the above 409 supplies that proof.
            page.wait_for_timeout(350)
            assert ui_outcomes and not any(x.get("status") in range(200, 300) for x in ui_outcomes), ui_outcomes
            assert any(x.get("kind") == "transport-failed" or x.get("status") in (409, 499) for x in ui_outcomes)
            assert not ui_cancel_actions, ui_cancel_actions
            assert not any(r.get("segment") == evidence.current and r.get("button") in ("取消发送", "取消当前任务")
                           for r in evidence.ui), "explicit cancel clicked"

            old_scope_b = page.request.get(url + SCOPES + scope["id"], params={"path": str(b)})
            old_scope_a = page.request.get(url + SCOPES + scope["id"], params={"path": str(a)})
            old_conv_b = journal(page, url, b, "/conversations/" + ac["id"])
            assert (old_scope_b.status, old_scope_a.status, old_conv_b.status) == (403, 409, 404)
            panel = open_guide(page)
            current_scope_absent(panel)
            b_prompt = panel.get_by_role("textbox", name="消息", exact=True)
            # The product may restore B's own previously selected recorded
            # conversation on mount. Neither legitimate B state may show A.
            expect(b_prompt).to_have_value(re.compile(r"^(?:|" + re.escape(B_DRAFT) + r")$"))
            expect(panel).not_to_contain_text(A_PROMPT)
            expect(panel).not_to_contain_text(A_TITLE)
            select_conversation_ui(page, bc)
            expect(b_prompt).to_have_value(B_DRAFT)
            current_scope_absent(panel)
            assert snapshot(page, url, b, bc) == b_initial, "B original/draft/authority/graph changed"
            evidence.shot(page, "actual-J11-B-late-A-hidden-own-draft-intact")

            close_guide(page, panel)
            reopen_workspace(page, evidence, url, a)
            assert identity(page, url, a) == a_identity
            panel = open_guide(page)
            current_scope_absent(panel)
            select_conversation_ui(page, ac)
            expect(panel.get_by_role("textbox", name="消息", exact=True)).to_have_value(A_PROMPT)
            current_scope_absent(panel)
            assert snapshot(page, url, a, ac) == a_initial, "A late candidate or formal/business state changed"
            # Same original A may still own the manually established bounded
            # scope. Reopening neither selects nor grants it automatically.
            assert not plans(page, url, a)
            assert len(supplier["calls"]) == n_calls + 2
            lanes = supplier["calls"][n_calls:]
            assert {x.get("j11Lane") for x in lanes} == {"ui", "tcp"}
            assert all(x["j11ExplicitlyReleased"] and x["toolNames"] == ["propose_changes"] and not x["toolReceiptIds"]
                       and not x["credentialInPayload"] and not x["credentialInHeader"] for x in lanes)
            assert not held.unexpected_followups
            assert all(r["entered"] < switched <= released <= r["released"] for r in held.timeline.values())
            evidence.shot(page, "actual-J11-A-reopened-no-late-candidate-or-active-scope")
            start = min(t["entered"] for t in held.timeline.values())
            relative = lambda at: round((at - start) * 1000, 3)
            receipt = dict(
                status="passed", aIdentity=a_identity, bIdentity=b_identity, scopeId=scope["id"],
                aConversationId=ac["id"], bConversationId=bc["id"], bOriginalNoteId=bn["id"],
                fixtureOnly=True, externalModelRequests=0, originalNativeProviderCalls=2, toolFollowups=0,
                providerCalls=[{"lane": x["j11Lane"], "payloadSha256": x["payloadSha256"],
                                "released": x["j11ExplicitlyReleased"]} for x in lanes],
                browserOutcomes=[{**x, "at": relative(x["at"])} for x in ui_outcomes],
                actualWorkspaceOpenHTTP=switch_status, connectedOldPathHTTP=tcp_status,
                connectedOldPathDetail=tcp_json["detail"], switchedWhileBothHeld=True, releasedOnlyInB=True,
                bOldScopeHTTP=old_scope_b.status, staleAPathHTTP=old_scope_a.status,
                bOldConversationHTTP=old_conv_b.status, explicitCancelActions=0,
                aBeforeAndAfterSnapshotSha256=hashed(a_initial), bBeforeAndAfterSnapshotSha256=hashed(b_initial),
                aBusinessAndJournalUnchanged=True, bBusinessAndJournalUnchanged=True,
                noCandidateRegistered=True, noScopeAutoSelectedOnReturn=True,
                releaseTimelineMs={"BActualActive": relative(switched), "explicitRelease": relative(released),
                                   **{k: {s: relative(t) for s, t in v.items()} for k, v in held.timeline.items()}},
            )
            (evidence.output / "j11-switch-late-result.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), "utf8")
            evidence.mark("J11_actual_inflight_A_to_B_then_release_no_late_candidate_or_write", **receipt)
            assert not evidence.external and not evidence.errors
            return receipt
        except Exception:
            if not page.is_closed():
                evidence.shot(page, "actual-J11-failed-last-visible")
            raise
        finally:
            if held:
                held.release.set()
            supplier["behavior"] = "normal"
            supplier["skillResponder"] = None
            context.close()

