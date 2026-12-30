"""Read-only E5 evidence guard for the opt-in F2 workbench, not the authority."""
from contextlib import contextmanager
from dataclasses import dataclass
import re
import sqlite3

from fastapi import HTTPException
from sqlalchemy import event

TABLES = (
    "cognitive_tasks", "verification", "e3_evaluation_attempts",
    "e4_projects", "e4_project_task_index", "e4_project_credit",
    "e4_artifact_versions", "e4_provenance_claims", "e5_progress_state",
    "e5_building_stage_state", "e5_building_stage_events",
)
TARGET = re.compile(r"\b(?:" + "|".join(TABLES) + r")\b", re.I)


@dataclass(frozen=True)
class HistoryBudget:
    rows: int = 16384
    row_bytes: int = 2 * 1024 * 1024
    total_bytes: int = 16 * 1024 * 1024
    read_rows: int = 131072
    read_bytes: int = 96 * 1024 * 1024


def unavailable():
    return HTTPException(503, "E5 evidence history unavailable within the summary read budget")


def quote(s):
    return '"' + s.replace('"', '""') + '"'


def inventory(db, budget):
    left_rows, left_bytes = budget.rows, budget.total_bytes
    for table in TABLES:
        kind = db.exec_driver_sql("SELECT type FROM sqlite_master WHERE name=?", (table,)).scalar()
        if kind is None:
            continue  # the unchanged authority decides what absence means
        if kind != "table":
            raise unavailable()
        cols = db.exec_driver_sql("SELECT name FROM pragma_table_info(?) LIMIT 65", (table,)).scalars().all()
        if not 0 < len(cols) <= 64:
            raise unavailable()
        # SQLite's octet_length(column) uses cell length metadata for TEXT/BLOB.
        # LIMIT before aggregation; no history payload crosses into Python.
        size = "+".join("coalesce(octet_length(" + quote(k) + "),0)" for k in cols)
        nr, largest, total = db.exec_driver_sql(
            f"SELECT count(*),coalesce(max(n),0),coalesce(sum(n),0) FROM "
            f"(SELECT {size} AS n FROM {quote(table)} LIMIT ?)", (left_rows + 1,)
        ).one()
        if nr > left_rows or total > left_bytes or largest > budget.row_bytes:
            raise unavailable()
        left_rows -= nr
        left_bytes -= total


@contextmanager
def history_guard(db, fence, budget=HistoryBudget()):
    if db.info.get("compact_anchor_fence") is not fence or db.exec_driver_sql("PRAGMA query_only").scalar() != 1:
        raise unavailable()
    raw = db.connection.driver_connection
    if not isinstance(raw, sqlite3.Connection) or not hasattr(raw, "setlimit"):
        raise unavailable()
    inventory(db, budget)
    old_limit = raw.getlimit(sqlite3.SQLITE_LIMIT_LENGTH)
    hard_limit = min(old_limit, max(8 * 1024 * 1024, budget.row_bytes + 65536))
    used_rows = 0
    used_bytes = 0

    def consume(cursor, row):
        nonlocal used_rows, used_bytes
        n = sum(len(v.encode("utf-8")) if isinstance(v, str) else
                len(v) if isinstance(v, bytes) else 0 if v is None else 8 for v in row)
        used_rows += 1
        used_bytes += n
        if n > budget.row_bytes or used_rows > budget.read_rows or used_bytes > budget.read_bytes:
            raise unavailable()
        return row

    def intercept(_db, cursor, statement, params, context, many):
        tracked = statement.lstrip().lower().startswith(("select", "with")) and TARGET.search(statement)
        if tracked:
            cursor.row_factory = consume

    event.listen(db, "before_cursor_execute", intercept)
    try:
        # A nested unrelated query may run while an outer history cursor is live.
        # Keep its SQLite per-value ceiling armed until all authority reads finish.
        raw.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, hard_limit)
        yield
    finally:
        event.remove(db, "before_cursor_execute", intercept)
        raw.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, old_limit)
