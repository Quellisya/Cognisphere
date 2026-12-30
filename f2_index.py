"""Internal D2 navigation projection. Call install once before serving reads."""
from dataclasses import dataclass

import d2_index as catalog


def install(db):
    """Backfill once, then maintain in the same transaction as D2 refresh."""
    db.execute("BEGIN IMMEDIATE")
    try:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='f2_names'").fetchone():
            db.execute("""CREATE TABLE f2_names(
                domain TEXT, title TEXT, uid TEXT,
                PRIMARY KEY(domain,title,uid)) WITHOUT ROWID""")
            db.execute("CREATE INDEX f2_uid ON f2_names(uid)")
            db.execute("""CREATE VIEW f2_visible AS
                SELECT id, title_norm, record FROM d2_catalog
                WHERE kind IN ('note','knowledge') AND title_norm IS NOT NULL
                AND json_extract(record,'$.allowed')=1
                AND json_extract(record,'$.strict')=0
                AND json_extract(record,'$.archived')=0
                AND json_extract(record,'$.error') IS NULL""")
            # Empty domain is the global posting. Membership isn't ownership.
            insert = """INSERT OR IGNORE INTO f2_names
                SELECT '',title_norm,v.id FROM f2_visible v {where}
                UNION ALL SELECT 'p:'||j.value,title_norm,v.id
                FROM f2_visible v,json_each(v.record,'$.planetIds') j {where}"""
            db.execute(insert.format(where=""))
            for event in ("INSERT", "UPDATE OF id,record,title_norm,kind"):
                # REPLACE does not reliably fire DELETE triggers in SQLite.
                old = "DELETE FROM f2_names WHERE uid=OLD.id;" if event.startswith("UPDATE") else ""
                db.execute(f"""CREATE TRIGGER f2_{event.split()[0]} AFTER {event} ON d2_catalog
                    BEGIN {old} DELETE FROM f2_names WHERE uid=NEW.id;
                    {insert.format(where="WHERE v.id=NEW.id")}; END""")
            db.execute("""CREATE TRIGGER f2_delete AFTER DELETE ON d2_catalog
                        BEGIN DELETE FROM f2_names WHERE uid=OLD.id; END""")
        db.commit()
    except BaseException:
        db.rollback()
        raise


class Stale(RuntimeError):
    pass


@dataclass(frozen=True)
class Cursor:
    snapshot: tuple
    domain: str
    prefix: str
    title: str
    uid: str


def _snapshot(db, live):
    # Producer returns (instance + policy + source token, synchronized D2 revision)
    # or None while dirty. Never infer freshness from the cache alone.
    state = live()
    if not state or not state[0] or not state[1] or state[1] != catalog.current_revision(db):
        raise Stale
    return tuple(state)


def lookup(db, uid, *, live, authorize):
    snapshot = _snapshot(db, live)
    result = _hit(db, uid, authorize)
    if snapshot != _snapshot(db, live):
        raise Stale
    return result


def by_note(db, note_id, *, live, authorize):
    """A placed note keeps its note ID even when its catalog key changes."""
    snapshot = _snapshot(db, live)
    rows = db.execute("SELECT id FROM d2_catalog WHERE note_id=? LIMIT 2", (note_id,)).fetchall()
    result = _hit(db, rows[0][0], authorize) if len(rows) == 1 else None
    if snapshot != _snapshot(db, live):
        raise Stale
    return result


def _hit(db, uid, authorize, planet=None):
    row = catalog.item(db, uid)
    if not row or row["kind"] not in ("note", "knowledge") or not row["allowed"] or (
            row["strict"] or row["archived"] or row["error"] or not authorize(row, planet)):
        return None
    return {key: row[key] for key in ("id", "noteId", "knowledgeId", "title", "version", "revision")}


def page(db, query, *, live, authorize, planet=None, cursor=None, limit=20):
    """Trusted backend only. Keep cursor and scan diagnostics server-side."""
    if not 1 <= limit <= 50:
        raise ValueError("limit")
    snapshot = _snapshot(db, live)
    prefix = catalog.c3.normalize(query)
    domain = "" if planet is None else "p:" + planet
    if cursor and (cursor.snapshot, cursor.domain, cursor.prefix) != (snapshot, domain, prefix):
        raise Stale
    start = (cursor.title, cursor.uid) if cursor else (prefix, "")
    # A row-value seek avoids rescanning ties on deep pages. Stop at the
    # first non-prefix rather than constructing a Unicode sentinel.
    budget = limit * 4
    rows = db.execute("""SELECT title,uid FROM f2_names
        WHERE domain=? AND (title,uid)>(?,?) ORDER BY title,uid LIMIT ?""",
        (domain, *start, budget))
    hits, scanned, next_page = [], 0, None
    for title, uid in rows:
        scanned += 1
        if not title.startswith(prefix):
            break
        hit = _hit(db, uid, authorize, planet)
        if hit:
            hits.append(hit)
        if len(hits) == limit or scanned == budget:
            next_page = Cursor(snapshot, domain, prefix, title, uid)
            break
    rows.close()
    if snapshot != _snapshot(db, live):
        raise Stale
    return hits, next_page, scanned


def placement(db, layout, uid, *, live, authorize, allow_plot):
    """layout is the current workspace's SQLite connection, covered by live()."""
    import json
    snapshot = _snapshot(db, live)
    hit = _hit(db, uid, authorize)
    result = None
    if hit and hit["knowledgeId"] == uid:
        row = layout.execute("SELECT record FROM surface_knowledge_layout WHERE knowledge_id=?", (uid,)).fetchone()
        if row:
            plot = json.loads(row[0])
            if (plot["knowledgeId"] == uid and plot["sourceNoteId"] == hit["noteId"]
                    and allow_plot(plot)):
                result = {k: plot[k] for k in ("knowledgeId", "planetId", "x", "z", "scale", "recipe")}
    if snapshot != _snapshot(db, live):
        raise Stale
    return result
