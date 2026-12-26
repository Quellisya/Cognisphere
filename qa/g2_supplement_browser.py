"""G2 R08 exact edge-scenario browser supplements; only isolated synthetic data.

Real Chrome input/product loopback endpoints plus continuous original CDP
frames. No paid provider, user data, browser/UI mocks, or production changes.
"""
from __future__ import annotations

import argparse
import json
import re
import time
import traceback
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

from b1_browser import ROOT, DIST, button, create, select, state, provenance, server, spare_port, thermal_guard, ok
from b3_browser import active_links, commit_proposal, get_plot, local_notes, place, response_is, surface, synthetic_historical_verification, wire_path
from c1_browser import close_guide, guide_api, open_guide, proof_no_gpu, save_mode, settings_panel
from c2_browser import MODEL_A, access_panel, create_task_ui, note_capture, suppliers
from c3_browser import structural_tables, unchanged
import c4_browser as c4
import c6_browser as c6
from g2_browser import Evidence, ready_page

J02_LOCAL_NOTE = "G2_SYNTHETIC_STRICT_PROBE_NEGATIVE_7AC"
J02_FIRST = "给我一句固定的验收问候。"
J02_RETRY = "请重复这条测试回声：暮色观察点。"
J02_PRIOR_REPLY = "本机确定性回声：第一轮已完成。"
J02_RETRY_REPLY = "本机确定性回声：暮色观察点。"
CHAPTER = "CSAPP 第九章：虚拟内存与地址转换"
OPTIONAL = "待复核拓展：另一课本的分页机制"
INTENT = "@Skill builtin:domain 增量整理已有 CSAPP 课程：保留进程笔记、学习记录与手调位置，只新增第九章虚拟内存与地址转换；留存未选择的拓展候选，不写入。"
RECORDED_HEAD = "0b4fc758c3bdcc8b3ba89aa3d690199d1a9ea6c8"


def ordinary_payload(payload, row, question):
    exact = [x["content"] for x in payload["messages"] if x["role"] == "user"]
    assert exact == [question] and row["toolNames"] == [] and row["toolReceiptIds"] == []
    assert J02_LOCAL_NOTE not in json.dumps(payload, ensure_ascii=False)
    assert not row["credentialInPayload"] and not row["credentialInHeader"]
    row["j02ExactOrdinaryQuestionSha256"] = sha256(question.encode()).hexdigest()


def hold_provider(supplier, proof):
    """Hold before response headers; real backend transport hits its deadline."""
    supplier["entered"].clear()
    supplier["release"].clear()

    def withheld(payload, row):
        proof(payload, row)
        stamp = time.monotonic()
        row["j02FixtureHoldEntered"] = True
        supplier["entered"].set()
        released = supplier["release"].wait(39)
        row["j02FixtureHoldSeconds"] = round(time.monotonic() - stamp, 3)
        row["j02FixtureReleasedAfterClientFailure"] = released
        return dict(role="assistant", content="无权写入的延迟测试内容")

    supplier.update(behavior="skill-native", skillResponder=withheld)


def probe_payload(payload, row):
    assert row["neutralConnection"] and row["toolNames"] == []
    assert payload["messages"] == [{"role": "user", "content": "Reply OK"}]
    assert not row["credentialInPayload"] and not row["credentialInHeader"]
    row["j02ProbeAllowedNeutralOnly"] = True


