"""E4 immutable local evidence and conclusion lineage. No model/network/score.

A readable source and owner-declared independent root do not establish mastery.
Actual understanding/practice remains an E3 assessment on frozen criteria.
"""
from __future__ import annotations
import base64
from hashlib import sha256
from io import BytesIO
import json
from time import time
from typing import Annotated, Literal
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4
from zipfile import ZipFile, BadZipFile
import xml.etree.ElementTree as ET
import zlib
import struct
import unicodedata

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

MAX_FILE=4*1024*1024
MAX_UPLOAD=((MAX_FILE+2)//3)*4
MAX_TEXT=100_000
MAX_PAGES=40
MAX_RANGES=512
MAX_RANGE=12_000
MAX_ARCHIVE_INFLATED=16*1024*1024
MAX_IMAGE_PIXELS=16_000_000
MAX_ARTIFACTS=300
MAX_CLAIMS=1000
Key=Annotated[str,Field(min_length=1,max_length=160)]
Short=Annotated[str,Field(min_length=1,max_length=500)]

class Strict(BaseModel):
    model_config=ConfigDict(strict=True,extra="forbid",str_strip_whitespace=False)

class Locator(Strict):
    part:Key
    offset:int=Field(ge=0,le=MAX_TEXT)
    length:int=Field(ge=1,le=MAX_RANGE)

class ArtifactInput(Strict):
    kind:Literal["text","code","image","document","repository","exam","link"]
    title:Short
    role:Literal["evidence","background","material","certificate"]="evidence"
    filename:Annotated[str,Field(min_length=1,max_length=200)]|None=None
    mediaType:Annotated[str,Field(min_length=1,max_length=100)]|None=None
    data:Annotated[str,Field(min_length=1,max_length=MAX_UPLOAD)]|None=None
    text:Annotated[str,Field(min_length=1,max_length=MAX_TEXT)]|None=None
    url:Annotated[str,Field(min_length=1,max_length=2048)]|None=None
    repositoryRevision:Key|None=None
    repositoryPath:Annotated[str,Field(min_length=1,max_length=300)]|None=None
    artifactId:Key|None=None
    previousVersionId:Key|None=None
    examId:Key|None=None
    expectedExamRevision:int|None=Field(default=None,ge=0)

class ClaimInput(Strict):
    conclusionKey:Key
    conditions:Short
    statement:Short
    artifactVersionId:Key
    locator:Locator|None=None
    method:Literal["original","derivative","context","unknown"]
    originClaimIds:list[Key]=Field(default_factory=list,max_length=32)
    stance:Literal["support","contradict"]="support"

def _need(condition,status,detail):
    if not condition:raise HTTPException(status,detail)

def _canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))
def _digest(value):return sha256(value).hexdigest() if isinstance(value,bytes) else sha256(_canonical(value).encode("utf8")).hexdigest()
def _text_digest(value):return sha256(value.encode("utf8")).hexdigest()
def _norm(value):return " ".join(unicodedata.normalize("NFKC",value).casefold().split())

def _tables(db):
    db.execute(text("""CREATE TABLE IF NOT EXISTS e4_artifact_versions (
        version_id TEXT PRIMARY KEY,artifact_id TEXT NOT NULL,project_id TEXT NOT NULL,
        ordinal INTEGER NOT NULL,meta TEXT NOT NULL,raw BLOB NOT NULL,parts TEXT NOT NULL,
        withdrawn INTEGER NOT NULL DEFAULT 0,UNIQUE(artifact_id,ordinal))"""))
    db.execute(text("CREATE INDEX IF NOT EXISTS e4_artifact_project_idx ON e4_artifact_versions(project_id,artifact_id,ordinal)"))
    db.execute(text("""CREATE TABLE IF NOT EXISTS e4_provenance_claims (
        claim_id TEXT PRIMARY KEY,project_id TEXT NOT NULL,ordinal INTEGER NOT NULL,
        data TEXT NOT NULL, UNIQUE(project_id,ordinal))"""))
    db.execute(text("CREATE INDEX IF NOT EXISTS e4_claim_project_idx ON e4_provenance_claims(project_id,ordinal)"))

