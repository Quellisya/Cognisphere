"""E7 transactional civilization wallet. No invented production economy.

Business authority is injected only by the trusted host and reads accepted
E3/E4/E6 and approved E7 rules. No model output or UI balance is authoritative.
"""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime,timezone
from fractions import Fraction
from typing import Literal
from uuid import uuid4
from threading import RLock
from time import monotonic
from zoneinfo import ZoneInfo
import json
import math
from fastapi import APIRouter,Depends,HTTPException,Header,Request as HttpRequest
from pydantic import Field
from sqlalchemy import text
import c3_changes as c3
import library_api as library,guide_api,notes,surface_layout as surface

LOCK=RLock()
STATE='e7_economy_state'; EVENTS='e7_economy_events'; REQUESTS='e7_economy_requests'
N=lambda:datetime.now(timezone.utc)
ZERO=Fraction(0)

def exact(value):
    if type(value) is dict and set(value)=={'numerator','denominator'}:
        if type(value['numerator']) is not int or type(value['denominator']) is not int or value['denominator']<=0:raise ValueError('invalid exact amount')
        return Fraction(value['numerator'],value['denominator'])
    if isinstance(value,Fraction):return value
    if type(value) in (str,int):return Fraction(value)
    raise ValueError('invalid exact amount')

def wire(value):
    n=exact(value);return dict(numerator=n.numerator,denominator=n.denominator)

def iso(at):return at.astimezone(timezone.utc).isoformat()

def instant(value):
    at=datetime.fromisoformat(value.replace('Z','+00:00'))
    if at.tzinfo is None:raise ValueError('missing timezone')
    return at.astimezone(timezone.utc)

def seconds(a,b):
    d=b-a;return Fraction(d.days*86400000000+d.seconds*1000000+d.microseconds,1000000)

def need(ok,status,reason):
    if not ok:raise HTTPException(status,reason)

def init(db):
    db.exec_driver_sql(f'CREATE TABLE IF NOT EXISTS {STATE}(id INTEGER PRIMARY KEY CHECK(id=1),revision INTEGER NOT NULL,record TEXT NOT NULL)')
    db.exec_driver_sql(f'CREATE TABLE IF NOT EXISTS {EVENTS}(seq INTEGER PRIMARY KEY AUTOINCREMENT,id TEXT UNIQUE NOT NULL,record TEXT NOT NULL)')
    db.exec_driver_sql(f'CREATE TABLE IF NOT EXISTS {REQUESTS}(id TEXT PRIMARY KEY,digest TEXT NOT NULL,receipt TEXT NOT NULL)')

def empty():
    return dict(revision=0,cursor=None,ruleVersion=None,core=None,historicalStage=None,weeklyLdp=wire(0),initialLdp=None,
                balance=wire(0),issued=wire(0),spent=wire(0),energyIssued=wire(0),energyConverted=wire(0),
                lots=[],awards={},assets={},placements={},historicIssued=wire(0),historicEntitlement=None,historicalRuleVersion=None,historicalIds=[],historicalProofs={},historicalSeen={},weeklySeen={},pendingCorrections={},authorityFingerprint=None)

def load(db):
    if not surface.has(db,STATE):return empty()
    row=db.execute(text(f'SELECT revision,record FROM {STATE} WHERE id=1')).first()
    if not row:return empty()
    out=json.loads(row.record)
    need(out.get('revision')==row.revision,409,'Wallet revision corrupted')
    return out

def put(db,state,prior):
    if state==prior:return state
    state['revision']=prior['revision']+1
    count=db.execute(text(f'INSERT INTO {STATE}(id,revision,record) VALUES (1,:r,:v) ON CONFLICT(id) DO UPDATE SET revision=:r,record=:v WHERE revision=:old'),
                    dict(r=state['revision'],v=c3.canonical(state),old=prior['revision'])).rowcount
    need(count==1,409,'Wallet revision changed');return state

def add(s,k,amount):s[k]=wire(exact(s[k])+exact(amount))

def event(db,kind,identity,at,**value):
    uid=c3.digest(['e7-wallet-v1',kind,identity]);record=dict(id=uid,kind=kind,at=iso(at),**value)
    prior=db.scalar(text(f'SELECT record FROM {EVENTS} WHERE id=:i'),dict(i=uid))
    if prior is not None:
        need(json.loads(prior)==record,409,'Wallet event identity reused with different data');return False
    db.execute(text(f'INSERT INTO {EVENTS}(id,record) VALUES (:i,:r)'),dict(i=uid,r=c3.canonical(record)));return True

def latest_weekly(db):
    if not surface.has(db,'weekly_reports'):return {}
    result={}
    for week,revision,raw in db.execute(text('SELECT week,revision,snapshot FROM weekly_reports ORDER BY week,revision DESC')):
        if week in result:continue
        row=json.loads(raw);dt=datetime.fromisoformat(row['end_exclusive']).replace(tzinfo=ZoneInfo(row['timezone']))
        amount=Fraction(str(row['dp']))
        if amount<0:raise ValueError('invalid settled DP')
        result[week]=dict(revision=revision,amount=wire(amount),effectiveAt=iso(dt),eventIds=row.get('event_ids',[]),correctionRefs=[c.get('original') for c in row.get('corrections',[]) if isinstance(c,dict)])
    return result

def eligible_rule(source,history,now):
    earned=instant(source['earnedAt'])
    if earned>now:return None
    for rule in history:
        effective=instant(rule['effectiveAt'])
        if effective>now:continue
        cfg=(rule.get('rewards') or {}).get(source['kind'])
        if not cfg or cfg.get('basis')!=source.get('basis'):continue
        # Earned under this rule, or explicitly enabled older authority. If an
        # even newer rule was effective at the earned timestamp, use that one.
        if earned<effective and not rule.get('includePriorVerified'):continue
        later=[r for r in history if instant(r['effectiveAt'])<=earned and instant(r['effectiveAt'])>effective]
        if later:continue
        return rule,max(earned,effective)
    return None

