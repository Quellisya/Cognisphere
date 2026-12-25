"""R06 privacy negative regression: actual concurrent HTTP, local synthetic provider, SQLite bytes."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Event,Thread
from tempfile import TemporaryDirectory
from pathlib import Path
from uuid import uuid4
import json,sqlite3
from b1_workspace_api import service,ok,status
from c3_approval_api import full
G='/api/v2/guide';J='/api/v2/journal'
REJECTED='C6_REJECTED_PRIVATE_EXPERIENCE_731a'
OLD='C1_NORMAL_UNSENT_DRAFT_98d3'
EXCLUDED='C6_ALLOWED_THEN_EXCLUDED_UNSENT_51f2'
B_KEEP='C6_OTHER_ALLOWED_DRAFT_KEEP_11f8'
class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        req=json.loads(self.rfile.read(int(self.headers['Content-Length'])));self.server.calls.append(req)
        if self.server.block:
            self.server.entered.set();assert self.server.release.wait(8)
        raw=json.dumps({'choices':[{'message':{'content':'实际合成回复'}}]}).encode()
        self.send_response(200);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
def main():
    provider=ThreadingHTTPServer(('127.0.0.1',0),Provider);provider.calls=[];provider.block=False;provider.entered=Event();provider.release=Event()
    Thread(target=provider.serve_forever,daemon=True).start()
    try:
      with TemporaryDirectory(prefix='c6-draft-privacy-') as tmp:
        base=Path(tmp);home=base/'home';first=base/'workspace';p={'path':str(first)}
        endpoint=f'http://127.0.0.1:{provider.server_port}/v1'
        def post(c,route,**data):return c.post(route,json={**p,**data})
        def get(c,route,**data):return ok(c.get(route,params={**p,**data}))
        def put(c,route,**data):return c.put(route,json={**p,**data})
        def draft_uri(i):return J+'/conversations/'+i+'/draft'
        def draft(c,i):return get(c,draft_uri(i))
        def write(c,i,value,edit,old):return put(c,draft_uri(i),prompt=value,editId=edit,expectedRevision=old['revision'],conversationVersion=old['conversationVersion'])
        def send(c,i,prompt,edit,version):return post(c,G+'/chat',conversationId=i,conversationVersion=version,draftEditId=edit,prompt=prompt)
        def block():
            provider.entered.clear();provider.release.clear();provider.block=True
        def release():
            provider.block=False;provider.release.set()
        def dbpath(ws):return ws/'database'/'cognisphere.db'
        def contains_file(root,marker):return any(marker.encode() in f.read_bytes() for f in root.glob('*.sqlite3'))
        with service(home) as c:
            ok(post(c,'/api/workspace',name='C6 R06 synthetic'));ok(c.get('/api/session',params={'zone':'UTC'}))
            ok(put(c,G+'/settings',mode='local',endpoint=endpoint,model='synthetic-draft'))
            old=ok(put(c,G+'/draft',prompt=OLD,expectedRevision=0));assert old['prompt']==OLD
            ok(post(c,G+'/suggestions',text='KEEP_UNRELATED_SUGGESTION',source='user',expectedRevision=old['revision']))
            active=ok(post(c,J+'/drafts/activate'));assert active['legacyAvailable']
            assert get(c,J+'/drafts/legacy')['prompt']==OLD and get(c,G+'/state')['prompt']==''
            assert get(c,G+'/state')['suggestions'][0]['text']=='KEEP_UNRELATED_SUGGESTION'
            assert OLD.encode() not in dbpath(first).read_bytes()
            status(put(c,G+'/draft',prompt=REJECTED,expectedRevision=get(c,G+'/state')['revision']),403)
            a=ok(post(c,J+'/conversations',title='normal A',recording='allow'))['id'];b=ok(post(c,J+'/conversations',title='normal B',recording='allow'))['id'];x=ok(post(c,J+'/conversations',title='excluded X',recording='exclude'))['id']
            da=ok(write(c,a,'SAME_TEXT_NEW_EDIT_TEST','a-old',draft(c,a)));db=ok(write(c,b,B_KEEP,'b-keep',draft(c,b)))
            dx=draft(c,x);assert dx['prompt']==''
            status(write(c,x,REJECTED,'x-reject',dx),403)
            # A newer edit with exactly the same text must not be erased by
            # the earlier successful submission; old edit may never retry.
            block()
            with ThreadPoolExecutor(max_workers=2) as ex:
                f=ex.submit(send,c,a,da['prompt'],'a-old',da['conversationVersion']);assert provider.entered.wait(4)
                newer=ok(write(c,a,da['prompt'],'a-new',draft(c,a)))
                release();result=ok(f.result())
            assert result['draftState']['editId']=='a-new' and result['draftState']['prompt']==newer['prompt']
            status(write(c,a,da['prompt'],'a-old',draft(c,a)),409)
            r=ok(send(c,a,newer['prompt'],'a-new',newer['conversationVersion']))
            assert r['draftState']['prompt']=='' and draft(c,a)['prompt']==''
            # Delayed write of text that had not even reached the disk by the
            # time the actual successful API reply arrived; the edit tombstone
            # rejects retries even with the newly read CAS revision.
            before=draft(c,a);r=ok(send(c,a,'ALLOWED_DELAYED_SEND','late-sent',before['conversationVersion']))
            status(write(c,a,'ALLOWED_DELAYED_SEND','late-sent',before),409)
            status(write(c,a,'ALLOWED_DELAYED_SEND','late-sent',draft(c,a)),409)
            assert draft(c,a)['prompt']==''
            # Allowed-to-excluded physical clear, monotonic rev+ABA rejection.
            da=ok(write(c,a,EXCLUDED,'a-before-exclude',draft(c,a)));assert contains_file(home/'journal',EXCLUDED)
            ok(put(c,J+'/conversations/'+a,recording='exclude'))
            assert draft(c,a)['prompt']=='' and not contains_file(home/'journal',EXCLUDED)
            ok(put(c,J+'/conversations/'+a,recording='allow'))
            status(write(c,a,EXCLUDED,'a-before-exclude',da),409)
            status(put(c,draft_uri(a),prompt=EXCLUDED,editId='a-before-exclude',expectedRevision=draft(c,a)['revision'],conversationVersion=da['conversationVersion']),409)
            # A legitimately started allowed model call can finish after
            # the user changes allow -> excluded -> allow. The old response
            # must not record or overwrite the new allowed draft generation.
            revoked='C6_REVOKED_IN_FLIGHT_DRAFT_PRIVATE'
            prev=ok(write(c,a,revoked,'a-revoked',draft(c,a)));block()
            with ThreadPoolExecutor(max_workers=2) as ex:
                f=ex.submit(send,c,a,revoked,'a-revoked',prev['conversationVersion']);assert provider.entered.wait(4)
                ok(put(c,J+'/conversations/'+a,recording='exclude'));ok(put(c,J+'/conversations/'+a,recording='allow'))
                newest=ok(write(c,a,'NEW_ALLOWED_AFTER_ABA','a-post-aba',draft(c,a)))
                release();response=ok(f.result())
            assert 'conversationTurnId' not in response and 'draftState' not in response
            count=len(provider.calls);status(send(c,a,revoked,'a-revoked',prev['conversationVersion']),409)
            status(post(c,G+'/chat',conversationId=a,prompt=revoked),409);assert len(provider.calls)==count
            assert draft(c,a)['prompt']==newest['prompt'] and not contains_file(home/'journal',revoked)
            assert not get(c,J+'/search',q=revoked)['turns']
            # The exact reviewer marker is successfully sent via actual
            # local provider and replies, but never enters any local storage.
            block()
            with ThreadPoolExecutor(max_workers=2) as ex:
                f=ex.submit(send,c,x,REJECTED,'x-private',dx['conversationVersion']);assert provider.entered.wait(4)
                status(put(c,G+'/draft',prompt=REJECTED,expectedRevision=get(c,G+'/state')['revision']),403)
                status(write(c,x,REJECTED,'x-private',dx),403)
                release();r=ok(f.result())
            assert 'conversationTurnId' not in r and 'draftState' not in r
            detail=get(c,J+'/conversations/'+x);assert not detail['turns'] and not detail['summary'] and not detail['index']
            assert not get(c,J+'/search',q=REJECTED)['turns'] and draft(c,x)['prompt']==''
            assert not contains_file(home/'journal',REJECTED) and REJECTED.encode() not in dbpath(first).read_bytes()
            assert draft(c,b)['prompt']==B_KEEP and get(c,J+'/drafts/legacy')['prompt']==OLD
        with service(home) as c:
            assert draft(c,b)['prompt']==B_KEEP and draft(c,x)['prompt']==''
            assert not get(c,J+'/search',q=REJECTED)['turns'] and get(c,G+'/state')['prompt']==''
            assert get(c,J+'/drafts/legacy')['prompt']==OLD and not contains_file(home/'journal',REJECTED) and not contains_file(home/'journal',EXCLUDED)
            # Construct an explicitly synthetic historical R06 database using
            # the old shared prompt schema and an already-existing C6
            # excluded conversation, to verify startup repair (not real data).
            second=base/'historical';p={'path':str(second)}
            ok(post(c,'/api/workspace',name='old R06 fixture'));ok(c.get('/api/session',params={'zone':'UTC'}))
            ok(post(c,J+'/drafts/activate'))
            prior=ok(post(c,J+'/conversations',title='old excluded',recording='exclude'))['id']
            keep=ok(post(c,J+'/conversations',title='existing normal',recording='allow'))['id']
            ok(write(c,keep,'OTHER_CONTEXT_PRESERVE','old-keep',draft(c,keep)))
            source=next(f for f in (home/'journal').glob('*.sqlite3') if prior.encode() in f.read_bytes())
        with closing(sqlite3.connect(source)) as j,j:
            j.execute('DELETE FROM draft_policy')
        with closing(sqlite3.connect(dbpath(second))) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS guide_state(id INTEGER PRIMARY KEY,record TEXT NOT NULL)')
            db.execute('INSERT OR REPLACE INTO guide_state VALUES(1,?)',(json.dumps(dict(revision=5,prompt=REJECTED,suggestions=[dict(id='keep',text='KEEP_SUGGESTION',source='synthetic historical',status='pending')])) ,))
        assert REJECTED.encode() in dbpath(second).read_bytes()
        with service(home) as c:
            assert get(c,G+'/state')['prompt']=='' and get(c,G+'/state')['suggestions'][0]['text']=='KEEP_SUGGESTION'
            assert not get(c,J+'/drafts/legacy')['available'] and draft(c,prior)['prompt']=='' and draft(c,keep)['prompt']=='OTHER_CONTEXT_PRESERVE'
            assert REJECTED.encode() not in dbpath(second).read_bytes() and not contains_file(home/'journal',REJECTED)
            assert not get(c,J+'/search',q=REJECTED)['turns']
        print('C6 R06 PASS: real local reply, no excluded write or raw file residue; per-conversation CAS+edit tombstones, same-text newer edit, ABA, independent legacy migration, physically scrub historical leaked SQLite',len(provider.calls))
    finally:provider.shutdown()
if __name__=='__main__':main()