def _public_url(value):
    if value is None:return None
    try:
        u=urlsplit(value.strip())
        # Inert reference, never fetch. Reject embedded credentials and queries
        # rather than retain or send accidental tokens.
        _need(u.scheme in ("http","https") and bool(u.hostname) and not u.username and not u.password
            and not u.query and not u.fragment and u.port in (None,80,443),422,"Use a plain HTTP(S) URL without credentials, query or fragment")
        _need(not any(ord(c)<32 for c in value),422,"Invalid source URL")
        return urlunsplit((u.scheme.lower(),u.netloc.lower(),u.path or "/","",""))
    except (ValueError,UnicodeError):raise HTTPException(422,"Invalid source URL") from None

def _source_id(url,path=None):
    if not url:return None
    u=urlsplit(url)
    # Different files/declared commits of one remote repository do not by
    # themselves establish two independent origins for the same conclusion.
    # Exact file/commit locator remains independently visible in artifact meta.
    return _digest([u.hostname,u.path.rstrip("/")])

def _safe_name(name):
    if name is None:return None
    _need(name.strip() and name not in (".","..") and not any(x in name for x in ("/","\\",":","\x00"))
        and not any(ord(c)<32 for c in name),422,"Use a file name, not a path")
    return name

def _repo_path(value):
    if value is None:return None
    _need(not value.startswith(("/","\\")) and "\\" not in value and ":" not in value and
        all(p not in ("",".","..") for p in value.split("/")) and not any(ord(c)<32 for c in value),422,"Use a safe relative repository file locator")
    return value

def _plain(raw):
    try:
        value=raw.decode("utf-8-sig",errors="strict")
        if not value.strip() or len(value)>MAX_TEXT or any(ord(c)<32 and c not in "\r\n\t\f" for c in value):return None
        return value
    except UnicodeError:return None

def _part(part,kind,label,body):
    return dict(part=part,kind=kind,label=label,characters=len(body),digest=_text_digest(body),content=body)

def _pdf(raw):
    from pypdf import PdfReader
    if not raw.startswith(b"%PDF-"):return [],"Invalid PDF signature"
    if any(t in raw for t in (b"/JavaScript",b"/Launch",b"/EmbeddedFile",b"/OpenAction",b"/RichMedia")):return [],"Active PDF features are not read"
    try:
        reader=PdfReader(BytesIO(raw),strict=True)
        if reader.is_encrypted:return [],"Encrypted PDF requires a readable user-provided copy"
        if not 1<=len(reader.pages)<=MAX_PAGES:return [],"PDF page limit exceeded"
        out=[];total=0
        for index,page in enumerate(reader.pages,1):
            data=page.get_contents()
            if data and len(data.get_data())>2*MAX_FILE:return [],"PDF content expansion exceeds limit"
            value=page.extract_text() or ""
            if value.strip():
                total+=len(value)
                if total>MAX_TEXT:return [],"PDF extracted text exceeds limit"
                out.append(_part(f"page:{index}","pdf-page-span",f"Page {index}",value))
        return out,"" if out else "No readable text; provide text or independently verified OCR"
    except Exception:return [],"PDF could not be read safely"

