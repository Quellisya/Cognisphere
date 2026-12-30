"""Local-owner projection. Only bounded JSON crosses the HTTP boundary."""
import json
from contextlib import ExitStack
from f2_history_budget import history_guard
from datetime import datetime, timezone
from sqlalchemy import text
from fastapi import HTTPException

import c3_changes as c3
import e5_progress as e5
import e7_economy as economy
import e7_growth_rules as rules
import e7_growth_sources as sources
import echoes
import g3_learning_overview as g3
import library_api as library
import surface_layout as surface
from f2_compact_proofs import read_snapshot
from f2_compact_relations import capture_relation
from f2_private_projection import boundaries
from f2_summary_fence import Invalidated
from f2_wallet_summary import read_wallet


def encoded(value):
    result = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    if len(result) > 256 * 1024:
        raise Invalidated("summary size")
    return result


def links_for(db, ctx, facts, fence, revision):
    rows = list(c3.link_rows(db).values())
    if not rows:
        return []
    managed = set(db.scalars(text("SELECT relation_id FROM c3_relation_evidence"))) if surface.has(db, "c3_relation_evidence") else set()
    inactive = c3._inactive_note_ids(db, rows)
    def allowed(uid):
        return c3.readable_relation_note(ctx, uid)
    result = []
    for edge in rows:
        if edge["kind"] == "投影":
            continue
        if not c3.import_valid(edge) or not c3.endpoints_present(edge, ctx["records"], ctx["aliases"]):
            continue
        if {edge["node"], edge["target"]} & inactive:
            continue
        if not all(allowed(edge[k]) for k in ("node", "target")):
            raise HTTPException(403)
        if edge["id"] in managed:
            fact = capture_relation(db, fence, facts, edge["id"], scope_digest=revision, authorize=allowed)
            if not fact.read(fence, revision, allowed)["effective"]:
                continue
        result.append(edge)
    return result


def growth(db, ctx, p, links, units):
    rule = rules.current_rule(db)
    metrics = sources.current_metrics(db, ctx, projection=p, links=links, units=units)["metrics"]
    view = rules.public(dict(metrics=metrics, town=rules.town_stage(metrics, rule),
                             prosperity=rules.prosperity(dict(metrics, mastery=metrics["weightedMastery"]), rule)))
    wallet, wallet_status = read_wallet(db)
    return view, wallet, wallet_status


