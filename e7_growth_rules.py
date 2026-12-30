"""E7 owner-confirmed economy/civilization rules with actual preview and CAS."""
from contextlib import contextmanager
from datetime import datetime,timezone
from fractions import Fraction
from threading import RLock
from time import monotonic
from uuid import uuid4
import json
import re
from fastapi import APIRouter,Depends,Header,HTTPException,Request as HttpRequest
from pydantic import BaseModel,ConfigDict,Field
from sqlalchemy import text
import c3_changes as c3
import e7_economy_policy as calc
import e7_growth_sources as sources
import guide_api
import library_api as library
import notes
import surface_layout as surface

RULES="e7_growth_rules"
ACTIONS="e7_growth_rule_actions"
LOCK=RLock()
PREVIEWS={}
CATALOG_OPTIONS=(
    dict(appearanceKey="aurora-trim",kind="style",label="极光装饰线"),
    dict(appearanceKey="star-beacon",kind="entity",label="星光信标"),
)
COUNT_METRICS=("collected","completedBuildings","practiceCount","retentionCount","confirmedRelationCount")
PROSP_METRICS=("mastery","practiceCount","retentionCount","confirmedRelationCount")

class Scoped(BaseModel):
    model_config=ConfigDict(strict=True,extra="forbid")
    path:str
    expectedProfileInstanceId:str|None=None
class Preview(Scoped):
    revision:int=Field(ge=0)
    draft:dict
class Confirm(Scoped):
    revision:int=Field(ge=0)
    previewToken:str=Field(min_length=1,max_length=128)
    requestKey:str=Field(min_length=1,max_length=128)

def need(condition,status,detail):
    if not condition:raise HTTPException(status,detail)
def now():return datetime.now(timezone.utc)
def schema(db):
    db.execute(text(f"CREATE TABLE IF NOT EXISTS {RULES}(revision INTEGER PRIMARY KEY,version TEXT UNIQUE NOT NULL,record TEXT NOT NULL)"))
    db.execute(text(f"CREATE TABLE IF NOT EXISTS {ACTIONS}(request_key TEXT PRIMARY KEY,submission TEXT NOT NULL,record TEXT NOT NULL)"))
def current_rule(db):
    raw=db.scalar(text(f"SELECT record FROM {RULES} ORDER BY revision DESC LIMIT 1")) if surface.has(db,RULES) else None
    return json.loads(raw) if raw else None
def rule_history(db):
    return [json.loads(raw) for raw, in db.execute(text(f"SELECT record FROM {RULES} ORDER BY revision"))] if surface.has(db,RULES) else []
def public(value):
    # Keep JSON integer precision for ordinary display while not losing exact
    # numerator/denominator in JavaScript for larger explicitly entered values.
    if isinstance(value,dict):
        if set(value)=={"numerator","denominator"}:
            return {k:str(v) if type(v) is int and abs(v)>2**53-1 else v for k,v in value.items()}
        return {k:public(v) for k,v in value.items()}
    if isinstance(value,list):return [public(v) for v in value]
    if isinstance(value,tuple):return [public(v) for v in value]
    return value

def label(value,name,maxlen=80):
    need(isinstance(value,str) and bool(value.strip()) and len(value.strip())<=maxlen and all(ord(c)>=32 for c in value),422,f"{name}须填写明确名称")
    return value.strip()

def exact_q(value,name,positive=False):
    try:
        f=calc.fraction(value,name)
        need(f>=0 and (not positive or f>0),422,f"{name}应为{'正' if positive else '非负'}精确数")
        return calc.exact(f)
    except calc.PolicyError as exc:raise HTTPException(422,str(exc)) from None

def normalize_towns(values):
    if values is None:return None
    need(isinstance(values,list) and 2<=len(values)<=64,422,"城镇阶段必须有限且至少有初始和下一阶段")
    result=[];prior=None
    for idx,item in enumerate(values):
        need(isinstance(item,dict) and set(item)=={"stageId","label","minimum"} and type(item["stageId"]) is int and item["stageId"]==idx,422,"城镇阶段必须从0依序确认")
        minimum=item["minimum"];need(isinstance(minimum,dict) and set(COUNT_METRICS)<=set(minimum)<=set(COUNT_METRICS)|{"weightedMastery"},422,"逐项提供实际城镇条件")
        m={}
        for name in COUNT_METRICS:
            q=minimum[name];need(type(q) is int and 0<=q<=10**9,422,"城镇计数必须是明确非负整数");m[name]=q
        value=minimum.get("weightedMastery");m["weightedMastery"]=exact_q(value,"加权掌握度") if value is not None else None
        if m["weightedMastery"] is not None:need(calc.fraction(m["weightedMastery"])<=100,422,"掌握度条件必须在0至100")
        if idx==0:need(not any(m[k] for k in COUNT_METRICS) and (m["weightedMastery"] is None or calc.fraction(m["weightedMastery"])==0),422,"初始阶段的条件必须显式为0或不适用")
        if prior:
            old=calc.fraction(prior["weightedMastery"]) if prior["weightedMastery"] is not None else Fraction(0)
            curr=calc.fraction(m["weightedMastery"]) if m["weightedMastery"] is not None else Fraction(0)
            need(all(m[k]>=prior[k] for k in COUNT_METRICS) and curr>=old and
                  (any(m[k]>prior[k] for k in COUNT_METRICS) or curr>old),422,"城镇条件必须单调增长且每阶段至少一项增加")
        result.append(dict(stageId=idx,label=label(item["label"],"城镇阶段"),minimum=m));prior=m
    return result