def _docx(raw):
    try:
        with ZipFile(BytesIO(raw)) as archive:
            entries=archive.infolist()
            if len(entries)>512 or sum(x.file_size for x in entries)>MAX_ARCHIVE_INFLATED:return [],"Document archive exceeds bounded expansion"
            names=set()
            for entry in entries:
                name=entry.filename
                if (not name or name.startswith(("/","\\")) or "\\" in name or ":" in name or any(p in (".","..") for p in name.split("/"))
                    or entry.flag_bits&1 or ((entry.external_attr>>16)&0o170000)==0o120000 or name in names):return [],"Unsafe document archive"
                names.add(name)
            if "word/document.xml" not in names or "[Content_Types].xml" not in names:return [],"Not a readable DOCX document"
            info=archive.getinfo("word/document.xml")
            if info.file_size>2*MAX_FILE:return [],"Document XML exceeds limit"
            with archive.open(info) as fh:xml=fh.read(2*MAX_FILE+1)
            if len(xml)>2*MAX_FILE or b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():return [],"Unsafe document XML"
            # No archive extraction, macros, relationships or external links.
            root=ET.fromstring(xml);prefix="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            total=0;out=[]
            for index,p in enumerate(root.iter(prefix+"p"),1):
                value="".join((x.text or "") if x.tag==prefix+"t" else "\t" if x.tag==prefix+"tab" else "\n" if x.tag==prefix+"br" else "" for x in p.iter())
                if value.strip():
                    total+=len(value)
                    if total>MAX_TEXT or len(out)>=MAX_RANGES:return [],"Document text/paragraph limit exceeded"
                    out.append(_part(f"paragraph:{index}","document-paragraph-span",f"Paragraph {index}",value))
            return out,"" if out else "No readable document text"
    except (BadZipFile,KeyError,OSError,RuntimeError,ValueError,ET.ParseError,OverflowError):return [],"Document could not be read safely"

def _png_valid(raw):
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):return False
    offset=8;header=None;payload=[];finished=False;count=0;palette=False
    try:
        while offset+12<=len(raw):
            length=struct.unpack_from(">I",raw,offset)[0];kind=raw[offset+4:offset+8];end=offset+12+length
            if length>MAX_FILE or end>len(raw) or count>=1024:return False
            value=raw[offset+8:end-4]
            if struct.unpack_from(">I",raw,end-4)[0]!=(zlib.crc32(kind+value)&0xffffffff):return False
            if not count:
                if kind!=b"IHDR" or length!=13:return False
                header=struct.unpack(">IIBBBBB",value)
            elif kind==b"IHDR":return False
            elif kind==b"PLTE":palette=bool(length and length%3==0 and length<=768)
            elif kind==b"IDAT":payload.append(value)
            elif kind==b"IEND":
                if length:return False
                finished=True;offset=end;break
            offset=end;count+=1
        if not finished or offset!=len(raw) or not header or not payload:return False
        w,h,depth,color,comp,flt,interlace=header
        channels={0:1,2:3,3:1,4:2,6:4}.get(color)
        valid_depth={0:{1,2,4,8,16},2:{8,16},3:{1,2,4,8},4:{8,16},6:{8,16}}.get(color,set())
        if not channels or not w or not h or w*h>MAX_IMAGE_PIXELS or depth not in valid_depth or comp or flt or interlace or color==3 and not palette:return False
        row=(w*depth*channels+7)//8+1;expected=row*h
        if expected>MAX_ARCHIVE_INFLATED:return False
        decoder=zlib.decompressobj();pixels=decoder.decompress(b"".join(payload),expected+1)
        return bool(len(pixels)==expected and decoder.eof and not decoder.unused_data and all(pixels[i]<=4 for i in range(0,expected,row)))
    except (ValueError,struct.error,zlib.error,IndexError):return False

def _jpeg_valid(raw):
    # Container validation only. No claim of actual vision or pixel reading.
    if not raw.startswith(b"\xff\xd8") or not raw.endswith(b"\xff\xd9"):return False
    pos=2;size=False
    try:
        for _ in range(2048):
            if pos>=len(raw)-2 or raw[pos]!=255:return False
            while pos<len(raw) and raw[pos]==255:pos+=1
            marker=raw[pos];pos+=1
            if marker in (0xd8,0xd9) or marker in range(0xd0,0xd8):return False
            length=struct.unpack_from(">H",raw,pos)[0];end=pos+length
            if length<2 or end>len(raw)-2:return False
            if marker in (0xc0,0xc1,0xc2):
                if length<8:return False
                h,w=struct.unpack_from(">HH",raw,pos+3);size=bool(w and h and w*h<=MAX_IMAGE_PIXELS)
            if marker==0xda:return bool(size and end<len(raw)-2)
            pos=end
        return False
    except (IndexError,struct.error):return False