def safe_authority(row):
    a=row.get('authority') or {}
    return {k:a[k] for k in ('receiptIds','taskId','cycle','sourceEventId','originalEventId','relationId','sourceDigest') if k in a}

def lot(s,source,rule,when,amount):
    energy=exact(amount['energy']);rid=source['lineageId'];key=c3.digest(['e7-energy-lot',rid])
    if energy:
        s['lots'].append(dict(lotId=key,lineageId=rid,sourceId=source['sourceId'],galaxyId=source.get('galaxyId'),ruleVersion=rule['version'],
                              earnedAt=iso(when),totalEnergy=wire(energy),remainingEnergy=wire(energy),resourcePerEnergy=wire(amount['resourcePerEnergy']),
                              held=False,reducedEnergy=wire(0)))
    return key if energy else None

def mint(db,s,source,rule,at,policy):
    lineage=source['lineageId'];prior=s['awards'].get(lineage)
    if prior:return
    unit=source.get('sourceUnitId');fingerprint=source.get('semanticFingerprint')
    if not unit:raise HTTPException(409,'Missing stable award source unit')
    if unit in s.get('historicalSeen',{}) or any(a.get('sourceUnitId')==unit for a in s['awards'].values()):return
    if fingerprint and (any(a.get('semanticFingerprint')==fingerprint for a in s['awards'].values()) or any(p.get('semanticFingerprint')==fingerprint for p in s.get('historicalProofs',{}).values())):return
    amounts=policy.mint_amount(source['kind'],source['rawExact'],rule)
    if amounts.get('status')!='ready':return
    immediate=exact(amounts['immediate']);energy=exact(amounts['energy'])
    need(immediate>=0 and energy>=0,409,'Invalid approved award')
    lotid=lot(s,source,rule,at,amounts)
    rec=dict(lineageId=lineage,sourceId=source['sourceId'],sourceUnitId=unit,sourceKind=source['kind'],basis=source['basis'],galaxyId=source.get('galaxyId'),
             authority=safe_authority(source),semanticFingerprint=fingerprint,rawExact=wire(source['rawExact']),ruleVersion=rule['version'],immediate=wire(immediate),energy=wire(energy),resourcePerEnergy=wire(amounts['resourcePerEnergy']),lotId=lotid)
    event(db,'mint',lineage,at,**rec);s['awards'][lineage]=rec
    add(s,'balance',immediate);add(s,'issued',immediate);add(s,'energyIssued',energy)

def correct(db,s,source,rule,at):
    corr=source.get('correction');award=s['awards'].get(source['lineageId'])
    if not award:return
    if source.get('sourceUnitId')!=award.get('sourceUnitId'):return
    key=source['sourceId'];mode=rule.get('unconvertedCorrectionPolicy') if rule else None
    target=next((l for l in s['lots'] if l['lotId']==award['lotId']),None)
    pending=[(k,v) for k,v in s['pendingCorrections'].items() if v['lineageId']==source['lineageId'] and v['status']=='pending']
    if source.get('currentValid') is True and exact(source['rawExact'])>=exact(award['rawExact']):
        # Actual current proof can resolve a held, otherwise unspent lot only
        # if policy has been approved. Do not refund already reduced energy.
        if pending and mode in ('preserve','reduce-unused') and corr and corr.get('verified') is True and corr.get('recovery') is True and safe_authority(source).get('receiptIds'):
            if target:target['held']=False
            for k,v in pending:v.update(status='resolved',policy=mode,recoverySourceId=key)
            event(db,'correction-recovery',[key,mode],at,lineageId=source['lineageId'],sourceId=key,authority=safe_authority(source),policy=mode)
        return
    if not corr or corr.get('verified') is not True or not corr.get('receiptId'):return
    existing=s['pendingCorrections'].get(key)
    prior_ids={award['sourceId']}|{k for k,v in s['pendingCorrections'].items() if v['lineageId']==source['lineageId']}
    original=award.get('authority',{}).get('sourceEventId')
    ancestors=set(corr.get('ancestorSourceIds') or [])
    if not existing and corr.get('priorSourceId') not in prior_ids and not (prior_ids&ancestors) and not (original and corr.get('originalEventId')==original):return
    if existing and (existing.get('status')=='resolved' or existing.get('policy')==mode):return
    if target:
        if mode=='reduce-unused':
            orig=exact(award['rawExact']);current=exact(source['rawExact']);total=exact(target['totalEnergy'])
            entitlement=total*min(Fraction(1),max(ZERO,current/orig)) if orig else ZERO
            remaining=exact(target['remainingEnergy']);reduced=exact(target['reducedEnergy']);consumed=total-remaining-reduced
            new=max(ZERO,min(remaining,entitlement-consumed));target['remainingEnergy']=wire(new)
            target['reducedEnergy']=wire(reduced+remaining-new);target['held']=False
        elif mode=='preserve':target['held']=False
        else:target['held']=True
    status='resolved' if mode in ('preserve','reduce-unused') else 'pending'
    s['pendingCorrections'][key]=dict(policy=mode,status=status,lineageId=source['lineageId'],sourceUnitId=source['sourceUnitId'],receiptId=corr.get('receiptId'),sourceId=key,rawExact=wire(source['rawExact']),correction=deepcopy(corr))
    event(db,'correction', [key,mode],at,lineageId=source['lineageId'],sourceId=key,verified=True,receiptId=corr.get('receiptId'),policy=mode,status=status)


