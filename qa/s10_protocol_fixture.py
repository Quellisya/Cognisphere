"""S10 independent synthetic protocol-only fixtures, no live provider.

Adapters under test invoke this owned loopback in integration tests. It does
not know production tool schemas before owner freezes them; each actual test
supplies explicit expected tool+arguments and scripted response. Unexpected
requests fail closed. No user credentials or product writes in this fixture.
"""
from collections import deque
from contextlib import contextmanager
from hashlib import sha256
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread,Event,Lock
from dataclasses import dataclass,field
from typing import Any
import json

@dataclass
class Exchange:
    role: str
    tool: str|None = None
    args: dict|None = None
    reply: str|dict|None = None
    require_contains: tuple[str,...] = ()
    deny_contains: tuple[str,...] = ()
    require_tool_result: bool = False
    delay: bool = False
    status: int = 200
    completion_tokens: int = 23
    prompt_tokens: int = 17

@dataclass
class Transcript:
    lock: Lock = field(default_factory=Lock)
    exchanges: deque = field(default_factory=deque)
    calls: list[dict[str,Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    started: Event = field(default_factory=Event)
    release: Event = field(default_factory=Event)
    expected_model: str = "S10-owned-synthetic"
    # Only this specifically synthetic dummy credential is accepted if a test
    # explicitly models an online-compatible dry-run.
    dummy_authorization: str|None = None
    def append(self,*items):
        with self.lock:self.exchanges.extend(items)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        t=self.server.trace
        try:
            if self.path!="/v1/chat/completions":
                raise ValueError("unexpected synthetic path")
            auth=self.headers.get("Authorization")
            if auth is not None and auth!=t.dummy_authorization:
                raise ValueError("unexpected authorization; never accept real credentials")
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=2_000_000:raise ValueError("invalid synthetic request size")
            data=json.loads(self.rfile.read(n))
            assert data["model"]==t.expected_model
            messages=data["messages"]
            assert isinstance(messages,list) and messages
            wire=json.dumps(messages,ensure_ascii=False,sort_keys=True)
            names=[x["function"]["name"] for x in data.get("tools",[])]
            with t.lock:
                if not t.exchanges:raise ValueError("unexpected provider call")
                x=t.exchanges.popleft()
                ids=[m.get("tool_call_id") for m in messages if m.get("role")=="tool"]
                t.calls.append({"number":len(t.calls)+1,"tools":names,"lastRole":messages[-1]["role"],"chars":len(wire),
                                "messagesDigest":sha256(wire.encode()).hexdigest(),"toolResultIds":ids,
                                "model":data.get("model"),"authorizationPresent":auth is not None})
            assert messages[-1]["role"]==x.role,(messages[-1]["role"],x.role)
            assert all(marker in wire for marker in x.require_contains),"missing expected synthetic marker"
            assert not any(marker in wire for marker in x.deny_contains),"unauthorized synthetic data reached fixture"
            if x.require_tool_result:assert ids and messages[-1]["role"]=="tool"
            if x.delay:
                t.started.set()
                if not t.release.wait(10):raise TimeoutError("owned fixture wait timed out")
            if x.status!=200:
                self.send_error(x.status);return
            if x.tool:
                assert x.tool in names and isinstance(x.args,dict)
                msg={"tool_calls":[{"id":"s10-fixture-tool-"+str(len(t.calls)),"type":"function",
                                    "function":{"name":x.tool,"arguments":json.dumps(x.args,ensure_ascii=False)}}]}
            else:
                msg={"content":json.dumps(x.reply,ensure_ascii=False) if isinstance(x.reply,dict) else str(x.reply or "")}
            payload={"choices":[{"message":msg}],"usage":{"prompt_tokens":x.prompt_tokens,
                     "completion_tokens":x.completion_tokens,"total_tokens":x.prompt_tokens+x.completion_tokens}}
            raw=json.dumps(payload,ensure_ascii=False).encode()
            self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(raw)));self.end_headers()
            self.wfile.write(raw)
        except (BrokenPipeError,ConnectionResetError):
            # Expected when owned caller cancels; still counts provider call.
            return
        except Exception as exc:
            with t.lock:t.errors.append(type(exc).__name__+":"+str(exc))
            self.send_error(422)

@contextmanager
def provider(*items,model="S10-owned-synthetic",dummy_authorization=None):
    trace=Transcript(expected_model=model,dummy_authorization=dummy_authorization);trace.append(*items)
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        server.trace=trace;thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:yield trace,"http://127.0.0.1:"+str(server.server_port)+"/v1"
        finally:trace.release.set();server.shutdown();thread.join(5)

# Explicit test-only concept material. Do NOT use these as mock backend results.
CNN_DRAFT={
    "goal":"CNN architecture and implementation study",
    "domain":"CNN",
    "topics":["Convolution","Kernel and channel","Stride and padding","Receptive field","Pooling","Training and inference"],
    "relationshipKinds":["包含","先修","应用","类比","对比","相关"],
    "links":[["CNN","Convolution","包含"],["Kernel and channel","Convolution","先修"],
             ["Convolution","Receptive field","应用"],["Stride and padding","Pooling","对比"],
             ["Convolution","Pooling","相关"],["Receptive field","Kernel and channel","类比"]],
    "route":["Kernel and channel","Convolution","Stride and padding","Receptive field","Pooling","Training and inference"],
    "source":"S10 synthetic model candidate, not evidence of mastery",
}
CSAPP_FOCUS={"goal":"CSAPP cache exploration","focusTitle":"Cache locality","newTitle":"Cache conflict and associativity",
             "source":"S10 synthetic candidate only","uncertainty":"unverified"}
GRADE_OK={"score":4,"confidence":"high","critical_error":False,"sufficient":True,"reason":"Synthetic protocol assessment only"}
GRADE_PARTIAL={"score":2,"confidence":"high","critical_error":False,"sufficient":True,"reason":"Synthetic partial criterion"}
GRADE_CRITICAL={"score":0,"confidence":"high","critical_error":True,"sufficient":True,"reason":"Synthetic failed criterion"}
GRADE_UNSUPPORTED={"score":"unverified","confidence":"unknown","critical_error":False,"sufficient":False,"reason":"Deliberately invalid fixture"}