def _read(raw,kind,filename,mime,path):
    suffix=(path or filename or "").casefold().rsplit(".",1)[-1];mime=(mime or "").casefold()
    if kind=="image":
        png=_png_valid(raw);jpeg=not png and _jpeg_valid(raw)
        if png and mime not in ("","image/png","application/octet-stream") or jpeg and mime not in ("","image/jpeg","image/jpg","application/octet-stream"):
            return "unreadable","Image type does not match actual bytes",[]
        if not png and not jpeg:return "unreadable","Unsupported, malformed or out-of-limit image",[]
        return "needs-vision","Image bytes retained; no approved pixel-reading assessment capability",[]
    if kind in ("document","exam") and (suffix=="pdf" or mime=="application/pdf" or raw.startswith(b"%PDF-")):
        parts,reason=_pdf(raw)
    elif kind in ("document","exam") and (suffix=="docx" or mime=="application/vnd.openxmlformats-officedocument.wordprocessingml.document"):
        parts,reason=_docx(raw)
    elif kind in ("text","code","document","exam","repository"):
        value=_plain(raw);part="repo-file" if kind=="repository" else "text"
        source_kind="repo-file-span" if kind=="repository" else "code-span" if kind=="code" else "text-span"
        parts=[_part(part,source_kind,path or filename or "Text",value)] if value is not None else []
        reason="" if parts else "No bounded UTF-8 text can be read"
    else:parts=[];reason="This reference has no locally read content"
    return ("readable" if parts else "unreadable"),reason,parts

def _exam_snapshot(db,uid,revision=None):
    import papers
    row=papers._exam_row(db,uid);view=papers._view(row)
    _need(row["submitted"] and view.get("paper",{}).get("managedE3"),422,"Select an actual submitted managed E3 exam")
    _need(revision is None or row["revision"]==revision,409,"Exam record version changed")
    # Only actual submitted items; no hidden objective key. The exam is
    # auxiliary context, not an independently rewarded second score.
    value=dict(examId=uid,revision=row["revision"],submitted=True,answers=view.get("answers",[]),grades=view.get("grades",[]),
               gradeVersions=view.get("gradeVersions",[]),questions=view["paper"].get("questions",[]))
    raw=_canonical(value).encode("utf8");_need(len(raw)<=MAX_FILE,422,"Exam snapshot exceeds limit")
    return row["revision"],raw,value

def _prepare(db,inp):
    _need(bool(inp.title.strip()),422,"Artifact title is required")
    filename=_safe_name(inp.filename);url=_public_url(inp.url);path=_repo_path(inp.repositoryPath)
    _need(not(inp.data is not None and inp.text is not None),422,"Choose one exact local source")
    if inp.expectedExamRevision is not None:_need(inp.examId is not None,422,"Exam revision without exam identity")
    if inp.examId is not None:
        _need(inp.kind=="exam" and inp.data is None and inp.text is None and not url and not path and not inp.repositoryRevision,422,"An actual exam cannot be overwritten by uploaded content")
        revision,raw,value=_exam_snapshot(db,inp.examId,inp.expectedExamRevision)
        parts=[];total=0
        for index,question in enumerate(value["questions"]):
            answer=value["answers"][index] if index<len(value["answers"]) else ""
            grade=value["grades"][index] if index<len(value["grades"]) else None
            content=_canonical(dict(question=question,answer=answer,grade=grade))
            total+=len(content)
            if total>MAX_TEXT:parts=[];break
            parts.append(_part(f"item:{index+1}","exam-item",f"Exam item {index+1}",content))
        return raw,parts,dict(role="background",readStatus="readable" if parts else "unreadable",reason="Actual submitted exam context; not a second score",sourceExamRevision=revision,examId=inp.examId,filename=None,mediaType="application/json",url=None,repositoryPath=None,repositoryRevision=None)
    _need(inp.kind=="repository" or path is None and inp.repositoryRevision is None,422,"Repository locators are only for repository attachments")
    if inp.kind in ("repository","link"):_need(url is not None,422,"Repository/link source URL required")
    if inp.kind=="link":_need(inp.data is None and inp.text is None,422,"Links are inert references; upload a text snapshot separately")
    if inp.data is not None:
        try:raw=base64.b64decode(inp.data,validate=True)
        except (ValueError,TypeError):raise HTTPException(422,"Invalid attachment data") from None
        _need(0<len(raw)<=MAX_FILE,422,"Attachment exceeds 4 MiB or is empty")
    elif inp.text is not None:
        _need(inp.kind not in ("image","link"),422,"Use actual image bytes or a separate text attachment")
        raw=inp.text.encode("utf8");_need(len(raw)<=MAX_FILE,422,"Attachment exceeds 4 MiB")
    else:raw=b""
    if inp.kind=="repository" and raw:_need(bool(path and inp.repositoryRevision and inp.repositoryRevision.strip()),422,"Repository snapshot requires selected relative file and declared revision")
    if not raw:
        _need(inp.kind in ("repository","link"),422,"Explicit local attachment content required")
        status,reason,parts="reference-only","External source retained as a reference; no network read or remote revision verification",[]
    else:
        status,reason,parts=_read(raw,inp.kind,filename,inp.mediaType,path)
        if inp.kind=="repository" and status=="readable":reason="User-provided file snapshot; remote commit not independently verified"
    return raw,parts,dict(role=inp.role,readStatus=status,reason=reason,filename=filename,mediaType=inp.mediaType,url=url,repositoryPath=path,repositoryRevision=inp.repositoryRevision,examId=None,sourceExamRevision=None)

