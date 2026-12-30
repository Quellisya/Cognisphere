"""Portable, verified snapshots. Restoring always creates a new workspace."""
import base64
import errno
import hashlib
import hmac
import re
import secrets
import time
import stat
import io
import json
import os
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path, PureWindowsPath
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from threading import Lock
import notes
import f1_transfer_history as task_history

DB = "database/cognisphere.db"
META = "universe.json"
FILE_LIMIT = 10000
PACKAGE_FILES = {META, DB, "manifest.json"}
LIMIT = 128 * 1024 * 1024
FORMATS = {"cognisphere.backup.v1", "cognisphere.backup.v2", "cognisphere.backup.v3"}
PREVIEW_SECONDS = 600
MANAGED_EXCLUSION_SECONDS = 300
RESTORES = ["稳定知识、个人和AI笔记、原始资料附件", "星图、行星环境配方和版本、地块、投影及归属迁移历史", "目标、核验、复习到期、贡献与历史结算", "文明规则、已拥有资产与独立成长账本", "已明确记录的历史任务与提交回执（不可执行）"]
NOT_RESTORED = ["应用运行设置、AI服务地址、模型、密钥、外发许可", "任务运行授权、预算、进程和暂停任务的执行权限", "自动调度、巡检设置、聊天正文、会话草稿与原始提示词（只迁移历史任务安全摘要）", "可重建缓存、索引及工作区根部其他文件；不复制外部共享凭据"]
FOLDERS = ("database", "knowledge", "attachments", "assets", "indexes", "backups")

def check(condition):
    if not condition:
        raise ValueError("Invalid backup")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def allowed(name):
    parts = name.split("/")
    return name in (DB, META) or (parts[0] == "knowledge" and name.lower().endswith(".md") and
        all(p and p not in (".","..") and not p.endswith((" ", ".")) and
            not PureWindowsPath(p).is_reserved() and not any(ord(c)<32 or c in '<>:"\\|?*' for c in p)
            for p in parts))

def checked_inventory(db):
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='note_operations'").fetchone():
        check(not db.execute("SELECT 1 FROM note_operations WHERE done=0 LIMIT 1").fetchone())
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='resources'").fetchone():
        return []
    return [{"node":node,"source":source,"text_sha256":expected,"original_sha256":digest(raw)}
            for node,source,expected,raw in db.execute(
                "SELECT node,source,digest,original FROM resources ORDER BY node,source,digest")]

