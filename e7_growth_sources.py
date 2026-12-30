"""E7 verified resource source projection. No reward, DP or evidence writes."""
from datetime import datetime,timezone
from fractions import Fraction
from math import isclose
import json
from sqlalchemy import text
import c3_changes as c3
import contributions
import e4_projects as e4
import e5_progress as e5
import echoes
import library_api as library
import surface_layout as surface
import verification

KINDS={"E","M","R","C"}
def stamp(v):
    try:
        x=datetime.fromisoformat(v)
        return x.astimezone(timezone.utc) if x.tzinfo else None
    except (TypeError,ValueError):return None

def exact(value):
    q=value if isinstance(value,Fraction) else Fraction(str(value))
    return dict(numerator=q.numerator,denominator=q.denominator)

def digest(*value):return c3.digest(value)

def ready(db,table):return surface.has(db,table)

def history_rows(db):
    if not ready(db,"contributions"):return []
    return [dict(id=k,**json.loads(raw)) for k,raw in db.execute(text("SELECT id,event FROM contributions ORDER BY rowid"))]

def effective_events(rows):
    replaced={e["correction"]["original"] for e in rows if isinstance(e.get("correction"),dict) and e["correction"].get("original")}
    return [e for e in rows if e["id"] not in replaced]

def original_event(e,index):
    used=set();row=e
    while isinstance(row.get("correction"),dict):
        previous=row["correction"].get("original")
        if previous in used or previous not in index:return None
        used.add(previous);row=index[previous]
    return row

def entity_index(db,ctx):
    all_plots={p["knowledgeId"]:p for p in surface.rows(db)}
    by_note=surface.primary_index(list(all_plots.values()),ctx["aliases"])
    return all_plots,by_note

def canonical(uid,plots,by_note,ctx):
    uid=surface.resolve(uid or "",ctx["aliases"])
    plot=plots.get(uid) or by_note.get(uid)
    return plot["knowledgeId"] if plot else None

def planet_at(db,kid,earned_at,frozen_planet=None):
    """A recorded historical location, never an inferred current location."""
    if frozen_planet:return frozen_planet
    if not ready(db,surface.HISTORY) or not stamp(earned_at):return None
    rows=list(db.execute(text(f"SELECT at,before,after FROM {surface.HISTORY} WHERE knowledge_id=:k ORDER BY seq"),dict(k=kid)))
    for at,old,new in reversed(rows):
        if stamp(at) and stamp(at)<=stamp(earned_at):
            return json.loads(new).get("planetId")
    return None

def galaxy_at(db,ctx,planet,earned_at):
    if not planet or not stamp(earned_at):return None
    sky={k:dict(v) for k,v in ctx["sky"].items()}
    # Reverse recorded structural changes after the earned timestamp. This is
    # important when a known planet moved after the verified work was done.
    if ready(db,"chronicle_changes"):
        for at,k,old in db.execute(text("SELECT at,object_id,old FROM chronicle_changes WHERE kind='sky' ORDER BY seq DESC")):
            if stamp(at) and stamp(at)>stamp(earned_at):
                prior=json.loads(old)
                if prior is None:sky.pop(k,None)
                else:sky[k]=prior
    seen=set();uid=planet
    while uid and uid not in seen and uid in sky:
        seen.add(uid);body=sky[uid]
        if body.get("kind")=="星系":return uid
        uid=body.get("parent")
    return None

def location(db,ctx,kid,earned_at,frozen=None):
    p=planet_at(db,kid,earned_at,frozen);g=galaxy_at(db,ctx,p,earned_at)
    return dict(planetId=p,galaxyId=g,attribution="recorded-original" if g else "unrecorded")

def task_rows(db):
    if not ready(db,"cognitive_tasks") or not ready(db,"verification"):return {}
    return {uid:(json.loads(task),json.loads(state)) for uid,task,state in db.execute(text(
        "SELECT t.id,t.snapshot,v.state FROM cognitive_tasks t JOIN verification v ON t.id=v.task ORDER BY t.id"))}

def proof(db,uid,task,h):
    x=e5.observation(db,uid,task,h)
    return x if x and stamp(x.get("at")) else None