def _row(db,project_id,version_id):
    _need(db.dialect.has_table(db,"e4_artifact_versions"),404,"Artifact version not found")
    row=db.execute(text("SELECT * FROM e4_artifact_versions WHERE version_id=:v AND project_id=:p"),dict(v=version_id,p=project_id)).mappings().first()
    _need(row is not None,404,"Artifact version is not in this project")
    return row

def _current(db,row,meta):
    if row["withdrawn"]:return False,"withdrawn"
    raw=bytes(row["raw"]);digest=_digest(raw) if raw else _digest(["external-reference",meta.get("url"),meta.get("repositoryRevision"),meta.get("repositoryPath")])
    if digest!=meta["digest"]:return False,"source-digest-changed"
    if meta.get("examId"):
        try:_,current,_=_exam_snapshot(db,meta["examId"],meta["sourceExamRevision"])
        except HTTPException:return False,"exam-version-changed"
        if _digest(current)!=meta["digest"]:return False,"exam-source-changed"
    return True,"current"

def _dto(db,row):
    meta=json.loads(row["meta"]);current,state=_current(db,row,meta)
    return dict(**meta,withdrawn=bool(row["withdrawn"]),sourceCurrent=current,sourceState=state)

def put(db,projectId,inp:ArtifactInput):
    _need(isinstance(inp,ArtifactInput),422,"Strict artifact input required")
    _tables(db);raw,parts,fields=_prepare(db,inp)
    digest=_digest(raw) if raw else _digest(["external-reference",fields["url"],fields["repositoryRevision"],fields["repositoryPath"]])
    source_key=_source_id(fields.get("url"),fields.get("repositoryPath"))
    inputs=dict(kind=inp.kind,title=inp.title.strip(),digest=digest,sourceKey=source_key,**fields,
                readRanges=[{k:v for k,v in p.items() if k!="content"} for p in parts])
    if inp.artifactId is None:
        _need(inp.previousVersionId is None,422,"Need an actual artifact identity for a previous version")
        existing=db.execute(text("SELECT * FROM e4_artifact_versions WHERE project_id=:p AND withdrawn=0 ORDER BY ordinal DESC"),dict(p=projectId)).mappings()
        for row in existing:
            meta=json.loads(row["meta"])
            if all(meta.get(k)==v for k,v in inputs.items()) and _current(db,row,meta)[0]:return _dto(db,row)
        artifact_id=uuid4().hex;previous=None;ordinal=1
    else:
        latest=db.execute(text("SELECT * FROM e4_artifact_versions WHERE project_id=:p AND artifact_id=:a ORDER BY ordinal DESC LIMIT 1"),dict(p=projectId,a=inp.artifactId)).mappings().first()
        _need(latest is not None,404,"Artifact is not in this project")
        lastmeta=json.loads(latest["meta"])
        if inp.previousVersionId==lastmeta.get("previousVersionId") and all(lastmeta.get(k)==v for k,v in inputs.items()) and _current(db,latest,lastmeta)[0]:return _dto(db,latest)
        _need(inp.previousVersionId==latest["version_id"],409,"Artifact revision changed; re-open before append")
        artifact_id=inp.artifactId;previous=latest["version_id"];ordinal=latest["ordinal"]+1
    _need(db.scalar(text("SELECT count(*) FROM e4_artifact_versions WHERE project_id=:p"),dict(p=projectId))<MAX_ARTIFACTS,429,"Artifact version limit reached")
    version_id=uuid4().hex;meta=dict(**inputs,artifactId=artifact_id,versionId=version_id,revision=ordinal,previousVersionId=previous,createdAt=time())
    db.execute(text("INSERT INTO e4_artifact_versions VALUES (:v,:a,:p,:o,:m,:r,:parts,0)"),dict(v=version_id,a=artifact_id,p=projectId,o=ordinal,m=_canonical(meta),r=raw,parts=_canonical(parts)))
    return _dto(db,_row(db,projectId,version_id))