def j02(browser, evidence, temp, supplier):
    with server(temp, spare_port(), 1) as (url, volume):
        context, page, path = ready_page(browser, evidence, url, volume, "G2 J02 向导配置与超时")
        try:
            # A real synthetic note exists, but connection tests must never
            # transmit it or either draft. Use a test-only uncalled online key
            # to establish masking; paid test buttons never get consent.
            original = note_capture(page, "# J02 隔离负例原文\n\n" + J02_LOCAL_NOTE, "G2 合成隔离笔记")
            panel = open_guide(page)
            offline = guide_api(page, url, path, "settings")
            assert offline["mode"] == "skip" and not offline["configured"]
            conv, panel = c6.new_conversation_ui(page, evidence, url, path, "J02 同一验收会话", "allow")
            prompt = panel.get_by_role("textbox", name="消息", exact=True)
            prompt.fill(J02_FIRST)
            c6.await_draft(page, url, path, conv, J02_FIRST)
            expect(button(panel, "发送")).to_be_disabled()
            expect(panel.get_by_text("离线向导可以协助本地检索和手动整理，不会将笔记或草稿发送给模型。", exact=True)).to_be_visible()
            assert not supplier["calls"] and not c6.conv_detail(page, url, path, conv)["turns"]
            evidence.shot(page, "actual-J02-unconfigured-draft-not-sent")
            evidence.mark("J02_actual_unconfigured_session_draft_stays_unsent", conversationId=conv["id"], sourceNote=original["id"], providerCalls=0)
            before = c6.business_snapshot(page, url, path)

            config, online = save_mode(page, panel, url, path, "online",
                                       endpoint="https://g2-j02-do-not-call.invalid/v1", model="g2-j02-never-dispatched", key=evidence.secret)
            expect(config.get_by_label("API 密钥", exact=True)).to_have_value("")
            assert online["configured"] and evidence.secret not in json.dumps(online)
            assert evidence.secret not in page.content() and not supplier["calls"]
            expect(button(config, "测试连接")).to_be_disabled()
            expect(button(config, "测试工具调用")).to_be_disabled()
            expect(prompt).to_have_value(J02_FIRST)
            evidence.shot(page, "actual-J02-online-masked-unconsented")

            config, local = save_mode(page, panel, url, path, "local",
                                      endpoint=supplier["endpoints"][MODEL_A], model=MODEL_A)
            assert local["configured"] and not supplier["calls"]
            expect(prompt).to_have_value(J02_FIRST)
            hold_provider(supplier, probe_payload)
            started = time.monotonic()
            try:
                with page.expect_response(response_is("POST", "/api/v2/guide/test"), timeout=24000) as call:
                    button(config, "测试连接").click()
                    expect(config.get_by_text("正在测试…", exact=True)).to_be_visible()
                    evidence.shot(page, "actual-J02-connection-pending")
                elapsed = time.monotonic() - started
                failed = ok(call.value)
                assert supplier["entered"].is_set() and 14.0 <= elapsed <= 23.5 and len(supplier["calls"]) == 1
                assert failed["status"] == "failed" and guide_api(page, url, path, "settings")["connection"] == "failed"
                assert not supplier["release"].is_set()
                expect(config.get_by_role("alert")).to_contain_text("测试失败")
                expect(prompt).to_have_value(J02_FIRST)
                evidence.shot(page, "actual-J02-connection-deadline-failed-draft-kept")
                evidence.mark("J02_actual_local_probe_transport_deadline_then_explicit_retry",
                              elapsedSeconds=round(elapsed, 3), http=call.value.status,
                              providerReleasedBeforeFailure=False, neutralProbe=True)
            finally:
                supplier["release"].set()
            supplier.update(behavior="normal", skillResponder=None)
            with page.expect_response(response_is("POST", "/api/v2/guide/test")) as retry:
                button(config, "测试连接").click()
            expect(config.get_by_text("连接成功（仅测试文本）", exact=True)).to_be_visible()
            assert ok(retry.value)["status"] == "ok" and supplier["calls"][1]["neutralConnection"]
            assert guide_api(page, url, path, "settings")["nativeTools"] != "supported"
            with page.expect_response(response_is("POST", "/api/v2/guide/test")) as native:
                button(config, "测试工具调用").click()
            assert ok(native.value)["status"] == "supported"
            neutral = supplier["raw"][2]["messages"]
            assert neutral == [{"role": "user", "content": "Return OK by calling only the supplied connection probe tool."}]
            assert supplier["calls"][2]["toolNames"] == ["cognisphere_connection_probe"]
            expect(prompt).to_have_value(J02_FIRST)
            evidence.shot(page, "actual-J02-retry-and-native-probe-separate-pass")
            button(panel, "配置 AI").click()
            expect(config).not_to_be_visible()
            first = c6.ordinary_send(page, evidence, url, path, supplier, panel, conv,
                                     J02_FIRST, J02_PRIOR_REPLY, forbidden=(J02_LOCAL_NOTE, evidence.secret))
            assert first["conversationTurnId"]
            durable_before = c6.conv_detail(page, url, path, conv)
            [prior_turn], [summary], [index] = (durable_before[k] for k in ("turns", "summary", "index"))
            assert prior_turn["kind"] == "exchange" and prior_turn["prompt"] == J02_FIRST and prior_turn["reply"] == J02_PRIOR_REPLY
            assert prior_turn["id"] == summary["turnId"] == index["turnId"] == first["conversationTurnId"]
            assert J02_FIRST in summary["text"] and J02_PRIOR_REPLY in summary["text"]
            assert set(re.findall(r"[\w]+", J02_FIRST.casefold())) <= set(index["tokens"])

            prompt.fill(J02_RETRY)
            c6.await_draft(page, url, path, conv, J02_RETRY)
            hold_provider(supplier, lambda payload, row: ordinary_payload(payload, row, J02_RETRY))
            n = len(supplier["calls"])
            begin = time.monotonic()
            try:
                with page.expect_response(response_is("POST", "/api/v2/guide/chat"), timeout=39000) as call:
                    button(panel, "发送").click()
                    expect(panel.get_by_text("正在连接…", exact=True)).to_be_visible()
                    evidence.shot(page, "actual-J02-ordinary-chat-in-flight")
                failed_chat = call.value
                elapsed = time.monotonic() - begin
                assert failed_chat.status == 502 and "Model unavailable" in failed_chat.text(), failed_chat.status
                assert 29.0 <= elapsed <= 38.0 and len(supplier["calls"]) == n + 1
                assert supplier["entered"].is_set() and not supplier["release"].is_set()
                expect(panel.get_by_text("Model unavailable", exact=True)).to_be_visible()
                expect(prompt).to_have_value(J02_RETRY)
                assert c6.await_draft(page, url, path, conv, J02_RETRY)["prompt"] == J02_RETRY
                assert c6.conv_detail(page, url, path, conv)["turns"] == [prior_turn]
                assert panel.get_by_text("无权写入的延迟测试内容", exact=True).count() == 0
                evidence.shot(page, "actual-J02-chat-deadline-retains-existing-conversation-and-draft")
                evidence.mark("J02_actual_chat_transport_deadline_preserved_selected_conversation",
                              elapsedSeconds=round(elapsed, 3), http=failed_chat.status,
                              conversationId=conv["id"], priorTurnId=prior_turn["id"], providerCallsInAttempt=1)
            finally:
                supplier["release"].set()
            page.wait_for_timeout(500)
            assert len(supplier["calls"]) == n + 1, "no automatic provider retry"
            # Actual click on the existing retained text, same conversation.
            expect(prompt).to_have_value(J02_RETRY)
            retry_result = c6.ordinary_send(page, evidence, url, path, supplier, panel, conv,
                                          J02_RETRY, J02_RETRY_REPLY, forbidden=(J02_LOCAL_NOTE, evidence.secret, J02_PRIOR_REPLY))
            durable_after = c6.conv_detail(page, url, path, conv)
            assert [t["id"] for t in durable_after["turns"]] == [prior_turn["id"], retry_result["conversationTurnId"]]
            assert [t["prompt"] for t in durable_after["turns"]] == [J02_FIRST, J02_RETRY]
            assert [t["reply"] for t in durable_after["turns"]] == [J02_PRIOR_REPLY, J02_RETRY_REPLY]
            assert len(supplier["calls"]) == 6
            assert len(supplier["calls"]) == len(supplier["raw"])
            assert all(not c["credentialInPayload"] and not c["credentialInHeader"] and c["endpointAlias"] == "alpha" for c in supplier["calls"])
            assert all(J02_LOCAL_NOTE not in json.dumps(p, ensure_ascii=False) for p in supplier["raw"])
            assert local_notes(page, url)[original["id"]] == original
            expect(prompt).to_have_value("")
            c6.no_business_change(page, evidence, url, path, before, "J02_actual_retry_writes_only_authorized_conversation")
            proof_no_gpu(page)
            evidence.shot(page, "actual-J02-user-retry-after-timeout-two-real-history-turns")
            evidence.mark("J02_actual_same_candidate_unconfigured_gui_config_neutral_probe_deadline_retry_real_conversation",
                          conversationId=conv["id"], retainedPriorTurn=prior_turn["id"],
                          successfulRetryTurn=retry_result["conversationTurnId"], configuredViaVisibleUI=True,
                          onlineCredentialNeverUsed=True, providerCalls=6, noPaid=True)
        except Exception:
            evidence.shot(page, "failed-last-visible")
            raise
        finally:
            supplier["release"].set()
            context.close()


