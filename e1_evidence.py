"""E1 user-goal evidence projection, deliberately read-only.

Only frozen, real records can support a condition. No provider invocation, grading
write, task/review settlement, mastery formula, contribution or resource write.
"""
from collections import defaultdict
from typing import Any
import json
from sqlalchemy import text

import c3_changes as c3
import surface_layout as surface


def _json(raw):
    try:
        value = json.loads(raw)
        return value if isinstance(value, dict) else None
    except (ValueError, TypeError):
        return None


def _integer(v, minimum=0):
    return type(v) is int and v >= minimum


def _nonempty(v):
    return isinstance(v, str) and bool(v.strip())


def _bounded_score(score, maximum):
    return _integer(score) and _integer(maximum, 1) and score <= maximum


def _score_state(condition, score=None, maximum=None, passed=None):
    if condition.get('operator') == 'pass':
        return ('met' if passed else 'not-met') if type(passed) is bool else 'pending'
    threshold, scale = condition.get('threshold'), condition.get('scale')
    if condition.get('operator') != 'at-least' or not _bounded_score(threshold, scale) or not _bounded_score(score, maximum):
        return 'pending'
    # Exact comparison in the previously agreed scale, never round a failing score up.
    return 'met' if score * scale >= threshold * maximum else 'not-met'


def _fold(states, mode='any'):
    if not states:
        return 'pending'
    if mode == 'all':
        if 'not-met' in states:
            return 'not-met'
        return 'met' if all(s == 'met' for s in states) else 'pending'
    if 'met' in states:
        return 'met'
    return 'not-met' if all(s == 'not-met' for s in states) else 'pending'


def _managed_exam_grade(db, uid, snapshot, index, grade):
    """Only the latest real E3-grade receipt for the actual answer can count.

    PDF attachment/extraction alone is not a score. A real locally extracted PDF
    can support a nonzero assessed mock grade even when the typed answer is blank.
    """
    from hashlib import sha256
    paper=snapshot['paper']
    versions=snapshot.get('gradeVersions')
    if not isinstance(versions,list) or index>=len(versions) or not versions[index]:return False
    history=versions[index];latest=history[-1]
    if not isinstance(latest,dict) or latest.get('state')!='accepted' or latest.get('sufficient') is not True or latest.get('confidence')!='high':return False
    fields=('score','basis','cause','advice','confidence','sufficient','criticalError')
    if any(latest.get(k)!=grade.get(k) for k in fields):return False
    receipt=latest.get('receipt');digest=latest.get('evidenceDigest')
    if not isinstance(receipt,dict) or not _nonempty(receipt.get('id')) or not _nonempty(receipt.get('requestBinding')) or not _nonempty(digest):return False
    pdfs=snapshot.get('pdfAnswers',[])
    pdf=next((p for p in pdfs if isinstance(p,dict) and p.get('index')==index),None)
    extracted=''
    if pdf:
        if not surface.has(db,'e3_exam_pdf'):return False
        artifact=db.execute(text('SELECT body,extracted,status FROM e3_exam_pdf WHERE exam_id=:id AND question_index=:i AND digest=:d'),dict(id=uid,i=index,d=pdf.get('digest'))).mappings().first()
        if not artifact or not isinstance(artifact['body'],(bytes,bytearray)) or sha256(artifact['body']).hexdigest()!=pdf.get('digest') or artifact['status']!=pdf.get('status'):return False
        if artifact['status']=='extracted':
            extracted=artifact['extracted']
            if not _nonempty(extracted) or len(extracted)!=pdf.get('textLength'):return False
    if not snapshot['answers'][index].strip() and not extracted.strip() and grade['score']!=0:return False
    try:
        source=dict(index=index,question=paper['questions'][index],answer=snapshot['answers'][index],rubric=paper['rubrics'][index],
                    pdfDigest=pdf['digest'] if pdf else None,pdfText=extracted,pdfStatus=pdf['status'] if pdf else None)
        if latest.get('kind')=='appeal':
            if len(history)<2:return False
            source.update(priorGrade={k:history[-2][k] for k in fields},objection=latest['objection'])
        if c3.digest(source)!=digest:return False
    except (IndexError,KeyError,TypeError):return False
    if not surface.has(db,'e3_exam_receipts'):return False
    # Confirm an accepted transport result record rather than fabricated rich
    # JSON in a grade. Receipts are emitted only by the E3 write boundary.
    results=db.execute(text("SELECT phase,result FROM e3_exam_receipts WHERE exam_id=:id AND state='done' AND phase IN ('grade','appeal')"),dict(id=uid))
    for phase,raw in results:
        record=_json(raw)
        if not record:continue
        if phase=='grade':
            stamped=record.get('gradeVersions',[])
            if isinstance(stamped,list) and index<len(stamped) and any(isinstance(v,dict) and v.get('receipt')==receipt and v.get('evidenceDigest')==digest and all(v.get(k)==grade.get(k) for k in fields) for v in stamped[index]):return True
        elif record.get('receipt')==receipt and record.get('index')==index and all((record.get('proposed') or {}).get(k)==grade.get(k) for k in fields):return True
    return False

