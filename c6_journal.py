"""C6 local task/guide journal. History is instance-specific and never a grant."""
from contextlib import contextmanager
from datetime import datetime,timezone
from hashlib import sha256
import json,re,sqlite3
from time import time,monotonic
from threading import RLock
from typing import Literal
from uuid import uuid4
from fastapi import APIRouter,Depends,HTTPException
from pydantic import Field
from sqlalchemy import text
import notes,library_api,guide_api,guide_scopes,c3_changes as c3,c4_domain as c4,c5_analysis as c5
LOCK=RLock()
Kinds=Literal['fact','goal','evidence','suggestion']
TaskKind=Literal['approval','domain','analysis','maintenance']
class Config(c3.PathRequest):
    expectedRevision:int=Field(ge=0)
    name:str|None=Field(default=None,min_length=1,max_length=60)
    style:str|None=Field(default=None,max_length=300)
    retentionDays:int|None=Field(default=None,ge=1,le=36500)
class Conversation(c3.PathRequest):
    title:str=Field(min_length=1,max_length=120)
    recording:Literal['allow','exclude']
class ConversationEdit(c3.PathRequest):
    recording:Literal['allow','exclude']
class ConversationDraft(c3.PathRequest):
    conversationVersion:int=Field(ge=1);expectedRevision:int=Field(ge=0);prompt:str=Field(max_length=32000);editId:c3.KEY
class LegacyDraftClear(c3.PathRequest):
    expectedRevision:int=Field(ge=0)
class Memory(c3.PathRequest):
    conversationId:c3.KEY|None=None
    turnId:c3.KEY|None=None
    kind:Kinds;text:str=Field(min_length=1,max_length=2000)
class MemoryEdit(c3.PathRequest):
    expectedVersion:int=Field(ge=1);kind:Kinds;text:str=Field(min_length=1,max_length=2000)
class Recall(c3.PathRequest):
    query:str=Field(default='',max_length=500)
class Cleanup(c3.PathRequest):
    conversationIds:list[c3.KEY]|None=Field(default=None,max_length=200)
    before:str|int|None=None
    query:str|None=Field(default=None,max_length=500)
    memoryIds:list[c3.KEY]=Field(default_factory=list,max_length=200)
class CleanConfirm(c3.PathRequest):
    previewToken:c3.KEY
    selectedMemoryIds:list[c3.KEY]=Field(default_factory=list,max_length=1000)
class MemoryGrant(c3.PathRequest):
    conversationId:c3.KEY|None=None
    purpose:str=Field(min_length=1,max_length=32000)
    memoryIds:list[c3.KEY]=Field(default_factory=list,max_length=30)
    turnIds:list[c3.KEY]=Field(default_factory=list,max_length=12)
class MemoryConfirm(MemoryGrant):
    previewToken:c3.KEY
class TaskAction(c3.RequestVersion):
    previewToken:c3.KEY|None=None

def now():return int(time())
def fail(status,code,message):c3.fail(status,code,message)
def collapse(q):return ' '.join(q.casefold().split())
def tokens(s):return list(dict.fromkeys(re.findall(r'[\w]+',s.casefold(),flags=re.UNICODE)))[:200]
def before_stamp(value):
    if value is None:return None
    if type(value)==int:return value
    try:
        dt=datetime.fromisoformat(value.replace('Z','+00:00'))
        if dt.tzinfo is None:dt=dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp())
    except (ValueError,TypeError,OverflowError):fail(422,'time','清理日期无效')