def domain_scope(page, panel, url, path, galaxy, name, *, cancel=False):
    access = access_panel(panel)
    if cancel:
        button(access, "取消当前任务").click()
        expect(access.get_by_test_id("v2r-guide-current-scope")).to_have_count(0)
    scope = create_task_ui(page, access, url, path, name, [galaxy], 12, 150000)
    if not access.get_by_test_id("v2r-guide-domain-permit").is_visible():
        access.get_by_text("建星与建域提案权限", exact=True).click()
    with page.expect_response(response_is("POST", "/api/v2/changes/scope-grant")) as granted:
        button(access, "授权本任务生成建域提案").click()
    assert "domain" in ok(granted.value)["actions"]
    return scope


def chapter_offer(page, evidence, url, path, supplier, panel, scope, draft):
    before = structural_tables(path)
    previous = guide_api(page, url, path, "state")
    existing = {c4.pid(r) for r in c4.candidates(page, url, path)}
    c4.loaded_domain_skill(page, panel)
    prompt = panel.get_by_role("textbox", name="消息", exact=True)
    prompt.fill(INTENT)
    control = panel.get_by_test_id("v2r-guide-propose-domain")
    expect(control).to_be_enabled(timeout=10000)
    call_id = c4.native_responder(supplier, draft)
    n = len(supplier["calls"])
    with page.expect_response(response_is("POST", c4.GUIDE + "/chat"), timeout=25000) as wire:
        control.click()
    request = wire.value.request.post_data_json
    assert request["prompt"] == INTENT and request["scopeId"] == scope["id"] and request["domainMode"] == "domain"
    reply = ok(wire.value)
    plan, receipt = reply["domainProposal"], reply["toolReceipt"]
    assert plan["scopeId"] == scope["id"] and plan["origin"] == "native" and plan["mode"] == "domain"
    assert reply["followup"] is True and receipt["callId"] == call_id and receipt["writesPerformed"] == 0
    assert receipt["proposalId"] == c4.pid(plan)
    assert len(supplier["calls"]) == n + 2 and supplier["calls"][-1]["matchedC4NativeReceipt"]
    assert supplier["calls"][-2]["toolNames"] == ["propose_domain"] and supplier["calls"][-1]["toolReceiptIds"] == [call_id]
    # Verify user prompt identity and exact full native input hash, excluding
    # no fields and independent of exact-confirm replay.
    native_input = supplier["raw"][n]
    assert any(INTENT in str(m.get("content", "")) for m in native_input["messages"] if m["role"] == "user")
    assert {c4.pid(r) for r in c4.candidates(page, url, path)} == existing | {c4.pid(plan)}
    assert previous["suggestions"] == c4.wait_guide_clear(page, url, path)["suggestions"]
    unchanged(evidence, "AT07_fresh_native_preview_never_writes_business", before, path, allow_tables=("guide_state",))
    link = panel.get_by_test_id("v2r-guide-open-domain").last
    expect(link).to_have_attribute("data-proposal-id", c4.pid(plan))
    link.click()
    c4.c4_review(page, plan)
    supplier["behavior"] = "normal"
    evidence.mark("AT07_actual_distinct_native_offer", proposalId=c4.pid(plan), nativeCallId=call_id,
                  scopeId=scope["id"], inputSha256=supplier["calls"][n]["payloadSha256"], selected=plan["selected"])
    return plan, link, call_id, supplier["calls"][n]["payloadSha256"]


