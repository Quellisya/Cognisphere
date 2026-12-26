from contextlib import contextmanager
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from pydantic import ValidationError


EXPANSION_ARGS = {
    "goal": "CSAPP",
    "version": 0,
    "expansion": {
        "nodes": [
            {"title": "CSAPP", "source": "模型推断", "reason": "课程范围", "uncertainty": "待核验"},
            {"title": "缓存", "source": "模型推断", "reason": "存储层级", "uncertainty": "待核验"},
        ],
        "edges": [{"sourceTitle": "CSAPP", "targetTitle": "缓存", "kind": "包含",
                   "source": "模型推断", "reason": "章节", "uncertainty": "待核验"}],
    },
}


def draft_args(galaxy):
    return dict(mode="domain", galaxyId=galaxy.id, galaxyName=galaxy.name, planetName="CNN",
                definition="卷积神经网络", scope="卷积与池化", route="从卷积到池化",
                knowledge=[{"id": "conv", "name": "卷积"}, {"id": "pool", "name": "池化", "dependsOn": ["conv"]}],
                relations=[{"id": "edge", "source": "conv", "target": "pool", "kind": "依赖"}])


@contextmanager
def DomainFixture(*, learning=False):
    import c3_changes
    import c4_domain
    import c5_analysis
    import cli_domain
    import guide_api
    import guide_scopes
    import knowledge_map
    import library_api
    import notes

    init_static = StaticFiles.__init__

    def skip_frontend_build(self, *args, **kwargs):
        init_static(self, *args, **dict(kwargs, check_dir=False))

    with patch.object(StaticFiles, "__init__", skip_frontend_build):
        import server

    with TemporaryDirectory(prefix="cli-domain-test-", dir=Path(__file__).parent) as directory:
        base = Path(directory)
        home = base / "state"
        root = base / "workspace"
        with patch.multiple(server, home=home, current=home / "current.json"):
            server.initialize(server.Workspace(name="Isolated fixture", path=str(root)))
            headers = {"Origin": f"http://127.0.0.1:{server.port}", "X-Session": server.token}
            client = TestClient(server.app, headers=headers, base_url="http://127.0.0.1")
            galaxy = server.Body(name="Computer Science", kind="星系", parent="", x=21, y=35, color="#88ccff")
            planet = server.Body(name="Systems", kind="天体", parent=galaxy.id, x=21, y=35,
                                 color="#88ccff", celestial="行星")
            sky_path = {"path": str(root)}
            response = client.put("/api/bodies", params=sky_path,
                                  json=[body.model_dump(exclude_none=True) for body in (galaxy, planet)])
            assert response.is_success, response.text

            evidence = None
            if learning:
                response = client.post("/api/v1/capture", params=sky_path,
                                       headers={"Idempotency-Key": str(uuid4())},
                                       json={"body": "# Cache hierarchy\n\nPrivate fixture body.", "source": "private-source.md"})
                assert response.is_success, response.text
                note = response.json()
                placement = dict(sky_path, planetId=planet.id, noteId=note["id"])
                response = client.post("/api/v2/surface/place-preview", json=placement)
                assert response.is_success, response.text
                response = client.post("/api/v2/surface/place", json=dict(placement, previewToken=response.json()["previewToken"]))
                assert response.is_success, response.text
                evidence = dict(noteId=note["id"], plotId=response.json()["plots"][0]["id"])

            changes = c3_changes.Service(home, server.active_workspace, server.database, server.Body,
                                         server.persist_sky, server.structure, server.record)
            domains = c4_domain.Service(changes)
            maps = knowledge_map.Service(c5_analysis.Service(domains, lambda *_: None))
            aux = FastAPI()
            aux.include_router(changes.routes(lambda: None))
            aux.include_router(domains.routes(lambda: None))
            approval_client = TestClient(aux)
            profile_id = guide_api.profile_id(root)
            workspace_id = json.loads((root / "universe.json").read_text("utf8"))["id"]

            @contextmanager
            def context(task):
                with notes.lock, library_api.LOCK, guide_api.LOCK, guide_scopes.LOCK, c3_changes.LOCK:
                    live_root = server.active_workspace(str(root))
                    with server.database(live_root).begin() as db:
                        yield live_root, db

            scope_request = guide_scopes.ScopeRequest(path=str(root), label="Fixture", galaxyIds=[galaxy.id], maxCalls=20)
            with context(None) as (_, db):
                scope = guide_scopes.create(scope_request, profile_id, guide_api.load_profile(home, profile_id),
                                            library_api.context(home, root, db))

            def set_domain_grant(allowed):
                response = approval_client.post("/api/v2/changes/scope-grant", json={
                    "path": str(root), "scopeId": scope["id"], "actions": ["domain"], "allowed": allowed,
                })
                assert response.is_success, response.text

            set_domain_grant(True)

            def task(**overrides):
                fields = dict(taskId="cli-fixture-task", requestId="r1", grantId="grant1", parentScopeId=scope["id"],
                              parentScopeRevision=1, workspaceId=workspace_id, instance=changes.identity(root),
                              scopeId=scope["id"], skillId="builtin:analysis", skillVersion=1,
                              model="fixture-model", intent="拓展CSAPP", grantRevision=17, shareTitles=False)
                return SimpleNamespace(**(fields | overrides))

            tools = cli_domain.DomainTools(context, domains, maps)
            domains.c5_guard = tools.guard_with(maps.analysis.check_handoff)
            try:
                yield SimpleNamespace(tools=tools, task=task, context=context,
                                      galaxy=galaxy, planet=planet, root=root, client=client, scope=scope,
                                      domains=domains, approval_client=approval_client, set_domain_grant=set_domain_grant,
                                      evidence=evidence)
            finally:
                with context(None) as (_, db):
                    guide_scopes.cancel(scope["id"], profile_id, guide_api.load_profile(home, profile_id),
                                        library_api.context(home, root, db))


