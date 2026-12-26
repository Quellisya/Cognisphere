"""Safe original synthetic local OpenAI-compatible protocol. No external model
or secret is loaded. The only returned content is purpose-built synthetic QA."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread
from contextlib import contextmanager
from uuid import uuid4
import json

MODEL="G3-rework-synthetic-local"
REPLY="G3 实际本机协议：缓存与数据局部性是可以复习的知识点。此回答只是合成测试，不代表学习成果。"
class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        if self.path!="/v1/chat/completions" or self.headers.get("Authorization"):
            self.send_error(403);return
        n=int(self.headers["Content-Length"])
        if not 0<n<2_000_000:self.send_error(413);return
        request=json.loads(self.rfile.read(n));toolnames=[o["function"]["name"] for o in request.get("tools",[])]
        prompt=request["messages"][-1].get("content","")
        self.server.calls.append({"model":request.get("model"),"tools":toolnames,"promptLength":len(str(prompt))})
        if toolnames:
            name=toolnames[0]
            if name=="cognisphere_connection_probe":args={"challenge":"cognisphere-c1-probe"}
            elif name=="analyze_candidates":
                titles=["G3 cache hierarchy","G3 cache-line mapping","G3 reuse distance","G3 latency tradeoffs","G3 cache conflicts","G3 working set"]
                basis=dict(source="QA synthetic protocol only",reason="illustrative candidate, not verified",uncertainty="unverified")
                wave=sum("analyze_candidates" in call["tools"] for call in self.server.calls)
                links=[(0,1,"\u5305\u542b"),(1,2,"\u5148\u4fee"),(2,3,"\u5e94\u7528"),(3,4,"\u7c7b\u6bd4"),(4,5,"\u5bf9\u6bd4"),(5,0,"\u76f8\u5173")]
                if wave==1:args=dict(nodes=[dict(title=x,**basis) for x in titles],edges=[dict(sourceTitle=titles[i],targetTitle=titles[j],kind=k,**basis) for i,j,k in links])
                else:
                    new="G3 cache associativity"
                    args=dict(nodes=[dict(title=x,**basis) for x in [titles[0],new]],edges=[dict(sourceTitle=titles[0],targetTitle=new,kind="\u5305\u542b",**basis)])
            else:self.send_error(422);return
            message={"tool_calls":[{"id":"g3-probe-"+uuid4().hex,"type":"function","function":{"name":name,"arguments":json.dumps(args)}}]}
        elif '只返回 JSON {"question"' in str(prompt):
            message={"content":json.dumps({"question":"请给出真实协议模拟的第二个独立标准回答。"},ensure_ascii=False)}
        elif "score" in str(prompt) and "confidence" in str(prompt):
            message={"content":json.dumps({"score":4,"confidence":"high","sufficient":True,"critical_error":False,"reason":"合成仅用于验证协议与状态流转"},ensure_ascii=False)}
        else:
            content=("OK" if prompt=="Reply OK" else REPLY+"\n\n"+("\n".join(f"合成段落 {i}：建议先复习原文证据，再根据自身学习目标安排验证。不会自动建立正式知识或关系。" for i in range(1,19))))
            message={"content":content}
        raw=json.dumps({"choices":[{"message":message}],"usage":{"completion_tokens":80}},ensure_ascii=False).encode()
        self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)

@contextmanager
def provider():
    with ThreadingHTTPServer(("127.0.0.1",0),Provider) as p:
        p.calls=[]
        worker=Thread(target=p.serve_forever,daemon=True);worker.start()
        try:yield p,"http://127.0.0.1:"+str(p.server_port)+"/v1"
        finally:p.shutdown();worker.join(5)