def independent_pass(db,uid,task,h):
    p=proof(db,uid,task,h)
    return p if p and p.get("passed") else None

def selected_proofs(db,uid,task,history):
    result={}
    for h in history:
        p=proof(db,uid,task,h)
        if p:
            ix=p["criterionIndex"]
            if ix not in result or stamp(p["at"])>stamp(result[ix]["at"]):result[ix]=p
    return result

def valid_appeal(db,uid,task,state,at=None):
    result=[]
    for current in state.get("history",[]):
        prior=[]
        for h in [*current.get("versions",[]),current]:
            p=proof(db,uid,task,h)
            if not p:continue
            r=h.get("evaluationReceipt",{})
            raw=db.scalar(text("SELECT record FROM e3_evaluation_attempts WHERE task=:t AND attempt_id=:a AND status='accepted'"),
                dict(t=uid,a=r.get("attemptId"))) if ready(db,"e3_evaluation_attempts") else None
            if raw and json.loads(raw).get("phase")=="appeal" and prior and (at is None or p["at"]==at):result.append(p)
            prior.append(p)
    return max(result,key=lambda x:stamp(x["at"])) if result else None

def correction_chain(db,uid,task,state,ev,index):
    chain=[];seen=set();row=ev
    while isinstance(row.get("correction"),dict):
        c=row["correction"];old=c.get("original")
        if old in seen or old not in index:break
        p=valid_appeal(db,uid,task,state,c.get("at"))
        if not p or c.get("approver")!="工作区用户":break
        chain.append(dict(priorEventId=old,currentEventId=row["id"],receiptId=p["receiptId"],at=p["at"]))
        seen.add(old);row=index[old]
    return list(reversed(chain))


def safe_pending(kind,reason,source_event=None,ids=None):
    return dict(kind=kind,reason=reason,sourceEventId=source_event,canonicalIds=ids or [])

def authority(kind,ids,receipts,source_event,**fields):
    receipts=sorted(set(r for r in receipts if r))
    body=dict(receiptIds=receipts,sourceEventId=source_event,**fields)
    body["sourceDigest"]=digest(kind,ids,body)
    return body

def row(kind,sub,basis,ids,source_id,lineage,auth,earned,raw,classification,loc,current=True,correction=None,semantic=None):
    return dict(sourceId=source_id,lineageId=lineage,kind=kind,subKind=sub,basis=basis,
        canonicalIds=list(ids),authority=auth,earnedAt=earned,rawExact=exact(raw),classification=classification,
        currentValid=bool(current),correction=correction,semanticFingerprint=semantic or digest(kind,ids,auth["sourceDigest"]),
        sourceUnitId=semantic or digest(kind,ids,auth["sourceDigest"]),**loc)