def advance(db,s,target,policy):
    if s['cursor'] is None:s['cursor']=iso(target);return
    start=instant(s['cursor']);
    if target<=start:return
    speed=(s.get('core') or {}).get('speedPerSecond')
    if speed is not None and exact(speed)>0:
        lots=[l for l in s['lots'] if not l['held'] and exact(l['remainingEnergy'])>0]
        if lots:
            converted=policy.convert(lots,wire(seconds(start,target)),speed)
            by_id={l['lotId']:l for l in converted['lots']}
            for segment in converted['segments']:
                l=next(l for l in s['lots'] if l['lotId']==segment['lotId']);amount=exact(segment['convertedEnergy']);income=exact(segment['resourceIncome'])
                if not amount:continue
                need(amount>0 and income>=0 and amount<=exact(l['remainingEnergy']) and income==amount*exact(l['resourcePerEnergy']),409,'Invalid energy conversion')
                before=wire(l['remainingEnergy']);after=wire(by_id[l['lotId']]['remainingEnergy']);need(exact(before)-amount==exact(after),409,'Invalid energy remainder')
                event(db,'convert',[l['lotId'],before,after],target,lotId=l['lotId'],lineageId=l['lineageId'],galaxyId=l['galaxyId'],
                      ruleVersion=l['ruleVersion'],speedPerSecond=wire(speed),fromAt=iso(start),toAt=iso(target),convertedEnergy=wire(amount),resourceIncome=wire(income))
                l['remainingEnergy']=after;add(s,'energyConverted',amount);add(s,'balance',income);add(s,'issued',income)
    s['cursor']=iso(target)

def set_core(db,s,at,rule,policy,*,allow_downgrade=False):
    if not rule:return
    ldp=exact(s['weeklyLdp'])+exact(s['initialLdp'] or wire(0));new=policy.core_stage(wire(ldp),rule)
    old=s.get('core');a=(old or {}).get('currentStage');b=new.get('currentStage')
    def sid(v):return v.get('stageId') if isinstance(v,dict) else v
    # Do not treat a rule reconfiguration or ordinary evidence withdrawal as a
    # license to erase a previously attained core grade.
    if a is not None and b is not None and sid(b)<sid(a) and not allow_downgrade:
        matching=next((r for r in rule['stages'] if r['stageId']==sid(a)),None)
        need(matching is not None,409,'Rule cannot remove an attained core stage')
        following=next((r for r in rule['stages'] if r['stageId']>sid(a)),None)
        new=dict(new,currentStage=matching if isinstance(b,dict) else sid(a),nextStage=following,
                 remainingLdp=wire(max(ZERO,exact(following['minLdp'])-ldp)) if following else None,
                 speedPerSecond=matching['speedPerSecond'],stageRetained=True)
    old_id=sid(a);new_id=sid(new.get('currentStage'))
    s['core']=new;s['ruleVersion']=rule['version']
    if new_id is not None:
        s['historicalStage']=max(s['historicalStage'] if s['historicalStage'] is not None else new_id,new_id)
    if old_id is not None and new_id!=old_id:
        event(db,'core-stage',[rule['version'],old_id,new_id,iso(at)],at,before=old_id,after=new_id,historicalStage=s['historicalStage'],
              ldp=wire(ldp),ruleVersion=rule['version'],correction=allow_downgrade)


