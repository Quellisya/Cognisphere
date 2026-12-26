"""Scoped CLI tool adapter for the existing knowledge services."""

from copy import deepcopy
import json
from time import monotonic, time
from typing import Annotated, Literal

from pydantic import Field, model_validator

import c3_changes as c3
import c4_domain as c4
import c5_analysis as c5
import g3_learning_overview
import guide_api
import guide_scopes
import guide_skills
import knowledge_map
import library_api
import surface_layout


class Expand(c3.Strict):
    goal: knowledge_map.Text
    graphId: c3.KEY | None = None
    version: int = Field(ge=0)
    focus: list[c3.KEY] = Field(default_factory=list, max_length=10)
    expansion: knowledge_map.Expansion


Definition = Annotated[str, Field(min_length=1, max_length=8000)]


class DraftKnowledge(c3.Strict):
    id: c3.KEY
    name: str = Field(min_length=1, max_length=120)
    definition: str | None = Field(default=None, max_length=3000)
    dependsOn: list[c3.KEY] = Field(default_factory=list, max_length=20)


class DraftRelation(c3.Strict):
    id: c3.KEY
    source: c3.KEY
    target: c3.KEY
    kind: Literal["依赖", "应用", "对比"]


class CreateDraft(c4.DomainDraft):
    mode: Literal["domain"] = "domain"
    definition: Definition
    scope: Definition
    route: Definition
    knowledge: list[DraftKnowledge] = Field(min_length=1, max_length=100)
    relations: list[DraftRelation] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_endpoints(self):
        candidates = {item.id for item in self.knowledge}
        if any(edge.source not in candidates or edge.target not in candidates or edge.source == edge.target
               for edge in self.relations):
            raise ValueError("Relations require two distinct draft knowledge IDs")
        return self


class Preview(c3.Strict):
    proposalId: c3.KEY | None = None
    graphId: c3.KEY | None = None
    version: int = Field(ge=1)
    selected: list[c3.KEY] | None = Field(default=None, min_length=1, max_length=100)
    planetId: c3.KEY | None = None

    @model_validator(mode="after")
    def validate_selection(self):
        graph_fields = (self.graphId, self.selected, self.planetId)
        if self.proposalId and all(value is None for value in graph_fields):
            return self
        if self.proposalId is None and all(value is not None for value in graph_fields):
            return self
        raise ValueError("Specify a proposal or a graph with selected nodes and a destination planet")


class Page(c3.Strict):
    limit: int = Field(default=20, ge=1, le=50)
    offset: int = Field(default=0, ge=0)


class Query(Page):
    query: str = Field(default="", max_length=160)


class GraphList(c3.Strict):
    """Read existing shared graphs in the exact current root scope; IDs for focus."""
    graphId: c3.KEY | None = None
    goal: knowledge_map.Text | None = None
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=12, ge=1, le=12)
    nodeOffset: int = Field(default=0, ge=0)
    nodeLimit: int = Field(default=20, ge=1, le=50)


class LearningEvidence(c3.Strict):
    plotId: c3.KEY


SCHEMAS = {
    "universe.list": Page,
    "knowledge.query": Query,
    "knowledge.expand": Expand,
    "knowledge.graph.list": GraphList,
    "universe.draft.create": CreateDraft,
    "proposal.preview": Preview,
    "learning.evidence.verify": LearningEvidence,
}


