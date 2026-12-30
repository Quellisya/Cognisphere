"""Optional metadata-only note catalogue. Never an authority or read fast path."""
import hashlib
import json
import os
import sqlite3
import stat
import time
from contextlib import closing
from pathlib import Path, PurePosixPath
from uuid import UUID, uuid4

from fastapi import HTTPException
import f2_compact_notes as compact
import notes

SCHEMA = 1
PARSER = hashlib.sha256(Path(notes.__file__).read_bytes() +
                        Path(compact.__file__).read_bytes()).hexdigest()
SWITCH = "COGNISPHERE_F2_SHADOW_CATALOGUE"
CACHE_HOME = "COGNISPHERE_F2_SHADOW_CATALOGUE_HOME"
MAX_ROWS = 250_000
MAX_DB = 128 * 1024 * 1024


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     default=str).encode()).hexdigest()


def _plain(path):
    if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
        raise OSError("shadow path redirects")
    if path.resolve() != path:
        raise OSError("shadow path noncanonical")
    return path


def _scope(fence):
    # Caller must first authorize owner-wide capture. Verify actual policy too.
    fence.check()
    manifest = fence.manifest()
    policy = fence.policy_bytes(0)
    if policy is not None:
        policy = json.loads(policy)
        if any(v["read"] != "allow" for v in [policy["default"], *policy["domains"].values()]):
            raise PermissionError("shadow capture not owner-readable")
    ids = [manifest["id"], manifest["profileInstanceId"]]
    if not all(isinstance(v, str) and 0 < len(v) <= 128 for v in ids):
        raise ValueError("invalid instance identity")
    root = _plain(Path(fence.root))
    return {
        "scope": _digest([ids, os.path.normcase(str(root)), fence.baseline[1], fence.baseline[2]]),
        "workspace": ids[0], "profile": ids[1],
        "root": _digest([os.path.normcase(str(root)), fence.baseline[1], fence.baseline[2]]),
        "fence": _digest(fence.baseline),
    }


def prepare(home, *, root=None, activation_folder=None, enabled=None):
    """Prepare a dedicated user-private cache OUTSIDE the active profile/workspace."""
    if enabled is None: enabled=os.getenv(SWITCH)=="1"
    if not enabled: return False
    try:
        home=_plain(Path(home))
        if not home.is_dir(): return False
        for observed in (root,activation_folder):
            if observed is not None:
                observed=_plain(Path(observed))
                if home==observed or home.is_relative_to(observed) or observed.is_relative_to(home):
                    return False
        folder=home/"f2-shadow-catalogue"
        if not folder.exists(): folder.mkdir(mode=0o700)
        return _plain(folder).is_dir()
    except Exception:
        return False


def _directory(home, root, activation_folder=None):
    # Home is the caller's existing, dedicated private cache, not a user-supplied
    # URL. Do not create a sidecar inside source, business DB or backup tree.
    home = _plain(Path(home))
    if home == root or home.is_relative_to(root) or root.is_relative_to(home):
        raise OSError("shadow home overlaps workspace")
    if activation_folder is not None:
        observed=_plain(Path(activation_folder))
        if home==observed or home.is_relative_to(observed) or observed.is_relative_to(home):
            raise OSError("shadow cache overlaps activation watcher")
    if not home.is_dir():
        raise OSError("missing dedicated private cache")
    folder = home / "f2-shadow-catalogue"
    # Never create a child of activation_folder during its live watch.
    # It would retire our own capture; prepare before constructing the fence.
    if not folder.is_dir():
        raise OSError("shadow home not prepared")
    return _plain(folder)


def _row(f):
    path = PurePosixPath(f.relativePath)
    version = f.version
    if (str(UUID(f.noteId)) != f.noteId or not isinstance(version,str) or
        len(version)!=64 or any(x not in "0123456789abcdef" for x in version) or
        path.is_absolute() or ".." in path.parts or "\\" in str(path) or ":" in str(path) or
        path.suffix.lower() != ".md" or str(path) != f.relativePath):
        raise ValueError("unexpected note metadata")
    return (f.noteId, f.relativePath, version)