def _record_version(item):
    versions = item.get('versions', [])
    return len(versions) + 1 if isinstance(versions, list) else 1


def _independent(item):
    return (item.get('passed') is True and item.get('mode') == '独立'
            and item.get('confidence') == 'high' and item.get('sufficient') is True
            and item.get('critical_error') is False and type(item.get('score')) is int
            and item['score'] in (3, 4))


def _valid_negative(item):
    return (item.get('mode') == '独立' and item.get('confidence') == 'high'
            and item.get('sufficient') is True and type(item.get('critical_error')) is bool
            and type(item.get('score')) is int and 0 <= item['score'] <= 4
            and not _independent(item))


def _qualify(task_id, task, state, index):
    criteria = task.get('criteria')
    if not isinstance(criteria, list) or not _integer(index) or index >= len(criteria) or not isinstance(criteria[index], dict):
        return None
    criterion = criteria[index]
    if not _nonempty(criterion.get('dimension')) or not _nonempty(criterion.get('standard')):
        return None
    history = state.get('history', []) if isinstance(state, dict) else []
    if not isinstance(history, list):
        history = []
    matching = [(i, item) for i, item in enumerate(history) if isinstance(item, dict) and type(item.get('index')) is int and item['index'] == index]
    # A later ordinary answer does not retroactively erase an earlier independent pass.
    # A formal appeal/correction replaces that current item in verification.history;
    # the archived versions are intentionally never considered for current qualification.
    qualified = next(((i, item) for i, item in matching if _independent(item)), None)
    negative = next(((i, item) for i, item in reversed(matching) if _valid_negative(item)), None)
    selected = qualified or negative
    status = 'met' if qualified else 'not-met' if negative else 'pending'
    obs = dict(taskId=task_id, criterionIndex=index, dimension=criterion['dimension'], qualified=bool(qualified), score=None, status=status)
    # Criterion fingerprint includes the exact frozen standard but never exposes it.
    proof = dict(taskId=task_id, criterionIndex=index, criterionDigest=c3.digest(criterion), status=status)
    if selected:
        ordinal, item = selected
        receipt = dict(historyIndex=ordinal, assessmentVersion=_record_version(item), at=item.get('at'))
        obs.update(receipt,assessmentScore=item.get('score'),assessmentScale=4,confidence=item.get('confidence'),sufficient=item.get('sufficient'),criticalError=item.get('critical_error'))
        proof.update(receipt, currentAssessmentDigest=c3.digest({k:v for k,v in item.items() if k!='versions'}))
    return obs, proof, status


