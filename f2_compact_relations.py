"""Phase F compact complete per-edge proof reduction (private, not API)."""
from dataclasses import dataclass,field
import json
from pathlib import Path
from collections import defaultdict
from sqlalchemy import text
import c3_changes as c3
import surface_layout as surface
from f2_compact_proofs import capture_anchors,read_snapshot,MAX_PROOFS,AnchorFact
from f2_summary_fence import Invalidated

MAX_BUNDLE=256*1024

@dataclass(frozen=True,slots=True)
class RelationFact:
    edgeId:str
    edgeDigest:str
    bundleDigest:str
    authScopeDigest:str
    subjects:tuple[str,...]
    payload:bytes=field(repr=False)
    owner_fence:object=field(repr=False,compare=False)

    def read(self,fence,scope_digest,authorize):
        if fence is not self.owner_fence or scope_digest!=self.authScopeDigest or any(not authorize(uid) for uid in self.subjects):
            raise Invalidated("relation authorization or generation changed")
        fence.check()
        return json.loads(self.payload)

def reduce_complete(fence,snapshot,edge,bundle,anchors,*,scope_digest,authorize,aliases):
    """Exact complete checked set; no skipped proof is an invalid proof."""
    if snapshot.owner_fence is not fence or not scope_digest:raise Invalidated("source scope mismatch")
    expected=set(bundle["proofs"])
    if len(anchors)!=len(expected) or {v.proofId for v in anchors}!=expected:raise Invalidated("incomplete proof set")
    ids=snapshot.ids()
    proof_map={}
    for fact in anchors:
        if type(fact) is not AnchorFact:raise Invalidated("unverified proof object")
        p=bundle["proofs"][fact.proofId]
        if fact.noteId!=p["noteId"] or fact.sourceVersion!=p["sourceVersion"]:raise Invalidated("proof identity mismatch")
        source=ids.get(fact.noteId)
        present=source is not None and fact.noteId not in aliases
        if not present and (fact.valid or fact.location is not None):
            raise Invalidated("invalid absent anchor")
        fact.check(fence,edge,p,fact.proofId,scope_digest,authorize if present else lambda uid:uid not in ids or uid in aliases)
        if fact.present!=present or fact.currentVersion!=(source.version if present else None):
            raise Invalidated("source generation changed")
        proof_map[fact.proofId]=dict(present=fact.present,valid=fact.valid,location=fact.location,currentVersion=fact.currentVersion)
    if any(not authorize(k) for k in (edge["node"],edge["target"])):raise Invalidated("endpoint denied")
    fence.check()
    result=c3.reduce_proof_state(edge,bundle,proof_map,c3.endpoints_present(edge,ids,aliases))
    # Never deliver normal UI text fields or raw claim/conditions from bundle.
    result["evidence"]=[{k:e[k] for k in ("id","noteId","sourceVersion","currentVersion","offset","valid","independent",
                                         "withdrawn","conflict","independentConflict","sourceConflict")} for e in result["evidence"]]
    result["claimStates"]=[dict(claimDigest=c3.digest([x["claim"],x["conditions"]]),supported=x["supported"],
                                 required=x["required"],independentConflict=x["independentConflict"],
                                 sourceConflict=x["sourceConflict"],conflict=x["conflict"]) for x in result["claimStates"]]
    return result

def capture_relation(db,fence,snapshot,edge_id,*,scope_digest,authorize):
    """Load real single stored managed edge and proof bundle, no inferred edge."""
    if snapshot.owner_fence is not fence or not scope_digest:raise Invalidated("source scope mismatch")
    if db.info.get("compact_anchor_fence") is not fence or db.exec_driver_sql("PRAGMA query_only").scalar()!=1:
        raise Invalidated("relation needs exact readonly transaction")
    fence.check()
    if not surface.has(db,"knowledge_links") or not surface.has(db,"c3_relation_evidence"):
        raise Invalidated("formal relation authority unavailable")
    row=db.execute(text("SELECT * FROM knowledge_links WHERE id=:r"),dict(r=edge_id)).mappings().one_or_none()
    if row is None or row["kind"]=="投影":raise Invalidated("formal managed edge unavailable")
    edge=dict(row)
    if any(not authorize(k) for k in (edge["node"],edge["target"])):raise Invalidated("endpoint denied")
    size=db.scalar(text("SELECT length(CAST(record AS BLOB)) FROM c3_relation_evidence WHERE relation_id=:r"),dict(r=edge_id))
    if size is None or size>MAX_BUNDLE:raise Invalidated("proof bundle unavailable or oversized")
    raw=db.scalar(text("SELECT record FROM c3_relation_evidence WHERE relation_id=:r"),dict(r=edge_id))
    bundle=json.loads(raw)
    if len(bundle["proofs"])>MAX_PROOFS:raise Invalidated("proof count over bounded relation")
    if "relation_aliases" not in db.info:
        db.info["relation_aliases"]=surface.aliases(db)
    aliases=db.info["relation_aliases"]
    ids=snapshot.ids()
    facts=[]
    by_note=defaultdict(list)
    for pid,p in bundle["proofs"].items():
        uid=p["noteId"]
        if uid not in ids or uid in aliases:
            # Only the complete, same-generation corpus can prove absence.
            # No file is opened and no unavailable source contributes evidence.
            facts.append(AnchorFact(pid,c3.digest(p),c3.digest(edge),uid,p["sourceVersion"],
                                    None,False,False,None,scope_digest,fence))
            continue
        if not authorize(uid):raise Invalidated("proof source denied")
        by_note[p["noteId"]].append((edge,pid,p))
    for uid,requests in by_note.items():
        facts.extend(capture_anchors(db,fence.root,fence,ids.get(uid),requests,authorize=authorize,scope_digest=scope_digest,aliases=aliases))
    result=reduce_complete(fence,snapshot,edge,bundle,facts,scope_digest=scope_digest,authorize=authorize,aliases=aliases)
    # Existing effective_links also excludes endpoints whose membership is
    # archived-only. The real helper uses only projection links in this pass.
    if "relation_inactive" not in db.info:
        projections=[dict(r) for r in db.execute(text("SELECT * FROM knowledge_links WHERE kind='投影'")).mappings()]
        db.info["relation_inactive"]=c3._inactive_note_ids(db,projections)
    inactive=db.info["relation_inactive"]
    result["effective"]=result["status"]=="confirmed" and not ({edge["node"],edge["target"]}&inactive)
    subjects=tuple(sorted({edge["node"],edge["target"],*by_note}))
    if any(not authorize(uid) for uid in subjects):raise Invalidated("scope revoked")
    payload=json.dumps(result,ensure_ascii=False,separators=(",",":")).encode()
    if len(payload)>MAX_BUNDLE:raise Invalidated("relation projection over bound")
    fence.check()
    return RelationFact(edge_id,c3.digest(edge),c3.digest(bundle),scope_digest,subjects,payload,fence)
