"""Offline child for CLI evaluation MCP QA only."""
import json,sys,os,time,http.client
from urllib.parse import urlsplit
from pathlib import Path

def main():
    mode=os.environ['EVAL_FIXTURE_MODE'];token=os.environ['SKY_MCP_TOKEN']
    argv=sys.argv[1:]
    url=next(a.split('"')[1] for a in argv if a.startswith('mcp_servers.sky.url='))
    assert token not in str(argv)
    prompt=sys.stdin.buffer.read().decode()
    assert 'learning_evaluation_read' in prompt and 'learning_evaluation_submit' in prompt
    endpoint=urlsplit(url)
    def rpc(uid,method,params,expected=200):
        conn=http.client.HTTPConnection(endpoint.hostname,endpoint.port,timeout=3)
        conn.request('POST',endpoint.path,json.dumps(dict(jsonrpc='2.0',id=uid,method=method,params=params)),{'Authorization':'Bearer '+token,'Content-Type':'application/json'})
        response=conn.getresponse();content=response.read();conn.close()
        assert response.status==expected,(response.status,expected)
        return json.loads(content)['result'] if expected==200 else None
    rpc(1,'initialize',dict(protocolVersion='2025-06-18'))
    names=[x['name'] for x in rpc(2,'tools/list',{})['tools']]
    assert names==['learning_evaluation_read','learning_evaluation_submit']
    if mode=='plain':
        print(json.dumps(dict(type='item.completed',item=dict(type='agent_message',text='fake score'))))
        print(json.dumps(dict(type='turn.completed',usage=dict(output_tokens=17))))
        return
    body=rpc(3,'tools/call',dict(name=names[0],arguments={}))['structuredContent']['payload']
    assert 'E3_UNAUTHORIZED_OTHER_SCOPE_RAW_MARKER' not in str(body) and 'workspaceId' not in body and 'grantId' not in body
    if mode=='slow':time.sleep(7)
    if mode=='exam':
        result=dict(requestBinding=body['requestBinding'],examId=body['examId'],revision=body['revision'],kind='grade',
                    grades=[dict(index=0,evidenceDigest=body['items'][0]['evidenceDigest'],score=11,basis='fixture rationale',
                                 cause='fixture',advice='fixture',confidence='high',sufficient=True,criticalError=False)])
        rpc(4,'tools/call',dict(name=names[1],arguments=result))
        print(json.dumps(dict(type='turn.completed',usage=dict(output_tokens=17))))
        return
    result={k:body[k] for k in ('requestBinding','attemptId','taskId','criterionIndex','expectedRevision','kind')}
    result['usedEvidence']=[v['ref'] for v in body['evidence']]
    if body['kind']=='question':result['question']='One actual fixture question?'
    else:result.update(score=0 if body['kind']=='appeal' else 3,reason='Synthetic revised independent evidence' if body['kind']=='appeal' else 'Synthetic structured fixture assessment',confidence='high',criticalError=False,sufficient=True)
    if mode=='mismatch':result['attemptId']='wrong'
    if mode=='ungranted':result['usedEvidence'][0]['length']+=1
    rpc(4,'tools/call',dict(name=names[1],arguments=result),409 if mode in ('mismatch','ungranted') else 200)
    print(json.dumps(dict(type='turn.completed',usage=dict(output_tokens=99999 if mode=='overflow' else 17))))
if __name__=='__main__':main()