def selected_chapter(page, plan):
    plan = c4.updated_review(page, plan, lambda: button(c4.c4_review(page, plan), "全选可确认项").click())
    optional = c4.row_named(plan, "knowledge", OPTIONAL)
    if optional["id"] in plan["selected"]:
        plan = c4.select_row(page, plan, optional)
    assert optional["id"] not in plan["selected"] and not plan["blocking"]
    assert c4.row_named(plan, "knowledge", CHAPTER)["id"] in plan["selected"]
    return plan


def at07(browser, evidence, temp, supplier):
    with server(temp, spare_port(), 1) as (url, volume):
        context, page, path = ready_page(browser, evidence, url, volume, "G2 AT07 第九章重复增量")
        try:
            galaxy = create(page, "新建星系", "计算机系统", 20, 31, parent="", evidence=evidence, url=url)
            select(page, galaxy)
            star = create(page, "新建行星", "CSAPP", 43, 0, parent=galaxy["id"], evidence=evidence, url=url)
            page.reload(wait_until="domcontentloaded")
            original = note_capture(page, "# 进程\n\n保留此合成原文的笔记版本及历史学习记录。", "AT07 隔离原课程")
            plot = place(page, evidence, url, path, star, original)
            historic = synthetic_historical_verification(page, evidence, url, path, plot)
            tick_before = get_plot(surface(page, url, path, star), original["id"])
            assert historic and tick_before["status"] == "unlocked" and tick_before["stage"] >= 1
            positions = [(int(tick_before["x"] + dx), int(tick_before["z"] - 126)) for dx in (1360, -1360)]
            x, z = next((x, z) for x, z in positions if -1600 <= x <= 1600 and -1600 <= z <= -40)
            commit_proposal(page, url, "move", dict(path=wire_path(page, url, path), planetId=star["id"], plotId=plot["id"], x=x, z=z))
            fixed_plot = get_plot(surface(page, url, path, star), original["id"])
            assert (fixed_plot["x"], fixed_plot["z"]) == (x, z) != (tick_before["x"], tick_before["z"])
            assert fixed_plot["id"] == plot["id"] and fixed_plot["knowledgeId"] == plot["knowledgeId"] and fixed_plot["stage"] == tick_before["stage"]
            page.reload(wait_until="domcontentloaded")
            proof_no_gpu(page)
            panel = c4.c3_enable_native_model(page, evidence, url, path, supplier)
            evidence.mark("AT07_synthetic_existing_process_has_real_original_manual_position_and_learning",
                          noteId=original["id"], version=original["expected_version"], knowledgeId=fixed_plot["knowledgeId"],
                          plotId=fixed_plot["id"], position=[fixed_plot["x"], fixed_plot["z"]],
                          verificationTaskId=historic, stage=fixed_plot["stage"], layoutSetThroughActualPreviewConfirm=True)
            scope = domain_scope(page, panel, url, path, galaxy, "G2 AT07 原课程第九章第一轮")
            draft = dict(mode="domain", title="G2 AT07 第九章课程增量", galaxyId=galaxy["id"],
                         galaxyName=galaxy["name"], planetId=star["id"], planetName=star["name"],
                         knowledge=[
                            dict(id="process", name="进程", noteId=original["id"], definition="沿用原课程的已有稳定笔记"),
                            dict(id="chapter-9", name=CHAPTER, definition="第九章合成输入：虚拟地址、物理地址及页表映射"),
                            dict(id="optional", name=OPTIONAL, definition="仅作独立可选候选，不写入", dependsOn=["chapter-9"]),
                         ], relations=[])
            notes = local_notes(page, url)
            plots = surface(page, url, path, star)["plots"]
            bodies = state(page, url)[1]
            links = active_links(page, url)
            plan0, link0, call0, hash0 = chapter_offer(page, evidence, url, path, supplier, panel, scope, draft)
            assert c4.row_named(plan0, "knowledge", "进程")["action"] == "reuse"
            assert c4.row_named(plan0, "knowledge", CHAPTER)["action"] == "create"
            plan0 = selected_chapter(page, plan0)
            cancel_before = structural_tables(path)
            evidence.shot(page, "actual-AT07-cancellable-review-old-process-reuse-new-chapter")
            cancel = c4.set_status(page, plan0, "cancel")
            c4.assert_refused(c4.confirm(page, url, path, plan0), "cancelled incremental preview")
            unchanged(evidence, "AT07_actual_cancelled_first_preview_no_formal_or_learning_write", cancel_before, path)
            c4.leave_native(page, panel, link0)

            plan1, link1, call1, hash1 = chapter_offer(page, evidence, url, path, supplier, panel, scope, draft)
            assert c4.pid(plan1) != c4.pid(cancel) and call1 != call0 and hash1 == hash0
            base = structural_tables(path)
            plan1 = selected_chapter(page, plan1)
            create_item = c4.row_named(plan1, "knowledge", CHAPTER)
            assert create_item["action"] == "create"
            evidence.shot(page, "actual-AT07-first-confirm-only-selected-new-chapter")
            receipt = c4.apply_real(page, evidence, url, path, plan1, keyboard=True)
            [added] = receipt["createdKnowledge"]
            assert added["itemId"] == create_item["id"] and added["planetId"] == star["id"]
            created_note = added["noteId"]
            after_notes = local_notes(page, url)
            after_plots = surface(page, url, path, star)["plots"]
            after_links = active_links(page, url)
            assert set(after_notes) == set(notes) | {created_note} and all(after_notes[k] == v for k, v in notes.items())
            assert len(after_plots) == len(plots) + 1 and all(p in after_plots for p in plots)
            assert get_plot(surface(page, url, path, star), original["id"]) == fixed_plot
            assert state(page, url)[1] == bodies
            assert all(l in after_links for l in links) and len(after_links) == len(links) + 1
            [edge] = [l for l in after_links if l not in links]
            assert edge["node"] == created_note and edge["target"] == star["id"] and edge["kind"] == "投影"
            created_plot = get_plot(surface(page, url, path, star), created_note)
            assert created_plot["id"] == added["plotId"] and created_plot["knowledgeId"] == added["knowledgeId"] and created_plot["stage"] == 0
            check = structural_tables(path)
            for table in ("verification", "cognitive_tasks", "contributions", "weekly_reports"):
                assert check["tables"].get(table) == base["tables"].get(table), table
            c4.leave_native(page, panel, link1)

            fresh = domain_scope(page, panel, url, path, galaxy, "G2 AT07 重新授权同一输入", cancel=True)
            assert fresh["id"] != scope["id"]
            plan2, link2, call2, hash2 = chapter_offer(page, evidence, url, path, supplier, panel, fresh, draft)
            assert c4.pid(plan2) not in {c4.pid(plan0), c4.pid(plan1)} and call2 not in {call0, call1} and hash2 == hash1
            repeat = c4.row_named(plan2, "knowledge", CHAPTER)
            assert repeat["action"] == "reuse" and repeat["before"]["noteId"] == created_note and repeat["before"]["plotId"] == created_plot["id"]
            plan2 = selected_chapter(page, plan2)
            evidence.shot(page, "actual-AT07-independent-repeat-same-chapter-reuse")
            repeat_base = structural_tables(path)
            receipt2 = c4.apply_real(page, evidence, url, path, plan2)
            assert receipt2["changeId"] != receipt["changeId"] and receipt2["createdKnowledge"] == []
            [same] = [r for r in receipt2["reusedKnowledge"] if r["itemId"] == repeat["id"]]
            assert same == added
            assert local_notes(page, url) == after_notes and active_links(page, url) == after_links and state(page, url)[1] == bodies
            assert surface(page, url, path, star)["plots"] == after_plots
            # Only proposal/commit journals may change. Business SQLite table
            # checks and note files are strict, including rewards and layout.
            unchanged(evidence, "AT07_second_independent_approval_keeps_every_business_table_and_file",
                      repeat_base, path, allow_tables=("c4_commits", "c4_blueprints"))
            c4.leave_native(page, panel, link2)
            evidence.shot(page, "actual-AT07-no-rewrites-after-independent-repeat")
            proof_no_gpu(page)
            evidence.mark("AT07_actual_cancel_then_create_then_distinct_native_repeat_same_input",
                          cancelled=c4.pid(cancel), firstProposal=c4.pid(plan1), repeatProposal=c4.pid(plan2),
                          firstNativeCall=call1, repeatNativeCall=call2, firstChange=receipt["changeId"],
                          repeatChange=receipt2["changeId"], nativeInputSha256=hash1,
                          unchangedProcess=fixed_plot["knowledgeId"], sameChapter=added, repeatCreated=0,
                          preservedNoteVersions=True, learningAndLayoutAndRewardsUnchanged=True)
        except Exception:
            evidence.shot(page, "failed-last-visible")
            raise
        finally:
            context.close()


