"""Independent f81cda2 real-child MCP protocol peer, never an actual CLI.

Run only via the trusted adapter isolation test seam. The runner constructs
the actual Codex/Claude argv and task-local MCP endpoint; this child consumes
stdin, calls that real bridge with actual JSON-RPC, and sends provider-shaped
NDJSON events. Product tool execution and receipts happen on the host only.
No user credentials or direct product filesystem/database mutation.
"""
from __future__ import annotations
import http.client,json,os,sys,time
from pathlib import Path
from urllib.parse import urlsplit

def emit(event,fragmented=False):
    line=json.dumps(event,ensure_ascii=False,separators=(",",":"))+"\n"
    if fragmented:
        cut=len(line)//2;sys.stdout.write(line[:cut]);sys.stdout.flush();time.sleep(.05);sys.stdout.write(line[cut:]);sys.stdout.flush()
    else:sys.stdout.write(line);sys.stdout.flush()

def main():
    case=json.loads(os.environ["S10_QA_CASE"])
    argv=sys.argv[1:];cwd=Path.cwd()
    assert cwd.name.startswith("sky-task-") and not list(cwd.iterdir())
    assert not any(os.environ.get(k) for k in ("OPENAI_API_KEY","ANTHROPIC_API_KEY","DEEPSEEK_API_KEY","COGNISPHERE_HOME"))
    token=os.environ["SKY_MCP_TOKEN"];assert token not in str(argv)
    provider=case["provider"];prompt=sys.stdin.buffer.read(16_001).decode("utf8")
    assert case["intent"] in prompt and len(prompt)<16000
    # Verify actual noninteractive, least-authority command contract. No actual
    # executable invocation happens inside the test peer.
    if provider=="codex":
        assert argv[0]=="exec" and all(x in argv for x in ("--json","--ephemeral","--ignore-user-config","--ignore-rules","--sandbox","read-only","--no-subagents","--web-search","disabled","--skip-git-repo-check"))
        for feature in ("shell_tool","unified_exec","hooks","plugins","multi_agent","incremental_exec_tools"):
            assert any(argv[i]=="--disable" and argv[i+1]==feature for i in range(len(argv)-1))
        url=next(x.split('"')[1] for x in argv if x.startswith("mcp_servers.sky.url="))
        assert 'mcp_servers.sky.bearer_token_env_var="SKY_MCP_TOKEN"' in argv
        complete={"type":"turn.completed","usage":{"input_tokens":31,"output_tokens":19}}
        progress={"type":"item.completed","item":{"type":"agent_message","text":"synthetic non-authoritative text"}}
    elif provider=="claude":
        assert argv[0]=="-p" and all(x in argv for x in ("--strict-mcp-config","--no-session-persistence","--disable-slash-commands","--permission-mode","dontAsk","--output-format","stream-json"))
        assert argv[argv.index("--tools")+1]=="" and argv[argv.index("--setting-sources")+1]==""
        cfg=json.loads(argv[argv.index("--mcp-config")+1])["mcpServers"]["sky"]
        assert cfg["headers"]["Authorization"]=="Bearer ${SKY_MCP_TOKEN}" and cfg["type"]=="http"
        url=cfg["url"];assert set(argv[argv.index("--allowedTools")+1].split(","))=={"mcp__sky__"+n.replace(".","_") for n in case["allowedTools"]}
        complete={"type":"result","subtype":"success","is_error":False,"total_cost_usd":0.0}
        progress={"type":"assistant","message":{"role":"assistant","content":[{"type":"text","text":"synthetic non-authoritative text"}]}}
    else:raise ValueError("not an approved fixture adapter")
    endpoint=urlsplit(url)
    assert endpoint.scheme=="http" and endpoint.hostname=="127.0.0.1" and endpoint.path=="/mcp" and endpoint.port
    def rpc(uid,method,params,auth=token,expected=(200,),extra=None):
        con=http.client.HTTPConnection(endpoint.hostname,endpoint.port,timeout=5)
        try:
            req={"jsonrpc":"2.0","id":uid,"method":method,"params":params}
            headers={"Authorization":"Bearer "+auth,"Content-Type":"application/json"}
            headers.update(extra or {})
            con.request("POST",endpoint.path,json.dumps(req,ensure_ascii=True),headers)
            response=con.getresponse();raw=response.read(131_073);assert response.status in expected,(response.status,expected)
            if response.status==200:
                data=json.loads(raw);assert data["id"]==uid and "result" in data
                return data["result"]
            return None
        finally:con.close()
    mode=case.get("mode","normal")
    # Output content can resemble provider success but never substitutes the
    # actual bridge receipts. Secret-shaped stderr is intentionally discarded.
    sys.stderr.write("S10 fixture secret:"+token+"\n");sys.stderr.flush()
    if mode=="sleep":time.sleep(case.get("delay",10));return 0
    if mode=="exit":return 7
    if mode=="malformed":sys.stdout.write("{malformed\n");sys.stdout.flush();return 0
    if mode=="forged":emit(progress,True);emit(complete);return 0
    rpc(0,"tools/list",{},auth="invalid-token",expected=(403,))
    rpc(1,"tools/list",{},extra={"Origin":"http://invalid.example"},expected=(403,))
    init=rpc(2,"initialize",{"protocolVersion":"2025-06-18"})
    assert init["protocolVersion"]=="2025-06-18"
    listed=rpc(3,"tools/list",{})["tools"]
    assert {row["name"] for row in listed}=={n.replace(".","_") for n in case["allowedTools"]}
    assert all("inputSchema" in row and "outputSchema" in row for row in listed)
    # Unregistered destructive tool and shell must be rejected at MCP boundary.
    rpc(4,"tools/call",{"name":"proposal_commit","arguments":{}},expected=(400,))
    rpc(5,"tools/call",{"name":"shell","arguments":{}},expected=(400,))
    emit(progress,True)
    for k,step in enumerate(case.get("calls",[]),start=10):
        name=step["tool"].replace(".","_")
        assert step["tool"] in case["allowedTools"]
        if step.get("delayBefore"):time.sleep(step["delayBefore"])
        if step.get("incremental"):
            previous=rpc(7,"tools/call",{"name":"knowledge_graph_list","arguments":{"goal":step["args"]["goal"],"nodeLimit":1}})["structuredContent"]["results"][0]
            assert previous["version"]==1 and len(previous["nodes"])==1 and "title" in previous["nodes"][0]
            step["args"].update(graphId=previous["graphId"],version=previous["version"],focus=[previous["nodes"][0]["id"]])
        result=rpc(k,"tools/call",{"name":name,"arguments":step.get("args",{})},expected=tuple(step.get("expected",[200])))
        if result is None:
            continue
        assert result["isError"] is False
        payload=result["structuredContent"]
        assert json.loads(result["content"][0]["text"])==payload
        serialized=json.dumps(payload,ensure_ascii=False)
        assert not any(marker in serialized for marker in case.get("denyPayloadMarkers",[]))
        assert all(field in payload for field in step.get("requireFields",[]))
        if step.get("sameRequestReplay"):
            rpc(k,"tools/call",{"name":name,"arguments":step.get("args",{})},expected=(400,))
        if step.get("expectEmptyResult"):assert payload.get("results")==[]
    emit(complete)
    return 0
if __name__=="__main__":raise SystemExit(main())


