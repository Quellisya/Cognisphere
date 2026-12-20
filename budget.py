import os
import sqlite3
from contextlib import closing
from datetime import date
from decimal import Decimal, InvalidOperation

from fastapi import HTTPException


def amount(name, default=""):
    value = os.getenv("COGNISPHERE_" + name, default)
    if not value:
        return None
    try:
        cents = Decimal(value) * 100
        if 0 <= cents <= 10**12 and cents == int(cents):
            return int(cents)
    except (InvalidOperation, ValueError):
        pass
    raise HTTPException(409, "费用配置错误")


def usage(home, data=None):
    home.mkdir(parents=True, exist_ok=True)
    day = date.today().isoformat()
    with closing(sqlite3.connect(home / "usage.db")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS calls(day TEXT, model TEXT, fee INTEGER)")
        periods = [("今日", day, amount("DAY_LIMIT")), ("本月", day[:7], amount("MONTH_LIMIT"))]
        if data:
            fee = amount(data.mode.upper() + "_FEE", "0" if data.mode == "local" else "")
            for _, start, limit in periods:
                spent, unknown = db.execute(
                    "SELECT coalesce(sum(fee),0), count(*)-count(fee) FROM calls WHERE day>=?",
                    (start,)).fetchone()
                if limit is not None and fee != 0 and (unknown or fee is None or spent + fee > limit):
                    raise HTTPException(429, "预算不足或费用未知，已停止调用")
            db.execute("INSERT INTO calls VALUES (?,?,?)", (day, data.model, fee))
        lines = []
        for label, start, limit in periods:
            rows = db.execute("SELECT model,count(*),sum(fee),count(fee) FROM calls WHERE day>=? GROUP BY model",
                              (start,)).fetchall()
            total = sum(row[1] for row in rows)
            cost = sum(row[2] or 0 for row in rows)
            cap = "不限" if limit is None else f"¥{limit/100:.2f}"
            unknown = "（另含未知费用）" if any(r[1] != r[3] for r in rows) else ""
            lines.append(f"{label} {total} 次 · 预估 ¥{cost/100:.2f}{unknown} / {cap}")
            lines.extend(f"{m} × {n} · " + (f"¥{f/100:.2f}" if n == k else "费用未知")
                         for m, n, f, k in rows)
        return "\n".join(lines)
