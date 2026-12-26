"""Actual D3 UI, reference vs candidate vs formal route, withdrawal pending and
same-ID restoration. One real Chrome; true typed planets (D4 fixture)."""
import argparse,json,tempfile,re
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
from b1_browser import ROOT,server,spare_port,button,wb,scene,state,draw,ok,select
from b3_browser import actual_orbit,locate_plot,read_note_marker,stable_href,response_is,read_pose
from b2_browser import TRACE,FLIGHT,ready,wait_pose,no_flight_module_before_optin
from b4_browser import TRANSFER_TRACE,route_transition,snapshot_flight,back_world
from c3_browser import open_changes,close_changes,real_confirm,structural_tables,delta
from d1_browser_guard import guard
from d1_browser_feedback import dist_fingerprint
from d34_snapshot import freeze,same_candidate
from d2_api_helpers import service_client,Maintenance
from d3_core_fixture import D3
from d4_fixture import prepare,D4
from g2_browser import Evidence

def relation_detail(p,rid):
    panel=open_changes(p);button(panel,"关系与依据").click()
    row=panel.locator('[data-c3-relation-row="'+rid+'"]');expect(row).to_be_visible(timeout=20000);row.click()
    detail=panel.locator('[data-c3-relation-id="'+rid+'"]');expect(detail).to_be_visible()
    return panel,detail

def actual_proof_action(p,e,rid,eid,action):
    panel,detail=relation_detail(p,rid)
    item=detail.locator('[data-c3-evidence="'+eid+'"]');expect(item).to_be_visible()
    label="预览撤回此依据" if action=="withdraw" else "预览恢复此依据"
    with p.expect_response(response_is("POST","/api/v2/changes/preview"),timeout=15000) as response:
        button(item,label).click()
    plan=ok(response.value);assert not plan["blocking"]
    e.shot(p,action+"-actual-preview")
    receipt,_=real_confirm(p,panel,plan)
    close_changes(p,panel);return receipt