def describe(db,projectId,artifactVersionIds=None):
    if not db.dialect.has_table(db,"e4_artifact_versions"):
        _need(not artifactVersionIds,404,"Unknown project artifact")
        return []
    if artifactVersionIds is not None:return [_dto(db,_row(db,projectId,uid)) for uid in dict.fromkeys(artifactVersionIds)]
    return [_dto(db,row) for row in db.execute(text("SELECT * FROM e4_artifact_versions WHERE project_id=:p ORDER BY rowid"),dict(p=projectId)).mappings()]

def resolve(db,projectId,versionId,loc:Locator):
    _need(isinstance(loc,Locator),422,"Strict exact locator required")
    row=_row(db,projectId,versionId);meta=json.loads(row["meta"]);current,reason=_current(db,row,meta)
    _need(current,409,"Artifact source no longer current: "+reason)
    _need(meta["readStatus"]=="readable",422,"Artifact is not readable by this evaluator")
    part=next((p for p in json.loads(row["parts"]) if p["part"]==loc.part),None)
    public=next((p for p in meta["readRanges"] if p["part"]==loc.part),None)
    _need(part is not None and public is not None,422,"Requested read range was not acquired")
    content=part["content"];part_meta={k:v for k,v in part.items() if k!="content"}
    _need(part_meta==public and _text_digest(content)==public["digest"] and len(content)==public["characters"],409,"Artifact read range digest changed")
    _need(loc.offset+loc.length<=len(content),422,"Read locator exceeds actual acquired range")
    excerpt=content[loc.offset:loc.offset+loc.length];_need(bool(excerpt.strip()),422,"Exact read range is empty")
    return dict(sourceId=versionId+":"+loc.part,sourceVersion=public["digest"],artifactId=meta["artifactId"],artifactVersionId=versionId,
                artifactDigest=meta["digest"],part=loc.part,offset=loc.offset,length=loc.length,content=excerpt,anchorDigest=_text_digest(excerpt),
                kind=public["kind"],sourceKey=meta.get("sourceKey"),role=meta["role"])

def withdraw(db,projectId,versionId,withdrawn:bool):
    _need(type(withdrawn) is bool,422,"Explicit boolean withdrawal required");row=_row(db,projectId,versionId)
    if bool(row["withdrawn"])!=withdrawn:
        changed=db.execute(text("UPDATE e4_artifact_versions SET withdrawn=:w WHERE project_id=:p AND version_id=:v AND withdrawn=:prior"),dict(w=int(withdrawn),p=projectId,v=versionId,prior=row["withdrawn"]))
        _need(changed.rowcount==1,409,"Artifact withdrawal state changed")
    return _dto(db,_row(db,projectId,versionId))

