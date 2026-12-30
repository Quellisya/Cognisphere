"""F1 data-only task history. No executable checkpoint, credential, prompt or grant.

The only source outside the workspace is the exact current instance's C6/C5
history files. This module never enumerates the user's application settings.
Historical projections enter an isolated SQLite backup, not the original DB;
restored readers cannot turn a row into a live task or new provider authority.
"""
import json,re,sqlite3
from contextlib import closing
from pathlib import Path

TABLE='f1_restored_task_history'
KINDS={'approval','domain','analysis','maintenance'}
STATES={'paused','committed','cancelled','failed','invalidated','pending','running','ready','partial','preview','indexing','completed','timeout'}
LABELS={'approval':'历史关系审批','domain':'历史建域／导入任务','analysis':'历史分析任务','maintenance':'历史巡检任务'}
MAX_ROWS=10000
MAX_JSON=16*1024*1024
ID=re.compile(r'[A-Za-z0-9._:-]{1,180}\Z')


def ident(value):
    return value if isinstance(value,str) and ID.fullmatch(value) else None


def integer(value):
    return value if type(value) is int and 0<=value<=10**15 else None


def table(db,name):
    return db.execute('SELECT 1 FROM sqlite_master WHERE type=\'table\' AND name=?',(name,)).fetchone() is not None


def json_file(home,relative):
    path=Path(home).resolve()/relative
    if not path.exists():return {}
    if path.resolve()!=path or not path.is_file() or path.stat().st_size>MAX_JSON:
        raise ValueError('Invalid scoped history file')
    value=json.loads(path.read_text('utf8'))
    if not isinstance(value,dict):raise ValueError('Invalid scoped history object')
    return value


def prior_status(value):
    return value if value in STATES else 'invalidated'


def safe_receipt(value):
    if not isinstance(value,dict) or not ident(value.get('changeId')):return None
    out={'changeId':value['changeId']}
    for k in ('proposalId','focusId','taskId','noteId'):
        if ident(value.get(k)):out[k]=value[k]
    if integer(value.get('version')) is not None:out['version']=value['version']
    # IDs only; the actual evidence, relation source text and note bytes stay
    # in the private workspace DB. No names, model data or hidden metadata.
    for field in ('createdKnowledge','reusedKnowledge','mappings'):
        if isinstance(value.get(field),list):
            rows=[]
            for entry in value[field][:MAX_ROWS]:
                if not isinstance(entry,dict):continue
                row={k:entry[k] for k in ('itemId','knowledgeId','noteId','plotId','planetId') if ident(entry.get(k))}
                if row:rows.append(row)
            if rows:out[field]=rows
    return out


def projection(kind,uid,source,receipts=(),*,cleaned=False):
    if kind not in KINDS or not ident(uid) or not isinstance(source,dict):raise ValueError('Invalid task history identity')
    status=prior_status(source.get('priorStatus',source.get('status','invalidated')))
    if cleaned and status!='committed':status='invalidated'
    if status=='completed':status='committed' # reported local scan result, not learning credit
    actual=[];seen=set()
    for value in receipts:
        r=safe_receipt(value)
        if r and r['changeId'] not in seen:actual.append(r);seen.add(r['changeId'])
    if len(actual)>MAX_ROWS:raise ValueError('History receipt limit')
    usage=source.get('usage') if isinstance(source.get('usage'),dict) else {}
    safe_usage={k:integer(usage.get(k)) for k in ('calls','inputChars','outputTokens')}
    # Historical cost is not a budget or an authorization; unknown stays null.
    safe_usage['feeUnknown']=usage.get('feeUnknown') if type(usage.get('feeUnknown')) is bool else None
    updated=integer(source.get('updatedAt')) or integer(source.get('createdAt')) or 0
    row=dict(id=uid,kind=kind,status=status if status in {'committed','cancelled','failed'} else 'invalidated',priorStatus=status,
        historical=True,requiresReapproval=True,canResume=False,version=integer(source.get('version')) or 0,
        label=LABELS[kind],origin='native' if source.get('origin')=='native' else 'manual',scopeId=None,
        candidateCount=integer(source.get('candidateCount')),receiptIds=sorted(seen),receipts=actual,sourceRefs=[],
        checkpoint=None,updatedAt=updated,usage=safe_usage,sourceCleared=bool(cleaned or source.get('sourceCleared')))
    for k in ('skillId','skillVersion'):
        if ident(source.get(k)):row[k]=source[k]
        elif k=='skillVersion' and integer(source.get(k)) is not None:row[k]=source[k]
    return row