def m_sources(db,ctx,events,all_rows,tasks,plots,by_note,pending):
    out=[];index={e["id"]:e for e in all_rows}
    for ev in events:
        if ev.get("kind")!="M":continue
        uid=ev.get("task",ev.get("id"));pair=tasks.get(uid);orig=original_event(ev,index)
        if not pair or not orig:
            pending.append(safe_pending("M","缺少实际任务或贡献版本链",ev["id"]));continue
        task,state=pair;kid=canonical(task.get("body_id"),plots,by_note,ctx)
        if not kid:
            pending.append(safe_pending("M","已核验任务尚无稳定正式知识归属",ev["id"]));continue
        if canonical(ev.get("body_id"),plots,by_note,ctx)!=kid or task.get("difficulty") not in contributions.BASE:
            pending.append(safe_pending("M","贡献与冻结任务身份不匹配",ev["id"],[kid]));continue
        item=None;eligible=state;classification="new";sub="mastery";frozen=None;project_credit={}
        if task.get("e4Project"):
            project,item=e4.bound(db,uid)
            if not project or not item or item.get("classification")!="new" or item.get("knowledgeId")!=kid or item.get("kind")=="relation":
                pending.append(safe_pending("M","项目非已确认新增个人成果",ev["id"],[kid]));continue
            credit=db.execute(text(f"SELECT unit,item_id,receipt_id FROM {e4.CREDIT} WHERE task=:t"),dict(t=uid)).first() if ready(db,e4.CREDIT) else None
            unit=c3.digest([item["canonicalEntity"],item["kind"],item["criterion"]["dimension"]])
            # E4 apply_result allocates the first credit and calls mastery with
            # the same chosen eligible grade's at; the original event retains
            # that instant through later corrections. Authenticate the grade
            # against both the E3 accepted attempt and E4's own independent
            # evidence verifier. A later valid receipt is not the first one.
            original_receipts=set()
            for h in state.get("history",[]):
                for graded in [*h.get("versions",[]),h]:
                    p=independent_pass(db,uid,task,graded)
                    if not p or graded.get("at")!=orig.get("at") or not e4.independent(graded):continue
                    accepted=e4.accepted(db,uid,graded)
                    if accepted and accepted.get("id")==p["receiptId"]:
                        original_receipts.add(p["receiptId"])
            if not credit or credit[0]!=unit or credit[1]!=item["id"] or original_receipts!={credit[2]}:
                pending.append(safe_pending("M","项目尚无真实首次贡献分配",ev["id"],[kid]));continue
            project_credit=dict(projectCreditUnit=credit[0],projectCreditReceiptId=credit[2])
            eligible=e4.eligible_history(db,uid,task,state);sub="practice" if item["kind"]=="practice" else "mastery";frozen=item.get("planetId")
        current=selected_proofs(db,uid,task,eligible.get("history",[]) if eligible else [])
        criteria=task.get("criteria",[]);distinct=list(dict.fromkeys(c["dimension"] for c in criteria))
        dims=orig.get("dimensions",[]);earned=orig.get("at")
        if not criteria or not dims or len(set(dims))!=len(dims) or not set(dims)<=set(distinct) or not stamp(earned):
            pending.append(safe_pending("M","没有首次新增的实际认知维度",ev["id"],[kid]));continue
        base=contributions.BASE[task["difficulty"]]
        try:
            raw=Fraction(str(ev["raw"]))
            all_pass=all(i in current and current[i]["passed"] for i in range(len(criteria)))
            quality=sum(current[i]["score"] for i in range(len(criteria)))/(4*len(criteria)) if all_pass else 0
            growth=len(dims)/len(distinct)
            consistent=(raw>=0 and isclose(float(ev["base"]),base,rel_tol=0,abs_tol=1e-12) and
                isclose(float(ev["quality"]),quality,rel_tol=0,abs_tol=1e-12) and
                isclose(float(ev["growth"]),growth,rel_tol=0,abs_tol=1e-12) and
                isclose(float(raw),base*quality*growth,rel_tol=0,abs_tol=1e-12))
        except (ValueError,TypeError,KeyError,ZeroDivisionError,OverflowError):consistent=False;all_pass=False;raw=Fraction(0)
        correction=None
        if ev.get("correction"):
            cp=valid_appeal(db,uid,task,state,ev["correction"].get("at"))
            if cp and ev.get("correction",{}).get("approver")=="工作区用户":
                correction=dict(verified=True,at=cp["at"],receiptId=cp["receiptId"],chain=correction_chain(db,uid,task,state,ev,index))
            else:
                pending.append(safe_pending("M","旧修订无实际独立复评回执，不自动入账",ev["id"],[kid]));continue
        if not consistent or (not all_pass and not correction):
            pending.append(safe_pending("M","当前成果依据待补或与现有贡献不一致",ev["id"],[kid]));continue
        for dim in dims:
            receipts=[p["receiptId"] for i,p in current.items() if criteria[i]["dimension"]==dim]
            if not receipts and not correction:continue
            source_id=digest("e7-M",ev["id"],dim);lineage=digest("e7-lineage","new","M",kid,dim)
            c=dict(correction,priorSourceId=digest("e7-M",ev["correction"]["original"],dim),priorEventId=ev["correction"]["original"],
                currentEventId=ev["id"],originalEventId=orig["id"],ancestorSourceIds=[digest("e7-M",x["priorEventId"],dim) for x in correction["chain"]],
                recovery=bool(all_pass and raw>Fraction(str(index[ev["correction"]["original"]]["raw"])))) if correction else None
            proof_ids=[p["receiptId"] for p in current.values() if p.get("passed")]
            auth=authority("M",[kid],proof_ids+(receipts or [])+([c["receiptId"]] if c else []),ev["id"],
                taskId=uid,dimension=dim,originalEventId=orig["id"],projectItemId=item["id"] if item else None,
                ruleBasis="existing-dp-v1-raw",criteriaDigest=c3.digest(criteria),**project_credit)
            semantic=(digest("M",[kid],dim,item.get("conclusionKey"),item.get("conditions"),sorted(item.get("frozenRoots",[]))) if item else
                digest("M",kid,dim,contributions.key(task.get("evidence","")),contributions.key(task.get("output","")),
                [criteria[i]["standard"] for i in range(len(criteria)) if criteria[i]["dimension"]==dim]))
            out.append(row("M",sub,"dp-v1-raw",[kid],source_id,lineage,auth,earned,raw/len(dims),"new",
                location(db,ctx,kid,earned,frozen),all_pass,c,semantic))
    return out

