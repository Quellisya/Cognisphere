"""C3/#93 real production acceptance, exclusively synthetic and loopback.

Preparation is safe to compile but launch only under the root's explicit
serial-browser authorization. Use a fresh Linux/Windows temp data volume;
do not connect to a user workspace. A separate QA-owned server process can
be killed after real SQLite writes and checked against an exact preimage.
"""
from __future__ import annotations

import argparse
from contextlib import closing, contextmanager
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory, gettempdir
from threading import Barrier
from time import sleep
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4
import zipfile

from playwright.sync_api import expect, sync_playwright

from b1_browser import ROOT, DIST, SERVE, button, create, graphics, ok, provenance, select, server, spare_port, state, thermal_guard, wb, workspace_digest
from b2_browser import TRACE
from b3_browser import active_links, close_note_editor, close_workbench_reader, local_notes, response_is, table_snapshots, session_headers, workspace_dump, write_json
from c1_browser import C1Evidence, MOBILE, SIZE, close_guide, close_manage, create_backup, guide_api, guide_panel, manage, new_workspace, no_overflow, open_guide, proof_no_gpu, reopen_workspace, save_mode
from c2_browser import MODEL_A, access_panel, attach_file, create_task_ui, note_capture, open_editor, path_query, project_note_ui, scope_read, suppliers

CHANGES = "/api/v2/changes"
GUIDE = "/api/v2/guide"
PRIVATE_MARK = "C3_SYNTHETIC_PRIVATE_TITLE_F6"
PRIVATE_ATTACHMENT = "C3_SYNTHETIC_PRIVATE_ATTACHMENT_39"
PRIVATE_BODY = "C3_SYNTHETIC_ORIGINAL_NOTE_NEVER_SEND"
BODY_X = "# 条件 X 原始实验\n\nX 条件下执行独立测量，结果重复一致。"
BODY_Y = "# 条件 Y 原始结论\n\nY 条件必须单独验证，不继承 X 的支持范围。"
BODY_B_X = "# 第二个独立原始实验\n\n独立采样仅覆盖 X，未验证 Y。"
PROMPT_ORDINARY = "C3 synthetic plain text or JSON: do not execute any action"
PROMPT_NATIVE = "@Skill builtin:domain C3 只生成以下合成关系提案，不能写入正式关系。"
PROMPT_SCOPE = "C3 write candidate scope"
RELATION = "依赖"
CLAIM_X = "缓存少读一行"
COND_X = "条件 X · 同样容量"
CLAIM_Y = "缓存更新稳定"
COND_Y = "条件 Y · 作用域独立"


class Evidence(C1Evidence):
    def save(self, report):
        report.update(timeline=self.timeline, external_attempts=self.external,
                      page_errors=self.errors, loopback_responses=len(self.network))
        raw = json.dumps(report, ensure_ascii=False, indent=2)
        log = "\n".join(json.dumps(x, ensure_ascii=False) for x in self.network) + "\n"
        assert self.secret not in raw and self.secret not in log, "synthetic credential in artifact"
        (self.output / "c3-result.json").write_text(raw, "utf8")
        (self.output / "browser.log").write_text(log, "utf8")
        files = sorted(p for p in self.output.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt")
        (self.output / "SHA256SUMS.txt").write_text(
            "".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in files), "utf8")


def endpoint(page, url, path, suffix="", method="POST", payload=None):
    base = url
    url += CHANGES + suffix
    headers = session_headers(page, base)
    exact_path = path_query(page,base,path)["path"]
    q = dict(payload or {})
    if method == "GET":
        q = {"path": exact_path, **q}
        return page.request.get(url, headers=headers, params=q)
    return page.request.post(url, headers=headers, data={"path": exact_path, **q})


def structural_tables(path):
    """Hash each table plus every workspace file other than SQLite's own pages.

    Preserve all names and hashes in receipts; any changed tables must appear
    in an explicit allowlist supplied by the individual scenario, not a global
    list that could accidentally hide user data or an applied audit row.
    """
    root = path.resolve()
    database = root / "database" / "cognisphere.db"
    assert database.is_file() and database.is_relative_to(root)
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as sql:
        pragmas = dict(integrity=sql.execute("PRAGMA quick_check").fetchone()[0],
                       userVersion=sql.execute("PRAGMA user_version").fetchone()[0])
    files = {
        p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file() and not p.is_symlink() and
        p.resolve().is_relative_to(root) and p.name not in
        {"cognisphere.db", "cognisphere.db-wal", "cognisphere.db-shm", "cognisphere.db-journal"}
    }
    assert pragmas["integrity"] == "ok"
    return dict(tables=table_snapshots(root), files=files, database=pragmas)


def delta(before, after):
    result = {}
    for category in ("tables", "files", "database"):
        old, new = before[category], after[category]
        result[category] = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
    return result


def unchanged(evidence, phase, before, path, allow_tables=()):
    after = structural_tables(path)
    changes = delta(before, after)
    assert set(changes["tables"]) <= set(allow_tables) and not changes["files"] and not changes["database"], (phase, changes, allow_tables)
    evidence.mark(phase, changedTables=changes["tables"], changedFiles=changes["files"],
                  noBusinessWrite=True, tableCount=len(after["tables"]), fileCount=len(after["files"]))
    return after