def validate_record(record):
    if not isinstance(record,dict):raise ValueError('Invalid historical task row')
    row=projection(record.get('kind'),record.get('id'),record,record.get('receipts',[]),cleaned=record.get('sourceCleared') is True)
    if row!=record:raise ValueError('Non-canonical/unsafe historical task row')
    return row


def records(db):
    """sqlite3.Connection, read-only on caller's current snapshot."""
    if not table(db,TABLE):return []
    rows=db.execute(f'SELECT kind,task_id,record FROM {TABLE} ORDER BY kind,task_id').fetchall()
    if len(rows)>MAX_ROWS:raise ValueError('History row limit')
    out=[]
    for kind,uid,raw in rows:
        value=validate_record(json.loads(raw))
        if value['kind']!=kind or value['id']!=uid:raise ValueError('History row identity mismatch')
        out.append(value)
    return out


def read_domain(db):
    """Real committed DB receipts only. Old instance remains historical."""
    out={}
    for kind,name in [('approval','c3_commits'),('domain','c4_commits')]:
        if not table(db,name):continue
        rows=db.execute(f'SELECT id,proposal,version,result FROM {name} WHERE result IS NOT NULL ORDER BY rowid').fetchall()
        if len(rows)>MAX_ROWS:raise ValueError('History receipt limit')
        for rid,uid,version,raw in rows:
            if not ident(rid) or not ident(uid) or integer(version) is None:raise ValueError('Invalid original receipt identity')
            result=json.loads(raw)
            if not isinstance(result,dict) or result.get('changeId')!=rid:raise ValueError('Original receipt mismatch')
            if result.get('proposalId') not in (None,uid) or result.get('version') not in (None,version):raise ValueError('Original receipt binding mismatch')
            safe=safe_receipt({**result,'changeId':rid,'proposalId':uid,'version':version})
            key=(kind,uid);item=out.setdefault(key,{'version':version,'receipts':[]})
            item['version']=max(item['version'],version);item['receipts'].append(safe)
    return out


