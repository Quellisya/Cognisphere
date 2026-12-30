from copy import deepcopy
from threading import RLock
from time import monotonic
from hashlib import sha256
import json
from fastapi import HTTPException

class Receipts:
    """Bounded session-only retry receipts. No model keys or raw prompts stored.

    Grant validation must precede claim and precede returning any replay. A
    restart loses this registry and the corresponding in-memory grant, so an
    ambiguous external call is never silently replayed after restart.
    """
    def __init__(self):
        self.lock=RLock();self.rows={}
    def claim(self,binding,key,data,deadline):
        digest=sha256(json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
        uid=key
        with self.lock:
            now=monotonic()
            for k,r in list(self.rows.items()):
                if r['deadline']+3600<=now:self.rows.pop(k,None)
                elif r['deadline']<=now:
                    r.pop('result',None);r['storedBytes']=0;r['state']='expired'
            prior=self.rows.get(uid)
            if prior:
                if prior['binding']!=binding or prior['digest']!=digest:raise HTTPException(409,'Request key conflicts with an earlier operation')
                if prior['state']=='running':raise HTTPException(409,'Identical request already in flight; check again later')
                if prior['state']=='expired':raise HTTPException(409,'Request expired; explicit new request required')
                if prior['state']=='failed':raise HTTPException(prior['status'],'Earlier request failed; explicit new request required')
                if prior['state']!='completed':raise HTTPException(409,'Earlier call completed; replay payload unavailable, do not resend implicitly')
                return None,deepcopy(prior['result'])
            if len(self.rows)>=1000:raise HTTPException(429,'Retry receipt limit reached')
            entry=dict(binding=binding,digest=digest,deadline=deadline,state='running');self.rows[uid]=entry
            return entry,None
    def finish(self,entry,result=None,error=None):
        with self.lock:
            if entry['deadline']<=monotonic():
                entry.pop('result',None);entry['storedBytes']=0;entry['state']='expired';return
            if error is None:
                try:size=len(json.dumps(result,ensure_ascii=False,separators=(',',':')).encode())
                except (TypeError,ValueError):size=2**30
                if size>512*1024 or sum(r.get('storedBytes',0) for r in self.rows.values())+size>16*1024*1024:
                    entry.update(state='completed-unavailable',storedBytes=0)
                else:entry.update(state='completed',result=deepcopy(result),storedBytes=size)
            else:
                entry.update(state='failed',status=error.status_code if isinstance(error,HTTPException) else 503)