def project(home, fence, facts, revision, policy, *, scope_sink=None):
    root = fence.root
    with read_snapshot(fence, optimistic=True) as db, ExitStack() as history:
        db.info["workspace_root"] = root
        now = datetime.now(timezone.utc)
        manifest = fence.manifest()
        if db.scalar(text("SELECT id FROM workspaces")) != manifest["id"]:
            raise Invalidated("workspace mismatch")
        ids = facts.ids()
        ctx = library.context(home, root, db, compact=ids, captured_policy=policy)
        # Never substitute a filtered catalogue for the owner projection.
        policy = ctx["policy"]
        if any(v["read"] != "allow" for v in [policy["default"], *policy["domains"].values()]):
            raise HTTPException(403)
        history.enter_context(history_guard(db, fence))
        links = links_for(db, ctx, facts, fence, revision)
        units = echoes.units(db, readonly=True, compact_records=ids, compact_links=links)
        state = e5.state(db)
        p = e5.projections(db, ctx, state, review_units=units, at=now)
        rows = {r["knowledgeId"]:r for r in p["knowledgeRows"]}
        stages = [0]*5
        uncertain = 0
        for r in rows.values():
            if r["currentState"] in ("source-missing","needs-evidence"):
                uncertain += 1
            else:
                stages[r["stage"]] += 1
        if len(rows) > 50000:
            raise Invalidated("owner projection capacity")
        targets = {}
        remaining = 32 * 1024 * 1024
        def accept(t):
            nonlocal remaining
            row = rows.get(t["knowledgeId"])
            if not row:
                raise Invalidated("unresolved stage")
            t["actualStage"] = {k:row.get(k) for k in ("stage","historicalStage","currentState","stageRuleVersion","nextStageThreshold")}
            t["verificationTasks"] = [{k:v for k,v in task.items() if k!="missingCriteria"} for task in t["verificationTasks"][:5]]
            if row["stage"] > 1:
                t["nextAction"] = None
            payload = encoded(t)
            remaining -= len(payload)
            if remaining < 0:
                raise Invalidated("target capacity")
            targets[t["plotId"]] = payload
        c = dict(workspaceId=manifest["id"], bodies=ctx["sky"], layout=surface.rows(db), aliases=ctx["aliases"], notes=ids)
        plan = db.scalar(text("SELECT snapshot FROM planner WHERE id=1")) if surface.has(db, "planner") else None
        include_plan = not json.loads(plan or "{}").get("e1")
        g = g3.overview(db, root, now=now, compact_context=c, review_units=units,
                        include_plan=include_plan, target_sink=accept)
        civil, wallet, wallet_status = growth(db, ctx, p, links, units)
        fence.expires_at = min(fence.expires_at, boundaries(db, units, now))
        mastery = {k:v for k,v in p["mastery"].items() if k not in ("missingWeightIds","missingRuleIds")}
        c.update(links=links, primary=surface.primary_index(c["layout"], ctx["aliases"]))
        edges = [e for e in surface.visible_navigation_edges(c, ctx) if e["node"] in rows and e["target"] in rows]
        pages = {}
        ordered = list(rows.items())
        def node(k):
            r=rows[k]
            return dict(id=k,name=r["title"],planetId=r["planetId"],plotId=r["plotId"])
        # Node pagination is duplicate-free. Edge continuation pages repeat
        # endpoint metadata only, so even cross-page links remain inspectable.
        chunks = [("nodes",[node(k) for k,_ in ordered[i:i+64]],[])
                  for i in range(0,max(1,len(rows)),64)]
        endpoints, batch = {}, []
        for e in edges:
            pair = {e["node"],e["target"]}
            if len(batch)==128 or len(endpoints.keys() | pair)>64:
                chunks.append(("edges",list(endpoints.values()),batch))
                endpoints, batch = {}, []
            for k in sorted(pair):
                endpoints[k]=node(k)
            batch.append(e)
        if batch:
            chunks.append(("edges",list(endpoints.values()),batch))
        for i,(kind,nodes,items) in enumerate(chunks):
            page = dict(kind=kind,nodes=nodes,nodeCount=len(rows),edgeCount=len(edges),edges=items,
                        details="/api/v2/surface/navigation",
                        nextPageToken=f"{revision}.{i+1}" if i+1<len(chunks) else None)
            payload=encoded(page)
            remaining-=len(payload)
            if remaining<0:
                raise Invalidated("page capacity")
            pages[f"{revision}.{i}"]=payload
        macro = json.loads(pages[f"{revision}.0"])
        routes = []
        if surface.has(db, "long_goals"):
            sky = ctx["sky"]
            planets = {k for k,v in sky.items() if surface.is_planet(v,sky) and surface.active_body(k,sky)}
            plots = [surface.decorate(r,c,{}) for r in c["layout"] if r["planetId"] in planets]
            archived = {r["knowledgeId"] for r in c["layout"] if not surface.active_body(r["planetId"],sky)}
            hidden = {k for k,r in c["primary"].items() if r["knowledgeId"] in archived}
            refs = {uid for r in plots for uid in r["noteIds"]}
            refs.update(surface.resolve(e["node"],ctx["aliases"]) for e in c3.link_rows(db).values()
                        if e["kind"]=="投影" and surface.active_body(e["target"],sky))
            routes = surface.saved_routes(db,c,sky,planets,archived,hidden,refs,
                {r["knowledgeId"]:r for r in plots},{r["noteId"]:r for r in plots},compact=True)
            for route in routes[:5]:
                for step in route["steps"][:5]:
                    if step["name"] is None:
                        # The route is an assessment path, not a note browser.
                        # Keep the original stage id/order but do not read/open a
                        # raw Markdown file just to render an unresolved target.
                        step.update(name="待关联核验记录",assessmentStatus="unlinked")
        g["learning"]["dueReviews"] = g["learning"]["dueReviews"][:8]
        data = dict(workspaceId=manifest["id"],profileInstanceId=manifest.get("profileInstanceId"),
                    snapshotRevision=revision, scopeId="universe", asOf=now.isoformat(),status="ready",
                    localNoteCount=g["localNoteCount"],counts=dict(knowledge=len(rows),plots=g["growth"]["plots"],
                    districts=g["growth"]["districts"],stageCounts=stages,uncertain=uncertain),
                    mastery=dict(aggregate=mastery,coverage=p["coverage"],stageEvents=[
                        {k:event[k] for k in ("id","knowledgeId","plotId","fromStage","toStage","receiptId","at") if k in event}
                        for event in e5.stage_events(db,set(rows))[:5]]),
                    learning=g["learning"],civilization=civil,wallet=wallet,macro=macro,
                    sections=dict(mastery="ready",learning="ready",civilization="ready",macro="ready",
                                  wallet=wallet_status,routes="ready",plan="ready" if include_plan else "unavailable"),
                    routeCount=len(routes),routes=[dict(r,steps=r["steps"][:5],stepCount=len(r["steps"])) for r in routes[:5]],
                    recent=g["growth"]["recentVerifiedEvidence"][:5])
        if scope_sink:
            scope_sink(ctx["sky"],rows,edges,now.isoformat())
        return encoded(data), targets, (g["target"] or {}).get("plotId"), pages
