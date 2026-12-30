"""D2 deterministic local inspection. Read-only candidate computation.

No database or provider imports, no model calls, no source excerpts in results.
The index supplies a scoped immutable item and bounded global lookup methods.
"""
from __future__ import annotations

import re
from hashlib import sha256
from urllib.parse import parse_qsl

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
_LINK = re.compile(r"(?<!\\)\[([^\]\r\n]{1,160})\]\(([^)\r\n]{1,600})\)")
_FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_INLINE = re.compile(r"(`+)[^`\r\n]*?\1")
_MAX_REFS = 256


def extract_refs(body: str, workspace_id: str | None) -> list[dict]:
    """Exact authored local Markdown references; no remote links or code.

    Offsets are Unicode code points in the parsed Markdown body, matching C3
    evidence pointers. Duplicate links do not create duplicate candidate votes.
    """
    if not isinstance(body, str):
        return []
    result, seen = [], set()
    offset = 0
    fence = None
    for line in body.splitlines(keepends=True):
        match = _FENCE.match(line)
        if match:
            marker = match.group(1)
            if fence is None:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence) and not line[match.end():].strip():
                fence = None
            offset += len(line)
            continue
        if fence is not None or line.startswith(("    ", "\t")):
            offset += len(line)
            continue
        code = [m.span() for m in _INLINE.finditer(line)]
        for link in _LINK.finditer(line):
            if any(a <= link.start() < b for a, b in code):
                continue
            target, uid = link.group(2), None
            if target.startswith("note:"):
                uid = target[5:]
            elif target.startswith(("/?", "?")) and "#" not in target and workspace_id:
                try:
                    pairs = parse_qsl(target.split("?", 1)[1], keep_blank_values=True,
                                      strict_parsing=True, max_num_fields=16)
                except ValueError:
                    continue
                notes = [v for k, v in pairs if k == "note"]
                workspaces = [v for k, v in pairs if k == "workspace"]
                if len(notes) == len(workspaces) == 1 and workspaces[0] == workspace_id:
                    uid = notes[0]
            if not uid or not _ID.fullmatch(uid) or uid in seen:
                continue
            seen.add(uid)
            result.append(dict(targetNoteId=uid, offset=offset + link.start(),
                               length=link.end() - link.start()))
            if len(result) >= _MAX_REFS:
                return result
        offset += len(line)
    return result


def _readable(item):
    return bool(item and item.get("allowed") and not item.get("archived")
                and item.get("noteId") and item.get("version"))


def _normalize(value):
    return " ".join(str(value or "").split()).casefold()


def _pointer(item, offset, length):
    if (_readable(item) and type(offset) is int and type(length) is int
            and 0 <= offset <= 1048576 and 1 <= length <= 1000):
        return dict(noteId=item["noteId"], sourceVersion=item["version"],
                    offset=offset, length=length)
    return None


def _finding(kind, items, claim, conditions, reason, *, evidence=(),
             relation_id=None, independence=None, details=None, endpoints=None):
    readable = [item for item in items if _readable(item)]
    versions = {item["noteId"]: item["version"] for item in readable}
    if not versions:
        return None
    ids = sorted(set(endpoints if endpoints is not None else (item["id"] for item in readable)))
    # The only serialized evidence is a stable source pointer. Claim/condition
    # describe the specific existing assertion, not an extracted note body.
    pointers = []
    for p in evidence:
        if p and p.get("sourceVersion") == versions.get(p.get("noteId")) and p not in pointers:
            pointers.append(p)
    value = dict(kind=kind, endpointIds=ids, claim=claim, conditions=conditions,
                 reason=reason, evidence=pointers, sourceVersions=versions)
    if relation_id:
        value["relationId"] = relation_id
    if independence is not None:
        value["independence"] = independence
    if details is not None:
        value["details"] = details
    return value