def settle_tx(db,root,ctx,at,rule_history,sources,policy):
    """Atomically reconcile authoritative source grants and conversion.

    Clock is trusted server supplied. Rule/award history times fence offline
    segments; no caller-supplied timestamp or points can issue resources.
    """
    prior=load(db);s=deepcopy(prior);at=at.astimezone(timezone.utc)
    history=sorted([r for r in rule_history if r.get('confirmed') and instant(r['effectiveAt'])<=at],key=lambda r:instant(r['effectiveAt']))
    if not history:return s
    init(db)
    cursor=instant(s['cursor']) if s['cursor'] else instant(history[0]['effectiveAt'])
    if at<cursor:return s  # never rewind cursor or conversion
    if s['cursor'] is None:s['cursor']=iso(cursor)
    def rule_at(t):return next((r for r in reversed(history) if instant(r['effectiveAt'])<=t),None)
    active=rule_at(cursor);weekly=latest_weekly(db);timeline=[]
    verified=sources.get('verifiedCorrections',[])
    def revision_corrections(previous,new):
        if not previous or new['revision']<=previous['revision']:return []
        return [r['correction'] for r in verified if r.get('classification')=='new' and r.get('kind')=='M'
                and r.get('correction',{}).get('verified') is True and r['correction'].get('receiptId')
                and r['correction'].get('currentEventId') in new.get('eventIds',[])
                and (r['correction'].get('priorEventId') in previous.get('eventIds',[]) or any(x.get('priorEventId') in previous.get('eventIds',[]) for x in r['correction'].get('chain',[])))]
    # Newly observed settled weekly snapshots accrue at actual window close;
    # revised historical snapshots are applied at observed correction time,
    # never backdate new rates into an already settled interval.
    for week,row in weekly.items():
        prev=s['weeklySeen'].get(week)
        if prev==row:continue
        effective=instant(row['effectiveAt'])
        corrections=revision_corrections(prev,row)
        when=max(cursor,effective) if prev is None else max(cursor,min(at,max(instant(c['at']) for c in corrections))) if corrections else at
        if when<=at:timeline.append((when,0,week,row))
    for r in history:
        t=instant(r['effectiveAt'])
        if cursor<t<=at:timeline.append((t,1,r['version'],r))
    if active and (s['core'] is None or s['ruleVersion']!=active['version']):set_core(db,s,cursor,active,policy)
    for row in sources.get('sources',[]):
        if (row.get('correction') or {}).get('verified') and row['lineageId'] in s['awards'] and instant(row['correction']['at'])<=at:
            when=max(cursor,min(at,instant(row['correction']['at'])))
            timeline.append((when,2,row['sourceId'],row))
        if row.get('classification')=='new' and row.get('currentValid') is True and row['lineageId'] not in s['awards']:
            selected=eligible_rule(row,history,at)
            if selected:
                r,when=selected;timeline.append((max(cursor,when),3,row['lineageId'],(row,r)))
    # Historical aggregate is independent and optional. No rate => no entitlement.
    current=history[-1]
    # Historical opening fold freezes the first approved aggregate rule; a
    # future economy rate change is not a license to reprice old proofs.
    historic_rule=next((r for r in history if r['version']==s.get('historicalRuleVersion')),None)
    if historic_rule is None:historic_rule=next((r for r in history if r.get('historical')),None)
    hist=historic_rule.get('historical') if historic_rule else None
    if hist:
        known=deepcopy(s.get('historicalProofs',{}));seen=deepcopy(s.get('historicalSeen',{}));changes={};actions=[]
        candidates={v[0]['sourceUnitId']:v[0] for _,k,_,v in timeline if k==3 and v[0].get('sourceUnitId')}
        if not s.get('historicalRuleVersion'):
            changes[max(cursor,instant(historic_rule['effectiveAt']))]=(deepcopy(known),deepcopy(seen),set())
        for r in sources.get('sources',[]):
            if r.get('classification')!='historical' or r.get('basis')!=hist.get('basis') or instant(r['earnedAt'])>at:continue
            corr=r.get('correction') or {}
            when=instant(corr['at']) if r.get('currentValid') is not True and corr.get('verified') is True and corr.get('at') else instant(r['earnedAt'])
            if when>at:continue
            actions.append((max(cursor,instant(historic_rule['effectiveAt']),when),r['sourceId'],r))
        for when,_,r in sorted(actions,key=lambda x:(x[0],x[1])):
            lid=r['lineageId'];unit=r.get('sourceUnitId');corr=r.get('correction') or {};corrected=set()
            if not unit:continue
            if r.get('currentValid') is not True:
                if lid in known and known[lid].get('sourceUnitId')==unit and corr.get('verified') is True and corr.get('receiptId') and corr.get('priorSourceId')==known[lid].get('sourceId'):
                    known.pop(lid);corrected.add(lid)
                else:continue
            else:
                if lid not in known and unit not in seen and not historic_rule.get('includePriorVerified') and instant(r['earnedAt'])<instant(historic_rule['effectiveAt']):continue
                semantic=r.get('semanticFingerprint')
                if (unit in seen and seen[unit]!=lid) or any(a.get('sourceUnitId')==unit or semantic and a.get('semanticFingerprint')==semantic for a in s['awards'].values()):continue
                if unit not in seen and unit in candidates and instant(candidates[unit]['earnedAt'])<=instant(r['earnedAt']):continue
                row=dict(raw=wire(r['rawExact']),semanticFingerprint=semantic,sourceId=r['sourceId'],sourceUnitId=unit,galaxyId=r.get('galaxyId'),authority=safe_authority(r))
                if known.get(lid)==row:continue
                seen[unit]=lid;known[lid]=row
            old=changes.get(when);changes[when]=(deepcopy(known),deepcopy(seen),corrected|(old[2] if old else set()))
        timeline=[x for x in timeline if x[1]!=3 or x[3][0].get('sourceUnitId') not in seen]
        for when,(historical,all_seen,corrected) in changes.items():
            folded=policy.historical_fold([dict(id=k,raw=v['raw']) for k,v in historical.items()],historic_rule)
            if folded.get('status')=='ready':timeline.append((when,4,historic_rule['version'],(folded,historical,all_seen,corrected)))
    for when,kind,key,value in sorted(timeline,key=lambda x:(x[0],x[1],x[2])):
        advance(db,s,when,policy);active=rule_at(when)
        if kind==0:
            previous=exact(s['weeklyLdp']);old_week=s['weeklySeen'].get(key)
            # A correction on an unrelated earlier task never authorizes a
            # downgrade for this newly observed week revision.
            corrected_week=bool(revision_corrections(old_week,value))
            s['weeklySeen'][key]=value;s['weeklyLdp']=wire(sum((exact(x['amount']) for x in s['weeklySeen'].values()),ZERO))
            set_core(db,s,when,active,policy,allow_downgrade=corrected_week and exact(s['weeklyLdp'])<previous)
        elif kind==1:
            set_core(db,s,when,value,policy)
            if value.get('unconvertedCorrectionPolicy') in ('preserve','reduce-unused'):
                for pending in list(s['pendingCorrections'].values()):
                    if pending['status']=='pending':correct(db,s,dict(pending,currentValid=False),value,when)
        elif kind==2:correct(db,s,value,active,when)
        elif kind==3:mint(db,s,value[0],value[1],when,policy)
        elif kind==4:
            value,known,seen,corrected=value
            s['historicalRuleVersion']=key;s['historicalProofs']=known;s['historicalIds']=sorted(known);s['historicalSeen']=seen
            entitlement=exact(value['initialResource']);issued=exact(s['historicIssued']);delta=max(ZERO,entitlement-issued)
            if delta:
                event(db,'historical-mint',[wire(issued),wire(issued+delta)],when,ruleVersion=key,resourceIncome=wire(delta),canonicalIds=value['canonicalIds'])
                add(s,'historicIssued',delta);add(s,'balance',delta);add(s,'issued',delta)
            s['historicEntitlement']=wire(entitlement)
            initial=exact(value['initialLdp']);old_initial=exact(s['initialLdp'] or wire(0))
            if initial>=old_initial or corrected:s['initialLdp']=wire(initial)
            set_core(db,s,when,active,policy,allow_downgrade=bool(corrected) and initial<old_initial)
    advance(db,s,at,policy)
    # If a previously pending correction receives a newly approved treatment,
    # apply it now; there is no retroactive conversion while held.
    for row in sources.get('sources',[]):
        if row.get('lineageId') in s['awards'] and instant(row['earnedAt'])<=at and (not row.get('correction') or instant(row['correction']['at'])<=at):correct(db,s,row,current,at)
    for pending in list(s['pendingCorrections'].values()):
        if pending['status']=='pending' and current.get('unconvertedCorrectionPolicy') in ('preserve','reduce-unused'):
            correct(db,s,dict(pending,currentValid=False),current,at)
    s['authorityFingerprint']=sources.get('fingerprint')
    return put(db,s,prior)