def _stage(folder, scope, generation, capture, status):
    temp = folder / (".stage-" + uuid4().hex + ".sqlite")
    fd = os.open(temp, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
    os.close(fd)
    try:
        with closing(sqlite3.connect(temp, timeout=.1)) as db:
            db.execute("PRAGMA journal_mode=DELETE")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            # Duplicate IDs are never silently clobbered; complete capture must
            # already have checked global duplicate identity. Nonunique index
            # retains explicit identity ambiguity rather than replacing rows.
            db.execute("CREATE TABLE note_identity(note_id TEXT NOT NULL,path TEXT PRIMARY KEY,version TEXT NOT NULL)")
            db.execute("CREATE INDEX by_id ON note_identity(note_id)")
            facts = capture.facts if capture is not None else ()
            if len(facts)>MAX_ROWS:
                raise ValueError("shadow capacity exceeded")
            if facts:
                db.executemany("INSERT INTO note_identity VALUES(?,?,?)", (_row(f) for f in facts))
                if db.execute("SELECT 1 FROM note_identity GROUP BY note_id HAVING COUNT(*)>1 LIMIT 1").fetchone():
                    raise ValueError("ambiguous note identity")
            # 'complete' is historical capture completion, NOT current authority.
            meta={**scope,"generation":generation,"schema":str(SCHEMA),"parser":PARSER,
                  "state":status,"captured":str(time.time_ns()),"rows":str(len(facts))}
            db.executemany("INSERT INTO metadata VALUES(?,?)",meta.items())
            db.commit()
        if temp.stat().st_size>MAX_DB: raise ValueError("shadow database too large")
        return temp
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def _remove_temp(temp):
    try: temp.unlink(missing_ok=True)
    except OSError: pass


def _publish(folder, scope, temp):
    _plain(folder)
    target = folder / (scope["scope"] + ".sqlite")
    _plain(temp)
    if target.is_symlink() or (target.exists() and
        (not stat.S_ISREG(target.stat().st_mode) or target.stat().st_nlink!=1)):
        raise OSError("unexpected existing shadow file")
    _plain(target)
    # Same-volume replace: never publish a partially written DB. A torn or
    # stale directory is merely unavailable/unknown; never opened for reads.
    os.replace(temp,target)


def capture_with_shadow(home, fence, guard, current, *, enabled=None):
    """Wrap only a real full capture (never a bounded or reused facts path).

    guard: contextmanager factory entering normal owner publication locks.
    current: callback inside guard checks current service key/fence+activation.
    Called by the single summary worker after full owner policy authorization.
    Failure of the sidecar cannot create authoritative results.
    """
    if enabled is None:
        enabled = os.getenv(SWITCH) == "1"
    if not enabled:
        return compact.capture(fence.root, fence)
    scope = folder = None
    generation = uuid4().hex
    try:
        scope = _scope(fence)

    except PermissionError:
        # Defensive guard even if a future caller forgets owner authorization.
        raise HTTPException(403,"Owner read policy denied") from None
    except Exception:
        # Optional mirror must not become a prerequisite for ordinary capture.
        scope = folder = None
    if scope is not None:
        try:
            folder = _directory(home,Path(fence.root),getattr(fence.marker,"folder",None))
        except Exception:
            scope = folder = None
    try:
        captured = compact.capture(fence.root, fence)
    except Exception as exc:
        if scope is not None:
            temp = None
            try:
                state = "invalid" if isinstance(exc, HTTPException) and exc.status_code==409 else "unknown"
                temp = _stage(folder,scope,generation,None,state)
                with guard():
                    # Don't overwrite a newer generation on A-B-A.
                    if current(): _publish(folder,scope,temp)
            except Exception:
                pass
            finally:
                if temp is not None: _remove_temp(temp)
        raise

    if scope is not None:
        temp = None
        try:
            if captured.owner_fence is not fence: raise ValueError("wrong full capture owner")
            temp = _stage(folder,scope,generation,captured,"complete")
            with guard():
                if current():
                    fence.check()
                    _publish(folder,scope,temp)
        except Exception:
            # A previously retained complete file is only a *historical* capture.
            # New failed generation cannot masquerade as current: read API does
            # not exist and diagnostics never return authority/trusted facts.
            pass
        finally:
            if temp is not None: _remove_temp(temp)
    return captured


def diagnostic(home, scope_key):
    """Local maintenance status only. No note data; must not feed user APIs."""
    result={"state":"unknown","authority":False,"current":False}
    try:
        if len(scope_key)!=64 or any(c not in "0123456789abcdef" for c in scope_key):
            return result
        folder=_plain(Path(home)/"f2-shadow-catalogue")
        target=_plain(folder/(scope_key+".sqlite"))
        st=target.stat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>MAX_DB: return result
        with closing(sqlite3.connect(target.as_uri()+"?mode=ro&immutable=1",uri=True,timeout=.1)) as db:
            db.execute("PRAGMA query_only=ON");db.execute("PRAGMA trusted_schema=OFF")
            if db.execute("PRAGMA quick_check").fetchall()!=[("ok",)]: return result
            meta=dict(db.execute("SELECT key,value FROM metadata"))
            state=meta["state"]
            if (meta["schema"]!=str(SCHEMA) or meta["parser"]!=PARSER or meta["scope"]!=scope_key or
                state not in ("complete","invalid","unknown")): return result
            n=db.execute("SELECT COUNT(*) FROM note_identity").fetchone()[0]
            if n!=int(meta["rows"]) or n>MAX_ROWS or (state!="complete" and n):return result
            if db.execute("SELECT 1 FROM note_identity GROUP BY note_id HAVING COUNT(*)>1 LIMIT 1").fetchone(): return result
            return {"state":state,"authority":False,"current":False,"rows":n,"generation":meta["generation"]}
    except Exception:
        return result