def _proof_findings(item, other, relation, lookup, state):
    """Use C3's exact proof evaluator; do not synthesize original evidence.

    Distinguish current independent proof of each claim+condition from a
    duplicate/derivative/withdrawn/invalid source. Legacy records are reported
    separately and never given a newly invented proof.
    """
    if not _readable(other):
        return []
    if relation.get("status") == "legacy":
        return [_finding("evidence-review", [item, other], "旧关系的原始依据",
                         "历史关系尚未纳入独立证据核验",
                         "保留原关系；请核对原始资料及适用条件，巡检不会给旧关系补造证据。",
                         relation_id=relation["id"], independence="unknown",
                         details={"state": "legacy"})]
    if not state:
        if relation.get("status") == "pending":
            return [_finding("evidence-review", [item, other], "关系依据待核",
                             "尚无可核验的独立证据记录",
                             "原关系当前待证；巡检不自动确立或删除正式关系。",
                             relation_id=relation["id"], independence="unknown",
                             details={"state": "pending"})]
        return []
    results = []
    claims = state.get("claimStates") or []
    if not claims and state.get("status") == "pending":
        claims = [dict(claim="关系依据待核", conditions="未记录结论及适用条件",
                       supported=False, required=True, conflict=False)]
    for claim in claims:
        independent_missing = bool(claim.get("required") and not claim.get("supported"))
        if not independent_missing and not claim.get("conflict"):
            continue
        grouped = [p for p in state.get("evidence", [])
                   if _normalize(p.get("claim")) == _normalize(claim.get("claim"))
                   and _normalize(p.get("conditions")) == _normalize(claim.get("conditions"))]
        proof_items, pointers, evidence_states = [item, other], [], []
        hidden = omitted = 0
        source_ids = {item["noteId"],other["noteId"]}
        for proof in grouped:
            source = lookup.by_note(proof.get("noteId")) if proof.get("noteId") else None
            if not _readable(source):
                hidden += 1
                # Do not expose revoked source IDs, claims, or excerpts.
                continue
            if source["noteId"] not in source_ids and len(source_ids)>=64:
                omitted += 1
                continue
            if len(evidence_states)>=64:
                omitted += 1
                continue
            source_ids.add(source["noteId"])
            proof_items.append(source)
            valid = bool(proof.get("valid"))
            independent = valid and bool(proof.get("independent"))
            pointer = _pointer(source, proof.get("offset"), proof.get("length"))
            if valid and source["version"] == proof.get("currentVersion") and pointer:
                pointers.append(pointer)
            evidence_states.append(dict(
                proofId=proof.get("id"), noteId=source["noteId"],
                sourceVersion=proof.get("sourceVersion"),
                currentVersion=source["version"],
                offset=proof.get("sourceOffset", proof.get("offset")),
                length=proof.get("length"), method=proof.get("method"),
                originIds=list(proof.get("originIds") or []),
                valid=valid, independent=independent,
                withdrawn=bool(proof.get("withdrawn")), stance=proof.get("stance")))
        count = sum(p["independent"] and p["stance"] == "support" for p in evidence_states)
        allowed_proofs = {p["proofId"] for p in evidence_states}
        for p in evidence_states:
            p["originIds"] = [uid for uid in p["originIds"] if uid in allowed_proofs]
        text, conditions = claim.get("claim") or "结论待证", claim.get("conditions") or "未注明适用条件"
        # A revoked/missing source cannot resurface past text via candidate
        # summaries. Keep an opaque grouping key, current formal edge and state.
        if hidden and not evidence_states:
            key = sha256((text+"\0"+conditions).encode()).hexdigest()[:24]
            text, conditions = "有一项历史结论需要复核", "依据当前不可读或缺失 · "+key
        results.append(_finding(
            "evidence-review", proof_items, text, conditions,
            "当前依据存在冲突，请复核具体结论。" if claim.get("conflict") else
            "当前适用条件缺少有效独立支持；转引、相同出处或已撤回原文不补票。保留原关系 ID，待用户复核。",
            evidence=pointers, relation_id=relation["id"],
            independence="conflict" if claim.get("conflict") else "missing",
            endpoints=[item["id"], other["id"]],
            details=dict(state=state.get("status"), claimSupported=bool(claim.get("supported")),
                         required=bool(claim.get("required")), independentSupport=count,
                         sourceStates=evidence_states, unavailableSources=hidden, omittedSources=omitted,
                         proofRevision=relation.get("proofRevision"))))
    return results


