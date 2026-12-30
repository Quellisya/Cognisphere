"""Phase D private, read-only single-generation projection subset."""
import json
import sqlite3
from pathlib import Path
from dataclasses import dataclass,field
from datetime import datetime,timedelta,timezone,time as clocktime
from sqlalchemy import create_engine,text
from sqlalchemy.pool import NullPool
import e5_progress as e5
import g3_learning_overview as g3
import echoes
import surface_layout as surface
import library_api as library
from f2_compact_notes import capture
from f2_summary_fence import Invalidated

@dataclass(frozen=True,slots=True)
class Derived:
    payload:bytes
    expires_at:float
    owner_fence:object=field(repr=False,compare=False)
    local_zone:tuple=field(repr=False,compare=False)
    def read(self,fence):
        # Still private, caller must validate session/scope and publish under
        # the short guard. Never rehydrate from disk/reuse across activation.
        if fence is not self.owner_fence:raise Invalidated("wrong generation fence")
        local=datetime.now().astimezone()
        if (local.tzname(),local.utcoffset())!=self.local_zone:raise Invalidated("local timezone changed")
        fence.check()
        return json.loads(self.payload)

def boundaries(db,units,now):
    # Source of rolling metrics: currently scored verification history,
    # echo events, contribution events. Include even excluded events for a
    # conservative earlier boundary rather than falsely stale totals.
    midnight=datetime.combine(now.astimezone().date()+timedelta(days=1),clocktime()).astimezone(timezone.utc)
    times=[midnight]
    def stamp(s):
        t=g3._timestamp(s)
        if t is None:return
        if t>now:times.append(t)
        out=t+timedelta(days=g3.RECENT_DAYS,microseconds=1)
        if out>now:times.append(out)
    for table,sql in (("verification","SELECT state FROM verification"),("echo_history","SELECT evidence FROM echo_history"),("contributions","SELECT event FROM contributions")):
        for raw, in g3._load_rows(db,table,sql):
            row=json.loads(raw)
            if table=="verification":
                for h in row.get("history",[]):stamp(h.get("at"))
            else:stamp(row.get("at"))
    for u in units.values():
        if u["due"]>now:times.append(u["due"])
    return min(times).timestamp()

def derive(root,fence,*,now=None):
    if Path(root).resolve()!=fence.root:raise Invalidated("wrong source scope")
    root=fence.root
    if now is None:now=datetime.now(timezone.utc)
    if now.tzinfo is None or abs(now.timestamp()-fence.clock())>1:raise Invalidated("capture clock mismatch")
    facts=capture(root,fence)
    engine=create_engine("sqlite://",creator=lambda:sqlite3.connect(
        fence.db_path.as_uri()+"?mode=ro",uri=True,isolation_level=None,timeout=.1),poolclass=NullPool)
    try:
        with engine.connect() as db:
            db.info["workspace_root"]=root
            db.exec_driver_sql("PRAGMA query_only=ON")
            db.exec_driver_sql("BEGIN")
            # Whole dataset contains managed E4 tasks -> no fake partial units.
            if surface.has(db,"cognitive_tasks"):
                for raw, in db.execute(text("SELECT snapshot FROM cognitive_tasks")):
                    if json.loads(raw).get("e4Project"):raise Invalidated("E4 compact source authority unavailable")
            sky=library.bodies(db)
            aliases=surface.aliases(db)
            ids=facts.ids()
            ctx=dict(sky=sky,records=ids,aliases=aliases)
            c=dict(workspaceId=db.scalar(text("SELECT id FROM workspaces")),bodies=sky,layout=surface.rows(db),aliases=aliases,notes=ids)
            manifest=json.loads((root/"universe.json").read_text("utf8"))
            if c["workspaceId"]!=manifest["id"]:raise Invalidated("workspace mismatch")
            units=echoes.units(db,readonly=True,compact_records=ids)
            p=e5.projections(db,ctx,e5.state(db),review_units=units,at=now)
            raw=db.scalar(text("SELECT snapshot FROM planner WHERE id=1")) if surface.has(db,"planner") else None
            include_plan=not json.loads(raw or "{}").get("e1")
            g=g3.overview(db,root,now=now,compact_context=c,review_units=units,include_plan=include_plan)
            expire=boundaries(db,units,now)
            counts=[0]*5;unknown=0
            for r in p["knowledgeRows"]:
                if r["currentState"] in ("source-missing","needs-evidence"):unknown+=1
                else:counts[r["stage"]]+=1
            data=dict(workspaceId=manifest["id"],profileInstanceId=manifest.get("profileInstanceId"),asOf=now.isoformat(),
                status="partial-private",sections=dict(mastery="ready",learning="ready",plan="ready" if include_plan else "unavailable",civilization="unavailable",wallet="unavailable",macro="unavailable",routes="unavailable"),
                mastery={k:v for k,v in p["mastery"].items() if k not in ("missingWeightIds","missingRuleIds")},coverage=p["coverage"],
                stageCounts=counts,uncertain=unknown,localNoteCount=facts.owner_count(aliases),
                learning=g["learning"])
            data["mastery"]["missingWeightCount"]=len(p["mastery"].get("missingWeightIds",[]))
            data["mastery"]["missingRuleCount"]=len(p["mastery"].get("missingRuleIds",[]))
            payload=json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()
            if len(payload)>256*1024:raise Invalidated("projection payload limit")
            db.rollback()
        with fence.lock:
            fence.expires_at=min(fence.expires_at,expire)
            fence.check()
            local=now.astimezone()
            return Derived(payload,fence.expires_at,fence,(local.tzname(),local.utcoffset()))
    finally:engine.dispose()
