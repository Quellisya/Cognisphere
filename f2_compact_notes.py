"""F2 Phase C compact owner-note capture prerequisite. No production wiring."""
from dataclasses import dataclass,field
from pathlib import Path
from types import MappingProxyType
import os
import stat
import json
from hashlib import sha256
from fastapi import HTTPException
import notes
from f2_summary_fence import Invalidated

MAX_NOTE_BYTES=16*1024*1024
BATCH=32

@dataclass(frozen=True,slots=True)
class NoteFact:
    noteId:str
    version:str
    sourceDigest:str
    ai:bool
    strict:bool
    relativePath:str

@dataclass(frozen=True,slots=True)
class NotesCapture:
    # Never edit or publish after fence becomes invalid.
    facts:tuple[NoteFact,...]
    owner_fence:object=field(repr=False,compare=False)
    index:object=field(init=False,repr=False,compare=False)
    def __post_init__(self):
        object.__setattr__(self, "index", MappingProxyType({f.noteId:f for f in self.facts}))
    def ids(self):
        return self.index
    def owner_count(self,aliases):
        return sum(f.noteId not in aliases for f in self.facts)

def file_identity(st):
    # Windows path stat reports creation time where fstat reports change time.
    key = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
    return key if os.name == "nt" else (*key, st.st_ctime_ns)

if os.name == "nt":
    import ctypes
    import msvcrt
    from ctypes import wintypes

    _final = ctypes.WinDLL("kernel32", use_last_error=True).GetFinalPathNameByHandleW
    _final.argtypes = (wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD)
    _final.restype = wintypes.DWORD


def windows_read(path, folder, limit):
    # Validate the opened handle itself before reading. Resolving the pathname
    # twice is both expensive and insufficient against a swapped parent.
    if not path.is_relative_to(folder) or ".." in path.parts:
        raise Invalidated("source outside knowledge")
    with path.open("rb") as stream:
        buf = ctypes.create_unicode_buffer(32768)
        n = _final(msvcrt.get_osfhandle(stream.fileno()), buf, len(buf), 0)
        if not 0 < n < len(buf) or Path(buf.value.removeprefix("\\\\?\\")) != path:
            raise Invalidated("noncanonical source handle")
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > limit:
            raise Invalidated("unsupported source")
        raw = stream.read(before.st_size + 1)
        if len(raw) != before.st_size or file_identity(os.fstat(stream.fileno())) != file_identity(before):
            raise Invalidated("source changed")
    return notes.parse_note(raw)


def read_bounded(path,folder,limit):
    """Exactly native parser semantics within bounded one-file budget."""
    try:
        if os.name == "nt":
            return windows_read(path, folder, limit)
        if path.is_symlink() or not path.resolve().is_relative_to(folder):return None
        before=path.stat()
        if not stat.S_ISREG(before.st_mode):raise Invalidated("nonregular source")
        if before.st_size>limit:raise Invalidated("note exceeds compact capture limit")
        flags=os.O_RDONLY|getattr(os,"O_BINARY",0)|getattr(os,"O_NOFOLLOW",0)
        fd=os.open(path,flags)
        with os.fdopen(fd,'rb') as f:
            start=os.fstat(f.fileno())
            if file_identity(start)!=file_identity(before):raise Invalidated("source replaced")
            raw=f.read(start.st_size+1)
            if len(raw)!=start.st_size:raise Invalidated("note exceeds compact capture limit")
            if file_identity(os.fstat(f.fileno()))!=file_identity(start):raise Invalidated("source edited while reading")
        if path.is_symlink() or not path.resolve().is_relative_to(folder) or file_identity(path.stat())!=file_identity(start):
            raise Invalidated("source changed after read")
    except OSError as e:raise Invalidated("source read failed") from e
    # Reuse actual parser so UTF-8, UUID, source JSON and AI metadata
    # validation cannot drift. Body is at most one note, never retained.
    note=notes.parse_note(raw)
    return note

