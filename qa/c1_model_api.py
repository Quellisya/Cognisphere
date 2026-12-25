"""C1 actual isolated loopback settings, draft and native protocol test.

No real provider or paid request; the local stub records actual protocol
requests and returns controlled synthetic messages. No model scoring claim.
"""
from contextlib import closing
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from io import BytesIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event,Thread,Lock
from urllib.parse import quote
from uuid import uuid4
from time import sleep
from zipfile import ZipFile

import httpx
from b1_workspace_api import service,ok,status,capture,select,session,body,save,SWITCHED
from b3_layout_api import snapshot,dbpath

KEY="sk-C1-isolated-secret-fixture-Z7V6D9A4"
LEGACY="sk-C1-legacy-secret-fixture-Y6X7N5K4"
DRAFT="C1私密草稿_SENTINEL_8a1"
SOURCE="C1私密笔记_SENTINEL_77f"


class Fixture(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(self,*args):
        pass
    def do_POST(self):
        assert self.path=="/v1/chat/completions"
        data=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert self.headers.get("Authorization") is None,"local test must not leak online key"
        with self.server.lock:
            self.server.calls.append(data)
            mode=self.server.mode
            if mode=="fail-once":
                self.server.mode="normal"
        if mode=="block":
            self.server.started.set(); self.server.release.wait(6)
        if mode=="fail-once":
            self.send_response(503);self.send_header("Content-Length","0");self.end_headers();return
        tools=data.get("tools",[])
        if tools:
            tool=tools[0]["function"]["name"]
            if mode=="plain-json":
                msg={"content":json.dumps({"tool":tool,"arguments":{}})}
            elif mode=="wrong-tool":
                msg={"tool_calls":[{"id":"bad-id","type":"function","function":{"name":"create_planet","arguments":"{}"}}]}
            else:
                arguments=({"challenge":"cognisphere-c1-probe"} if tool=="cognisphere_connection_probe" else {"scope":"隔离课程验收"})
                msg={"tool_calls":[{"id":"fixture-call-"+tool,"type":"function","function":{"name":tool,"arguments":json.dumps(arguments,ensure_ascii=False)}}]}
        elif any(m["role"]=="tool" for m in data["messages"]):
            call=data["messages"][-2]["tool_calls"][0]
            result=data["messages"][-1]
            assert result["tool_call_id"]==call["id"]
            receipt=json.loads(result["content"])
            assert receipt["status"]=="preview-only" and receipt["writesPerformed"]==0
            assert receipt["tool"]=="inspect_scope" and receipt["confirmationRequired"] is True
            msg={"content":"候选范围已检查，未执行任何创建。"}
        else:
            msg={"content":"OK"}
        raw=json.dumps({"choices":[{"message":msg}]},ensure_ascii=False).encode()
        try:
            self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
        except (BrokenPipeError,ConnectionResetError):
            pass


def main():
    fixture=ThreadingHTTPServer(("127.0.0.1",0),Fixture)
    fixture.calls=[];fixture.lock=Lock();fixture.mode="normal";fixture.started=Event();fixture.release=Event()
    Thread(target=fixture.serve_forever,daemon=True).start()
    endpoint=f"http://127.0.0.1:{fixture.server_port}/v1"
    try:
        with TemporaryDirectory(prefix="cog-c1-model-") as tmp:
            root=Path(tmp).resolve();home=root/"settings";one=root/"工作区 A";two=root/"工作区 B";restored=root/"恢复副本"
            params={"path":str(one)};path= str(one);base="/api/v2/guide"
            def settings(c):return ok(c.get(base+"/settings",params=params))
            def state(c):return ok(c.get(base+"/state",params=params))
            def registry(c):return ok(c.get(base+"/skills",params=params))
            def put(c,**kw):return c.put(base+"/settings",json={"path":path,**kw})
            def test(c,kind,**kw):return c.post(base+"/test",json={"path":path,"kind":kind,**kw})
            def draft(c,prompt,revision):return c.put(base+"/draft",json={"path":path,"prompt":prompt,"expectedRevision":revision})
            def chat(c,**kw):return c.post(base+"/chat",json={"path":path,**kw})
            def mark(mode):
                with fixture.lock:fixture.mode=mode
            def calls():
                with fixture.lock:return list(fixture.calls)
            def assert_secret_free(response,*keys):
                assert all(key not in response.text for key in keys),"response leaked secret"
            with service(home) as c:
                status(c.get(base+"/settings",params=params),409)
                ok(c.post("/api/workspace",json={"name":"C1 隔离 A","path":path}))
                ok(c.get("/api/session",params={"zone":"UTC"}))
                before=snapshot(one)
                default=settings(c);assert default["mode"]=="skip" and not default["configured"] and not default["onlineConfigured"]
                assert state(c)==dict(revision=0,prompt="",suggestions=[])
                skills=registry(c); assert [s["id"] for s in skills["skills"]]==["builtin:domain","builtin:analysis","builtin:study-plan"]
                assert next(s for s in skills["skills"] if s["id"]=="builtin:analysis")["capabilities"]==["inspect_scope","analyze_candidates"]
                assert snapshot(one)==before and not (home/"guide-profiles").exists()
                status(test(c,"connection"),409);status(chat(c,prompt="offline"),409);assert calls()==[]
                # An explicitly saved, fake legacy setting remains untouched.
                legacy=ok(c.post("/api/v1/provider",json={"action":"save","address":"https://example.invalid/v1","key":LEGACY}))
                assert legacy["configured"] and LEGACY not in json.dumps(legacy) and settings(c)["legacyAvailable"]
                assert settings(c)["mode"]=="skip" # no automatic import
                for data in (
                    {"mode":"local","model":"fixture","endpoint":"http://192.168.1.20/v1"},
                    {"mode":"online","model":"fixture","address":"http://example.invalid/v1","key":KEY},
                    {"mode":"online","model":"fixture","address":"https://example.invalid/v1","key":[KEY]},
                    {"mode":"online","model":"fixture","address":"https://example.invalid/v1","key":KEY,"extra":KEY},
                ):
                    response=put(c,**data);status(response,422);assert_secret_free(response,KEY,LEGACY)
                assert settings(c)["mode"]=="skip" and calls()==[]
                response=test(c,"connection",key=KEY)
                status(response,422);assert_secret_free(response,KEY,LEGACY)
                response=chat(c,prompt="misplaced",key=KEY)
                status(response,422);assert_secret_free(response,KEY,LEGACY)
                online=put(c,mode="online",model="fixture-online",address="https://example.invalid/v1",key=KEY)
                assert_secret_free(online,KEY,LEGACY);assert ok(online)["configured"]
                status(test(c,"connection"),403);status(test(c,"native-tools"),403);status(chat(c,prompt="no paid authorization"),403)
                assert calls()==[]
                local=ok(put(c,mode="local",model="fixture-local",endpoint=endpoint));assert local["configured"] and local["onlineConfigured"]
                assert local["nativeTools"]==local["connection"]=="untested"
                # A real draft and manual note. No AI call or formal knowledge.
                d=ok(draft(c,DRAFT,0));assert d["prompt"]==DRAFT and d["revision"]==1
                status(draft(c,"stale",0),409);assert state(c)==d
                note=ok(capture(c,one,"# 本地随记\n"+SOURCE))
                galaxy=body("C1 隔离星系")
                planet=body("C1 隔离星球",galaxy["id"],"天体",celestial="行星")
                ok(save(c,one,[galaxy,planet]))
                # Explicit candidate only; ignore persists, identical advice not revived.
                suggestion=ok(c.post(base+"/suggestions",json={"path":path,"text":"候选建议：复习地址划分","source":"C1 synthetic local candidate","expectedRevision":d["revision"]}))
                sid=suggestion["suggestions"][0]["id"]
                ignored=ok(c.patch(base+"/suggestions/"+sid,json={"path":path,"status":"ignored","expectedRevision":suggestion["revision"]}))
                duplicate=ok(c.post(base+"/suggestions",json={"path":path,"text":"候选建议：复习地址划分","source":"C1 synthetic local candidate","expectedRevision":ignored["revision"]}))
                assert duplicate==ignored and duplicate["suggestions"][0]["status"]=="ignored"
                status(c.patch(base+"/suggestions/"+sid,json={"path":path,"status":"approved"}),422)
                assert calls()==[] and state(c)["prompt"]==DRAFT
                data_before=snapshot(one)
                mark("fail-once");assert ok(test(c,"connection"))["status"]=="failed" and settings(c)["connection"]=="failed"
                assert ok(test(c,"connection"))["status"]=="ok" and settings(c)["connection"]=="ok"
                mark("plain-json");assert ok(test(c,"native-tools"))["status"]=="unsupported" and settings(c)["nativeTools"]=="unsupported"
                mark("normal");assert ok(test(c,"native-tools"))["status"]=="supported" and settings(c)["nativeTools"]=="supported"
                assert snapshot(one)==data_before and state(c)==ignored
                for sent in calls():
                    assert DRAFT not in json.dumps(sent) and SOURCE not in json.dumps(sent) and KEY not in json.dumps(sent)
                    assert sent["model"]=="fixture-local"
                assert calls()[0]["messages"]==[{"role":"user","content":"Reply OK"}]
                native=calls()[-1];assert native["tool_choice"]["function"]["name"]=="cognisphere_connection_probe"
                # Skill registry has actual declarative copies, not a permission grant.
                template=skills["skills"][0];assert registry(c)["skills"][0]==template
                copied=ok(c.post(base+"/skills/copy",json={"path":path,"sourceId":template["id"],"name":"C1 私有备考 Skill"}))
                edit={"path":path,"name":copied["name"],"instructions":"只处理前三章。不要建图。不能擅自调用终端。","capabilities":["inspect_scope","create_knowledge"],"expectedVersion":1}
                status(c.put(base+"/skills/"+template["id"],json=edit),403)
                status(c.put(base+"/skills/"+copied["id"],json={**edit,"capabilities":["inspect_scope","terminal"]}),422)
                selected=ok(c.put(base+"/skills/"+copied["id"],json=edit));assert selected["version"]==2 and selected["capabilities"]==edit["capabilities"]
                status(c.put(base+"/skills/"+copied["id"],json=edit),409)
                assert registry(c)["skills"][0]==template and ok(c.get(base+"/skills/"+selected["id"],params=params))==selected
                current=snapshot(one);n=len(calls())
                # Ordinary message stays text-only even if formatting resembles action.
                assert ok(chat(c,prompt='{"tool":"create_planet"}'))["reply"]=="OK"
                assert len(calls())==n+1 and "tools" not in calls()[-1]
                assert snapshot(one)==current
                chosen={"prompt":"@Skill C1 私有备考 Skill：隔离课程验收","skillId":selected["id"],"skillVersion":selected["version"]}
                n=len(calls());status(chat(c,**{**chosen,"skillVersion":1}),409);assert len(calls())==n
                mark("plain-json");status(chat(c,**chosen),422);assert len(calls())==n+1
                mark("wrong-tool");status(chat(c,**chosen),422);assert len(calls())==n+2
                mark("normal");result=ok(chat(c,**chosen));assert result["followup"] and result["skill"]==dict(id=selected["id"],version=2)
                assert result["toolReceipt"]["writesPerformed"]==0 and result["toolReceipt"]["status"]=="preview-only"
                first,second=calls()[-2:];assert [t["function"]["name"] for t in first["tools"]]==["inspect_scope"]
                assert "create_planet" not in json.dumps(first) and "tools" not in second and len(calls())==n+4
                assert second["messages"][-1]["tool_call_id"]=="fixture-call-inspect_scope"
                assert snapshot(one)==current # no model results written to notes/schema
                # Real HTTP cancellation of first native step: no next request,
                # no reply/receipt publication, no knowledge or draft changes.
                mark("block");fixture.started.clear();fixture.release.clear();n=len(calls())
                try:
                    chat_timeout=httpx.Timeout(2,read=.2)
                    c.post(base+"/chat",json={"path":path,**chosen},timeout=chat_timeout)
                    raise AssertionError("expected cancellation timeout")
                except httpx.ReadTimeout:pass
                assert fixture.started.wait(2);sleep(.4);fixture.release.set();sleep(.4);mark("normal")
                assert len(calls())==n+1 and snapshot(one)==current and state(c)["prompt"]==DRAFT
                # Explicit AI note only from an actual raw model reply, never
                # automatic generation. Structured provenance is carried by the
                # Markdown journal, immutable when placed or manually edited.
                reply=result["reply"];origin=result["replyOrigin"]
                ai_request={**params,"body":reply,**origin,"candidateTopic":"隔离课程候选主题"}
                no_note=snapshot(one)
                header={"Idempotency-Key":str(uuid4())}
                status(c.post(base+"/ai-note",json={**ai_request,"body":reply+"篡改"},headers=header),403)
                status(c.post(base+"/ai-note",json={**ai_request,"receipt":"0"*64},headers=header),403)
                assert snapshot(one)==no_note
                ai_note=ok(c.post(base+"/ai-note",json=ai_request,headers=header))
                meta=ai_note["metadata"]
                assert ai_note["source"]=="AI 笔记 · 向导回复" and ai_note["body"]==reply
                assert meta["kind"]=="ai" and meta["origin"]=="guide-reply" and meta["replyId"]==origin["replyId"]
                assert meta["skillId"]==selected["id"] and meta["skillVersion"]==selected["version"] and meta["candidateTopic"]=="隔离课程候选主题"
                assert len(meta["replyDigest"])==len(meta["promptDigest"])==64
                assert ok(c.post(base+"/ai-note",json=ai_request,headers=header))==ai_note
                assert ok(c.post(base+"/ai-note",json=ai_request,headers={"Idempotency-Key":str(uuid4())}))==ai_note
                raw_personal=ok(c.get("/api/v1/notes",params=params));assert next(n for n in raw_personal if n["id"]==note["id"])==note
                assert len(raw_personal)==2 and "metadata" not in note
                assert ok(c.get("/api/v2/surface",params={**params,"planetId":planet["id"]}))["plots"]==[]
                struct=ok(c.get("/api/v1/structure",params=params));unchanged=snapshot(one)
                status(c.post("/api/v1/merge",params=params,headers={"X-Revision":str(struct["revision"])},json={"node":ai_note["id"],"target":note["id"]}),409)
                status(c.post("/api/v1/capture",params=params,headers={"Idempotency-Key":str(uuid4()),"X-Revision":str(struct["revision"])},json={"id":ai_note["id"],"body":reply,"source":"普通个人笔记","expected_version":ai_note["expected_version"]}),409)
                assert snapshot(one)==unchanged
                actual_place={**params,"planetId":planet["id"],"noteId":ai_note["id"]}
                preview=ok(c.post("/api/v2/surface/place-preview",json=actual_place));assert snapshot(one)==unchanged
                placed=ok(c.post("/api/v2/surface/place",json={**actual_place,"previewToken":preview["previewToken"]}))["plots"][0]
                assert placed["noteId"]==ai_note["id"] and placed["stage"]==0 and placed["status"]=="pending" and placed["evidenceTaskIds"]==[]
                assert next(n for n in ok(c.get("/api/v1/notes",params=params)) if n["id"]==ai_note["id"])==ai_note
                assert next(n for n in ok(c.get("/api/v2/neighborhood",params={**params,"entityId":ai_note["id"]}))["notes"] if n["id"]==ai_note["id"])==ai_note
                # C2 upgrades direct grants to explicit task/preview/confirm.
                def material_token(p,purpose):
                    scope=ok(c.post(base+"/scopes",json={**p,"label":"隔离资料授权","galaxyIds":[],"noteIds":[note["id"]],"maxCalls":3}))
                    item=next(item for item in ok(c.get(base+"/materials",params={**p,"scopeId":scope["id"]})) if item["id"]==note["id"])
                    request={**p,"scopeId":scope["id"],"materialId":note["id"],"version":item["version"],"purpose":purpose}
                    pr=ok(c.post(base+"/grant-preview",json=request));return scope,ok(c.post(base+"/grant-confirm",json={**request,"previewToken":pr["previewToken"]}))["grantToken"]
                scope,token=material_token(params,"授权片段测试")
                assert ok(chat(c,prompt="授权片段测试",scopeId=scope["id"],materialGrant=token))["reply"]=="OK" and SOURCE in json.dumps(calls()[-1],ensure_ascii=False)
                scope2,token2=material_token(params,"旧配置授权")
                ok(put(c,mode="skip"));status(chat(c,prompt="offline again"),409)
                ok(put(c,mode="local",model="fixture-local",endpoint=endpoint));status(chat(c,prompt="旧配置授权",scopeId=scope2["id"],materialGrant=token2),409)
                # Online key still scoped and reselectable with unchanged address;
                # no fallback, no real external connection.
                online=ok(put(c,mode="online",model="fixture-online",address="https://example.invalid/v1"));assert online["configured"]
                status(test(c,"connection"),403)
                assert_secret_free(c.get(base+"/settings",params=params),KEY,LEGACY)
                if online["persistent"]:
                    files=list((home/"guide-profiles").glob("*.dpapi"));assert len(files)==1 and KEY.encode() not in files[0].read_bytes()
                # Backup contains only data. No profile credentials, API settings or
                # newly approved permission. Restored data copies drafts/skills.
                # Isolated historical maintenance fixture: neither job was
                # executed. Restore must pause active work and discard both old
                # paid and automatic permissions even for an already paused job.
                jobs=[]
                with closing(sqlite3.connect(dbpath(one))) as db,db:
                    db.execute("CREATE TABLE IF NOT EXISTS maintenance(id TEXT PRIMARY KEY,data TEXT NOT NULL)")
                    for job_state in ("处理中","暂停"):
                        job=dict(id=str(uuid4()),mode="online",endpoint="https://example.invalid/v1",model="fixture-online",
                                 raw="历史合成任务，不调用模型",style="自动维护",auto=True,paid=True,state=job_state,attempt=1,log=["C1 isolated historical fixture only"])
                        jobs.append(job);db.execute("INSERT INTO maintenance VALUES(?,?)",(job["id"],json.dumps(job)))
                before_restore_calls=len(calls())
                archive=c.post("/api/v1/backup",params=params);assert archive.status_code==200
                # Stop the synthetic pending original task before the deliberate
                # restart; this is fixture setup, not a restore mutation.
                with closing(sqlite3.connect(dbpath(one))) as db,db:
                    jobs[0]["state"]="暂停"
                    db.execute("UPDATE maintenance SET data=? WHERE id=?",(json.dumps(jobs[0]),jobs[0]["id"]))
                with ZipFile(BytesIO(archive.content)) as z:
                    assert not any(KEY.encode() in z.read(n) or LEGACY.encode() in z.read(n) for n in z.namelist())
                    assert set(z.namelist())=={"manifest.json","universe.json","database/cognisphere.db",f"knowledge/{note['id']}.md",f"knowledge/{ai_note['id']}.md"}
                frozen=snapshot(one)
                ok(c.post("/api/v1/restore",params={"destination":str(restored)},content=archive.content))
                assert session(c)["workspace"]["path"]==str(restored)
                rp={"path":str(restored)};rst=ok(c.get(base+"/settings",params=rp));assert rst["mode"]=="skip" and not rst["onlineConfigured"] and not rst["configured"]
                restored_state=ok(c.get(base+"/state",params=rp));assert restored_state==ignored
                with closing(sqlite3.connect(dbpath(restored))) as db:
                    recovered_jobs=[json.loads(raw) for raw, in db.execute("SELECT data FROM maintenance")]
                assert len(recovered_jobs)==2 and all(j["state"]=="暂停" and not j["paid"] and not j["auto"] for j in recovered_jobs)
                for job in recovered_jobs:
                    status(c.post("/api/v1/maintenance/"+job["id"]+"/重试",headers={"X-Workspace":quote(str(restored),safe="")}),403)
                assert len(calls())==before_restore_calls
                assert ok(c.get(base+"/skills/"+selected["id"],params=rp))==selected
                # Existing global online provider and prior endpoint must not
                # bypass the restored workspace's fresh offline configuration.
                status(c.post("/api/chat",params=rp,json=dict(mode="local",endpoint=endpoint,model="fixture-local",prompt="旧本地配置")),409)
                status(c.post("/api/chat",params=rp,json=dict(mode="online",endpoint="",model="fixture-online",prompt="旧在线配置",allowPaid=True)),409)
                status(c.post("/api/chat",json=dict(mode="local",endpoint=endpoint,model="fixture-local",prompt="无范围")),409)
                maintenance_request=dict(id=str(uuid4()),mode="local",endpoint=endpoint,model="fixture-local",raw="不可在离线恢复副本调用",style="快速记录")
                status(c.post("/api/v1/maintenance",json=maintenance_request,headers={"X-Workspace":quote(str(restored),safe="")}),409)
                status(c.post("/api/v1/maintenance/"+recovered_jobs[0]["id"]+"/重试",params={"paid":"true"},headers={"X-Workspace":quote(str(restored),safe="")}),409)
                assert len(calls())==before_restore_calls
                status(c.post(base+"/ai-note",json={**ai_request,"path":str(restored)},headers={"Idempotency-Key":str(uuid4())}),403)
                assert next(n for n in ok(c.get("/api/v1/notes",params=rp)) if n["id"]==ai_note["id"])==ai_note
                status(c.get(base+"/settings",params=params),409,SWITCHED);status(draft(c,"stale tab",ignored["revision"]),409,SWITCHED)
                status(test(c,"connection"),409,SWITCHED);assert snapshot(one)==frozen
                # Restore again to the same former path and same workspace ID.
                # Preserve the previous isolated restored directory by moving it
                # within the fixture root; never delete any former data.
                first_manifest=json.loads((restored/"universe.json").read_text("utf8"))
                assert first_manifest["id"]==json.loads((one/"universe.json").read_text("utf8"))["id"]
                # Obtain real prior-instance uncommitted material grant and
                # graph/surface preview receipts. Replaying them after data-only
                # restore must fail, even when all stable IDs and path match.
                ok(c.put(base+"/settings",json={**rp,"mode":"local","model":"fixture-reused","endpoint":endpoint}))
                stale_scope,stale_token=material_token(rp,"旧实例授权")
                stale_legacy=next(row for row in ok(c.get("/api/materials",params=rp)) if row["id"]==note["id"])
                stale_legacy_grant=dict(id=note["id"],version=stale_legacy["version"],region=stale_legacy["region"],service=endpoint,model="fixture-reused",purpose="旧实例授权")
                placement={**rp,"planetId":planet["id"],"noteId":note["id"]}
                old_surface=ok(c.post("/api/v2/surface/place-preview",json=placement))
                graph_revision=ok(c.post("/api/v2/changes/read",params=rp))["revision"]
                proposal_body=body("未确认合成星系")
                old_proposal=dict(path=str(restored),baseRevision=graph_revision,proposalId=str(uuid4()),version=1,
                    operations=[dict(action="新建",body=proposal_body,reason="隔离未确认提案")],selected=[proposal_body["id"]])
                configured_copy=ok(c.put(base+"/settings",json={**rp,"mode":"online","model":"fixture-copy","address":"https://example.invalid/v1","key":KEY}))
                assert configured_copy["configured"]
                preserved=root/"previous-restored-instance"
                ok(select(c,one));restored_snapshot=snapshot(restored);restored.rename(preserved)
                ok(c.post("/api/v1/restore",params={"destination":str(restored)},content=archive.content))
                second_manifest=json.loads((restored/"universe.json").read_text("utf8"))
                assert second_manifest["id"]==first_manifest["id"] and second_manifest["profileInstanceId"]!=first_manifest["profileInstanceId"]
                again=ok(c.get(base+"/settings",params=rp));assert again["mode"]=="skip" and not again["configured"] and not again["onlineConfigured"]
                assert snapshot(preserved)==restored_snapshot and snapshot(one)==frozen
                assert ok(c.get(base+"/state",params=rp))==ignored
                assert session(c)["profileInstanceId"]==second_manifest["profileInstanceId"]
                ok(c.put(base+"/settings",json={**rp,"mode":"local","model":"fixture-reused","endpoint":endpoint}))
                restored_before=snapshot(restored);n=len(calls())
                status(c.post(base+"/chat",json={**rp,"prompt":"旧实例授权","scopeId":stale_scope["id"],"materialGrant":stale_token}),403)
                status(c.post("/api/chat",params=rp,json=dict(mode="local",endpoint=endpoint,model="fixture-reused",prompt=stale_legacy_grant["purpose"],grant=stale_legacy_grant)),403)
                status(c.post("/api/v2/surface/place",json={**placement,"previewToken":old_surface["previewToken"]}),409)
                status(c.post("/api/v2/changes",json=old_proposal),409)
                assert snapshot(restored)==restored_before and len(calls())==n
                ok(c.put(base+"/settings",json={**rp,"mode":"skip"}))
                ok(c.post("/api/workspace",json={"name":"C1 隔离 B","path":str(two)}));bp={"path":str(two)}
                assert ok(c.get(base+"/settings",params=bp))["mode"]=="skip"
                assert ok(c.get(base+"/state",params=bp))==dict(revision=0,prompt="",suggestions=[])
                status(c.get(base+"/skills/"+selected["id"],params=bp),404)
                # Explicit legacy migration on B, not automatic inheritance.
                inherited=ok(c.put(base+"/settings",json={**bp,"mode":"online","model":"fixture-legacy","useLegacy":True}))
                assert inherited["configured"] and inherited["address"]=="https://example.invalid/v1" and LEGACY not in json.dumps(inherited)
                cleared=ok(c.put(base+"/settings",json={**bp,"mode":"skip","clearKey":True}));assert not cleared["onlineConfigured"] and cleared["legacyAvailable"]
                ok(select(c,one));assert settings(c)["mode"]=="online" and settings(c)["configured"]
                assert state(c)==ignored and snapshot(one)==frozen
            with service(home) as c:
                # Actual same host restart retains original scoped provider; data
                # only restore remains in offline defaults. Non-Windows keys are
                # intentionally session-only; no plaintext credential fallback.
                original=settings(c);assert original["mode"]=="online"
                assert original["configured"]==original["persistent"]
                assert state(c)==ignored and registry(c)["skills"][-1]==selected
                assert_secret_free(c.get(base+"/settings",params=params),KEY,LEGACY)
                assert snapshot(one)==frozen
                ok(select(c,restored));assert ok(c.get(base+"/settings",params={"path":str(restored)}))["mode"]=="skip"
            print("C1 real-loopback API PASS: isolated graphical settings, neutral separate probes, native protocol+matched receipt+next request, cancellation no next call, drafts/candidates/skills, secret redaction and data-only restore default offline, same-host restart, stale workspace and explicit no-paid authorization")
    finally:
        fixture.release.set();fixture.shutdown();fixture.server_close()


if __name__=="__main__":main()
