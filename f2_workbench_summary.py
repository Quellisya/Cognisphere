"""Single-flight, local-owner candidate. No persistent snapshot or GET writes."""
from dataclasses import replace
from contextlib import contextmanager
from datetime import datetime, time, timedelta
import json
import logging
import os
import sqlite3
from time import perf_counter, monotonic
from secrets import token_hex
from uuid import UUID
from threading import RLock, Thread, Event, BoundedSemaphore

from fastapi import APIRouter, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse

import library_api as library
import notes
from f2_compact_notes import capture, read_bounded, tiny_facts, ColdBudget, EarlyColdInvalidated, cold_before_body
from f2_summary_fence import CaptureFence, Invalidated, identity, native_watch
from f2_workbench_projection import encoded, project
import f2_domain_slices as slices
import f2_shadow_catalogue as shadow


def zone():
    local = datetime.now().astimezone()
    return local.tzname(), local.utcoffset()


def bounded_aliases(raw):
    """Prove a small, well-formed noncyclic redirect map, never resolve guesses."""
    def distinct(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ColdBudget()
            result[k] = v
        return result
    try:
        aliases = json.loads(raw or "{}", object_pairs_hook=distinct)
    except (ValueError, RecursionError):
        raise ColdBudget() from None
    if (not isinstance(aliases, dict) or len(aliases) > 256
            or any(not isinstance(v, str) or not (0 < len(v) <= 160)
                   or not (0 < len(k) <= 160) for k, v in aliases.items())):
        raise ColdBudget()
    canonical = {}
    for k in aliases:
        node, seen = k, set()
        while node in aliases:
            if node in seen or len(seen) >= 128:
                raise ColdBudget()
            seen.add(node)
            node = aliases[node]
        canonical[k] = node
    return canonical


def prove_known_scope(db, uid, group, has, deadline):
    """Only bounded current DB facts, never a D2 cache or implicit redirect.

    Prefer exact indexed primary lookup. Unplaced/secondary notes need complete
    bounded metadata proof to rule out exclusively archived membership.
    """
    if has("note_operations") and db.execute(
            "SELECT 1 FROM note_operations WHERE done=0 LIMIT 1").fetchone():
        raise ColdBudget()
    marks = ",".join("?" for _ in group)
    source = tuple(sorted(group))
    layout = has("surface_knowledge_layout")
    owners = db.execute(
        f"SELECT knowledge_id,source_note_id,planet_id,"
        f"CASE WHEN length(CAST(record AS BLOB))<=65536 THEN record END "
        f"FROM surface_knowledge_layout WHERE source_note_id IN ({marks}) LIMIT 2",
        source).fetchall() if layout else []
    if len(owners)>1:raise HTTPException(409)
    memberships=set()
    primary=None
    def checked_row(row):
        knowledge, note_id, planet, raw = row
        if (not isinstance(raw,str) or not all(isinstance(x,str) and 0<len(x)<=160
                                               for x in (knowledge,note_id,planet))):
            raise ColdBudget()
        entry=json.loads(raw)
        if not isinstance(entry,dict):raise ColdBudget()
        refs=entry.get("noteRefs")
        if (entry.get("id"),entry.get("knowledgeId"),entry.get("sourceNoteId"),entry.get("planetId")) != ("plot:"+knowledge,knowledge,note_id,planet):
            raise Invalidated("inconsistent formal location")
        if (not isinstance(refs,list) or len(refs)>33
                or not all(isinstance(x,str) and 0<len(x)<=160 for x in refs)
                or note_id not in refs):
            raise ColdBudget()
        return set(refs)
    if owners:
        row=owners[0]
        if row[1]!=uid:raise ColdBudget()  # Rewritten primary needs explicit full reader.
        checked_row(row)
        primary="plot:"+row[0]
        memberships.add(row[2])
    else:
        # No reference JSON index exists. Bounded complete census only; if
        # unknown, do not assume this is an unplaced/active note.
        if layout:
            remaining=2*1024*1024
            for i,row in enumerate(db.execute(
                    "SELECT knowledge_id,source_note_id,planet_id,"
                    "CASE WHEN length(CAST(record AS BLOB))<=65536 THEN record END "
                    "FROM surface_knowledge_layout LIMIT 513")):
                if i>=512 or monotonic()>=deadline or not isinstance(row[3],str):raise ColdBudget()
                remaining-=len(row[3].encode("utf8"))
                if remaining<0:raise ColdBudget()
                if checked_row(row)&group:
                    memberships.add(row[2])
        if has("knowledge_links"):
            for i,(target,) in enumerate(db.execute(
                    f"SELECT target FROM knowledge_links WHERE kind=? AND node IN ({marks}) LIMIT 513",
                    ("投影",*source))):
                if i>=512 or monotonic()>=deadline:raise ColdBudget()
                if not isinstance(target,str) or not 0<len(target)<=160:raise ColdBudget()
                memberships.add(target)
    bodies={}
    if has("sky"):
        row=db.execute("SELECT CASE WHEN length(CAST(data AS BLOB))<=1048576 THEN data END FROM sky WHERE id=1").fetchone()
        if row:
            if row[0] is None:raise ColdBudget()
            records=json.loads(row[0])
            if (not isinstance(records,list) or any(not isinstance(b,dict)
                  or not isinstance(b.get("id"),str) or not b["id"]
                  or ("parent" in b and b["parent"] is not None and not isinstance(b["parent"],str))
                  for b in records)):
                raise ColdBudget()
            bodies={b["id"]:b for b in records}
            if len(records)!=len(bodies):raise ColdBudget()
    if group & bodies.keys():raise HTTPException(409)
    def active(node):
        seen=set()
        while node:
            if node not in bodies or node in seen:raise ColdBudget()
            if len(seen)>=256 or monotonic()>=deadline:raise ColdBudget()
            if bodies[node].get("archived"):return False
            seen.add(node)
            node=bodies[node].get("parent")
        return True
    if primary and not library.surface_layout.is_planet(bodies.get(next(iter(memberships))),bodies):
        raise HTTPException(404)
    # Do not short-circuit validation of ambiguous/dangling memberships.
    states=[active(bid) for bid in memberships]
    if states and not any(states):raise HTTPException(404)
    return primary


class Service:
    def __init__(self, home, active, activation):
        self.home, self.active, self.activation = home, active, activation
        self.lock = RLock()
        self.key = self.fence = self.ready = self.worker = self.source = self.error = None
        self.scoped = None  # (owner identity, immutable slices, generation, as-of)
        self.closed = False
        self.wake = Event()
        self.cold_slot=BoundedSemaphore(1)
        self.cold_catalog=None

    def retire(self):
        self.wake.set()
        self.cold_catalog=None
        if self.fence:
            self.fence.close()
        self.key = self.ready = self.fence = self.error = None

    def close(self):
        with self.lock:
            self.closed = True
            self.scoped = None
            self.retire()
            worker = self.worker
        if worker:
            worker.join()
        if self.source:
            self.source[1].close()
            self.source = None

    def facts(self, fence, key):
        # A separate, continuously live watch permits reusing immutable Markdown
        # facts on DB-only changes. Never reuse after any native event or ABA.
        scope = key, identity(fence.folder)
        if self.source:
            old, watcher, facts = self.source
            try:
                if scope == old and not watcher.changed():
                    fence.check()
                    return replace(facts, owner_fence=fence)
            except OSError:
                pass
            watcher.close()
            self.source = None
        watcher = native_watch(fence.folder)
        try:
            cache = os.environ.get(shadow.CACHE_HOME)
            if os.environ.get(shadow.SWITCH) == "1" and cache and shadow.prepare(
                    cache, root=fence.root, activation_folder=self.home):
                @contextmanager
                def shadow_guard():
                    with notes.lock, library.LOCK, self.lock:
                        yield
                def same_generation():
                    return (not self.closed and self.fence is fence and self.key == key
                            and key[3] == self.activation() and not watcher.changed())
                facts = shadow.capture_with_shadow(cache, fence, shadow_guard, same_generation)
            else:
                facts = capture(fence.root, fence)
            if watcher.changed():
                raise Invalidated("source changed")
            self.source = scope, watcher, facts
            return facts
        except BaseException:
            watcher.close()
            raise

    def loop(self):
        # Windows cancels pending change notifications when their creating
        # thread exits. Keep one owner alive until the service shuts down.
        while True:
            self.wake.wait()
            with self.lock:
                self.wake.clear()
                if self.closed:
                    return
                key = self.key
                if key is None or self.ready or self.error:
                    continue
            # NTFS may deliver a pending directory update on the first open.
            # Discard the entire generation, then retry once under fresh watches.
            for attempt in range(2):
                if not self.build(key, token_hex(16), attempt):
                    break

    def build(self, key, revision, attempt):
        root = key[0]
        fence = None
        try:
            instance = library.manifest_instance_key(root,dict(id=key[1],profileInstanceId=key[2]))
            policies = [self.home/d/(instance+".json") for d in ("library-policies","approval-policy")]
            midnight = datetime.combine(datetime.now().date()+timedelta(days=1), time()).timestamp()
            fence = CaptureFence(root, root/"database"/"cognisphere.db", policies,
                                 self.activation, self.active, expires_at=midnight, activation_folder=self.home)
            with self.lock:
                if key != self.key or key[3] != self.activation() or self.closed:
                    return
                self.fence = fence
            manifest = fence.manifest()
            if (manifest["id"],manifest.get("profileInstanceId")) != key[1:3]:
                raise Invalidated("workspace identity changed")
            raw = fence.policy_bytes(0)
            policy = json.loads(raw) if raw is not None else dict(default=dict(read="allow",send="deny"),domains={})
            if any(v["read"] != "allow" for v in [policy["default"], *policy["domains"].values()]):
                raise HTTPException(403)
            fence.check()
            started = perf_counter()
            facts = self.facts(fence, key)
            with self.lock:
                if self.fence is fence and self.key==key:
                    fence.check()
                    self.cold_catalog=(key,fence,facts)
            captured = perf_counter()
            with self.lock:
                prior_scope = self.scoped[1] if self.scoped and self.scoped[0] == key else None
            local_scope = None
            def collect(sky, rows, edges, as_of):
                nonlocal local_scope
                try:
                    local_scope = key,slices.build(sky,rows,edges,prior_scope),revision,as_of
                except slices.ScopeLimit:
                    # A bounded secondary view cannot invalidate or downgrade
                    # a valid legacy universe response; only this view fails.
                    local_scope = key,None,revision,as_of
            result = project(self.home, fence, facts, revision, policy,scope_sink=collect)
            projected = perf_counter()
            with notes.lock, library.LOCK, self.lock:
                locked = perf_counter()
                if self.fence is fence and key[-1] == zone():
                    fence.check()
                    self.scoped = local_scope
                    self.ready = result
                    logging.getLogger("uvicorn.error").info("F2 capture %.6f project %.6f publishLock %.6f",captured-started,projected-captured,locked-projected)
                    fence = None
        except Exception as exc:
            logging.warning("summary build failed: %s", type(exc).__name__)
            with self.lock:
                if key == self.key and (fence is None or self.fence is fence):
                    if not attempt and isinstance(exc, Invalidated):
                        return True
                    status = exc.status_code if isinstance(exc, HTTPException) else 503
                    if status == 403:
                        # Keep a deny result only within the captured generation.
                        if fence is None:
                            self.retire()
                            return
                        try:
                            fence.check()
                        except Invalidated:
                            self.retire()
                            return
                        self.error = status
                        fence = None  # Retain live watch until read/retire.
                    else:
                        self.error = status
        finally:
            if fence:
                fence.close()



    def direct_note(self, path, workspace, profile, plot, uid, pending):
        """Prove just this authorized note, not a summary or a score.
        Never infer duplicate absence from filenames, a stale on-disk index,
        mtime, or an enumeration prefix. Unknown means keep the original 202."""
        # Linux requires recursive inotify setup; do not introduce an
        # unbounded on-request walk. Only the verified Windows path is enabled.
        if os.name != "nt" or not self.cold_slot.acquire(blocking=False):
            return pending
        try:
            deadline = monotonic() + (1.55 if plot is None else .9)
            for attempt in range(2):
                try:
                    return self._direct_note(path, workspace, profile, plot, uid, pending, deadline)
                except EarlyColdInvalidated:
                    # Windows can deliver an already-pending native event
                    # immediately on opening a recursive watcher. Discard the
                    # whole attempt, never acknowledge/reset that old watch.
                    # A second complete proof is allowed only before bytes
                    # were read and within the same bounded caller budget.
                    if attempt or monotonic() >= deadline:
                        return pending
                except (ColdBudget, Invalidated, OSError, sqlite3.Error):
                    return pending
        finally:
            self.cold_slot.release()

    def _direct_note(self, path, workspace, profile, plot, uid, pending, deadline):
        with notes.lock, library.LOCK, self.lock:
            root=self.active(path)
            key=root,workspace,profile,self.activation(),zone()
            if self.closed or self.key != key:raise HTTPException(409)
        instance=library.manifest_instance_key(root,dict(id=workspace,profileInstanceId=profile))
        policies=[self.home/d/(instance+".json") for d in ("library-policies","approval-policy")]
        midnight=datetime.combine(datetime.now().date()+timedelta(days=1),time()).timestamp()
        with cold_before_body(lambda: CaptureFence(
                root,root/"database"/"cognisphere.db",policies,self.activation,self.active,
                expires_at=midnight,activation_folder=self.home)) as fence:
            manifest=fence.manifest()
            if (manifest["id"],manifest.get("profileInstanceId"))!=(workspace,profile):
                raise HTTPException(409)
            raw=fence.policy_bytes(0)
            policy=json.loads(raw) if raw is not None else dict(default=dict(read="allow",send="deny"),domains={})
            if any(rule["read"]!="allow" for rule in [policy["default"],*policy["domains"].values()]):
                raise HTTPException(403)
            db=fence.db
            if db.execute("SELECT id FROM workspaces LIMIT 2").fetchall()!=[(workspace,)]:
                raise HTTPException(409)
            known = plot is None
            if len(uid)>160 or (not known and (not plot.startswith("plot:") or len(plot)>160)):
                raise HTTPException(404)
            if known:
                try:
                    if str(UUID(uid))!=uid:raise ValueError
                except ValueError:
                    raise HTTPException(404) from None
                # Bound potentially non-indexed reference queries in this
                # private read-only connection. Never apply to product DB.
                db.set_progress_handler(lambda: int(monotonic()>=deadline),1000)
            # Stable primary only. Incoming aliases require a proven single
            # formal owner of the entire small redirect group, not an alias body.
            has=lambda t: bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(t,)).fetchone())
            redirects = {}
            if has("structure_history"):
                a=db.execute("SELECT length(CAST(aliases AS BLOB)),CASE WHEN length(CAST(aliases AS BLOB))<=65536 THEN aliases END FROM structure_history ORDER BY revision DESC LIMIT 1").fetchone()
                if a:
                    if a[0] is None or a[0]>65536:raise ColdBudget()
                    redirects=bounded_aliases(a[1])
            if uid in redirects:raise HTTPException(404)
            group = {uid, *(k for k,v in redirects.items() if v == uid)}
            if known:
                plot=prove_known_scope(db,uid,group,has,deadline)
            else:
                if not has("surface_knowledge_layout"):raise HTTPException(404)
                row=db.execute("SELECT source_note_id,planet_id,CASE WHEN length(CAST(record AS BLOB))<=65536 THEN record END FROM surface_knowledge_layout WHERE knowledge_id=?",(plot[5:],)).fetchone()
                if not row:raise HTTPException(404)
                if row[0]!=uid:
                    if redirects.get(row[0]) == uid:
                        raise ColdBudget()  # Rewritten primary: full authority needed.
                    raise HTTPException(404)
                if len(group) > 1:
                    marks = ",".join("?" for _ in group)
                    # The schema has UNIQUE source_note_id; read only indexed keys.
                    owners = db.execute(f"SELECT knowledge_id,source_note_id FROM surface_knowledge_layout WHERE source_note_id IN ({marks}) LIMIT 2", tuple(sorted(group))).fetchall()
                    if owners != [(plot[5:], uid)]:raise HTTPException(409)
                if row[2] is None:raise ColdBudget()
                ent=json.loads(row[2]);planet=row[1]
                if (ent["id"],ent["knowledgeId"],ent["sourceNoteId"],ent["planetId"])!=(plot,plot[5:],uid,planet) or uid not in ent["noteRefs"]:
                    raise HTTPException(409)
                sky=db.execute("SELECT CASE WHEN length(CAST(data AS BLOB))<=1048576 THEN data END FROM sky WHERE id=1").fetchone()
                if not sky or sky[0] is None:raise ColdBudget()
                sky_rows=json.loads(sky[0])
                bodies={b["id"]:b for b in sky_rows}
                if len(sky_rows)!=len(bodies):raise ColdBudget()
                if not library.surface_layout.is_planet(bodies.get(planet),bodies):raise HTTPException(404)
                node, seen = planet, set()
                while node:
                    if node not in bodies or node in seen or bodies[node].get("archived"):raise HTTPException(404)
                    if len(seen)>=256:raise ColdBudget()
                    seen.add(node)
                    node=bodies[node].get("parent")
            cold_before_body(fence.check)
            with self.lock:
                prior=self.cold_catalog
                if prior and prior[0]==key and prior[1] is self.fence:
                    try:
                        prior[1].check()
                    except Invalidated:
                        # The independent direct fence is newer. Do not use a
                        # prior invalid catalogue even to prove source identity.
                        prior=None
                    else:
                        census=prior[2].ids()
                else:
                    prior=None
            if not prior:
                cold_before_body(fence.check)
                # Known-ID body has its own bounded larger proof budget;
                # preserve the established plot-bound candidate's smaller cap.
                census=tiny_facts(fence.folder,fence,max_entries=256 if known else 64,
                                  deadline=min(deadline,monotonic()+(1.4 if known else .45)))
            if monotonic()>=deadline:raise ColdBudget()
            row=census.get(uid)
            if not row:raise HTTPException(404)
            if not group <= census.keys():
                raise ColdBudget()
            note=read_bounded(fence.folder/row.relativePath,fence.folder,256*1024)
            if not note or note["id"]!=uid or note["expected_version"]!=row.version:
                raise Invalidated("source version no longer current")
            result=dict(note=note,plotId=plot,snapshotRevision=None,sourceState="verified-direct")
            if known:
                result.update(requestedId=uid,resolvedId=uid)
            body=encoded(result)
            with notes.lock,library.LOCK,self.lock:
                if self.closed or self.key!=key or self.activation()!=key[3] or zone()!=key[-1]:raise HTTPException(409)
                fence.check()
                if known and monotonic()>=deadline:raise ColdBudget()
                return Response(body,media_type="application/json",headers={"Cache-Control":"no-store"})

    def read(self, path, workspace, profile, plot, page=None, note_id=None, scope_id='universe', known=False):
        with notes.lock, library.LOCK, self.lock:
            if self.closed:
                raise HTTPException(503)
            root = self.active(path)
            with (root/"universe.json").open("rb") as stream:
                raw = stream.read(1024*1024 + 1)
            if len(raw) > 1024*1024:
                raise Invalidated("manifest too large")
            manifest = json.loads(raw)
            if (workspace,profile) != (manifest["id"],manifest.get("profileInstanceId")):
                raise HTTPException(409)
            key = root, workspace, profile, self.activation(), zone()
            if self.key != key:
                if self.scoped and self.scoped[0]!=key:
                    self.scoped=None
                self.retire()
            if self.error and known:
                # Minimal known-ID proof does not depend on unrelated growth
                # projection success. Direct path rechecks current policy and
                # all current identity/source authority; retire old denial.
                self.retire()
            if self.error:
                status = self.error
                if status == 403:
                    try:
                        if self.fence is None:raise Invalidated("deny generation absent")
                        self.fence.check()
                        self.fence.policy_bytes(0)
                    except Invalidated:
                        self.retire()
                    else:
                        self.retire()
                        raise HTTPException(status, "摘要构建失败")
                else:
                    self.retire()
                    raise HTTPException(status, "摘要构建失败")
            if self.ready:
                try:
                    self.fence.check()
                    self.fence.policy_bytes(0)
                    if known:
                        return JSONResponse(dict(status="building"),202,headers={"Cache-Control":"no-store","Retry-After":"1"})
                    if scope_id != "universe":
                        if note_id is not None or not self.scoped or self.scoped[0]!=key:
                            raise HTTPException(403)
                        _,index,revision,as_of=self.scoped
                        scoped_view=slices.view(index,scope_id,revision,workspace,profile,as_of,page,plot)
                        try:
                            body=encoded(scoped_view)
                        except Invalidated:
                            raise HTTPException(503,"分域摘要超过返回上限") from None
                        self.fence.check()
                        return Response(body,media_type="application/json",headers={"Cache-Control":"no-store"})
                    payload, targets, default, pages = self.ready
                    uid = default if plot is None else plot
                    if uid is not None and uid not in targets:
                        raise HTTPException(404)
                    result = json.loads(payload)
                    result["target"] = json.loads(targets[uid]) if uid is not None else None
                    if page is not None:
                        if page not in pages:
                            raise HTTPException(409, "摘要分页已失效")
                        result["macro"] = json.loads(pages[page])
                    if note_id is not None:
                        target = result["target"]
                        if not target or note_id != target["noteId"]:
                            raise HTTPException(404)
                        fact = self.source[2].ids().get(note_id)
                        if not fact:
                            raise HTTPException(404)
                        # A single explicit owner read. Never include the original
                        # or its path in summary pages or retained target bytes.
                        folder = self.fence.folder
                        try:
                            note = read_bounded(folder/fact.relativePath, folder, 256*1024)
                        except Invalidated:
                            self.fence.check()
                            raise HTTPException(503, "请从完整笔记入口读取") from None
                        if not note or note["expected_version"] != fact.version or note["id"] != note_id:
                            raise Invalidated("source mismatch")
                        result = dict(note=note, plotId=uid, snapshotRevision=result["snapshotRevision"])
                    try:
                        body = encoded(result)
                    except Invalidated:
                        raise HTTPException(503, "响应超出有界读取限制") from None
                    self.fence.check()
                    return Response(body, media_type="application/json", headers={"Cache-Control":"no-store"})
                except Invalidated:
                    self.retire()
            if page is not None:
                raise HTTPException(409, "摘要分页已失效")
            if self.key is None:
                self.key = key
                self.wake.set()
            if self.worker is None:
                self.worker = Thread(target=self.loop,daemon=True)
                self.worker.start()
            return JSONResponse(dict(status="building"),202,headers={"Cache-Control":"no-store","Retry-After":"1"})


