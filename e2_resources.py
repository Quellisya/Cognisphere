"""E2: an owner-local directory beside the learning/evidence system.

Recommendation is read-only and deterministic. Link checks are explicit,
header-only connectivity observations (not content or learning verification).
Bookmarks and feedback live in separate tables: nothing in this module scores
a task, changes a plan, asks a model, or awards a resource.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import ipaddress
import json
import re
import socket
import ssl
from threading import BoundedSemaphore, RLock
from time import monotonic
from typing import Annotated, Literal
from urllib.parse import quote, urlsplit, urlunsplit

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

import c3_changes as c3
import e1_evidence
import e1_goals
import guide_api
import library_api as library
import notes
import surface_layout as surface


SAVED_TABLE = "e2_resources"
CHECK_TABLE = "e2_resource_checks"
SOURCE_LIMIT = 30
PREREQUISITE_LIMIT = 20
GAP_LIMIT = 20
URL_LIMIT = 2048
LOCK = RLock()
CHECKS = BoundedSemaphore(4)
DNS_SLOTS = BoundedSemaphore(4)
DNS_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="e2-public-dns")
WORKING = set()
LINK_TIMEOUT = 5.0
DNS_TIMEOUT = 2.0
PURPOSES = {"考试": "exam", "实践": "practice", "知识": "knowledge", "能力": "ability", "探索": "explore"}

ID = Annotated[str, Field(min_length=1, max_length=150)]
Revision = Annotated[int, Field(ge=0, le=2**53-2)]
Feedback = Literal["useful", "not-useful", "consulted"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ContextRequest(Strict):
    path: str = Field(min_length=1, max_length=4096)
    knowledgeId: ID
    expectedProfileInstanceId: ID | None = None


class Filters(Strict):
    language: Literal["zh", "en"] | None = None
    fee: Literal["free", "paid", "mixed"] | None = None
    difficulty: Literal["beginner", "intermediate", "advanced"] | None = None
    prerequisite: Literal["met", "gap", "unknown", "none"] | None = None


class Recommend(ContextRequest):
    goalId: ID | None = None
    filters: Filters = Field(default_factory=Filters)


class Resource(ContextRequest):
    resourceId: ID


class ResourceCAS(Resource):
    expectedRevision: Revision


class PrivateLink(Strict):
    title: str = Field(min_length=1, max_length=160)
    url: str = Field(min_length=1, max_length=URL_LIMIT)


class Save(ContextRequest):
    resourceId: ID | None = None
    privateLink: PrivateLink | None = None
    expectedRevision: Revision


class FeedbackRequest(ResourceCAS):
    feedback: Feedback | None


def _at():
    return datetime.now(timezone.utc).isoformat()


def _sha(value):
    return sha256(value.encode("utf8")).hexdigest()


def _require(condition, status, detail):
    if not condition:
        raise HTTPException(status, detail)


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _blank_check():
    return dict(status="unchecked", checkedAt=None, httpStatus=None, reason=None)


def _link_stamp(file):
    try:
        stat = file.stat()
        return stat.st_mtime_ns, stat.st_size, stat.st_ino
    except FileNotFoundError:
        return None


# HTTPS uses the URL hostname for certificate validation and SNI, but the actual
# socket dials a vetted numeric address. No environment proxy or implicit redirect
# can substitute a target, and credentials are never carried by this checker.
_SPECIAL_DNS = {"localhost", "local", "internal", "invalid", "test", "example",
                "lan", "home", "intranet", "onion", "alt"}
_LABEL = re.compile(r"^[a-zd](?:[a-zd-]{0,61}[a-zd])?$", re.ASCII)
_BAD_ESCAPE = re.compile(r"%(?![0-9a-fA-F]{2})|%(?:0[0-9a-f]|1[0-9a-f]|7f|5c)", re.I)
_STATUS_LINE = re.compile(rb"HTTP/1\.[01] ([1-5]\d\d)(?:[ \t][^\r\n]*)?\r\n")
_NATIVE_V6 = ipaddress.ip_network("2000::/3")


def _url(value):
    """Return a canonical local bookmark; URL reachability is a separate check."""
    if not value or len(value) > URL_LIMIT or chr(92) in value or any(ord(c) <= 32 or ord(c) == 127 for c in value):
        raise ValueError("unsafe-url")
    parts = urlsplit(value)
    if (parts.scheme not in ("http", "https") or not parts.hostname or
            parts.username is not None or parts.password is not None or "%" in parts.netloc):
        raise ValueError("unsafe-url")
    raw_host = parts.hostname
    try:
        address = ipaddress.ip_address(raw_host)
    except ValueError:
        host = raw_host.rstrip(".").encode("idna").decode("ascii").lower()
        names = host.split(".")
        if (len(host) > 253 or len(names) < 2 or
                not all(_LABEL.fullmatch(label) for label in names) or
                not any("a" <= c <= "z" for c in names[-1])):
            raise ValueError("unsafe-url")
    else:
        host = address.compressed
    port = parts.port or {"http": 80, "https": 443}[parts.scheme]
    if parts.port is not None and parts.port != port:
        raise ValueError("unsafe-url")
    if _BAD_ESCAPE.search(parts.path) or parts.path.startswith("//"):
        raise ValueError("unsafe-url")
    authority = f"[{host}]" if ":" in host else host
    if port != {"http": 80, "https": 443}[parts.scheme]:
        authority += f":{port}"
    path = quote(parts.path or "/", safe="/!$&'()*+,;=:@-._~%")
    query = quote(parts.query, safe="/?!$&'()*+,;=:@-._~%")
    fragment = quote(parts.fragment, safe="/?!$&'()*+,;=:@-._~%")
    return urlunsplit((parts.scheme, authority, path, query, fragment)), host, port


def _public_address(addr):
    if not (addr.is_global and not (addr.is_loopback or addr.is_private or addr.is_link_local
                                    or addr.is_multicast or addr.is_reserved or addr.is_unspecified)):
        return False
    if addr.version == 6:
        # Refuse translation/tunnel and non-native-range IPv6, including
        # IPv4-mapped (even mapped globally routable IPv4).
        return (addr in _NATIVE_V6 and not addr.ipv4_mapped and not addr.sixtofour
                and not addr.teredo and addr.scope_id is None)
    return True


def _addresses(host, port):
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        labels = host.split(".")
        if labels[-1] in _SPECIAL_DNS or host.endswith(".home.arpa"):
            raise ValueError("unsafe-destination")
        if not DNS_SLOTS.acquire(blocking=False):
            raise TimeoutError
        try:
            # Terminal dot prevents resolver search suffixes.
            job = DNS_POOL.submit(socket.getaddrinfo, host + ".", port, 0, socket.SOCK_STREAM, socket.IPPROTO_TCP)
        except BaseException:
            DNS_SLOTS.release()
            raise
        job.add_done_callback(lambda _job: DNS_SLOTS.release())
        try:
            rows = job.result(timeout=DNS_TIMEOUT)
        except FutureTimeout:
            job.cancel()
            raise TimeoutError from None
        result = list(dict.fromkeys(ipaddress.ip_address(row[4][0]) for row in rows))
    else:
        result = [addr]
    # Mixed public/private DNS is ambiguous and fails closed, rather than
    # ignoring an unsafe answer and relying on library DNS later.
    if not result or any(not _public_address(addr) for addr in result):
        raise ValueError("unsafe-destination")
    return result[:8]


def _remaining(deadline):
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError
    return remaining


def _head(host, port, use_tls, path, address, deadline):
    # socket.connect with AF_INET/AF_INET6 and a numeric address avoids a second
    # DNS lookup. Cert validation remains bound to the original hostname.
    family = socket.AF_INET6 if address.version == 6 else socket.AF_INET
    endpoint = (address.compressed, port, 0, 0) if address.version == 6 else (address.compressed, port)
    sock = socket.socket(family, socket.SOCK_STREAM, socket.IPPROTO_TCP)
    try:
        sock.settimeout(min(_remaining(deadline), 2.0))
        sock.connect(endpoint)
        if ipaddress.ip_address(sock.getpeername()[0]) != address:
            raise ValueError("unsafe-destination")
        if use_tls:
            sock.settimeout(_remaining(deadline))
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=host)
        sock.settimeout(_remaining(deadline))
        # URL fragments and validated-out queries are never transmitted. No
        # Cookie, Authorization, Referer, arbitrary headers, or request body.
        authority = f"[{host}]" if ":" in host else host
        sock.sendall((f"HEAD {path} HTTP/1.1\r\nHost: {authority}\r\n"
                      "User-Agent: Cognisphere-Link-Check/1\r\nConnection: close\r\n\r\n").encode("ascii"))
        # Minimal bounded reader: a hostile slow peer cannot extend the
        # absolute deadline with dribbled data; do not read headers or body.
        raw = bytearray()
        while b"\r\n" not in raw and len(raw) < 4096:
            sock.settimeout(_remaining(deadline))
            chunk = sock.recv(1)
            if not chunk:
                break
            raw.extend(chunk)
        line, sep, _rest = raw.partition(b"\r\n")
        match = _STATUS_LINE.fullmatch(line + sep)
        if not match:
            raise OSError("invalid status")
        return int(match.group(1))
    finally:
        sock.close()


def check_public_link(value):
    """Only an explicit HEAD receipt; never interpret headers, body or redirects."""
    deadline = monotonic() + LINK_TIMEOUT
    try:
        normalized, host, port = _url(value)
        parts = urlsplit(normalized)
        if parts.query or port != {"http": 80, "https": 443}[parts.scheme]:
            return "unverified", None, "unsafe-url"
        addresses = _addresses(host, port)
        # No repeat HTTP request (a failed or ambiguous send must not retry).
        status = _head(host, port, parts.scheme == "https", parts.path, addresses[0], deadline)
    except (ValueError, UnicodeError):
        return "unverified", None, "unsafe-destination"
    except ssl.SSLError:
        return "unverified", None, "tls"
    except TimeoutError:
        return "unverified", None, "timeout"
    except OSError:
        return "unverified", None, "network"
    if 200 <= status < 300:
        return "reachable", status, None
    if status in (404, 410):
        return "invalid", status, "not-found"
    if status in (401, 403, 407, 451):
        return "unverified", status, "permission"
    if 300 <= status < 400:
        return "unverified", status, "redirect"
    if status in (405, 501):
        return "unverified", status, "head-unsupported"
    return "unverified", status, "http"


def _schema(db):
    db.execute(text(f"""CREATE TABLE IF NOT EXISTS {SAVED_TABLE} (
        knowledge_id TEXT NOT NULL, resource_id TEXT NOT NULL, revision INTEGER NOT NULL,
        entry TEXT NOT NULL, PRIMARY KEY(knowledge_id,resource_id))"""))
    db.execute(text(f"""CREATE TABLE IF NOT EXISTS {CHECK_TABLE} (
        knowledge_id TEXT NOT NULL, resource_id TEXT NOT NULL, url_digest TEXT NOT NULL,
        receipt TEXT NOT NULL, PRIMARY KEY(knowledge_id,resource_id))"""))


def _rows_for(db, table, knowledge_id):
    if not surface.has(db, table):
        return {}
    field = "entry" if table == SAVED_TABLE else "receipt"
    return {uid: json.loads(raw) for uid, raw in db.execute(
        text(f"SELECT resource_id,{field} FROM {table} WHERE knowledge_id=:knowledge"),
        {"knowledge": knowledge_id})}


def _row(db, knowledge_id, resource_id):
    if not surface.has(db, SAVED_TABLE):
        return None
    raw = db.scalar(text(f"SELECT entry FROM {SAVED_TABLE} WHERE knowledge_id=:knowledge AND resource_id=:id"),
                    {"knowledge": knowledge_id, "id": resource_id})
    return json.loads(raw) if raw is not None else None


def _catalog_projection(item):
    source = dict(id=item["resourceId"], kind="catalog", provider=item["publisher"], site=item["site"],
                  title=item["title"], chapter=item["chapter"], url=item["url"], language=item["language"],
                  fee=item["fee"], difficulty=item["difficulty"])
    if "prerequisiteText" in item:
        source["prerequisite"] = dict(label=item["prerequisiteText"],
                                      state={"ready": "met"}.get(item.get("prerequisiteState"), item.get("prerequisiteState", "unknown")))
    if "recommendationReason" in item:
        source["reason"] = item["recommendationReason"]
    return source


def _catalog_by_id():
    from e2_resource_catalog import CATALOG_BY_ID
    return CATALOG_BY_ID


def _match(**kwargs):
    from e2_resource_match import recommend
    return recommend(**kwargs)


def _source(card_id, row):
    if row and row["kind"] == "private-link":
        return dict(id=card_id, kind="private-link", provider="私人链接", title=row["title"], url=row["url"])
    catalog = _catalog_by_id().get(card_id)
    return _catalog_projection(catalog) if catalog is not None else None


def _card(source, row=None, checks=None):
    checked = (checks or {}).get(source["id"], {})
    if source.get("url") is None or checked.get("urlDigest") != _sha(source["url"]):
        checked = _blank_check()
    else:
        checked = {key: checked.get(key) for key in ("status", "checkedAt", "httpStatus", "reason")}
    return dict(source, linkCheck=checked, saved=bool(row and row["saved"]),
                revision=row["revision"] if row else 0, feedback=row["feedback"] if row else None)


def _legacy_private(db, note_id):
    if not surface.has(db, "resources"):
        return []
    # Legacy compatibility without SELECT body/original. Strip path and any
    # possibly private URL parameters from the display label; the existing
    # user-triggered note UI still owns access to the original file/label.
    rows = db.execute(text("""SELECT source,digest FROM resources WHERE node=:node
                              ORDER BY rowid DESC LIMIT :limit"""), {"node": note_id, "limit": SOURCE_LIMIT})
    out = []
    for source, digest in rows:
        text_source = str(source)
        if text_source.startswith(("http://", "https://")):
            try:
                title = urlsplit(text_source).hostname or "已保存旧版外链"
            except ValueError:
                title = "已保存旧版外链"
        else:
            title = text_source.replace("\\", "/").rsplit("/",1)[-1].strip() or "已保存旧版资料"
        rid = "e2-legacy-" + _sha(_json([note_id, text_source, digest]))
        out.append(dict(id=rid, kind="private-file", provider="私人资料 · 原有附件",
                        title=title[:160], url=None, linkCheck=_blank_check(), saved=True, revision=0, feedback=None))
    return out


def _target(world, scope, knowledge_id):
    plot = e1_goals._knowledge(world, knowledge_id)
    _require(plot is not None, 404, "当前知识不存在或不是可用学习节点")
    note_id = surface.resolve(plot["sourceNoteId"], world["aliases"])
    _require(c3.readable_relation_note(scope, note_id) and c3.active_relation_note(scope, note_id),
             403, "当前知识资料读取权限不足")
    return plot, note_id


def _bound_task(db, world, task_id, knowledge_id):
    task = e1_goals._task(db, task_id) if isinstance(task_id, str) and task_id else None
    return bool(task and e1_goals._matches(world, task, knowledge_id))


def _goal_projection(db, world, plot, note_id, goal_id):
    if goal_id is None:
        return "", [], []
    goal = e1_goals._record(db, goal_id, world)
    _require(goal is not None, 404, "当前工作区没有这个学习目标")
    kid = plot["knowledgeId"]
    def condition_related(rule):
        return (rule.get("knowledgeId") == kid or (not rule.get("knowledgeId") and
                _bound_task(db, world, rule.get("taskId"), kid)))
    def stage_related(stage):
        node = stage.get("nodeId")
        return (stage.get("knowledgeId") == kid or node in (kid, note_id)
                or _bound_task(db, world, stage.get("taskId"), kid))
    related = [rule for rule in goal.get("conditions", []) if condition_related(rule)]
    _require(related or any(stage_related(stage) for stage in goal.get("stageRecords", [])),
             422, "所选学习目标未关联此知识，请选择对应目标")
    # Keep only selected knowledge's independent conditions; no other-scope
    # proof, scores, personal outcome paragraphs, or note text reaches matcher.
    related = [rule for rule in related if rule.get("kind") in ("independent-criterion", "personal-artifact")]
    trimmed_ids = {rule["id"] for rule in related}
    retained = [ev for ev in goal.get("evidence", []) if ev.get("conditionId") in trimmed_ids and ev.get("kind")=="cognitive-task"]
    statuses = {item["id"]: item for item in e1_evidence.assess(
        db, world, dict(conditions=related, evidence=retained))["conditions"]} if related else {}
    gaps = []
    for rule in related:
        row = statuses[rule["id"]]
        if row["status"] == "met":
            continue
        result = dict(conditionId=rule["id"], label=rule["label"][:160], knowledgeId=kid, status=row["status"])
        selected = next((item for item in row.get("observations", []) if not item.get("qualified")
                         and _bound_task(db, world, item.get("taskId"), kid)), None)
        if selected:
            result.update(taskId=selected["taskId"], criterionIndex=selected["criterionIndex"])
        elif _bound_task(db, world, rule.get("taskId"), kid):
            result["taskId"] = rule["taskId"]
            if type(rule.get("criterionIndex")) is int:
                result["criterionIndex"] = rule["criterionIndex"]
        gaps.append(result)
    purposes = list(dict.fromkeys(PURPOSES[p] for p in goal.get("types", []) if p in PURPOSES))
    return goal["scope"][:160], purposes, gaps[:GAP_LIMIT]


def _prerequisites(db, world, scope, selected):
    # In C3 kind 依赖 is directed from dependent node to prerequisite target.
    # Legacy/unmanaged, unproved, stale, and hidden relations are not facts.
    edges = [edge for edge in surface.visible_navigation_edges(world, scope)
             if edge["node"] == selected and edge["kind"] == "依赖" and c3.managed(db, edge["id"])]
    if not edges:
        return []
    target_ids = list(dict.fromkeys(edge["target"] for edge in edges))[:PREREQUISITE_LIMIT]
    evidence = surface.independent_tasks(db, world)
    lookup = e1_evidence._Evidence(db, world)
    tasks_by_target = defaultdict(list)
    for task_id, (task, state) in lookup._task_records().items():
        body = task.get("body_id")
        if isinstance(body, str) and body:
            tasks_by_target[surface.resolve(body, world["aliases"])].append((task_id, task, state))
    out = []
    for target_id in target_ids:
        # A note may have an active secondary reference while its canonical
        # prerequisite building is archived. Such a node is not an action target.
        plot = e1_goals._knowledge(world, target_id)
        if not plot:
            continue
        note_id = surface.resolve(plot["sourceNoteId"], world["aliases"])
        if not c3.readable_relation_note(scope, note_id) or not c3.active_relation_note(scope, note_id):
            continue
        verified = bool(evidence.get(target_id) or evidence.get(note_id))
        row = dict(knowledgeId=target_id, noteId=note_id, title=plot["name"][:160],
                   state="met" if verified else "gap",
                   actions={"continue": True, "definition": True, "resources": True, "verify": True})
        if not verified:
            for task_id, task, state in (*tasks_by_target[target_id], *tasks_by_target[note_id]):
                if not lookup.task_body_active(task):
                    continue
                index = next((i for i in range(len(task.get("criteria", [])))
                              if (part := e1_evidence._qualify(task_id, task, state, i)) and part[2] != "met"), None)
                if index is not None:
                    row.update(taskId=task_id, criterionIndex=index)
                    break
        out.append(row)
    return out


def _recommend(db, world, scope, plot, note_id, payload):
    goal_title, purposes, gaps = _goal_projection(db, world, plot, note_id, payload.goalId)
    dependencies = _prerequisites(db, world, scope, plot["knowledgeId"])
    filters = payload.filters.model_dump(exclude_none=True)
    if filters.get("prerequisite") == "met":
        filters["prerequisite"] = "ready"
    rows = _rows_for(db, SAVED_TABLE, plot["knowledgeId"])
    checks = _rows_for(db, CHECK_TABLE, plot["knowledgeId"])
    by_match = {}
    for item in _match(knowledge_title=plot["name"][:160], goal_title=goal_title, goal_purpose=",".join(purposes),
                       gap_labels=[row["label"] for row in gaps],
                       prerequisites=[dict(knowledgeId=row["knowledgeId"], title=row["title"],
                                           status="verified" if row["state"] == "met" else "pending")
                                      for row in dependencies], **filters):
        by_match[item["resourceId"]] = _catalog_projection(item)
    items = [_card(source, rows.get(rid), checks) for rid, source in by_match.items()]
    saved = []
    for rid, row in rows.items():
        if row["saved"] and (source := by_match.get(rid) or _source(rid, row)):
            saved.append(_card(source, row, checks))
    saved.sort(key=lambda item: (item["kind"], item["title"], item["id"]))
    return dict(context=dict(knowledgeId=plot["knowledgeId"], noteId=note_id, goalId=payload.goalId,
                             title=plot["name"][:160], purposes=purposes, gaps=gaps,
                             prerequisites=dependencies), items=items, saved=saved+_legacy_private(db, note_id))


def router(home, active_workspace, database, authorize):
    api = APIRouter(prefix="/api/v2/learning/resources", route_class=guide_api.RedactedRoute)
    guard = [Depends(authorize)]

    @contextmanager
    def access(payload, write=False):
        # Follow established lock order. Never hold locks across network I/O.
        with notes.lock, library.LOCK, c3.LOCK, LOCK:
            root = active_workspace(payload.path)
            try:
                local = root.resolve()
                _require(all((root / ext).resolve() == local / ext for ext in
                             ("knowledge", "database/cognisphere.db", "universe.json")) and
                         (root / "database/cognisphere.db").is_file(), 409, "工作区资料路径无效")
                manifest = json.loads((root / "universe.json").read_text("utf8"))
                current_stamp = _link_stamp(home / "current.json")
            except (ValueError, OSError, TypeError, KeyError):
                raise HTTPException(409, "当前工作区资料配置无效") from None
            profile = manifest.get("profileInstanceId")
            if "expectedProfileInstanceId" in payload.model_fields_set:
                _require(profile == payload.expectedProfileInstanceId, 409, "工作区实例已变化，请重新打开")
            with database(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE" if write else "BEGIN")
                world = surface.load_context(db, root)
                _require(world["workspaceId"] == manifest.get("id"), 409, "工作区身份已变化")
                scope = surface.navigation_relation_scope(world, home)
                plot, note_id = _target(world, scope, payload.knowledgeId)
                payload_stamp = (payload.path, manifest["id"], profile, current_stamp, world["revision"],
                                 scope["policy"]["revision"], note_id, scope["records"][note_id][1]["expected_version"])
                # Recheck workspace selection after DB scope resolution, before
                # yielding either data or permission for a mutation.
                active_workspace(payload.path)
                _require(_link_stamp(home / "current.json") == current_stamp, 409, "工作区已重新打开")
                envelope = dict(workspaceId=manifest["id"], profileInstanceId=profile, knowledgeId=payload.knowledgeId)
                yield db, world, scope, plot, note_id, envelope, payload_stamp
                active_workspace(payload.path)
                _require(_link_stamp(home / "current.json") == current_stamp, 409, "工作区已重新打开")

    @api.post("/recommend", dependencies=guard)
    def recommend(payload: Recommend):
        with access(payload) as (db, world, scope, plot, note_id, envelope, _stamp):
            return dict(envelope, **_recommend(db, world, scope, plot, note_id, payload))

    @api.post("/verify", dependencies=guard)
    def verify(payload: Resource):
        key = None
        with access(payload) as (db, _world, _scope, _plot, _note, _envelope, initial):
            row = _row(db, payload.knowledgeId, payload.resourceId)
            source = _source(payload.resourceId, row)
            _require(source is not None and (source["kind"] != "private-link" or row["saved"]),
                     404, "当前知识没有这个可核验外链")
            url = source["url"]
            snapshot = (initial, url, row["revision"] if source["kind"] == "private-link" else None)
        with LOCK:
            key = (payload.path, initial[1], initial[2], payload.knowledgeId, payload.resourceId)
            _require(key not in WORKING and CHECKS.acquire(blocking=False), 429, "已有链接检查正在运行，请稍后再试")
            WORKING.add(key)
        try:
            status, http_status, reason = check_public_link(url)
            actual = dict(status=status, checkedAt=_at(), httpStatus=http_status, reason=reason)
            with access(payload, write=True) as (db, _world, _scope, _plot, _note, envelope, current):
                row = _row(db, payload.knowledgeId, payload.resourceId)
                source = _source(payload.resourceId, row)
                _require(source is not None and (source["kind"] != "private-link" or row["saved"]) and
                         snapshot == (current, source["url"], row["revision"] if source["kind"] == "private-link" else None),
                         409, "链接检查期间资料或工作区已变化，请重新验证")
                _schema(db)
                url_digest = _sha(url)
                db.execute(text(f"""INSERT INTO {CHECK_TABLE}(knowledge_id,resource_id,url_digest,receipt)
                    VALUES (:knowledge,:id,:digest,:receipt)
                    ON CONFLICT(knowledge_id,resource_id) DO UPDATE SET url_digest=excluded.url_digest,receipt=excluded.receipt"""),
                           dict(knowledge=payload.knowledgeId, id=payload.resourceId, digest=url_digest,
                                receipt=_json(dict(actual,urlDigest=url_digest))))
                return dict(envelope, resourceId=payload.resourceId, linkCheck=actual)
        finally:
            with LOCK:
                WORKING.discard(key)
                CHECKS.release()

    def mutate(payload, action):
        with access(payload, write=True) as (db, _world, _scope, plot, _note, envelope, _stamp):
            rid = payload.resourceId
            new_link = payload.privateLink if isinstance(payload, Save) else None
            if isinstance(payload, Save):
                _require(bool(rid) != bool(new_link), 422, "请选择一项已有资源或添加一个私人链接")
            if new_link:
                title = new_link.title.strip()
                _require(bool(title) and not any(ord(c) < 32 or ord(c) == 127 for c in title), 422, "私人资料标题无效")
                try:
                    url, _host, _port = _url(new_link.url)
                except (ValueError, UnicodeError):
                    raise HTTPException(422, "私人资料需要无凭据的 HTTP(S) 链接") from None
                rid = "e2-private-" + _sha(_json([plot["knowledgeId"], url]))
                source = dict(id=rid, kind="private-link", provider="私人链接", title=title, url=url)
            row = _row(db, plot["knowledgeId"], rid)
            if not new_link:
                source = _source(rid, row)
            _require(source is not None, 404, "当前知识没有这个资源")
            previous = row["revision"] if row else 0
            if previous != payload.expectedRevision:
                raise HTTPException(409, dict(message="资源已变化，请重新打开", resourceId=rid,
                                              revision=previous, saved=bool(row and row["saved"])))
            if action == "remove":
                _require(bool(row and row["saved"]), 404, "资源未收藏")
            if action == "feedback" and source["kind"] == "private-link":
                _require(bool(row and row["saved"]), 404, "私人链接未收藏")
            after = dict(kind=source["kind"], saved=bool(row and row["saved"]),
                         feedback=row["feedback"] if row else None)
            if source["kind"] == "private-link":
                after.update(title=source["title"], url=source["url"])
            if action == "save":
                after["saved"] = True
            elif action == "remove":
                after["saved"] = False
            else:
                after["feedback"] = payload.feedback
            if row is None or any(row.get(k) != v for k, v in after.items()):
                _schema(db)
                after["revision"] = previous + 1
                db.execute(text(f"""INSERT INTO {SAVED_TABLE} (knowledge_id,resource_id,revision,entry)
                    VALUES (:knowledge,:id,:revision,:entry)
                    ON CONFLICT(knowledge_id,resource_id) DO UPDATE SET revision=excluded.revision,entry=excluded.entry"""),
                           dict(knowledge=plot["knowledgeId"], id=rid, revision=after["revision"], entry=_json(after)))
            else:
                after = row
            return dict(envelope, resource=_card(source, after, _rows_for(db,CHECK_TABLE,plot["knowledgeId"])))

    @api.post("/save", dependencies=guard)
    def save(payload: Save):
        return mutate(payload, "save")

    @api.post("/feedback", dependencies=guard)
    def feedback(payload: FeedbackRequest):
        return mutate(payload, "feedback")

    @api.post("/remove", dependencies=guard)
    def remove(payload: ResourceCAS):
        return mutate(payload, "remove")

    return api