def run():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--guard-nvidia", action="store_true", required=True)
    ap.add_argument("--only", nargs="+", choices=["j02", "at07", "j11"], default=["j02", "at07", "j11"])
    ap.add_argument("--keep-going", action="store_true", help="Archive a failed independent segment and continue other isolated cases.")
    args = ap.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    safe_temp = Path(r"C:\Users\JACK\AppData\Local\Temp").resolve(strict=True)
    assert out.is_relative_to((ROOT / "docs/v2r/evidence/G2").resolve())
    secret = "g2-r08-fixture-only-" + uuid4().hex
    with TemporaryDirectory(prefix="cg2-r08-", dir=safe_temp) as folder:
        temp = Path(folder).resolve(strict=True)
        assert temp.parent == safe_temp and temp.name.startswith("cg2-r08-")
        evidence = Evidence(out, temp, secret)
        report = dict(status="failed", scenarios=args.only, provider_calls_by_segment={},
                      boundary="G2 R08 precise browser supplements only. Real browser/product, all providers synthetic and isolated loopback; zero paid/private/outer services; do not imply complete G2 signoff.")
        try:
            report.update(provenance())
            report["boundary"] = "G2 R08 precise browser supplements only; no final G2 or personal acceptance."
            frozen = json.loads((ROOT / "docs/v2r/evidence/G2/browser-run/g2-browser-result.json").read_text("utf8"))
            report["source_inputs_sha256"] = frozen["source_inputs_sha256"]
            report["dist_sha256"] = frozen["dist_sha256"]
            report["supplement_scripts_sha256"] = {f"qa/{name}": sha256((ROOT / f"qa/{name}").read_bytes()).hexdigest()
                for name in ["g2_supplement_browser.py", *(["g2_supplement_j11.py"] if "j11" in args.only else [])] if (ROOT / f"qa/{name}").is_file()}
            assert report["source_head"] == RECORDED_HEAD and not report["production_source_uncommitted"]
            assert all(sha256((ROOT / k).read_bytes()).hexdigest() == v for k, v in report["source_inputs_sha256"].items())
            assert all(sha256((DIST / k).read_bytes()).hexdigest() == v for k, v in report["dist_sha256"].items())
            funcs = dict(j02=j02, at07=at07)
            if "j11" in args.only:
                from g2_supplement_j11 import run as j11
                funcs["j11"] = j11
            with sync_playwright() as playwright, thermal_guard(args.guard_nvidia, report):
                browser = playwright.chromium.launch(channel="chrome", args=["--disable-background-networking", "--disable-sync", "--no-first-run"])
                try:
                    cdp = browser.new_browser_cdp_session()
                    gpu = cdp.send("SystemInfo.getInfo")["gpu"]
                    cdp.detach()
                    report["runtime"] = dict(browser=browser.version, gl_renderer=(gpu.get("auxAttributes") or {}).get("glRenderer"))
                    report["segment_status"] = {}
                    for name in args.only:
                        evidence.segment(name)
                        box = temp / name
                        box.mkdir()
                        net_before = len(evidence.external), len(evidence.errors)
                        try:
                            with suppliers(secret) as provider:
                                try:
                                    funcs[name](browser, evidence, box, provider)
                                finally:
                                    report["provider_calls_by_segment"][name] = provider["calls"]
                            assert (len(evidence.external), len(evidence.errors)) == net_before
                            report["segment_status"][name] = {"status": "passed"}
                            evidence.mark("G2_supplement_segment_product_assertions_passed", scenario=name)
                        except Exception as exc:
                            frames = [{"file": Path(f.filename).name, "line": f.lineno, "function": f.name}
                                      for f in traceback.extract_tb(exc.__traceback__) if (ROOT / "qa") in Path(f.filename).parents]
                            record = dict(status="failed", step=evidence.phase, kind=type(exc).__name__,
                                          detail=evidence.clean(str(exc)), qaFrames=frames)
                            report["segment_status"][name] = record
                            evidence.mark("G2_supplement_segment_failed", scenario=name, kind=record["kind"], detail=record["detail"][:380])
                            if not args.keep_going:
                                raise
                finally:
                    browser.close()
            for recorder in evidence.recorders:
                recorder.stop()
            assert all(any(r["name"].startswith(n+"-") and r["frameCount"] >= 10 and not r["errors"] for r in evidence.recordings) for n in args.only)
            assert all(sha256((ROOT / k).read_bytes()).hexdigest() == v for k, v in report["source_inputs_sha256"].items())
            assert all(sha256((ROOT / k).read_bytes()).hexdigest() == v for k, v in report["supplement_scripts_sha256"].items())
            assert all(sha256((DIST / k).read_bytes()).hexdigest() == v for k, v in report["dist_sha256"].items())
            report.update(sameCandidateByteHashesVerified=True)
            assert all(x["status"] == "passed" for x in report["segment_status"].values()), "one or more isolated supplements failed; see segment_status"
            report["status"] = "passed"
            evidence.mark("G2_precise_supplement_complete", scenarios=args.only, externalRequests=0, pageErrors=0)
        except Exception as exc:
            report["failure"] = dict(step=evidence.phase, kind=type(exc).__name__, detail=evidence.clean(str(exc)))
            raise
        finally:
            evidence.save(report)


if __name__ == "__main__":
    run()