def router(home, active, authorize, activation):
    api = APIRouter(prefix="/api/v2/workbench")
    service = Service(home, active, activation)
    api.add_event_handler("shutdown", service.close)

    @api.get("/summary")
    def summary(request: Request, path: str, workspaceId: str, profileInstanceId: str | None = None,
                pageToken: str | None = None, scopeId: str = "universe", plotId: str | None = None,
                origin: str | None = Header(None), x_session: str | None = Header(None)):
        if not x_session:
            raise HTTPException(401)
        authorize(origin=origin or f"{request.url.scheme}://{request.url.netloc}", x_session=x_session)
        try:
            return service.read(path, workspaceId, profileInstanceId, plotId, pageToken,scope_id=scopeId)
        except (OSError, ValueError, KeyError, Invalidated):
            raise HTTPException(503) from None
    @api.get("/known-note")
    def known_note(request: Request, path: str, workspaceId: str, noteId: str,
                   profileInstanceId: str | None = None, scopeId: str = "universe",
                   origin: str | None = Header(None), x_session: str | None = Header(None)):
        """Candidate-only, exact known UUID; minimal body, not editor DTO."""
        try:
            if not x_session:raise HTTPException(401)
            authorize(origin=origin or f"{request.url.scheme}://{request.url.netloc}", x_session=x_session)
            if scopeId != "universe":raise HTTPException(403)
            pending=service.read(path,workspaceId,profileInstanceId,None,known=True)
            return service.direct_note(path,workspaceId,profileInstanceId,None,noteId,pending)
        except HTTPException as exc:
            raise HTTPException(exc.status_code,exc.detail,headers={**(exc.headers or {}),"Cache-Control":"no-store"}) from None
        except (OSError,ValueError,KeyError,Invalidated):
            raise HTTPException(503,headers={"Cache-Control":"no-store"}) from None

    @api.get("/note")
    def note(request: Request, path: str, workspaceId: str, plotId: str, noteId: str,
             profileInstanceId: str | None = None, scopeId: str = "universe",
             origin: str | None = Header(None), x_session: str | None = Header(None)):
        if not x_session:
            raise HTTPException(401)
        authorize(origin=origin or f"{request.url.scheme}://{request.url.netloc}", x_session=x_session)
        if scopeId != "universe":
            raise HTTPException(403)
        try:
            response=service.read(path,workspaceId,profileInstanceId,plotId,note_id=noteId)
            return service.direct_note(path,workspaceId,profileInstanceId,plotId,noteId,response) if response.status_code==202 else response
        except (OSError,ValueError,KeyError,Invalidated):
            raise HTTPException(503) from None
    return api
