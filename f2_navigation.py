"""Authenticated local title paging and stable links for /api/v2/retrieve."""
from collections import OrderedDict
from contextlib import closing
import ctypes
import os
import select
import sys
from pathlib import Path
from secrets import token_urlsafe

from fastapi import HTTPException
import sqlite3
import library_api
import f2_jobs as jobs
import d2_index as d
import f2_index as f

# Serialized by notes.lock. Retain only the active graph and bounded opaque
# continuation handles. Restart, workspace activation and ACL changes fence both.
_pages = OrderedDict()



class SourceFence:
    """One-shot recursive notification. A lost handle always invalidates the cache."""
    def __init__(self, folder, *, native_only=False, recursive=True):
        self.folder = folder
        self.handle = None
        self.fd = None
        if os.name == "nt" and folder.is_dir():
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            find = kernel.FindFirstChangeNotificationW
            find.argtypes = (ctypes.c_wchar_p, ctypes.c_int, ctypes.c_uint)
            find.restype = ctypes.c_void_p
            # File/directory names, attributes, size, last write and creation.
            handle = find(str(folder), recursive, 0x5f)
            if handle and handle != ctypes.c_void_p(-1).value:
                self.kernel = kernel
                self.handle = ctypes.c_void_p(handle)
        if sys.platform.startswith("linux") and folder.is_dir():
            self._watch_linux(recursive)
        if not self.handle and self.fd is None:
            if native_only:
                raise OSError("recursive source notification unavailable")
            self.stamps = d._files(folder)

    def _watch_linux(self, recursive):
        # Subscribe before descending. Directory creation, removal, moves and
        # queue overflow invalidate the entire watch, including its subtree.
        libc = ctypes.CDLL(None)
        if not hasattr(libc, "inotify_init1"):
            return
        fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        if fd < 0:
            return
        try:
            def fail(error):
                raise error
            for base, _, _ in os.walk(self.folder, onerror=fail):
                # IN_MODIFY, ATTRIB, CLOSE_WRITE, MOVE, CREATE, DELETE, SELF.
                if libc.inotify_add_watch(fd, os.fsencode(base), 0xFCE) < 0:
                    raise OSError("inotify watch unavailable")
                if not recursive:
                    break
            self.fd = fd
        except OSError:
            os.close(fd)

    def changed(self):
        if self.fd is not None:
            poll = select.poll()
            poll.register(self.fd, select.POLLIN)
            return bool(poll.poll(0))
        if self.handle:
            status = self.kernel.WaitForSingleObject(self.handle, 0)
            if status not in (0, 258):  # WAIT_OBJECT_0, WAIT_TIMEOUT
                raise OSError("source notification unavailable")
            return status == 0
        return self.stamps != d._files(self.folder)

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        if self.handle:
            self.kernel.FindCloseChangeNotification(self.handle)
            self.handle = None


def navigate(data, home, root, engine, activation):
    # server.retrieve already owns notes.lock. This is the policy writer's lock.
    with library_api.LOCK:
        if data.scopeId is not None or data.cursor and data.mode!="title":
            raise HTTPException(422,"本模式不支持限定范围或非标题游标")
        key=jobs.key_for(home,root,engine,activation)
        job=jobs.manager.submit(key,home,root,engine,activation,SourceFence,data.refresh)
        if not job.ready:
            if data.cursor is not None:raise HTTPException(409,"分页已失效，请重新检索")
            return jobs.response(job)
        return _read(data,job)

def _read(data,job):
    private,graph,state=job.ready
    try:
        with closing(jobs.private_connection(private,True)) as db:
            if d.meta(db,"f2Generation")!=job.id:raise f.Stale
            def authorize(row, planet):
                uid = row["noteId"]
                scope = d._scope(graph, uid)
                if (uid in graph["strictTargets"] or not scope["allowed"] or scope["archived"]
                        or row["sourceEpoch"] != graph["epochs"].get(uid, 0)):
                    return False
                if row["knowledgeId"] and not any(
                        p["knowledgeId"] == row["knowledgeId"]
                        and d.surface.active_body(p["planetId"], graph["sky"])
                        for p in graph["owner"].get(uid, ())):
                    return False
                if planet and (planet not in scope["planetIds"]
                               or not d.surface.active_body(planet, graph["sky"])):
                    return False
                files = db.execute("SELECT path FROM d2_file WHERE note_id=? LIMIT 2", (uid,)).fetchall()
                if len(files) != 1:
                    raise f.Stale
                path = d._safe_file(d._folder(job.root), files[0][0])
                if not path:raise f.Stale
                with path.open("rb",buffering=0) as source:
                    fresh_uid=d._identity(source)
                    if fresh_uid!=uid:raise f.Stale
                    fresh_scope=d._scope(graph,fresh_uid,files[0][0])
                    if not fresh_scope["allowed"] or fresh_scope["archived"]:raise f.Stale
                    if d.sha256(d._authorized_bytes(source,True)).hexdigest()!=row["version"]:raise f.Stale
                return True

            # f2 verifies the catalog revision on each side of the seek.
            # The outer live() calls also fence activation and product journals.
            guard = dict(live=lambda: state, authorize=authorize)
            more = None
            if data.mode == "title":
                cursor = _pages.get(data.cursor)
                if data.cursor is not None and (
                        not cursor or cursor.snapshot != state or cursor.prefix != d.c3.normalize(data.query)):
                    raise HTTPException(409, "分页已失效，请重新检索")
                hits, more, _ = f.page(db, data.query, limit=data.limit, cursor=cursor, **guard)
            else:
                if data.mode == "note":
                    hit = f.by_note(db, d.surface.resolve(data.query, graph["aliases"]), **guard)
                else:
                    hit = f.lookup(db, data.query, **guard)
                    if hit and hit["knowledgeId"] != data.query:
                        hit = None
                hits = [hit] if hit else []
            job.check()
            if not hits and data.mode != "title":
                raise HTTPException(404, "链接已失效或无权访问")
            handle = None
            if more:
                handle = token_urlsafe()
                _pages[handle] = more
                if len(_pages) > 2048:
                    _pages.popitem(last=False)
            return dict(items=hits, cursor=handle, revision=d.digest(state))
    except d.SourceLimit:
        job.retire()
        raise HTTPException(503,"Source exceeds bounded navigation; use full search") from None
    except (f.Stale, jobs.Invalidated, OSError, ValueError, sqlite3.Error):
        job.retire()
        raise HTTPException(409, "知识来源、权限或分页已变化，请重新检索") from None