def relationship(db,ctx,item,plots,by_note,edges,earned):
    rid=item.get("relationId");edge=edges.get(rid)
    if not edge or edge["kind"]=="投影":return None
    a=canonical(edge["node"],plots,by_note,ctx);b=canonical(edge["target"],plots,by_note,ctx)
    if a!=item.get("knowledgeId") or b!=item.get("relatedKnowledgeId") or not a or not b or a==b:return None
    # The actual cross-domain qualification is from the assessed time,
    # not from a subsequent reclassification/migration of either endpoint.
    pa=planet_at(db,a,earned);pb=planet_at(db,b,earned)
    ga=galaxy_at(db,ctx,pa,earned);gb=galaxy_at(db,ctx,pb,earned)
    if not ga or not gb or ga==gb:return None
    return a,b,rid,ga,gb

def project_sources(db,ctx,tasks,plots,by_note,events,pending):
    out=[];edges={e["id"]:e for e in c3.effective_links(db,ctx["records"],aliases=set(ctx["aliases"])) if e["kind"]!="投影"}
    old_links={e["link"] for e in events if e.get("kind") in ("E","C") and e.get("link") and e.get("raw",0)>0}
    project_rows=[];migration=[]
    for uid,(task,state) in tasks.items():
        if not task.get("e4Project"):continue
        project,item=e4.bound(db,uid)
        if not project or not item or not item.get("knowledgeId") or item["knowledgeId"] not in plots:continue
        binding=e4.binding(db,project["id"],item)
        status,chosen=e4.assessment(db,uid,state,item,binding)
        p=proof(db,uid,task,chosen[0]) if chosen else None
        project_rows.append((uid,task,state,item,status,chosen,p,binding))
        if item["kind"]=="practice" and item["criterion"]["dimension"]=="迁移" and item["classification"]=="new" and status=="verified" and p and p["passed"]:
            migration.append(item)
    for uid,task,state,item,status,chosen,p,binding in project_rows:
        cls=item.get("classification");kid=item["knowledgeId"];relation=item["kind"]=="relation"
        if cls=="uncertain":
            pending.append(safe_pending("C" if relation else "M","历史/新增分类待确认",item["id"],[kid]));continue
        if not relation and cls!="historical":continue
        if cls not in ("new","historical"):continue
        if not p:
            pending.append(safe_pending("C" if relation else "M","项目实际独立证据待补",item["id"],[kid]));continue
        correction=valid_appeal(db,uid,task,state,p["at"]) if status in ("verified","not-met") else None
        if not (status=="verified" and p["passed"]) and not correction:
            pending.append(safe_pending("C" if relation else "M","项目原始证据待补，不新增奖励",item["id"],[kid]));continue
        earlier=[v["at"] for v in chosen[0].get("versions",[]) if v.get("passed") and stamp(v.get("at")) and proof(db,uid,task,v)] if correction else []
        original=min([p["at"],*earlier],key=stamp)
        earned=max((x for x in (original,item.get("attachedAt")) if stamp(x)),key=stamp)
        if relation:
            link=relationship(db,ctx,item,plots,by_note,edges,earned)
            if not link:
                pending.append(safe_pending("C","尚无有效、独立、跨星系的正式关系",item["id"],[kid]));continue
            a,b,rid,ga,gb=link
            if rid in old_links or any(m.get("conclusionKey")==item.get("conclusionKey") and m.get("conditions")==item.get("conditions")
                  and set(m.get("frozenRoots",[]))&set(item.get("frozenRoots",[])) for m in migration):
                pending.append(safe_pending("C","该关系与先前探索/跨域或迁移贡献重叠，待独立区分",item["id"],[a,b]));continue
            ids=[a,b,rid];kind="C";sub="connection";dim="relation"
        else:
            ids=[kid];kind="M";sub="practice" if item["kind"]=="practice" else "mastery";dim=item["criterion"]["dimension"]
        basis="verified-historical-unit-count" if cls=="historical" else "qualified-relation-count"
        source_id=digest("e7-project",item["id"],p["receiptId"])
        lineage=digest("e7-lineage",cls,kind,ids if relation else [kid,dim])
        c=dict(verified=True,at=correction["at"],receiptId=correction["receiptId"],
            priorSourceId=digest("e7-project",item["id"],next((x["evaluationReceipt"]["id"] for x in reversed(chosen[0].get("versions",[])) if x.get("evaluationReceipt")),p["receiptId"])),
            recovery=bool(status=="verified" and p["passed"] and any(v.get("passed") is False for v in chosen[0].get("versions",[])))) if correction else None
        auth=authority(kind,ids,[p["receiptId"]],item["id"],taskId=uid,projectItemId=item["id"],relationId=item.get("relationId"),
            dimension=dim,sourceBinding=item.get("sourceBinding"),criterionDigest=c3.digest(item["criterion"]),qualificationBasis=basis)
        loc=location(db,ctx,kid,earned,item.get("planetId"))
        if relation:loc.update(galaxyId=ga,otherGalaxyId=gb,attribution="recorded-original")
        semantic=digest("C",ids) if relation else digest(kind,ids,dim,item.get("conclusionKey"),item.get("conditions"),sorted(item.get("frozenRoots",[])))
        out.append(row(kind,sub,basis,ids,source_id,lineage,auth,earned,1 if p["passed"] and status=="verified" else 0,
            cls,loc,p["passed"] and status=="verified",c,semantic))
    return out
