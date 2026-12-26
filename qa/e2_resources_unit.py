"""Focused E2 service/transport tests on an isolated synthetic DB.

These are unit/route tests, not the creator acceptance fixture. Every network
connection is abstracted or asserted absent; no personal workspace is read.
"""
import ipaddress
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import URL, create_engine, text
from sqlalchemy.pool import NullPool

import c3_changes as c3
import e1_goals
import e2_resources as resources
import library_api
import surface_layout as surface


class ResourcesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="e2-unit-")
        top = Path(self.tmp.name)
        self.root = top / "owner"
        self.home = top / "local-app"
        self.home.mkdir()
        (self.root / "knowledge").mkdir(parents=True)
        (self.root / "database").mkdir()
        self.path = str(self.root)
        self.live = self.path
        self.wid, self.profile = str(uuid4()), str(uuid4())
        self._manifest()
        self._current()
        self.engine = create_engine(URL.create("sqlite", database=str(self.root / "database" / "cognisphere.db")),
                                    poolclass=NullPool)
        self.galaxy = "galaxy-selected"
        self.pre_galaxy = "galaxy-prerequisite"
        self.goal_id = "exam-goal"
        self.task_id = "prerequisite-real-task"
        self.notes = {}
        self.plots = {}
        titles = {"cache": "高速缓存、局部性与分块矩阵转置", "arrays": "C 数组索引",
                  "ml": "TensorFlow 图像分类数据与训练验证", "proof": "独立来源"}
        for key, title in titles.items():
            uid = str(uuid4())
            body = "# " + title + "\n\nE2_UNIT_PRIVATE_NOTE_BODY_" + key + "。"
            src = "E2 unit independent source " + key
            raw = f"---\nnode_id: {uid}\nsource: {json.dumps(src)}\n---\n{body}".encode("utf8")
            (self.root / "knowledge" / (key + ".md")).write_bytes(raw)
            self.notes[key] = (uid, body, raw)
        with self.engine.begin() as db:
            for sql in (
                "CREATE TABLE workspaces (id TEXT PRIMARY KEY)",
                "CREATE TABLE sky (id INTEGER PRIMARY KEY, data TEXT)",
                "CREATE TABLE long_goals (id TEXT PRIMARY KEY, snapshot TEXT NOT NULL)",
                "CREATE TABLE e1_goal_records (goal_id TEXT PRIMARY KEY, record TEXT NOT NULL)",
                "CREATE TABLE cognitive_tasks (id TEXT PRIMARY KEY, snapshot TEXT NOT NULL)",
                "CREATE TABLE verification (task TEXT PRIMARY KEY,revision INTEGER,state TEXT)",
                "CREATE TABLE knowledge_links (id TEXT PRIMARY KEY, node TEXT, target TEXT, kind TEXT)",
                "CREATE TABLE c3_relation_evidence (relation_id TEXT PRIMARY KEY, record TEXT)",
                "CREATE TABLE resources (node TEXT,digest TEXT,source TEXT,body TEXT,original BLOB)",
            ):
                db.exec_driver_sql(sql)
            db.execute(text("INSERT INTO workspaces VALUES (:id)"), {"id": self.wid})
            bodies = [{"id":gid,"name":gid,"kind":"星系"} for gid in (self.galaxy,self.pre_galaxy)]
            for key, galaxy in (("systems",self.galaxy),("arrays",self.pre_galaxy),("ml",self.galaxy)):
                bodies.append(dict(id=key, name=key, kind="天体",celestial="行星",parent=galaxy))
            db.execute(text("INSERT INTO sky VALUES (1,:raw)"), {"raw":json.dumps(bodies,ensure_ascii=False)})
            for key, planet in (("cache","systems"),("arrays","arrays"),("ml","ml")):
                uid = self.notes[key][0]
                entry = dict(id="plot-"+key, knowledgeId="knowledge-"+key, sourceNoteId=uid,
                             planetId=planet, noteRefs=[uid], name=titles[key])
                surface.persist(db, entry)
                self.plots[key] = entry
            self.edge = dict(id="dependency-real",node=self.notes["cache"][0],target=self.notes["arrays"][0],kind="依赖")
            db.execute(text("INSERT INTO knowledge_links VALUES (:id,:node,:target,:kind)"), self.edge)
            proof_id, excerpt, source_raw = self.notes["proof"]
            self.proof = dict(noteId=proof_id, offset=0, length=len(excerpt),
                              sourceVersion=resources.sha256(source_raw).hexdigest(),
                              anchorDigest=c3.digest(excerpt), normalizedDigest=c3.digest(c3.normalize(excerpt)),
                              ordinal=1, withdrawn=False, method="original", originIds=[], stance="support",
                              claim="数组索引是分块矩阵转置的先决知识", conditions="该测试使用 C 数组",
                              relation=c3.edge_key(self.edge))
            self._put_proof(db)
            db.execute(text("INSERT INTO cognitive_tasks VALUES(:id,:raw)"),
                       dict(id=self.task_id,raw=json.dumps(dict(body_id="knowledge-arrays",scope="数组索引",
                            criteria=[dict(dimension="应用",standard="定位数组单元私有验收文字")]),ensure_ascii=False)))
            rule = dict(id="gap-real",kind="independent-criterion",label="应用分块矩阵转置",
                        operator="verified", knowledgeId="knowledge-cache")
            record = dict(id=self.goal_id,state="active",revision=1,scope="CSAPP 期末",
                          types=["考试"],stageRecords=[],conditions=[rule],evidence=[])
            db.execute(text("INSERT INTO e1_goal_records VALUES(:id,:raw)"),
                       dict(id=self.goal_id,raw=json.dumps(record,ensure_ascii=False)))
            db.execute(text("INSERT INTO resources VALUES(:nid,'old-digest',:source,'E2_LEGACY_PRIVATE_BODY',X'00')"),
                       dict(nid=self.notes["cache"][0],source=r"C:\private-ancestor\my-cache-reference.txt"))
        self._app()

    def _app(self):
        def active(expected=None):
            if self.live != expected:
                raise HTTPException(409, "workspace switched")
            return self.root

        def authorize(origin: str = Header(), x_session: str = Header()):
            if origin != "http://127.0.0.1:19300" or x_session != "owned-test":
                raise HTTPException(403)

        app = FastAPI()
        app.include_router(resources.router(self.home, active, lambda _root: self.engine, authorize))
        self.client = TestClient(app)
        self.headers = {"Origin":"http://127.0.0.1:19300", "X-Session":"owned-test"}

    def _put_proof(self, db):
        db.execute(text("INSERT OR REPLACE INTO c3_relation_evidence VALUES(:id,:raw)"),
                   dict(id=self.edge["id"],raw=json.dumps({"proofs":{"proof-1":self.proof}},ensure_ascii=False)))

    def _manifest(self):
        (self.root / "universe.json").write_text(json.dumps(dict(id=self.wid,profileInstanceId=self.profile)),encoding="utf8")

    def _current(self, marker=None):
        (self.home / "current.json").write_text(json.dumps(dict(path=self.live, marker=marker)),encoding="utf8")

    def _snapshot(self, *, only_business=False):
        with self.engine.connect() as db:
            rows = list(db.connection.driver_connection.iterdump())
        return [r for r in rows if not only_business or "e2_resource" not in r]

    def _post(self, route, *, target="knowledge-cache", headers=None, **body):
        return self.client.post("/api/v2/learning/resources/"+route,
                                json=dict(path=self.path, knowledgeId=target, **body),
                                headers=self.headers if headers is None else headers)

    def _good(self, response):
        self.assertEqual(response.status_code, 200, response.text)
        value = response.json()
        self.assertEqual(value["workspaceId"], self.wid)
        self.assertEqual(value["profileInstanceId"], self.profile)
        return value

    def _catalog(self):
        return self._good(self._post("recommend"))["items"][0]

    def _policy(self, denied=None):
        policy = dict(revision=1, default=dict(read="allow",send="allow"), domains={})
        if denied:
            policy["domains"][denied] = dict(read="deny",send="deny")
        library_api.save_policy(self.home,self.root,policy)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()
        self.tmp.cleanup()

    def test_recommend_local_fact_scope_and_read_only(self):
        before = self._snapshot()
        with patch.object(resources, "check_public_link") as network:
            data = self._good(self._post("recommend", goalId=self.goal_id))
            practice = self._good(self._post("recommend", target="knowledge-ml", filters={"language":"zh","fee":"free"}))
        network.assert_not_called()
        self.assertEqual(before,self._snapshot())
        self.assertTrue(data["items"] and all(item["linkCheck"] == resources._blank_check() for item in data["items"]))
        self.assertTrue(practice["items"] and all(item["language"]=="zh" and item["fee"]=="free" for item in practice["items"]))
        self.assertEqual(data["context"]["goalId"], self.goal_id)
        self.assertEqual(data["context"]["gaps"][0]["conditionId"],"gap-real")
        self.assertEqual(data["context"]["prerequisites"], [
            dict(knowledgeId="knowledge-arrays", noteId=self.notes["arrays"][0], title="C 数组索引", state="gap",
                 taskId=self.task_id, criterionIndex=0,
                 actions={"continue":True,"definition":True,"resources":True,"verify":True})])
        self.assertEqual([x["title"] for x in data["saved"]], ["my-cache-reference.txt"])
        raw = json.dumps(data,ensure_ascii=False)
        for hidden in ("E2_UNIT_PRIVATE_NOTE_BODY","E2_LEGACY_PRIVATE_BODY","private-ancestor","私有验收文字"):
            self.assertNotIn(hidden,raw)
        self.assertEqual(self._post("recommend", target="knowledge-ml", goalId=self.goal_id).status_code,422)
        self.assertEqual(self._post("recommend", target="invented").status_code,404)

    def test_genuine_qualification_and_pending_or_hidden_edges(self):
        with self.engine.begin() as db:
            db.execute(text("INSERT INTO verification VALUES(:task,1,:raw)"),
                       dict(task=self.task_id,raw=json.dumps(dict(history=[dict(index=0,passed=True,mode="独立",
                            confidence="high",sufficient=True,critical_error=False,score=3)]),ensure_ascii=False)))
        resolved = self._good(self._post("recommend"))["context"]["prerequisites"][0]
        self.assertEqual(resolved["state"],"met")
        self.assertNotIn("taskId",resolved)
        self.proof["withdrawn"] = True
        with self.engine.begin() as db:
            self._put_proof(db)
        self.assertEqual(self._good(self._post("recommend"))["context"]["prerequisites"], [])
        self.proof["withdrawn"] = False
        with self.engine.begin() as db:
            self._put_proof(db)
        self._policy(self.pre_galaxy)
        self.assertEqual(self._good(self._post("recommend"))["context"]["prerequisites"], [])
        self.assertEqual(self._post("recommend", target="knowledge-arrays").status_code,403)

    def test_archived_canonical_prerequisite_with_live_alias_is_not_actionable(self):
        # Primary layout is archived but a real ordinary reference is still
        # attached to a readable active building. No broken CTA leaks through.
        with self.engine.begin() as db:
            bodies = json.loads(db.scalar(text("SELECT data FROM sky WHERE id=1")))
            next(body for body in bodies if body["id"]=="arrays")["archived"] = True
            db.execute(text("UPDATE sky SET data=:raw WHERE id=1"), dict(raw=json.dumps(bodies,ensure_ascii=False)))
            original = self.plots["cache"]
            reference = dict(original,noteRefs=[original["sourceNoteId"],self.notes["arrays"][0]])
            surface.persist(db,reference,original,operation="reference")
        self.assertEqual(self._good(self._post("recommend"))["context"]["prerequisites"],[])
        self.assertEqual(self._post("recommend",target="knowledge-arrays").status_code,404)

    def test_verify_actual_observation_and_recheck_replaces_old_result(self):
        catalog = self._catalog()
        before = self._snapshot(only_business=True)
        with patch.object(resources,"check_public_link",side_effect=[("reachable",200,None),("invalid",404,"not-found")]) as network:
            ok = self._good(self._post("verify",resourceId=catalog["id"],expectedProfileInstanceId=self.profile))
            bad = self._good(self._post("verify",resourceId=catalog["id"],expectedProfileInstanceId=self.profile))
        self.assertEqual(network.call_args_list[0].args,(catalog["url"],))
        self.assertEqual(ok["linkCheck"]["status"],"reachable")
        self.assertEqual(bad["linkCheck"]["status"],"invalid")
        self.assertEqual(bad["linkCheck"]["httpStatus"],404)
        self.assertIsNotNone(bad["linkCheck"]["checkedAt"])
        self.assertEqual(self._catalog()["linkCheck"],bad["linkCheck"])
        self.client.close()
        self._app()
        self.assertEqual(self._catalog()["linkCheck"],bad["linkCheck"])
        self.assertEqual(before,self._snapshot(only_business=True))

    def test_cas_bookmark_private_link_and_feedback_are_not_learning(self):
        before = self._snapshot(only_business=True)
        catalog = self._catalog()
        first = self._good(self._post("save",resourceId=catalog["id"],expectedRevision=0))["resource"]
        self.assertTrue(first["saved"])
        self.assertEqual(first["revision"],1)
        self.assertEqual(self._post("save",resourceId=catalog["id"],expectedRevision=0).status_code,409)
        same = self._good(self._post("save",resourceId=catalog["id"],expectedRevision=1))["resource"]
        self.assertEqual(same["revision"],1)
        private = self._good(self._post("save",expectedRevision=0,
            privateLink=dict(title="私人资源",url="https://docs.python.org/3/?private-selector=fixture")))["resource"]
        self.assertTrue(private["saved"])
        self.assertNotIn(private["id"], [row["id"] for row in self._good(
            self._post("recommend",target="knowledge-ml"))["saved"]])
        self.assertEqual(self._post("verify",target="knowledge-ml",resourceId=private["id"]).status_code,404)
        with patch.object(resources,"_addresses") as dns:
            observed = self._good(self._post("verify",resourceId=private["id"]))
        dns.assert_not_called()
        self.assertEqual(observed["linkCheck"]["status"],"unverified")
        self.assertEqual(observed["linkCheck"]["reason"],"unsafe-url")
        result = self._good(self._post("feedback",resourceId=private["id"],expectedRevision=1,feedback="consulted"))
        self.assertEqual(result["resource"]["revision"],2)
        self.assertEqual(self._post("remove",resourceId=private["id"],expectedRevision=1).status_code,409)
        self._good(self._post("remove",resourceId=private["id"],expectedRevision=2))
        result = self._good(self._post("recommend"))
        self.assertNotIn(private["id"], [r["id"] for r in result["saved"]])
        self.assertEqual(self._post("verify",resourceId=private["id"]).status_code,404)
        self.assertEqual(self._snapshot(only_business=True),before)

    def test_no_outbound_for_forged_node_workspace_or_replaced_profile(self):
        catalog = self._catalog()
        with patch.object(resources,"check_public_link") as outer:
            self.assertEqual(self._post("verify",resourceId=catalog["id"],expectedProfileInstanceId="old").status_code,409)
            self.assertEqual(self._post("verify",target="fake",resourceId=catalog["id"]).status_code,404)
            self.assertEqual(self._post("verify",resourceId=catalog["id"],headers={"Origin":"https://untrusted.example",
                                                                  "X-Session":"owned-test"}).status_code,403)
            self._policy(self.galaxy)
            self.assertEqual(self._post("verify",resourceId=catalog["id"]).status_code,403)
            self.live = "another workspace"
            self.assertEqual(self._post("verify",resourceId=catalog["id"]).status_code,409)
        outer.assert_not_called()

    def test_late_check_receipt_cannot_survive_workspace_aba_or_revocation(self):
        catalog = self._catalog()
        before = self._snapshot()
        def switched(_url):
            self._current("same root was reopened")
            return "reachable",200,None
        with patch.object(resources,"check_public_link",side_effect=switched):
            self.assertEqual(self._post("verify",resourceId=catalog["id"]).status_code,409)
        self.assertEqual(self._snapshot(),before)
        def revoked(_url):
            self._policy(self.galaxy)
            return "reachable",200,None
        with patch.object(resources,"check_public_link",side_effect=revoked):
            self.assertEqual(self._post("verify",resourceId=catalog["id"]).status_code,403)
        self.assertEqual(self._snapshot(),before)


