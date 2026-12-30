"""Local, lossless exports of a specific settled report revision."""
import csv
import json
from io import StringIO

def export_revision(snapshot, fmt):
    if fmt == "json":
        return json.dumps(snapshot, ensure_ascii=False, indent=2)
    fields = {}
    for key, value in snapshot.items():
        if key == "components":
            for kind, scores in value.items():
                for metric, amount in scores.items():
                    fields[f"{kind}.{metric}"] = amount
        else:
            fields[key] = json.dumps(value, ensure_ascii=False) if isinstance(value,(list,dict)) else value
    if fmt == "csv":
        result = StringIO()
        writer = csv.DictWriter(result, fieldnames=list(fields))
        writer.writeheader()
        writer.writerow(fields)
        return result.getvalue()
    if fmt == "md":
        return "# 周报 "+snapshot["start"]+"\n\n" + "\n".join(f"- {k}: {v}" for k,v in fields.items())
    raise ValueError("Unsupported export format")


from datetime import datetime, timezone
from sqlalchemy import text

def table(db):
    db.execute(text("""CREATE TABLE IF NOT EXISTS chronicle_changes
        (seq INTEGER PRIMARY KEY, at TEXT, kind TEXT, object_id TEXT, old TEXT, new TEXT)"""))

def capture(db, kind, before, after):
    table(db)
    a = {row["id"]: dict(row) for row in before}
    b = {row["id"]: dict(row) for row in after}
    now = datetime.now(timezone.utc).isoformat()
    for uid in sorted(a.keys() | b.keys()):
        if a.get(uid) != b.get(uid):
            db.execute(text("INSERT INTO chronicle_changes(at,kind,object_id,old,new) VALUES (:at,:kind,:uid,:old,:new)"),
                dict(at=now,kind=kind,uid=uid,old=json.dumps(a.get(uid)),new=json.dumps(b.get(uid))))

def changes(db):
    table(db)
    return [dict(seq=seq,at=at,kind=kind,object_id=uid,before=json.loads(old),after=json.loads(new))
        for seq,at,kind,uid,old,new in db.execute(text("SELECT * FROM chronicle_changes ORDER BY seq DESC"))]