def call(fixture, task, name, args):
    from cli_domain import SCHEMAS
    return fixture.tools(task, name, SCHEMAS[name].model_validate(args))


class CliDomainTest(TestCase):
    def test_scope_revision_is_distinct_and_repeated_draft_is_identical(self):
        with DomainFixture() as f:
            t = f.task(skillId="builtin:domain")
            first, _ = call(f, t, "universe.draft.create", draft_args(f.galaxy))
            second, _ = call(f, t, "universe.draft.create", draft_args(f.galaxy))
            self.assertEqual(first, second)
            for changed in [dict(parentScopeRevision=17), dict(parentScopeId="wrong"), dict(grantRevision=18),
                            dict(grantId="other"), dict(requestId="other")]:
                with self.assertRaises(HTTPException):
                    call(f, f.task(skillId="builtin:domain", **changed), "proposal.preview",
                         dict(proposalId=first["proposalId"], version=1))
            f.set_domain_grant(False)
            f.set_domain_grant(True)
            with self.assertRaises(HTTPException):
                f.tools.activate(t, first["proposalId"], 1, lambda: True)

    def test_expansion_returns_real_versioned_candidate_graph_and_minimal_result(self):
        with DomainFixture() as fixture:
            task = fixture.task()
            result, receipt = call(fixture, task, "knowledge.expand", EXPANSION_ARGS)
            graph = receipt["graph"]
            self.assertEqual(result["graphId"], graph["id"])
            self.assertEqual(result["version"], 1)
            self.assertEqual(graph["galaxyIds"], [fixture.galaxy.id])
            self.assertEqual({node["title"] for node in graph["nodes"]}, {"CSAPP", "缓存"})
            self.assertEqual(graph["edges"][0]["kind"], "包含")
            self.assertEqual(graph["history"][0]["taskId"], task.taskId)
            self.assertNotIn("模型推断", json.dumps(result, ensure_ascii=False))
            self.assertNotIn("缓存", json.dumps(result, ensure_ascii=False))
            with self.assertRaises(HTTPException):
                call(fixture, task, "knowledge.expand", EXPANSION_ARGS)

    def test_domain_draft_registers_a_native_preview_and_rechecks_live_grant(self):
        with DomainFixture() as fixture:
            task = fixture.task(skillId="builtin:domain", intent="帮我创建CNN星球")
            result, receipt = call(fixture, task, "universe.draft.create", draft_args(fixture.galaxy))
            self.assertEqual(receipt["proposal"]["draft"]["route"], "从卷积到池化")
            self.assertEqual(receipt["proposal"]["remainingCandidates"], ["edge"])
            args = {"proposalId": result["proposalId"], "version": result["version"]}
            self.assertEqual(call(fixture, task, "proposal.preview", args)[0], result)
            session = fixture.client.get("/api/session").json()
            self.assertEqual({body["name"] for body in session["bodies"]}, {"Computer Science", "Systems"})
            self.assertEqual(list((fixture.root / "knowledge").rglob("*.md")), [])
            self.assertNotIn("CNN", json.dumps(result, ensure_ascii=False))
            with self.assertRaises(HTTPException):
                call(fixture, fixture.task(taskId="another-task", skillId="builtin:domain"), "proposal.preview", args)
            fixture.set_domain_grant(False)
            with self.assertRaises(HTTPException):
                call(fixture, task, "proposal.preview", args)

    def test_only_complete_draft_with_scoped_galaxy_and_local_candidate_endpoints_is_accepted(self):
        with DomainFixture() as fixture:
            task = fixture.task(skillId="builtin:domain")
            args = draft_args(fixture.galaxy)
            for override in (
                {"mode": "planet"}, {"definition": " "}, {"scope": ""}, {"route": ""},
                {"knowledge": []}, {"relations": []},
                {"knowledge": [dict(args["knowledge"][0], noteId="external-note"), args["knowledge"][1]]},
                {"relations": [dict(args["relations"][0], target="external-note")]},
                {"relations": [dict(args["relations"][0], evidence=dict(noteId="external-note", sourceVersion="a" * 64,
                    offset=0, length=1, claim="private claim", conditions="private conditions"))]},
            ):
                with self.subTest(override=override), self.assertRaises(ValidationError):
                    call(fixture, task, "universe.draft.create", args | override)
            other = {"id": str(uuid4()), "name": "Other galaxy", "kind": "星系", "parent": "",
                     "x": 21, "y": 35, "color": "#88ccff"}
            response = fixture.client.put("/api/bodies", params={"path": str(fixture.root)}, json=[
                fixture.galaxy.model_dump(exclude_none=True), fixture.planet.model_dump(exclude_none=True), other,
            ])
            self.assertTrue(response.is_success, response.text)
            with self.assertRaises(HTTPException) as caught:
                call(fixture, task, "universe.draft.create", args | {"galaxyId": None, "galaxyName": other["name"]})
            self.assertEqual(caught.exception.status_code, 403)

    def test_native_draft_can_be_explicitly_confirmed_and_replayed_by_the_user(self):
        with DomainFixture() as fixture:
            task = fixture.task(skillId="builtin:domain")
            result, _ = call(fixture, task, "universe.draft.create", draft_args(fixture.galaxy))
            endpoint = f"/api/v2/domain/{result['proposalId']}/confirm"
            request = dict(path=str(fixture.root), version=result["version"], requestKey=str(uuid4()))
            self.assertNotIn(result["proposalId"], fixture.domains.local(fixture.root))
            fixture.tools.activate(task, result["proposalId"], result["version"], lambda: True)
            first = fixture.approval_client.post(endpoint, json=request)
            self.assertTrue(first.is_success, first.text)
            self.assertEqual(first.json(), fixture.approval_client.post(endpoint, json=request).json())
            self.assertEqual(first.json()["remainingCandidates"], ["edge"])
            self.assertEqual(len(first.json()["createdKnowledge"]), 2)
            planet_id = first.json()["focusId"]
            view = fixture.client.get("/api/v2/surface", params={"path": str(fixture.root), "planetId": planet_id})
            self.assertTrue(view.is_success, view.text)
            self.assertEqual({plot["status"] for plot in view.json()["plots"]}, {"pending"})

    def test_graph_handoff_uses_only_selected_nodes_and_requires_matching_graph_version(self):
        with DomainFixture() as fixture:
            task = fixture.task()
            result, initial = call(fixture, task, "knowledge.expand", EXPANSION_ARGS)
            node = next(node for node in initial["graph"]["nodes"] if node["title"] == "缓存")
            args = dict(graphId=result["graphId"], version=result["version"], selected=[node["id"]], planetId=fixture.planet.id)
            result, receipt = call(fixture, task, "proposal.preview", args)
            self.assertFalse(result["blocked"])
            self.assertEqual(receipt["selectedNodes"], [node["id"]])
            self.assertEqual([item["name"] for item in receipt["proposal"]["draft"]["knowledge"]], ["缓存"])
            self.assertEqual(list((fixture.root / "knowledge").rglob("*.md")), [])
            with self.assertRaises(HTTPException):
                call(fixture, task, "proposal.preview", dict(args, version=2))

    def test_stale_graph_blocks_confirmation(self):
        with DomainFixture() as f:
            t = f.task()
            graph, receipt = call(f, t, "knowledge.expand", EXPANSION_ARGS)
            focus = receipt["graph"]["nodes"][0]["id"]
            ref, _ = call(f, t, "proposal.preview", dict(graphId=graph["graphId"], version=1,
                                                         selected=[focus], planetId=f.planet.id))
            f.tools.activate(t, ref["proposalId"], 1, lambda: True)
            update = json.loads(json.dumps(EXPANSION_ARGS))
            update.update(version=1, focus=[focus], graphId=graph["graphId"])
            update["expansion"]["nodes"][1]["title"] = "RAM"
            update["expansion"]["edges"][0]["targetTitle"] = "RAM"
            call(f, t, "knowledge.expand", update)
            response = f.approval_client.post(f"/api/v2/domain/{ref['proposalId']}/confirm",
                       json=dict(path=str(f.root), version=1, requestKey=str(uuid4())))
            self.assertEqual(response.status_code, 409)

    def test_shared_graph_publication_cas_and_cross_task_reload(self):
        import cli_domain
        with DomainFixture() as f:
            first = f.task()
            competitor = f.task(taskId="competitor", requestId="r2")
            ref, receipt = call(f, first, "knowledge.expand", EXPANSION_ARGS)
            alternate = json.loads(json.dumps(EXPANSION_ARGS))
            alternate["expansion"]["nodes"][1]["title"] = "Disk"
            alternate["expansion"]["edges"][0]["targetTitle"] = "Disk"
            call(f, competitor, "knowledge.expand", alternate)
            with f.context(first) as (root, db):
                self.assertFalse(f.tools.maps.read(root, db, first.scopeId)[0])
            with self.assertRaises(HTTPException):
                f.tools.publish_graph(first, ref["graphId"], 1, lambda: False)
            saved = f.tools.publish_graph(first, ref["graphId"], 1, lambda: True)
            self.assertEqual(saved, receipt["graph"])
            self.assertEqual(f.tools.publish_graph(first, ref["graphId"], 1, lambda: True), saved)
            with self.assertRaises(HTTPException):
                f.tools.publish_graph(competitor, ref["graphId"], 1, lambda: True)
            third = f.task(taskId="third", requestId="r3")
            update = json.loads(json.dumps(EXPANSION_ARGS))
            update.update(version=1, focus=[saved["nodes"][0]["id"]], graphId=ref["graphId"])
            update["expansion"]["nodes"][1]["title"] = "RAM"
            update["expansion"]["edges"][0]["targetTitle"] = "RAM"
            # A fresh DomainTools has no in-memory candidate; it reloads the real shared map.
            fresh = cli_domain.DomainTools(f.context, f.domains, f.tools.maps)
            result, _ = fresh(third, "knowledge.expand", cli_domain.Expand.model_validate(update))
            final = fresh.publish_graph(third, ref["graphId"], result["version"], lambda: True)
            self.assertEqual(final["version"], 2)
            self.assertEqual(len(final["nodes"]), 3)
            self.assertTrue({n["id"] for n in saved["nodes"]} <= {n["id"] for n in final["nodes"]})

    def test_shared_graph_list_hidden_scope_and_title_pagination(self):
        import guide_api, guide_scopes, library_api
        with DomainFixture() as f:
            t=f.task()
            reference,_=call(f,t,"knowledge.expand",EXPANSION_ARGS)
            graph=f.tools.publish_graph(t,reference["graphId"],1,lambda:True)
            result,receipt=call(f,t,"knowledge.graph.list",dict(graphId=graph["id"],nodeLimit=1))
            row=result["results"][0]
            self.assertEqual(row["nextNodeOffset"],1);self.assertEqual(receipt["writesPerformed"],0)
            self.assertNotIn("goal",row);self.assertNotIn("title",row["nodes"][0])
            other=f.task(shareTitles=True)
            page,_=call(f,other,"knowledge.graph.list",dict(graphId=graph["id"],nodeOffset=1,nodeLimit=1))
            self.assertIn("goal",page["results"][0]);self.assertIn("title",page["results"][0]["nodes"][0])
            self.assertIsNone(page["results"][0]["nextNodeOffset"])
            identity=guide_api.profile_id(f.root);profile=guide_api.load_profile(f.domains.home,identity)
            with f.context(t) as (root,db):
                scope=guide_scopes.create(guide_scopes.ScopeRequest(path=str(root),label="Other scope",galaxyIds=[],maxCalls=2),identity,profile,library_api.context(f.domains.home,root,db))
            outsider=f.task(scopeId=scope["id"],parentScopeId=scope["id"],parentScopeRevision=0)
            hidden,_=call(f,outsider,"knowledge.graph.list",{})
            self.assertEqual(hidden["results"],[])
            with self.assertRaises(HTTPException):call(f,outsider,"knowledge.graph.list",dict(graphId=graph["id"]))

    def test_shared_note_requires_every_galaxy_even_for_evidence(self):
        with DomainFixture(learning=True) as f:
            path = dict(path=str(f.root))
            galaxy = f.galaxy.model_copy(update=dict(id=str(uuid4()), name="Outside", x=76))
            planet = f.planet.model_copy(update=dict(id=str(uuid4()), name="Other", parent=galaxy.id))
            response = f.client.put("/api/bodies", params=path, json=[
                b.model_dump(exclude_none=True) for b in (f.galaxy, f.planet, galaxy, planet)])
            self.assertTrue(response.is_success, response.text)
            note = f.client.post("/api/v1/capture", params=path, headers={"Idempotency-Key": str(uuid4())},
                                 json={"body": "# Other", "source": "test.md"}).json()
            placement = dict(path, planetId=planet.id, noteId=note["id"])
            token = f.client.post("/api/v2/surface/place-preview", json=placement).json()["previewToken"]
            placed = f.client.post("/api/v2/surface/place", json=dict(placement, previewToken=token)).json()
            ref = dict(path, planetId=planet.id, plotId=placed["plots"][0]["id"],
                       noteId=f.evidence["noteId"], action="attach")
            token = f.client.post("/api/v2/surface/reference-preview", json=ref).json()["previewToken"]
            attached = f.client.post("/api/v2/surface/reference", json=dict(ref, previewToken=token))
            self.assertTrue(attached.is_success, attached.text)
            self.assertEqual(call(f, f.task(shareTitles=True), "knowledge.query", {})[0]["total"], 0)
            with self.assertRaises(HTTPException):
                call(f, f.task(), "learning.evidence.verify", {"plotId": f.evidence["plotId"]})

    def test_scoped_reads_hide_private_content_and_use_stable_positions(self):
        with DomainFixture(learning=True) as fixture:
            task = fixture.task()
            universe, _ = call(fixture, task, "universe.list", {"limit": 1})
            self.assertEqual(universe["total"], 2)
            self.assertEqual(universe["nextOffset"], 1)
            rest, _ = call(fixture, task, "universe.list", {"limit": 1, "offset": 1})
            self.assertEqual({universe["results"][0]["id"], rest["results"][0]["id"]},
                             {fixture.galaxy.id, fixture.planet.id})
            knowledge, _ = call(fixture, task, "knowledge.query", {})
            self.assertEqual([item["noteId"] for item in knowledge["results"]], [fixture.evidence["noteId"]])
            self.assertNotIn("Cache hierarchy", json.dumps(knowledge))
            sharing_task = fixture.task(shareTitles=True)
            matches, _ = call(fixture, sharing_task, "knowledge.query", {"query": "cache"})
            self.assertEqual([item["title"] for item in matches["results"]], ["Cache hierarchy"])
            matches, _ = call(fixture, sharing_task, "knowledge.query", {"query": "private fixture body"})
            self.assertEqual(matches["total"], 0)
            evidence, detail = call(fixture, task, "learning.evidence.verify", {"plotId": fixture.evidence["plotId"]})
            self.assertEqual(evidence["state"], "pending")
            self.assertEqual(evidence["qualifiedTaskCount"], 0)
            self.assertEqual(detail["target"]["plotId"], fixture.evidence["plotId"])
            self.assertNotIn("Cache hierarchy", json.dumps(evidence))
            with self.assertRaises(HTTPException):
                call(fixture, fixture.task(instance="stale"), "universe.list", {})