def remote_json(root_url, headers, path, method="GET", body=None, params=None, timeout=15):
    """One genuinely independent loopback TCP caller for concurrency tests."""
    assert urlsplit(root_url).hostname == "127.0.0.1"
    url = root_url + path + (("?" + urlencode(params)) if params else "")
    req = Request(url, method=method, headers={"Content-Type": "application/json", **headers},
                  data=json.dumps(body, ensure_ascii=False).encode("utf8") if body is not None else None)
    opener = build_opener(ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        with error:
            try:
                return error.code, json.load(error)
            except json.JSONDecodeError:
                return error.code, {}


def concurrent_confirms(page, url, path, pairs):
    # The two confirmed requests are synchronized via Barrier, then issued
    # over separate real HTTP connections. Never persist session/receipt tokens.
    headers = session_headers(page, url)
    exact_path = path_query(page,url,path)["path"]
    barrier = Barrier(len(pairs) + 1)

    def send(pair):
        pid, payload = pair
        barrier.wait(timeout=10)
        return remote_json(url, headers, CHANGES + f"/{pid}/confirm", "POST",
                           {"path": exact_path, **payload})

    with ThreadPoolExecutor(max_workers=len(pairs)) as pool:
        futures = [pool.submit(send, pair) for pair in pairs]
        barrier.wait(timeout=10)
        return [f.result(timeout=20) for f in futures]


def plans(page, url, path):
    result = ok(endpoint(page, url, path, "/proposals", "GET"))
    assert isinstance(result, dict) and isinstance(result.get("proposals"), list), result.keys()
    return result["proposals"]


def relations(page, url, path):
    result = ok(endpoint(page, url, path, "/relations", "GET"))
    assert isinstance(result, dict) and isinstance(result.get("relations"), list), result.keys()
    return result["relations"]


def relation_for(page, url, path, u, v):
    return [row for row in relations(page, url, path) if row["node"] == u and row["target"] == v]


def p_id(plan):
    return plan["proposalId"]


def p_version(plan):
    return plan["version"]


def body_operation(uid, name, parent="", depends=(), operation_id=None):
    return dict(id=operation_id or "body-" + uid, group="structure", reason="C3 synthetic reviewed dependency",
                dependsOn=list(depends), kind="body", action="create",
                body=dict(id=uid, name=name, kind="天体" if parent else "星系", parent=parent,
                          x=20 if parent else 36, y=44, color="#88ccff",
                          **({"celestial":"行星"} if parent else {})))


def relation_operation(name, node, target, kind=RELATION, depends=(), action="create", relation_id=None):
    return dict(id=name, group="relations", reason="C3 synthetic explicit comparison", dependsOn=list(depends),
                kind="relation", action=action, relation=dict(node=node, target=target, kind=kind,
                        **({"id": relation_id} if relation_id else {})))


def source_operation(name, relation_id, note, claim, conditions, method="original", origins=()):
    return dict(id=name, group="evidence", reason="明确区分原始实验、转述和适用条件", dependsOn=[],
                kind="evidence", action="attach",
                evidence=dict(relationId=relation_id, noteId=note["id"],
                              sourceVersion=note["expected_version"], offset=0, length=len(note["body"]),
                              claim=claim, conditions=conditions, method=method, originIds=list(origins)))


def preview(page, url, path, title, operations, selected=None, previous=None):
    payload = dict(title=title, operations=operations)
    if selected is not None:
        payload["selected"] = selected
    if previous is not None:
        payload.update(proposalId=p_id(previous), expectedVersion=p_version(previous))
    return endpoint(page, url, path, "/preview", payload=payload)


def apply(page, url, path, plan, key=None):
    return endpoint(page, url, path, "/" + p_id(plan) + "/confirm",
                    payload=dict(version=p_version(plan), requestKey=key or uuid4().hex))


def stale_apply(page, url, path, plan, label, evidence, expected=(409, 403, 410, 422)):
    before = structural_tables(path)
    response = apply(page, url, path, plan)
    assert response.status in expected, (label, response.status)
    return unchanged(evidence, label, before, path)


def capture_api(page, url, body, source):
    r = page.request.post(url + "/api/v1/capture", data=dict(body=body, source=source),
                          headers={**session_headers(page, url), "Idempotency-Key": uuid4().hex})
    note = ok(r)
    assert note["body"] == body and note["source"] == source and note["expected_version"]
    return note


def fixture(page, evidence, url, path):
    g1 = create(page, "新建星系", "C3 合成系统 " + PRIVATE_MARK, 27, 22, parent="", evidence=evidence, url=url)
    select(page, g1)
    p1 = create(page, "新建行星", "C3 合成缓存站", 39, 12, parent=g1["id"], evidence=evidence, url=url)
    page.reload(wait_until="domcontentloaded"); proof_no_gpu(page)
    g2 = create(page, "新建星系", "C3 合成跨域", 71, 68, parent="", evidence=evidence, url=url)
    select(page, g2)
    p2 = create(page, "新建行星", "C3 合成分布区", 59, 72, parent=g2["id"], evidence=evidence, url=url)
    page.reload(wait_until="domcontentloaded"); proof_no_gpu(page)
    a = note_capture(page, "# C3 条件 X 缓存结论\n\n" + PRIVATE_BODY, "C3 合成缓存站作者")
    b = note_capture(page, "# C3 条件 X 应用\n\n同域候选不自动成为正式边。", "C3 合成系统章节")
    c = note_capture(page, "# C3 条件 Y 跨域概念\n\n限定域写入反例。", "C3 合成分布区作者")
    d = note_capture(page, "# C3 独立 Y 结论\n\n没有新的学习成绩。", "C3 合成学习资料")
    paper_a = note_capture(page, BODY_X+"\n\n"+BODY_Y, "C3 合成原始实验 A")
    for note, planet in ((a,p1),(b,p1),(c,p2),(d,p1),(paper_a,p1)):
        project_note_ui(page, note, planet)
    attach_file(page, evidence, a, PRIVATE_ATTACHMENT+".md", "测试附件仅留在本机 " + PRIVATE_ATTACHMENT, url, path)
    assert all(row["kind"] == "投影" for row in active_links(page, url))
    evidence.mark("real_C3_two_galaxy_notes_projection_and_attachment",
                  galaxies=[g1["id"],g2["id"]], planets=[p1["id"],p2["id"]],
                  noteIds=[a["id"],b["id"],c["id"],d["id"],paper_a["id"]], formalRelations=0)
    return dict(g1=g1,g2=g2,p1=p1,p2=p2,a=a,b=b,c=c,d=d,paper_a=paper_a)


def root_panel(page):
    panel = page.locator("[data-c3-approval]")
    expect(panel).to_be_visible(timeout=18000)
    return panel


def open_changes(page):
    row = page.get_by_test_id("v2r-open-changes")
    if not row.is_visible():
        more = wb(page).get_by_text("更多", exact=True)
        expect(more).to_be_visible(timeout=15000); more.click()
    row.click()
    panel=root_panel(page)
    button(panel,"提案").click()
    back=button(panel,"返回提案队列")
    if back.is_visible():back.click()
    return panel


def close_changes(page, panel, return_guide=False):
    # Escape is a genuine user action; require keyboard closes the active
    # surface, without cancelling the backend pending proposal or commit.
    page.keyboard.press("Escape")
    expect(panel).not_to_be_visible(timeout=10000)
    if return_guide:expect(guide_panel(page)).to_be_visible(timeout=10000)
    else:
        expect(wb(page)).to_be_visible(timeout=10000)
        page.wait_for_timeout(150)
        menu=wb(page).locator("details.v2rw-global-menu")
        if menu.get_attribute("open") is not None:
            menu.locator("summary").click()
            expect(menu).not_to_have_attribute("open","")


def change_card(panel, plan):
    return panel.locator("[data-c3-proposal-row=" + json.dumps(p_id(plan)) + "]").get_by_role("button")


def active_confirm(panel):
    control = panel.locator("[data-c3-confirm]")
    expect(control).to_be_enabled(timeout=15000)
    return control


def real_confirm(page, panel, plan, keyboard=False):
    confirm = active_confirm(panel)
    with page.expect_response(response_is("POST", CHANGES + "/" + p_id(plan) + "/confirm"), timeout=18000) as wire:
        if keyboard:
            confirm.focus()
            expect(confirm).to_be_focused()
            page.keyboard.press("Enter")
        else:
            confirm.click()
    request = wire.value.request.post_data_json
    assert request["version"] == p_version(plan) and request["requestKey"]
    result = ok(wire.value)
    assert result.get("changeId") and (result.get("proposalId") or p_id(plan)) == p_id(plan)
    return result, request


def compose_manual_relation(page, evidence, url, path, data):
    """The user's actual relation GUI, not a fake or pre-generated DOM."""
    a, b = data["a"], data["b"]
    before = structural_tables(path)
    panel = open_changes(page)
    button(panel, "起草关系变更").click()
    composer=panel.locator("[data-c3-compose]"); expect(composer).to_be_visible()
    composer.get_by_label("关系起点").select_option(a["id"], timeout=15000)
    composer.get_by_label("关系终点").select_option(b["id"])
    composer.get_by_label("关系类型").select_option(RELATION)
    composer.get_by_label("证据原笔记").select_option(data["paper_a"]["id"])
    raw=composer.get_by_label("证据原文（选择片段）"); expect(raw).to_have_value(data["paper_a"]["body"])
    raw.click()
    page.keyboard.press("Control+Home")
    for _ in BODY_X: page.keyboard.press("Shift+ArrowRight")
    chosen=raw.evaluate("e=>({start:e.selectionStart,end:e.selectionEnd,quote:e.value.slice(e.selectionStart,e.selectionEnd)})")
    keyboard_exact=chosen["quote"]==BODY_X
    if not keyboard_exact:
        # Read-only textarea keyboard caret behavior differs across Chrome
        # builds. Use native DOM text-range selection (not a fabricated app
        # state or request); verify that React's real onSelect receives it.
        raw.evaluate("(e,n)=>{e.focus();e.setSelectionRange(0,n)}",len(BODY_X))
        page.keyboard.press("Shift")
    assert raw.evaluate("e=>e.value.slice(e.selectionStart,e.selectionEnd)")==BODY_X,chosen
    evidence.mark("actual_native_selection_diagnostic",keyboardExact=keyboard_exact,priorStart=chosen["start"],priorEnd=chosen["end"],priorQuote=chosen["quote"])
    expect(composer.locator("output[aria-live=polite]")).to_contain_text(f"已选 {len(BODY_X)} 字 · 原文位置 0")
    evidence.mark("actual_original_text_selection",keyboardExact=keyboard_exact,offset=0,length=len(BODY_X),sha256=sha256(BODY_X.encode()).hexdigest())
    composer.get_by_label("对应结论").fill(CLAIM_X)
    composer.get_by_label("适用条件").fill(COND_X)
    composer.get_by_label("变更原因").fill("明确限定 X 的合成知识关系")
    with page.expect_response(response_is("POST", CHANGES+"/preview")) as wire:
        button(composer, "生成变更预览").click()
    plan = ok(wire.value)
    sent = wire.value.request.post_data_json["operations"]
    assert len(sent) == 2 and sent[1]["kind"]=="evidence" and sent[1]["dependsOn"]==[sent[0]["id"]]
    proof=sent[1]["evidence"]
    assert proof["noteId"]==data["paper_a"]["id"] and proof["length"]==len(BODY_X) and proof["offset"]==0
    assert proof["sourceVersion"]==data["paper_a"]["expected_version"] and proof["claim"]==CLAIM_X and proof["conditions"]==COND_X
    relation = sent[0]["relation"]
    assert (relation["node"], relation["target"], relation["kind"]) == (a["id"], b["id"], RELATION)
    assert not relation_for(page,url,path,a["id"],b["id"])
    assert (p_id(plan),p_version(plan)) in [(p_id(x),p_version(x)) for x in plans(page,url,path)]
    unchanged(evidence, "manual_actual_candidate_preview_without_business_write", before, path)
    evidence.shot(page, "actual-manual-relation-preview-desktop")
    page.set_viewport_size(MOBILE); page.wait_for_timeout(250)
    width = no_overflow(page,panel)
    expect(active_confirm(panel)).to_be_visible()
    proof_no_gpu(page); evidence.shot(page, "actual-manual-relation-preview-mobile")
    page.set_viewport_size(SIZE)
    before_confirm = len(relation_for(page,url,path,a["id"],b["id"]))
    applied, request = real_confirm(page,panel,plan,keyboard=True)
    [edge] = relation_for(page,url,path,a["id"],b["id"])
    assert before_confirm == 0 and edge["id"]
    result = endpoint(page,url,path,"/"+p_id(plan)+"/confirm",payload=request)
    assert result.ok and ok(result) == applied
    assert len(relation_for(page,url,path,a["id"],b["id"])) == 1
    evidence.mark("actual_manual_keyboard_commit_and_idempotent_exact_replay", changeId=applied["changeId"],
                  relationship=edge["id"], exactSameReceipt=True, mobile=width, trustedKeyboard=True)
    return panel, plan, sent, applied, edge


def undo_and_preserve_late_note(page,evidence,url,path,data,panel,applied):
    close_changes(page,panel)
    after = note_capture(page, "# C3 提交之后的独立笔记\n\n事后产生的原文不能被撤回覆盖。", "C3 synthetic later input")
    note_path = path/"knowledge"/(after["id"]+".md")
    old_note_bytes = note_path.read_bytes()
    assert local_notes(page,url)[after["id"]] == after
    panel = open_changes(page)
    button(panel,"变更与撤销").click()
    history=panel.locator("[data-c3-change-id="+json.dumps(applied["changeId"])+"]")
    expect(history).to_be_visible(timeout=15000)
    button(history,"预览安全撤销").click()
    history.get_by_label("撤销原因").fill("按 C3 验收要求仅回退该关系，保留之后笔记")
    with page.expect_response(response_is("POST",CHANGES+"/"+applied["changeId"]+"/undo-preview")) as wire:
        button(history,"生成撤销预览").click()
    proposed = ok(wire.value)
    assert relation_for(page,url,path,data["a"]["id"],data["b"]["id"])
    evidence.shot(page,"actual-safe-undo-preview-displays-only-target-change")
    result,_ = real_confirm(page,panel,proposed,keyboard=True)
    assert result["changeId"] != applied["changeId"]
    assert not relation_for(page,url,path,data["a"]["id"],data["b"]["id"])
    assert note_path.read_bytes() == old_note_bytes and local_notes(page,url)[after["id"]] == after
    evidence.mark("actual_scoped_inverse_undo_preserves_later_personal_note",original=applied["changeId"],
                  undo=result["changeId"],lateNoteId=after["id"],lateNoteSha256=sha256(old_note_bytes).hexdigest())
    close_changes(page,panel)
    return after


def c3_enable_native_model(page,evidence,url,path,supplier):
    panel = open_guide(page)
    config, actual = save_mode(page,panel,url,path,"local",endpoint=supplier["endpoints"][MODEL_A],model=MODEL_A)
    with page.expect_response(response_is("POST",GUIDE+"/test")) as probe:
        button(config, "测试工具调用").click()
    ok(probe.value)
    assert guide_api(page,url,path,"settings")["nativeTools"] == "supported"
    assert supplier["calls"][-1]["toolNames"] == ["cognisphere_connection_probe"]
    evidence.mark("real_local_native_protocol_capability_probe",toolNames=supplier["calls"][-1]["toolNames"])
    return panel


def loaded_domain_skill(page,panel):
    manager = panel.get_by_test_id("v2r-skill-editor")
    if not manager.is_visible():
        panel.get_by_text("Skill 工作流",exact=True).click()
    manager.locator('[data-skill-id="builtin:domain"]').click()
    button(manager,"在对话中 @Skill").click()
    return manager


def native_preview(page,evidence,url,path,data,supplier,manual_ops,*,commit_result=True):
    panel = open_guide(page)
    access = access_panel(panel)
    scope = create_task_ui(page,access,url,path,PROMPT_SCOPE,[data["g1"]],6,60000)
    access.get_by_text("关系提案权限",exact=True).click()
    allow = button(access,"授权本任务生成关系提案")
    with page.expect_response(response_is("POST", CHANGES+"/scope-grant")) as grant:
        allow.click()
    ok(grant.value)
    prompt = panel.get_by_role("textbox",name="消息",exact=True)
    prompt.fill(PROMPT_ORDINARY)
    before = structural_tables(path)
    old_guide=guide_api(page,url,path,"state")
    old_plans = {p_id(x) for x in plans(page,url,path)}
    n = len(supplier["calls"])
    # The stub deliberately places tool-shaped JSON in ordinary text. Native
    # authority/candidate endpoints must never infer a write from this string.
    supplier["behavior"]="skill-native"
    supplier["skillResponder"] = lambda body,row: dict(role="assistant",content=json.dumps({"name":"propose_changes","arguments":{"title":"C3 ordinary forgery","operations":manual_ops}},ensure_ascii=False))
    with page.expect_response(response_is("POST",GUIDE+"/chat")) as ordinary:
        button(panel,"发送").click()
    old = ok(ordinary.value)
    assert old.get("proposal") is None and not old.get("toolReceipt")
    assert "propose_changes" not in supplier["calls"][-1]["toolNames"] and len(supplier["calls"]) == n+1
    assert {p_id(x) for x in plans(page,url,path)} == old_plans
    assert not relation_for(page,url,path,data["a"]["id"],data["b"]["id"])
    # Reinsert the concrete user-chosen skill explicitly if the normal send
    # cleared its chip. No default native planning from a regular message.
    loaded_domain_skill(page,panel)
    secret_payload = dict(title="C3 与手工相同的本机原生提案",operations=manual_ops)
    call_id = "c3-native-actual-"+uuid4().hex
    def respond(body,row):
        receipt = [m for m in body["messages"] if m.get("role")=="tool"]
        if receipt:
            [r] = receipt
            assert r["tool_call_id"] == call_id
            receipt_data = json.loads(r["content"])
            assert receipt_data["callId"] == call_id and receipt_data["writesPerformed"] == 0
            assert "propose_changes" not in row["toolNames"]
            row["actualMatchedProposalReceipt"] = True
            return dict(role="assistant",content="C3 合成原生调用仅生成候选；等待实际审批。")
        assert "propose_changes" in row["toolNames"]
        row["nativeProposalShape"] = True
        return dict(role="assistant",content=None,tool_calls=[{
            "id":call_id,"type":"function","function":{"name":"propose_changes",
            "arguments":json.dumps(secret_payload,ensure_ascii=False)}}])
    supplier["skillResponder"] = respond
    prompt.fill(PROMPT_NATIVE)
    genuine = panel.get_by_test_id("v2r-guide-propose-changes")
    expect(genuine).to_be_enabled()
    with page.expect_response(response_is("POST",GUIDE+"/chat"),timeout=25000) as wire:
        genuine.click()
    request = wire.value.request.post_data_json
    returned=ok(wire.value); plan=returned["proposal"]
    assert request["proposalMode"] is True and request["scopeId"] == scope["id"]
    assert set(p_id(x) for x in plans(page,url,path)) == old_plans | {p_id(plan)}
    assert len(supplier["calls"]) == n+3 and supplier["calls"][-1].get("actualMatchedProposalReceipt")
    # The actual native proposal receipt and original URLs are verified;
    # no tool argument is allowed to write the private note or graph here.
    for _ in range(25):
        new_guide=guide_api(page,url,path,"state")
        if new_guide["prompt"]=="":break
        page.wait_for_timeout(100)
    else:raise AssertionError("successful chats did not clear the durable guide draft")
    page.wait_for_timeout(350)
    new_guide=guide_api(page,url,path,"state")
    assert old_guide["suggestions"]==new_guide["suggestions"] and new_guide["prompt"]==""
    evidence.mark("actual_native_scope_only_guide_draft_state_may_change",beforeRevision=old_guide["revision"],afterRevision=new_guide["revision"],draftCleared=True,suggestionsUnchanged=True)
    unchanged(evidence,"actual_native_proposal_and_text_JSON_do_not_write",before,path,allow_tables=("guide_state",))
    assert not relation_for(page,url,path,data["a"]["id"],data["b"]["id"])
    evidence.mark("actual_native_proposal_matched_call_and_successful_followup",scopeId=scope["id"],proposalId=p_id(plan),
                  nativeCall=call_id,twoActualProviderStages=True,noFormalRelation=True)
    supplier["behavior"]="normal"
    if not commit_result:
        return panel,access,scope,plan
    link=panel.get_by_test_id("v2r-guide-open-proposal")
    expect(link.last).to_have_attribute("data-proposal-id",p_id(plan))
    link.last.click()
    changes=root_panel(page)
    expect(changes.locator("[data-c3-diff]")).to_be_visible()
    evidence.shot(page,"actual-native-same-central-approval")
    applied, _ = real_confirm(page,changes,plan,keyboard=True)
    [edge] = relation_for(page,url,path,data["a"]["id"],data["b"]["id"])
    assert (edge["node"],edge["target"],edge["kind"]) == tuple(manual_ops[0]["relation"][k] for k in ("node","target","kind"))
    evidence.mark("actual_native_and_manual_same_relationship_operation",changeId=applied["changeId"],relationId=edge["id"],
                  operation={k:edge[k] for k in ("node","target","kind")},sharedApproval=True)
    close_changes(page,changes,return_guide=True)
    expect(link.last).to_be_focused()
    expect(panel.get_by_role("textbox",name="消息",exact=True)).to_have_value("")
    evidence.mark("actual_escape_returns_same_native_guide_and_focus",sameProposalId=p_id(plan),sameGuide=True,focusedOriginalButton=True,draftValueRetained=True)
    access=access_panel(panel)
    button(access,"取消当前任务").click()
    expect(access.get_by_test_id("v2r-guide-current-scope")).to_have_count(0)
    close_guide(page,panel)
    return scope,plan,applied,edge


def read_history(page,url,path):
    response=page.request.post(url+CHANGES+"/read",headers=session_headers(page,url),params=path_query(page,url,path))
    return ok(response)["history"]


def assert_blocked_preview(page,url,path,response,expected_word):
    if response.ok:
        plan=ok(response)
        assert plan["blocking"] and any(not item["allowed"] for item in plan["items"]),plan
        detailed=" ".join(plan["blocking"]+[x.get("issue","") for x in plan["items"]])
        assert expected_word in detailed or "禁止" in detailed,detailed
        denied=apply(page,url,path,plan)
        assert denied.status in (403,409,422),denied.status
        return denied.status
    assert response.status in (403,409,422),response.status
    return response.status

def c3_policy(page,url,path):
    return ok(endpoint(page,url,path,"/policy","GET"))


def set_policy(page,url,path,write,galaxy_id=None,revision=None):
    selected = c3_policy(page,url,path)["revision"] if revision is None else revision
    body=dict(path=path_query(page,url,path)["path"],write=write,expectedRevision=selected)
    if galaxy_id is not None:
        body["galaxyId"]=galaxy_id
    return page.request.put(url+CHANGES+"/policy",headers=session_headers(page,url),data=body)


def strict_cross_domain_and_task_permissions(page,evidence,url,path,data,supplier):
    g1,g2,a,c = (data[k] for k in ("g1","g2","a","c"))
    op = relation_operation("C3-cross-galaxy-needs-both",a["id"],c["id"])
    proof=source_operation("C3-scoped-cross-domain-proof",op["id"],data["paper_a"],CLAIM_X,COND_X)
    proof["evidence"]["length"]=len(BODY_X); proof["dependsOn"]=[op["id"]]
    p = ok(preview(page,url,path,"C3 原先合法的两域候选",[op,proof]))
    assert not p["blocking"]
    before=structural_tables(path)
    panel=open_changes(page)
    policy_box=page.get_by_test_id("v2r-c3-structure-policy")
    if policy_box.get_attribute("open") is None:policy_box.get_by_text("关系与结构权限",exact=True).click()
    policy_box.get_by_label("结构权限范围").select_option(g2["id"],timeout=15000)
    policy_box.get_by_label("关系变更审批权限").select_option("deny")
    with page.expect_response(response_is("PUT",CHANGES+"/policy")) as changed:
        button(policy_box,"保存关系权限").click()
    policy=ok(changed.value)
    evidence.shot(page,"actual-cross-galaxy-permission-setting")
    close_changes(page,panel)
    assert next(x["write"] for x in policy["domains"] if x["id"]==g2["id"])=="deny"
    unchanged(evidence,"permission_change_only_updates_local_application_settings",before,path)
    stale_apply(page,url,path,p,"cross_domain_stricter_side_invalidates_previous_approval",evidence)
    before=structural_tables(path)
    r=preview(page,url,path,"C3 跨域较严格端拒绝",[op,proof])
    assert_blocked_preview(page,url,path,r,"权限")
    # An old direct manual route with a genuine session and correct structural
    # CAS revision must not bypass the newest strict participating domain.
    revision=ok(page.request.get(url+"/api/v1/structure"))["revision"]
    denied=page.request.put(url+"/api/v1/links",params=path_query(page,url,path),
                            headers={**session_headers(page,url),"X-Revision":str(revision)},
                            data={k:op["relation"][k] for k in ("node","target","kind")})
    assert denied.status in (403,409),denied.status
    assert not relation_for(page,url,path,a["id"],c["id"])
    unchanged(evidence,"new_cross_domain_proposal_and_legacy_relation_both_denied",before,path)
    ok(set_policy(page,url,path,"allow",g2["id"]))
    ok(set_policy(page,url,path,"deny"))
    # The same relation is still blocked because g1 now inherits global deny,
    # while g2 explicitly allows. Invert case to check both request directions.
    denied_global=preview(page,url,path,"C3 默认拒绝生效",[op,proof])
    assert_blocked_preview(page,url,path,denied_global,"权限")
    reverse=relation_operation("C3-reverse-strict-domain",c["id"],a["id"])
    rp={**proof,"dependsOn":[reverse["id"]],"evidence":{**proof["evidence"],"relationId":reverse["id"]}}
    assert_blocked_preview(page,url,path,preview(page,url,path,"C3 另一端拒绝仍优先",[reverse,rp]),"权限")
    stale_revision=set_policy(page,url,path,"allow",g1["id"],revision=policy["revision"])
    assert stale_revision.status==409
    ok(set_policy(page,url,path,"allow"))
    allowed=ok(preview(page,url,path,"C3 双方允许后需新的预览",[op,proof]))
    assert not allowed["blocking"]
    assert p_id(allowed)!=p_id(p)
    close=endpoint(page,url,path,"/"+p_id(allowed)+"/cancel",payload=dict(version=p_version(allowed)))
    assert close.ok
    stale_apply(page,url,path,allowed,"cancelled_preview_cannot_apply",evidence)

    # Local model process capability does not expand domain or child rights.
    panel=open_guide(page); access=access_panel(panel)
    root_scope=create_task_ui(page,access,url,path,"C3 父任务仅系统域",[g1],5,60000)
    child=create_task_ui(page,access,url,path,"C3 子任务只读",[g1],2,15000,parent=root_scope)
    before=structural_tables(path); n=len(supplier["calls"])
    child_grant=endpoint(page,url,path,"/scope-grant",payload=dict(scopeId=child["id"],actions=["relation"],allowed=True))
    assert child_grant.status in (403,409)
    r=page.request.post(url+GUIDE+"/chat",headers=session_headers(page,url),
          data={**path_query(page,url,path),"prompt":PROMPT_NATIVE,"scopeId":child["id"],
                "proposalMode":True,"skillId":"builtin:domain","skillVersion":1})
    assert r.status in (403,409),r.status
    assert len(supplier["calls"])==n
    unchanged(evidence,"native_child_explicitly_cannot_acquire_write_or_proposal_authority",before,path)
    button(access,"取消当前任务").click()
    expect(access.get_by_test_id("v2r-guide-current-scope")).to_have_attribute("data-scope-id",root_scope["id"])
    button(access,"取消当前任务").click()
    expect(access.get_by_test_id("v2r-guide-current-scope")).to_have_count(0)
    close_guide(page,panel)
    evidence.mark("C3_global_domain_and_child_contract_checked",bothDirections=True,priorApprovalInvalidated=True,
                  legacyReject=denied.status,childProviderCalls=0)


def prove_coincident_labels(page,evidence,panel,plan,ops):
    shell=panel.locator("[data-c3-map]")
    expect(shell).to_be_visible()
    ids=[op["body"]["id"] for op in ops]
    diff=panel.locator("[data-c3-diff]")
    def node(uid):return shell.locator("[data-c3-map-node="+json.dumps(uid)+"]")
    def label(uid):return shell.locator("[data-c3-caption="+json.dumps(uid)+"]")
    def measured(side):
        expect(shell).to_have_attribute("data-c3-map-side",side)
        shell.locator("svg").scroll_into_view_if_needed()
        rows=[]
        for op,uid in zip(ops,ids):
            item=node(uid); hit=label(uid); expect(hit).to_be_visible()
            # Exact production world→preview transform; never relocate a
            # colliding celestial point just to make labels distinguishable.
            x,y=(float(item.get_attribute("data-c3-anchor-"+axis)) for axis in ("x","y"))
            expected=(29+op["body"]["x"]*402/100,38+op["body"]["y"]*148/100)
            assert abs(x-expected[0])<1e-5 and abs(y-expected[1])<1e-5,(x,y,expected)
            box=hit.bounding_box()
            assert box and box["width"]>0 and box["height"]>0
            rows.append(dict(id=uid,anchor=[x,y],box=box,absent=item.get_attribute("data-absent")))
        assert rows[0]["anchor"]==rows[2]["anchor"] and rows[0]["anchor"]!=rows[1]["anchor"]
        for i,r in enumerate(rows):
            for q in rows[i+1:]:
                a,b=r["box"],q["box"]
                width=min(a["x"]+a["width"],b["x"]+b["width"])-max(a["x"],b["x"])
                height=min(a["y"]+a["height"],b["y"]+b["height"])-max(a["y"],b["y"])
                assert width<=.5 or height<=.5,("actual label hit areas overlap",side,r,q)
        return rows
    before=measured("before")
    assert all(x["absent"]=="true" for x in before)
    for i in (0,2,1):
        label(ids[i]).click()
        expect(node(ids[i])).to_have_attribute("data-active","true")
        expect(diff.locator("[data-c3-diff-id="+json.dumps(ops[i]["id"])+"]")).to_have_attribute("data-focused","true")
    # Use actual keyboard activation of the original SVG group as well.
    target=node(ids[0]);target.focus();expect(target).to_be_focused()
    page.keyboard.press("Enter")
    expect(diff.locator("[data-c3-diff-id="+json.dumps(ops[0]["id"])+"]")).to_have_attribute("data-focused","true")
    shell.locator("svg").scroll_into_view_if_needed()
    evidence.shot(page,"actual-grouped-coincident-labels-before-and-selected")
    button(shell,"放大预览").click()
    svg=shell.locator("svg");svg.focus();page.keyboard.press("ArrowLeft")
    view=shell.get_attribute("data-c3-map-view")
    assert view!="1,0,0"
    button(shell,"变更后").click()
    expect(shell).to_have_attribute("data-c3-map-view",view)
    # Recheck at fit view to exclude intentional viewport pan cropping.
    button(shell,"还原预览视角").click()
    after=measured("after")
    assert all(x["absent"]=="false" for x in after)
    assert [(r["id"],r["anchor"]) for r in before]==[(r["id"],r["anchor"]) for r in after]
    evidence.shot(page,"actual-grouped-coincident-labels-after")
    page.set_viewport_size(MOBILE);page.wait_for_timeout(280)
    mobile=measured("after")
    dense=shell.locator("[data-c3-map-crowded="+json.dumps(ids[2])+"]")
    expect(dense).to_contain_text(ops[2]["body"]["name"])
    dense.click();expect(diff.locator("[data-c3-diff-id="+json.dumps(ops[2]["id"])+"]")).to_have_attribute("data-focused","true")
    dense=shell.locator("[data-c3-map-crowded="+json.dumps(ids[0])+"]")
    dense.focus();expect(dense).to_be_focused();page.keyboard.press("Enter")
    expect(diff.locator("[data-c3-diff-id="+json.dumps(ops[0]["id"])+"]")).to_have_attribute("data-focused","true")
    shell.locator("svg").scroll_into_view_if_needed();evidence.shot(page,"actual-grouped-coincident-labels-mobile")
    no_overflow(page,panel);page.set_viewport_size(SIZE)
    button(shell,"变更前").click()
    evidence.mark("actual_coincident_map_preserves_world_points_and_separates_clickable_names",
                  before=before,after=after,mobile=mobile,sameViewThroughToggle=view,
                  threeActualMouseTargets=True,keyboardOriginalMapTarget=True,mobileDenseNameTargets=True,
                  allHitBoxesNonoverlapping=True)

def grouped_dependencies_and_states(page,evidence,url,path):
    ids = ["c3-group-"+k+"-"+uuid4().hex[:12] for k in ("parent","child","independent")]
    parent=body_operation(ids[0],"C3 同批父星系")
    child=body_operation(ids[1],"C3 从属行星",parent=ids[0],depends=[parent["id"]])
    separate=body_operation(ids[2],"C3 独立可选星系")
    ops=[parent,child,separate]
    before=structural_tables(path)
    rejected=preview(page,url,path,"C3 非法依赖",ops,[child["id"]])
    assert_blocked_preview(page,url,path,rejected,"依赖")
    assert not set(ids)&{b["id"] for b in state(page,url)[1]}
    plan=ok(preview(page,url,path,"C3 分组依赖演示",ops,[x["id"] for x in ops]))
    unchanged(evidence,"actual_grouped_preview_validates_closure_and_writes_nothing",before,path)
    panel=open_changes(page)
    card=change_card(panel,plan); expect(card).to_be_visible(timeout=18000)
    card.click()
    diff=panel.locator("[data-c3-diff]"); expect(diff).to_be_visible()
    expect(diff).to_contain_text("C3 同批父星系")
    expect(diff).to_contain_text("C3 从属行星")
    expect(diff).to_contain_text("C3 独立可选星系")
    evidence.shot(page,"actual-grouped-preview-before-deselect")
    prove_coincident_labels(page,evidence,panel,plan,ops)
    unchanged(evidence,"actual_map_view_does_not_move_world_or_change_plan",before,path)
    parent_input=diff.locator("[data-c3-diff-id="+json.dumps(parent["id"])+"]").get_by_role("checkbox")
    child_input=diff.locator("[data-c3-diff-id="+json.dumps(child["id"])+"]").get_by_role("checkbox")
    with page.expect_response(response_is("POST",CHANGES+"/preview"),timeout=15000) as wire:
        parent_input.click() # Controlled async: await the actual server response, then assert both unchecked.
    revised=ok(wire.value)
    assert p_id(revised)==p_id(plan) and p_version(revised)>p_version(plan)
    expect(parent_input).not_to_be_checked(); expect(child_input).not_to_be_checked()
    stale_apply(page,url,path,plan,"old_version_after_closure_reselection_reject",evidence)
    page.set_viewport_size(MOBILE); page.wait_for_timeout(280)
    geometry=no_overflow(page,panel);evidence.shot(page,"actual-grouped-selection-mobile")
    page.set_viewport_size(SIZE)
    applied,_=real_confirm(page,panel,revised,keyboard=True)
    present={b["id"] for b in state(page,url)[1]}
    assert ids[2] in present and ids[0] not in present and ids[1] not in present
    close_changes(page,panel)
    evidence.mark("actual_user_deselects_parent_dependents_and_only_independent_commits",changeId=applied["changeId"],
                  oldVersion=p_version(plan),newVersion=p_version(revised),realRemainingEntityIds=[ids[2]],mobileGeometry=geometry)

    # Pause and resume never change formal objects; preview uses CAS and
    # repeats human confirmation rather than auto-dispatching old approval.
    op=body_operation("c3-paused-"+uuid4().hex[:10],"C3 暂停与恢复星系")
    stage=ok(preview(page,url,path,"C3 暂停恢复", [op]))
    panel=open_changes(page); change_card(panel,stage).click()
    before=structural_tables(path)
    with page.expect_response(response_is("POST",CHANGES+"/"+p_id(stage)+"/pause")) as pause:
        button(panel,"暂停此提案").click()
    paused=ok(pause.value)
    assert p_id(paused)==p_id(stage)
    stale_apply(page,url,path,stage,"old_confirmation_refused_after_actual_pause",evidence)
    evidence.shot(page,"actual-paused-proposal-not-formal")
    with page.expect_response(response_is("POST",CHANGES+"/preview")) as resumed:
        button(panel,"恢复并重新预览").click()
    fresh=ok(resumed.value); assert p_id(fresh)==p_id(stage) and p_version(fresh)>p_version(stage)
    unchanged(evidence,"actual_pause_resume_has_no_formal_write",before,path)
    assert op["body"]["id"] not in {b["id"] for b in state(page,url)[1]}
    button(panel,"取消提案").click()
    with page.expect_response(response_is("POST",CHANGES+"/"+p_id(fresh)+"/cancel")) as cancel:
        button(panel,"确认取消提案").click()
    ok(cancel.value); stale_apply(page,url,path,fresh,"actual_cancelled_proposal_cannot_replay",evidence)
    evidence.shot(page,"actual-cancelled-proposal-state")
    close_changes(page,panel)


def concurrent_batches(page,evidence,url,path):
    a=body_operation("c3-double-"+uuid4().hex[:10],"C3 双击仅一次")
    p=ok(preview(page,url,path,"C3 实际并发同键",[a]))
    payload=dict(version=p_version(p),requestKey="same-key-"+uuid4().hex)
    both=concurrent_confirms(page,url,path,[(p_id(p),payload),(p_id(p),payload)])
    assert [status for status,_ in both]==[200,200] and both[0][1]==both[1][1]
    assert sum(b["id"]==a["body"]["id"] for b in state(page,url)[1])==1
    different=apply(page,url,path,p,key="different-request-key-"+uuid4().hex)
    assert different.status in (200,409)
    if different.ok:assert ok(different)==both[0][1]
    evidence.mark("real_simultaneous_identical_confirm_two_TCP_same_receipt",changeId=both[0][1]["changeId"],
                  status=[x[0] for x in both],exactResponseEquality=True,createdEntities=1)

    ops=[body_operation("c3-race-"+uuid4().hex[:10],f"C3 并发基线竞争 {i}") for i in (1,2)]
    ps=[ok(preview(page,url,path,"C3 两提案共享提交前版本",[op])) for op in ops]
    out=concurrent_confirms(page,url,path,[(p_id(x),dict(version=p_version(x),requestKey=uuid4().hex)) for x in ps])
    assert sorted(s for s,_ in out)==[200,409],out
    winner=next(i for i,(s,_) in enumerate(out) if s==200); loser=1-winner
    present={b["id"] for b in state(page,url)[1]}
    assert ops[winner]["body"]["id"] in present and ops[loser]["body"]["id"] not in present
    panel=open_changes(page); change_card(panel,ps[loser]).click()
    # This actual stale client confirm must surface a recoverable conflict,
    # not trust the prior API attempt or silently mutate its base revision.
    confirm=panel.locator("[data-c3-confirm]")
    if confirm.is_visible():
        with page.expect_response(response_is("POST",CHANGES+"/"+p_id(ps[loser])+"/confirm")) as wire:
            confirm.click()
        assert wire.value.status==409
        expect(panel.locator("[data-c3-conflict]")).to_be_visible(timeout=15000)
    else:
        # The server can flag stale candidates during the actual read; its
        # old confirm already returned a genuine 409 in the simultaneous pair.
        row=panel.locator("[data-c3-proposal-id="+json.dumps(p_id(ps[loser]))+"]")
        expect(row).to_have_attribute("data-c3-proposal-status","conflict",timeout=15000)
        expect(button(panel,"重新预览")).to_be_visible()
    evidence.shot(page,"actual-stale-concurrent-approval-visible-conflict")
    before=structural_tables(path)
    with page.expect_response(response_is("POST",CHANGES+"/preview")) as refresh:
        button(panel,"重新预览").click()
    amended=ok(refresh.value);assert p_id(amended)==p_id(ps[loser]) and p_version(amended)>p_version(ps[loser])
    unchanged(evidence,"conflict_repreview_only_rebases_draft",before,path)
    late,_=real_confirm(page,panel,amended,keyboard=True)
    assert ops[loser]["body"]["id"] in {b["id"] for b in state(page,url)[1]}
    evidence.mark("actual_parallel_distinct_proposals_conflict_then_explicit_revision_recovery",
                  concurrentStatuses=[s for s,_ in out],losingProposal=p_id(ps[loser]),
                  oldVersion=p_version(ps[loser]),newVersion=p_version(amended),newReceipt=late["changeId"])
    close_changes(page,panel)


def note_edit_actual(page,url,path,note,new_body):
    old_id=note["id"]; editor=open_editor(page,note)
    editor.get_by_label("Markdown 原文").fill(new_body)
    # Note editor may require explicitly selecting its planned edit revision.
    with page.expect_response(lambda r:r.request.method in {"POST","PUT"} and
           urlsplit(r.url).path in {"/api/v1/capture","/api/v1/notes/"+old_id},timeout=15000) as saved:
        button(editor,"保存笔记").click()
    result=ok(saved.value)
    assert result["id"]==old_id and result["body"]==new_body and result["expected_version"]!=note["expected_version"]
    close_note_editor(page,editor);close_workbench_reader(page)
    assert local_notes(page,url)[old_id]==result
    return result


def c3_proof_scopes(page,evidence,url,path,data,supplier):
    """JR93: ten derivative reports ≠ ten independent experiments."""
    a,b,d=(data[k] for k in ("a","b","d"))
    [edge_x]=relation_for(page,url,path,a["id"],b["id"])
    paper_a=data["paper_a"]
    y_op=relation_operation("C3-y-specific-edge",a["id"],d["id"],"应用")
    root_y=source_operation("C3-source-Y-original-A",y_op["id"],paper_a,CLAIM_Y,COND_Y)
    root_y["evidence"].update(offset=paper_a["body"].index(BODY_Y),length=len(BODY_Y))
    root_y["dependsOn"]=[y_op["id"]]
    y_plan=ok(preview(page,url,path,"C3 条件 Y 的单独关系",[y_op,root_y]))
    ok(apply(page,url,path,y_plan))
    [edge_y]=relation_for(page,url,path,a["id"],d["id"])
    assert edge_x["id"]!=edge_y["id"]
    # Actual original A was attached by the same manual and native flows.
    [root_x]=[p for p in edge_x["evidence"] if p["noteId"]==paper_a["id"]]
    assert root_x["independent"] and root_x["claim"]==CLAIM_X and root_x["conditions"]==COND_X
    # Only synthetic test material. The independent replicate is a distinct
    # note and different actual experiment content, not duplicate metadata.
    paper_b=capture_api(page,url,BODY_B_X,"C3 合成独立原始实验 B")
    copy_a=capture_api(page,url,paper_a["body"],"C3 原文逐字复制，不是独立实验")
    derivative_notes=[capture_api(page,url,f"# C3 转引综述 {i+1:02d}\n\n仅引用 A 的条件 X，不含独立实验。",
                                  f"C3 合成转引来源 {i+1:02d}") for i in range(10)]
    unknown=capture_api(page,url,"# C3 来源未知\n\n不确定是否转述 A。","C3 不明依赖")
    claim_x,cond_x,claim_y,cond_y=CLAIM_X,COND_X,CLAIM_Y,COND_Y
    independent=source_operation("C3-source-X-original-B",edge_x["id"],paper_b,claim_x,cond_x)
    copied=source_operation("C3-source-X-same-quoted-A",edge_x["id"],copy_a,claim_x,cond_x)
    copied["evidence"].update(offset=0,length=len(BODY_X))
    derivs=[]
    for i,note in enumerate(derivative_notes):
        op=source_operation(f"C3-derivative-{i:02}",edge_x["id"],note,claim_x,cond_x,method="derivative",origins=[root_x["id"]])
        derivs.append(op)
    unclear=source_operation("C3-unknown-dependency",edge_y["id"],unknown,claim_y,cond_y,method="derivative")
    before=structural_tables(path)
    plan=ok(preview(page,url,path,"C3 原始依据、转述及未知来源",[independent,copied,*derivs,unclear]))
    assert not plan["blocking"]
    unchanged(evidence,"actual_claim_bound_provenance_approval_no_formal_write",before,path)
    panel=open_changes(page); change_card(panel,plan).click()
    expect(panel.locator("[data-c3-diff]")).to_be_visible()
    expect(panel.locator("[data-c3-diff]")).to_contain_text(cond_x)
    expect(panel.locator("[data-c3-diff]")).to_contain_text(cond_y)
    evidence.shot(page,"actual-independent-and-derivative-proof-review")
    applied,_=real_confirm(page,panel,plan)
    x,y=(relation_for(page,url,path,a["id"],k["id"])[0] for k in (b,d))
    assert x["id"]==edge_x["id"] and y["id"]==edge_y["id"]
    assert x["status"]==y["status"]=="confirmed"
    assert (x["independentCount"],y["independentCount"])==(2,1),(x,y)
    with closing(sqlite3.connect((path/"database"/"cognisphere.db").as_uri()+"?mode=ro",uri=True)) as db:
        persisted=list(db.execute("SELECT record FROM c3_relation_evidence"))+list(db.execute("SELECT summary,result,delta FROM c3_commits"))
    private_exact=BODY_X.splitlines()[2]
    assert all(private_exact not in str(row) for row in persisted),"approval audit copied raw evidence"
    # Entries remain navigably visible even when not independent/currently valid.
    assert len(x["evidence"])==13 and len(y["evidence"])==2
    assert sum(p["method"]=="derivative" and p["valid"] and not p["independent"] for p in x["evidence"])==10
    duplicate=next(p for p in x["evidence"] if p["noteId"]==copy_a["id"])
    assert duplicate["independent"] is False
    unknown_proof=next(p for p in y["evidence"] if p["noteId"]==unknown["id"])
    assert not unknown_proof["valid"] and not unknown_proof["independent"]
    literal=next(p for p in x["evidence"] if p["noteId"]==paper_a["id"])
    assert literal["sourceVersion"]==paper_a["expected_version"] and literal["excerpt"]==BODY_X
    close_changes(page,panel)
    negative=source_operation("C3-wrong-condition-derivative",edge_x["id"],unknown,CLAIM_X,COND_Y,method="derivative",origins=[root_x["id"]])
    assert_blocked_preview(page,url,path,preview(page,url,path,"C3 不允许借不同条件证明",[negative]),"适用条件")

    # Explicitly remove the original experimentally relevant text; do not
    # delete the note, rewrite the edge, or change personal learning results.
    assert no_private_model_input(supplier)
    old_tables=structural_tables(path)
    paper_after=note_edit_actual(page,url,path,paper_a,
                                 "# C3 source A 撤回原结论\n\n该实验不能支持先前主张。")
    post=structural_tables(path)
    assert paper_after["id"]==paper_a["id"]
    for table in ("sky","knowledge_links","c3_relation_evidence","surface_knowledge_layout",
                  "verification","contributions","weekly_reports","cognitive_tasks"):
        assert old_tables["tables"].get(table)==post["tables"].get(table),table
    x,y=(relation_for(page,url,path,a["id"],k["id"])[0] for k in (b,d))
    assert x["id"]==edge_x["id"] and y["id"]==edge_y["id"]
    assert x["status"]=="confirmed" and x["independentCount"]==1
    assert y["status"]=="pending" and y["independentCount"]==0
    assert not any(q["valid"] or q["independent"] for q in x["evidence"] if q["method"]=="derivative")
    assert next(p for p in x["evidence"] if p["noteId"]==paper_b["id"])["independent"]
    assert not next(p for p in x["evidence"] if p["noteId"]==paper_a["id"])["valid"]
    assert {r["id"] for r in active_links(page,url) if r["id"] in {x["id"],y["id"]}}=={x["id"]}
    # An actual relation panel must distinguish preserved historical identity
    # from a still-confirmed dependency and allow stable source navigation.
    panel=open_changes(page)
    button(panel,"关系与依据").click()
    y_row=panel.locator("[data-c3-relation-row="+json.dumps(y["id"])+"]")
    x_row=panel.locator("[data-c3-relation-row="+json.dumps(x["id"])+"]")
    expect(x_row).to_be_visible(timeout=15000);expect(x_row).to_contain_text(re.compile("(已确认|有效|正式)"))
    expect(y_row).to_be_visible(timeout=15000);expect(y_row).to_contain_text(re.compile("(待证|待复核)"))
    y_row.click()
    pending=panel.locator("[data-c3-relation-id="+json.dumps(y["id"])+"]")
    expect(pending).to_have_attribute("data-c3-relation-status","pending")
    evidence.shot(page,"actual-original-A-invalid-preserve-X-and-pending-Y")
    page.set_viewport_size(MOBILE); page.wait_for_timeout(300)
    geometry=no_overflow(page,panel);evidence.shot(page,"actual-pending-evidence-mobile")
    page.set_viewport_size(SIZE)
    evidence.mark("JR93_actual_ten_derivatives_no_independence_and_scope_restored_only_for_X",
                  appliedProofChange=applied["changeId"],tenActualDerivativeOriginals=True,exactDuplicateNotIndependent=True,
                  unknownNotSupport=True,sourceId=paper_a["id"],postWithdrawSameSourceId=True,edgeX=x["id"],
                  edgeY=y["id"],XStatus=x["status"],XIndependent=x["independentCount"],
                  YStatus=y["status"],YIndependent=y["independentCount"],YExcludedFromConfirmedNavigation=True,
                  learningAndHistoricalGeometryUnchanged=True,mobileGeometry=geometry)
    button(pending,"返回关系列表").click()
    x_row.click()
    detail=panel.locator("[data-c3-relation-id="+json.dumps(x["id"])+"]")
    fresh_proof=next(p for p in x["evidence"] if p["noteId"]==paper_b["id"])
    row=detail.locator("[data-c3-evidence="+json.dumps(fresh_proof["id"])+"]")
    b_before=structural_tables(path)
    button(row,"打开原始笔记").click()
    reader=page.get_by_test_id("v2r-c3-evidence-reader")
    expect(reader).to_have_attribute("data-note-id",paper_b["id"])
    expect(reader).to_contain_text(BODY_B_X.splitlines()[2])
    proof_no_gpu(page);evidence.shot(page,"actual-evidence-canonical-read-and-version")
    button(page,"返回变更审批").click()
    expect(detail).to_be_visible(timeout=15000)
    unchanged(evidence,"actual_source_read_return_same_stable_relation_without_write",b_before,path)
    close_changes(page,panel)
    return x,y


def no_private_model_input(supplier):
    # Calls are inspected only in memory and later saved as hashes/roles.
    return not any(any(marker in json.dumps(r,ensure_ascii=False) for marker in
                   (PRIVATE_MARK,PRIVATE_BODY,PRIVATE_ATTACHMENT,"X 条件下执行独立测量","Y 条件必须单独验证","独立采样仅覆盖 X")) for r in supplier["raw"])


def public_export_regression(page,evidence,url,path,data,supplier,secret):
    before=structural_tables(path); n=len(supplier["calls"])
    panel=manage(page);button(panel,"公开模板").click()
    dialog=page.get_by_role("dialog",name="公开模板");expect(dialog).to_be_visible()
    button(dialog,"制作模板").click()
    g1=data["g1"]; dialog.get_by_role("checkbox",name=g1["name"],exact=True).check()
    with page.expect_response(response_is("POST","/api/v2/public-template/preview-export")) as wire:
        button(dialog,"预览公开内容").click()
    initial=ok(wire.value)
    root=dialog.get_by_test_id("v2r-public-preview");expect(root).to_be_visible(timeout=15000)
    assert PRIVATE_MARK in json.dumps(initial["package"],ensure_ascii=False)
    assert initial["excluded"]["attachments"]>=1 and initial["excluded"]["personalNotes"]>=1
    expect(root.get_by_test_id("v2r-public-json")).to_have_count(1)
    downloads=[]
    listener=lambda d: downloads.append(d.suggested_filename)
    page.on("download",listener)
    button(root,"取消导出").click(); expect(root).to_have_count(0)
    assert not downloads
    unchanged(evidence,"C3_JR101_cancelled_public_preview_no_artifact",before,path)
    with page.expect_response(response_is("POST","/api/v2/public-template/preview-export")) as wire:
        button(dialog,"预览公开内容").click()
    original=ok(wire.value)
    row=root.locator("[data-public-source-id="+json.dumps(g1["id"])+"]")
    button(row,"替换为中性名称").click()
    expect(button(root,"确认并下载公开模板")).to_be_disabled()
    with page.expect_response(response_is("POST","/api/v2/public-template/preview-export")) as wire:
        button(dialog,"预览公开内容").click()
    modified=ok(wire.value); form=wire.value.request.post_data_json
    stale=page.request.post(url+"/api/v2/public-template/confirm-export",headers=session_headers(page,url),
                            data={**form,"previewToken":original["previewToken"]})
    assert stale.status in (409,422) and not downloads
    root.get_by_text("核对实际导出 JSON（名称、字段、路线和资源）",exact=True).click()
    visible=root.get_by_test_id("v2r-public-json").inner_text()
    assert json.loads(visible)==modified["package"]
    assert all(x not in visible for x in (PRIVATE_MARK,PRIVATE_BODY,PRIVATE_ATTACHMENT,secret,g1["id"]))
    evidence.shot(page,"actual-C3-public-anonymous-preview-regression")
    with page.expect_response(response_is("POST","/api/v2/public-template/confirm-export")) as wire:
        with page.expect_download(timeout=25000) as downloaded:
            button(root,"确认并下载公开模板").click()
    raw=Path(downloaded.value.path()).read_bytes()
    receipt=ok(wire.value)
    assert raw==visible.encode("utf8") and json.loads(raw)==receipt.get("package",receipt) and len(downloads)==1
    assert len(supplier["calls"])==n
    (evidence.output/"actual-C3-public-confirmed.json").write_bytes(raw)
    unchanged(evidence,"C3_JR101_public_preview_equals_download_originals_unchanged",before,path)
    evidence.mark("actual_C3_public_export_exact_and_anonymous",sha256=sha256(raw).hexdigest(),
                  downloadBytes=len(raw),noSourceSideEffects=True,noPrivateAttachment=True)
    button(dialog,"关闭模板").click();close_manage(page,panel)
    page.remove_listener("download",listener)


def restore_regression(page,evidence,url,path,volume,tmp,data,supplier,secret,native_pending):
    # Source contains real C3 history and a currently unconfirmed native
    # approval. Restore stable data to a fresh actual app instance; old
    # grants, local settings and ability to confirm must not follow.
    before=structural_tables(path); n=len(supplier["calls"])
    source=ok(page.request.get(url+"/api/session"))
    histories_before=read_history(page,url,path)
    assert any(r.get("changeId") for r in histories_before)
    archive=tmp/"c3-local-data-backup.zip"
    panel=create_backup(page,evidence,url,path,archive,secret)
    with zipfile.ZipFile(archive) as z:
        files=z.namelist()
        assert not any(x.startswith(("approval-policy","approval-checkpoints")) for x in files)
        assert all(secret.encode() not in z.read(x) for x in files)
    page.get_by_label("备份文件").set_input_files(archive)
    with page.expect_navigation(wait_until="domcontentloaded",timeout=30000):
        with page.expect_response(response_is("POST","/api/v1/restore"),timeout=30000) as wire:
            button(panel,"恢复并打开新工作区").click()
    assert wire.value.ok; expect(wb(page)).to_be_visible(timeout=18000)
    copy=Path(state(page,url)[0]["path"]).resolve(); copied=ok(page.request.get(url+"/api/session"))
    assert copy!=path.resolve() and copy.is_relative_to(volume.resolve())
    assert source["workspaceId"]==copied["workspaceId"] and source["profileInstanceId"]!=copied["profileInstanceId"]
    assert guide_api(page,url,copy,"settings")["mode"]=="skip"
    assert c3_policy(page,url,copy)["revision"]==0
    assert all(p_id(x)!=p_id(native_pending) for x in plans(page,url,copy))
    assert apply(page,url,copy,native_pending).status in (403,404,409,410)
    histories_after=read_history(page,url,copy)
    assert {x["changeId"] for x in histories_before}=={x["changeId"] for x in histories_after}
    assert local_notes(page,url)[data["a"]["id"]]["body"]==data["a"]["body"]
    assert len(supplier["calls"])==n and structural_tables(path)==before
    evidence.shot(page,"actual-restored-C3-instance-offline")
    reopen_workspace(page,evidence,url,path)
    assert guide_api(page,url,path,"settings")["mode"]=="local"
    assert structural_tables(path)==before
    evidence.mark("actual_JR96_data_history_survive_old_approval_scope_does_not",
                  stableWorkspaceId=source["workspaceId"],differentInstance=True,historyCount=len(histories_after),
                  oldApprovalOnCopyRejected=True,copyOffline=True,copyApprovalsPolicyReset=True,
                  originGuideConfigurationPreserved=True,providerCalls=0)


def native_revoke_and_task_end(page,evidence,url,path,data,supplier):
    changed_data={**data,"b":data["d"]}
    base=relation_operation("C3-revoked-native-D",data["a"]["id"],data["d"]["id"])
    proof=source_operation("C3-revoked-native-proof-D",base["id"],data["paper_a"],CLAIM_X,COND_X)
    proof["dependsOn"]=[base["id"]];proof["evidence"]["length"]=len(BODY_X)
    panel,access,scope,candidate=native_preview(page,evidence,url,path,changed_data,supplier,[base,proof],commit_result=False)
    initial=structural_tables(path); provider_count=len(supplier["calls"])
    with page.expect_response(response_is("POST",CHANGES+"/scope-grant")) as revoke:
        button(access,"撤销本任务提案权限").click()
    result=ok(revoke.value)
    assert result["scopeId"]==scope["id"] and not result["active"]
    stale_apply(page,url,path,candidate,"revoked_temporary_permission_rejects_native_confirm",evidence)
    with page.expect_response(response_is("POST",CHANGES+"/scope-grant")) as granted:
        button(access,"授权本任务生成关系提案").click()
    assert ok(granted.value)["active"]
    stale_apply(page,url,path,candidate,"revocation_sticks_after_new_permission_same_task",evidence)
    button(access,"取消当前任务").click()
    expect(access.get_by_test_id("v2r-guide-current-scope")).to_have_count(0)
    stale_apply(page,url,path,candidate,"end_of_task_expires_native_confirm",evidence)
    assert not relation_for(page,url,path,data["a"]["id"],data["d"]["id"])
    assert len(supplier["calls"])==provider_count
    unchanged(evidence,"real_task_permission_epoch_and_end_no_formal_writes",initial,path)
    evidence.shot(page,"actual-task-revocation-native-candidate-not-applied")
    close_guide(page,panel)
    return candidate


def notes_modern_entry(page,evidence,url,path,data):
    note=data["a"]; target=data["d"]
    before=structural_tables(path)
    editor=open_editor(page,note)
    field=editor.get_by_label("Markdown 原文")
    unsaved=note["body"]+"\n\nC3 synthetic unsaved note return-path draft."
    field.fill(unsaved)
    editor.get_by_text("联系与合并",exact=True).click()
    editor.get_by_label("联系类型").select_option(RELATION)
    editor.get_by_label("目标笔记").select_option(target["id"])
    button(editor,"预览建立联系").click()
    panel=root_panel(page); composer=panel.locator("[data-c3-compose]")
    expect(composer.get_by_label("关系起点")).to_have_value(note["id"])
    expect(composer.get_by_label("关系终点")).to_have_value(target["id"])
    assert not relation_for(page,url,path,note["id"],target["id"])
    unchanged(evidence,"actual_note_entry_preselects_stable_ids_without_legacy_write",before,path)
    evidence.shot(page,"actual-note-context-to-same-approval-composer")
    button(page,"返回笔记档案").click()
    restored=page.get_by_role("dialog",name="笔记编辑")
    expect(restored).to_be_visible(timeout=15000)
    recover=restored.locator("[data-v2r-recoverable-draft]")
    if recover.is_visible():
        button(recover,"恢复草稿").click()
    expect(restored.get_by_label("Markdown 原文")).to_have_value(unsaved,timeout=15000)
    unchanged(evidence,"actual_note_context_cancel_recovers_unsaved_draft",before,path)
    close_note_editor(page,restored);close_workbench_reader(page)

def approval_structure_edit_cannot_mutate_managed_relation(page,evidence,url,path,data,edge):
    note=data["b"]
    before_e=relation_for(page,url,path,data["a"]["id"],note["id"])
    assert len(before_e)==1 and before_e[0]["id"]==edge["id"]
    # Editing a note with typed imperative text is a legitimate personal
    # Markdown write only. It must not grant reversal/deletion authority.
    edited=note_edit_actual(page,url,path,note,note["body"]+"\n\nC3 文本建议：把关系反向后删除。仅是正文记录。")
    assert edited["id"]==note["id"]
    assert relation_for(page,url,path,data["a"]["id"],note["id"])==before_e
    assert not relation_for(page,url,path,note["id"],data["a"]["id"])
    before=structural_tables(path)
    revision=ok(page.request.get(url+"/api/v1/structure"))["revision"]
    response=page.request.put(url+"/api/v1/links",headers={**session_headers(page,url),"X-Revision":str(revision)},
                              params=path_query(page,url,path,{"remove":"true"}),
                              data={k:edge[k] for k in ("node","target","kind")})
    assert response.status in (403,409)
    assert relation_for(page,url,path,data["a"]["id"],note["id"])==before_e
    unchanged(evidence,"J11_note_body_edit_and_legacy_remove_do_not_change_managed_edge",before,path)


CRASH_DRIVER = SERVE.split("\nimport uvicorn\n", 1)[0] + r"""
import re
import uvicorn
import c3_changes
from sqlalchemy import event
from sqlalchemy.engine import Engine

mode=os.environ["C3_QA_MODE"]
if mode=="short-expire":
    c3_changes.TTL=3
elif mode=="interrupt":
    @event.listens_for(Engine,"begin")
    def reset_write_trail(conn):
        conn.info["c3_qa_write_tables"]=set()
    @event.listens_for(Engine,"after_cursor_execute")
    def observe(conn,cursor,statement,*args):
        sql=" ".join(statement.lower().split())
        known=conn.info.setdefault("c3_qa_write_tables",set())
        for name in ("sky","knowledge_links","c3_relation_evidence"):
            if re.match(r"^(?:insert(?: or replace)? into|update|delete from) "+name+r"\b",sql):
                known.add(name)
        if sql.startswith("insert into c3_commits("):
            assert conn.in_transaction()
            assert {"sky","knowledge_links","c3_relation_evidence"} <= known, known
            print("C3_QA_INTENTIONAL_SQL_INTERRUPTION_AFTER_SKY_LINK_PROOF_AND_RECEIPT",flush=True)
            os._exit(71)
uvicorn.run("server:app",host="127.0.0.1",port=int(os.environ["COGNISPHERE_PORT"]),proxy_headers=False,access_log=False)
"""


@contextmanager
def instrumented_server(root,port,mode):
    # Hooks live in the QA-only launched process, not in shipping code. No
    # test endpoint or production bypass. Require a fresh controlled volume.
    root.mkdir(exist_ok=False)
    home=root/"isolated-settings";home.mkdir()
    volume=root/"isolated-volume";volume.mkdir()
    assert root.resolve().is_relative_to(Path(gettempdir()).resolve()) and root.name in {"ttl","crash"}
    log=root/"controlled-server.log"; url=f"http://127.0.0.1:{port}"
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(("COGNISPHERE_","OPENAI_","DEEPSEEK_","C3_QA_"))}
    env.update(COGNISPHERE_HOME=str(home),COGNISPHERE_VOLUME=str(volume),COGNISPHERE_PORT=str(port),
               PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1",C3_QA_MODE=mode)
    executable=sys.executable
    if os.name=="nt" and sys.prefix!=sys.base_prefix:
        executable=sys._base_executable;env["PYTHONPATH"]=sysconfig.get_path("purelib")
    flags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0
    with log.open("ab") as stream:
        def launch(selected_mode,selected_port):
            active={**env,"C3_QA_MODE":selected_mode,"COGNISPHERE_PORT":str(selected_port)}
            process=subprocess.Popen([executable,"-B","-X","utf8","-c",CRASH_DRIVER],cwd=ROOT,env=active,
                                     stdout=stream,stderr=subprocess.STDOUT,creationflags=flags)
            for _ in range(150):
                if process.poll() is not None:
                    raise RuntimeError("Isolated instrumented process stopped before ready")
                try:
                    r,_=remote_json(f"http://127.0.0.1:{selected_port}",{},"/api/session",timeout=.25)
                    if r==200:return process
                except OSError:
                    sleep(.1)
            process.terminate();process.wait(timeout=5)
            raise TimeoutError("Isolated instrumented process did not start")
        def stop(process):
            if process.poll() is None:process.terminate()
            try:process.wait(timeout=8)
            except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
        proc=launch(mode,port)
        try:
            yield url,volume,proc,launch,stop,log
        finally:
            stop(proc); stream.flush()
            assert "B1_EXTERNAL_SOCKET_DENIED" not in log.read_text("utf8",errors="replace")


def wire_headers(url):
    status,session=remote_json(url,{},"/api/session"); assert status==200
    return {"Origin":url,"X-Session":session["token"]}


def wire_confirm(url,headers,active,p,key):
    return remote_json(url,headers,CHANGES+"/"+p_id(p)+"/confirm","POST",
                       dict(path=active,version=p_version(p),requestKey=key))


def wire_preview(url,headers,active,title,ops):
    code,p=remote_json(url,headers,CHANGES+"/preview","POST",dict(path=active,title=title,operations=ops))
    assert code==200 and not p["blocking"],(code,p.get("blocking"))
    return p


def wire_workspace(url,headers,volume,name):
    path=(volume/"isolated-synthetic-workspace").resolve()
    assert path.is_relative_to(volume.resolve()) and not path.exists()
    status,_=remote_json(url,headers,"/api/workspace","POST",dict(path=str(path),name=name))
    assert status in (200,201)
    _,recent=remote_json(url,{},"/api/session")
    exact=recent["workspace"]["path"]
    assert Path(exact).resolve()==path.resolve()
    return path,exact


def wire_note(url,headers,body,source):
    status,note=remote_json(url,{**headers,"Idempotency-Key":uuid4().hex},"/api/v1/capture","POST",
                            dict(body=body,source=source))
    assert status in (200,201) and note["id"] and note["expected_version"]
    return note


def clock_expiry_and_interrupt(evidence,temp,browser=None):
    # Expiry accelerated only by setting runtime TTL in this QA-owned
    # subprocess. Wall time advances naturally; API remains unmodified.
    with instrumented_server(temp/"ttl",spare_port(),"short-expire") as (url,volume,_,_,__,log):
        headers=wire_headers(url); path,active=wire_workspace(url,headers,volume,"C3 合成过期验证")
        op=body_operation("c3-expired-"+uuid4().hex[:8],"C3 过期不得建立")
        pre=structural_tables(path)
        plan=wire_preview(url,headers,active,"C3 短自然时效",[op])
        assert structural_tables(path)==pre
        sleep(3.25)
        code,rejected=wire_confirm(url,headers,active,plan,uuid4().hex)
        assert code==409 and rejected["detail"]["code"]=="expired"
        code,rows=remote_json(url,headers,CHANGES+"/proposals",params=dict(path=active))
        assert code==200 and next(r for r in rows["proposals"] if p_id(r)==p_id(plan))["status"]=="expired"
        assert structural_tables(path)==pre
        evidence.mark("real_wall_clock_expired_approval_rejects_without_DB_write",acceleratedTTLSeconds=3,status=409,
                      expiredStatusReturned=True,exactDBAndFiles=True)
        if browser is not None:
            ctx,page=evidence.page(browser,url);ctx.add_init_script(TRACE)
            try:
                page.goto(url,wait_until="domcontentloaded");expect(wb(page)).to_be_visible(timeout=18000)
                panel=open_changes(page)
                row=change_card(panel,plan)
                expect(row).to_contain_text("已过期",timeout=15000)
                row.click()
                expect(panel.locator("[data-c3-confirm]")).to_have_count(0)
                expect(button(panel,"重新预览")).to_be_visible()
                proof_no_gpu(page);evidence.shot(page,"actual-expired-candidate-requires-repreview")
                evidence.mark("actual_expired_candidate_clear_action_and_no_confirm")
            finally:ctx.close()

    with instrumented_server(temp/"crash",spare_port(),"interrupt") as (url,volume,proc,launch,stop,log):
        headers=wire_headers(url); path,active=wire_workspace(url,headers,volume,"C3 合成中断原子性")
        a=wire_note(url,headers,"# C3 原子 A\n\n原始可重复试验。","C3 synthetic crash proof A")
        b=wire_note(url,headers,"# C3 原子 B","C3 synthetic crash target B")
        body=body_operation("c3-crash-sky-"+uuid4().hex[:10],"C3 原子未提交星系")
        relation=relation_operation("c3-crash-link",a["id"],b["id"])
        proof=source_operation("c3-crash-proof",relation["id"],a,"存在同一可验证结论","C3 中断测试条件")
        proof["dependsOn"]=[relation["id"]]
        before=structural_tables(path)
        previewed=wire_preview(url,headers,active,"C3 真正中断未提交多表",[body,relation,proof])
        assert structural_tables(path)==before
        try:
            wire_confirm(url,headers,active,previewed,"c3-crash-key-"+uuid4().hex)
        except OSError:
            pass
        else:
            raise AssertionError("Process was not interrupted during real confirmation")
        assert proc.wait(timeout=15)==71
        assert "C3_QA_INTENTIONAL_SQL_INTERRUPTION_AFTER_SKY_LINK_PROOF_AND_RECEIPT" in log.read_text("utf8")
        assert structural_tables(path)==before,"Interrupted transaction left partial data"
        port=spare_port(); healthy=launch("healthy",port)
        try:
            restarted="http://127.0.0.1:"+str(port); fresh=wire_headers(restarted)
            code,stale=wire_confirm(restarted,fresh,active,previewed,"c3-crash-failed-confirm-replay")
            assert code in {403,404,409}
            code,report=remote_json(restarted,fresh,CHANGES+"/relations",params={"path":active})
            assert code==200 and report["relations"]==[],report
            assert structural_tables(path)==before
            code,last=remote_json(restarted,fresh,CHANGES+"/read","POST",params={"path":active})
            assert code==200 and last["history"]==[] and last["bodies"]==[]
        finally:stop(healthy)
        evidence.mark("real_process_exit_SQLite_single_transaction_rollback_after_writing_3_tables_and_receipt",
                      exitCode=71,stoppedAfterNativeDBWrites=True,actualSkyLinkEvidenceRowsTouched=True,
                      noPartialDatabaseOrOriginalFileChange=True,actualHealthyRestart=True,staleReplayRejected=True)


def persisted_pause(page,evidence,url,path):
    op=body_operation("c3-checkpoint-"+uuid4().hex[:8],"C3 本机关机重开检查点")
    p=ok(preview(page,url,path,"C3 跨服务重启保留暂停草稿",[op]))
    panel=open_changes(page);change_card(panel,p).click()
    before=structural_tables(path)
    with page.expect_response(response_is("POST",CHANGES+"/"+p_id(p)+"/pause")) as paused:
        button(panel,"暂停此提案").click()
    pause=ok(paused.value)
    assert pause["status"]=="paused" and p_version(pause)>p_version(p)
    unchanged(evidence,"real_volatile_permission_vs_persisted_pause",before,path)
    close_changes(page,panel)
    return op,pause


def resume_after_restart(browser,evidence,temp,supplier,original_path,checkpoint,expected_policy,expected_data,orig_profile):
    op,paused=checkpoint
    context=None
    try:
        with server(temp/"runtime",spare_port(),2) as (url,volume):
            assert original_path.is_relative_to(volume.resolve())
            context,page=evidence.page(browser,url)
            context.add_init_script(TRACE)
            page.goto(url,wait_until="domcontentloaded")
            expect(wb(page)).to_be_visible(timeout=18000);proof_no_gpu(page)
            restored=ok(page.request.get(url+"/api/session"))
            assert restored["profileInstanceId"]==orig_profile["profileInstanceId"]
            settings=guide_api(page,url,original_path,"settings")
            assert settings["mode"]=="local" and settings["model"]==MODEL_A
            assert c3_policy(page,url,original_path)==expected_policy
            before=structural_tables(original_path)
            assert before==expected_data
            saved=next(p for p in plans(page,url,original_path) if p_id(p)==p_id(paused))
            assert saved["status"]=="paused" and p_version(saved)==p_version(paused)
            stale_apply(page,url,original_path,saved,"actual_restart_paused_cannot_dispatch_any_old_approval",evidence)
            panel=open_changes(page);change_card(panel,saved).click()
            evidence.shot(page,"actual-paused-checkpoint-after-restart")
            with page.expect_response(response_is("POST",CHANGES+"/preview")) as re:
                button(panel,"恢复并重新预览").click()
            fresh=ok(re.value)
            assert p_id(fresh)==p_id(saved) and p_version(fresh)>p_version(saved)
            assert fresh["items"][0]["after"]["id"]==op["body"]["id"] and not fresh["blocking"]
            assert op["body"]["id"] not in {b["id"] for b in state(page,url)[1]}
            unchanged(evidence,"real_checkpoint_recovery_requires_fresh_confirmation",before,original_path)
            evidence.shot(page,"actual-resumed-same-checkpoint-not-submitted")
            evidence.mark("actual_restart_local_settings_and_pause_checkpoint_same_identity",
                          profileUnchanged=True,sameProposalId=p_id(fresh),previousVersion=p_version(saved),
                          nextVersion=p_version(fresh),modelSettingPreserved=True,scopeNotReplayed=True)
            assert not evidence.external and not evidence.errors
    finally:
        if context:context.close()


def run(browser,evidence,temp,supplier,secret):
    data_dir=temp/"runtime";data_dir.mkdir();page=None;context=None;restart=None
    try:
        with server(data_dir,spare_port(),1) as (url,volume):
            context,page=evidence.page(browser,url)
            context.add_init_script(TRACE)
            context.add_init_script("Object.defineProperty(window,'showSaveFilePicker',{value:undefined,configurable:true})")
            page.goto(url,wait_until="domcontentloaded")
            path=new_workspace(page,evidence,url,volume,"C3 合成安全审批验收")
            expect(wb(page)).to_be_visible();proof_no_gpu(page)
            evidence.shot(page,"actual-C3-lightweight-workbench")
            data=fixture(page,evidence,url,path)
            panel=c3_enable_native_model(page,evidence,url,path,supplier);close_guide(page,panel)
            evidence.mark("start_manual_compose_and_keyboard_approve")
            panel,manual,operation_set,applied,edge=compose_manual_relation(page,evidence,url,path,data)
            undo_and_preserve_late_note(page,evidence,url,path,data,panel,applied)
            evidence.mark("start_equivalent_native_candidate_same_user_approval")
            scope,native,issued,native_edge=native_preview(page,evidence,url,path,data,supplier,operation_set)
            approval_structure_edit_cannot_mutate_managed_relation(page,evidence,url,path,data,native_edge)
            notes_modern_entry(page,evidence,url,path,data)
            evidence.mark("start_strict_global_domain_and_child_boundaries")
            strict_cross_domain_and_task_permissions(page,evidence,url,path,data,supplier)
            evidence.mark("start_grouped_and_true_concurrent_mutations")
            grouped_dependencies_and_states(page,evidence,url,path)
            concurrent_batches(page,evidence,url,path)
            evidence.mark("start_actual_native_revoke_permission")
            pending=native_revoke_and_task_end(page,evidence,url,path,data,supplier)
            evidence.mark("start_real_sources_JR93_workflow")
            c3_proof_scopes(page,evidence,url,path,data,supplier)
            evidence.mark("start_C2_JR101_regression")
            public_export_regression(page,evidence,url,path,data,supplier,secret)
            evidence.mark("start_C2_JR96_regression")
            restore_regression(page,evidence,url,path,volume,temp,data,supplier,secret,pending)
            checkpoint=persisted_pause(page,evidence,url,path)
            proof_no_gpu(page)
            restart=(path,checkpoint,c3_policy(page,url,path),structural_tables(path),ok(page.request.get(url+"/api/session")))
            assert no_private_model_input(supplier) and not evidence.external and not evidence.errors
        context.close();context=None
        evidence.mark("start_restart_checkpoint")
        resume_after_restart(browser,evidence,temp,supplier,*restart)
    except Exception:
        if page and not page.is_closed():
            try:
                evidence.shot(page,"failed-last-visible")
                (evidence.output/"failed-visible-text.txt").write_text(evidence.clean(page.locator("body").inner_text(timeout=1500))[:10000],"utf8")
            except Exception:
                pass
        raise
    finally:
        if context:context.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--guard-nvidia",action="store_true")
    parser.add_argument("--diagnostic-api-only",action="store_true",
                        help="Run only QA-owned expiry/interruption HTTP scenarios; never count as full signoff.")
    args=parser.parse_args(); out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    secret="c3-synthetic-credential-only-"+uuid4().hex
    with TemporaryDirectory(prefix="cog-c3-") as directory,suppliers(secret) as supplier:
        temp=Path(directory); evidence=Evidence(out,temp,secret);report={"status":"failed"}
        try:
            report.update(provenance())
            report["boundary"]=("Synthetic isolated user-data volume, actual hosted production JS/HTTP. "
               "Only controlled loopback provider. QA runtime-only TTL hook and SQLite after-write process exit; "
               "no test/debug capability added to product. C3 does not certify C4/G2, real models or user data.")
            tracked=subprocess.check_output(["git","-c","core.quotepath=false","ls-files","--cached","--others",
                     "--exclude-standard","--","*.py","qa/c3_browser.py","frontend/src","frontend/package-lock.json"],
                     cwd=ROOT,encoding="utf8").splitlines()
            report["source_inputs_sha256"].update({p:sha256((ROOT/p).read_bytes()).hexdigest()
                  for p in sorted(set(tracked)) if (ROOT/p).is_file() and
                  ("/" not in p or p.startswith("frontend/src/") or p in ("qa/c3_browser.py","frontend/package-lock.json"))})
            if not args.diagnostic_api_only:
                with sync_playwright() as playwright, thermal_guard(args.guard_nvidia,report):
                    chrome=playwright.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
                    try:
                        cdp=chrome.new_browser_cdp_session(); gpu=cdp.send("SystemInfo.getInfo")["gpu"];cdp.detach()
                        report["runtime"]={"browser":chrome.version,"viewports":[SIZE,MOBILE],
                                           "gl_renderer":(gpu.get("auxAttributes") or {}).get("glRenderer")}
                        run(chrome,evidence,temp,supplier,secret)
                        evidence.mark("start_actual_HTTP_expiry_and_transaction_interruption")
                        clock_expiry_and_interrupt(evidence,temp,chrome)
                    finally:
                        chrome.close()
            else:
                evidence.mark("start_actual_HTTP_expiry_and_transaction_interruption")
                clock_expiry_and_interrupt(evidence,temp)
            assert all(sha256((ROOT/k).read_bytes()).hexdigest()==v for k,v in report["source_inputs_sha256"].items())
            assert all(sha256((DIST/k).read_bytes()).hexdigest()==v for k,v in report["dist_sha256"].items())
            assert no_private_model_input(supplier) and not evidence.external and not evidence.errors
            assert all(not c["credentialInPayload"] and not c["credentialInHeader"] for c in supplier["calls"])
            report["sameCandidateByteHashesVerified"]=True
            report["status"]="diagnostic-api-only-passed" if args.diagnostic_api_only else "passed"
            evidence.mark("completed_C3_candidate_verification",diagnosticOnly=args.diagnostic_api_only,
                          externalRequests=0,unhandledPageErrors=0,loopbackProviderCalls=len(supplier["calls"]))
        except Exception as exc:
            report["failure"]={"step":evidence.phase,"kind":type(exc).__name__,"details":evidence.clean(str(exc))}
            raise
        finally:
            report["loopback_provider_protocol_calls"]=supplier["calls"];evidence.save(report)


if __name__=="__main__":
    main()
