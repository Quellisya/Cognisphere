"""Task-local stateless Streamable HTTP MCP, JSON responses only."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
import threading

from c3_changes import Strict, digest
from cli_domain import SCHEMAS


class Body(Strict):
    id: str
    kind: str
    parentId: str | None
    name: str | None = None


class Knowledge(Strict):
    noteId: str
    version: str
    title: str | None = None


class Page(Strict):
    total: int
    nextOffset: int | None


class UniversePage(Page):
    results: list[Body]


class KnowledgePage(Page):
    results: list[Knowledge]


class Node(Strict):
    id: str
    title: str | None = None


class GraphReceipt(Strict):
    graphId: str
    version: int
    nodes: list[Node]
    nodeCount: int
    edgeCount: int


class GraphSummary(GraphReceipt):
    goal: str | None = None
    nextNodeOffset: int | None


class GraphPage(Page):
    results: list[GraphSummary]


class PreviewReceipt(Strict):
    proposalId: str
    version: int
    status: str
    blocked: bool
    selectedCount: int
    remainingCount: int


class Verification(Strict):
    id: str
    criterionCount: int
    qualifiedCriteria: int
    remainingCriteria: int
    currentQuestionPending: bool


class Evidence(Strict):
    plotId: str
    knowledgeId: str
    planetId: str
    state: str
    qualifiedTaskCount: int | None
    remainingIndependentTasks: int | None
    verificationTaskCount: int
    nextAction: str
    verificationTasks: list[Verification]
    name: str | None = None


OUTPUTS = {
    "universe.list": UniversePage,
    "knowledge.query": KnowledgePage,
    "knowledge.expand": GraphReceipt,
    "knowledge.graph.list": GraphPage,
    "universe.draft.create": PreviewReceipt,
    "proposal.preview": PreviewReceipt,
    "learning.evidence.verify": Evidence,
}


VERSIONS = ("2025-03-26", "2025-06-18", "2025-11-25")


@contextmanager
def bridge(names, call, *, input_schemas=None, output_schemas=None):
    inputs = SCHEMAS if input_schemas is None else input_schemas
    outputs = OUTPUTS if output_schemas is None else output_schemas
    if not set(names) <= inputs.keys() or not set(names) <= outputs.keys():
        raise ValueError("Tool schema unavailable")
    token = secrets.token_urlsafe(32)
    tools = {name.replace(".", "_"): name for name in names}
    seen = {}
    calls = 0
    serial = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(2)

        def do_GET(self):
            self.send_error(405)

        def do_POST(self):
            nonlocal calls
            if (self.path != "/mcp" or self.headers.get("Origin") is not None
                    or self.headers.get("Host") != address or self.headers.get("Transfer-Encoding")
                    or not secrets.compare_digest(self.headers.get("Authorization", "").encode(),
                                                   ("Bearer " + token).encode())):
                return self.send_error(403)
            try:
                size = int(self.headers["Content-Length"])
                if not 0 < size <= 131072:
                    raise ValueError()
                req = json.loads(self.rfile.read(size))
                if req["jsonrpc"] != "2.0":
                    raise ValueError()
                method = req["method"]
                if method == "notifications/initialized":
                    self.send_response(202)
                    self.end_headers()
                    return
                uid = req["id"]
                if type(uid) not in (str, int) or len(str(uid)) > 128:
                    raise ValueError()
                params = req.get("params", {})
                if method == "initialize":
                    v = params["protocolVersion"]
                    result = dict(protocolVersion=v if v in VERSIONS else VERSIONS[-1],
                                  capabilities=dict(tools={}), serverInfo=dict(name="sky", version="1"))
                elif method == "tools/list":
                    result = dict(tools=[dict(name=wire, description=name,
                                       inputSchema=inputs[name].model_json_schema(),
                                       outputSchema=outputs[name].model_json_schema())
                                         for wire, name in tools.items()])
                elif method == "ping":
                    result = {}
                elif method == "tools/call":
                    with serial:
                        calls += 1
                        fingerprint = digest(params)
                        if calls > 100 or seen.setdefault(uid, fingerprint) != fingerprint:
                            raise ValueError()
                        name = tools.get(params["name"])
                        if not name:
                            raise ValueError()
                        data = call(name, params.get("arguments", {}))
                    result = dict(content=[dict(type="text", text=json.dumps(data, ensure_ascii=False))],
                                  structuredContent=data, isError=False)
                else:
                    return self.reply(dict(jsonrpc="2.0", id=uid,
                                           error=dict(code=-32601, message="Unsupported method")))
                self.reply(dict(jsonrpc="2.0", id=uid, result=result))
            except (TypeError, KeyError, ValueError, AttributeError, RecursionError):
                self.send_error(400)
            except Exception:
                self.send_error(409)

        def reply(self, data):
            body = json.dumps(data).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        address = "127.0.0.1:" + str(server.server_port)
        server.handle_error = lambda *_: None
        thread = threading.Thread(target=server.serve_forever, args=(.03,), daemon=True)
        thread.start()
        try:
            yield "http://" + address + "/mcp", token
        finally:
            server.shutdown()
            thread.join()
