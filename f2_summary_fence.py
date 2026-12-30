"""F2 Phase B prerequisite: conservative, non-persistent publication fence.

Not wired to the API. Only the future bounded compact capture can use this.
No source body is retained, no table/write/settlement. The dedicated read-only
connection must remain open to compare SQLite's connection-relative data_version.
"""
from hashlib import sha256
from pathlib import Path
import sqlite3
import math
import threading
import time

from f2_navigation import SourceFence


def native_watch(folder):
    return SourceFence(folder, native_only=True)


LIMIT=1024*1024

class Invalidated(RuntimeError):pass

def identity(path):
    st=path.stat()
    return st.st_dev,st.st_ino

def small_digest(path):
    try:
        with path.open("rb") as f:
            data=f.read(LIMIT+1)
        if len(data)>LIMIT:raise Invalidated("scope state too large")
        return sha256(data).hexdigest()
    except FileNotFoundError:return None

class CaptureFence:
    """One generation, no cached values. Any uncertainty invalidates forever.

    Construct before capture. Caller rechecks current auth and holds a short
    publication guard around check()+atomic publish, and again before delivery.
    expires_at must be a known upper bound on the next semantic time boundary.
    """
    def __init__(self,root,db_path,policy_paths,activation,active,source_factory=native_watch,
                 *,expires_at,activation_folder=None,clock=time.time,monotonic=time.monotonic):
        self.root=Path(root).resolve(strict=True)
        if self.root != Path(root):
            raise Invalidated("noncanonical workspace")
        self.folder=self.root/"knowledge"
        self.db_path=Path(db_path)
        self.policy_paths=tuple(Path(p) for p in policy_paths)
        self.activation=activation
        self.active=active
        self.clock=clock
        self.monotonic=monotonic
        self.expires_at=expires_at
        self.lock=threading.RLock()
        self.invalid=False
        self.db=None
        self.watch=None
        self.marker=None
        try:
            self.started=clock()
            self.started_mono=monotonic()
            if expires_at is None or not math.isfinite(expires_at) or expires_at<=self.started:raise Invalidated("unknown or elapsed time boundary")
            if self.folder.resolve()!=self.folder:raise Invalidated("invalid source directory")
            if activation_folder is not None:
                self.marker=SourceFence(activation_folder,native_only=True,recursive=False)
            self.watch=source_factory(self.folder)
            if getattr(self.watch,"fd",None) is None and not getattr(self.watch,"handle",None):
                raise Invalidated("native source notification unavailable")
            if self.db_path.resolve()!=self.db_path:raise Invalidated("noncanonical database path")
            opened = identity(self.db_path)
            self.db=sqlite3.connect(self.db_path.as_uri()+"?mode=ro",uri=True,timeout=.1,check_same_thread=False,isolation_level=None)
            self.db.execute("PRAGMA query_only=ON")
            if identity(self.db_path) != opened:
                raise Invalidated("database changed during open")
            self.opened = opened
            self.baseline=self._token()
            self.check()
        except BaseException:
            self.close()
            raise

    def _token(self):
        if Path(self.active(str(self.root))).resolve()!=self.root:raise Invalidated("workspace changed")
        if self.db.in_transaction or identity(self.db_path) != self.opened:
            raise Invalidated("database replaced or read transaction still open")
        manifest=small_digest(self.root/"universe.json")
        if manifest is None:raise Invalidated("workspace manifest missing")
        return (tuple(self.activation()),identity(self.root),identity(self.folder),identity(self.db_path),
                self.db.execute("PRAGMA data_version").fetchone()[0],
                manifest,tuple(small_digest(p) for p in self.policy_paths))

    def manifest(self):
        import json
        with (self.root/"universe.json").open("rb") as stream:
            raw = stream.read(LIMIT+1)
        if len(raw)>LIMIT or sha256(raw).hexdigest()!=self.baseline[-2]:
            raise Invalidated("manifest changed")
        return json.loads(raw)

    def policy_bytes(self, index):
        try:
            with self.policy_paths[index].open("rb") as stream:
                raw = stream.read(LIMIT+1)
        except FileNotFoundError:
            raw = None
        if raw is not None and len(raw)>LIMIT:
            raise Invalidated("policy too large")
        if (sha256(raw).hexdigest() if raw is not None else None) != self.baseline[-1][index]:
            raise Invalidated("policy changed")
        return raw

    def check(self):
        with self.lock:
            if self.invalid:raise Invalidated("generation retired")
            try:
                now=self.clock()
                if not math.isfinite(now) or now>=self.expires_at or abs((now-self.started)-(self.monotonic()-self.started_mono))>1:
                    raise Invalidated("time boundary/clock changed")
                if getattr(self.watch, "fd", None) is None and not getattr(self.watch, "handle", None):
                    raise Invalidated("native source notification lost")
                if self.watch.changed() or (self.marker and self.marker.changed()):
                    raise Invalidated("native source event")
                if self._token()!=self.baseline or self.watch.changed() or (self.marker and self.marker.changed()):
                    raise Invalidated("workspace, source, database or policy changed")
            except Exception as e:
                self.close()
                if isinstance(e,Invalidated):raise
                raise Invalidated("capture fence unavailable") from e

    def close(self):
        with self.lock:
            self.invalid=True
            try:
                if self.marker is not None:
                    self.marker.close()
                    self.marker=None
                if self.watch is not None:self.watch.close()
            finally:
                self.watch=None
                if self.db is not None:self.db.close();self.db=None

    def __enter__(self):return self
    def __exit__(self,*args):self.close()