def fact(path,folder,limit):
    note=read_bounded(path,folder,limit)
    if note is None:return None
    relative=path.relative_to(folder)
    digest=sha256(json.dumps(note["source"],ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf8")).hexdigest()
    return NoteFact(note["id"],note["expected_version"],digest,note.get("metadata",{}).get("kind")=="ai",
                    "严格本地" in relative.parts,relative.as_posix())

def source_paths(folder):
    def fail(error):raise Invalidated("source enumeration failed") from error
    # Native scan skips symlink descendants. Do not silently treat an I/O
    # failure as missing/zero; explicitly fail closed on unreadable directory.
    for base,dirs,files in os.walk(folder,followlinks=False,onerror=fail):
        if os.name == "nt" and any((Path(base)/d).is_junction() for d in dirs):
            raise Invalidated("junction in source tree")
        dirs[:]=[d for d in dirs if not (Path(base)/d).is_symlink()]
        for name in files:
            if (os.name=="nt" and name.lower().endswith(".md")) or name.endswith(".md"):
                yield Path(base)/name

def capture(root,fence,*,limit=MAX_NOTE_BYTES):
    """Capture outside product global locks. Caller owns legitimate local owner
    scope, a conservative live fence and future publication guard. No ACL
    publication: this object contains owner-only private identities and paths."""
    folder=Path(root).resolve()/"knowledge"
    if folder.resolve()!=folder or folder!=fence.folder:raise Invalidated("source scope changed")
    if type(limit) is not int or not 0<limit<=MAX_NOTE_BYTES:raise ValueError("invalid capture limit")
    fence.check()
    seen={}
    for i,path in enumerate(source_paths(folder)):
        if i%BATCH==0:fence.check()
        row=fact(path,folder,limit)
        if row is None:continue
        if row.noteId in seen:raise HTTPException(409,"重复的节点 ID")
        seen[row.noteId]=row
    fence.check()
    return NotesCapture(tuple(sorted(seen.values(),key=lambda f:f.noteId)),fence)

class ColdBudget(Exception):
    """This generation cannot yet prove a bounded owner read."""


class EarlyColdInvalidated(Invalidated):
    """The direct attempt ended before reading Markdown; a fresh proof is safe."""


def cold_before_body(check):
    try:
        return check()
    except Invalidated as exc:
        raise EarlyColdInvalidated("initial cold proof invalidated") from exc


def tiny_facts(folder, fence, *, max_entries=64, max_bytes=1024*1024, deadline=None):
    """Complete small-library proof or no result. Enumerate a bounded sequence
    first: a large flat knowledge directory never causes 100k list materialization
    and no partial set is ever taken as proof that a UUID is unique."""
    import time
    paths, queue, consumed = [], [folder], 0
    while queue:
        base=queue.pop()
        if base.resolve(strict=True)!=base:raise Invalidated("source directory changed")
        with os.scandir(base) as it:
            for e in it:
                consumed+=1
                if consumed>max_entries or time.monotonic()>deadline:raise ColdBudget()
                p=Path(e.path)
                if e.is_symlink() or os.name=="nt" and p.is_junction():
                    raise ColdBudget() # no authority for reparse points here
                if e.is_dir(follow_symlinks=False):
                    queue.append(p)
                elif p.suffix.casefold()==".md":
                    paths.append(p)
    # No Markdown read yet. Only this initial check may request a fresh
    # generation; any later invalidation (while reading bytes) stays fatal.
    cold_before_body(fence.check)
    rows={}
    for p in paths:
        if time.monotonic()>deadline:raise ColdBudget()
        size=p.stat().st_size
        if size>256*1024 or size>max_bytes:raise ColdBudget()
        max_bytes-=size
        row=fact(p,folder,min(size,256*1024))
        if row:
            if row.noteId in rows:raise HTTPException(409,"Duplicate note ID")
            rows[row.noteId]=row
    fence.check()
    return rows