def collect(db,home=None,root=None):
    existing={(r['kind'],r['id']):r for r in records(db)}
    domain=read_domain(db);actual_ids={r['changeId']:r for a in domain.values() for r in a['receipts']}
    rows={};cleaned=set()
    if home is not None and root is not None:
        import guide_api,library_api
        root=Path(root).resolve();home=Path(home).resolve()
        gkey=guide_api.profile_id(root);ikey=library_api.instance_key(root)
        history=home/'journal'/f'{gkey}.sqlite3'
        if history.exists():
            if history.resolve()!=history or not history.is_file():raise ValueError('Invalid scoped journal')
            with closing(sqlite3.connect(history.as_uri()+'?mode=ro',uri=True)) as j:
                j.execute('PRAGMA trusted_schema=OFF')
                j.execute('BEGIN')
                if table(j,'cleaned_tasks'):
                    cleaned={(k,u) for k,u in j.execute('SELECT kind,id FROM cleaned_tasks') if k in KINDS and ident(u)}
                if table(j,'task_receipts'):
                    for kind,uid,raw in j.execute('SELECT kind,id,record FROM task_receipts'):
                        if kind not in KINDS or not ident(uid):raise ValueError('Invalid scoped task receipt')
                        obj=json.loads(raw)
                        if not isinstance(obj,dict) or obj.get('id')!=uid or obj.get('kind')!=kind:raise ValueError('Task history identity mismatch')
                        rows[(kind,uid)]=obj
        for kind,path in [('approval',f'approval-checkpoints/{ikey}.json'),('domain',f'domain-checkpoints/{ikey}.json')]:
            for uid,record in json_file(home,path).items():
                if not ident(uid) or not isinstance(record,dict) or record.get('status')!='paused':continue
                key=(kind,uid);old=rows.get(key,{})
                if (integer(record.get('version')) or 0)>=(integer(old.get('version')) or 0):
                    rows[key]={**old,'status':'paused','version':record.get('version'),'candidateCount':len(record.get('selected') or []),'origin':record.get('origin','manual')}
        state=json_file(home,f'analysis-checkpoints/{gkey}.json')
        for uid,record in state.get('tasks',{}).items():
            if not ident(uid) or not isinstance(record,dict):continue
            key=('analysis',uid);old=rows.get(key,{})
            if (integer(record.get('version')) or 0)>=(integer(old.get('version')) or 0):
                rows[key]={**old,**record,'candidateCount':sum(len(b.get('candidateIds') or []) for b in record.get('branches',[]) if isinstance(b,dict)),'origin':'native'}
        # Data-only local inspection history. No settings row, work queue,
        # original work item IDs, auto cadence, budget or raw reason.
        maint=home/'maintenance'/f'{ikey}.sqlite3'
        if maint.exists():
            if maint.resolve()!=maint or not maint.is_file():raise ValueError('Invalid scoped maintenance history')
            with closing(sqlite3.connect(maint.as_uri()+'?mode=ro',uri=True)) as m:
                m.execute('PRAGMA trusted_schema=OFF')
                m.execute('BEGIN')
                if table(m,'d2_job'):
                    for uid,status,revision,total,updated in m.execute('SELECT id,status,revision,total,updated FROM d2_job WHERE profile=?',(ikey,)):
                        if ident(uid):rows[('maintenance',uid)]=dict(status=status,version=revision,candidateCount=total,updatedAt=int(updated))
        if table(db,'c4_blueprints'):
            for uid,raw in db.execute('SELECT id,state FROM c4_blueprints WHERE instance=?',(ikey,)):
                if not ident(uid):continue
                p=json.loads(raw)
                if p.get('status')=='paused':
                    k=('domain',uid);old=rows.get(k,{})
                    if (integer(p.get('version')) or 0)>=(integer(old.get('version')) or 0):
                        rows[k]={**old,'status':'paused','version':p.get('version'),'candidateCount':len(p.get('selected') or [])}
    for key,item in domain.items():
        source=rows.get(key,existing.get(key,{}))
        if item['version']>=(integer(source.get('version')) or 0):source={**source,'status':'committed','priorStatus':'committed','version':item['version']}
        rows[key]=source
    # Source-cleared tasks stay cleared. No exported raw source or checkpoint
    # can recreate them. If committed, only the immutable factual receipt stays.
    for key in cleaned:
        if key not in domain:rows.pop(key,None);existing.pop(key,None)
    for key,source in rows.items():
        kind,uid=key;prior=existing.get(key,{})
        receipts=[*prior.get('receipts',[]),*domain.get(key,{}).get('receipts',[])]
        refs=source.get('receiptIds') or []
        if isinstance(refs,list):receipts.extend(actual_ids[x] for x in refs if isinstance(x,str) and x in actual_ids)
        candidate=source.get('receipts')
        if isinstance(candidate,list):receipts.extend(actual_ids[r['changeId']] for r in candidate if isinstance(r,dict) and r.get('changeId') in actual_ids)
        existing[key]=projection(kind,uid,source,receipts,cleaned=key in cleaned)
    if len(existing)>MAX_ROWS:raise ValueError('History row limit')
    return sorted(existing.values(),key=lambda v:(v['kind'],v['id']))