# All external amounts are exact numerator/denominator objects.
class Request(c3.PathRequest):
    expectedProfileInstanceId: str|None=None

class Redeem(Request):
    revision: int=Field(ge=0)
    requestKey:c3.KEY
    itemId:c3.KEY
    quantity:int=Field(ge=1,le=100)

class Confirm(Request):
    revision:int=Field(ge=0)
    requestKey:c3.KEY
    token:c3.KEY

class Place(Request):
    revision:int=Field(ge=0)
    requestKey:c3.KEY
    assetId:c3.KEY
    targetId:c3.KEY|None=None
    slot:int|None=Field(default=None,ge=0,le=3)


def items(rule):return list((rule or {}).get('catalog') or [])

def quote(s,rule,data):
    selected=next((r for r in items(rule) if r['itemId']==data.itemId),None)
    need(selected is not None,404,'Decoration not in approved catalog')
    need((selected['kind'],selected['appearanceKey']) in {('style','aurora-trim'),('entity','star-beacon')} and exact(selected['price'])>=0,409,'Invalid catalog rule')
    need(selected['kind']!='style' or data.quantity==1,422,'A style is purchased once')
    owned=selected['kind']=='style' and any(x['itemId']==data.itemId and x['kind']=='style' for x in s['assets'].values())
    cost=ZERO if owned else exact(selected['price'])*data.quantity
    return dict(itemId=data.itemId,kind=selected['kind'],appearanceKey=selected['appearanceKey'],quantity=data.quantity,
                cost=wire(cost),alreadyOwned=owned,canConfirm=cost<=exact(s['balance']),ruleVersion=rule['version'],revision=s['revision'])

def receipt(db,key,digest=None):
    if not surface.has(db,REQUESTS):return None
    row=db.execute(text(f'SELECT digest,receipt FROM {REQUESTS} WHERE id=:id'),dict(id=key)).first()
    if not row:return None
    need(digest is None or row.digest==digest,409,'Request key was reused with different input')
    return json.loads(row.receipt)

def finish(db,key,digest,value):
    db.execute(text(f'INSERT INTO {REQUESTS}(id,digest,receipt) VALUES (:id,:d,:r)'),dict(id=key,d=digest,r=c3.canonical(value)))

def redemption(db,s,q,request_key,at):
    need(q['canConfirm'] and exact(q['cost'])<=exact(s['balance']),409,'Insufficient resource balance')
    ids=[]
    if q['alreadyOwned']:
        ids=[a['id'] for a in s['assets'].values() if a['itemId']==q['itemId'] and a['kind']=='style']
    else:
        for i in range(q['quantity']):
            aid=c3.digest(['e7-asset',q['itemId']]) if q['kind']=='style' else c3.digest(['e7-asset',request_key,q['itemId'],i])
            need(aid not in s['assets'],409,'Asset identity already exists')
            s['assets'][aid]=dict(id=aid,itemId=q['itemId'],kind=q['kind'],appearanceKey=q['appearanceKey'],acquiredAt=iso(at),ruleVersion=q['ruleVersion'])
            ids.append(aid)
        add(s,'balance',-exact(q['cost']));add(s,'spent',q['cost'])
        event(db,'redeem',request_key,at,itemId=q['itemId'],assetIds=ids,quantity=q['quantity'],cost=q['cost'],ruleVersion=q['ruleVersion'],
              destination=None) # spend destination is later recorded by place, not inferred from source galaxy
    return dict(assetIds=ids,cost=q['cost'],alreadyOwned=q['alreadyOwned'],itemId=q['itemId'])


def scope_target(db,ctx,target):
    if target is None:return None
    p=next((r for r in surface.rows(db) if r.get('id')==target),None)
    need(p and surface.active_body(p['planetId'],ctx['sky']),404,'Decoration plot unavailable')
    return p

SLOTS=((-9,-9),(9,-9),(-9,9),(9,9))

def place(db,s,data,at,ctx):
    asset=s['assets'].get(data.assetId);need(asset is not None,404,'Decoration not owned')
    plot=scope_target(db,ctx,data.targetId);target=plot['id'] if plot else None;slot=data.slot
    if asset['kind']=='style':
        need(asset['appearanceKey']=='aurora-trim' and target is not None and slot is None,422,'A reusable style needs one real plot and no slot')
        key=c3.digest(['e7-style-placement',data.assetId,target]);record=dict(id=key,assetId=data.assetId,targetId=target,slot=None,position=None)
        need(not any(p['targetId']==target and p['assetId']!=data.assetId and s['assets'][p['assetId']]['kind']=='style' for p in s['placements'].values()),409,'Plot style already applied')
    else:
        need(asset['appearanceKey']=='star-beacon' and (target is None)==(slot is None),422,'An entity needs a real plot and reserved slot, or storage')
        need(not any(p['targetId']==target and p['slot']==slot and p['assetId']!=data.assetId for p in s['placements'].values()) if target else True,409,'Plot corner occupied')
        pos=dict(x=plot['x']+SLOTS[slot][0],z=plot['z']+SLOTS[slot][1]) if plot else None
        key=c3.digest(['e7-entity-placement',data.assetId]);record=dict(id=key,assetId=data.assetId,targetId=target,slot=slot,position=pos)
    prior=s['placements'].get(key)
    if prior!=record:
        s['placements'][key]=record
        event(db,'place',data.requestKey,at,assetId=data.assetId,placementId=key,targetId=target,slot=slot,cost=wire(0))
    return dict(placement=record,cost=wire(0))