def r_sources(db,ctx,events,plots,by_note,pending):
    out=[]
    for ev in events:
        if ev.get("kind")!="R":continue
        if not ready(db,"echo_history") or not ev.get("cycle") or ev["id"]!=ev["cycle"]:
            pending.append(safe_pending("R","旧复习记录缺少真实当前周期",ev["id"]));continue
        result=db.execute(text("SELECT unit,evidence FROM echo_history WHERE cycle=:c"),dict(c=ev["cycle"])).first()
        if not result:
            pending.append(safe_pending("R","复习周期依据已失效",ev["id"]));continue
        old,event=result[0],json.loads(result[1]);kid=canonical(ev.get("body_id"),plots,by_note,ctx)
        auth_ok=(event.get("consumesCycle") is True and event.get("rewardEligible") is True and event.get("rewardRecorded") is True
            and event.get("mode")=="独立" and event.get("result")=="独立正确" and event.get("confidence")=="high"
            and event.get("sufficient") is True and event.get("critical_error") is False
            and event.get("score") in (3,4) and event.get("at")==ev.get("at") and event.get("unitId")==ev.get("unit")==old
            and isinstance(event.get("evaluationReceipt"),dict) and echoes.receipt_valid(db,event))
        if not auth_ok or not kid:
            pending.append(safe_pending("R","旧复习或原始回执/正式归属待补，不新增资源",ev["id"],[kid] if kid else []));continue
        try:
            raw=Fraction(str(ev["raw"]));base=Fraction(str(ev["base"]))
            consistent=raw==base and raw in {Fraction(1,4),Fraction(2,5),Fraction(1,2),Fraction(3,4)}
        except (TypeError,ValueError,ZeroDivisionError,KeyError):consistent=False
        if not consistent:
            pending.append(safe_pending("R","复习贡献不符合现有已确认单位",ev["id"],[kid]));continue
        receipt=event["evaluationReceipt"];cycle=ev["cycle"];earned=ev["at"]
        ids=[kid]+([event["revival"]["relationId"]] if isinstance(event.get("revival"),dict) and event["revival"].get("relationId") else [])
        auth=authority("R",ids,[receipt["id"]],ev["id"],cycle=cycle,unitId=old,
            attemptId=receipt["attemptId"],resultDigest=receipt["resultDigest"],dimension=event.get("dimension"))
        source_id=digest("e7-R",cycle);lineage=digest("e7-lineage","new","R",cycle)
        out.append(row("R","retention","dp-v1-raw",ids,source_id,lineage,auth,earned,raw,"new",
            location(db,ctx,kid,earned),True,None,digest("R",cycle)))
    return out