def enter_flight(p,e,url,pid,plot):
    bodies={b["id"]:b for b in state(p,url)[1]};planet=bodies[pid];galaxy=bodies[planet["parent"]]
    actual_orbit(p,e,galaxy,planet);button(scene(p),"自由飞行").click();ready(p,pid)
    return locate_plot(p,plot)

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/D3").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="d3-browser-",dir=Path.home()/"AppData/Local/Temp") as tmp:
        root=Path(tmp);e=Evidence(out,root,"D3-Browser-"+uuid4().hex);frozen=freeze()
        (out/"candidate-inputs.json").write_text(json.dumps(frozen,indent=1,ensure_ascii=False),"utf8")
        report={"status":"failed","scope":"Real three typed planets via signed C4, Chrome, synthetic local assessments only","indexSHA256":a.index_sha256}
        try:
            with guard(out/"thermal.jsonl"),server(root,spare_port(),1) as (url,volume),service_client(url) as c,sync_playwright() as pw:
                path=volume/"workspace";f=prepare(c,path);d=D3(c,path);d4=D4(c,path);m=Maintenance(c,path)
                job=m.start("full");report["actualInspection"]=m.wait(job["id"],lambda x:x["status"]=="completed",timeout=120)
                candidate=m.pair(f["plotA2"]["knowledgeId"],f["plotB"]["knowledgeId"])
                assert not any(r["node"]==f["A2"]["id"] and r["target"]==f["B"]["id"] for r in d.get("/api/v2/changes/relations")["relations"])
                browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
                try:
                    e.segment("actual-reference-and-routes");ctx,p=e.page(browser,url)
                    ctx.add_init_script(TRACE);ctx.add_init_script(TRANSFER_TRACE)
                    try:
                        p.goto(url,wait_until="networkidle");no_flight_module_before_optin(p)
                        # Actual reading of authored local stable reference, not
                        # inferred semantic graph. Candidate still unauthorised.
                        reader=read_note_marker(p,f["A2"],"明确正文引用")
                        e.shot(p,"actual-authored-clickable-reference")
                        ref=reader.locator('[data-reader-reference="'+f["B"]["id"]+'"]');expect(ref).to_be_visible()
                        ref.click();reader=p.locator("[data-v2r-reader]");expect(reader).to_have_attribute("data-entity-id",f["B"]["id"])
                        href=stable_href(reader);report["literalReference"]={"from":f["A2"]["id"],"sameTarget":f["B"]["id"],"stableHref":href,"candidate":candidate["id"]}
                        e.shot(p,"actual-same-original-reference-target")
                        p.reload(wait_until="networkidle")
                        reader=read_note_marker(p,f["A2"],"明确正文引用")
                        reader.get_by_test_id("v2r-d3-open-note").click()
                        relations=p.get_by_test_id("v2r-d3-note-relations");expect(relations).to_be_visible(timeout=18000)
                        expect(relations).to_have_attribute("data-note-id",f["A2"]["id"])
                        mentions=relations.locator('[data-d3-layer="mentions"]');ref_layer=relations.locator('[data-d3-layer="references"]')
                        candidate_layer=relations.locator('[data-d3-layer="candidates"]');formal_layer=relations.locator('[data-d3-layer="formal"]')
                        for layer in (mentions,ref_layer,candidate_layer,formal_layer):expect(layer).to_be_visible()
                        mention=mentions.locator('[data-d3-mention="D4 合成知识 B"]');expect(mention).to_be_visible();expect(mention.get_by_role("button")).to_have_count(0)
                        expect(ref_layer.locator('[data-d3-reference="'+f["B"]["id"]+'"]')).to_be_visible()
                        candidate_row=candidate_layer.locator('[data-suggestion-id="'+candidate["id"]+'"]');expect(candidate_row).to_be_visible()
                        expect(candidate_row).to_have_attribute("data-suggestion-revision",str(candidate["revision"]))
                        expect(formal_layer.locator("[data-d3-relation-id]")).to_have_count(0)
                        e.shot(p,"actual-four-distinct-note-relationship-layers")
                        button(candidate_row,"查看同一建议").click()
                        candidate_view=p.get_by_test_id("v2r-d2-maintenance").locator('article[data-suggestion-id="'+candidate["id"]+'"]')
                        expect(candidate_view).to_be_visible(timeout=15000)
                        expect(candidate_view).to_have_attribute("data-suggestion-revision",str(candidate["revision"]))
                        e.shot(p,"actual-note-candidate-opens-unified-suggestion")
                        report["actualFourLayers"]={"noteId":f["A2"]["id"],"reference":f["B"]["id"],"candidate":candidate["id"],"formalCount":0}
                        p.reload(wait_until="networkidle");no_flight_module_before_optin(p)
                        baseline=structural_tables(path)
                        # Real formal edge on different typed worlds, exact
                        # native cross-world route and return.
                        source=f["plot"];target=f["plotB"];rid=f["relation"]["id"]
                        enter_flight(p,e,url,f["planetA"],source)
                        trigger=p.locator('[data-route-kind="relation"][data-route-id="'+rid+'"]')
                        expect(trigger).to_be_visible(timeout=12000)
                        original=snapshot_flight(p)
                        outpose=route_transition(p,e,trigger,"relation",source,target,rid,"d3-confirmed-relation",origin_snapshot=original)
                        back_world(p,e,original,"d3-confirmed-return")
                        assert structural_tables(path)==baseline,delta(baseline,structural_tables(path))
                        report["formalRoute"]={"id":rid,"targetPlot":outpose["selectedPlotId"],"actualReturn":True}
                        # Withdraw actual original basis through UI + preview + approval.
                        p.reload(wait_until="networkidle");eid=f["relation"]["evidence"][0]["id"]
                        withdrawal=actual_proof_action(p,e,rid,eid,"withdraw")
                        assert d.relation(rid)["status"]=="pending" and not d.effective(rid)
                        pending=d.get("/api/v2/surface/navigation")["pendingLinks"];assert any(x["id"]==rid for x in pending)
                        p.reload(wait_until="networkidle")
                        source=d4.plot(f["planetA"],f["A"]["id"]);enter_flight(p,e,url,f["planetA"],source)
                        pending_row=p.locator('[data-pending-route-id="'+rid+'"]');expect(pending_row).to_be_visible()
                        expect(p.locator('[data-route-kind="relation"][data-route-id="'+rid+'"]')).to_have_count(0)
                        visible=wait_pose(p,lambda x:rid in x.get("drawnNavigation",{}).get("pending",[]) and rid not in x.get("drawnNavigation",{}).get("relations",[]),15,name="actual pending relationship visual")
                        e.shot(p,"actual-pending-not-formal")
                        toggle=p.get_by_test_id("v2r-flight-pending-toggle");toggle.uncheck()
                        hidden=wait_pose(p,lambda x:not x.get("drawnNavigation",{}).get("pending"),12,name="actual pending hidden")
                        toggle.check();wait_pose(p,lambda x:rid in x.get("drawnNavigation",{}).get("pending",[]),12,name="actual pending restored")
                        report["pending"]={"id":rid,"actualNativeDraws":visible["drawnNavigation"],"toggle":True,"noSemanticRoute":True,"changeId":withdrawal["changeId"]}
                        p.reload(wait_until="networkidle");restoration=actual_proof_action(p,e,rid,eid,"restore")
                        assert d.relation(rid)["status"]=="confirmed" and d.effective(rid)
                        assert d.relation(rid)["evidence"][0]["id"]==eid
                        report["restored"]={"id":rid,"evidenceId":eid,"changeId":restoration["changeId"]}
                    except Exception:e.shot(p,"failed-browser-state");raise
                    finally:ctx.close()
                finally:browser.close()
            assert not e.external and not e.errors
            same_candidate(frozen,freeze());report["sameProductionHashes"]=True;report["status"]="passed"
        except BaseException as exc:report["failure"]=e.clean(str(exc));raise
        finally:e.save(report);(out/"g2-browser-result.json").rename(out/"d3-browser-result.json")
if __name__=="__main__":main()



