"""R9–R11 exact, side-effect-free mastery/coverage/exploration calculation.

No default rubric or importance weighting is approved by this module. Its inputs
are server-resolved current formal assessments and explicitly confirmed rule
versions. The caller owns authority/receipt validation, rule confirmation,
historical records, and construction eligibility. A measured zero is not missing.
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
import re

MAX_CRITERIA=256
MAX_MEMBERS=100_000
MAX_WEIGHT=1_000_000
STATES={"verified","pending","not-met","needs-evidence","withdrawn"}


def _identifier(value,label):
    if not isinstance(value,str) or not value.strip() or len(value)>256:
        raise ValueError(f"Invalid {label}")
    return value


def _weight(value):
    # Inputs are dimensionless relative weights expressed as positive bounded
    # decimal numbers. Do not use binary floating-point arithmetic or invent
    # core/goal multiplier defaults. The display number is separate from exact.
    if type(value) is bool or not isinstance(value,(int,float,str,Decimal)):
        raise ValueError("Weight must be an explicit positive decimal")
    raw=format(Decimal(str(value)),"f") if isinstance(value,(float,Decimal)) else str(value)
    if re.fullmatch(r"[0-9]{1,7}(?:\.[0-9]{1,6})?",raw) is None:
        raise ValueError("Weight must be a bounded positive decimal")
    parsed=Fraction(raw)
    if parsed<=0 or parsed>MAX_WEIGHT:
        raise ValueError("Weight must be positive and within the supported bound")
    return parsed


def _display(value):
    if value is None:return None
    return value.numerator if value.denominator==1 else float(value)


def _exact(value):
    return None if value is None else dict(numerator=value.numerator,denominator=value.denominator)


def _restore(value):
    if not isinstance(value,dict) or type(value.get("numerator")) is not int or type(value.get("denominator")) is not int or value["denominator"]<=0:
        return None
    result=Fraction(value["numerator"],value["denominator"])
    return result if 0<=result<=100 else None


def _digest(value):
    return sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf8")).hexdigest()


def _hash(value):
    return isinstance(value,str) and re.fullmatch(r"[0-9a-f]{64}",value) is not None


def _reason(value):
    if not isinstance(value,str) or not value.strip() or len(value)>2000:
        raise ValueError("Explicit weight rationale is required")
    return value.strip()


def _ids(values):
    if values is None:return []
    if isinstance(values,(str,bytes,dict)):raise ValueError("Expected a collection of canonical IDs")
    result=set()
    for value in values:
        result.add(_identifier(value,"canonical ID"))
        if len(result)>MAX_MEMBERS:raise ValueError("Member limit exceeded")
    return sorted(result)


def _receipt(value):
    return isinstance(value,str) and bool(value.strip()) and len(value)<=256


def knowledge_score(knowledgeId,ruleVersion,criteria,observations):
    """One canonical node. Incomplete confirmed rubric => no formal percentage.

    `criteria` are confirmed, applicable terms `{criterionId,weight,reason}`.
    `observations` are trusted current records `{criterionId,receiptId,
    evidenceFingerprint,score,maxScore:4,state}`. A valid independent measured
    score may be 0..4; independent *passing* and construction are not implied.
    A browser/model assertion of `state=verified` is not authority; the domain
    resolver must validate the actual E3/E4 receipt and source before invoking.
    """
    _identifier(knowledgeId,"knowledge ID")
    if ruleVersion is None:
        return dict(knowledgeId=knowledgeId,state="pending",value=None,exact=None,ruleVersion=None,ruleDigest=None,
                    items=[],missingCriterionIds=[],evidenceReceiptIds=[],evidenceFingerprints=[],reason="unconfirmed-rule")
    _identifier(ruleVersion,"rule version")
    requirements={}
    for row in criteria or []:
        if not isinstance(row,dict):raise ValueError("Invalid criterion rule")
        key=_identifier(row.get("criterionId"),"criterion ID")
        if key in requirements:raise ValueError("Duplicate criterion in confirmed rule")
        requirements[key]=(_weight(row.get("weight")),_reason(row.get("reason")))
        if len(requirements)>MAX_CRITERIA:raise ValueError("Criterion limit exceeded")
    rule_digest=_digest(dict(knowledgeId=knowledgeId,version=ruleVersion,criteria=[
        dict(criterionId=key,weight=_exact(w),reason=reason) for key,(w,reason) in sorted(requirements.items())]))
    if not requirements:
        return dict(knowledgeId=knowledgeId,state="pending",value=None,exact=None,ruleVersion=ruleVersion,ruleDigest=rule_digest,
                    items=[],missingCriterionIds=[],evidenceReceiptIds=[],evidenceFingerprints=[],reason="empty-confirmed-rule")

    measurements=defaultdict(list)
    uses_receipt=defaultdict(set);uses_fingerprint=defaultdict(set)
    for row in observations or []:
        if not isinstance(row,dict) or not isinstance(row.get("criterionId"),str) or row["criterionId"] not in requirements:continue
        key=row["criterionId"];state=row.get("state")
        # Malformed apparent verification is not a numerical zero or a proof.
        score=row.get("score");scale=row.get("maxScore");receipt=row.get("receiptId");proof=row.get("evidenceFingerprint")
        valid=(state=="verified" and type(score) is int and type(scale) is int and scale==4 and 0<=score<=scale
               and _receipt(receipt) and _hash(proof))
        measurements[key].append((row,valid))
        if valid:
            uses_receipt[receipt].add(key);uses_fingerprint[proof].add(key)
    reused={k for values in list(uses_receipt.values())+list(uses_fingerprint.values()) if len(values)>1 for k in values}

    items=[];missing=[];sum_weight=Fraction(0);total=Fraction(0)
    receipts=[];fingerprints=[]
    for key,(w,reason) in sorted(requirements.items()):
        item=dict(criterionId=key,weight=_display(w),weightExact=_exact(w),reason=reason,state="pending",score=None,maxScore=4,
                  receiptId=None,evidenceFingerprint=None,stateReason="missing-evidence")
        candidates=measurements.get(key,[]);valid=[r for r,ok in candidates if ok]
        # Identical evidence replay is one item. A conflicting score/result or
        # two different still-current proofs require the domain to choose the
        # authoritative current record, not this calculator choosing a maximum.
        signatures={(r["evidenceFingerprint"],r["score"],r["maxScore"]) for r in valid}
        revoked=any(r.get("state") in ("withdrawn","needs-evidence") and any(
            (_receipt(r.get("receiptId")) and r.get("receiptId")==v["receiptId"]) or
            (_hash(r.get("evidenceFingerprint")) and r.get("evidenceFingerprint")==v["evidenceFingerprint"]) for v in valid)
            for r,ok in candidates if not ok)
        malformed=any(r.get("state")=="verified" and not ok for r,ok in candidates)
        if key in reused:item["stateReason"]="same-receipt-or-evidence-used-for-multiple-criteria"
        elif revoked:item["stateReason"]="current-evidence-withdrawn"
        elif malformed:item["stateReason"]="invalid-current-evidence"
        elif len(signatures)>1:item["stateReason"]="ambiguous-current-evidence"
        elif signatures:
            r=min(valid,key=lambda r:r["receiptId"])
            item.update(state="verified",score=r["score"],receiptId=r["receiptId"],evidenceFingerprint=r["evidenceFingerprint"],stateReason="current-assessment")
            # These optional identifiers are source references only, for the
            # caller's evidence archive navigation; no raw answer or prompt.
            if _receipt(r.get("taskId")):item["taskId"]=r["taskId"]
            if type(r.get("criterionIndex")) is int and r["criterionIndex"]>=0:item["criterionIndex"]=r["criterionIndex"]
            if type(r.get("passed")) is bool:item["passed"]=r["passed"]
            receipts.append(r["receiptId"]);fingerprints.append(r["evidenceFingerprint"])
            sum_weight+=w;total+=w*Fraction(100*r["score"],r["maxScore"])
        elif candidates:
            states={r.get("state") for r,_ in candidates if isinstance(r.get("state"),str)}
            item["stateReason"]="current-evidence-withdrawn" if states&{"withdrawn","needs-evidence"} else "not-met" if "not-met" in states else "unverified"
        if item["state"]!="verified":missing.append(key)
        items.append(item)
    result=None if missing or not sum_weight else total/sum_weight
    return dict(knowledgeId=knowledgeId,state="verified" if result is not None else "pending",value=_display(result),exact=_exact(result),
                ruleVersion=ruleVersion,ruleDigest=rule_digest,items=items,missingCriterionIds=missing,evidenceReceiptIds=sorted(set(receipts)),
                evidenceFingerprints=sorted(set(fingerprints)),reason="current-formal-score" if result is not None else "incomplete-or-conflicted-evidence")


def _record_signature(row):
    score=_restore(row.get("exact"))
    receipts=row.get("evidenceReceiptIds");proofs=row.get("evidenceFingerprints")
    valid=(row.get("state")=="verified" and score is not None and _receipt(row.get("ruleVersion")) and _hash(row.get("ruleDigest"))
           and isinstance(receipts,list) and bool(receipts) and all(_receipt(x) for x in receipts)
           and isinstance(proofs,list) and bool(proofs) and all(_hash(x) for x in proofs)
           and len(set(receipts))==len(set(proofs)))
    if not valid:return None
    return score,row["ruleVersion"],row["ruleDigest"],tuple(sorted(set(receipts))),tuple(sorted(set(proofs)))


def aggregate(memberIds,records,weightVersion,weights):
    """R10 canonical verified-only aggregate; never average planet averages.

    Member IDs must be the actual formal scope selected by the domain, never
    candidate IDs or projections. Duplicate identical identities are collapsed.
    An absent approved weight for any currently verified member makes the
    *weighted* number unavailable, without hiding verified coverage or the
    unweighted diagnostic. No approved weights are fabricated here.
    """
    ids=_ids(memberIds);wanted=set(ids)
    if weightVersion is not None:_identifier(weightVersion,"weight version")
    configured={};weight_conflicts=set()
    for row in weights or []:
        if not isinstance(row,dict):raise ValueError("Invalid member-weight entry")
        uid=_identifier(row.get("knowledgeId"),"weight knowledge ID")
        if uid not in wanted:continue
        entry=(_weight(row.get("weight")),_reason(row.get("reason")))
        if uid in configured and configured[uid]!=entry:weight_conflicts.add(uid)
        else:configured[uid]=entry
    weight_digest=None if weightVersion is None else _digest(dict(version=weightVersion,weights=[
        dict(knowledgeId=uid,weight=_exact(w),reason=r) for uid,(w,r) in sorted(configured.items()) if uid not in weight_conflicts],
        conflictingIds=sorted(weight_conflicts)))

    observed=defaultdict(list)
    for row in records or []:
        if isinstance(row,dict) and isinstance(row.get("knowledgeId"),str) and row["knowledgeId"] in wanted:observed[row["knowledgeId"]].append(row)
    selected={};reasons={};receipt_used=defaultdict(set);proof_used=defaultdict(set)
    for uid in ids:
        candidates=observed.get(uid,[])
        signs={_record_signature(r) for r in candidates}
        if not candidates:reasons[uid]="unverified"
        elif len(signs)>1:reasons[uid]="conflicting-canonical-records"
        elif signs=={None}:reasons[uid]="invalid-current-score" if any(r.get("state")=="verified" for r in candidates) else "unverified"
        else:
            sign=next(iter(signs));selected[uid]=sign
            for r in sign[3]:receipt_used[r].add(uid)
            for p in sign[4]:proof_used[p].add(uid)
    duplicate_receipts={k for k,v in receipt_used.items() if len(v)>1}
    duplicate_proofs={k for k,v in proof_used.items() if len(v)>1}
    conflict_nodes=set().union(*(receipt_used[k] for k in duplicate_receipts),*(proof_used[k] for k in duplicate_proofs))
    for uid in conflict_nodes:
        selected.pop(uid,None);reasons[uid]="same-receipt-or-evidence-used-for-multiple-knowledge"

    members=[];missing_weights=[];total=Fraction(0);weight_total=Fraction(0);ordinary_total=Fraction(0)
    for uid in ids:
        valid=selected.get(uid);entry=configured.get(uid) if weightVersion is not None and uid not in weight_conflicts else None
        score=valid[0] if valid else None
        member=dict(knowledgeId=uid,state="verified" if valid else "pending",value=_display(score),exact=_exact(score),
                    weight=_display(entry[0]) if entry else None,weightExact=_exact(entry[0]) if entry else None,weightReason=entry[1] if entry else None,
                    ruleVersion=valid[1] if valid else None,ruleDigest=valid[2] if valid else None,evidenceReceiptIds=list(valid[3]) if valid else [],
                    reason="current-formal-score" if valid else reasons[uid])
        if valid:
            ordinary_total+=score
            if not entry:missing_weights.append(uid)
            else:total+=entry[0]*score;weight_total+=entry[0]
        members.append(member)
    verified=len(selected);count=len(ids)
    ordinary=ordinary_total/verified if verified else None
    mastery=total/weight_total if verified and not missing_weights and weight_total else None
    coverage=Fraction(100*verified,count) if count else None
    return dict(mastery=_display(mastery),masteryExact=_exact(mastery),ordinary=_display(ordinary),ordinaryExact=_exact(ordinary),
                verifiedCount=verified,pendingCount=count-verified,totalCount=count,coveragePercent=_display(coverage),coverageExact=_exact(coverage),
                weightVersion=weightVersion,weightDigest=weight_digest,missingWeightIds=missing_weights,conflictingWeightIds=sorted(weight_conflicts),
                conflictingKnowledgeIds=sorted(uid for uid,why in reasons.items() if why!="unverified"),duplicateReceiptIds=sorted(duplicate_receipts),members=members)


def exploration(confirmedPlannedIds,formalCollectedIds):
    """R11 actual confirmed stage members intersect actual formal collection.

    Candidates, another stage or unconfirmed previews must not modify the
    caller's confirmed member set. A domain-confirmed append changes precisely
    that set; this function neither confirms nor writes anything.
    """
    ids=_ids(confirmedPlannedIds);collected=set(_ids(formalCollectedIds))
    captured=[uid for uid in ids if uid in collected];count=len(ids)
    value=Fraction(100*len(captured),count) if count else None
    return dict(state="confirmed" if count else "unplanned",plannedCount=count,collectedCount=len(captured),percent=_display(value),exact=_exact(value),memberIds=ids,capturedIds=captured)