class Service:
    def __init__(self,home,active,database,changes,domains,analyses):
        self.home=home;self.active=active;self.database=database;self.changes=changes;self.domains=domains;self.analyses=analyses
        self.clean_previews={};self.grant_previews={};self.grants={}
    def key(self,root):return guide_api.profile_id(root)
    def journal_file(self,root):return c3.local_state_path(self.home/"journal"/(self.key(root)+".sqlite3"))
    def exists(self,root):return self.journal_file(root).is_file()
    def check_secret(self,root,value):
        key=guide_api.load_profile(self.home,self.key(root))["key"]
        if key and key in c3.canonical(value):fail(422,"secret","请勿在记忆、名称或风格中保存服务密钥")
    @contextmanager
    def store(self,root):
        file=self.journal_file(root)
        file.parent.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(file,timeout=10);db.row_factory=sqlite3.Row
        try:
            db.execute('PRAGMA secure_delete=ON');db.execute('PRAGMA foreign_keys=ON')
            db.executescript("""
CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, name TEXT NOT NULL, style TEXT NOT NULL, retention_days INTEGER);
CREATE TABLE IF NOT EXISTS conversations (id TEXT PRIMARY KEY,title TEXT NOT NULL,recording TEXT NOT NULL,created_at INTEGER NOT NULL,updated_at INTEGER NOT NULL,revision INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS turns (id TEXT PRIMARY KEY,conversation_id TEXT NOT NULL REFERENCES conversations(id),prompt TEXT NOT NULL,reply TEXT NOT NULL,at INTEGER NOT NULL,kind TEXT NOT NULL,proposal_id TEXT,proposal_kind TEXT);
CREATE TABLE IF NOT EXISTS summaries (turn_id TEXT PRIMARY KEY REFERENCES turns(id) ON DELETE CASCADE,classification TEXT NOT NULL,text TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS search_index (turn_id TEXT PRIMARY KEY REFERENCES turns(id) ON DELETE CASCADE,search_text TEXT NOT NULL,tokens TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS memories (id TEXT PRIMARY KEY,kind TEXT NOT NULL,text TEXT NOT NULL,version INTEGER NOT NULL,conversation_id TEXT,turn_id TEXT,source_status TEXT NOT NULL,created_at INTEGER NOT NULL,updated_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS task_receipts (kind TEXT NOT NULL,id TEXT NOT NULL,record TEXT NOT NULL,PRIMARY KEY(kind,id));
CREATE TABLE IF NOT EXISTS cleaned_tasks (kind TEXT NOT NULL,id TEXT NOT NULL,at INTEGER NOT NULL,PRIMARY KEY(kind,id));
CREATE TABLE IF NOT EXISTS draft_policy (id INTEGER PRIMARY KEY CHECK(id=1),scrubbed INTEGER NOT NULL,legacy_prompt TEXT NOT NULL,legacy_revision INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS conversation_drafts (conversation_id TEXT PRIMARY KEY REFERENCES conversations(id),revision INTEGER NOT NULL,prompt TEXT NOT NULL,edit_id TEXT);
CREATE TABLE IF NOT EXISTS submitted_draft_edits (conversation_id TEXT NOT NULL REFERENCES conversations(id),edit_id TEXT NOT NULL,PRIMARY KEY(conversation_id,edit_id));
""")
            yield db
            db.commit()
        except Exception:
            db.rollback();raise
        finally:db.close()
    def has_conversations(self,root):
        if not self.exists(root):return False
        with LOCK,self.store(root) as db:return db.execute('SELECT 1 FROM conversations LIMIT 1').fetchone() is not None
    def draft_mode(self,root):
        if not self.exists(root):return False
        with LOCK,self.store(root) as db:return db.execute('SELECT 1 FROM draft_policy WHERE id=1').fetchone() is not None
    def activate_drafts(self,root):
        # Permanent write fence first. A late old workspace-wide CAS cannot
        # reinsert excluded text after migration, including after process loss.
        # Only an unmistakably pre-C6 (no C6 conversations) old draft is
        # recoverable through its own independent, explicit entry.
        engine=self.database(root)
        with LOCK,self.store(root) as j:
            policy=j.execute('SELECT * FROM draft_policy WHERE id=1').fetchone()
            if policy is None:
                with engine.begin() as db:legacy=guide_api.read_state(db)['prompt']
                if j.execute('SELECT 1 FROM conversations LIMIT 1').fetchone():legacy=''
                j.execute('INSERT INTO draft_policy VALUES(1,0,?,0)',(legacy,))
            elif policy['scrubbed']:return dict(active=True,legacyAvailable=bool(policy['legacy_prompt']))
        # Clear only the obsolete shared prompt. Other guide decisions and
        # all knowledge data remain exactly as before. Secure deletion and
        # one-time compaction remove historic freed SQLite pages as well.
        had_state=False
        with engine.begin() as db:
            db.exec_driver_sql('PRAGMA secure_delete=ON')
            had_state=db.dialect.has_table(db,'guide_state')
            if had_state:
                state=guide_api.read_state(db)
                if state['prompt']:
                    state['prompt']='';state['revision']+=1
                    db.execute(text('UPDATE guide_state SET record=:record WHERE id=1'),dict(record=json.dumps(state,ensure_ascii=False)))
        if had_state:
            with engine.connect().execution_options(isolation_level='AUTOCOMMIT') as conn:
                conn.exec_driver_sql('PRAGMA secure_delete=ON')
                conn.exec_driver_sql('VACUUM')
                if conn.exec_driver_sql('PRAGMA journal_mode').scalar().lower()=='wal':conn.exec_driver_sql('PRAGMA wal_checkpoint(TRUNCATE)')
        with LOCK,self.store(root) as j:
            j.execute('UPDATE draft_policy SET scrubbed=1 WHERE id=1')
            row=j.execute('SELECT legacy_prompt FROM draft_policy WHERE id=1').fetchone()
            return dict(active=True,legacyAvailable=bool(row['legacy_prompt']))
    def legacy_draft(self,root,clear=None):
        with self.store(root) as db:
            row=db.execute('SELECT * FROM draft_policy WHERE id=1').fetchone()
            if not row:return dict(prompt='',revision=0,available=False)
            if clear is not None:
                if row['legacy_revision']!=clear.expectedRevision:fail(409,'draft-version','独立旧草稿版本已变化')
                db.execute("UPDATE draft_policy SET legacy_prompt='',legacy_revision=legacy_revision+1 WHERE id=1")
                row=db.execute('SELECT * FROM draft_policy WHERE id=1').fetchone()
            return dict(prompt=row['legacy_prompt'],revision=row['legacy_revision'],available=bool(row['legacy_prompt']))
    def draft_row(self,db,uid):
        row=db.execute('SELECT * FROM conversation_drafts WHERE conversation_id=?',(uid,)).fetchone()
        return dict(revision=row['revision'],prompt=row['prompt'],editId=row['edit_id']) if row else dict(revision=0,prompt='',editId=None)
    def draft_public(self,conv,draft):
        return dict(conversationId=conv['id'],recording=conv['recording'],conversationVersion=conv['revision'],revision=draft['revision'],prompt=draft['prompt'] if conv['recording']=='allow' else '',editId=draft['editId'] if conv['recording']=='allow' else None)
    def write_draft(self,root,uid,data=None):
        with self.store(root) as db:
            conv=self.conv_row(db,uid);old=self.draft_row(db,uid)
            if data is None:return self.draft_public(conv,old)
            if conv['recording']!='allow':fail(403,'excluded-draft','排除会话的草稿只能保留在内存')
            if conv['revision']!=data.conversationVersion or old['revision']!=data.expectedRevision:fail(409,'draft-version','会话或草稿版本变化，旧请求不能覆盖')
            if db.execute('SELECT 1 FROM submitted_draft_edits WHERE conversation_id=? AND edit_id=?',(uid,data.editId)).fetchone():fail(409,'draft-submitted','本编辑已经发送，不能重新保存')
            self.check_secret(root,data.prompt)
            if data.editId==old['editId'] and data.prompt!=old['prompt']:fail(409,'draft-edit','编辑身份不能改写正文')
            if data.editId==old['editId'] and data.prompt==old['prompt']:return self.draft_public(conv,old)
            db.execute('INSERT OR REPLACE INTO conversation_drafts VALUES(?,?,?,?)',(uid,old['revision']+1,data.prompt,data.editId))
            return self.draft_public(conv,self.draft_row(db,uid))
    def clear_conversation_draft(self,db,uid):
        old=self.draft_row(db,uid)
        db.execute("INSERT OR REPLACE INTO conversation_drafts VALUES(?,?,'',NULL)",(uid,old['revision']+1))
    def finish_draft(self,db,conv,prompt,edit):
        # Permanently retire the submitted edit identity, even if a retry
        # acquires a newer CAS revision. Preserve different/newer edits,
        # including the same text typed again with a distinct edit identity.
        uid=conv['id'];old=self.draft_row(db,uid)
        if edit:db.execute('INSERT OR IGNORE INTO submitted_draft_edits VALUES(?,?)',(uid,edit))
        clear=bool(edit and old['editId']==edit and old['prompt']==prompt)
        db.execute('INSERT OR REPLACE INTO conversation_drafts VALUES(?,?,?,?)',(uid,old['revision']+1,'' if clear else old['prompt'],None if clear else old['editId']))
        return self.draft_public(conv,self.draft_row(db,uid))
    def setting(self,db):
        row=db.execute('SELECT * FROM settings WHERE id=1').fetchone()
        return dict(revision=row['revision'],name=row['name'],style=row['style'],retentionDays=row['retention_days']) if row else dict(revision=0,name='向导',style='',retentionDays=None)
    def settings(self,root,data=None):
        with self.store(root) as db:
            old=self.setting(db)
            if data is None:return old
            if old['revision']!=data.expectedRevision:fail(409,'settings-version','记忆设置已变化，请重新读取')
            current={**old,**data.model_dump(exclude_unset=True,exclude={'path','expectedRevision'})}
            if current['name'] is None or current['style'] is None:fail(422,'persona','名称和风格不能为 null')
            self.check_secret(root,[current['name'],current['style']])
            if current!=old:
                current['revision']+=1
                db.execute('INSERT OR REPLACE INTO settings VALUES(1,?,?,?,?)',(current['revision'],current['name'],current['style'],current['retentionDays']))
            return current
    def conv_row(self,db,uid):
        row=db.execute('SELECT c.*, (SELECT COUNT(*) FROM turns t WHERE t.conversation_id=c.id) AS count FROM conversations c WHERE c.id=?',(uid,)).fetchone()
        if not row:fail(404,'conversation','当前工作区不存在该会话')
        return row
    def conv_public(self,row):
        return dict(id=row['id'],title=row['title'],recording=row['recording'],createdAt=row['created_at'],updatedAt=row['updated_at'],version=row['revision'],turnCount=row['count'])
    def conversations(self,root):
        with self.store(root) as db:return [self.conv_public(self.conv_row(db,x['id'])) for x in db.execute('SELECT id FROM conversations ORDER BY updated_at DESC')]
    def conversation(self,root,uid):
        with self.store(root) as db:
            row=self.conv_row(db,uid)
            qs=db.execute('SELECT * FROM turns WHERE conversation_id=? ORDER BY at,rowid',(uid,)).fetchall()
            return dict(conversation=self.conv_public(row),turns=[self.turn_public(x,row['title']) for x in qs],
                summary=[dict(turnId=x['turn_id'],classification=x['classification'],text=x['text']) for x in db.execute('SELECT s.* FROM summaries s JOIN turns t ON t.id=s.turn_id WHERE t.conversation_id=? ORDER BY t.at,t.rowid',(uid,))],
                index=[dict(turnId=x['turn_id'],tokens=json.loads(x['tokens'])) for x in db.execute('SELECT i.* FROM search_index i JOIN turns t ON t.id=i.turn_id WHERE t.conversation_id=? ORDER BY t.at,t.rowid',(uid,))])
    def create_conversation(self,root,data):
        self.check_secret(root,data.title)
        uid=str(uuid4())
        with self.store(root) as db:
            db.execute('INSERT INTO conversations VALUES(?,?,?,?,?,1)',(uid,data.title,data.recording,now(),now()))
            return self.conv_public(self.conv_row(db,uid))
    def recording(self,root,uid,data):
        with self.store(root) as db:
            r=self.conv_row(db,uid)
            if r['recording']!=data.recording:
                db.execute('UPDATE conversations SET recording=?,updated_at=?,revision=revision+1 WHERE id=?',(data.recording,now(),uid))
                self.clear_conversation_draft(db,uid)
            return self.conv_public(self.conv_row(db,uid))
    def chat_context(self,root,uid,conversation_version=None,draft_edit_id=None,prompt=''):
        with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK,c5.LOCK,LOCK:
            self.active(str(root))
            if uid or self.draft_mode(root):self.activate_drafts(root)
            self.cleanup_due(root)
            with self.store(root) as db:
                settings=self.setting(db);conv=self.conv_row(db,uid) if uid else None
                if not conv and (conversation_version is not None or draft_edit_id):fail(422,'draft-context','草稿身份必须属于明确会话')
                if conv and (conversation_version is None or conv['revision']!=conversation_version):fail(409,'conversation-version','须使用当前会话记录版本；旧请求不得跨排除或重新允许继续')
                if conv and conv['recording']=='allow' and not draft_edit_id:
                    old=self.draft_row(db,uid)
                    if old['prompt']==prompt:draft_edit_id=old['editId']
                if conv and draft_edit_id and db.execute('SELECT 1 FROM submitted_draft_edits WHERE conversation_id=? AND edit_id=?',(uid,draft_edit_id)).fetchone():fail(409,'draft-submitted','本编辑已发送，不能重放')
                return settings,(conv['revision'] if conv and conv['recording']=='allow' else None),draft_edit_id
    def record_chat(self,root,uid,revision,prompt,result,draft_edit_id=None):
        if uid is None or revision is None:return None,None
        with LOCK,self.store(root) as db:
            conv=self.conv_row(db,uid)
            if conv['recording']!='allow' or conv['revision']!=revision:return None,None
            reply=result.get('reply')
            if not isinstance(reply,str):return None,None
            proposal=result.get('proposal') or result.get('domainProposal')
            pid=proposal.get('proposalId') if isinstance(proposal,dict) else None
            pkind=('domain' if result.get('domainProposal') else 'approval') if pid else None
            kind='candidate' if pid else 'exchange'
            uid2=str(uuid4())
            db.execute('INSERT INTO turns VALUES(?,?,?,?,?,?,?,?)',(uid2,uid,prompt,reply,now(),kind,pid,pkind))
            summary=('未批准候选 · ' if pid else '未确认对话 · ')+prompt[:280]+' / '+reply[:280]
            db.execute('INSERT INTO summaries VALUES(?,?,?)',(uid2,kind,summary))
            indexed=collapse(prompt+' '+reply)
            db.execute('INSERT INTO search_index VALUES(?,?,?)',(uid2,indexed,json.dumps(tokens(indexed),ensure_ascii=False)))
            db.execute('UPDATE conversations SET updated_at=? WHERE id=?',(now(),uid))
            return uid2,self.finish_draft(db,conv,prompt,draft_edit_id)
    def turn_public(self,row,title=None):
        return dict(id=row['id'],conversationId=row['conversation_id'],title=title,prompt=row['prompt'],reply=row['reply'],at=row['at'],kind=row['kind'],proposalId=row['proposal_id'],proposalKind=row['proposal_kind'])
    def memory_public(self,row):
        return dict(id=row['id'],kind=row['kind'],text=row['text'],version=row['version'],conversationId=row['conversation_id'],turnId=row['turn_id'],sourceStatus=row['source_status'],sourceCleared=row['source_status']=='source-cleared',createdAt=row['created_at'],updatedAt=row['updated_at'])
    def memories(self,root):
        with self.store(root) as db:return [{**self.memory_public(r),'retrievalAllowed':not r['conversation_id'] or self.conv_row(db,r['conversation_id'])['recording']=='allow'} for r in db.execute('SELECT * FROM memories ORDER BY updated_at DESC,rowid DESC')]
    def create_memory(self,root,data):
        self.check_secret(root,data.text)
        with self.store(root) as db:
            if data.conversationId:
                conv=self.conv_row(db,data.conversationId)
                if conv['recording']!='allow':fail(403,'excluded','排除会话不得创建长期记忆')
            if data.turnId:
                turn=db.execute('SELECT * FROM turns WHERE id=?',(data.turnId,)).fetchone()
                if not turn or not data.conversationId or turn['conversation_id']!=data.conversationId:fail(404,'turn','长期记忆原始来源不属于获准会话')
            if data.conversationId and not data.turnId:fail(422,'turn','请明确选择原始对话轮次')
            uid=str(uuid4());status='available' if data.turnId else 'independent'
            db.execute('INSERT INTO memories VALUES(?,?,?,?,?,?,?,?,?)',(uid,data.kind,data.text,1,data.conversationId,data.turnId,status,now(),now()))
            return self.memory_public(db.execute('SELECT * FROM memories WHERE id=?',(uid,)).fetchone())
    def edit_memory(self,root,uid,data):
        self.check_secret(root,data.text)
        with self.store(root) as db:
            row=db.execute('SELECT * FROM memories WHERE id=?',(uid,)).fetchone()
            if not row:fail(404,'memory','长期记忆不存在')
            if row['version']!=data.expectedVersion:fail(409,'memory-version','记忆版本已变化')
            if row['text']!=data.text or row['kind']!=data.kind:db.execute('UPDATE memories SET text=?,kind=?,version=version+1,updated_at=? WHERE id=?',(data.text,data.kind,now(),uid))
            return self.memory_public(db.execute('SELECT * FROM memories WHERE id=?',(uid,)).fetchone())
    def search(self,root,query,generic=False):
        q=collapse(query)
        with self.store(root) as db:
            # Use actual persistent index, not a model or a cached answer.
            rows=db.execute("""SELECT t.*,c.title FROM search_index i JOIN turns t ON t.id=i.turn_id JOIN conversations c ON c.id=t.conversation_id WHERE c.recording='allow' AND (?='' OR instr(i.search_text,?)>0) ORDER BY t.at DESC,t.rowid DESC LIMIT 100""",(q,q)).fetchall()
            ms=db.execute("""SELECT m.* FROM memories m LEFT JOIN conversations c ON c.id=m.conversation_id WHERE m.conversation_id IS NULL OR c.recording='allow' ORDER BY m.updated_at DESC,m.rowid DESC LIMIT 500""").fetchall()
            memories=[self.memory_public(r) for r in ms if generic or not q or q in collapse(r['text'])]
            return dict(query=query,memories=memories[:100],turns=[self.turn_public(r,r['title']) for r in rows])
    def recall(self,root,query):
        generic=not query.strip() or any(s in query for s in ('上次定了什么','还有什么没做','上次的目标','回忆上次','已确认目标'))
        result=self.search(root,query,generic)
        if generic:
            # General recall returns confirmed long-term items, not a private
            # raw transcript or model-generated assertions.
            result['turns']=[]
        ms=result['memories'];result.update(found=bool(ms or result['turns']),confirmedGoals=[x for x in ms if x['kind']=='goal'],pendingSuggestions=[x for x in ms if x['kind']=='suggestion'])
        result['message']='以下为当前工作区明确保留的记忆或原始交流；候选建议不是已执行事实。' if result['found'] else '当前工作区没有获准保留的相关记忆或历史，不能确认这段经历。'
        return result
    def cleanup_selection(self,db,data):
        wanted=data.conversationIds
        if wanted is not None:
            if len(set(wanted))!=len(wanted):fail(422,'cleanup-selection','会话重复选择')
            for uid in wanted:self.conv_row(db,uid)
        cutoff=before_stamp(data.before)
        if wanted is None and cutoff is None and not data.query and not data.memoryIds:fail(422,'cleanup-selection','须明确时间、会话、主题或长期记忆')
        q=collapse(data.query or '')
        rows=list(db.execute('SELECT t.*,i.search_text FROM turns t JOIN search_index i ON i.turn_id=t.id'))
        selected=[r['id'] for r in rows if (wanted is None or r['conversation_id'] in wanted) and (cutoff is None or r['at']<cutoff) and (not q or q in r['search_text'])] if wanted is not None or cutoff is not None or q else []
        conv_ids=sorted({r['conversation_id'] for r in rows if r['id'] in selected})
        mems=[m for m in db.execute('SELECT * FROM memories') if m['turn_id'] in selected or m['id'] in data.memoryIds]
        if set(data.memoryIds)-{m['id'] for m in mems}:fail(404,'memory','指定长期记忆不存在')
        summary_count=sum(db.execute('SELECT 1 FROM summaries WHERE turn_id=?',(uid,)).fetchone() is not None for uid in selected)
        index_count=sum(db.execute('SELECT 1 FROM search_index WHERE turn_id=?',(uid,)).fetchone() is not None for uid in selected)
        current=dict(turnIds=sorted(selected),conversationIds=conv_ids,turnCount=len(selected),summaryCount=summary_count,indexCount=index_count,memories=[self.memory_public(m) for m in mems])
        return current
    def cleanup_preview(self,root,data):
        with self.store(root) as db:
            current=self.cleanup_selection(db,data)
            token=uuid4().hex;self.clean_previews[token]=dict(key=self.key(root),request=data.model_dump(),signature=c3.digest(current),expires=monotonic()+300)
            if len(self.clean_previews)>500:self.clean_previews.pop(next(iter(self.clean_previews)))
            return {**current,'previewToken':token,'expiresAt':now()+300}
    def delete_rows(self,db,current,selected):
        if len(set(selected))!=len(selected) or not set(selected)<={m['id'] for m in current['memories']}:fail(422,'cleanup-selection','仅能删除本次逐项勾选的记忆')
        linked=[]
        for uid in current['turnIds']:
            row=db.execute('SELECT proposal_kind,proposal_id FROM turns WHERE id=?',(uid,)).fetchone()
            if row and row['proposal_id']:linked.append((row['proposal_kind'],row['proposal_id']))
            db.execute('DELETE FROM search_index WHERE turn_id=?',(uid,))
            db.execute('DELETE FROM summaries WHERE turn_id=?',(uid,))
            db.execute("UPDATE memories SET source_status='source-cleared',version=version+1,updated_at=? WHERE turn_id=?",(now(),uid))
            db.execute('DELETE FROM turns WHERE id=?',(uid,))
        for uid in selected:db.execute('DELETE FROM memories WHERE id=?',(uid,))
        for uid in current['conversationIds']:
            db.execute('UPDATE conversations SET updated_at=?,revision=revision+1 WHERE id=?',(now(),uid))
            if not db.execute('SELECT 1 FROM turns WHERE conversation_id=? LIMIT 1',(uid,)).fetchone():db.execute("UPDATE conversations SET title='已清理会话' WHERE id=?",(uid,))
        for kind,uid in linked:
            db.execute('INSERT OR REPLACE INTO cleaned_tasks VALUES(?,?,?)',(kind,uid,now()))
            meta=db.execute('SELECT record FROM task_receipts WHERE kind=? AND id=?',(kind,uid)).fetchone()
            if meta:
                safe=json.loads(meta['record']);safe.update(status='invalidated',label='来源已清理',sourceRefs=[],scopeId=None,checkpoint=None)
                db.execute('UPDATE task_receipts SET record=? WHERE kind=? AND id=?',(c3.canonical(safe),kind,uid))
        return dict(deletedTurns=current['turnCount'],deletedSummaries=current['summaryCount'],deletedIndexes=current['indexCount'],deletedMemoryIds=list(selected),retainedMemoryIds=[m['id'] for m in current['memories'] if m['id'] not in selected],conversationIds=current['conversationIds']),linked
    def cleanup_confirm(self,root,data):
        saved=self.clean_previews.get(data.previewToken)
        if not saved or saved['key']!=self.key(root) or saved['expires']<monotonic():fail(409,'cleanup-preview','清理预览已经失效')
        with self.store(root) as db:
            current=self.cleanup_selection(db,Cleanup.model_validate(saved['request']))
            if c3.digest(current)!=saved['signature']:fail(409,'cleanup-preview','清理范围已变化，请重新预览')
            result,links=self.delete_rows(db,current,data.selectedMemoryIds)
        self.clean_previews.pop(data.previewToken,None);self.purge_plans(root,links)
        return result
    def cleanup_due(self,root):
        with self.store(root) as db:
            days=self.setting(db)['retentionDays']
            if days is None:return dict(deletedTurns=0,deletedSummaries=0,deletedIndexes=0,deletedMemoryIds=[],retainedMemoryIds=[],conversationIds=[])
            current=self.cleanup_selection(db,Cleanup(path=str(root),before=now()-days*86400))
            result,links=self.delete_rows(db,current,[])
        self.purge_plans(root,links);return result
    def purge_plans(self,root,links):
        # Formal learning/knowledge and actual transaction receipts are
        # independent. Only unconfirmed, linked conversation drafts disappear.
        if not links:return
        for kind,uid in set(links):
            if kind=='approval':
                plans=self.changes.local_plans(root);p=plans.get(uid)
                if p and p['status']!='committed':plans.pop(uid,None);self.changes.save_checkpoints(root)
            elif kind=='domain':
                plans=self.domains.local(root);p=plans.pop(uid,None)
                if p:self.domains.pause_save(root)
                with self.database(root).begin() as db:
                    if db.dialect.has_table(db,'c4_blueprints'):db.execute(text('DELETE FROM c4_blueprints WHERE instance=:i AND id=:p'),dict(i=self.domains.ident(root),p=uid))
    def grant_items(self,root,data):
        if len(set(data.memoryIds))!=len(data.memoryIds) or len(set(data.turnIds))!=len(data.turnIds) or not data.memoryIds and not data.turnIds:fail(422,'memory-grant','须明确选择外发内容')
        with self.store(root) as db:
            destination=self.conv_row(db,data.conversationId) if data.conversationId else None
            if destination and destination['recording']!='allow':fail(403,'excluded','排除会话不接受长期记忆外发')
            destination_revision=destination['revision'] if destination else None
            items=[]
            for uid in data.memoryIds:
                row=db.execute("""SELECT m.* FROM memories m LEFT JOIN conversations c ON c.id=m.conversation_id WHERE m.id=? AND (m.conversation_id IS NULL OR c.recording='allow')""",(uid,)).fetchone()
                if not row:fail(403,'memory-grant','记忆已删除或被排除')
                source_revision=self.conv_row(db,row['conversation_id'])['revision'] if row['conversation_id'] else None
                items.append(dict(id=uid,kind=row['kind'],text=row['text'],version=row['version'],sourceRevision=source_revision,destinationRevision=destination_revision))
            for uid in data.turnIds:
                row=db.execute("SELECT t.* FROM turns t JOIN conversations c ON c.id=t.conversation_id WHERE t.id=? AND c.recording='allow'",(uid,)).fetchone()
                if not row:fail(403,'memory-grant','原始对话已清理或被排除')
                excerpt=row['prompt']+'\n'+row['reply']
                if len(excerpt)>2000:fail(422,'memory-grant','原始对话超过单条授权容量；请先明确保存较短长期记忆')
                items.append(dict(id=uid,kind='unconfirmed-exchange',text=excerpt,version=c3.digest([row['prompt'],row['reply']]),sourceRevision=self.conv_row(db,row['conversation_id'])['revision'],destinationRevision=destination_revision))
            return items
    def grant_preview(self,root,data):
        profile=guide_api.load_profile(self.home,self.key(root))
        if not guide_api.ready(profile):fail(409,'service','先配置模型服务')
        items=self.grant_items(root,data);self.check_secret(root,[items,data.purpose])
        token=uuid4().hex;binding=dict(key=self.key(root),request=data.model_dump(),items=c3.digest(items),config=list(guide_scopes.config_key(profile)),expires=monotonic()+300)
        self.grant_previews[token]=binding
        if len(self.grant_previews)>500:self.grant_previews.pop(next(iter(self.grant_previews)))
        return dict(previewToken=token,items=items,purpose=data.purpose,model=guide_api.active_model(profile),service=guide_api.destination(profile),expiresAt=now()+300)
    def grant_confirm(self,root,data):
        saved=self.grant_previews.get(data.previewToken);profile=guide_api.load_profile(self.home,self.key(root))
        req=data.model_dump(exclude={'previewToken'})
        if not saved or saved['key']!=self.key(root) or saved['request']!=req or saved['expires']<monotonic() or saved['config']!=list(guide_scopes.config_key(profile)):fail(409,'memory-grant','记忆外发预览已经失效')
        if c3.digest(self.grant_items(root,MemoryGrant.model_validate(req)))!=saved['items']:fail(409,'memory-grant','记忆内容变化，须重新确认')
        token=uuid4().hex;self.grants[token]={**saved,'expires':monotonic()+300};self.grant_previews.pop(data.previewToken,None)
        if len(self.grants)>500:self.grants.pop(next(iter(self.grants)))
        return dict(grantToken=token)
    def admit_memory(self,root,token,prompt,conversation_id,profile,charge,payload_charge=None):
        with LOCK:
            grant=self.grants.get(token)
            if not grant or grant['key']!=self.key(root) or grant['expires']<monotonic() or grant['config']!=list(guide_scopes.config_key(profile)):fail(403,'memory-grant','记忆外发授权已失效')
            data=MemoryGrant.model_validate(grant['request'])
            if data.purpose!=prompt or data.conversationId!=conversation_id:fail(403,'memory-grant','记忆授权用途或会话不匹配')
            items=self.grant_items(root,data)
            if c3.digest(items)!=grant['items']:fail(403,'memory-grant','记录已变化、清除或被排除')
            texts=[i['text'] for i in items]
            if payload_charge is None:charge()
            else:payload_charge(texts)
            self.grants.pop(token,None)
            return texts,grant
    def verify_memory_late(self,root,grant):
        with LOCK:
            data=MemoryGrant.model_validate(grant['request'])
            if c3.digest(self.grant_items(root,data))!=grant['items']:fail(409,'memory-grant','记忆已删除、排除或变化，丢弃迟到回复')
    def ref_list(self,kind,plan):
        refs=[]
        if kind=='approval':
            candidates=[x.get('evidence') for x in plan.get('operations',[]) if x.get('evidence')]
        elif kind=='domain':
            candidates=[x.get('evidence') for x in plan.get('draft',{}).get('relations',[]) if x.get('evidence')]
        else:
            candidates=[{**r,'itemId':x['itemId']} for x in plan.get('provenance',[]) for r in x['evidence']]
        for x in candidates:
            if all(x.get(k) is not None for k in ('noteId','sourceVersion','offset','length')):
                row={k:x[k] for k in ('noteId','sourceVersion','offset','length')}
                if x.get('itemId'):row['itemId']=x['itemId']
                if row not in refs:refs.append(row)
        return refs
    def cleaned(self,root,kind,uid):
        with LOCK,self.store(root) as db:return db.execute("SELECT 1 FROM cleaned_tasks WHERE kind=? AND id=?",(kind,uid)).fetchone() is not None
    def execution_meta(self,p,prior=None):
        prior=prior or {};skill=p.get('skill') or {};scope=guide_scopes.SCOPES.get(p.get('scopeId'))
        model=scope.get('model') if scope else prior.get('model')
        service=scope.get('service') if scope else prior.get('service')
        # The native C3/C4 registration hook only runs after the matched
        # first/follow-up calls completed. Exact token/fee attribution is not
        # stored per old task, so mark unavailable rather than estimate.
        calls=2 if p['origin']=='native' and p.get('preview') else (prior.get('usage') or {}).get('calls',0 if not skill else None)
        return dict(skillId=skill.get('id') or prior.get('skillId'),skillVersion=skill.get('version') or prior.get('skillVersion'),model=model,service=service,
                    usage=dict(calls=calls,inputChars=None,outputTokens=None,feeUnknown=bool(model)),budget=dict(maxCalls=scope['maxCalls'],maxInputChars=scope['maxInputChars'],scopeShared=True) if scope else prior.get('budget'))
    def note_plan(self,root,kind,p):
        # Persist only opaque identity and counts, no candidate prose or
        # transient authority. Explicit pause stores an actual safe checkpoint.
        with LOCK,self.store(root) as db:
            previous=db.execute('SELECT record FROM task_receipts WHERE kind=? AND id=?',(kind,p['proposalId'])).fetchone()
            prior=json.loads(previous['record']) if previous else {}
            row=dict(id=p['proposalId'],kind=kind,status={'paused':'paused','cancelled':'cancelled','committed':'committed'}.get(p['status'],'pending'),version=p['version'],label='关系变更候选' if kind=='approval' else '建域/导入候选',origin=p.get('origin','manual'),scopeId=None,candidateCount=len(p.get('selected',[]) or []),receiptIds=[],sourceRefs=self.ref_list(kind,p),requiresReapproval=True,updatedAt=now(),checkpoint=None,**self.execution_meta(p,prior))
            db.execute('INSERT OR REPLACE INTO task_receipts VALUES(?,?,?)',(kind,row['id'],c3.canonical(row)))
    def list_tasks(self,root,db):
        with self.store(root) as j:
            rows={(x['kind'],x['id']):json.loads(x['record']) for x in j.execute('SELECT * FROM task_receipts')}
            for r in rows.values():
                if r['status'] in ('pending','running'):r.update(status='invalidated',requiresReapproval=True)
            clean={(r['kind'],r['id']) for r in j.execute('SELECT * FROM cleaned_tasks')}
        # Cleaned task tombstones are kept even after a process restart.
        c3plans=self.changes.local_plans(root);c4plans=self.domains.local(root)
        if db.dialect.has_table(db,'c4_blueprints'):
            for uid,raw in db.execute(text('SELECT id,state FROM c4_blueprints WHERE instance=:i'),dict(i=self.domains.ident(root))):
                if ('domain',uid) not in clean and uid not in c4plans:c4plans[uid]=json.loads(raw)
        for kind,plans in [('approval',c3plans),('domain',c4plans)]:
            for uid,p in plans.items():
                if (kind,uid) in clean:continue
                prior=rows.get((kind,uid),{});phase=p['status']
                status={'preview':'pending','paused':'paused','committed':'committed','cancelled':'cancelled'}.get(phase,'invalidated')
                if phase=='preview' and p.get('expiresAt',0)<now():status='invalidated'
                rows[(kind,uid)]=dict(id=uid,kind=kind,status=status,version=p['version'],label=p.get('title') or p.get('draft',{}).get('title') or ('关系变更候选' if kind=='approval' else '建域/导入候选'),
                    origin=p.get('origin','manual'),scopeId=p.get('scopeId') if phase=='preview' else None,candidateCount=len(p.get('selected') or []),receiptIds=prior.get('receiptIds',[]),sourceRefs=self.ref_list(kind,p),
                    requiresReapproval=phase!='committed',updatedAt=prior.get('updatedAt',now()),checkpoint={'proposalId':uid,'requiresFreshScope':True} if phase=='paused' else None,**self.execution_meta(p,prior))
        for kind,table,identity in [('approval','c3_commits',self.changes.identity(root)),('domain','c4_commits',self.domains.ident(root))]:
            if not db.dialect.has_table(db,table):continue
            for rid,uid,version in db.execute(text(f'SELECT id,proposal,version FROM {table} WHERE instance=:i ORDER BY rowid'),dict(i=identity)):
                old=rows.get((kind,uid),{});receipts=list(dict.fromkeys([*old.get('receiptIds',[]),rid]))
                # Previously committed plan may also have a deliberately
                # paused new continuation; historical receipts remain factual.
                status=old.get('status') if old.get('version',0)>version and old.get('status') in ('paused','pending','cancelled') else 'committed'
                rows[(kind,uid)]={**dict(id=uid,kind=kind,version=version,label='已提交实际变更',origin='manual',scopeId=None,candidateCount=0,sourceRefs=[],updatedAt=now(),checkpoint=None),**old,'receiptIds':receipts,'status':status,'requiresReapproval':status!='committed'}
        key=self.key(root)
        for uid,t in self.analyses.task_map(key).items():
            t=self.analyses.refresh(root,db,t);status={'ready':'pending','partial':'pending','running':'running','paused':'paused','failed':'failed','cancelled':'cancelled','invalidated':'invalidated'}.get(t['status'],'invalidated')
            rows[('analysis',uid)]=dict(id=uid,kind='analysis',status=status,version=t['version'],label='分支分析候选',origin='native',scopeId=t.get('scopeId') if status in ('running','pending') else None,candidateCount=sum(len(b.get('candidateIds',[])) for b in t['branches']),
                receiptIds=[r['changeId'] for r in t.get('receipts',[])],sourceRefs=self.ref_list('analysis',t),requiresReapproval=True,updatedAt=t.get('updatedAt',t.get('createdAt',now())),checkpoint=t.get('checkpoint'),skillId=t.get('skillId'),skillVersion=t.get('skillVersion'),model=t.get('model'),service=t.get('service'),usage=t.get('usage'),budget={k:t.get(k) for k in ('maxCalls','maxConcurrent','maxInputChars','maxOutputTokens','maxFeeCents')},branches=[{k:b.get(k) for k in ('id','label','model','status','reason','usage','candidateIds')} for b in t['branches']],missing=t.get('missing',[]))
        for keyrow in clean:
            if keyrow in rows and rows[keyrow]['status']!='committed':rows[keyrow].update(status='invalidated',label='来源已清理，需重新提出候选',scopeId=None,sourceRefs=[],requiresReapproval=True,checkpoint=None)
        # Restored task summaries are immutable workspace data, not plans.
        # They cannot populate local_plans/tasks or receive a current scope.
        import f1_transfer_history
        try:
            for historical in f1_transfer_history.sqlalchemy_records(db):
                rows.setdefault((historical['kind'],historical['id']),historical)
        except (ValueError,TypeError,KeyError):fail(409,'history-invalid','历史任务记录无法安全读取')
        return sorted(rows.values(),key=lambda r:(r['updatedAt'],r['id']),reverse=True)
    def task_detail(self,root,db,kind,uid):
        task=next((t for t in self.list_tasks(root,db) if t['kind']==kind and t['id']==uid),None)
        if not task:fail(404,'task','当前工作区不存在该任务')
        if task.get('historical'):return task
        if kind=='analysis':
            t=self.analyses.get_task(self.key(root),uid)
            return {**task,'analysis':self.analyses.snapshot(t)}
        table='c3_commits' if kind=='approval' else 'c4_commits'
        identity=self.changes.identity(root) if kind=='approval' else self.domains.ident(root)
        receipts=[]
        if db.dialect.has_table(db,table):
            for rec in db.scalars(text(f'SELECT result FROM {table} WHERE instance=:i AND proposal=:p ORDER BY rowid'),dict(i=identity,p=uid)):
                if not rec:continue
                actual=json.loads(rec);safe={k:actual.get(k) for k in ('changeId','proposalId','version','focusId')}
                if kind=='approval':safe['relations']=[{k:e.get(k) for k in ('id','node','target','kind','status')} for e in actual.get('relationStates',[])]
                else:safe.update(createdKnowledge=actual.get('createdKnowledge',[]),reusedKnowledge=actual.get('reusedKnowledge',[]),taskId=actual.get('taskId'),noteId=actual.get('noteId'))
                receipts.append(safe)
        task['receipts']=receipts
        plans=self.changes.local_plans(root) if kind=='approval' else self.domains.local(root)
        p=plans.get(uid)
        if p and task['status']=='pending' and task['label']!='来源已清理，需重新提出候选':
            current=p.get('preview') or {}
            live=self.changes.state(root,db)[-1]
            if current.get('baseRevision')==live:return {**task,'preview':current}
        return task
    def task_action(self,root,db,kind,uid,data,action):
        t=self.task_detail(root,db,kind,uid)
        if t.get('historical'):fail(409,'historical-task','异机恢复的历史任务只读，不能恢复、取消或重放；请重新提出并批准新任务')
        if t['version']!=data.version:fail(409,'task-version','任务版本已经变化')
        if kind=='analysis':
            a=self.analyses.get_task(self.key(root),uid)
            if action=='resume':
                if not data.previewToken:fail(409,'fresh-preview','恢复分析必须重新预览明确范围和模型')
                resumed=self.analyses.resume(root,db,a,data.previewToken)
                return {'task':self.task_detail(root,db,kind,uid),'analysis':resumed}
            self.analyses.stop(root,a,action)
            return {'task':self.task_detail(root,db,kind,uid)}
        if t['status'] not in ('pending','paused','invalidated') or t['label']=='来源已清理，需重新提出候选':fail(409,'task-finished','任务已结束或来源已清理，不能重放')
        if kind=='approval':
            p=self.changes.plan(root,uid)
            if action=='resume':
                if p['status']!='paused':fail(409,'resume','须明确暂停的检查点')
                p.update(origin='manual',scopeId=None,grantRevision=None)
                result=self.changes.revise(root,db,c3.PreviewRequest(path=str(root),proposalId=uid,expectedVersion=data.version))
                return dict(task=self.task_detail(root,db,kind,uid),preview=result)
            prior=p.copy()
            p.update(status='paused' if action=='pause' else 'cancelled',version=p['version']+1,expiresAt=0,grantRevision=None,scopeId=None)
            try:self.changes.save_checkpoints(root)
            except Exception:
                p.clear();p.update(prior);raise
        else:
            p=self.domains.saved(root,db,uid)
            if action=='resume':
                if p['status']!='paused':fail(409,'resume','须明确暂停的检查点')
                if p.get('c5Guard'):fail(409,'fresh-preview','该建域候选来自分析任务，必须从当前新授权分析闭包重新预览')
                p.update(origin='manual',scopeId=None,grantRevision=None)
                cls={'domain':c4.DomainRequest,'material':c4.MaterialRequest,'public':c4.PublicRequest}[p['kind']]
                result=self.domains.revise(root,db,cls(path=str(root),proposalId=uid,expectedVersion=data.version),p['kind'])
                return dict(task=self.task_detail(root,db,kind,uid),preview=result)
            prior=p.copy()
            p.update(status='paused' if action=='pause' else 'cancelled',version=p['version']+1,expiresAt=0,grantRevision=None,scopeId=None)
            try:self.domains.pause_save(root)
            except Exception:
                p.clear();p.update(prior);raise
            if p['kind']=='domain' and db.dialect.has_table(db,'c4_blueprints'):
                db.execute(text('UPDATE c4_blueprints SET state=:s WHERE instance=:i AND id=:id'),dict(s=c3.canonical({**p,'preview':None}),i=self.domains.ident(root),id=uid))
        self.note_plan(root,kind,p)
        row=next(x for x in self.list_tasks(root,db) if x['kind']==kind and x['id']==uid)
        with self.store(root) as j:
            j.execute('INSERT OR REPLACE INTO task_receipts VALUES(?,?,?)',(kind,uid,c3.canonical(row)))
        return {'task':self.task_detail(root,db,kind,uid)}
    def routes(self,authorize,read_authorize):
        api=APIRouter(prefix='/api/v2/journal',route_class=guide_api.RedactedRoute)
        def run(path,action,sweep=True):
            with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK,c5.LOCK,LOCK:
                root=self.active(path);self.activate_drafts(root)
                if sweep:self.cleanup_due(root)
                with self.database(root).begin() as db:return action(root,db)
        @api.post('/drafts/activate',dependencies=[Depends(authorize)])
        def activate(data:c3.PathRequest):return run(data.path,lambda r,d:self.activate_drafts(r))
        @api.get('/drafts/legacy',dependencies=[Depends(read_authorize)])
        def legacy_draft(path:str):return run(path,lambda r,d:self.legacy_draft(r))
        @api.post('/drafts/legacy-clear',dependencies=[Depends(authorize)])
        def clear_legacy(data:LegacyDraftClear):return run(data.path,lambda r,d:self.legacy_draft(r,data))
        @api.get('/conversations/{uid}/draft',dependencies=[Depends(read_authorize)])
        def get_draft(uid:str,path:str):return run(path,lambda r,d:self.write_draft(r,uid))
        @api.put('/conversations/{uid}/draft',dependencies=[Depends(authorize)])
        def put_draft(uid:str,data:ConversationDraft):return run(data.path,lambda r,d:self.write_draft(r,uid,data))
        @api.get('/settings',dependencies=[Depends(read_authorize)])
        def settings(path:str):return run(path,lambda r,d:self.settings(r))
        @api.put('/settings',dependencies=[Depends(authorize)])
        def setup(data:Config):
            def change(r,d):
                result=self.settings(r,data);self.cleanup_due(r);return result
            return run(data.path,change)
        @api.get('/conversations',dependencies=[Depends(read_authorize)])
        def conversations(path:str):return run(path,lambda r,d:self.conversations(r))
        @api.post('/conversations',dependencies=[Depends(authorize)])
        def new_conv(data:Conversation):return run(data.path,lambda r,d:self.create_conversation(r,data))
        @api.get('/conversations/{uid}',dependencies=[Depends(read_authorize)])
        def conversation(uid:str,path:str):return run(path,lambda r,d:self.conversation(r,uid))
        @api.put('/conversations/{uid}',dependencies=[Depends(authorize)])
        def record(uid:str,data:ConversationEdit):return run(data.path,lambda r,d:self.recording(r,uid,data))
        @api.get('/memories',dependencies=[Depends(read_authorize)])
        def memories(path:str):return run(path,lambda r,d:self.memories(r))
        @api.post('/memories',dependencies=[Depends(authorize)])
        def new_memory(data:Memory):return run(data.path,lambda r,d:self.create_memory(r,data))
        @api.put('/memories/{uid}',dependencies=[Depends(authorize)])
        def edit_memory(uid:str,data:MemoryEdit):return run(data.path,lambda r,d:self.edit_memory(r,uid,data))
        @api.get('/search',dependencies=[Depends(read_authorize)])
        def search(path:str,q:str=''):return run(path,lambda r,d:self.search(r,q))
        @api.post('/recall',dependencies=[Depends(authorize)])
        def recall(data:Recall):return run(data.path,lambda r,d:self.recall(r,data.query))
        @api.post('/cleanup-preview',dependencies=[Depends(authorize)])
        def cleanup_preview(data:Cleanup):return run(data.path,lambda r,d:self.cleanup_preview(r,data))
        @api.post('/cleanup-confirm',dependencies=[Depends(authorize)])
        def cleanup_confirm(data:CleanConfirm):return run(data.path,lambda r,d:self.cleanup_confirm(r,data))
        @api.post('/cleanup-due',dependencies=[Depends(authorize)])
        def cleanup_due(data:c3.PathRequest):return run(data.path,lambda r,d:self.cleanup_due(r),False)
        @api.post('/memory-grant-preview',dependencies=[Depends(authorize)])
        def grant_preview(data:MemoryGrant):return run(data.path,lambda r,d:self.grant_preview(r,data))
        @api.post('/memory-grant-confirm',dependencies=[Depends(authorize)])
        def grant_confirm(data:MemoryConfirm):return run(data.path,lambda r,d:self.grant_confirm(r,data))
        @api.get('/tasks',dependencies=[Depends(read_authorize)])
        def tasks(path:str):return run(path,lambda r,d:dict(tasks=self.list_tasks(r,d)))
        @api.get('/tasks/{kind}/{uid}',dependencies=[Depends(read_authorize)])
        def task(kind:TaskKind,uid:str,path:str):return run(path,lambda r,d:self.task_detail(r,d,kind,uid))
        @api.post('/tasks/{kind}/{uid}/{action}',dependencies=[Depends(authorize)])
        def task_action(kind:TaskKind,uid:str,action:Literal['pause','resume','cancel'],data:TaskAction):return run(data.path,lambda r,d:self.task_action(r,d,kind,uid,data,action))
        return api