def placements_projection(db,ctx,plotIds):
    """Read one wallet state; no write, no N+1 DB queries."""
    one=isinstance(plotIds,str);ids={plotIds} if one else set(plotIds)
    s=load(db);result={i:[] for i in ids}
    for p in s['placements'].values():
        if p['targetId'] not in ids:continue
        asset=s['assets'].get(p['assetId'])
        if not asset:continue
        item=dict(placementId=p['id'],itemId=asset['itemId'],kind=asset['kind'],appearanceKey=asset['appearanceKey'])
        if p.get('slot') is not None:item['slot']=p['slot']
        result[p['targetId']].append(item)
    for values in result.values():values.sort(key=lambda r:(r['kind'],r.get('slot',-1),r['placementId']))
    return result[plotIds] if one else result


def public(db,s,rules,sources,policy,at):
    current=rules[-1] if rules else None;configured=bool(current)
    projected=None
    if configured and s['cursor'] and s.get('core') and s.get('ruleVersion')==current['version'] and s.get('authorityFingerprint')==sources.get('fingerprint') and at>instant(s['cursor']):
        eligible=[l for l in s['lots'] if not l['held'] and exact(l['remainingEnergy'])>0]
        if eligible:projected=policy.convert(eligible,wire(seconds(instant(s['cursor']),at)),s['core']['speedPerSecond'])['resourceIncome']
        else:projected=wire(0)
    by_galaxy={}
    def get(gid):return by_galaxy.setdefault(gid,dict(galaxyId=gid,immediate=wire(0),convertedIncome=wire(0),energyIssued=wire(0),historicalUnits=0))
    for a in s['awards'].values():
        g=get(a['galaxyId']);add(g,'immediate',a['immediate']);add(g,'energyIssued',a['energy'])
    for p in s.get('historicalProofs',{}).values():get(p.get('galaxyId'))['historicalUnits']+=1
    if surface.has(db,EVENTS):
        for raw, in db.execute(text(f'SELECT record FROM {EVENTS} ORDER BY seq')):
            row=json.loads(raw)
            if row.get('kind')=='convert':add(get(row.get('galaxyId')),'convertedIncome',row['resourceIncome'])
    return dict(status='ready' if configured else 'unconfigured',revision=s['revision'],ruleVersion=current['version'] if current else None,asOf=iso(at),settledAt=s['cursor'],
                balance=s['balance'] if configured or s['cursor'] else None,issued=s['issued'] if configured or s['cursor'] else None,
                spent=s['spent'] if configured or s['cursor'] else None,energyStored=wire(sum((exact(l['remainingEnergy']) for l in s['lots']),ZERO)) if configured or s['cursor'] else None,
                energyConverted=s['energyConverted'] if configured or s['cursor'] else None,energyIssued=s['energyIssued'] if configured or s['cursor'] else None,
                projectedIncome=projected,core=s['core'],historicalStage=s['historicalStage'],weeklyLdp=wire(sum((exact(r['amount']) for r in latest_weekly(db).values()),ZERO)),
                initialLdp=s['initialLdp'],historicalStatus='ready' if s['historicalRuleVersion'] and s['initialLdp'] is not None else 'unconfigured',historicalRuleVersion=s['historicalRuleVersion'],
                historicalIssued=s['historicIssued'] if s['initialLdp'] is not None else None,
                lots=deepcopy(s['lots']),galaxyContributions=list(by_galaxy.values()),catalog=items(current),assets=list(s['assets'].values()),placements=list(s['placements'].values()),
                pendingSourcesCount=len(sources.get('pending',[])),unconfiguredSourceCount=sum(1 for r in sources.get('sources',[]) if r.get('classification')=='new' and r.get('currentValid') is True and r['lineageId'] not in s['awards'] and eligible_rule(r,rules,at) is None),pendingCorrections=list(s['pendingCorrections'].values()))


def json_safe(value):
    """Preserve arbitrary exact integer components across the JS JSON boundary."""
    if isinstance(value,list):return [json_safe(v) for v in value]
    if isinstance(value,dict):
        if set(value)=={'numerator','denominator'} and all(type(v) is int for v in value.values()):
            return {k:str(v) if abs(v)>2**53-1 else v for k,v in value.items()}
        return {k:json_safe(v) for k,v in value.items()}
    return value


def audit_state(db):
    """Read-only independent reconciliation for QA/portable restore.

    Does not read raw notes or use the model. Returns boolean or raises on
    malformed data; caller should reject a restore on either failure.
    """
    s=load(db);rows=[]
    if surface.has(db,EVENTS):rows=[json.loads(raw) for raw, in db.execute(text(f'SELECT record FROM {EVENTS} ORDER BY seq'))]
    return _audit_records(s,rows)