def install(db,history):
    if not history and not table(db,TABLE):return
    db.execute(f'CREATE TABLE IF NOT EXISTS {TABLE}(kind TEXT NOT NULL,task_id TEXT NOT NULL,record TEXT NOT NULL,PRIMARY KEY(kind,task_id))')
    # Only this isolated snapshot is writable. Carry the exact validated set;
    # an explicitly cleared historical row must not reappear from stale data.
    db.execute(f'DELETE FROM {TABLE}')
    for row in history:
        validate_record(row)
        db.execute(f'INSERT OR REPLACE INTO {TABLE} VALUES (?,?,?)',(row['kind'],row['id'],json.dumps(row,ensure_ascii=False,separators=(',',':'),sort_keys=True)))
    db.commit()


def sqlalchemy_records(db):
    # Existing C6 routes use SQLAlchemy. Read only; do not create an empty DB.
    from sqlalchemy import text
    if not db.dialect.has_table(db,TABLE):return []
    rows=list(db.execute(text(f'SELECT kind,task_id,record FROM {TABLE} ORDER BY kind,task_id')))
    if len(rows)>MAX_ROWS:raise ValueError('History row limit')
    result=[]
    for kind,uid,raw in rows:
        row=validate_record(json.loads(raw))
        if row['kind']!=kind or row['id']!=uid:raise ValueError('History row identity mismatch')
        result.append(row)
    return result
BINDINGS='f1_restored_exploration_bindings'

def member_digest(member):
    from c3_changes import digest
    return digest({k:member.get(k) for k in ('id','kind','candidateId','graphId','graphVersion','planetId','identityKey','title','nodeVersion','nodeDigest')})


def capture_bindings(snapshot,home,root):
    """Freeze only a real original E5 collection resolved by the signed
    C4 commit+blueprint path. Uncollected candidates remain absent.
    The isolated snapshot is opened read-only; the original DB is untouched.
    """
    from sqlalchemy import create_engine
    import e5_progress,library_api
    path=Path(snapshot).resolve();engine=create_engine('sqlite://',creator=lambda:sqlite3.connect(path.as_uri()+'?mode=ro',uri=True))
    out={}
    try:
        with engine.connect() as db:
            ctx=library_api.context(home,root,db);state=e5_progress.state(db)
            entities,_=e5_progress.canonical_members(db,ctx)
            for scope in state['scopes'].values():
                for stage in scope['stages']:
                    for member in stage['members']:
                        if member.get('kind')!='candidate' or member.get('knowledgeId'):continue
                        proof=e5_progress.exact_c4_mapping(db,root,member,entities,home,binding=True)
                        if not proof:continue
                        if proof['memberDigest']!=member_digest(member):raise ValueError('Exploration collection identity mismatch')
                        out[proof['memberDigest']]=proof
    finally:engine.dispose()
    if len(out)>MAX_ROWS:raise ValueError('Exploration binding limit')
    return list(out.values())


def install_bindings(db,rows):
    if not rows:return
    db.execute(f'CREATE TABLE IF NOT EXISTS {BINDINGS}(member_digest TEXT PRIMARY KEY,record TEXT NOT NULL)')
    for row in rows:
        check_binding(row)
        db.execute(f'INSERT OR REPLACE INTO {BINDINGS} VALUES (?,?)',(row['memberDigest'],json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(',',':'))))
    db.commit()


def check_binding(row):
    keys={'memberDigest','knowledgeId','noteId','planetId','commitId','proposalId','originalInstance','commitVersion','commitDigest','blueprintDigest','memberVersion','graphVersion','graphProofDigest'}
    if not isinstance(row,dict) or set(row)!=keys:raise ValueError('Invalid collection binding')
    for k in ('knowledgeId','noteId','planetId','commitId','proposalId'):
        if not ident(row[k]):raise ValueError('Invalid collection identity')
    for k in ('memberDigest','originalInstance','commitDigest','blueprintDigest'):
        if not isinstance(row[k],str) or not re.fullmatch('[0-9a-f]{64}',row[k]):raise ValueError('Invalid collection digest')
    for k in ('commitVersion','memberVersion','graphVersion'):
        if integer(row[k]) is None:raise ValueError('Invalid collection version')
    if row['graphProofDigest'] is not None and (not isinstance(row['graphProofDigest'],str) or not re.fullmatch('[0-9a-f]{64}',row['graphProofDigest'])):raise ValueError('Invalid graph proof')
    return row