class PublicTransportTests(unittest.TestCase):
    def test_refuses_non_public_and_ambiguous_dns_without_socket_or_proxy(self):
        for url in ("https://localhost/path","http://127.0.0.1/","https://[::1]/","https://192.168.1.8/",
                    "https://metadata.internal/","http://[::ffff:1.1.1.1]/",
                    "http://[64:ff9b::7f00:1]/","https://docs.python.org:8080/",
                    "https://reader:fixture@docs.python.org/","https://docs.python.org/3/?selector=fixture"):
            with patch.object(resources,"_head") as blocked:
                result = resources.check_public_link(url)
            self.assertEqual(result[:2],("unverified",None))
            blocked.assert_not_called()
        dns_rows = [(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,"",("1.1.1.1",443)),
                    (socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,"",("10.0.0.11",443))]
        with patch.object(resources.socket,"getaddrinfo",return_value=dns_rows) as dns, patch.object(resources,"_head") as head:
            self.assertEqual(resources.check_public_link("https://docs.python.org/resource"),
                             ("unverified",None,"unsafe-destination"))
        self.assertEqual(dns.call_args.args[0],"docs.python.org.")
        head.assert_not_called()

    def test_public_candidate_uses_numeric_pin_and_does_not_follow_redirect(self):
        public = ipaddress.ip_address("1.1.1.1")
        with patch.object(resources,"_addresses",return_value=[public]) as dns, patch.object(resources,"_head",return_value=302) as head:
            self.assertEqual(resources.check_public_link("https://docs.python.org/3/library#fragment"),
                             ("unverified",302,"redirect"))
        self.assertEqual(dns.call_args.args,("docs.python.org",443))
        self.assertEqual(head.call_count,1)
        self.assertEqual(head.call_args.args[:5],("docs.python.org",443,True,"/3/library",public))

    def test_head_wire_no_note_query_or_credentials_and_tls_hostname(self):
        fake = Mock()
        fake.getpeername.return_value = ("1.1.1.1",443)
        fake.recv.side_effect = [bytes([b]) for b in b"HTTP/1.1 204 No Content\r\n"]
        tls = Mock()
        tls.wrap_socket.return_value = fake
        with patch.object(resources.socket,"socket",return_value=fake), patch.object(resources.ssl,"create_default_context",return_value=tls):
            status = resources._head("docs.python.org",443,True,"/3/library",ipaddress.ip_address("1.1.1.1"),
                                     resources.monotonic()+1)
        self.assertEqual(status,204)
        fake.connect.assert_called_once_with(("1.1.1.1",443))
        tls.wrap_socket.assert_called_once_with(fake,server_hostname="docs.python.org")
        wire = fake.sendall.call_args.args[0]
        self.assertTrue(wire.startswith(b"HEAD /3/library HTTP/1.1\r\nHost: docs.python.org\r\n"))
        self.assertTrue(wire.endswith(b"\r\n\r\n"))
        for value in (b"Authorization",b"Cookie",b"Referer",b"?",b"E2_"):
            self.assertNotIn(value,wire)
        fake.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
