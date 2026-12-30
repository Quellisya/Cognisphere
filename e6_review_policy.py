"""E6 R12 deterministic review policy — standalone draft, no I/O or authority.

Only the frozen v2 MVP interval, heuristic and priority rules are implemented.
The caller must authenticate actual sources/assessment receipts, persist its
own cycle CAS, preserve history, and enforce E1 scheduling permission. This
module does not call models, award resources, set formal mastery, or write data.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
import math
from uuid import NAMESPACE_URL, uuid5

INTERVALS=(1,3,7,14,30,60,120,180)
VERSION="e6-fixed-review-mvp-v1"
TRUST_TRIAL=((10,80),(30,90),(60,95))
LEGACY_RESULTS={"independent-correct":"\u72ec\u7acb\u6b63\u786e","partial":"\u90e8\u5206\u6b63\u786e",
                "hinted-correct":"\u63d0\u793a\u540e\u6b63\u786e","critical-failure":"\u5173\u952e\u5931\u8d25"}
_LEGACY_TO_RESULT={value:key for key,value in LEGACY_RESULTS.items()}
_MODES={"independent":"independent","\u72ec\u7acb":"independent","hinted":"hinted","\u63d0\u793a\u540e":"hinted",
        "open-book":"open-book","\u5f00\u5377":"open-book","self-assessment":"self-assessment","\u81ea\u8bc4":"self-assessment",
        "skipped":"skipped","skip":"skipped","\u8df3\u8fc7":"skipped"}
_MEASURED={"independent-correct","partial","hinted-correct","critical-failure"}


def _when(value,label="timestamp"):
    try:
        made=datetime.fromisoformat(value) if isinstance(value,str) else value
        if not isinstance(made,datetime) or made.tzinfo is None or made.utcoffset() is None:raise ValueError
        return made.astimezone(timezone.utc)
    except (TypeError,ValueError,OverflowError):raise ValueError(f"{label} must be an aware ISO/datetime instant") from None


def _stage(value):
    if type(value) is not int or value<0 or value>=len(INTERVALS):raise ValueError("Invalid review stage")
    return value


def _key(value,label):
    if not isinstance(value,str) or not value.strip() or len(value)>256:raise ValueError(f"Invalid {label}")
    return value


def _digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf8")).hexdigest()


def _bounded(value,label,default=None):
    if value is None and default is not None:return default
    if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=1:raise ValueError(f"{label} must be between 0 and 1")
    return float(value)


def transition(stage,dueAt,now,assessment=None,mode="independent",intent="scheduled"):
    """Classify a real assessment and compute the next interval, without writes.

    `assessment` is a trusted, source-checked current receipt's structured grade;
    `criticalError` and legacy `critical_error` are accepted only as booleans.
    The caller owns real admission/receipt checks and single-cycle consumption.
    Early or exam-prep practice can have a measured result but never changes the
    actual due cycle, original stage, or eligible retention credit.
    """
    stage=_stage(stage);due=_when(dueAt,"dueAt");at=_when(now,"now");mode=_MODES.get(mode)
    if mode is None or intent not in ("scheduled","early","exam-prep"):raise ValueError("Invalid review mode or intent")
    early=intent!="scheduled" or at<due
    base=dict(policyVersion=VERSION,stage=stage,days=None,dueAt=due.isoformat(),consumesCycle=False,eligibleReward=False,
              independent=False,measured=False,early=early,mode=mode,intent=intent,legacyResult=None)
    def unchanged(result,reason,state="pending",**other):return dict(base,result=result,reason=reason,state=state,**other)
    if mode=="skipped":return unchanged("skipped","no-submitted-measurement","skipped")
    if mode=="self-assessment":return unchanged("self-assessed","independent-assessment-required")
    if not isinstance(assessment,dict):return unchanged("pending","missing-structured-assessment")
    score=assessment.get("score");critical=assessment.get("criticalError",assessment.get("critical_error"))
    if "criticalError" in assessment and "critical_error" in assessment and assessment["criticalError"]!=assessment["critical_error"]:
        return unchanged("pending","conflicting-structured-assessment")
    if type(score) is not int or not 0<=score<=4 or type(critical) is not bool or type(assessment.get("sufficient")) is not bool:
        return unchanged("pending","invalid-structured-assessment")
    if assessment.get("confidence")!="high" or assessment["sufficient"] is not True:
        return unchanged("pending","low-confidence-or-insufficient-evidence")
    independent=mode=="independent"
    if mode=="open-book":return unchanged("open-book","assisted-practice-only","practice-recorded",measured=True)
    if critical or score<2:result="critical-failure";next_stage=0;days=1
    elif score==2:result="partial";next_stage=stage;days=max(1,(INTERVALS[stage]+1)//2)
    elif mode=="hinted":result="hinted-correct";next_stage=max(0,stage-1);days=INTERVALS[next_stage]
    else:result="independent-correct";next_stage=min(stage+1,len(INTERVALS)-1);days=INTERVALS[next_stage]
    measured=dict(result=result,legacyResult=LEGACY_RESULTS[result],measured=True,independent=independent)
    if early:return dict(base,**measured,state="practice-recorded",reason="early-practice-does-not-consume-cycle")
    return dict(base|measured,stage=next_stage,days=days,dueAt=(at+timedelta(days=days)).isoformat(),consumesCycle=True,
                eligibleReward=result=="independent-correct" and independent,state="settled",reason="actual-due-cycle-assessment")


def next_cycle_id(unitId,cycle,dueAt):
    """Stable proposed ID; only an actual saved prior-cycle CAS may create it."""
    return str(uuid5(NAMESPACE_URL,_digest([VERSION,_key(unitId,"unitId"),_key(cycle,"cycle"),_when(dueAt).isoformat()])))


def _receipt(event):
    value=event.get("receiptId")
    if not isinstance(value,str):
        receipt=event.get("evaluationReceipt")
        value=receipt.get("id") if isinstance(receipt,dict) else None
    return value if isinstance(value,str) and value.strip() else None


def _cycle(event):
    value=event.get("cycle",event.get("reviewCycle"))
    return value if isinstance(value,str) and value.strip() else None


def _event_result(event):
    value=event.get("result",event.get("legacyResult"))
    if not isinstance(value,str):return None
    value=_LEGACY_TO_RESULT.get(value,value)
    return value if value in _MEASURED else None


def _event_mode(event,result):
    mode=event.get("mode")
    if isinstance(mode,str):return _MODES.get(mode)
    # Legacy echo_history records encode the actual independent or assisted
    # result; caller supplies authoritative DB history, never browser events.
    if event.get("hinted") is True or result=="hinted-correct":return "hinted"
    if event.get("hinted") is False or result=="independent-correct":return "independent"
    return None


def _day(event):
    value=event.get("local_day",event.get("localDay"))
    if not isinstance(value,str):return None
    try:return date.fromisoformat(value).isoformat()
    except ValueError:return None


def _events(events,unitId=None,*,trusted_only=False):
    """Bounded chronology/dedup of caller-resolved actual review history.

    For new receipts, `verifiedReceipt` is a server-internal annotation, not
    a user/model claim. Legacy records can explain historical memory but do
    not enter the new trust calculation.
    """
    valid=[]
    for index,row in enumerate(events or []):
        if not isinstance(row,dict):continue
        uid=row.get("unitId",row.get("reviewUnitId",row.get("unit")))
        if unitId is not None and uid!=unitId:continue
        result=_event_result(row)
        if result is None or row.get("measured") is False:continue
        mode=_event_mode(row,result)
        if mode!="independent" or row.get("hinted") is True:continue
        if row.get("confidence") not in (None,"high") or row.get("sufficient") is False:continue
        marked_legacy=row.get("legacy") is True and row.get("evaluationReceipt") is None and _receipt(row) is None
        if (row.get("evaluationReceipt") is not None or row.get("verifiedReceipt") is not None) and row.get("verifiedReceipt") is not True and not marked_legacy:continue
        receipt=_receipt(row)
        if trusted_only and (row.get("verifiedReceipt") is not True or not receipt or row.get("confidence")!="high" or row.get("sufficient") is not True):continue
        try:at=_when(row.get("at"),"event at")
        except ValueError:continue
        cycle=_cycle(row);early=row.get("early") is True or row.get("intent") in ("early","exam-prep")
        valid.append((at,index,row,result,receipt,cycle,early))
    valid.sort(key=lambda x:(x[0],x[1]));seen_receipts=set();seen_cycles=set();seen_legacy=set();out=[]
    for at,_,row,result,receipt,cycle,early in valid:
        if receipt and receipt in seen_receipts or cycle and not early and cycle in seen_cycles:continue
        legacy=(row.get("next"),at.isoformat(),result,_day(row))
        if not receipt and (not cycle or early) and legacy in seen_legacy:continue
        if receipt:seen_receipts.add(receipt)
        if cycle and not early:seen_cycles.add(cycle)
        seen_legacy.add(legacy)
        out.append((at,row,result,receipt,cycle,early))
    return out


def memory_state(events,unitId=None):
    """Measured same-unit failure history; age alone never means forgetting."""
    observed=_events(events,unitId);days=set();declined=False;relearn=False;last_success=None;last_result=None
    recent=[];missing_day=False
    for at,row,result,_,_,_ in observed:
        recent.append(result);last_result=result
        if result=="independent-correct":
            last_success=at.isoformat();days.clear();declined=False;relearn=False;missing_day=False
        elif result=="critical-failure":
            declined=True
            local_day=_day(row)
            if local_day:days.add(local_day)
            else:missing_day=True  # cannot establish distinct local dates
            if len(days)>=2:relearn=True
        elif result=="partial":
            # Partial is not a full independent recovery, but it breaks the
            # consecutive *critical* failure streak used for relearning.
            days.clear();missing_day=False
    recent=recent[-3:];failure_count=sum(r!="independent-correct" for r in recent)
    return dict(state="relearn" if relearn else "declined" if declined else "stable" if observed else "not-observed",
                declined=declined,requiresRelearn=relearn,consecutiveFailureDays=sorted(days),failureDayUnknown=missing_day,
                lastIndependentResult=last_result,lastIndependentSuccessAt=last_success,recentIndependentResults=recent,
                recentFailureRatio=failure_count/len(recent) if recent else 0)


def risk_projection(lastSuccessAt,successStage,dueAt,now,events=None,importance=None,dependency=None):
    """Approved heuristic and ranking — never a measured memory probability."""
    at=_when(now,"now");due=_when(dueAt,"dueAt") if dueAt is not None else None;memory=memory_state(events)
    k=_bounded(importance,"importance",0.5);d=_bounded(dependency,"dependency",0.5)
    base=dict(policyVersion=VERSION,heuristic=True,due=due is not None and due<=at,dueAt=due.isoformat() if due else None,
              memory=memory,lastSuccessAt=None,successStage=None,elapsedDays=None,retention=None,risk=None,riskBand="not-recorded",priority=None,
              priorityParts=dict(F=None,K=k,D=d,Eh=memory["recentFailureRatio"]))
    if lastSuccessAt is None:return base
    success=_when(lastSuccessAt,"lastSuccessAt");stage=_stage(successStage)
    days=max(0.0,(at-success).total_seconds()/86400);retention=0.85**(days/INTERVALS[stage])
    risk=0 if retention>=.85 else 1 if retention>=.65 else 2 if retention>=.40 else 3
    f=1.0 if memory["declined"] else 1.0-retention;eh=memory["recentFailureRatio"]
    priority=.45*f+.25*k+.20*d+.10*eh
    return dict(base,lastSuccessAt=success.isoformat(),successStage=stage,elapsedDays=days,retention=retention,risk=risk,
                riskBand=("low","candidate","high","reverify")[risk],priority=priority,priorityParts=dict(F=f,K=k,D=d,Eh=eh))


def select_due(units,budgetMinutes,now):
    """Global due queue selection, not automatic goal/calendar scheduling.

    Real active-goal filtering, per-goal/deadline/rest-day constraints and
    explicit E1 scheduler authority apply later in the domain. A global due
    cycle remains visible even when every linked goal is paused; global unit
    pause is separate. Never consume a cycle merely by creating a queue.
    """
    if type(budgetMinutes) is not int or not 0<=budgetMinutes<=1440:raise ValueError("Invalid explicit daily review budget")
    at=_when(now,"now");by_id=defaultdict(list);unavailable=[]
    for row in units or []:
        if not isinstance(row,dict):continue
        uid=row.get("id",row.get("unitId"));cycle=row.get("cycle",row.get("reviewCycle"))
        try:
            uid=_key(uid,"unitId");cycle=_key(cycle,"cycle");due=_when(row.get("dueAt",row.get("due")),"unit due")
            minutes=row.get("minutes");priority=_bounded(row.get("priority"),"unit priority")
            if type(minutes) is not int or not 1<=minutes<=1440:raise ValueError
            paused=row.get("reviewPaused") is True or row.get("reviewIntent") in ("paused","collect-only","\u4ec5\u6536\u5f55")
            by_id[uid].append((cycle,due,minutes,priority,paused,row))
        except (ValueError,TypeError):unavailable.append(dict(unitId=uid,reason="missing-or-invalid-real-cycle-data"))
    pool=[];future=0;paused_count=0;by_cycle=defaultdict(set)
    for uid,rows in by_id.items():
        signatures={(cycle,due,minutes,priority,paused) for cycle,due,minutes,priority,paused,_ in rows}
        if len(signatures)!=1:
            unavailable.append(dict(unitId=uid,reason="conflicting-current-cycle"));continue
        cycle,due,minutes,priority,paused,row=rows[0];by_cycle[cycle].add(uid)
        pool.append((uid,cycle,due,minutes,priority,paused,row))
    duplicate_cycles={k for k,v in by_cycle.items() if len(v)>1}
    order=[]
    for uid,cycle,due,minutes,priority,paused,row in pool:
        if cycle in duplicate_cycles:
            unavailable.append(dict(unitId=uid,reason="cycle-reused-by-other-unit"));continue
        if paused:paused_count+=1;continue
        if due>at:future+=1;continue
        order.append((uid,cycle,due,minutes,priority,row))
    order.sort(key=lambda x:(-x[4],x[2],x[0]));selected=[];blocked=[];used=0
    for uid,cycle,due,minutes,priority,row in order:
        item=dict(row,id=uid,cycle=cycle,dueAt=due.isoformat(),minutes=minutes,priority=priority)
        if used+minutes>budgetMinutes:blocked.append(dict(item,reason="daily-budget-exhausted"));continue
        selected.append(item);used+=minutes
    return dict(policyVersion=VERSION,budgetMinutes=budgetMinutes,usedMinutes=used,remainingMinutes=budgetMinutes-used,
                selected=selected,blocked=blocked,unavailable=unavailable,dueCount=len(order),futureCount=future,pausedUnitCount=paused_count)


def trust_stats(events):
    """Observed self-assessment accuracy, grouped by exact domain × dimension.

    Only actual source-checked, independently measured, sampled current cycle
    receipts may count. `verifiedReceipt` is an internal annotation from the
    domain's DB receipt validation, never a browser-provided assertion. Legacy,
    hinted, skipped/low confidence and early practice records cannot increase
    trust. The 10/80, 30/90, 60/95 thresholds are trial display bands, not an
    approved autonomous adoption/sampling/reward configuration.
    """
    groups={}
    # Require a real sampled match and stable domain BEFORE deduplicating. An
    # unrelated ordinary review cannot mask a separately recorded sampled row.
    eligible=[]
    for row in events or []:
        if not isinstance(row,dict):continue
        domain=row.get("domainId");dimension=row.get("dimension");prediction=row.get("prediction")
        sampled=row.get("predictionSampled",row.get("sampled"))
        if sampled is None and isinstance(prediction,dict):sampled=prediction.get("sampled")
        if sampled is not True or type(row.get("match")) is not bool or not _cycle(row):continue
        if not isinstance(domain,str) or not domain.strip() or not isinstance(dimension,str) or not dimension.strip():continue
        eligible.append(row)
    for _,row,result,receipt,cycle,early in _events(eligible,trusted_only=True):
        if early:continue
        prediction=row.get("prediction")
        predicted=row.get("predictedIndependent")
        if predicted is None and isinstance(prediction,dict):predicted=prediction.get("independent")
        # A receipt is about the actual answer, not a prediction supplied later.
        # Where the stored prediction is present, recompute the match instead
        # of accepting a contradictory boolean marker.
        match=row["match"]
        if type(predicted) is not bool or match!=(predicted==(result=="independent-correct")):continue
        key=(row["domainId"],row["dimension"])
        stats=groups.setdefault(key,dict(domainId=key[0],dimension=key[1],hits=0,total=0,consecutiveMisses=0,receiptIds=[],cycleIds=[]))
        stats["total"]+=1;stats["hits"]+=int(match);stats["consecutiveMisses"]=0 if match else stats["consecutiveMisses"]+1
        stats["receiptIds"].append(receipt);stats["cycleIds"].append(cycle)
    view=[]
    for key,stats in sorted(groups.items()):
        n=stats["total"];hit=stats["hits"]
        tier=max((i for i,(minimum,percent) in enumerate(TRUST_TRIAL,1) if n>=minimum and 100*hit>=percent*n),default=0)
        view.append(dict(stats,accuracyPercent=100*hit/n if n else None,accuracyExact=dict(numerator=hit,denominator=n) if n else None,
                         suggestedTier=tier,trialOnly=True,provisionalAllowed=False,formalScore=None,eligibleReward=False))
    return view


def provisional_self_assessment(stats,policy=None,*,cycle,now,priorVerified,risk,unitType):
    """Optional *explicitly confirmed* advisory construction-pending policy.

    The trusted domain may pass a user-confirmed version with every numeric
    policy parameter explicitly set. Without that approval, no trial/default
    threshold activates provisional adoption. Even with it, construction is
    pending and only subsequent independent evidence may finalize/reward.
    Sampling is stable per cycle, never a new random draw on page refresh.
    """
    cycle=_key(cycle,"cycle");at=_when(now,"now")
    base=dict(state="pending",constructionPending=False,requiresIndependent=True,sampled=True,formalScore=None,eligibleReward=False,
              policyVersion=None,expiresAt=None,reason="provisional-policy-unconfirmed")
    if not isinstance(policy,dict) or policy.get("confirmed") is not True:return base
    version=_key(policy.get("version"),"provisional policy version")
    def integer(key,minimum,maximum):
        value=policy.get(key)
        if type(value) is not int or not minimum<=value<=maximum:raise ValueError(f"Missing/invalid confirmed {key}")
        return value
    minimum=integer("minimumSamples",1,100_000);accuracy=integer("minimumAccuracy",1,100)
    every=integer("sampleEvery",1,100);misses=integer("maxConsecutiveMisses",1,100_000);pending=integer("pendingDays",1,365)
    low_floor=_bounded(policy.get("lowRiskFloor"),"confirmed low-risk retention floor")
    base.update(policyVersion=version,reason="independent-assessment-required")
    if priorVerified is not True or unitType not in ("ordinary-review","review"):return base
    if risk is None or _bounded(risk,"retention")<low_floor or not isinstance(stats,dict):return base
    total=stats.get("total");hits=stats.get("hits");consecutive=stats.get("consecutiveMisses")
    if not all(type(x) is int and x>=0 for x in (total,hits,consecutive)) or hits>total or total<minimum or 100*hits<accuracy*total or consecutive>=misses:return base
    # Snapshot choice stays stable across reload. This is not a calibrated
    # sampling policy: every parameter is explicit, and even an unselected
    # sample remains pending independent assessment/expiry (no auto-pass).
    sampled=int(_digest([version,cycle])[:16],16)%every==0
    return dict(base,state="construction-pending",constructionPending=True,sampled=sampled,
                expiresAt=(at+timedelta(days=pending)).isoformat(),reason="confirmed-provisional-advice-only")


def variant_question(cycle,criterion,originalQuestion,approvedVariants=None):
    """Stable, exact-criterion practice question; no invented equivalence claim.

    The domain may supply actual approved equivalent variants with exact
    `criterionDigest`, `receiptId`, `confirmed=True` and question. Without
    that source, deterministic independent-application prompts are clearly
    templates, not asserted model-generated or validated equivalent questions.
    """
    cycle=_key(cycle,"cycle")
    if not isinstance(criterion,dict) or not isinstance(criterion.get("dimension"),str) or not isinstance(criterion.get("standard"),str) or not criterion["standard"].strip():raise ValueError("Invalid frozen criterion")
    if not isinstance(originalQuestion,str) or not originalQuestion.strip() or len(originalQuestion)>4000:raise ValueError("Invalid actual original question")
    frozen=dict(dimension=criterion["dimension"],standard=criterion["standard"]);cd=_digest(frozen)
    choices={}
    for v in approvedVariants or []:
        if not isinstance(v,dict) or v.get("confirmed") is not True or v.get("criterionDigest")!=cd:continue
        q=v.get("question");r=v.get("receiptId")
        if isinstance(q,str) and q.strip() and q!=originalQuestion and len(q)<=4000 and isinstance(r,str) and r.strip():choices[(r,q)]=v
    seed=int(_digest([VERSION,cycle,cd,originalQuestion])[:16],16)
    if choices:
        receipt,question=sorted(choices)[seed%len(choices)]
        return dict(variantId=_digest([cycle,cd,receipt,question]),kind="approved-equivalent",question=question,
                    criterionDigest=cd,receiptId=receipt,equivalentVerified=True)
    templates=(
        "\u8bf7\u72ec\u7acb\u4f5c\u7b54\uff1b\u7528\u4e00\u4e2a\u4e0d\u540c\u7684\u5177\u4f53\u793a\u4f8b\u9a8c\u8bc1\u4f60\u7684\u89e3\u91ca\u3002",
        "\u8bf7\u5148\u72ec\u7acb\u56de\u5fc6\uff0c\u518d\u8bf4\u660e\u5173\u952e\u6761\u4ef6\u53d1\u751f\u53d8\u5316\u65f6\u5982\u4f55\u5224\u65ad\u3002",
        "\u8bf7\u4e0d\u4f9d\u8d56\u63d0\u793a\u4f5c\u7b54\uff0c\u7528\u81ea\u5df1\u7684\u8bdd\u548c\u65b0\u60c5\u5883\u8bf4\u660e\u539f\u7406\u3002",
    )
    question=templates[seed%len(templates)]+"\n"+originalQuestion
    return dict(variantId=_digest([cycle,cd,question]),kind="independent-application-template",question=question,
                criterionDigest=cd,receiptId=None,equivalentVerified=False)