def collect(db,ctx):
    """Read-only proof projection; pending/legacy rows never confer authority."""
    plots,by_note=entity_index(db,ctx);events_all=history_rows(db);events=effective_events(events_all)
    tasks=task_rows(db);pending=[]
    raw=m_sources(db,ctx,events,events_all,tasks,plots,by_note,pending)
    raw+=project_sources(db,ctx,tasks,plots,by_note,events,pending)
    raw+=r_sources(db,ctx,events,plots,by_note,pending)
    for e in events:
        if e.get("kind") in ("E","C"):
            pending.append(safe_pending(e["kind"],"旧贡献记录独立保留，暂无现代结构化证据用于新资源",e["id"]))
    groups={}
    for r in sorted(raw,key=lambda r:(stamp(r["earnedAt"]),r["sourceId"])):
        groups.setdefault(r["lineageId"],[]).append(r)
    sources=[]
    for key,group in groups.items():
        first=group[0]
        # Several historical independent sources can support the same canonical
        # dimension. It is still one initial entitlement, not multiple units.
        if first["classification"]=="historical":
            first=next((x for x in group if x["currentValid"]),first)
        sources.append(first)
        for duplicate in group:
            if duplicate["sourceId"]!=first["sourceId"]:
                pending.append(safe_pending(duplicate["kind"],"同一规范成果身份已计一次，其他来源只作为证据",duplicate["authority"]["sourceEventId"],duplicate["canonicalIds"]))
    chosen=[];seen={}
    for r in sorted(sources,key=lambda r:(stamp(r["earnedAt"]),r["sourceId"])):
        old=seen.get(r["semanticFingerprint"])
        if old and old["classification"]!=r["classification"]:
            pending.append(safe_pending(r["kind"],"相同原始成果不能同时作为新增与历史结算",r["authority"]["sourceEventId"],r["canonicalIds"]))
            continue
        seen[r["semanticFingerprint"]]=r;chosen.append(r)
    # No original notes, answer text, raw evidence, provider settings or paths.
    pending.sort(key=lambda x:(x["kind"],x.get("sourceEventId") or "",x["reason"]))
    verified=[dict(lineageId=r["lineageId"],sourceId=r["sourceId"],sourceUnitId=r["sourceUnitId"],classification=r["classification"],kind=r["kind"],
        rawExact=r["rawExact"],earnedAt=r["earnedAt"],correction=r["correction"]) for r in chosen if r.get("correction",{} ) and r["correction"].get("verified")]
    return dict(sources=chosen,pending=pending,verifiedCorrections=verified,fingerprint=digest(chosen,pending))