class DomainTools:
    """Run under the host context's live workspace and domain service locks."""

    def __init__(self, context, domains, maps):
        self.context = context
        self.domains = domains
        self.maps = maps
        self.graphs = {}
        self.graph_bases = {}
        self.pending = {}
        self.approvals = {}

    def graph_entry(self, binding, graph_id):
        return self.graphs.get((binding, graph_id))

    def publish_graph(self, task, graph_id, version, authorize):
        """Host-only adoption of a completed CLI candidate into the shared graph.

        Never called by MCP. Outstanding/cancelled task results remain private.
        Existing application map CAS and live workspace locks fence concurrent merges.
        """
        with self.context(task) as (root, db), c5.LOCK:
            ctx, scope, _ = self.live_scope(root, db, task)
            self.maps.guard_scope(ctx, scope["galaxyIds"])
            knowledge_map.require(authorize() is True)
            knowledge_map.require(all(library_api.policy_for(ctx["policy"], scope["galaxyIds"]).values()))
            self.expire_graphs()
            binding = self.binding(task)
            entry = self.graph_entry(binding, graph_id)
            knowledge_map.require(entry and entry[2]["version"] == version)
            graph = entry[2]
            graphs, gids, _, _ = self.maps.read(root, db, task.scopeId)
            knowledge_map.require(graph["galaxyIds"] == gids)
            prior = graphs.get(graph_id, {})
            if prior == graph:
                return deepcopy(graph)
            base = self.graph_bases[(binding, graph_id)]
            knowledge_map.require(prior.get("version", 0) == base, "shared graph changed")
            knowledge_map.require(authorize() is True)
            knowledge_map.Graph.model_validate(graph)
            graphs[graph_id] = deepcopy(graph)
            c3.write_json(self.maps.file(root), graphs)
            return deepcopy(graph)

    @staticmethod
    def fingerprint(plan):
        return c3.digest({key: plan.get(key) for key in (
            "proposalId", "version", "scopeId", "grantRevision", "skill", "draft",
            "selected", "cliTask", "cliGraph", "expiresAt")})

    def guard_with(self, previous):
        """Host installs this on C4 once, preserving the existing analysis guard."""
        def check(root, db, plan):
            guard = plan["c5Guard"]
            if "cliProposal" not in guard:
                return previous(root, db, plan)
            uid = guard["cliProposal"]
            knowledge_map.require(uid in self.approvals)
            task, stamp, authorize = self.approvals[uid]
            self.live_scope(root, db, task)
            knowledge_map.require(stamp == self.fingerprint(plan) and self.binding(task) == tuple(plan["cliTask"]))
            knowledge_map.require(authorize and authorize() is True and uid == plan["proposalId"]
                                  and plan["origin"] == "native" and plan["scopeId"] == guard["scopeId"]
                                  and plan["version"] == guard["version"] and time() < guard["expiresAt"]
                                  and c3.digest(plan["draft"]) == guard["digest"]
                                  and plan["selected"] == guard["selected"], "CLI approval expired")
            self.check_graph(root, db, plan)
        return check

    def check_graph(self, root, db, plan):
        if "cliGraph" not in plan:
            return
        self.expire_graphs()
        graph_id, version, selection = plan["cliGraph"]
        entry = self.graph_entry(tuple(plan["cliTask"]), graph_id)
        knowledge_map.require(c3.digest(sorted(item["id"] for item in plan["draft"]["knowledge"])) == selection)
        knowledge_map.require(entry and entry[0] == tuple(plan["cliTask"]) and entry[2]["version"] == version)
        shared, _, _, _ = self.maps.read(root, db, plan["scopeId"])
        current = shared.get(graph_id, {})
        base = self.graph_bases[(tuple(plan["cliTask"]), graph_id)]
        knowledge_map.require(current == entry[2] or current.get("version", 0) == base, "shared graph changed")
        ctx = self.domains.c3.state(root, db)[0]
        self.maps.new_only(db, ctx, [item["name"] for item in plan["draft"]["knowledge"]])

    def activate(self, task, uid, version, authorize):
        """Host only. Bind a completed receipt to the existing confirmation flow."""
        with self.context(task) as (root, db), c5.LOCK:
            knowledge_map.require(authorize() is True and task.instance == self.domains.ident(root))
            self.live_scope(root, db, task)
            args = Preview(proposalId=uid, version=version)
            self.read_proposal(root, db, self.domains.c3.state(root, db)[0], task, args)
            plan = deepcopy(self.pending[uid])
            plan["c5Guard"] = dict(cliProposal=uid, scopeId=task.scopeId, version=version,
                                   expiresAt=plan["expiresAt"], digest=c3.digest(plan["draft"]),
                                   selected=list(plan["selected"]))
            knowledge_map.require(uid not in self.approvals and len(self.domains.local(root)) < 100)
            self.approvals[uid] = (task, self.fingerprint(plan), authorize)
            try:
                return self.domains.register_native(root, db, plan)
            except Exception:
                self.approvals.pop(uid, None)
                raise

    def check_committed(self, task, receipt):
        """Only the host passes the official C4 confirmation response here."""
        with self.context(task) as (root, db), c5.LOCK:
            knowledge_map.require(self.domains.ident(root) == task.instance)
            saved = self.domains.saved(root, db, receipt["proposalId"])
            knowledge_map.require(saved["status"] == "committed" and saved["version"] == receipt["version"]
                                  and tuple(saved["cliTask"]) == self.binding(task)
                                  and receipt["revision"] == {"提交": receipt["changeId"]})

    def preflight(self, task):
        with self.context(task) as (root, db), c5.LOCK:
            ctx, scope, _ = self.live_scope(root, db, task)
            self.maps.guard_scope(ctx, scope["galaxyIds"])
            guide_skills.selected(db, task.skillId, task.skillVersion)
            if not all(library_api.policy_for(ctx["policy"], scope["galaxyIds"]).values()):
                c3.fail(403, "cli-policy", "Scope no longer permits sharing")

    def revalidate(self, task, public):
        with self.context(task) as (root, db), c5.LOCK:
            ctx, scope, _ = self.live_scope(root, db, task)
            self.maps.guard_scope(ctx, scope["galaxyIds"])
            if "proposalId" in public:
                self.read_proposal(root, db, ctx, task,
                                   Preview(proposalId=public["proposalId"], version=public["version"]))
            if "graphId" in public:
                self.expire_graphs()
                entry = self.graph_entry(self.binding(task), public["graphId"])
                knowledge_map.require(entry and entry[0] == self.binding(task)
                                      and entry[2]["version"] == public["version"])

    def live_scope(self, root, db, task):
        instance = self.domains.ident(root)
        workspace = json.loads((root / "universe.json").read_text("utf8"))["id"]
        if task.instance != instance or task.workspaceId != workspace:
            c3.fail(403, "task-instance", "任务与当前工作区实例不匹配")
        identity = guide_api.profile_id(root)
        profile = guide_api.load_profile(self.domains.home, identity)
        ctx = library_api.context(self.domains.home, root, db)
        scope, chain = guide_scopes.get_scope(task.scopeId, identity, profile, ctx)
        parent = chain[-1]
        if (parent["id"] != task.parentScopeId or
                parent.get("changeRevision", 0) != task.parentScopeRevision):
            c3.fail(403, "parent-scope", "Parent scope or revision changed")
        return ctx, scope, chain

    def __call__(self, task, name, args):
        if name not in SCHEMAS or not isinstance(args, SCHEMAS[name]):
            c3.fail(422, "tool-schema", "需要已验证的任务工具参数")
        with self.context(task) as (root, db), c5.LOCK:
            ctx, scope, chain = self.live_scope(root, db, task)
            skill = guide_skills.selected(db, task.skillId, task.skillVersion)
            galaxies = set(scope["galaxyIds"])
            self.maps.guard_scope(ctx, galaxies)
            if not all(library_api.policy_for(ctx["policy"], galaxies).values()):
                c3.fail(403, "cli-policy", "任务范围的读取或外发权限不足")
            if name == "knowledge.graph.list":
                return self.list_graphs(root, db, task, args)
            if name == "knowledge.expand":
                return self.expand(task, args, scope, skill, root, db)
            if name == "universe.draft.create":
                draft = c4.DomainDraft.model_validate(args.model_dump())
                return self.register_draft(root, db, ctx, task, draft, skill)
            if name == "proposal.preview":
                if args.proposalId is None:
                    return self.handoff(root, db, ctx, task, args)
                return self.read_proposal(root, db, ctx, task, args)
            share_titles = getattr(task, "shareTitles", False) is True
            if name == "universe.list":
                return self.universe(args, ctx, galaxies, share_titles)
            eligible = {uid for uid in guide_scopes.eligible_chain(chain, ctx)
                        if set(library_api.info(ctx, uid)["galaxyIds"]) <= galaxies}
            if name == "knowledge.query":
                return self.query(args, ctx, eligible, share_titles)
            return self.learning_evidence(root, db, args, ctx, galaxies, eligible, share_titles)

    @staticmethod
    def binding(task):
        return (task.workspaceId, task.instance, task.taskId, task.requestId,
                task.grantId, task.grantRevision, task.scopeId, task.parentScopeId,
                task.parentScopeRevision, task.skillId, task.skillVersion, task.model)

    def expire_graphs(self):
        now = monotonic()
        for graph_id, (_, expires, _) in tuple(self.graphs.items()):
            if expires <= now:
                del self.graphs[graph_id]
                self.graph_bases.pop(graph_id, None)
        return now

    def expand(self, task, args, scope, skill, root, db):
        if scope["parentId"] or "analyze_candidates" not in skill["capabilities"]:
            c3.fail(403, "skill-capability", "拓展需要父任务及分析候选能力")
        now = self.expire_graphs()
        galaxies = sorted(scope["galaxyIds"])
        graph_id = c4.uid(task.instance, "map", galaxies, knowledge_map.normalized(args.goal))
        knowledge_map.require(args.graphId is None or args.graphId == graph_id, "拓展图不属于当前任务")
        previous = self.graph_entry(self.binding(task), graph_id)
        if not previous and len(self.graphs) >= 100:
            c3.fail(409, "candidate-limit", "候选图已达上限")
        shared, gids, _, _ = self.maps.read(root, db, task.scopeId)
        knowledge_map.require(gids == galaxies)
        base = shared.get(graph_id)
        if not previous:
            self.graph_bases[(self.binding(task), graph_id)] = base["version"] if base else 0
        graph = deepcopy(previous[2] if previous else base) if previous or base else dict(
            id=graph_id, goal=args.goal, galaxyIds=galaxies, version=0, nodes=[], edges=[], history=[],
        )
        knowledge_map.require(args.version == graph["version"], "拓展图版本已变或失效")
        knowledge_map.require(not graph["version"] or args.focus, "继续拓展时请选择焦点")
        knowledge_map.require(len(set(args.focus)) == len(args.focus) and
                              set(args.focus) <= {node["id"] for node in graph["nodes"]}, "焦点无效")
        knowledge_map.require(len(graph["history"]) < 20, "候选图历史已达上限")
        knowledge_map.extend(graph, dict(
            id=task.taskId, model=task.model, skillId=task.skillId, skillVersion=task.skillVersion,
            _map={"focus": args.focus}, _expansion=args.expansion.model_dump(),
        ))
        knowledge_map.require(len(graph["nodes"]) <= 100 and len(graph["edges"]) <= 200, "候选图规模已达上限")
        knowledge_map.Graph.model_validate(graph)
        self.graphs[(self.binding(task), graph_id)] = (self.binding(task), now + c3.TTL, graph)
        node_fields = ("id", "title") if getattr(task, "shareTitles", False) is True else ("id",)
        result = dict(graphId=graph_id, version=graph["version"],
                      nodes=[{key: node[key] for key in node_fields} for node in graph["nodes"]],
                      nodeCount=len(graph["nodes"]), edgeCount=len(graph["edges"]))
        return result, dict(graph=deepcopy(graph), writesPerformed=0)

    @staticmethod
    def revision(task):
        if type(task.parentScopeRevision) is not int or task.parentScopeRevision < 1:
            c3.fail(403, "task-authority", "需要当前领域授权版本")
        return task.parentScopeRevision

    @staticmethod
    def proposal_receipt(view):
        result = dict(proposalId=view["proposalId"], version=view["version"], status=view["status"],
                      blocked=bool(view["blocking"]), selectedCount=len(view["selected"]),
                      remainingCount=len(view["remainingCandidates"]))
        return result, dict(proposal=deepcopy(view), writesPerformed=0)

    def register_draft(self, root, db, ctx, task, draft, skill, graph_ref=None):
        revision = self.revision(task)
        scope, _ = self.domains.native_gate(root, db, ctx, task.scopeId, skill, revision, draft.mode)
        galaxies = set(scope["galaxyIds"])
        if draft.galaxyId and draft.galaxyId not in galaxies:
            c3.fail(403, "domain-scope", "目标超出任务范围")
        if not draft.galaxyId:
            matching = {uid for uid, body in ctx["sky"].items() if body["kind"] == "星系" and not body["parent"]
                        and c4.norm(body["name"]) == c4.norm(draft.galaxyName)}
            if not matching <= galaxies or galaxies and not matching:
                c3.fail(403, "domain-scope", "目标超出任务范围")
        if draft.planetId:
            planet = ctx["sky"].get(draft.planetId)
            if (not surface_layout.is_planet(planet, ctx["sky"]) or planet["parent"] not in galaxies or
                    not surface_layout.active_body(draft.planetId, ctx["sky"])):
                c3.fail(403, "domain-scope", "目标超出任务范围")
        for uid, prior in tuple(self.pending.items()):
            if prior["expiresAt"] <= time():
                self.pending.pop(uid, None)
                self.approvals.pop(uid, None)
        operation = c3.digest([self.binding(task), graph_ref, draft.model_dump(exclude_none=True)])
        for prior in self.pending.values():
            if prior["cliOperation"] == operation:
                return self.read_proposal(root, db, ctx, task, Preview(
                    proposalId=prior["proposalId"], version=prior["version"]))
        if len(self.pending) >= 100 or len(self.domains.local(root)) >= 100:
            c3.fail(409, "candidate-limit", "领域候选已达上限")
        plan, _ = self.domains.native(root, db, ctx, draft, task.scopeId, skill, revision)
        plan["cliTask"] = self.binding(task)
        plan["cliOperation"] = operation
        if graph_ref:
            plan["cliGraph"] = graph_ref
        self.pending[plan["proposalId"]] = plan
        return self.proposal_receipt(plan["preview"])

    def read_proposal(self, root, db, ctx, task, args):
        plan = self.pending.get(args.proposalId)
        if (not plan or plan.get("cliTask") != self.binding(task) or plan["status"] != "preview" or
                plan["version"] != args.version or plan["expiresAt"] <= time() or
                plan["grantRevision"] != self.revision(task)):
            c3.fail(409, "proposal-version", "候选版本、状态或授权已变化")
        self.domains.native_gate(root, db, ctx, task.scopeId, plan["skill"], self.revision(task), plan["draft"]["mode"])
        self.check_graph(root, db, plan)
        view, _ = self.domains.build(root, db, plan)
        if view["baseRevision"] != plan["preview"]["baseRevision"]:
            c3.fail(409, "baseline-conflict", "领域状态已变，请重新生成候选")
        return self.proposal_receipt(view)

    def handoff(self, root, db, ctx, task, args):
        self.expire_graphs()
        entry = self.graph_entry(self.binding(task), args.graphId)
        knowledge_map.require(entry and entry[0] == self.binding(task) and entry[2]["version"] == args.version,
                              "候选图版本已变或超出任务范围")
        graph = entry[2]
        planet = ctx["sky"].get(args.planetId)
        knowledge_map.require(surface_layout.is_planet(planet, ctx["sky"]) and
                              surface_layout.active_body(args.planetId, ctx["sky"]) and
                              planet["parent"] in graph["galaxyIds"], "请选择范围内的行星")
        names = {node["id"]: node["title"] for node in graph["nodes"]}
        knowledge_map.require(len(set(args.selected)) == len(args.selected) and set(args.selected) <= names.keys(),
                              "节点选择无效")
        # Match the ordinary map handoff. Selected suggestions become pending
        # knowledge drafts under a separate, live C4 domain grant.
        skill = {"id": "builtin:domain", "version": 1}
        self.domains.native_gate(root, db, ctx, task.scopeId, skill, self.revision(task), "domain")
        self.maps.new_only(db, ctx, [names[node_id] for node_id in args.selected])
        galaxy = ctx["sky"][planet["parent"]]
        draft = c4.DomainDraft(mode="domain", galaxyId=galaxy["id"], galaxyName=galaxy["name"],
                              planetId=planet["id"], planetName=planet["name"],
                              knowledge=[c4.Knowledge(id=node_id, name=names[node_id]) for node_id in args.selected])
        result, receipt = self.register_draft(root, db, ctx, task, draft, skill, (args.graphId, args.version, c3.digest(sorted(args.selected))))
        receipt.update(graphId=args.graphId, graphVersion=args.version, selectedNodes=list(args.selected))
        return result, receipt

    def list_graphs(self, root, db, task, args):
        graphs, gids, _, _ = self.maps.read(root, db, task.scopeId)
        visible = [graph for graph in graphs.values() if graph["galaxyIds"] == gids and
                   (args.graphId is None or graph["id"] == args.graphId) and
                   (args.goal is None or knowledge_map.normalized(graph["goal"]) == knowledge_map.normalized(args.goal))]
        if args.graphId is not None and not visible:
            c3.fail(404, "graph-unavailable", "Shared graph unavailable")
        results = []
        for graph in sorted(visible,key=lambda g:g["id"])[args.offset:args.offset+args.limit]:
            knowledge_map.Graph.model_validate(graph)
            share = task.shareTitles is True
            nodes = graph["nodes"][args.nodeOffset:args.nodeOffset+args.nodeLimit]
            next_node = args.nodeOffset + len(nodes)
            row = dict(graphId=graph["id"], version=graph["version"], nodeCount=len(graph["nodes"]),
                       edgeCount=len(graph["edges"]),nodes=[dict(id=n["id"], title=n["title"]) if share else dict(id=n["id"]) for n in nodes],
                       nextNodeOffset=next_node if next_node < len(graph["nodes"]) else None)
            if share:row["goal"]=graph["goal"]
            results.append(row)
        end=args.offset+len(results)
        public=dict(results=results,total=len(visible),nextOffset=end if end<len(visible) else None)
        return public,dict(public,writesPerformed=0)

    @staticmethod
    def paginate(rows, args, fields):
        page = rows[args.offset:args.offset + args.limit]
        next_offset = args.offset + len(page)
        pagination = dict(total=len(rows), nextOffset=next_offset if next_offset < len(rows) else None)
        result = [{key: entry[key] for key in fields} for entry in page]
        return dict(results=result, **pagination), dict(results=page, **pagination, writesPerformed=0)

    def universe(self, args, ctx, galaxies, share_titles):
        sky = ctx["sky"]
        bodies = [
            dict(id=uid, kind="galaxy" if uid in galaxies else "planet", parentId=body["parent"] or None,
                 name=body["name"])
            for uid, body in sorted(sky.items())
            if uid in galaxies or (body["parent"] in galaxies and surface_layout.is_planet(body, sky) and
                                  surface_layout.active_body(uid, sky))
        ]
        fields = ("id", "kind", "parentId", "name") if share_titles else ("id", "kind", "parentId")
        return self.paginate(bodies, args, fields)

    def query(self, args, ctx, eligible, share_titles):
        query = args.query.casefold()
        rows = []
        for note_id in sorted(eligible):
            note = library_api.info(ctx, note_id)
            if note["shareEligible"] and (not query or query == note_id.casefold() or
                                          (share_titles and query in note["title"].casefold())):
                rows.append({key: note[key] for key in ("noteId", "title", "version")})
        fields = ("noteId", "version", "title") if share_titles else ("noteId", "version")
        return self.paginate(rows, args, fields)

    @staticmethod
    def learning_evidence(root, db, args, ctx, galaxies, eligible, share_titles):
        # Check the requested plot and its canonical source before consulting
        # the learning overview, whose other aggregates cover the whole workspace.
        plot = next((row for row in surface_layout.rows(db) if row["id"] == args.plotId), None)
        if plot is None:
            c3.fail(404, "learning-target", "当前范围内无此活动知识地块")
        sky = ctx["sky"]
        note_id = surface_layout.resolve(plot["sourceNoteId"], ctx["aliases"])
        if (not surface_layout.active_body(plot["planetId"], sky) or
                sky[plot["planetId"]]["parent"] not in galaxies or note_id not in eligible or
                not library_api.info(ctx, note_id)["shareEligible"]):
            c3.fail(404, "learning-target", "当前范围内无此活动知识地块")
        overview = g3_learning_overview.overview(db, root, plot_id=args.plotId)
        target = overview["target"]
        fields = ("plotId", "knowledgeId", "planetId", "state", "qualifiedTaskCount",
                  "remainingIndependentTasks", "verificationTaskCount", "nextAction")
        result = {key: target[key] for key in fields}
        task_fields = ("id", "criterionCount", "qualifiedCriteria", "remainingCriteria", "currentQuestionPending")
        result["verificationTasks"] = [{key: task[key] for key in task_fields}
                                       for task in target["verificationTasks"]]
        if share_titles:
            result["name"] = target["name"]
        return result, dict(target=target, sourceVersion=library_api.info(ctx, note_id)["version"],
                            asOf=overview["asOf"], writesPerformed=0)
