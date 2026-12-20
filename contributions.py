import json
import unicodedata
from sqlalchemy import text

BASE = {"简单概念核验": .25, "普通知识学习": .5, "核心原理理解": 1,
        "综合实践任务": 2, "高难度综合项目": 3}


def key(name):
    return "".join(unicodedata.normalize("NFKC", name).casefold().split())


def setup(db):
    db.execute(text("CREATE TABLE IF NOT EXISTS contributions (id TEXT PRIMARY KEY, event TEXT)"))
    db.execute(text("CREATE TABLE IF NOT EXISTS first_claims (entity TEXT, dimension TEXT, owner TEXT, PRIMARY KEY(entity, dimension))"))
    db.execute(text("CREATE TABLE IF NOT EXISTS entity_names (name TEXT PRIMARY KEY, entity TEXT)"))


def entity(db, name):
    return db.scalar(text("SELECT entity FROM entity_names WHERE name=:name"), dict(name=key(name))) or key(name)


def claim(db, subject, dimension, owner):
    params = dict(entity=subject, dimension=dimension, owner=owner)
    db.execute(text("INSERT OR IGNORE INTO first_claims VALUES (:entity,:dimension,:owner)"), params)
    return db.scalar(text("SELECT owner FROM first_claims WHERE entity=:entity AND dimension=:dimension"), params) == owner


def record(db, uid, **event):
    db.execute(text("INSERT OR IGNORE INTO contributions VALUES (:id,:event)"),
               dict(id=uid, event=json.dumps(event)))


def mastery(db, uid, task, history):
    setup(db)
    subject = entity(db, task["scope"])
    scores = {h["index"]: h["score"] for h in history if h["passed"]}
    dimensions = list(dict.fromkeys(c["dimension"] for c in task["criteria"]))
    new = [d for d in dimensions if all(i in scores for i,c in enumerate(task["criteria"]) if c["dimension"] == d)
           and claim(db, subject, d, uid)]
    if len(scores) != len(task["criteria"]):
        return
    base = BASE[task["difficulty"]]
    quality = sum(scores.values()) / (4 * len(scores))
    growth = len(new) / len(dimensions)
    record(db, uid, kind="M", name=task["scope"], detail=task["difficulty"],
           base=base, quality=quality, growth=growth, dimensions=new,
           raw=base * quality * growth, at=history[-1]["at"])


def events(db):
    setup(db)
    return [dict(id=uid, **json.loads(event)) for uid,event in db.execute(
        text("SELECT id,event FROM contributions ORDER BY rowid DESC"))]
