"""Phase E: compact local anchor decisions only, not formal relation status."""
from dataclasses import dataclass,field
from pathlib import Path
from contextlib import contextmanager
import sqlite3
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool
import c3_changes as c3
from f2_compact_notes import read_bounded,MAX_NOTE_BYTES
from f2_summary_fence import Invalidated

MAX_PROOFS=64

@dataclass(frozen=True,slots=True)
class AnchorFact:
    proofId:str
    proofDigest:str
    edgeDigest:str
    noteId:str
    sourceVersion:str
    currentVersion:str|None
    present:bool
    valid:bool
    location:int|None
    authScopeDigest:str
    owner_fence:object=field(repr=False,compare=False)

    def check(self,fence,edge,proof,proof_id,scope_digest,authorize):
        # Exact current authority at use, never infer from similar proof/text.
        if (fence is not self.owner_fence or scope_digest!=self.authScopeDigest
                or proof_id!=self.proofId or c3.digest(proof)!=self.proofDigest
                or c3.digest(edge)!=self.edgeDigest or not authorize(self.noteId)):
            raise Invalidated("anchor receipt scope or input changed")
        fence.check()
        return self

@contextmanager
def read_snapshot(fence, *, optimistic=False):
    """Open a new read-only SQLite transaction after this exact fence."""
    fence.check()
    def connect():
        # Each statement sees committed data. The independent monitor rejects
        # the entire result on ANY intervening commit, including unlisted tables.
        # No long rollback-journal snapshot or copy of note history is needed.
        return sqlite3.connect(fence.db_path.as_uri()+"?mode=ro",uri=True,isolation_level=None,timeout=.1)
    engine=create_engine("sqlite://",creator=connect,poolclass=NullPool)
    try:
        with engine.connect() as db:
            db.exec_driver_sql("PRAGMA query_only=ON")
            if not optimistic:
                db.exec_driver_sql("BEGIN")
            db.info["compact_anchor_fence"]=fence
            try:
                yield db
                fence.check()
            finally:
                db.info.pop("compact_anchor_fence",None)
                db.rollback()
    finally:engine.dispose()

def capture_anchors(db,root,fence,note_fact,requests,*,authorize,scope_digest,aliases=frozenset(),limit=MAX_NOTE_BYTES):
    """Process one authorized note; requests are (edge, proof ID, proof) tuples.

    Only use a read-only SQLite transaction tied to the live generation.
    Caller defines exact local-owner/approved ACL scope and guards publication.
    If a source is denied, abort; absence is not fabricated invalidity.
    """
    if Path(root).resolve()!=fence.root or not scope_digest:raise Invalidated("anchor scope missing")
    if type(limit) is not int or not 0<limit<=MAX_NOTE_BYTES:raise ValueError("invalid proof limit")
    if not 0<len(requests)<=MAX_PROOFS:raise Invalidated("anchor batch out of bounds")
    if db.info.get("compact_anchor_fence") is not fence or db.exec_driver_sql("PRAGMA query_only").scalar()!=1:raise Invalidated("anchor needs read-only transaction")
    # Exact proof identities and same source in the batch (never title merge).
    if len({pid for _,pid,_ in requests})!=len(requests):raise Invalidated("duplicate proof ID")
    uid=requests[0][2]["noteId"]
    if any(p["noteId"]!=uid for _,_,p in requests):raise Invalidated("mixed anchor sources")
    if not authorize(uid):raise Invalidated("source is not authorized")
    fence.check()
    records={}
    if note_fact is not None:
        if uid!=note_fact.noteId:raise Invalidated("source identity mismatch")
        path=fence.folder/note_fact.relativePath
        # Refuse path traversal even if native parser can read the content.
        if not path.resolve().is_relative_to(fence.folder):raise Invalidated("source path mismatch")
        record=read_bounded(path,fence.folder,limit)
        if not record or record["expected_version"]!=note_fact.version or record["id"]!=uid:raise Invalidated("source version changed")
        records[uid]=(path,record)
    # A missing source must have come from a complete current Phase C capture;
    # caller may not pass None merely to save the work of finding a live source.
    else:raise Invalidated("source fact absent; do not infer a missing verdict")
    result=[]
    for edge,pid,p in requests:
        v=c3.anchor_verdict(db,edge,p,records,aliases,historical_limit=limit)
        result.append(AnchorFact(pid,c3.digest(p),c3.digest(edge),uid,p["sourceVersion"],
                                 v["currentVersion"],v["present"],v["valid"],v["location"],
                                 scope_digest,fence))
    if not authorize(uid):raise Invalidated("source authorization changed")
    fence.check()
    return tuple(result)