def _scan_item(item: dict, lookup) -> dict:
    """Evaluate one immutable item against bounded global index lookups."""
    if not isinstance(item, dict) or not item.get("id"):
        return dict(status="failed", reason="索引项身份无效", findings=[])
    if item.get("kind") == "invalid" or item.get("error"):
        return dict(status="failed", reason="原文或索引项无效", findings=[])
    if not _readable(item):
        return dict(status="skipped", reason="已归档、不可读或缺少原文版本", findings=[])
    findings = []
    def add(value):
        if value:
            findings.append(value)

    relations, states = [], {}
    for record in item.get("formalRelations", []):
        if record.get("kind") == "投影" or not record.get("id"):
            continue
        relation = dict(record)
        if relation.get("managed") or relation.get("status") == "managed":
            state = lookup.proof(relation["id"])
            states[relation["id"]] = state
            relation["status"] = "confirmed" if state and state.get("status") == "confirmed" else "pending"
        relations.append(relation)
    effective = [r for r in relations if r.get("status") == "confirmed"]
    if not relations or not effective and not any(r.get("status") == "legacy" for r in relations):
        add(_finding("orphan", [item], "未连接正式关系", "当前有效关系索引",
                     "尚无已确认的正式知识关系；原文引用或投影不等于正式关系，请按需要整理。"))

    title = item.get("titleNorm")
    if title:
        group = lookup.by_title(title, limit=50)
        peers = sorted((p for p in group.get("items", []) if _readable(p)), key=lambda x: x["id"])
        # Emit a single grouped ambiguity at the stable bucket representative.
        # Index reverse buckets schedule that representative after an edit.
        if len(peers) > 1 and item["id"] == peers[0]["id"]:
            add(_finding("same-name", peers, "同名知识需要辨别", "规范化同名索引",
                         "不同原文身份具有相同名称；请比较内容后决定是否属于同一概念，巡检不会合并。",
                         details=dict(visibleCount=len(peers), total=group.get("total", len(peers)))))

    relation_pairs = {frozenset((r.get("node"), r.get("target"))) for r in effective}
    for ref in item.get("refs", [])[:_MAX_REFS]:
        target_id = ref.get("targetNoteId")
        if not target_id or target_id == item["noteId"]:
            continue
        pointer = _pointer(item, ref.get("offset"), ref.get("length"))
        if not pointer:
            continue
        target = lookup.by_note(target_id)
        if not _readable(target):
            add(_finding("missing-reference", [item], "原文引用目标需要复核", target_id,
                         "明示原文链接的目标当前不可读取、已归档或不存在；不会自动改写链接。",
                         evidence=[pointer], details={"targetAvailable": False}))
            continue
        if target["id"] == item["id"]:
            continue
        domains_a, domains_b = set(item.get("galaxyIds", [])), set(target.get("galaxyIds", []))
        if not domains_a or not domains_b or domains_a & domains_b:
            continue
        if frozenset((item["noteId"], target["noteId"])) in relation_pairs:
            continue
        add(_finding("cross-domain-reference", [item, target], "已有跨域原文引用",
                     "原文中明示的同工作区稳定笔记链接："+item["noteId"]+"→"+target["noteId"],
                     "源原文明确引用另一星系中的笔记；这是待复核的跨域线索，不等于已证实语义关系。",
                     evidence=[pointer], independence="unknown",
                     details=dict(sourceNoteId=item["noteId"], targetNoteId=target["noteId"],
                                  direction="authored-reference")))

    for relation in relations:
        # One actual relation evaluated by its recorded source endpoint;
        # reverse dependency closure schedules that endpoint when evidence edits.
        if relation.get("node") != item["noteId"] or not relation.get("id"):
            continue
        target = lookup.by_note(relation.get("target"))
        if relation.get("kind") == "依赖":
            if not _readable(target) or relation.get("status") != "confirmed":
                entries = [item] + ([target] if _readable(target) else [])
                add(_finding("prerequisite-gap", entries, "已声明前置关系需要复核",
                             "现有正式依赖的目标或依据不足",
                             "原依赖目标当前不可读取或关系尚待证；不推断用户掌握程度，不自动新建先修关系。",
                             relation_id=relation["id"], details={"relationStatus": relation.get("status")}))
        for finding in _proof_findings(item, target, relation, lookup, states.get(relation["id"])):
            add(finding)

    return dict(status="scanned", findings=findings)

def scan_item(item: dict, lookup) -> dict:
    """Catch a single malformed item without stopping the fixed workset."""
    try:
        return _scan_item(item, lookup)
    except Exception:
        # Never place raw exception arguments, paths or source text in a receipt.
        return dict(status="failed", reason="此项本地索引或证据读取失败", findings=[])
