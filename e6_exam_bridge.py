"""Q80: explicit, read-only exam item provenance for real E6 reassessment.

A simulated exam score is not independent mastery or a review receipt. This
bridge only identifies actual submitted, individually assessed exam items with
an exact current due canonical criterion, and freezes their actual source for
the E6 service. The owner must declare independent exam work and authorize a
new real E6 criterion review; only that service's accepted receipt and cycle
CAS can settle/reward. No writes, model calls or score conversion occur here.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
from fastapi import APIRouter, Header, HTTPException, Request
from sqlalchemy import text

import c3_changes as c3
import e1_evidence
import e3_exam_service as exam_service
import e4_projects
import echoes
import guide_api
import library_api as library
import notes
import papers
import surface_layout as surface

MAX_ANSWER=16_000


def _need(condition,status,detail):
    if not condition:raise HTTPException(status,detail)


def _when(value):
    try:
        parsed=datetime.fromisoformat(value) if isinstance(value,str) else value
        if not isinstance(parsed,datetime) or parsed.tzinfo is None:raise ValueError
        return parsed.astimezone(timezone.utc)
    except (ValueError,TypeError,OverflowError):raise HTTPException(409,"Invalid review time") from None


def _sha(value):return sha256(value.encode("utf8")).hexdigest()


def _read_json(raw,detail="Frozen exam record is unavailable"):
    try:
        value=json.loads(raw)
        if not isinstance(value,dict):raise ValueError
        return value
    except (TypeError,ValueError):raise HTTPException(409,detail) from None


def _scope_current(ctx,scope):
    _need(isinstance(scope,dict) and isinstance(scope.get("galaxyIds"),list) and isinstance(scope.get("noteIds"),list),409,"Exam source scope was not frozen")
    gids=scope["galaxyIds"];nids=scope["noteIds"]
    _need(all(isinstance(x,str) and x for x in gids+nids) and len(set(gids))==len(gids) and len(set(nids))==len(nids),409,"Invalid frozen exam source scope")
    if ctx is not None:
        permitted=library.policy_for(ctx["policy"],set(gids))
        _need(permitted["read"] and permitted["send"] and all(g in ctx["sky"] and ctx["sky"][g].get("kind")=="\u661f\u7cfb" and surface.active_body(g,ctx["sky"]) for g in gids),403,"Exam origin scope cannot currently be shared")
        for uid in nids:
            _need(uid in ctx["records"] and uid not in ctx["aliases"],403,"Exam origin source was withdrawn or moved")
            info=library.info(ctx,uid)
            _need(info["shareEligible"] and set(info["galaxyIds"])<=set(gids),403,"Exam origin source no longer permits sharing")
    return dict(galaxyIds=sorted(gids),noteIds=sorted(nids))


def _paper(db,examId,revision,now,ctx):
    _need(type(revision) is int and revision>=0,422,"Exact exam revision required")
    row=papers._exam_row(db,examId)
    _need(row["submitted"] and row["revision"]==revision,409,"Exam must be submitted at the exact current revision")
    snapshot=_read_json(row["snapshot"]);paper=snapshot.get("paper")
    _need(isinstance(paper,dict) and paper.get("id")==examId and paper.get("managedE3") is True,422,"Only submitted managed E3 exams may be considered")
    generation=paper.get("generationReceipt");refs=paper.get("objectiveRefs");questions=paper.get("questions");rubrics=paper.get("rubrics");answers=snapshot.get("answers")
    _need(isinstance(generation,dict) and isinstance(generation.get("id"),str) and isinstance(generation.get("requestBinding"),str)
        and all(isinstance(v,list) for v in (refs,questions,rubrics,answers)) and 1<=len(refs)==len(questions)==len(rubrics)==len(answers)<=50,409,"Exam does not retain actual frozen question/source mappings")
    _need(surface.has(db,"generated_papers") and surface.has(db,"e3_exam_receipts"),409,"Original exam generation receipt missing")
    frozen=_read_json(db.scalar(text("SELECT data FROM generated_papers WHERE id=:id"),dict(id=examId)))
    frozen.pop("keys",None)
    _need(frozen==paper,409,"Submitted question/objective mappings differ from generated record")
    generation_found=False
    for raw, in db.execute(text("SELECT result FROM e3_exam_receipts WHERE exam_id=:id AND phase='paper' AND state='done'"),dict(id=examId)):
        record=_read_json(raw)
        if all(record.get(k)==v for k,v in paper.items()):generation_found=True;break
    _need(generation_found,409,"Actual original generation receipt no longer matches the frozen paper")
    submitted=snapshot.get("submitted_at")
    try:
        _need(type(submitted) in (float,int),409,"Actual exam submission timestamp missing")
        submitted=datetime.fromtimestamp(submitted,timezone.utc)
    except (ValueError,OverflowError,OSError):raise HTTPException(409,"Actual exam submission timestamp invalid") from None
    _need(submitted<=now,409,"Exam submission is not current at the review clock")
    scope=_scope_current(ctx,paper.get("scopeTarget"))
    return row,snapshot,paper,submitted,scope


def _canonical_index(db):
    aliases=surface.aliases(db);layout=surface.rows(db);plots={p["knowledgeId"]:p for p in layout};by_note=surface.primary_index(layout,aliases)
    def canon(value):
        body=surface.resolve(value or "",aliases);plot=plots.get(body) or by_note.get(body)
        return plot["knowledgeId"] if plot else body
    return canon


def _criterion(db,ref,canon):
    _need(isinstance(ref,dict) and isinstance(ref.get("taskId"),str) and type(ref.get("index")) is int and ref["index"]>=0,422,"Exam item has no frozen actual criterion")
    task=_read_json(db.scalar(text("SELECT snapshot FROM cognitive_tasks WHERE id=:id"),dict(id=ref["taskId"])),"Actual exam target task is unavailable")
    criteria=task.get("criteria",[]);_need(ref["index"]<len(criteria),409,"Actual frozen criterion is no longer present")
    criterion=criteria[ref["index"]]
    _need(isinstance(criterion,dict) and all(isinstance(criterion.get(x),str) and criterion[x] and ref.get(x)==criterion[x] for x in ("dimension","standard")),409,"Actual criterion changed since exam generation")
    canonical=canon(task.get("body_id"));_need(canonical and canonical==canon(ref.get("bodyId")),409,"Exact canonical exam target changed")
    relation=None;other=None
    if task.get("e4Project"):
        project,item=e4_projects.bound(db,ref["taskId"])
        _need(item is not None,409,"Actual exam project target unavailable")
        if item["kind"]=="relation":
            relation=item.get("relationId");other=canon(item.get("relatedKnowledgeId"));_need(relation and other,409,"Actual relation endpoint unavailable")
    return dict(criterion=dict(dimension=criterion["dimension"],standard=criterion["standard"]),bodyId=canonical,
                scopeBodyIds=[canonical,other] if relation else [canonical],relationId=relation)


def _match_unit(units,target):
    criterion=target["criterion"]
    candidates=[u for u in units.values() if u.get("body_id")==target["bodyId"] and u.get("relationId")==target["relationId"]
        and list(u.get("scopeBodyIds",[]))==target["scopeBodyIds"] and u.get("dimension")==criterion["dimension"] and u.get("standard")==criterion["standard"]]
    _need(len(candidates)==1,409,"No unique current review unit matches this exact canonical criterion")
    return candidates[0]


def _actual_item(db,row,snapshot,paper,index):
    # Hidden objective keys and points are never used as a review assessment.
    _need(paper.get("kind")!="\u5355\u9009",422,"Objective marks cannot substitute for independent review evidence")
    grades=snapshot.get("grades");versions=snapshot.get("gradeVersions")
    _need(type(index) is int and 0<=index<len(paper["questions"]) and isinstance(grades,list) and index<len(grades)
        and isinstance(versions,list) and index<len(versions) and isinstance(versions[index],list) and bool(versions[index]),409,"Exam item has no actual current individual grading receipt")
    grade=grades[index];latest=versions[index][-1]
    _need(isinstance(grade,dict) and isinstance(latest,dict) and grade.get("criticalError") is False and grade.get("sufficient") is True
        and grade.get("confidence")=="high" and type(grade.get("score")) is int and grade["score"]>0,409,"Exam item was not individually assessed with sufficient current evidence")
    try:valid=e1_evidence._managed_exam_grade(db,row["id"],snapshot,index,grade)
    except (ValueError,TypeError,KeyError,IndexError):valid=False
    _need(valid,409,"Actual exam item assessment or original submitted evidence changed")
    content=exam_service._sources(db,row,snapshot,[index])[0]
    question=content.get("question");rubric=content.get("rubric")
    _need(isinstance(question,str) and question.strip() and isinstance(rubric,dict) and rubric.get("questionDigest")==c3.digest(question),409,"Frozen exam question changed")
    answer=content.get("answer");pdf_text=content.get("pdfText","")
    if not isinstance(answer,str) or not isinstance(pdf_text,str):raise HTTPException(409,"Actual exam answer unavailable")
    # Preserve actual submitted typed/PDF fragments, do not infer vision or
    # reconstruct unprovided text. PDF reader/byte digest was verified above.
    if pdf_text:answer=answer+"\n[Locally extracted submitted PDF answer]\n"+pdf_text if answer.strip() else pdf_text
    _need(answer.strip() and len(c3.canonical(dict(originalExamQuestion=question,originalExamAnswer=answer,ownerIndependentDeclaration=True)))<=MAX_ANSWER,
          422,"Actual exam answer is empty or exceeds one authorized review evidence limit")
    return dict(question=question,answer=answer,gradeReceiptId=latest["receipt"]["id"],gradeEvidenceDigest=latest["evidenceDigest"],
                originalAnswerDigest=content["evidenceDigest"],assessmentVersion=latest.get("version"),assessmentKind=latest.get("kind"))


def _mapped(db,row,snapshot,paper,submitted,scope,ctx,units,canon,itemIndex,now):
    target=_criterion(db,paper["objectiveRefs"][itemIndex],canon);unit=_match_unit(units,target)
    due=_when(unit["due"]);_need(due<=submitted and due<=now,409,"This item's current review cycle was not due at actual exam submission")
    _need(isinstance(unit.get("cycle"),str) and type(unit.get("revision")) is int and isinstance(unit.get("sourceBinding"),str),409,"Current review cycle or proof binding unavailable")
    actual=_actual_item(db,row,snapshot,paper,itemIndex)
    metadata=dict(examId=row["id"],examRevision=row["revision"],itemIndex=itemIndex,unitId=unit["id"],cycle=unit["cycle"],unitRevision=unit["revision"],
        knowledgeId=unit.get("knowledgeId"),relationId=unit.get("relationId"),criterion=target["criterion"],criterionDigest=c3.digest(target["criterion"]),
        objectiveRef=paper["objectiveRefs"][itemIndex],scopeTarget=scope,scopeBodyIds=target["scopeBodyIds"],sourceBinding=unit["sourceBinding"],
        dueAt=due.isoformat(),submittedAt=submitted.isoformat(),generationReceiptId=paper["generationReceipt"]["id"],
        gradeReceiptId=actual["gradeReceiptId"],gradeEvidenceDigest=actual["gradeEvidenceDigest"],assessmentVersion=actual["assessmentVersion"],assessmentKind=actual["assessmentKind"])
    # Pin metadata from preview through final settlement without exporting note content.
    versions=None if ctx is None else [(uid,ctx["records"][uid][1]["expected_version"],ctx["epochs"].get(uid,0),
        sorted(ctx["domain"].get(uid,()))) for uid in scope["noteIds"]]
    digest=c3.digest([metadata,versions,actual["originalAnswerDigest"],_sha(actual["question"]),_sha(actual["answer"])])
    return dict(metadata,sourceDigest=digest,question=actual["question"],answer=actual["answer"],originalAnswerDigest=actual["originalAnswerDigest"])


def _units(db,units):return echoes.units(db,readonly=True) if units is None else units


def candidates(db,examId,expectedRevision,now,ctx=None,units=None):
    """Actual read-only unique due-item preview; no answer/hidden key/score."""
    now=_when(now);row,snapshot,paper,submitted,scope=_paper(db,examId,expectedRevision,now,ctx)
    units=_units(db,units);canon=_canonical_index(db);eligible=[];unavailable=[];used=set()
    if paper.get("kind")!="\u5355\u9009":
        for i in range(len(paper["questions"])):
            try:
                found=_mapped(db,row,snapshot,paper,submitted,scope,ctx,units,canon,i,now)
                if found["cycle"] in used:
                    unavailable.append(dict(itemIndex=i,reason="duplicate-current-cycle-coverage"));continue
                used.add(found["cycle"]);eligible.append({k:v for k,v in found.items() if k not in ("answer","question")})
            except HTTPException as exc:unavailable.append(dict(itemIndex=i,reason=str(exc.detail)))
    else:unavailable=[dict(itemIndex=i,reason="objective-marks-not-independent-review-evidence") for i in range(len(paper["questions"]))]
    due=sorted((u for u in units.values() if _when(u["due"])<=now),key=lambda u:(_when(u["due"]),u["id"]))
    covered={x["unitId"] for x in eligible}
    return dict(examId=examId,examRevision=expectedRevision,submittedAt=submitted.isoformat(),scopeTarget=scope,dueCount=len(due),coveredCount=len(eligible),
                candidates=eligible,unavailableItems=unavailable,uncovered=[dict(unitId=u["id"],cycle=u["cycle"],unitRevision=u["revision"],knowledgeId=u.get("knowledgeId"),relationId=u.get("relationId")) for u in due if u["id"] not in covered],
                previewOnly=True,requiresIndependentAdjudication=True)


def source(db,examId,revision,itemIndex,unitId,cycle,unitRevision,now,ctx=None,expectedDigest=None,units=None):
    """Resolve the explicitly selected exact item again at admission and CAS.

    `expectedDigest` matches the read-only preview. Caller requires actual
    independent declaration, source permission, current budget and #125 receipt.
    """
    now=_when(now);row,snapshot,paper,submitted,scope=_paper(db,examId,revision,now,ctx)
    _need(type(itemIndex) is int and 0<=itemIndex<len(paper["questions"]),422,"Invalid exam item selection")
    units=_units(db,units);found=_mapped(db,row,snapshot,paper,submitted,scope,ctx,units,_canonical_index(db),itemIndex,now)
    _need(found["unitId"]==unitId and found["cycle"]==cycle and found["unitRevision"]==unitRevision,409,"Exam item or current review cycle changed")
    _need(expectedDigest is None or found["sourceDigest"]==expectedDigest,409,"Exam source changed after preview")
    return found


def router(home,active_workspace,database,authorize):
    """Authenticated local preview only. Existing E6 Turn owns every mutation."""
    api=APIRouter(prefix="/api/v2/learning/reviews",route_class=guide_api.RedactedRoute)
    @api.get("/exams/{examId}/preview")
    def preview(examId:str,path:str,revision:int,request:Request,origin:str|None=Header(None),x_session:str=Header()):
        authorize(origin=origin or f"{request.url.scheme}://{request.url.netloc}",x_session=x_session)
        with notes.lock,library.LOCK,guide_api.LOCK:
            root=active_workspace(path);identity=guide_api.profile_id(root)
            manifest=json.loads((root/"universe.json").read_text("utf8"))
            with database(root).begin() as db:
                db.exec_driver_sql("BEGIN");db.info["workspace_root"]=root
                result=candidates(db,examId,revision,datetime.now(timezone.utc),library.context(home,root,db))
                _need(active_workspace(path)==root and guide_api.profile_id(root)==identity,409,"Current review workspace changed")
                return dict(workspaceId=manifest["id"],profileInstanceId=manifest.get("profileInstanceId"),**result)
    return api
