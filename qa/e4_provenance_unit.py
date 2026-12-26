"""Real local attachment acquisition and independent-origin lineage tests."""
import base64
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import struct
import sys
import unittest
import zlib
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import HTTPException
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject,NameObject,DecodedStreamObject
from sqlalchemy import create_engine,text
import e4_provenance as p

def b64(value):return base64.b64encode(value).decode()

def pdf(blank=False):
    writer=PdfWriter();page=writer.add_blank_page(width=200,height=200)
    if not blank:
        font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
        page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):font})})
        stream=DecodedStreamObject();stream.set_data(b"BT /F1 12 Tf 20 100 Td (Synthetic proof page) Tj ET");page[NameObject("/Contents")]=writer._add_object(stream)
    writer.add_blank_page(width=200,height=200);out=BytesIO();writer.write(out);return out.getvalue()

def docx(unsafe=False):
    out=BytesIO()
    with ZipFile(out,"w") as arch:
        arch.writestr("[Content_Types].xml","<Types/>")
        arch.writestr("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>First paragraph</w:t></w:r></w:p><w:p><w:r><w:t>Second paragraph</w:t></w:r></w:p></w:body></w:document>')
        if unsafe:arch.writestr("../escape",b"not extracted")
    return out.getvalue()

def png():
    def chunk(k,b):return struct.pack(">I",len(b))+k+b+struct.pack(">I",zlib.crc32(k+b)&0xffffffff)
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(b"\0\xff\0\0"))+chunk(b"IEND",b"")