def _claims(db,projectId):
    if not db.dialect.has_table(db,"e4_provenance_claims"):return []
    return [json.loads(r) for r, in db.execute(text("SELECT data FROM e4_provenance_claims WHERE project_id=:p ORDER BY ordinal"),dict(p=projectId))]

def _group(row):return row["conclusionKey"],_norm(row["conditions"])

def claim(db,projectId,inp:ClaimInput):
    _need(isinstance(inp,ClaimInput) and bool(inp.conditions.strip()) and bool(inp.statement.strip()),422,"Exact claim and conditions required")
    _tables(db);artifact=_dto(db,_row(db,projectId,inp.artifactVersionId));rows=_claims(db,projectId);by_id={x["claimId"]:x for x in rows}
    _need(all(_group(r)!=(inp.conclusionKey,_norm(inp.conditions)) or _norm(r["statement"])==_norm(inp.statement) for r in rows),422,"This conclusion key/conditions already identify a different statement")
    _need(len(set(inp.originClaimIds))==len(inp.originClaimIds),422,"Duplicate origin claims")
    if inp.method in ("original","derivative"):
        _need(inp.locator is not None and artifact["role"]=="evidence",422,"Evidence needs an actual readable range, not a certificate/material/background")
    if inp.method=="derivative":
        _need(bool(inp.originClaimIds) and all(uid in by_id and _group(by_id[uid])==(inp.conclusionKey,_norm(inp.conditions)) and by_id[uid]["method"] in ("original","derivative") for uid in inp.originClaimIds),422,"Derivation needs same-conclusion original lineage in this project")
    else:_need(not inp.originClaimIds,422,"Only a derivative may reference original claims")
    anchor=resolve(db,projectId,inp.artifactVersionId,inp.locator) if inp.locator is not None else None
    data=inp.model_dump(mode="json");data["conditions"]=inp.conditions.strip();data["statement"]=inp.statement.strip()
    data.update(anchorDigest=anchor["anchorDigest"] if anchor else None,normalizedAnchorDigest=_text_digest(_norm(anchor["content"])) if anchor else None,
                artifactId=artifact["artifactId"],artifactDigest=artifact["digest"],sourceKey=artifact.get("sourceKey"),projectId=projectId)
    for row in rows:
        if all(row.get(k)==v for k,v in data.items()):return _claim_views(db,projectId,rows)[row["claimId"]]
    _need(len(rows)<MAX_CLAIMS,429,"Project claim limit reached")
    uid=uuid4().hex;record=dict(**data,claimId=uid,createdAt=time())
    db.execute(text("INSERT INTO e4_provenance_claims VALUES(:id,:p,:o,:data)"),dict(id=uid,p=projectId,o=len(rows)+1,data=_canonical(record)))
    return _claim_views(db,projectId,rows+[record])[uid]