def audit_sqlite(connection):
    """Portable verifier for an existing read-only stdlib sqlite3 connection.

    No SQLAlchemy engine, migrations, writes, raw notes, or account access.
    Older snapshots with no wallet tables remain compatible; partial tables
    or malformed/reconciled-invalid records are rejected.
    """
    try:
        names={r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        required={STATE,EVENTS,REQUESTS};present=required&names
        if not present:return True
        if present!=required:raise ValueError('Incomplete E7 wallet tables')
        records=list(connection.execute(f'SELECT id,revision,record FROM {STATE}'))
        if len(records)>1:raise ValueError('Multiple E7 wallet state rows')
        if records:
            ident,revision,raw=records[0];state=json.loads(raw)
            if ident!=1 or type(revision) is not int or revision<0 or state.get('revision')!=revision:raise ValueError('Invalid E7 wallet revision')
        else:state=empty()
        rows=[];ids=set()
        for uid,raw in connection.execute(f'SELECT id,record FROM {EVENTS} ORDER BY seq'):
            row=json.loads(raw)
            if uid in ids or row.get('id')!=uid:raise ValueError('Invalid E7 wallet event identity')
            ids.add(uid);rows.append(row)
        if not _audit_records(state,rows):raise ValueError('E7 wallet reconciliation failed')
        return True
    except Exception as exc:
        if isinstance(exc,ValueError):raise
        raise ValueError('Invalid E7 wallet records') from exc


def _audit_records(s,rows):
    mints={};converted={};issued=spent=energy=historical=ZERO;assets=set()
    for r in rows:
        k=r.get('kind')
        if k=='mint':
            if r['lineageId'] in mints:return False
            if exact(r['immediate'])<0 or exact(r['energy'])<0:return False
            mints[r['lineageId']]=r;issued+=exact(r['immediate']);energy+=exact(r['energy'])
        elif k=='convert':
            amount=exact(r['convertedEnergy']);income=exact(r['resourceIncome'])
            if amount<=0 or income<0:return False
            converted[r['lotId']]=converted.get(r['lotId'],ZERO)+amount;issued+=income
        elif k=='historical-mint':
            if exact(r['resourceIncome'])<=0:return False
            historical+=exact(r['resourceIncome']);issued+=exact(r['resourceIncome'])
        elif k=='redeem':
            if exact(r['cost'])<0 or assets&set(r['assetIds']):return False
            assets.update(r['assetIds']);spent+=exact(r['cost'])
    if set(mints)!=set(s['awards']) or assets!=set(s['assets']):return False
    for key,row in mints.items():
        if {k:v for k,v in row.items() if k not in ('id','kind','at')}!=s['awards'][key]:return False
    if (issued,spent,energy,historical)!=(exact(s['issued']),exact(s['spent']),exact(s['energyIssued']),exact(s['historicIssued'])) or issued-spent!=exact(s['balance']) or issued<spent:return False
    lots={r['lotId']:r for r in s['lots']}
    if len(lots)!=len(s['lots']) or set(converted)-set(lots):return False
    if sum(converted.values(),ZERO)!=exact(s['energyConverted']) or sum((exact(r['totalEnergy']) for r in lots.values()),ZERO)!=energy:return False
    for key,l in lots.items():
        original=mints.get(l['lineageId']);remaining=exact(l['remainingEnergy']);reduced=exact(l['reducedEnergy'])
        if not original or original.get('lotId')!=key or exact(original['energy'])!=exact(l['totalEnergy']) or exact(original['resourcePerEnergy'])!=exact(l['resourcePerEnergy']) or remaining<0 or reduced<0 or remaining+reduced+converted.get(key,ZERO)!=exact(l['totalEnergy']):return False
        if any(exact(r['resourceIncome'])!=exact(r['convertedEnergy'])*exact(l['resourcePerEnergy']) for r in rows if r.get('kind')=='convert' and r['lotId']==key):return False
    units=[a.get('sourceUnitId') for a in s['awards'].values()]
    if None in units or len(units)!=len(set(units)) or set(units)&set(s.get('historicalSeen',{})):return False
    seen=set()
    for p in s['placements'].values():
        asset=s['assets'].get(p['assetId']);slot=p.get('slot');target=p.get('targetId')
        if not asset:return False
        if asset['kind']=='style':
            if not target or slot is not None:return False
            key=(target,'style')
        else:
            if (target is None)!=(slot is None) or (slot is not None and (type(slot) is not int or not 0<=slot<=3)):return False
            key=(target,slot) if target else None
        if key is not None:
            if key in seen:return False
            seen.add(key)
    return True


class Service:
    def __init__(self,home,active_workspace,database,activation=None,clock=None,*,rules=None,authority=None,policy=None):
        self.home=home;self.active=active_workspace;self.database=database;self.activation=activation or (lambda:None);self.clock=clock or N
        if rules is None:import e7_growth_rules as rules
        if authority is None:import e7_growth_sources as authority
        if policy is None:import e7_economy_policy as policy
        self.rules=rules;self.authority=authority;self.policy=policy;self.previews={}

    @contextmanager
    def locked(self,data,write=False):
        with notes.lock,library.LOCK,guide_api.LOCK,c3.LOCK,LOCK:
            root=self.active(data.path);identity=guide_api.profile_id(root);epoch=self.activation()
            m=json.loads((root/'universe.json').read_text('utf8'));instance=m.get('profileInstanceId') or identity
            if 'expectedProfileInstanceId' in data.model_fields_set:need(data.expectedProfileInstanceId==m.get('profileInstanceId'),409,'Workspace instance changed')
            with self.database(root).begin() as db:
                db.exec_driver_sql('BEGIN IMMEDIATE' if write else 'BEGIN')
                ctx=library.context(self.home,root,db)
                yield root,identity,epoch,m,db,ctx
                need(self.active(data.path)==root and guide_api.profile_id(root)==identity and self.activation()==epoch,409,'Workspace changed')

    def snapshot(self,db,m,ctx,state,at):
        value=public(db,state,self.rules.rule_history(db),self.authority.collect(db,ctx),self.policy,at)
        return json_safe(dict(workspaceId=m['id'],profileInstanceId=m.get('profileInstanceId'),**value))

    def read(self,data):
        with self.locked(data) as (_,_,_,m,db,ctx):return self.snapshot(db,m,ctx,load(db),self.clock())

    def settle(self,data):
        with self.locked(data,True) as (root,_,_,m,db,ctx):
            at=self.clock();state=settle_tx(db,root,ctx,at,self.rules.rule_history(db),self.authority.collect(db,ctx),self.policy)
            return self.snapshot(db,m,ctx,state,at)

    def preview(self,data):
        with self.locked(data) as (_,identity,epoch,m,db,ctx):
            state=load(db);rule=self.rules.current_rule(db);need(rule is not None,409,'Resource rule not configured')
            need(data.revision==state['revision'],409,'Wallet revision changed')
            value=quote(state,rule,data);now=monotonic()
            for k,v in list(self.previews.items()):
                if v['deadline']<=now:self.previews.pop(k,None)
            need(len(self.previews)<128,429,'Too many previews');token=str(uuid4())
            self.previews[token]=dict(identity=identity,epoch=epoch,value=value,deadline=now+300,requestKey=data.requestKey)
            return json_safe(dict(workspaceId=m['id'],profileInstanceId=m.get('profileInstanceId'),token=token,**value))

    def confirm(self,data):
        digest=c3.digest(['redeem',data.model_dump(mode='json')]);at=self.clock()
        with self.locked(data,True) as (_,identity,epoch,m,db,ctx):
            init(db);old=receipt(db,data.requestKey,digest)
            if old:return json_safe(dict(old,replayed=True))
            p=self.previews.get(data.token);state=load(db);rule=self.rules.current_rule(db)
            need(p and p['identity']==identity and p['epoch']==epoch and p['requestKey']==data.requestKey and monotonic()<p['deadline'],409,'Redemption preview expired or other workspace')
            need(rule and data.revision==state['revision']==p['value']['revision'] and rule['version']==p['value']['ruleVersion'],409,'Wallet or rule changed')
            again=quote(state,rule,Redeem(path=data.path,revision=data.revision,requestKey=data.requestKey,itemId=p['value']['itemId'],quantity=p['value']['quantity']))
            need(again==p['value'],409,'Redemption quote changed');prior=deepcopy(state)
            result=redemption(db,state,again,data.requestKey,at);state=put(db,state,prior)
            value=dict(workspaceId=m['id'],profileInstanceId=m.get('profileInstanceId'),receiptId=c3.digest(['e7-redeem',data.requestKey]),revision=state['revision'],**result,snapshot=self.snapshot(db,m,ctx,state,at))
            finish(db,data.requestKey,digest,value);return json_safe(value)

    def place(self,data):
        digest=c3.digest(['place',data.model_dump(mode='json')]);at=self.clock()
        with self.locked(data,True) as (_,_,_,m,db,ctx):
            init(db);old=receipt(db,data.requestKey,digest)
            if old:return json_safe(dict(old,replayed=True))
            state=load(db);need(data.revision==state['revision'],409,'Wallet revision changed');prior=deepcopy(state)
            result=place(db,state,data,at,ctx);state=put(db,state,prior)
            value=dict(workspaceId=m['id'],profileInstanceId=m.get('profileInstanceId'),receiptId=c3.digest(['e7-place',data.requestKey]),revision=state['revision'],**result,snapshot=self.snapshot(db,m,ctx,state,at))
            finish(db,data.requestKey,digest,value);return json_safe(value)

    def events(self,data,offset=0,limit=30):
        with self.locked(data) as (_,_,_,m,db,_ctx):
            if not surface.has(db,EVENTS):return dict(workspaceId=m['id'],profileInstanceId=m.get('profileInstanceId'),total=0,results=[],nextOffset=None)
            total=db.scalar(text(f'SELECT COUNT(*) FROM {EVENTS}'));rows=[json.loads(raw) for raw, in db.execute(text(f'SELECT record FROM {EVENTS} ORDER BY seq DESC LIMIT :l OFFSET :o'),dict(l=limit,o=offset))]
            # Read-only projection: mint stores immediate/energy, while convert
            # already stores resourceIncome. Preserve original ledger identity,
            # attribution and timestamp. Never infer a matching stage or copy a
            # wallet amount onto multiple stage receipts.
            for row in rows:
                if row.get('kind')=='mint':
                    row['resourceIncome']=row.get('immediate')
                    row['energyIssued']=row.get('energy')
            return json_safe(dict(workspaceId=m['id'],profileInstanceId=m.get('profileInstanceId'),total=total,results=rows,nextOffset=offset+len(rows) if offset+len(rows)<total else None))

    def routes(self,authorize):
        api=APIRouter(prefix='/api/v2/civilization/economy',route_class=guide_api.RedactedRoute);dep=[Depends(authorize)]
        def auth(request,origin,token):authorize(origin=origin or f'{request.url.scheme}://{request.url.netloc}',x_session=token)
        @api.get('')
        def read(path:str,request:HttpRequest,expectedProfileInstanceId:str|None=None,origin:str|None=Header(None),x_session:str=Header()):
            auth(request,origin,x_session);return self.read(Request(path=path,**({'expectedProfileInstanceId':expectedProfileInstanceId} if expectedProfileInstanceId is not None else {})))
        @api.post('/settle',dependencies=dep)
        def settle(data:Request):return self.settle(data)
        @api.post('/redeem/preview',dependencies=dep)
        def preview(data:Redeem):return self.preview(data)
        @api.post('/redeem/confirm',dependencies=dep)
        def confirm(data:Confirm):return self.confirm(data)
        @api.post('/assets/place',dependencies=dep)
        def placement(data:Place):return self.place(data)
        @api.get('/events')
        def events(path:str,request:HttpRequest,offset:int=0,limit:int=30,expectedProfileInstanceId:str|None=None,origin:str|None=Header(None),x_session:str=Header()):
            auth(request,origin,x_session)
            need(0<=offset<=1000000 and 1<=limit<=100,422,'Invalid event page')
            return self.events(Request(path=path,**({'expectedProfileInstanceId':expectedProfileInstanceId} if expectedProfileInstanceId is not None else {})),offset,limit)
        return api

def router(home,active_workspace,database,authorize,activation=None):
    return Service(home,active_workspace,database,activation).routes(authorize)
