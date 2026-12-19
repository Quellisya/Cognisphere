import json
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import text

import verification

INTERVALS = (1, 3, 7, 14, 30, 60, 120, 180)


def identity(scope, dimension, standard):
    # Paraphrased questions share a frozen learning objective.
    objective = re.sub(r"^(请)?(解释|说明|阐述|描述)", "", standard.strip()).rstrip("。！？?")
    parts = [unicodedata.normalize("NFKC", x).casefold().strip()
             for x in (scope, dimension, objective or standard)]
    return str(uuid5(NAMESPACE_URL, json.dumps(parts)))


def units(db):
    verification.load(db, "")
    result = {}
    for snapshot, state in db.execute(text("""SELECT snapshot, state FROM cognitive_tasks
            JOIN verification ON id = task ORDER BY id""")):
        task = json.loads(snapshot)
        for item in json.loads(state)["history"]:
            if not item["passed"]:
                continue
            criterion = task["criteria"][item["index"]]
            uid = identity(task["scope"], **criterion)
            passed = datetime.fromisoformat(item["at"])
            if uid not in result or passed < result[uid]["passed"]:
                result[uid] = dict(id=uid, scope=task["scope"], **criterion,
                                   question=item["question"], passed=passed, stage=0,
                                   due=passed + timedelta(days=INTERVALS[0]), minutes=2)
    return result


def queue(db):
    now = datetime.now(timezone.utc)
    due, future = [], []
    for unit in units(db).values():
        if unit["due"] > now:
            future.append(unit["due"])
            continue
        days = (now - unit["passed"]).total_seconds() / 86400
        retention = 0.85 ** (days / INTERVALS[unit["stage"]])
        # Importance and prerequisite value default to neutral before annotation.
        unit["priority"] = .45 * (1 - retention) + .25 * .5 + .20 * .5
        date = unit["due"]
        unit["dates"] = [date.date()]
        for interval in INTERVALS[unit["stage"] + 1:]:
            date += timedelta(days=interval)
            unit["dates"].append(date.date())
        due.append(unit)
    due.sort(key=lambda u: (-u["priority"], u["due"], u["id"]))
    return dict(future=len(future), upcoming=min(future, default=None), due=due, intervals=INTERVALS)