def normalize_prosperity(value):
    if value is None:return None
    need(isinstance(value,dict) and set(value)=={"components"} and isinstance(value["components"],list) and 1<=len(value["components"])<=len(PROSP_METRICS),422,"繁荣度需要明确归一化指标")
    result=[];seen=set()
    for c in value["components"]:
        need(isinstance(c,dict) and set(c)=={"metric","weight","scale"} and c["metric"] in PROSP_METRICS and c["metric"] not in seen,422,"繁荣度指标无效或重复")
        seen.add(c["metric"]);result.append(dict(metric=c["metric"],weight=exact_q(c["weight"],"繁荣权重",True),scale=exact_q(c["scale"],"指标归一化比例",True)))
    return dict(components=result)

def normalize_catalog(value,history):
    if value is None:return None
    need(isinstance(value,list) and len(value)<=len(CATALOG_OPTIONS),422,"仅可配置实际已有装饰")
    options={c["appearanceKey"]:c for c in CATALOG_OPTIONS};prior={i["itemId"]:(i["kind"],i["appearanceKey"]) for r in history for i in r.get("catalog") or []}
    keys=set();ids=set();result=[]
    for r in value:
        need(isinstance(r,dict) and set(r)=={"itemId","label","kind","price","appearanceKey"},422,"装饰必须填写实际ID、名称及价格")
        aid=r["appearanceKey"];iid=r["itemId"]
        need(isinstance(iid,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}",iid) is not None and iid not in ids and aid in options and aid not in keys and r["kind"]==options[aid]["kind"],422,"装饰不是实际可用资产或标识重复")
        need(iid not in prior or prior[iid]==(r["kind"],aid),409,"同一装饰标识不能重新映射为不同外观")
        # Same asset cannot acquire a new item ID merely to require another
        # permanent style purchase. The original identity remains portable.
        need(not any(k!=iid and v==(r["kind"],aid) for k,v in prior.items()),409,"已配置装饰应保留原永久权属标识")
        keys.add(aid);ids.add(iid);result.append(dict(itemId=iid,label=label(r["label"],"装饰"),kind=r["kind"],price=exact_q(r["price"],"装饰价格"),appearanceKey=aid))
    return result

def normalize(draft,revision,version,history):
    need(isinstance(draft,dict),422,"缺少明确规则")
    required={"resourceName","energyName","includePriorVerified","rewards","resourcePerEnergy","stages"}
    allowed=required|{"historical","unconvertedCorrectionPolicy","townStages","prosperity","catalog"}
    need(required<=set(draft)<=allowed,422,"规则缺少明确字段或含不支持的自动授权")
    need(type(draft["includePriorVerified"]) is bool,422,"是否补发先前有效贡献必须明确")
    resource=label(draft["resourceName"],"资源");energy=label(draft["energyName"],"能量")
    need(resource!=energy,422,"资源与未转化能量必须区分")
    stages=draft["stages"];need(isinstance(stages,list) and all(isinstance(s,dict) and set(s)=={"stageId","label","minLdp","speedPerSecond"} for s in stages),422,"仅使用实际阶段ID、名称、阈值、速率；未映射核心外观不能配置")
    payload=dict(draft,resourceName=resource,energyName=energy,confirmed=True,version=version,revision=revision)
    try:payload=calc.validate_rule(payload)
    except calc.PolicyError as exc:raise HTTPException(422,str(exc)) from None
    payload["townStages"]=normalize_towns(draft.get("townStages"))
    payload["prosperity"]=normalize_prosperity(draft.get("prosperity"))
    payload["catalog"]=normalize_catalog(draft.get("catalog"),history)
    old=history[-1] if history else None
    # Once the historical fold is approved/used it is immutable, preventing
    # repeated reconfiguration from re-awarding initial caps or re-rating LDP.
    if old and old.get("historical") is not None:
        need(payload.get("historical")==old["historical"],409,"已批准的历史折算规则不能改写；当前贡献规则仍可调整")
    payload["digest"]=c3.digest({k:v for k,v in payload.items() if k not in ("digest","confirmed","effectiveAt")})
    return payload

def town_stage(metrics,rule):
    thresholds=rule.get("townStages") if rule else None
    if thresholds is None:return dict(status="unconfigured",currentStage=None,nextStage=None,remaining=[],reason="城镇阶段条件尚未确认")
    def evaluated(stage):
        rows=[]
        for field,threshold in stage["minimum"].items():
            if threshold is None:continue
            actual=metrics.get(field)
            if actual is None:
                # A zero threshold imposes no constraint on an unmeasured
                # component, but does not pretend the underlying count is zero.
                remaining=(0 if field in COUNT_METRICS else calc.exact(0)) if calc.fraction(threshold)==0 else None;status="met" if remaining is not None else "unknown"
            else:
                gap=max(Fraction(0),calc.fraction(threshold)-calc.fraction(actual))
                remaining=int(gap) if field in COUNT_METRICS else calc.exact(gap);status="met" if gap==0 else "missing"
            action={"collected":"确认并收录真实知识","completedBuildings":"完成独立核验并确认E5建设阶段规则","practiceCount":"提交独立实践成果",
                    "retentionCount":"完成到期独立复习","confirmedRelationCount":"确认由原始证据支持的正式关系","weightedMastery":"核验缺口并确认实际权重"}[field]
            rows.append(dict(metric=field,required=threshold,current=actual,remaining=remaining,status=status,nextAction=action if status!="met" else None))
        return rows
    current=None;next_stage=None;remaining=[]
    for stage in thresholds:
        rows=evaluated(stage)
        if all(r["status"]=="met" for r in rows):current=stage
        else:next_stage=stage;remaining=rows;break
    return dict(status="pending-evidence" if any(r["status"]=="unknown" for r in remaining) else "in-progress" if next_stage else "max-stage",
        currentStage=current,nextStage=next_stage,remaining=remaining,reason=None)

def prosperity(metrics,rule):
    config=rule.get("prosperity") if rule else None
    if config is None:return dict(status="unconfigured",value=None,exact=None,components=[],reason="繁荣度映射尚未确认")
    components=[];num=Fraction(0);den=Fraction(0);unknown=False
    for c in config["components"]:
        raw=metrics.get(c["metric"]);w=calc.fraction(c["weight"]);scale=calc.fraction(c["scale"])
        ratio=None if raw is None else min(Fraction(1),calc.fraction(raw)/scale)
        unknown|=ratio is None;den+=w
        if ratio is not None:num+=w*ratio
        components.append(dict(c,actual=raw,normalized=calc.exact(ratio) if ratio is not None else None))
    score=None if unknown else 100*num/den
    return dict(status="pending-evidence" if unknown else "configured",value=calc.exact(score) if score is not None else None,
        exact=calc.exact(score) if score is not None else None,components=components,reason="所需实际指标未记录" if unknown else None)

def settlement_metrics(rows,stage_rule,planet=None):
    practices={p["receiptId"] for r in rows for p in r.get("localPractices",[]) if p.get("receiptId") and (planet is None or p.get("planetId")==planet)}
    reviews={x for r in rows for x in r.get("reviewCycleIds",[])}
    relations={x for r in rows for x in r.get("relationIds",[])}
    verified=[r for r in rows if r["mastery"] is not None]
    weighted=None
    try:
        if verified and all(r.get("weight") is not None for r in verified):
            den=sum((calc.fraction(r["weight"]) for r in verified),Fraction(0))
            if den>0:weighted=calc.exact(sum((calc.fraction(r["weight"])*calc.fraction(r["mastery"]) for r in verified),Fraction(0))/den)
    except calc.PolicyError:pass
    return dict(collected=len({r["knowledgeId"] for r in rows}),completedBuildings=sum(r["stage"]>=2 for r in rows) if stage_rule else None,
                pendingBuildings=sum(r["stage"]==0 and r["currentState"]=="pending" for r in rows),constructionBuildings=sum(r["stage"]==1 for r in rows),
                historicalBuildings=sum(r["historicalStage"]>=2 for r in rows),upgradedBuildings=sum(r["stage"]>=3 for r in rows) if stage_rule else None,
                practiceCount=len(practices),retentionCount=len(reviews),confirmedRelationCount=len(relations),weightedMastery=weighted)

def growth_metrics(db,ctx,scope_id="universe",rule=None):
    current=sources.current_metrics(db,ctx,scope_id)
    # Never derive a prosperity value from count/risk alone without the
    # approved explicit mapping and actual required inputs.
    knowledge=[dict(r,prosperity=prosperity(r,rule)) for r in current["knowledge"]]
    global_metric=dict(current["metrics"],mastery=current["metrics"]["weightedMastery"])
    by_planet={};by_district={}
    for r in knowledge:
        for p in r["planetIds"]:by_planet.setdefault(p,[]).append(r)
        if r.get("districtId"):by_district.setdefault((r["planetId"],r["districtId"]),[]).append(r)
    settlements=[]
    for p,rows in sorted(by_planet.items()):
        if scope_id!="universe" and scope_id in ctx["sky"] and scope_id not in [p,*library.ancestors(p,ctx["sky"])]:continue
        metric=settlement_metrics(rows,current["stageRuleVersion"],p)
        settlements.append(dict(scopeKind="planet",scopeId=p,planetId=p,districtId=None,label=ctx["sky"].get(p,{}).get("name",p),
            metrics=metric,town=town_stage(metric,rule),prosperity=prosperity(dict(metric,mastery=metric["weightedMastery"]),rule)))
    for (p,d),rows in sorted(by_district.items()):
        if scope_id!="universe" and scope_id in ctx["sky"] and scope_id not in [p,*library.ancestors(p,ctx["sky"])]:continue
        metric=settlement_metrics(rows,current["stageRuleVersion"],p)
        settlements.append(dict(scopeKind="district",scopeId="district:"+p+":"+d,planetId=p,districtId=d,label=d,metrics=metric,
            town=town_stage(metric,rule),prosperity=prosperity(dict(metric,mastery=metric["weightedMastery"]),rule)))
    return dict(current,knowledge=knowledge,town=town_stage(current["metrics"],rule),prosperity=prosperity(global_metric,rule),settlements=settlements)
def latest_weekly(db):
    rows=[]
    if not surface.has(db,"weekly_reports"):return rows
    seen=set()
    for week,revision,raw in db.execute(text("SELECT week,revision,snapshot FROM weekly_reports ORDER BY week,revision DESC")):
        if week in seen:continue
        seen.add(week);r=json.loads(raw)
        if r.get("formula_version")=="dp-v1" and isinstance(r.get("dp"),(int,float)) and r["dp"]>=0:
            rows.append(dict(r,revision=revision))
    return rows

def wallet_state(db):
    import e7_economy
    return e7_economy.load(db)

def actual_ldp(db,wallet=None):
    wallet=wallet if wallet is not None else wallet_state(db)
    weekly=sum((Fraction(str(w["dp"])) for w in latest_weekly(db)),Fraction(0))
    initial=calc.fraction(wallet["initialLdp"]) if wallet.get("initialLdp") is not None else Fraction(0)
    return weekly,initial

def scope_sources(result,scope_id):
    if scope_id=="universe":return result["sources"]
    return [r for r in result["sources"] if scope_id in (r.get("galaxyId"),r.get("planetId"),r.get("otherGalaxyId"))]

def source_summary(result,rows=None):
    rows=result["sources"] if rows is None else rows
    grouped={}
    for kind in calc.KINDS:
        valid=[r for r in rows if r["kind"]==kind and r["classification"]=="new" and r["currentValid"]]
        grouped[kind]=dict(count=len(valid),basis=calc.BASES[kind],
            rawExact=calc.exact(sum((calc.fraction(x["rawExact"]) for x in valid),Fraction(0))))
    historic=[r for r in rows if r["classification"]=="historical" and r["currentValid"]]
    return dict(eligibleNew=sum(g["count"] for g in grouped.values()),eligibleHistorical=len(historic),byKind=grouped,
        pendingCount=len(result["pending"]),pendingScope="workspace",pending=result["pending"][:100],fingerprint=result["fingerprint"])

def proposed_entitlements(result,rule,wallet,at):
    out={};award=wallet.get("awards",{});historic_state=wallet.get("historicalProofs",{});historic_seen=wallet.get("historicalSeen",{})
    def identities(values):
        return {x for v in values if isinstance(v,dict) for x in (v.get("semanticFingerprint"),v.get("sourceUnitId")) if x}
    awarded_units=identities(award.values());known_units=awarded_units|identities(historic_state.values())|set(historic_seen)
    for k in calc.KINDS:
        cfg=rule["rewards"][k]
        if cfg is None:
            out[k]=dict(status="unconfigured",count=0,immediate=None,energy=None,basis=None);continue
        selected=[r for r in result["sources"] if r["kind"]==k and r["classification"]=="new" and r["basis"]==cfg["basis"] and r["currentValid"]
                  and r["lineageId"] not in award and r["sourceUnitId"] not in known_units and sources.stamp(r["earnedAt"])<=at and rule["includePriorVerified"]]
        amounts=[calc.mint_amount(k,r["rawExact"],rule) for r in selected]
        out[k]=dict(status="configured",count=len(selected),basis=cfg["basis"],
            immediate=calc.exact(sum((calc.fraction(a["immediate"]) for a in amounts),Fraction(0))),
            energy=calc.exact(sum((calc.fraction(a["energy"]) for a in amounts),Fraction(0))))
    # Historical approval is explicit separately; do not force a new reward
    # rule to adopt prior unclassified contributions or initial energy.
    admitted={k:dict(v) for k,v in historic_state.items()}
    for r in result["sources"]:
        if r["classification"]!="historical" or r["basis"]!=calc.HISTORICAL_BASIS:continue
        key=r["lineageId"];existing=admitted.get(key);sid=r["sourceUnitId"]
        if sid in awarded_units or r["semanticFingerprint"] in awarded_units:continue
        if existing and r.get("correction") and r["correction"].get("verified") and r["correction"].get("priorSourceId")==existing.get("sourceId") and not r["currentValid"]:
            admitted.pop(key,None);continue
        if r["currentValid"] and historic_seen.get(sid,key)==key:
            # Previously admitted evidence is preserved on ordinary withdrawal;
            # only an exact independently corrected prior source may remove it.
            admitted[key]=dict(sourceUnitId=sid,sourceId=r["sourceId"],raw=r["rawExact"],semanticFingerprint=r["semanticFingerprint"])
    historical=[dict(id=k,raw=v.get("raw",v.get("rawExact",1))) for k,v in sorted(admitted.items())]
    folded=calc.historical_fold(historical,rule)
    return dict(new=out,historical=folded,previewOnly=True,includePriorVerified=rule["includePriorVerified"])

def events(db,ctx,scope_id,at,start=None,limit=100,current_ids=None,source_result=None):
    start=start or at.replace(hour=0,minute=0,second=0,microsecond=0)
    plots={p["knowledgeId"]:p for p in surface.rows(db)}
    if scope_id!="universe":
        if current_ids is not None:active_ids=set(current_ids)
        else:
            import e5_progress as e5
            members,_=e5.canonical_members(db,ctx)
            active_ids={k for k,v in members.items() if any(e5.in_scope(ctx,p,scope_id) for p in v["planetIds"])}
    else:active_ids=None
    def scope_ok(k):return active_ids is None or k in active_ids
    result=[]
    def append(kind,id,when,kid=None,**fields):
        t=sources.stamp(when)
        if t is None or not start<=t<at or not scope_ok(kid):return
        p=plots.get(kid)
        result.append(dict(id=id,kind=kind,at=when,knowledgeId=kid,plotId=p["id"] if p else None,title=p["name"] if p else None,planetId=p["planetId"] if p else None,**fields))
    import e5_progress as e5,echoes
    for e in e5.stage_events(db,active_ids):
        append("building-stage",e["id"],e["at"],e["knowledgeId"],receiptIds=e.get("receiptIds",[]),
            before=e["before"],after=e["after"],sourceEventId=e.get("sourceEventId"),stageRuleVersion=e.get("stageRuleVersion"),masteryExact=e.get("masteryExact"),detail="实际独立评估与已批准建设阶段规则",historicalStage=e.get("historicalStage"))
    if surface.has(db,surface.HISTORY):
        for seq,when,kid,operation,after in db.execute(text(f"SELECT seq,at,knowledge_id,operation,after FROM {surface.HISTORY} ORDER BY seq DESC")):
            if operation not in ("place","create","rehome","migration","移迁"):continue
            p=json.loads(after);append("knowledge-layout",c3.digest(["layout",seq,kid]),when,kid,receiptIds=[],detail="真实正式收录或迁移（不等于掌握或奖励）",operation=operation)
    if surface.has(db,"echo_history"):
        units=echoes.units(db,readonly=True)
        unit_index={k:u for k,u in units.items()}
        for u in units.values():
            for a in u.get("aliases",[]):unit_index[a]=u
        for cycle,uid,raw in db.execute(text("SELECT cycle,unit,evidence FROM echo_history ORDER BY seq DESC")):
            e=json.loads(raw);unit=unit_index.get(uid);kid=unit.get("knowledgeId") if unit else None
            if e.get("consumesCycle") is True and echoes.receipt_valid(db,e):
                receipt=e["evaluationReceipt"];revival=e.get("revival") or {};direct=revival.get("directKnowledgeIds",[])
                if direct:
                    for target in direct:append("review-settled",receipt["id"],e["at"],target,receiptIds=[receipt["id"]],detail=e.get("result"),revival=revival)
                else:append("relationship-review" if unit and unit.get("relationId") else "review-settled",receipt["id"],e["at"],kid,
                            receiptIds=[receipt["id"]],detail=e.get("result"),revival=revival)
            elif e.get("sourceReceipt") and echoes.task_credit_valid(db,e):
                ref=e["sourceReceipt"];receipt=ref.get("receipt") or {}
                append("outcome-review-credit",c3.digest(["outcome-review",cycle]),e["at"],kid,receiptIds=[receipt["id"]],
                       taskId=ref.get("taskId"),detail="真实独立成果抵扣实际到期复习（非重复奖）")
    if surface.has(db,"chronicle_changes"):
        actual={e["id"]:e for e in c3.effective_links(db,ctx["records"],aliases=set(ctx["aliases"])) if e["kind"]!="投影"}
        _,primary=sources.entity_index(db,ctx)
        for seq,when,edge_id,old,new in db.execute(text("SELECT seq,at,object_id,old,new FROM chronicle_changes WHERE kind='link' ORDER BY seq DESC")):
            if edge_id not in actual or new is None or old is not None and json.loads(old) is not None:continue
            edge=actual[edge_id];k=primary.get(surface.resolve(edge["node"],ctx["aliases"]))
            append("confirmed-relation",c3.digest(["formal-relation",seq,edge_id]),when,k["knowledgeId"] if k else None,
                   receiptIds=[],relationId=edge_id,detail="现有正式知识关系（不等于新增学习奖励）")
    collect=source_result if source_result is not None else sources.collect(db,ctx)
    for r in scope_sources(collect,scope_id):
        if not r["currentValid"] and not r.get("correction"):continue
        kid=next((k for k in r["canonicalIds"] if k in plots and scope_ok(k)),None)
        append("qualified-learning-source" if r["currentValid"] else "verified-correction",r["sourceId"],
            r["correction"]["at"] if r.get("correction") else r["earnedAt"],kid,receiptIds=r["authority"]["receiptIds"],
            detail=r["subKind"],sourceId=r["sourceId"],classification=r["classification"],basis=r["basis"],rawExact=r["rawExact"],taskId=r["authority"].get("taskId"),relationId=r["authority"].get("relationId"))
    return sorted(result,key=lambda e:(sources.stamp(e["at"]),e["id"]),reverse=True)[:limit]

class Service:
    def __init__(self,home,active_workspace,database,activation=None):
        self.home=home;self.active=active_workspace;self.database=database;self.activation=activation or (lambda:None)
    @contextmanager
    def locked(self,data,write=False):
        with notes.lock,library.LOCK,guide_api.LOCK,c3.LOCK,LOCK:
            root=self.active(data.path);identity=guide_api.profile_id(root);epoch=self.activation()
            m=json.loads((root/"universe.json").read_text("utf8"))
            if "expectedProfileInstanceId" in data.model_fields_set:need(m.get("profileInstanceId")==data.expectedProfileInstanceId,409,"工作区实例已变化")
            with self.database(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE" if write else "BEGIN")
                yield root,identity,epoch,m,db,library.context(self.home,root,db)
                self.active(data.path);need(guide_api.profile_id(root)==identity and self.activation()==epoch,409,"工作区已切换")
    def envelope(self,m,**data):return public(dict(workspaceId=m["id"],profileInstanceId=m.get("profileInstanceId"),**data))
    def _read(self,m,db):
        rule=current_rule(db);return self.envelope(m,revision=rule["revision"] if rule else 0,rule=rule,history=rule_history(db),catalogOptions=list(CATALOG_OPTIONS))
    def read(self,data):
        with self.locked(data) as (root,identity,epoch,m,db,ctx):return self._read(m,db)
    def _impact(self,db,ctx,old,new,at):
        result=sources.collect(db,ctx);ws=wallet_state(db);weekly,initial=actual_ldp(db,ws)
        proposed=proposed_entitlements(result,new,ws,at)
        eligible_historical=proposed["historical"]
        new_initial=max(initial,calc.fraction(eligible_historical["initialLdp"])) if eligible_historical.get("initialLdp") is not None else initial
        old_core=calc.core_stage(weekly+initial,old);new_core=calc.core_stage(weekly+new_initial,new)
        if old and old_core["currentStage"]:
            reached=old_core["currentStage"]["stageId"]
            if ws.get("core") and ws["core"].get("currentStage"):reached=max(reached,ws["core"]["currentStage"]["stageId"])
            if isinstance(ws.get("historicalStage"),int):need(len(new["stages"])>ws["historicalStage"],409,"不能删除既有历史核心阶段")
            need(new_core["currentStage"]["stageId"]>=reached,409,"调整阈值不能导致未经实际纠错的核心降级")
        base=sources.current_metrics(db,ctx,"universe")
        before=town_stage(base["metrics"],old);after=town_stage(base["metrics"],new)
        # Only the stable evidence/entitlement state enters the preview CAS;
        # advancing wall time or an existing energy lot's settlement is not a
        # new learning contribution or an implicit rule change.
        signature=c3.digest([result["fingerprint"],sorted(ws.get("awards",{})),ws.get("historicalProofs",{}),ws.get("historicalSeen",{}),calc.exact(weekly),calc.exact(initial),
                            base["metrics"],old["digest"] if old else None])
        impact=dict(sourceSummary=source_summary(result),proposedEntitlements=proposed,coreStageBefore=old_core,coreStageAfter=new_core,
            townsBefore=before,townsAfter=after,prosperityBefore=prosperity(dict(base["metrics"],mastery=base["metrics"]["weightedMastery"]),old),
            prosperityAfter=prosperity(dict(base["metrics"],mastery=base["metrics"]["weightedMastery"]),new),
            warning="预览不是入账；已发资源、历史外观、周DP与正式掌握度不改写，未配置来源保持待定")
        return impact,signature
    def preview(self,data):
        with self.locked(data) as (root,identity,epoch,m,db,ctx):
            old=current_rule(db);rev=old["revision"] if old else 0
            need(data.revision==rev,409,"成长规则版本已变化")
            rule=normalize(data.draft,rev+1,str(uuid4()),rule_history(db));impact,signature=self._impact(db,ctx,old,rule,now())
            for key,p in list(PREVIEWS.items()):
                if monotonic()>=p["deadline"]:PREVIEWS.pop(key,None)
            need(len(PREVIEWS)<100,429,"规则预览过多")
            token=str(uuid4());PREVIEWS[token]=dict(identity=identity,epoch=epoch,revision=rev,rule=rule,signature=signature,deadline=monotonic()+600)
            return self.envelope(m,revision=rev,previewToken=token,rule=dict(rule,confirmed=False,effectiveAt=None),impact=impact)
    def confirm(self,data):
        with self.locked(data,True) as (root,identity,epoch,m,db,ctx):
            submission=c3.digest(data.model_dump(mode="json"));old=current_rule(db);rev=old["revision"] if old else 0
            if surface.has(db,ACTIONS):
                prior=db.execute(text(f"SELECT submission,record FROM {ACTIONS} WHERE request_key=:k"),dict(k=data.requestKey)).first()
                if prior:
                    need(prior[0]==submission,409,"同一确认标识不得改变内容")
                    return json.loads(prior[1])
            need(data.revision==rev,409,"已批准规则版本发生变化");p=PREVIEWS.get(data.previewToken)
            need(p and p["identity"]==identity and p["epoch"]==epoch and p["revision"]==rev and monotonic()<p["deadline"],409,"规则预览已失效")
            rule=p["rule"];at=now();_,signature=self._impact(db,ctx,old,rule,at)
            need(signature==p["signature"],409,"实际贡献或阶段条件已变化，请重新预览")
            schema(db);record=dict(rule,effectiveAt=at.isoformat(),confirmed=True)
            db.execute(text(f"INSERT INTO {RULES} VALUES (:r,:v,:b)"),dict(r=record["revision"],v=record["version"],b=c3.canonical(record)))
            response=self._read(m,db)
            db.execute(text(f"INSERT INTO {ACTIONS} VALUES (:k,:s,:r)"),dict(k=data.requestKey,s=submission,r=c3.canonical(response)))
        PREVIEWS.pop(data.previewToken,None);return response
    def overview(self,data,scope_id="universe",limit=50):
        from datetime import timedelta
        with self.locked(data) as (root,identity,epoch,m,db,ctx):
            need(scope_id=="universe" or scope_id in ctx["sky"] and surface.active_body(scope_id,ctx["sky"]),404,"真实文明范围不存在")
            rule=current_rule(db);g=growth_metrics(db,ctx,scope_id,rule);r=sources.collect(db,ctx);at=now()
            return self.envelope(m,rule=rule,asOf=at.isoformat(),**g,sourceSummary=source_summary(r,scope_sources(r,scope_id)),
                events=events(db,ctx,scope_id,at,at-timedelta(days=7),limit,[k["knowledgeId"] for k in g["knowledge"]],r))
    def reports(self,data,scope_id="universe",period="week",anchor=None,limit=100):
        from datetime import date,timedelta
        from zoneinfo import ZoneInfo
        import weekly
        need(period in ("week","month","year"),422,"报告周期无效")
        with self.locked(data) as (root,identity,epoch,m,db,ctx):
            need(scope_id=="universe" or scope_id in ctx["sky"] and surface.active_body(scope_id,ctx["sky"]),404,"真实文明范围不存在")
            zone_name=db.scalar(text("SELECT zone FROM calendar WHERE id=1")) if surface.has(db,"calendar") else None
            if not zone_name:return self.envelope(m,scopeId=scope_id,period=period,status="pending",timezone=None,start=None,endExclusive=None,
                 settledDp=None,estimatedCurrentWeekDp=None,settledWeeks=[],sourceSummary=None,events=[],definition="尚未确认工作区结算时区")
            zone=ZoneInfo(zone_name);at=now();today=at.astimezone(zone).date()
            try:day=date.fromisoformat(anchor) if anchor else today
            except ValueError:raise HTTPException(422,"报告日期无效") from None
            if period=="week":start=weekly.monday(day);end=start+timedelta(days=7)
            elif period=="month":start=day.replace(day=1);end=(start.replace(day=28)+timedelta(days=4)).replace(day=1)
            else:start=date(day.year,1,1);end=date(day.year+1,1,1)
            lo=datetime.combine(start,datetime.min.time(),zone).astimezone(timezone.utc);hi=datetime.combine(end,datetime.min.time(),zone).astimezone(timezone.utc)
            settled=latest_weekly(db);selected=[r for r in settled if start<=date.fromisoformat(r["end_exclusive"])-timedelta(days=1)<end]
            selected=[dict(w,priorRevisions=[]) for w in selected]
            by_week={w["start"]:w for w in selected}
            if by_week and surface.has(db,"weekly_reports"):
                for week,revision,raw in db.execute(text("SELECT week,revision,snapshot FROM weekly_reports ORDER BY week,revision DESC")):
                    target=by_week.get(week)
                    if target and revision!=target["revision"]:
                        r=json.loads(raw);target["priorRevisions"].append({k:r[k] for k in ("start","end_exclusive","timezone","formula_version","dp","event_ids","corrections") if k in r}|{"revision":revision})
            settled_dp=sum((Fraction(str(w["dp"])) for w in selected),Fraction(0))
            current_week=weekly.monday(today);endday=current_week+timedelta(days=6);estimated=None
            if start<=endday<end:
                values=[]
                for e in sources.effective_events(sources.history_rows(db)):
                    t=sources.stamp(e.get("at"))
                    if t and t<=at:
                        d=t.astimezone(zone).date()
                        if weekly.monday(d)==current_week:values.append((d,e))
                estimated=weekly.report(current_week,zone,values)
            r=sources.collect(db,ctx);scoped=[x for x in scope_sources(r,scope_id) if lo<=sources.stamp(x["earnedAt"])<hi]
            weekly_ldp,initial_ldp=actual_ldp(db)
            return self.envelope(m,scopeId=scope_id,period=period,status="recorded",start=start.isoformat(),endExclusive=end.isoformat(),timezone=zone_name,
                settledDp=calc.exact(settled_dp),estimatedCurrentWeekDp=calc.exact(Fraction(str(estimated["dp"]))) if estimated else None,
                settledWeeks=selected,estimatedCurrentWeek=estimated,sourceSummary=source_summary(r,scoped),
                events=events(db,ctx,scope_id,min(at,hi),lo,limit,source_result=r),weeklyLdp=calc.exact(weekly_ldp),
                initialLdp=calc.exact(initial_ldp) if wallet_state(db).get("initialLdp") is not None else None,
                definition="DP/LDP全宇宙按原dp-v1已结算周；月年按结算周最后一日归属，不切割周分。范围筛选仅用于真实贡献来源和事件。")
    def routes(self,authorize):
        api=APIRouter(prefix="/api/v2/civilization",route_class=guide_api.RedactedRoute);deps=[Depends(authorize)]
        def auth(req,origin,token):authorize(origin=origin or f"{req.url.scheme}://{req.url.netloc}",x_session=token)
        @api.get("/rules")
        def get(path:str,request:HttpRequest,origin:str|None=Header(None),x_session:str=Header()):
            auth(request,origin,x_session);return self.read(Scoped(path=path))
        @api.post("/rules/preview",dependencies=deps)
        def preview(data:Preview):return self.preview(data)
        @api.post("/rules/confirm",dependencies=deps)
        def confirm(data:Confirm):return self.confirm(data)
        @api.get("/overview")
        def overview(path:str,request:HttpRequest,scopeId:str="universe",limit:int=50,origin:str|None=Header(None),x_session:str=Header()):
            auth(request,origin,x_session);need(1<=limit<=200,422,"事件数量超界");return self.overview(Scoped(path=path),scopeId,limit)
        @api.get("/reports")
        def reports(path:str,request:HttpRequest,scopeId:str="universe",period:str="week",anchor:str|None=None,limit:int=100,origin:str|None=Header(None),x_session:str=Header()):
            auth(request,origin,x_session);need(1<=limit<=200,422,"事件数量超界");return self.reports(Scoped(path=path),scopeId,period,anchor,limit)
        return api

def router(home,active_workspace,database,authorize,activation=None):
    return Service(home,active_workspace,database,activation).routes(authorize)