class _Evidence:
    def __init__(self, db, context):
        self.db = db
        self.context = context
        self.aliases = context.get('aliases', {})
        self.records = context.get('records', {})
        self.sky = context.get('sky', context.get('bodies', {}))
        self.plots = {p['knowledgeId']:p for p in surface.rows(db)}
        self.tasks = None
        self.exams = {}

    def knowledge(self, uid):
        plot = self.plots.get(uid)
        if not plot or not surface.is_planet(self.sky.get(plot['planetId']), self.sky) or not surface.active_body(plot['planetId'], self.sky):
            return None
        try:
            source = surface.resolve(plot['sourceNoteId'], self.aliases)
        except Exception:  # Invalid legacy alias loop is not sufficient evidence.
            return None
        if source not in self.records:
            return None
        return source

    def _task_records(self):
        if self.tasks is not None:
            return self.tasks
        self.tasks = {}
        if not surface.has(self.db, 'cognitive_tasks'):
            return self.tasks
        if surface.has(self.db, 'verification'):
            rows = self.db.execute(text('SELECT t.id,t.snapshot,v.state FROM cognitive_tasks t LEFT JOIN verification v ON v.task=t.id ORDER BY t.id'))
        else:
            rows = ((uid, snapshot, None) for uid, snapshot in self.db.execute(text('SELECT id,snapshot FROM cognitive_tasks ORDER BY id')))
        for uid, snapshot, state in rows:
            task = _json(snapshot)
            if task is not None:
                actual=_json(state) or {}
                if task.get("e4Project"):
                    import e4_projects
                    actual=e4_projects.eligible_history(self.db,uid,task,actual)
                    if actual is None:continue
                self.tasks[uid] = (task, actual)
        return self.tasks

    def _matches(self, task, knowledge_id, source):
        body = task.get('body_id')
        if not _nonempty(body):
            return False
        if body == knowledge_id:
            return True
        try:
            return surface.resolve(body, self.aliases) == source
        except Exception:
            return False

    def task_body_active(self, task):
        body=task.get('body_id')
        if not _nonempty(body):
            return True  # explicit standalone artifact/task, not an invented formal target
        if body in self.plots:
            return self.knowledge(body) is not None
        if body in self.sky:
            return surface.active_body(body,self.sky)
        try:
            source=surface.resolve(body,self.aliases)
            if source not in self.records:
                return False
            associated=[]
            for plot in self.plots.values():
                refs=[plot['sourceNoteId'],*plot.get('noteRefs',[])]
                if source in {surface.resolve(ref,self.aliases) for ref in refs}:
                    associated.append(plot['planetId'])
            for row in self.context.get('rawLinks',self.context.get('links',[])):
                if row.get('kind')=='投影' and surface.resolve(row['node'],self.aliases)==source:
                    associated.append(row['target'])
            # An actual unassigned source can still support a frozen task; an
            # archived-only source does not silently retain a current active goal.
            return not associated or any(bid in self.sky and surface.active_body(bid,self.sky) for bid in associated)
        except Exception:
            return False

    def exam(self, uid):
        if uid in self.exams:
            return self.exams[uid]
        self.exams[uid] = None
        if not surface.has(self.db, 'exams'):
            return None
        row = self.db.execute(text('SELECT id,snapshot,submitted,revision FROM exams WHERE id=:id'), {'id':uid}).mappings().first()
        if not row or row['submitted'] != 1:
            # Even an expired wall-clock deadline does not make a read into a submission.
            return None
        snapshot = _json(row['snapshot'])
        if not snapshot or not isinstance(snapshot.get('paper'), dict):
            return None
        paper = snapshot['paper']
        if paper.get('mode') != '模拟卷':
            return None
        points, questions, answers = paper.get('points'), paper.get('questions'), snapshot.get('answers')
        if not _integer(points, 1) or not isinstance(questions,list) or not isinstance(answers,list) or not questions or len(questions)!=len(answers) or not all(isinstance(a,str) for a in answers):
            return None
        maximum = len(questions)*points
        if paper.get('total') != maximum:
            return None
        if paper.get('kind') == '单选':
            keys = snapshot.get('keys')
            if not isinstance(keys,list) or len(keys)!=len(answers) or any(k not in ('A','B','C','D') for k in keys):
                return None
            score = sum(points for a,k in zip(answers, keys) if a.strip().upper()==k)
        else:
            grades = snapshot.get('grades')
            if not isinstance(grades,list) or len(grades)!=len(answers) or any(not isinstance(g,dict) or not _bounded_score(g.get('score'),points) for g in grades):
                return None
            if paper.get('managedE3'):
                if any(not _managed_exam_grade(self.db,uid,snapshot,i,g) for i,g in enumerate(grades)):return None
            elif any(not a.strip() and g['score']!=0 for a,g in zip(answers,grades)):return None
            score = sum(g['score'] for g in grades)
        result = dict(examId=uid, revision=row['revision'], score=score, maxScore=maximum, provenance='actual-submitted-mock')
        # The existing exam implementation does not set a pass flag; never infer one.
        if type(snapshot.get('passed')) is bool:
            result['passed']=snapshot['passed']
        self.exams[uid] = (result, c3.digest(dict(examId=uid, revision=row['revision'], paper=paper, answers=answers,
                                                keys=snapshot.get('keys'), grades=snapshot.get('grades'), passed=snapshot.get('passed'))))
        return self.exams[uid]

    def tasks_for(self, condition, bindings):
        tasks = self._task_records()
        knowledge_id = condition.get('knowledgeId')
        source = self.knowledge(knowledge_id) if knowledge_id else None
        if knowledge_id and source is None:
            return []
        fixed_task = condition.get('taskId')
        fixed_index = condition.get('criterionIndex')
        personal = condition.get('kind') == 'personal-artifact'
        if personal and not _nonempty(condition.get('personalScope')):
            return []
        candidates = []
        active_bindings=[b for b in bindings if b.get('state')=='active' and _nonempty(b.get('id')) and _integer(b.get('version'),1)]
        if fixed_task:
            # Explicit rule itself binds the task. A later evidence entry may only
            # refine that same stable identity and compatible criterion.
            compatible = [b for b in active_bindings if b.get('taskId') == fixed_task and
                          (b.get('criterionIndex') is None if fixed_index is None else b.get('criterionIndex') in (None,fixed_index))]
            if compatible:
                candidates = [(fixed_task,fixed_index,b) for b in compatible]
            elif not bindings:
                candidates = [(fixed_task,fixed_index,None)]
            # Once the user explicitly binds and then withdraws the evidence,
            # the old implicit condition cannot silently re-authorize it.
        elif bindings:
            candidates = [(b.get('taskId'),b.get('criterionIndex') if fixed_index is None else fixed_index,b) for b in active_bindings
                          if (b.get('criterionIndex') is None if knowledge_id and fixed_index is None and not personal else
                              fixed_index is None or b.get('criterionIndex') in (None,fixed_index))]
        elif knowledge_id and fixed_index is None and not personal:
            candidates = [(uid,None,None) for uid,(task,_) in tasks.items() if self._matches(task,knowledge_id,source)]
        result=[]
        used=set()
        for uid,index,binding in candidates:
            if not _nonempty(uid) or uid not in tasks or (index is not None and not _integer(index)):
                continue
            key=(uid,index)
            if key in used:
                continue
            used.add(key)
            task,state=tasks[uid]
            if not self.task_body_active(task):
                continue
            if knowledge_id and not self._matches(task,knowledge_id,source):
                continue
            criteria=task.get('criteria')
            if not isinstance(criteria,list) or not criteria:
                continue
            if personal and task.get("e4Project"):
                import e4_projects
                if not e4_projects.personal_task_allowed(self.db,uid):continue
            if personal and (task.get('source')!='外部成果' or index is None or index>=len(criteria)
                             or not isinstance(criteria[index],dict) or criteria[index].get('dimension') not in ('应用','迁移')
                             or not _nonempty(task.get('evidence')) or not _nonempty(task.get('output'))):
                continue
            indices=range(len(criteria)) if index is None else (index,)
            parts=[_qualify(uid,task,state,i) for i in indices]
            if not parts or any(p is None for p in parts):
                continue
            status=_fold([p[2] for p in parts],'all')
            observations=[];proofs=[]
            for obs,proof,_ in parts:
                obs=dict(obs, knowledgeId=knowledge_id, source=task.get('source'), provenance=('external-personal-application-evidence' if personal else 'independent-frozen-criterion'))
                if binding:
                    obs.update(evidenceId=binding['id'], evidenceVersion=binding['version'])
                    proof=dict(proof,evidenceId=binding['id'],evidenceVersion=binding['version'])
                observations.append(obs);proofs.append(proof)
            result.append((status,observations,dict(taskId=uid,criterionIndex=index,knowledgeId=knowledge_id,sourceId=source,
                                                     taskDigest=c3.digest(task),status=status,criteria=proofs)))
        return result


