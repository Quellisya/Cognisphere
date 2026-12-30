import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from math import fsum, log2
from zoneinfo import ZoneInfo
from sqlalchemy import text
import contributions


def monday(day):
    return day - timedelta(days=day.weekday())


def report(start, zone, events):
    days = {day for day, e in events if e["kind"] != "C" and e["raw"] > 0}
    h = (80 + 4 * min(len(days), 5)) / 100
    components = {}
    for kind, weight, scale in zip("EMRC", (.35, .35, .25, .05), (3, 4, 3, 1)):
        raw = fsum(e["raw"] for _, e in events if e["kind"] == kind)
        if kind == "R":
            raw *= h
        components[kind] = dict(raw=raw, points=5 * weight * log2(1 + raw / scale))
    dp = fsum(c["points"] for c in components.values())
    level = next(label for limit, label in [
        (15, "开疆"), (10, "远征"), (8, "突破"), (6, "深耕"), (4, "拓界"),
        (2, "启程"), (0, "初探")] if dp >= limit) if dp else "静默期"
    return dict(start=start.isoformat(), end_exclusive=(start + timedelta(days=7)).isoformat(),
                timezone=zone.key, formula_version="dp-v1", h=h, components=components,
                dp=dp, level=level, event_ids=[e["id"] for _, e in events],
                corrections=[e["correction"] for _, e in events if "correction" in e])


def settle(db, zone_name=None):
    db.execute(text("CREATE TABLE IF NOT EXISTS calendar (id INTEGER PRIMARY KEY, zone TEXT, first_week TEXT)"))
    calendar = db.execute(text("SELECT zone, first_week FROM calendar WHERE id=1")).first()
    if not calendar and not zone_name:
        return
    zone = ZoneInfo(calendar[0] if calendar else zone_name)
    current = monday(datetime.now(timezone.utc).astimezone(zone).date())
    db.execute(text("INSERT OR IGNORE INTO calendar VALUES (1,:zone,:week)"),
               dict(zone=zone.key, week=current.isoformat()))
    db.execute(text("""CREATE TABLE IF NOT EXISTS weekly_reports (
        week TEXT, revision INTEGER, snapshot TEXT, PRIMARY KEY(week,revision))"""))
    groups = defaultdict(list)
    for event in contributions.events(db):
        day = datetime.fromisoformat(event["at"]).astimezone(zone).date()
        groups[monday(day)].append((day, event))
    versions = defaultdict(list)
    for week, snapshot in db.execute(text("SELECT week,snapshot FROM weekly_reports ORDER BY revision DESC")):
        versions[week].append(json.loads(snapshot))
    first = datetime.fromisoformat(calendar[1]).date() if calendar else current
    start = min(first, *groups, current)
    history = []
    while start < current:
        value = report(start, zone, groups[start])
        rows = versions[value["start"]]
        if not rows or rows[0]["event_ids"] != value["event_ids"]:
            value["revision"] = len(rows) + 1
            db.execute(text("INSERT INTO weekly_reports VALUES (:start,:revision,:snapshot)"),
                       dict(**value, snapshot=json.dumps(value)))
            rows.insert(0, value)
        history.append(rows)
        start += timedelta(days=7)
    return dict(current=report(current, zone, groups[current]), history=history[::-1],
                lifetime=fsum(rows[0]["dp"] for rows in history))