def audit_bindings(db):
    if not table(db,BINDINGS):return 0
    from c3_changes import digest
    rows=db.execute(f'SELECT member_digest,record FROM {BINDINGS}').fetchall()
    if len(rows)>MAX_ROWS:raise ValueError('Exploration binding limit')
    if not table(db,'c4_commits') or not table(db,'c4_blueprints'):raise ValueError('Missing actual collection receipts')
    for key,raw in rows:
        proof=check_binding(json.loads(raw))
        if proof['memberDigest']!=key:raise ValueError('Collection key mismatch')
        receipt=db.execute('SELECT c.result,b.state FROM c4_commits c JOIN c4_blueprints b ON b.id=c.proposal AND b.instance=c.instance WHERE c.id=? AND c.instance=? AND c.proposal=? AND c.version=?',(proof['commitId'],proof['originalInstance'],proof['proposalId'],proof['commitVersion'])).fetchone()
        if not receipt or digest(json.loads(receipt[0]))!=proof['commitDigest'] or digest(json.loads(receipt[1]))!=proof['blueprintDigest']:raise ValueError('Collection receipt changed')
    return len(rows)


def restored_binding(db,root,member,entities):
    """Read-only proof fallback only for an independent restored namespace.
    Old lineage can establish collection facts but never executable approval.
    """
    from sqlalchemy import text
    from c3_changes import digest
    manifest=json.loads((Path(root)/'universe.json').read_text('utf8'))
    if not manifest.get('profileInstanceId') or not db.dialect.has_table(db,BINDINGS):return None
    key=member_digest(member)
    raw=db.scalar(text(f'SELECT record FROM {BINDINGS} WHERE member_digest=:key'),dict(key=key))
    if not raw:return None
    try:
        p=check_binding(json.loads(raw));kid=p['knowledgeId'];entity=entities.get(kid)
        if not entity or p['memberDigest']!=key or p['memberVersion']!=member['graphVersion'] or p['planetId']!=member['planetId'] or p['noteId']!=member['identityKey'].removeprefix('note:') or entity['noteId']!=p['noteId'] or p['planetId'] not in entity['planetIds']:return None
        rows=db.execute(text('SELECT c.result,b.state FROM c4_commits c JOIN c4_blueprints b ON b.id=c.proposal AND b.instance=c.instance WHERE c.id=:id AND c.instance=:i AND c.proposal=:pid AND c.version=:v'),dict(id=p['commitId'],i=p['originalInstance'],pid=p['proposalId'],v=p['commitVersion'])).first()
        if not rows:return None
        receipt,blueprint=map(json.loads,rows)
        if digest(receipt)!=p['commitDigest'] or digest(blueprint)!=p['blueprintDigest'] or blueprint.get('status')!='committed':return None
        guard=blueprint.get('c5Guard') or {};draft=blueprint.get('draft',{})
        if member['candidateId'] not in guard.get('selected',[]) or guard.get('digest')!=digest(draft) or draft.get('planetId')!=p['planetId']:return None
        if 'cliProposal' in guard:
            graph=blueprint.get('cliGraph')
            if not isinstance(graph,list) or len(graph)!=3 or graph[0]!=member['graphId'] or graph[1]!=p['graphVersion'] or graph[2]!=digest(sorted(i['id'] for i in draft['knowledge'])) or not blueprint.get('cliTask'):return None
        elif guard.get('graphId')!=member['graphId'] or guard.get('version')!=p['graphVersion']:return None
        if p['graphVersion']!=member['graphVersion'] and (not p['graphProofDigest'] or p['graphProofDigest']!=member.get('nodeDigest')):return None
        if not any(r.get('itemId')==member['candidateId'] and r.get('knowledgeId')==kid and r.get('noteId')==p['noteId'] and r.get('planetId')==p['planetId'] for r in receipt.get('createdKnowledge',[])+receipt.get('reusedKnowledge',[])):return None
        return p
    except (TypeError,ValueError,KeyError):return None