def mock_attempt(db, context, uid):
    """Actual mock score receipt only, or None; same eligibility as assess."""
    result=_Evidence(db,context).exam(uid)
    return result[0] if result else None


def assess(db, context, goal:dict[str,Any]):
    """Return current condition projection and deterministic proof fingerprint.

    The arguments already describe one active workspace; caller owns safe scope,
    history/CAS and all writes. `observations` never include prompts, answers,
    source text, keys or an invented overall mastery score.
    """
    lookup=_Evidence(db, context)
    conditions=goal.get('conditions') or []
    stored=goal.get('evidence') or []
    by_condition=defaultdict(list)
    for entry in stored:
        if isinstance(entry,dict) and _nonempty(entry.get('conditionId')):
            by_condition[entry['conditionId']].append(entry)
    results=[];fingerprints=[];metrics={'mock':[],'official':[],'independent':[]}
    for condition in conditions:
        cid,kind=condition.get('id'),condition.get('kind')
        entries=sorted(by_condition.get(cid,[]),key=lambda e:str(e.get('id','')))
        active=[e for e in entries if e.get('state')=='active' and _nonempty(e.get('id')) and _integer(e.get('version'),1)]
        observations=[];proofs=[];states=[]
        if kind=='mock-score':
            seen_exams=set()
            for entry in active:
                if entry.get('kind')!='exam-attempt' or not _nonempty(entry.get('examId')):
                    continue
                if entry['examId'] in seen_exams:
                    continue
                seen_exams.add(entry['examId'])
                actual=lookup.exam(entry['examId'])
                if actual is None:
                    continue
                row,proof=actual
                obs=dict(row,evidenceId=entry['id'],evidenceVersion=entry['version'])
                status=_score_state(condition,row['score'],row['maxScore'],row.get('passed'))
                observations.append(dict(obs,status=status));proofs.append(dict(evidenceId=entry['id'],version=entry['version'],actual=proof,status=status));states.append(status)
            reason='已绑定实际提交并完成评分的模拟卷；不等于正式成绩。' if observations else '需要绑定已提交且完成评分的真实模拟卷。'
            metric='mock'
        elif kind=='official-score':
            seen_receipts=set()
            for entry in active:
                if entry.get('kind')!='official-record' or entry.get('attested') is not True or not _nonempty(entry.get('source')) or not _nonempty(entry.get('proofText')) or not isinstance(entry.get('result'),dict):
                    continue
                result=entry['result'];score,maximum=result.get('score'),result.get('maxScore');passed=result.get('passed')
                receipt_key=c3.digest([entry['source'],entry['proofText'],result])
                if receipt_key in seen_receipts:
                    continue
                seen_receipts.add(receipt_key)
                if not _bounded_score(score,maximum) and type(passed) is not bool:
                    continue
                obs=dict(evidenceId=entry['id'], evidenceVersion=entry['version'], provenance='user-attested-external', sourceProvided=True)
                if _bounded_score(score, maximum):obs.update(score=score,maxScore=maximum)
                if type(passed) is bool:obs['passed']=passed
                status=_score_state(condition,score,maximum,passed)
                observations.append(dict(obs,status=status));proofs.append(dict(evidenceId=entry['id'],version=entry['version'],actual=c3.digest(entry),status=status));states.append(status)
            reason='用户明确确认的外部成绩凭据，未联网核验；非模拟分数。' if observations else '需要用户明确提交并确认外部成绩凭据。'
            metric='official'
        elif kind in ('independent-criterion','personal-artifact'):
            if condition.get('operator')=='verified':
                for status,obs,proof in lookup.tasks_for(condition,[e for e in entries if e.get('kind')=='cognitive-task']):
                    states.append(status);observations.extend(obs);proofs.append(proof)
            if kind=='personal-artifact':
                reason='外部成果中的独立应用/迁移证据，非系统核验个人全部作品。' if observations else '需要本人贡献声明和指定外部成果任务的应用或迁移独立核验。'
            else:
                reason='按冻结标准及当前独立证据判定，不计算虚构掌握分。' if observations else '尚无匹配的实际知识或冻结任务核验证据。'
            metric='independent'
        else:
            reason='未知目标条件。';metric=None
        status=_fold(states)
        # Evidentiary identity/version changes matter; unrelated planner edits,
        # session age, model provider availability and other records do not.
        binding_state=[{k:e.get(k) for k in ('id','kind','state','version','examId','taskId','criterionIndex')} for e in entries]
        fp=c3.digest(dict(rule=condition,status=status,bindings=binding_state,actual=proofs))
        results.append(dict(id=cid,kind=kind,status=status,observations=observations,reason=reason,fingerprint=fp))
        if metric:
            metrics[metric].extend(dict(o,conditionId=cid) for o in observations)
        fingerprints.append(fp)
    mode=goal.get('conditionMode','all')
    status=_fold([c['status'] for c in results],mode) if results else 'unconfigured'
    return dict(status=status,conditions=results,metrics=metrics,fingerprint=c3.digest(dict(mode=mode,conditions=fingerprints,status=status)))
