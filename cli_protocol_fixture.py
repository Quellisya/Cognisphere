"""Offline test peer. Run only as a subprocess of test_cli_runner."""
import http.client
import json
import os
import sys
import time
from urllib.parse import urlsplit


def main():
    argv = sys.argv[1:]
    mode, args = json.loads(os.environ["FIXTURE"])
    token = os.environ["SKY_MCP_TOKEN"]
    assert token not in str(argv)
    assert not os.listdir() and "OPENAI_API_KEY" not in os.environ
    prompt = sys.stdin.buffer.read().decode()
    codex = argv[0] == "exec"
    if codex:
        assert "--json" in argv and "read-only" in argv and "--ignore-user-config" in argv
        assert "shell_tool" in argv and "拓展CSAPP知识" in prompt
        url = next(a.split('"')[1] for a in argv if a.startswith("mcp_servers.sky.url="))
        names = ["knowledge_query", "knowledge_expand"]
        final = dict(type="turn.completed", usage=dict(input_tokens=23, output_tokens=11))
    else:
        assert "--strict-mcp-config" in argv and argv[argv.index("--tools")+1] == ""
        assert "stream-json" in argv and "创建CNN星球" in prompt
        config = json.loads(argv[argv.index("--mcp-config")+1])["mcpServers"]["sky"]
        assert os.path.expandvars(config["headers"]["Authorization"]) == "Bearer "+token
        url = config["url"]
        names = ["universe_list", "universe_draft_create"]
        final = dict(type="result", subtype="success", is_error=False, total_cost_usd=.02)
    endpoint = urlsplit(url)
    assert endpoint.hostname == "127.0.0.1"

    def rpc(uid, method, params, auth=token, expected=200):
        con = http.client.HTTPConnection(endpoint.hostname, endpoint.port, timeout=3)
        con.request("POST", endpoint.path, json.dumps(dict(jsonrpc="2.0", id=uid, method=method,
                    params=params)), {"Authorization": "Bearer "+auth, "Content-Type": "application/json"})
        response = con.getresponse()
        assert response.status == expected
        body = response.read()
        con.close()
        if expected == 200:
            return json.loads(body)["result"]

    print("sensitive-fixture-stderr", file=sys.stderr)
    if mode == "sleep":
        time.sleep(15)
    if mode == "exit":
        sys.exit(3)
    if mode == "invalid":
        print("sensitive")
        return
    if mode != "forged":
        rpc(0, "tools/list", {}, auth="bad", expected=403)
        rpc(1, "initialize", dict(protocolVersion="2025-06-18"))
        tools = rpc(2, "tools/list", {})["tools"]
        assert [tool["name"] for tool in tools][:2] == names
        rpc(3, "tools/call", dict(name="shell"), expected=400)
        rpc(4, "tools/call", dict(name="proposal_commit"), expected=400)
        rpc(5, "tools/call", dict(name=names[0], arguments={}))
        if "knowledge_graph_list" in [tool["name"] for tool in tools]:
            page=rpc(31,"tools/call",dict(name="knowledge_graph_list",arguments={"goal":args["goal"],"nodeLimit":1}))
            if mode == "incremental":
                graphs=json.loads(page["content"][0]["text"])["results"]
                assert len(graphs)==1 and graphs[0]["version"]==1
                previous=graphs[0]
                args.update(graphId=previous["graphId"],version=previous["version"],focus=[previous["nodes"][0]["id"]])
                args["expansion"]["nodes"][1]["title"]="RAM"
                args["expansion"]["edges"][0]["targetTitle"]="RAM"
        original = rpc(6, "tools/call", dict(name=names[1], arguments=args))
        if mode == "pause_after":
            time.sleep(10)
        if mode == "repeat":
            assert rpc(6, "tools/call", dict(name=names[1], arguments=args)) == original
            rpc(6, "tools/call", dict(name=names[0], arguments={}), expected=400)
            assert rpc(7, "tools/call", dict(name=names[1], arguments=args)) == original
    print(json.dumps(dict(type="assistant" if not codex else "item.completed",
                          item=dict(type="agent_message", text="sensitive: tool_result"))))
    print(json.dumps(final))


if __name__ == "__main__":
    main()
