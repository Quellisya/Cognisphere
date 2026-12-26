"""Read/write actual local D2 APIs and observe isolated candidate receipts."""
from __future__ import annotations
from pathlib import Path
from time import sleep,monotonic
from uuid import uuid4
from contextlib import contextmanager,closing
import json,sqlite3,httpx
from d2_fixture import ok

BASE="/api/v2/maintenance"

@contextmanager
def service_client(url,timeout=120):
    """Session belongs to the newly started owned loopback server."""
    assert url.startswith("http://127.0.0.1:")
    with httpx.Client(base_url=url,trust_env=False,timeout=timeout) as c:
        session=ok(c.get("/api/session"))
        c.headers.update({"Origin":url,"X-Session":session["token"]})
        yield c

class Maintenance:
    def __init__(self,client,path):
        self.client=client
        self.path=str(Path(path).resolve())
    def post(self,route,**payload):
        return ok(self.client.post(BASE+route,json={"path":self.path,**payload}))
    def state(self):
        data=self.post("/state")
        assert data["usage"]=={"modelCalls":0,"onlineCalls":0,"cost":0} or all(data["usage"][k]==0 for k in ("modelCalls","onlineCalls","cost")),data["usage"]
        return data
    def settings(self,*,batch,cap,auto=False):
        before=self.state()["settings"]
        data=self.post("/settings",revision=before["revision"],autoEnabled=auto,periodMinutes=60,batchSize=batch,maxItemsPerRun=cap)
        conf=data["settings"]
        assert conf["batchSize"]==batch and conf["maxItemsPerRun"]==cap and conf["autoEnabled"]==auto
        assert conf["localOnly"] and not conf["modelCallsAllowed"] and conf["onlineBudget"]==0
        return data
    def start(self,mode,request_id=None):
        return self.post("/scan/start",mode=mode,requestId=request_id or str(uuid4()))["job"]
    def change(self,job,action):
        return self.post("/scan/"+job["id"]+"/"+action,revision=job["revision"])["job"]
    def job(self,id):
        state=self.state()
        matches=[v for v in state["jobs"] if v["id"]==id]
        if not matches and state.get("job",{}):
            if state["job"]["id"]==id:matches=[state["job"]]
        assert len(matches)==1,(id,len(matches))
        row=matches[0]
        assert row["processed"]==row["scanned"]+row["failed"]+row["skipped"]
        assert row["modelCalls"]==0
        return row
    def wait(self,id,predicate,timeout=300):
        start=monotonic()
        while True:
            row=self.job(id)
            if predicate(row):return row
            if row["status"] in ("failed","cancelled","completed"):raise AssertionError(("terminal before requested state",row))
            if monotonic()-start>timeout:raise TimeoutError(("actual task timeout",row))
            sleep(.25)
    def query(self,**kw):
        return self.post("/suggestions/query",**kw)
    def suggestion(self,id):
        rows=self.query(id=id)["items"];assert len(rows)==1 and rows[0]["id"]==id
        return rows[0]
    def action(self,row,action):
        return self.post("/suggestions/"+row["id"]+"/state",expectedRevision=row["revision"],action=action)
    def pair(self,source,target):
        result=self.query(kind="cross-domain-reference",endpointId=source,limit=25)
        rows=[v for v in result["items"] if {x["id"] for x in v["endpoints"]}=={source,target}]
        assert len(rows)==1,("actual cross-domain candidate absent/duplicated",len(rows),result["total"])
        return rows[0]

def inspection_storage(home:Path):
    """Read local derived storage *only from owned fixture home*, never open user DB."""
    folder=home.resolve()/"maintenance";dbs=list(folder.glob("*.sqlite3"))
    assert len(dbs)==1,("multiple or missing actual derived inspection stores",dbs)
    fp=dbs[0].resolve()
    assert fp.is_relative_to(folder)
    with closing(sqlite3.connect(fp.as_uri()+"?mode=ro",uri=True,timeout=10)) as db:
        db.row_factory=sqlite3.Row
        tabs=[r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'd2_%' ORDER BY name")]
        schema={}
        for name in tabs:
            # Names are production schema rows verified by a strict identifier
            # prefix and not free-form request input.
            assert name.startswith("d2_") and name.replace("_","").isalnum()
            schema[name]=[r[1] for r in db.execute("PRAGMA table_info("+name+")")]
        return fp,schema

def observe_rows(fp,name,columns,*,where=None,args=()):
    assert name.startswith("d2_") and name.replace("_","").isalnum()
    assert all(c.replace("_","").isalnum() for c in columns)
    with closing(sqlite3.connect(fp.as_uri()+"?mode=ro",uri=True,timeout=10)) as db:
        db.row_factory=sqlite3.Row
        found={r[1] for r in db.execute("PRAGMA table_info("+name+")")}
        assert set(columns)<=found
        if where is not None:assert where.replace("_","").isalnum() and where in found and len(args)==1
        stmt="SELECT "+",".join(columns)+" FROM "+name+(" WHERE "+where+"=?" if where else "")
        return [dict(row) for row in db.execute(stmt,args)]

