"""E3 independent owned native HTTP peer.

A dynamic binding must be echoed to validate a real request. No production
handler is stubbed. Scripts prescribe expected phase/score/question and
absence of unrelated data; provider returns native tool_calls, not a write.
"""
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Event,Lock,Thread
import json

MODEL="E4-owned-synthetic"
TOOL="submit_evaluation_result"
UNAUTHORIZED="E4_UNRELATED_PRIVATE_NOTE_DO_NOT_SEND"

@dataclass
class Expected:
    kind:str
    result:object
    contains:tuple=()
    bad_binding:bool=False
    delay:bool=False
    status:int=200

class Peer(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_POST(self):
        t=self.server
        try:
            assert self.path=="/v1/chat/completions" and self.headers.get("Authorization") is None
            req=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert req["model"]==MODEL
            wire=json.dumps(req,ensure_ascii=False)
            assert UNAUTHORIZED not in wire and "E4_OUTSIDE_AUTHORIZED_SPAN_DO_NOT_SEND" not in wire
            tools=req["tools"];assert len(tools)==1
            name=tools[0]["function"]["name"]
            with t.mutex:
                item=t.queue.popleft()
                t.trace.append({"phase":item.kind,"tool":name,"wireSHA256":sha256(wire.encode()).hexdigest(),"chars":len(wire),
                                "containsAuthorization":False})
            assert all(x in wire for x in item.contains)
            if item.delay:
                t.started.set();assert t.release.wait(12)
            if item.status!=200:
                self.send_error(item.status);return
            if item.kind=="probe":
                assert name=="cognisphere_connection_probe"
                result={"challenge":"cognisphere-c1-probe"}
            else:
                assert name==TOOL and req["tool_choice"]["function"]["name"]==TOOL
                body=json.loads(req["messages"][-1]["content"])
                assert body["kind"]==item.kind
                # Callable receives actual typed request fields, not database.
                result=item.result(body)
                if item.bad_binding:result["requestBinding"]="0"*64
            raw=json.dumps({"choices":[{"message":{"tool_calls":[{"id":"E3-synthetic-"+str(len(t.trace)),"type":"function","function":{"name":name,"arguments":json.dumps(result,ensure_ascii=False)}}]}}],
                "usage":{"prompt_tokens":17,"completion_tokens":23,"total_tokens":40}}).encode()
            self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
        except (BrokenPipeError,ConnectionResetError):return
        except Exception as e:
            t.errors.append(repr(e));self.send_error(422)

@contextmanager
def owned_peer():
    with ThreadingHTTPServer(("127.0.0.1",0),Peer) as t:
        t.queue=deque();t.trace=[];t.errors=[];t.mutex=Lock();t.started=Event();t.release=Event()
        w=Thread(target=t.serve_forever,daemon=True);w.start()
        try:yield t,"http://127.0.0.1:"+str(t.server_port)+"/v1"
        finally:t.release.set();t.shutdown();w.join(5)

def task_result(body,*,question=None,score=None):
    identity={k:body[k] for k in ("requestBinding","attemptId","taskId","criterionIndex","expectedRevision","kind")}
    identity["usedEvidence"]=[x["ref"] for x in body["evidence"]]
    if question is not None:return dict(identity,question=question)
    return dict(identity,score=score,reason="Synthetic independently evaluated answer; criterion and source binding verified.",
                confidence="high",criticalError=False,sufficient=True)

def exam_result(body,*,paper=None,grades=None):
    identity={k:body[k] for k in ("requestBinding","examId","revision","kind")}
    if paper is not None:return dict(identity,**paper)
    return dict(identity,grades=grades(body))