class ProvenanceTests(unittest.TestCase):
    def setUp(self):self.eng=create_engine("sqlite:///:memory:");self.db=self.eng.connect();self.project="project-a"
    def tearDown(self):self.db.close();self.eng.dispose()
    def upload(self,kind="text",title="Local",project=None,**fields):
        return p.put(self.db,project or self.project,p.ArtifactInput(kind=kind,title=title,**fields))
    def locate(self,source,part="text",offset=0,length=None):
        return p.Locator(part=part,offset=offset,length=length or next(x["characters"] for x in source["readRanges"] if x["part"]==part)-offset)
    def read(self,source,**fields):return p.resolve(self.db,self.project,source["versionId"],self.locate(source,**fields))
    def claim(self,source,method="original",origins=None,key="conclusion-a",conditions="Under stated conditions",stance="support",locator=True):
        resolved=self.locate(source,part=source["readRanges"][0]["part"]) if locator else None
        return p.claim(self.db,self.project,p.ClaimInput(conclusionKey=key,conditions=conditions,statement="Same actual conclusion",artifactVersionId=source["versionId"],locator=resolved,
                         method=method,originClaimIds=origins or [],stance=stance))
    def roots(self,key="conclusion-a",conditions="Under stated conditions",refs=None):return p.live_roots(self.db,self.project,key,conditions,refs)

    def test_real_text_code_docx_pdf_ranges_and_sha256(self):
        a=self.upload(kind="code",title="Code",filename="main.py",text="line one\nline two\n")
        self.assertEqual(a["digest"],sha256(b"line one\nline two\n").hexdigest());self.assertEqual(self.read(a,offset=9,length=8)["content"],"line two")
        self.assertNotIn("content",a["readRanges"][0]);self.assertEqual(a["readRanges"][0]["kind"],"code-span")
        actual_pdf=pdf();b=self.upload(kind="document",filename="evidence.pdf",data=b64(actual_pdf))
        self.assertEqual(b["digest"],sha256(actual_pdf).hexdigest());self.assertEqual([x["part"] for x in b["readRanges"]],["page:1"])
        self.assertIn("Synthetic proof page",self.read(b,part="page:1")["content"])
        self.assertEqual(self.upload(kind="document",filename="blank.pdf",data=b64(pdf(True)))["readStatus"],"unreadable")
        c=self.upload(kind="document",filename="doc.docx",data=b64(docx()))
        self.assertEqual(self.read(c,part="paragraph:2")["content"],"Second paragraph")
        self.assertEqual(self.upload(kind="document",filename="bad.docx",data=b64(docx(True)))["readStatus"],"unreadable")
        with self.assertRaises(HTTPException):self.read(b,part="page:1",length=9999)

    def test_immutable_versions_cross_project_bounds_and_raw_tamper(self):
        a=self.upload(text="First real original")
        self.assertEqual(self.upload(text="First real original")["versionId"],a["versionId"])
        b=self.upload(text="New real version",artifactId=a["artifactId"],previousVersionId=a["versionId"])
        self.assertEqual(b["artifactId"],a["artifactId"]);self.assertNotEqual(b["versionId"],a["versionId"])
        self.assertEqual(self.read(a)["content"],"First real original");self.assertEqual(self.read(b)["content"],"New real version")
        self.assertEqual(self.upload(text="New real version",artifactId=a["artifactId"],previousVersionId=a["versionId"])["versionId"],b["versionId"])
        with self.assertRaises(HTTPException):self.upload(text="different",artifactId=a["artifactId"],previousVersionId=a["versionId"])
        with self.assertRaises(HTTPException):p.resolve(self.db,"foreign",a["versionId"],self.locate(a))
        self.db.execute(text("UPDATE e4_artifact_versions SET raw=:r WHERE version_id=:v"),dict(r=b"fake",v=a["versionId"]))
        self.assertFalse(p.describe(self.db,self.project,[a["versionId"]])[0]["sourceCurrent"])
        with self.assertRaises(HTTPException):self.read(a)

    def test_inert_references_image_and_role_cannot_be_independent(self):
        with patch("socket.socket.connect",side_effect=AssertionError("no network")),patch("subprocess.Popen",side_effect=AssertionError("no child")):
            remote=self.upload(kind="repository",url="https://example.test/repo",repositoryRevision="declared")
            link=self.upload(kind="link",url="https://example.test/paper")
            saved=self.upload(kind="repository",url="https://example.test/repo",repositoryRevision="declared",repositoryPath="src/main.c",text="int main(void) {return 0;}")
            image=self.upload(kind="image",filename="capture.png",mediaType="image/png",data=b64(png()))
            damaged=self.upload(kind="image",filename="fake.png",mediaType="image/png",data=b64(b"not an image"))
        self.assertEqual(remote["readStatus"],"reference-only");self.assertEqual(link["readStatus"],"reference-only")
        self.assertIn("not independently verified",saved["reason"]);self.assertIn("int main",self.read(saved,part="repo-file")["content"])
        other_file=self.upload(kind="repository",title="Another file",url="https://example.test/repo",repositoryRevision="new-declared",repositoryPath="src/check.c",text="int check(void) {return 1;}")
        self.assertEqual(saved["sourceKey"],other_file["sourceKey"])
        self.assertEqual(image["readStatus"],"needs-vision");self.assertEqual(damaged["readStatus"],"unreadable")
        self.assertEqual(image["readRanges"],[])
        with self.assertRaises(HTTPException):p.resolve(self.db,self.project,image["versionId"],p.Locator(part="text",offset=0,length=5))
        cert=self.upload(text="Certificate of attendance",role="certificate")
        with self.assertRaises(HTTPException):self.claim(cert)
        self.assertFalse(self.claim(cert,method="context")["independent"])
        self.assertFalse(self.claim(image,method="unknown",locator=False)["valid"])
        self.assertEqual(self.roots()["state"],"pending")
        with self.assertRaises(HTTPException):self.upload(kind="repository",url="https://example.test/repo",repositoryRevision="x",repositoryPath="../secret",text="bad")
        with self.assertRaises(HTTPException):self.upload(kind="link",url="https://user:pw@example.test/a")

    def test_lineage_dedup_per_condition_and_withdraw_restore(self):
        original=self.upload(title="Original experiment",text="Actual input A and observed output X")
        same=self.upload(title="Renamed file",text="Actual input A and observed output X")
        derivative=self.upload(title="Translated review",text="Different wording of experiment A")
        independent=self.upload(title="Separate experiment",text="Different independent setup produced X")
        a=self.claim(original);copy=self.claim(same);d=self.claim(derivative,method="derivative",origins=[a["claimId"]]);b=self.claim(independent)
        self.assertTrue(a["independent"]);self.assertFalse(copy["independent"]);self.assertEqual(copy["rootIds"],[a["claimId"]])
        self.assertTrue(d["valid"]);self.assertFalse(d["independent"]);self.assertEqual(self.roots()["independentCount"],2)
        other=self.claim(original,conditions="Different conditions");self.assertTrue(other["independent"])
        with self.assertRaises(HTTPException):self.claim(derivative,method="derivative",origins=[other["claimId"]])
        p.withdraw(self.db,self.project,original["versionId"],True)
        now=self.roots();self.assertEqual(now["supportRootIds"],[b["claimId"]]);self.assertEqual(now["state"],"supported")
        self.assertTrue(all(not c["valid"] for c in now["claims"] if c["claimId"] in (a["claimId"],copy["claimId"],d["claimId"])))
        p.withdraw(self.db,self.project,independent["versionId"],True);self.assertEqual(self.roots()["state"],"pending")
        p.withdraw(self.db,self.project,original["versionId"],False);self.assertEqual(self.roots()["supportRootIds"],[a["claimId"]])
        self.assertEqual(len(p.describe_claims(self.db,self.project)),5)

    def test_selected_fragments_not_implicit_roots_or_other_conditions(self):
        a=self.claim(self.upload(text="Root exact source"));d=self.claim(self.upload(title="Summary",text="Only summary selected"),method="derivative",origins=[a["claimId"]])
        result=p.source_binding(self.db,self.project,[d["claimId"]],"conclusion-a","Under stated conditions")
        self.assertEqual([f["content"] for f in result["fragments"]],["Only summary selected"])
        self.assertEqual(result["explicitRootIds"],[])
        full=p.source_binding(self.db,self.project,[a["claimId"],d["claimId"]],"conclusion-a","Under stated conditions")
        self.assertEqual(full["explicitRootIds"],[a["claimId"]])
        self.assertNotIn("Root exact source",str(result))
        b=self.claim(self.upload(title="Contradiction",text="Independent negative result"),stance="contradict")
        self.assertEqual(self.roots()["state"],"conflicting")
        with self.assertRaises(HTTPException):p.source_binding(self.db,self.project,[b["claimId"]],"conclusion-a","Unrelated conditions")
        # No uploads or source-lineage edits create actual scoring/contribution tables.
        self.assertFalse(self.db.dialect.has_table(self.db,"contributions"));self.assertFalse(self.db.dialect.has_table(self.db,"cognitive_tasks"))

    def test_conclusion_statement_and_actual_exam_context_never_fabricate_score(self):
        import papers
        a=self.upload(text="Actual experiment source");self.claim(a)
        with self.assertRaises(HTTPException):p.claim(self.db,self.project,p.ClaimInput(conclusionKey="conclusion-a",conditions="Under stated conditions",statement="Unrelated conclusion",artifactVersionId=a["versionId"],locator=self.locate(a),method="original"))
        paper=dict(id="actual-quiz",managedE3=True,kind="单选",questions=["Q A.1 B.2 C.3 D.4"],keys=["A"],minutes=30,points=5)
        started=papers.start(self.db,paper,managed=True)
        with self.assertRaises(HTTPException):self.upload(kind="exam",examId="actual-quiz")
        submitted=papers.save(self.db,"actual-quiz",papers.Draft(answers=["A"],marked=[False],submit=True,revision=started["revision"]),managed=True)
        linked=self.upload(kind="exam",examId="actual-quiz",expectedExamRevision=submitted["revision"])
        self.assertEqual(linked["role"],"background");self.assertEqual(linked["readRanges"][0]["part"],"item:1")
        self.assertIn('"score":5',self.read(linked,part="item:1")["content"])
        with self.assertRaises(HTTPException):self.claim(linked)
        self.db.execute(text("UPDATE exams SET revision=revision+1 WHERE id='actual-quiz'"))
        self.assertFalse(p.describe(self.db,self.project,[linked["versionId"]])[0]["sourceCurrent"])
        with self.assertRaises(HTTPException):self.read(linked,part="item:1")

if __name__=="__main__":unittest.main(verbosity=2)