def _claim_views(db,projectId,rows):
    groups={};out={}
    for r in rows:groups.setdefault(_group(r),[]).append(r)
    for group,items in groups.items():
        originals=[r for r in items if r["method"]=="original"]
        # Same source, bytes, original artifact, or exact normalized anchor for
        # this conclusion/condition are one root. Earliest declaration remains
        # canonical even when withdrawn: copies cannot revive it.
        roots={r["claimId"]:r["claimId"] for r in originals};rank={r["claimId"]:i for i,r in enumerate(originals)}
        def root(uid):
            while roots[uid]!=uid:
                roots[uid]=roots[roots[uid]];uid=roots[uid]
            return uid
        seen={}
        for r in originals:
            uid=r["claimId"]
            for field in ("artifactId","artifactDigest","sourceKey","normalizedAnchorDigest"):
                value=r.get(field)
                if not value:continue
                key=(field,value)
                if key in seen:
                    a,b=root(uid),root(seen[key])
                    if a!=b:
                        if rank[a]<rank[b]:roots[b]=a
                        else:roots[a]=b
                else:seen[key]=uid
        current={}
        for r in items:
            code="unreadable-or-unlocated"
            if r.get("locator") is not None:
                try:
                    resolved=resolve(db,projectId,r["artifactVersionId"],Locator.model_validate(r["locator"]))
                    code="current" if resolved["anchorDigest"]==r["anchorDigest"] else "anchor-changed"
                except HTTPException as exc:code="withdrawn-or-stale" if exc.status_code==409 else "source-unavailable"
            else:
                try:
                    meta=_dto(db,_row(db,projectId,r["artifactVersionId"]))
                    if meta["withdrawn"] or not meta["sourceCurrent"]:code="withdrawn-or-stale"
                except HTTPException:code="source-unavailable"
            current[r["claimId"]]=code
        for r in items:
            uid=r["claimId"];method=r["method"];independent=False;valid=False;root_ids=[];state=current[uid]
            if method=="original":
                origin=root(uid);root_ids=[origin];valid=state=="current" and current[origin]=="current";independent=valid and uid==origin
                state="valid-original" if independent else "deduplicated" if valid else "origin-withdrawn-or-stale" if current[origin]!="current" else state
            elif method=="derivative":
                linked=[out.get(x) for x in r["originClaimIds"]]
                root_ids=sorted({a for link in linked if link for a in link["rootIds"]})
                valid=state=="current" and bool(root_ids) and all(link and link["valid"] for link in linked)
                state="valid-derivative" if valid else "origin-withdrawn-or-stale" if state=="current" else state
            elif state!="withdrawn-or-stale":state="context-only" if method=="context" else "unknown-origin"
            out[uid]=dict(r,rootIds=root_ids,valid=valid,independent=independent,state=state,currentState=state)
    return out

def describe_claims(db,projectId):
    rows=_claims(db,projectId);views=_claim_views(db,projectId,rows)
    return [views[x["claimId"]] for x in rows]

def live_roots(db,projectId,conclusionKey,conditions,refs=None):
    rows=describe_claims(db,projectId);group=[r for r in rows if _group(r)==(conclusionKey,_norm(conditions))]
    by_id={r["claimId"]:r for r in group}
    if refs is not None:
        _need(len(set(refs))==len(refs) and all(uid in by_id for uid in refs),422,"Selected claims are outside the exact conclusion/conditions")
        selected=[by_id[uid] for uid in refs]
    else:selected=group
    support=set();contradict=set()
    for row in selected:
        if not row["valid"]:continue
        # Derivatives cannot produce their own independent supporting stance.
        for root_id in row["rootIds"]:
            origin=by_id[root_id]
            if origin["independent"]:(support if origin["stance"]=="support" else contradict).add(root_id)
        if row["method"]=="original" and not row["independent"]:
            # Conflicting interpretations of one source are not a new root.
            if row["stance"]!=by_id[row["rootIds"][0]]["stance"]:
                (support if row["stance"]=="support" else contradict).update(row["rootIds"])
    state="conflicting" if support and contradict else "supported" if support else "pending"
    return dict(state=state,validRootIds=sorted(support|contradict),supportRootIds=sorted(support),contradictRootIds=sorted(contradict),
                independentCount=len(support),claims=selected)

def source_binding(db,projectId,claimIds,conclusionKey,conditions):
    """Only selected exact current anchors; no implicit raw original export.

    Derivatives may be inspected, but select an original explicitly before its
    text is available for an outward send. This helper never sends anything.
    """
    result=live_roots(db,projectId,conclusionKey,conditions,claimIds);bindings=[]
    for item in result["claims"]:
        if not item["valid"] or item["method"] not in ("original","derivative"):continue
        ref=resolve(db,projectId,item["artifactVersionId"],Locator.model_validate(item["locator"]))
        _need(ref["anchorDigest"]==item["anchorDigest"],409,"Selected evidence anchor changed")
        bindings.append(dict(**ref,claimId=item["claimId"],conclusionKey=item["conclusionKey"],conditions=item["conditions"],method=item["method"],
                             rootIds=item["rootIds"],independent=item["independent"],stance=item["stance"]))
    return dict(**result,fragments=bindings,explicitRootIds=sorted({f["claimId"] for f in bindings if f["independent"] and f["method"]=="original"}))