def current_metrics(db,ctx,scope_id="universe",*,projection=None,links=None,units=None):
    """Independent real evidence metrics for city/knowledge growth; no invented index."""
    if projection is None:projection=e5.projections(db,ctx,e5.state(db),scope_id)
    rows=projection["knowledgeRows"];ids={r["knowledgeId"] for r in rows};plots,by_note=entity_index(db,ctx)
    if links is None:links=c3.effective_links(db,ctx["records"],aliases=set(ctx["aliases"]))
    confirmed={e["id"]:e for e in links if e["kind"]!="投影"};relations={k:set() for k in ids}
    for rid,e in confirmed.items():
        a,b=canonical(e["node"],plots,by_note,ctx),canonical(e["target"],plots,by_note,ctx)
        if a in ids:relations[a].add(rid)
        if b in ids:relations[b].add(rid)
    retention={k:set() for k in ids}
    if ready(db,"echo_history"):
        # Include actual qualifying practice/assessment credit as a completed
        # due memory cycle, but not as a second resource reward or practice.
        for cycle,raw in db.execute(text("SELECT cycle,evidence FROM echo_history ORDER BY seq")):
            e=json.loads(raw)
            if e.get("result")!="独立正确":continue
            valid=bool(e.get("evaluationReceipt") and e.get("consumesCycle") and echoes.receipt_valid(db,e)) or bool(
                e.get("sourceReceipt") and echoes.task_credit_valid(db,e))
            if not valid:continue
            unit_id=e.get("unitId")
            # E6 accepted receipt has explicit direct knowledge in revival.
            direct=(e.get("revival") or {}).get("directKnowledgeIds",[])
            for k in direct:
                if k in retention:retention[k].add(cycle)
            if not direct and e.get("sourceReceipt"):
                ref=e["sourceReceipt"].get("taskId")
                raw_task=db.scalar(text("SELECT snapshot FROM cognitive_tasks WHERE id=:i"),dict(i=ref))
                if raw_task:
                    k=canonical(json.loads(raw_task).get("body_id"),plots,by_note,ctx)
                    if k in retention:retention[k].add(cycle)
    review_units={}
    for u in (echoes.units(db,readonly=True) if units is None else units).values():
        k=u.get("knowledgeId")
        if k in ids and not u.get("relationId"):
            old=review_units.get(k)
            if old is None or u["due"]<old["due"]:review_units[k]=u
    knowledge=[];total_practice=set();total_retention=set();total_relation=set()
    for r in rows:
        kid=r["knowledgeId"];practices={x["receiptId"] for x in r.get("localPractices",[]) if x.get("receiptId")}
        total_practice.update(practices);total_retention.update(retention[kid]);total_relation.update(relations[kid])
        missing=next((c for c in r.get("availableCriteria",[]) if c.get("passed") is not True and c.get("taskId")),None)
        review=review_units.get(kid);stage_target=dict(taskId=missing["taskId"],criterionIndex=missing["criterionIndex"]) if missing else None
        knowledge.append(dict(knowledgeId=kid,plotId=r["plotId"],noteId=r["noteId"],title=r["title"],planetId=r["planetId"],planetIds=r.get("planetIds",[]),
            districtId=plots[kid].get("districtId") if kid in plots else None,weight=r.get("weight"),nextVerification=stage_target,
            nextReviewUnitId=review["id"] if review else None,localPractices=r.get("localPractices",[]),
            stage=r["stage"],historicalStage=r["historicalStage"],currentState=r["currentState"],mastery=r.get("exact"),
            practiceCount=len(practices),retentionCount=len(retention[kid]),confirmedRelationCount=len(relations[kid]),
            practiceReceiptIds=sorted(practices),reviewCycleIds=sorted(retention[kid]),relationIds=sorted(relations[kid]),
            stageMissingReason=r.get("stageMissingReason"),nextStageThreshold=r.get("nextStageThreshold"),review=r.get("review")))
    approved=e5.state(db).get("stageRule")
    return dict(scopeId=scope_id,metrics=dict(collected=len(ids),completedBuildings=sum(r["stage"]>=2 for r in rows) if approved else None,
        pendingBuildings=sum(r["stage"]==0 and r["currentState"]=="pending" for r in rows),constructionBuildings=sum(r["stage"]==1 for r in rows),
        historicalBuildings=sum(r["historicalStage"]>=2 for r in rows),upgradedBuildings=sum(r["stage"]>=3 for r in rows) if approved else None,
        districtCount=len({(r["planetId"],plots[r["knowledgeId"]].get("districtId")) for r in rows if plots[r["knowledgeId"]].get("districtId")}),
        sourceMissingCount=sum(r["currentState"]=="source-missing" for r in rows),practiceCount=len(total_practice),
        retentionCount=len(total_retention),confirmedRelationCount=len(total_relation),weightedMastery=projection["mastery"]["exact"]),
        knowledge=knowledge,stageRuleVersion=approved.get("version") if approved else None)