def check_e7_wallet(db,tables=None):
    # Legacy snapshots with no resource wallet are still valid. Once E7 is
    # present, the canonical ledger/state and receipts must reconcile; a ZIP
    # with freshly recalculated outer hashes is not proof of a valid wallet.
    names=tables if tables is not None else {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    required={"e7_economy_state","e7_economy_events","e7_economy_requests"}
    if not names&required:return
    check(required<=names)
    import e7_economy
    try:check(e7_economy.audit_sqlite(db) is True)
    except (ValueError,TypeError,KeyError,RuntimeError,HTTPException,sqlite3.Error):raise ValueError("Invalid E7 wallet ledger") from None


def portable_tag_counts(db, *, export=False):
    """v3 carries local labels, epochs and import tombstones; never edit receipts."""
    core={'celestial_tags','celestial_tag_state','celestial_tag_requests'}
    extra='celestial_tag_imports'
    names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND lower(name) GLOB 'celestial_tag*'")}
    if not names:return {}
    check(names in (core,core|{extra}))
    import celestial_tags as tags
    from library_api import ancestors
    from surface_layout import is_planet
    # Do not trust attacker-chosen SQL column constraints, triggers or unexpected
    # indices. Compare with the exact v3 contract including collation/uniqueness.
    # The optional C1 import table has a composite PK and no other index.
    def shape(conn,table):
        cols=list(conn.execute(f'PRAGMA table_xinfo({table})'))
        indices=sorted((r[2],r[3],r[4],list(conn.execute("SELECT seqno,cid,name,desc,coll,key FROM pragma_index_xinfo(?) ORDER BY seqno",(r[1],)))) for r in conn.execute(f'PRAGMA index_list({table})'))
        return cols,indices
    class DDL:
        def __init__(self,conn):self.exec_driver_sql=conn.execute
    with closing(sqlite3.connect(':memory:')) as ref:
        tags.schema(DDL(ref))
        ref.execute("CREATE TABLE celestial_tag_imports(package_digest TEXT NOT NULL,public_tag_id TEXT NOT NULL,local_tag_id TEXT NOT NULL,body_id TEXT NOT NULL,PRIMARY KEY(package_digest,public_tag_id))")
        for t in names:
            check(shape(db,t)==shape(ref,t))
            if t in core:
                # These three A tables contain only identifiers/DDL; also require
                # the canonical CHECK semantics, not merely matching column names.
                def ddl(conn):
                    return ''.join(conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?",(t,)).fetchone()[0].lower().split())
                check(ddl(db)==ddl(ref))
            check(not db.execute("SELECT 1 FROM sqlite_master WHERE tbl_name=? AND type='trigger' LIMIT 1",(t,)).fetchone())
    sky={}
    if task_history.table(db,'sky'):
        row=db.execute("SELECT data FROM sky WHERE id=1").fetchone()
        if row:
            bodies=json.loads(row[0]);check(isinstance(bodies,list))
            sky={body['id']:body for body in bodies};check(len(sky)==len(bodies))
    def is_real(b):
        if not isinstance(b,str) or len(b)>180 or b not in sky:return False
        chain=ancestors(b,sky)
        if not chain or sky[chain[-1]].get('parent')!='' or not any(sky[x].get('kind')=='星系' for x in chain):return False
        obj=sky[b]
        return obj.get('kind')=='星系' or is_planet(obj,sky) or (obj.get('kind')=='天体' and obj.get('celestial') in (None,'卫星') and is_planet(sky.get(obj.get('parent')),sky))
    def uuid(v):return isinstance(v,str) and bool(re.fullmatch(tags.UUID4,v))
    def hex64(v):return isinstance(v,str) and bool(re.fullmatch('[0-9a-f]{64}',v))
    epochs=dict(db.execute("SELECT body_id,epoch FROM celestial_tag_state"))
    check(all(is_real(b) and type(v) is int and v>0 for b,v in epochs.items()))
    owners={};revisions={}
    for ident,b,n,k,rev in db.execute("SELECT id,body_id,name,name_key,revision FROM celestial_tags"):
        check(uuid(ident) and b in epochs and type(rev) is int and rev>0)
        try:check(tags.normalise_name(n)==(n,k))
        except HTTPException:raise ValueError("Invalid backup tag") from None
        owners[ident]=b
        revisions[b]=revisions.get(b,0)+rev
    check(all(v<=epochs[b] for b,v in revisions.items()))
    check(not db.execute("SELECT 1 FROM celestial_tags GROUP BY body_id HAVING count(*)>? LIMIT 1",(tags.MAX_TAGS,)).fetchone())
    for req,b,d,v in db.execute("SELECT request_key,body_id,digest,post_version FROM celestial_tag_requests"):
        check(export and uuid(req) and b in epochs and hex64(d) and hex64(v))
    binds=0
    if extra in names:
        previous={}
        for d,p,l,b in db.execute("SELECT package_digest,public_tag_id,local_tag_id,body_id FROM celestial_tag_imports"):
            check(hex64(d) and isinstance(p,str) and re.fullmatch(r't[1-9][0-9]{0,2}',p) and int(p[1:])<=250)
            check(uuid(l) and b in epochs and owners.get(l,b)==b and previous.setdefault(l,b)==b)
            binds+=1
    if not epochs:return {}
    if export:
        # Only the disposable SQLite snapshot is touched, not the active DB.
        db.execute("PRAGMA secure_delete=ON")
        db.execute("DELETE FROM celestial_tag_requests");db.commit()
    return dict(celestialTags=len(owners),celestialTagBodies=len(revisions),celestialTagStates=len(epochs),celestialTagImportBindings=binds)


def transfer_descriptions(fmt):
    if fmt.endswith('.v3'):
        return dict(restores=[*RESTORES,'天体私有标签、稳定标识、修订及导入去重记录'],notRestored=[*NOT_RESTORED,'原实例的标签编辑请求与重放权限'])
    return dict(restores=list(RESTORES),notRestored=list(NOT_RESTORED))


def check_modern_records(db):
    """Independent byte/identity audit for actual C–E durable assets."""
    if task_history.table(db,'e4_artifact_versions'):
        check(task_history.table(db,'e4_projects'))
        projects={r[0] for r in db.execute('SELECT id FROM e4_projects')}
        for vid,aid,pid,ordinal,raw_meta,raw,raw_parts in db.execute('SELECT version_id,artifact_id,project_id,ordinal,meta,raw,parts FROM e4_artifact_versions'):
            meta=json.loads(raw_meta);parts=json.loads(raw_parts)
            check(pid in projects and (vid,aid,ordinal)==(meta['versionId'],meta['artifactId'],meta['revision']))
            value=bytes(raw)
            if not value:
                value=json.dumps(['external-reference',meta.get('url'),meta.get('repositoryRevision'),meta.get('repositoryPath')],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8')
            check(meta['digest']==digest(value) and isinstance(parts,list))
            for part in parts:
                content=part['content'];check(isinstance(content,str) and len(content)==part['characters'] and digest(content.encode('utf8'))==part['digest'])
    if task_history.table(db,'e3_exam_pdf'):
        for expected,raw in db.execute('SELECT digest,body FROM e3_exam_pdf'):check(expected==digest(bytes(raw)))
    if task_history.table(db,'surface_knowledge_layout'):
        check(task_history.table(db,'sky'))
        bodies={b['id']:b for raw, in db.execute('SELECT data FROM sky') for b in json.loads(raw)}
        plots=set()
        for kid,nid,pid,raw in db.execute('SELECT knowledge_id,source_note_id,planet_id,record FROM surface_knowledge_layout'):
            row=json.loads(raw)
            check((kid,nid,pid)==(row['knowledgeId'],row['sourceNoteId'],row['planetId']) and pid in bodies and row['id'] not in plots)
            plots.add(row['id'])
        # An existing invalid recipe is not silently replaced by the default.
        from planet_environment import Recipe,TYPES
        for body in bodies.values():
            if body.get('environmentRecipe') is not None:
                recipe=Recipe.model_validate(body['environmentRecipe'])
                check(body.get('visualType')==recipe.visualType and recipe.visualType in TYPES)
    task_history.records(db)
    task_history.audit_bindings(db)


def verify(root,attachments):
    manifest = json.loads((root/META).read_bytes())
    check(manifest["version"] == 1 and manifest["paths"] == list(FOLDERS))
    nodes = notes.scan(root/"knowledge")
    with closing(sqlite3.connect((root/DB).as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        check(db.execute("SELECT count(*) FROM sqlite_master WHERE type IN ('trigger','view') OR upper(sql) LIKE '%VIRTUAL TABLE%'").fetchone()==(0,))
        check(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)])
        check(not db.execute("PRAGMA foreign_key_check").fetchall())
        check(db.execute("SELECT id FROM workspaces").fetchall()==[(manifest["id"],)])
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        check_e7_wallet(db,tables)
        check_modern_records(db)
        check(attachments==checked_inventory(db))
        if "note_operations" in tables:
            check(all(uid in nodes for uid, in db.execute("SELECT DISTINCT node_id FROM note_operations")))
        if "note_versions" in tables:
            for node,expected,raw in db.execute("SELECT node_id,version,raw FROM note_versions"):
                parsed=notes.parse_note(raw)
                check(node in nodes and digest(raw)==expected and parsed and parsed["id"]==node)
        if "resources" in tables:
            for node, expected, body in db.execute("SELECT node,digest,body FROM resources"):
                check(node in nodes and expected==digest(body.encode()))
        if "verification" in tables:
            tasks={row[0] for row in db.execute("SELECT id FROM cognitive_tasks")} if "cognitive_tasks" in tables else set()
            check(all(uid in tasks for uid, in db.execute("SELECT task FROM verification")))
        if "weekly_reports" in tables:
            events={row[0] for row in db.execute("SELECT id FROM contributions")} if "contributions" in tables else set()
            for week,revision,raw in db.execute("SELECT week,revision,snapshot FROM weekly_reports"):
                report=json.loads(raw)
                check(report["start"]==week and report["revision"]==revision and set(report["event_ids"])<=events)
        sky=set()
        if "sky" in tables:
            for raw, in db.execute("SELECT data FROM sky"):
                sky.update(x["id"] for x in json.loads(raw))
        if 'public_relation_refs' in tables:
            from public_sharing import RELATION_KINDS
            for source,target,kind in db.execute('SELECT source,target,kind FROM public_relation_refs'):
                check(source in sky and target in sky and source!=target and kind in RELATION_KINDS)
        if "knowledge_links" in tables:
            for node,target,kind in db.execute("SELECT node,target,kind FROM knowledge_links"):
                check(node in nodes and target in (sky if kind=="投影" else nodes))

def metadata_counts(db,manifest,notes_count,attachments,markdown_count=None):
    def count(name):
        return db.execute(f'SELECT COUNT(*) FROM {name}').fetchone()[0] if task_history.table(db,name) else 0
    bodies=[]
    if task_history.table(db,'sky'):
        for raw, in db.execute('SELECT data FROM sky'):bodies.extend(json.loads(raw))
    types={}
    for b in bodies:
        if b.get('kind')=='天体' and b.get('celestial') in (None,'行星') and any(p.get('id')==b.get('parent') and p.get('kind')=='星系' for p in bodies):
            from planet_environment import TYPES
            key=b.get('visualType') or 'legacy-untyped'
            if key not in TYPES and key!='legacy-untyped':key='unsupported'
            types[key]=types.get(key,0)+1
    history=task_history.collect(db)
    return dict(workspaceId=manifest['id'],notes=notes_count,markdownFiles=notes_count if markdown_count is None else markdown_count,attachments=len(attachments),celestialRecords=len(bodies),
        planetTypes=types,plots=count('surface_knowledge_layout'),goals=count('long_goals'),verificationRecords=count('verification'),
        reviewEvents=count('echo_history'),historicalTaskRecords=len(history),projectRecords=count('e4_projects'),
        projectArtifactVersions=count('e4_artifact_versions'),growthWalletRecords=count('e7_economy_state'),confirmedExplorationBindings=task_history.audit_bindings(db))


def pack(root,home=None,*,managed_excluded=False):
    """Legacy direct callers retain v1; modern data-only v2 adds safe history.

    Source DB, Markdown, configs and user sidecars remain read-only. All
    historical projection writes happen to the isolated SQLite snapshot.
    """
    output=io.BytesIO();version='cognisphere.backup.v2' if home is not None else 'cognisphere.backup.v1'
    with tempfile.TemporaryDirectory() as scratch, notes.lock:
        root=root.resolve()
        files={META:root/META}
        for path in (root/'knowledge').rglob('*.md'):
            files[path.relative_to(root).as_posix()]=path
        check(all(p.resolve()==p and allowed(n) for n,p in files.items()))
        dbfile=root/DB;check(dbfile.resolve()==dbfile)
        snapshot=Path(scratch)/'snapshot.db'
        with closing(sqlite3.connect(dbfile.as_uri()+'?mode=ro',uri=True)) as original, closing(sqlite3.connect(snapshot)) as dest:
            original.backup(dest);dest.execute('PRAGMA trusted_schema=OFF')
            check_e7_wallet(dest)
            check_modern_records(dest)
            tc=portable_tag_counts(dest,export=True)
            if tc:
                if home is None:raise HTTPException(409,"Tagged workspaces require modern backup")
                version="cognisphere.backup.v3"
            attachments=checked_inventory(dest)
            if home is not None:
                task_history.install(dest,task_history.collect(dest,home,root))
                task_history.install_bindings(dest,task_history.capture_bindings(snapshot,home,root))
            counts=metadata_counts(dest,json.loads(files[META].read_bytes()),len(notes.scan(root/"knowledge")),attachments,len(files)-1)
            counts.update(tc)
        files[DB]=snapshot
        check(len(files.keys()-PACKAGE_FILES)<=FILE_LIMIT and sum(p.stat().st_size for p in files.values())<=LIMIT)
        with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as archive:
            sums={}
            for name,path in files.items():
                raw=path.read_bytes();sums[name]=digest(raw);archive.writestr(name,raw)
            meta=dict(format=version,sha256=sums,attachments=attachments)
            if home is not None:meta['counts']=counts
            if managed_excluded:meta['managedSnapshotsExcluded']=True
            archive.writestr('manifest.json',json.dumps(meta,ensure_ascii=False))
            check(sum(entry.file_size for entry in archive.infolist())<=LIMIT)
        check(output.tell()<=LIMIT)
    return output.getvalue()


def destination_path(destination):
    dest=Path(destination)
    check(dest.is_absolute() and not dest.drive.startswith('\\') and dest.resolve()==dest and
          dest.parent.is_dir() and not dest.exists() and not dest.is_symlink())
    # Reject Windows aliases and path component tricks even on a Linux host.
    check(all(p and p not in ('.','..') and not p.endswith((' ','.')) and not PureWindowsPath(p).is_reserved()
              and not any(ord(c)<32 or c in '<>:"\\|?*' for c in p) for p in dest.parts[1:]))
    if volume:=os.getenv('COGNISPHERE_VOLUME'):
        check(dest.is_relative_to(Path(volume).resolve()))
    return dest


def unpack(raw,root):
    check(len(raw)<=LIMIT)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for folder in FOLDERS:(root/folder).mkdir(parents=True)
        entries=archive.infolist();names=[i.filename for i in entries]
        check(len(entries)<=FILE_LIMIT+len(PACKAGE_FILES) and len(set(names)-PACKAGE_FILES)<=FILE_LIMIT and
              len({n.casefold() for n in names})==len(names) and sum(i.file_size for i in entries)<=LIMIT and
              all(n=='manifest.json' or allowed(n) for n in names))
        # We do not use extractall. Additionally deny file types, encrypted
        # ZIP entries, and path aliases that can hide unexpected metadata.
        check(all(not i.is_dir() and not (i.flag_bits&1) and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG) for i in entries))
        meta=json.loads(archive.read('manifest.json'))
        check(isinstance(meta,dict) and meta.get('format') in FORMATS)
        required={'format','sha256','attachments'}
        base_keys=required|{'counts'} if not meta['format'].endswith('.v1') else required
        check(set(meta)==base_keys or (set(meta)==base_keys|{'managedSnapshotsExcluded'} and meta['managedSnapshotsExcluded'] is True))
        check(isinstance(meta['sha256'],dict) and set(meta['sha256'])==set(names)-{'manifest.json'} and {DB,META}<=set(names))
        for name,expected in meta['sha256'].items():
            data=archive.read(name);check(digest(data)==expected)
            target=root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
        verify(root,meta['attachments'])
        manifest=json.loads((root/META).read_bytes())
        with closing(sqlite3.connect((root/DB).as_uri()+'?mode=ro',uri=True)) as db:
            counts=metadata_counts(db,manifest,len(notes.scan(root/'knowledge')),meta['attachments'],len(set(names)-PACKAGE_FILES))
            tc=portable_tag_counts(db)
            check(bool(tc)==meta['format'].endswith('.v3'))
            counts.update(tc)
        if not meta['format'].endswith('.v1'):
            check(meta['counts']==counts)
            if tc:check(all(type(meta['counts'][k]) is int for k in tc))
        return dict(format=meta['format'],workspaceId=manifest['id'],counts=counts) | ({'managedSnapshotsExcluded':True} if meta.get('managedSnapshotsExcluded') is True else {})


def classify(raw,destination):
    dest=destination_path(destination)
    # Validation-only staging is removed even on a failure; there is no
    # persistent import, no current pointer switch and no settings mutation.
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        result=unpack(raw,Path(tmp)/'staged')
    return {**result,'destination':str(dest),'packageSha256':digest(raw),**transfer_descriptions(result['format'])}


def publish_new(source,destination):
    # Windows rename is no-clobber. Linux renameat2 provides the equivalent
    # atomic no-replace boundary even if a second process creates the target
    # between the last existence check and publication. Fail closed on an
    # unsupported POSIX filesystem instead of overwriting a directory.
    if os.name=='nt':source.rename(destination);return
    import ctypes
    libc=ctypes.CDLL(None,use_errno=True)
    rename=getattr(libc,'renameat2',None)
    if rename is None:raise OSError(errno.ENOTSUP,'Atomic no-clobber restore unavailable')
    rename.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint]
    rename.restype=ctypes.c_int
    if rename(-100,os.fsencode(source),-100,os.fsencode(destination),1)!=0:
        code=ctypes.get_errno();raise OSError(code,os.strerror(code))


def restore(raw,destination,current,*,require_v1=False,expected_sha256=None,guard=None):
    dest=destination_path(destination)
    if expected_sha256 is not None:check(digest(raw)==expected_sha256)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        root=Path(tmp)/'staged';summary=unpack(raw,root)
        if require_v1 and summary['format']!='cognisphere.backup.v1':
            raise HTTPException(409,'现代备份须先预览并确认后方可恢复')
        restored_manifest=json.loads((root/META).read_bytes())
        restored_manifest['profileInstanceId']=str(uuid4())
        (root/META).write_text(json.dumps(restored_manifest,ensure_ascii=False),'utf8')
        # Only the isolated staged database can be changed. Even v1 private
        # packages from earlier V2R have actual committed historical receipts;
        # record their read-only projections without changing ledger identities.
        with closing(sqlite3.connect(root/DB)) as db:
            db.execute('PRAGMA trusted_schema=OFF')
            task_history.install(db,task_history.collect(db))
            if task_history.table(db,'maintenance'):
                for uid,raw_job in db.execute('SELECT id,data FROM maintenance').fetchall():
                    job=json.loads(raw_job)
                    changed=job['state']=='处理中' or bool(job.get('paid')) or bool(job.get('auto'))
                    if changed:
                        if job['state']=='处理中':job['state']='暂停'
                        prior_paid,prior_auto=bool(job.get('paid')),bool(job.get('auto'))
                        job.update(paid=False,auto=False)
                        job['log'].append('恢复后重新确认（历史付费授权：%s，历史自动授权：%s）'%(prior_paid,prior_auto))
                        db.execute('UPDATE maintenance SET data=? WHERE id=?',(json.dumps(job),uid))
                db.commit()
            check_e7_wallet(db)
        current.parent.mkdir(parents=True,exist_ok=True)
        temp=current.with_name(str(uuid4())+'.tmp')
        try:
            temp.write_text(json.dumps({'path':str(dest)}),'utf8')
            # Fresh confirmation compares current session/profile again after
            # expensive staging, then publishes only to the same absent path.
            if guard is not None:guard()
            destination_path(str(dest));publish_new(root,dest)
            try:temp.replace(current)
            except OSError as exc:
                raise HTTPException(409,detail={'code':'restored_not_activated','restored_path':str(dest)}) from exc
        finally:temp.unlink(missing_ok=True)
    return dict(path=str(dest),workspaceId=restored_manifest['id'],profileInstanceId=restored_manifest['profileInstanceId'])


def routes(current,authorize,active_workspace,*,home=None,activation=None,managed_backup_guard=None):
    legacy=APIRouter(prefix='/api/v1',dependencies=[Depends(authorize)])
    modern=APIRouter(prefix='/api/v2/portable',dependencies=[Depends(authorize)])
    root=APIRouter();secret=secrets.token_bytes(32)
    exclusion_lock=Lock();exclusions={}
    def session_binding():
        if not current.exists():return ['entry',None]
        pointer=current.read_bytes();active=active_workspace()
        manifest=json.loads((active/META).read_bytes())
        return [digest(pointer),manifest['id'],manifest.get('profileInstanceId'),activation() if activation else None]
    def signed(binding):
        payload=json.dumps(binding,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
        return hmac.new(secret,payload,hashlib.sha256).hexdigest()
    def err(exc):
        if getattr(exc,'errno',None)==errno.ENOSPC or getattr(exc,'sqlite_errorcode',None)==getattr(sqlite3,'SQLITE_FULL',13):
            raise HTTPException(507,'Insufficient space; current workspace unchanged') from exc
        raise HTTPException(422,'Invalid backup or destination; current workspace unchanged') from exc
    errors=(ValueError,TypeError,KeyError,RuntimeError,EOFError,OSError,sqlite3.Error,zipfile.BadZipFile)
    async def body(request):
        raw=bytearray()
        async for chunk in request.stream():
            check(len(raw)+len(chunk)<=LIMIT);raw.extend(chunk)
        return raw
    def current_exclusion(source,binding,modern_format,preview):
        state=managed_backup_guard(source) if managed_backup_guard is not None else dict(retained=False,stamp="none")
        if type(state.get("retained")) is not bool:raise HTTPException(409,"Managed backup state unavailable")
        # The signed-in local session is process-bound by router state and
        # Depends(authorize). Active path/profile/activation bind exact scope.
        return state,[str(source.resolve()),binding,state.get("stamp"),modern_format,preview]
    def exclusion_required(state,scope):
        detail={'code':'managed-snapshots-excluded','message':'Portable backup does not include managed snapshots; explicit source-only approval required'}
        if state.get('stamp') is not None:
            with exclusion_lock:
                now=time.monotonic()
                for k in tuple(exclusions):
                    if exclusions[k][0]<=now:exclusions.pop(k,None)
                if len(exclusions)<128:
                    token=secrets.token_urlsafe(32);exclusions[token]=(now+MANAGED_EXCLUSION_SECONDS,scope)
                    detail.update(exclusionReceipt=token,expiresInSeconds=MANAGED_EXCLUSION_SECONDS)
        raise HTTPException(409,detail,headers={'Cache-Control':'no-store'})
    def consume_exclusion(receipt,state,scope):
        if not isinstance(receipt,str) or not 20<=len(receipt)<=128:raise HTTPException(409,'Managed backup exclusion confirmation required')
        with exclusion_lock:old=exclusions.pop(receipt,None)
        if old is None or time.monotonic()>=old[0] or old[1]!=scope or not state['retained'] or state.get('stamp') is None:
            raise HTTPException(409,'Managed backup exclusion confirmation expired or changed')
    def export(preview,path,modern_format=False,exclude_managed=False,exclusion_receipt=None):
        try:
            source=active_workspace(path)
            active_before=session_binding()
            state,scope=current_exclusion(source,active_before,modern_format,preview)
            if exclude_managed:consume_exclusion(exclusion_receipt,state,scope)
            elif exclusion_receipt is not None:raise HTTPException(409,'Managed backup confirmation must be explicit')
            elif state['retained']:exclusion_required(state,scope)
            data=pack(source,home=home if modern_format else None,managed_excluded=exclude_managed)
            if active_before!=session_binding() or active_workspace(path)!=source:
                raise HTTPException(409,'Workspace changed; review backup again')
            after,after_scope=current_exclusion(source,active_before,modern_format,preview)
            if exclude_managed and after_scope!=scope:raise HTTPException(409,'Managed backup exclusion state changed; review again')
            if not exclude_managed and after['retained']:exclusion_required(after,after_scope)
            if active_before!=session_binding() or active_workspace(path)!=source:
                raise HTTPException(409,'Workspace changed; review backup again')
            if preview:
                result={'data':base64.b64encode(data).decode('ascii')}
                if exclude_managed:result['managedSnapshotsExcluded']=True
                if modern_format:
                    with zipfile.ZipFile(io.BytesIO(data)) as z:meta=json.loads(z.read('manifest.json'))
                    result.update(format=meta['format'],packageSha256=digest(data),counts=meta.get('counts'),**transfer_descriptions(meta['format']))
                return result
            headers={'Content-Disposition':'attachment; filename=cognisphere.zip'}
            if exclude_managed:headers['X-Managed-Snapshots-Excluded']='true'
            return Response(data,media_type='application/zip',headers=headers)
        except (OSError,ValueError,TypeError,KeyError,sqlite3.Error) as exc:
            raise HTTPException(409,'Backup unavailable') from exc
    @legacy.post('/backup')
    def backup(preview:bool=False,path:str|None=None,excludeManagedSnapshots:bool=False,x_managed_exclusion_receipt:str|None=Header(None)):
        return export(preview,path,exclude_managed=excludeManagedSnapshots,exclusion_receipt=x_managed_exclusion_receipt)
    @modern.post('/backup')
    def backup_v2(preview:bool=False,path:str|None=None,excludeManagedSnapshots:bool=False,x_managed_exclusion_receipt:str|None=Header(None)):
        if home is None:raise HTTPException(503,'Data-only backup service not configured')
        return export(preview,path,True,exclude_managed=excludeManagedSnapshots,exclusion_receipt=x_managed_exclusion_receipt)
    @legacy.post('/restore')
    async def load(destination:str,request:Request):
        try:
            data=await body(request)
            with notes.lock:restore(data,destination,current,require_v1=True)
        except errors as exc:err(exc)
        return {'path':destination}
    @modern.post('/restore/preview')
    async def preview_restore(destination:str,request:Request):
        try:
            data=await body(request)
            with notes.lock:
                scope=session_binding();summary=classify(data,destination)
                if scope!=session_binding():raise HTTPException(409,'Workspace changed; review backup again')
            at=int(time.time());token=f'{at}.{signed([at,scope,summary])}'
            return {**summary,'previewToken':token}
        except errors as exc:err(exc)
    @modern.post('/restore/confirm')
    async def confirm_restore(destination:str,previewToken:str,request:Request):
        try:
            data=await body(request)
            try:stamp,mac=previewToken.split('.',1);at=int(stamp)
            except (ValueError,TypeError):raise HTTPException(409,'Invalid restore preview') from None
            if not 0<=time.time()-at<=PREVIEW_SECONDS:raise HTTPException(409,'Restore preview expired')
            with notes.lock:
                scope=session_binding();summary=classify(data,destination)
                if not hmac.compare_digest(mac,signed([at,scope,summary])):raise HTTPException(409,'Backup, destination or workspace changed; review again')
                def guard():
                    if not 0<=time.time()-at<=PREVIEW_SECONDS or scope!=session_binding():raise HTTPException(409,'Workspace changed or restore preview expired; review again')
                return restore(data,destination,current,expected_sha256=summary['packageSha256'],guard=guard)
        except errors as exc:err(exc)
    root.include_router(legacy);root.include_router(modern);return root
