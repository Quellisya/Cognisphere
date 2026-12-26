"""Offline synthetic isolated CLI child; real MCP read/submit, never a real account."""
import http.client,json,os,sys,time
from urllib.parse import urlsplit

mode=os.environ["EXAM_FIXTURE_MODE"]
token=os.environ["SKY_MCP_TOKEN"]
url=next(a.split('"')[1] for a in sys.argv[1:] if a.startswith('mcp_servers.sky.url='))
endpoint=urlsplit(url)
assert token not in str(sys.argv)
prompt=sys.stdin.buffer.read().decode()
assert 'learning_evaluation_read' in prompt and 'learning_evaluation_submit' in prompt

def rpc(uid,method,params,expected=200):
    conn=http.client.HTTPConnection(endpoint.hostname,endpoint.port,timeout=4)
    conn.request("POST",endpoint.path,json.dumps(dict(jsonrpc="2.0",id=uid,method=method,params=params)),{"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    res=conn.getresponse();raw=res.read();conn.close()
    assert res.status==expected,(res.status,expected)
    return json.loads(raw)["result"] if expected==200 else None

rpc(1,"initialize",dict(protocolVersion="2025-06-18"))
names=[x["name"] for x in rpc(2,"tools/list",{})["tools"]]
assert names==["learning_evaluation_read","learning_evaluation_submit"]
body=rpc(3,"tools/call",dict(name=names[0],arguments={}))['structuredContent']['payload']
assert set(body)=={"kind","examId","revision","requestBinding","items","guidance"}
assert all(x['rubric']['maxPoints']==15 and x['rubric']['questionDigest'] and x['answer'] for x in body['items'])
assert 'workspaceId' not in body and 'grantId' not in body and 'PRIVATE-BACKGROUND' not in str(body)
if mode=='slow':time.sleep(7)
result={k:body[k] for k in ('requestBinding','examId','revision','kind')}
result['grades']=[dict(index=x['index'],evidenceDigest=x['evidenceDigest'],score=16 if mode=='overflow-score' else 7 if body['kind']=='appeal' else 11,
    basis='Actual frozen rubric and submitted answer',cause='synthetic',advice='Test fixture',confidence='high',sufficient=True,criticalError=False) for x in body['items']]
if mode=='bad-binding':result['requestBinding']='0'*64
rpc(4,"tools/call",dict(name=names[1],arguments=result),409 if mode in ('overflow-score','bad-binding') else 200)
print(json.dumps(dict(type='turn.completed',usage=dict(output_tokens=17))))
