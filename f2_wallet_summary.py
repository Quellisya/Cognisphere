"""Bounded, read-only F2 wallet summary; never settles or writes authority."""
from dataclasses import dataclass
from datetime import datetime
from fractions import Fraction
import json
import re
from zoneinfo import ZoneInfo
from sqlalchemy import text

import e7_economy as economy
import e7_growth_rules as rules
import surface_layout as surface


@dataclass(frozen=True)
class Budget:
    revisions: int = 8192
    weeks: int = 2048
    report_row_bytes: int = 128 * 1024
    report_total_bytes: int = 8 * 1024 * 1024
    wallet_bytes: int = 2 * 1024 * 1024
    fraction_bits: int = 8192


class WalletUnavailable(RuntimeError):
    """Do not substitute an empty/zero wallet for uncomputed state."""


def bounded_amount(value):
    # Authoritative DP normally is a finite JSON number from weekly.report.
    # Reject unbounded numeric exponents before constructing big integers.
    if type(value) not in (int, float, str):
        raise ValueError("invalid settled DP")
    raw = str(value)
    if len(raw) > 128:
        raise WalletUnavailable("weekly amount budget")
    exponent = re.search(r"[eE]([+-]?\d+)$", raw.strip().replace("_", ""))
    if exponent and abs(int(exponent[1])) > 128:
        raise WalletUnavailable("weekly exponent budget")
    return Fraction(raw)


def bounded_payload(db, statement, params):
    # The SELECT CASE is important: a too-large record is never transferred
    # into Python, even if changed between a size check and payload retrieval.
    row = db.execute(text(statement), params).one_or_none()
    if row is None:
        return None
    if row[2] is None or row[1] is None:
        raise WalletUnavailable("record byte budget")
    return row


def latest_weekly_total(db, budget):
    if not surface.has(db, "weekly_reports"):
        return 0, economy.ZERO
    total = economy.ZERO
    weeks = 0
    remaining = budget.report_total_bytes
    previous = object()
    # The composite primary index (week, revision) can be scanned backward.
    # Only newest revision per week contributes, exactly as latest_weekly.
    # Old payloads are NOT read; scan narrow metadata with a hard row count.
    rows = db.execute(text("""
        SELECT CASE WHEN octet_length(week) <= 64 THEN week END, revision
        FROM weekly_reports ORDER BY week DESC, revision DESC LIMIT :max_rows
        """), dict(max_rows=budget.revisions + 1))
    try:
        for index, (week, revision) in enumerate(rows):
            if index >= budget.revisions or week is None or type(revision) is not int:
                raise WalletUnavailable("weekly revision/key budget")
            if week == previous:
                continue
            if weeks >= budget.weeks:
                raise WalletUnavailable("weekly count budget")
            previous = week
            weeks += 1
            value = bounded_payload(db, """
                SELECT revision, octet_length(snapshot),
                    CASE WHEN octet_length(snapshot) <= :limit THEN snapshot END
                FROM weekly_reports WHERE week=:week AND revision=:revision
                """, dict(week=week, revision=revision,
                          limit=min(budget.report_row_bytes, remaining)))
            if value is None:
                raise WalletUnavailable("weekly record changed")
            remaining -= value[1]
            row = json.loads(value[2])
            # Retain original latest_weekly timezone/date/amount validation.
            economy.iso(datetime.fromisoformat(row["end_exclusive"]).replace(tzinfo=ZoneInfo(row["timezone"])))
            amount = bounded_amount(row["dp"])
            if amount < 0:
                raise ValueError("invalid settled DP")
            total += amount
            if max(total.numerator.bit_length(), total.denominator.bit_length()) > budget.fraction_bits:
                raise WalletUnavailable("weekly exact sum budget")
    finally:
        rows.close()
    return weeks, total


def read_wallet(db, *, budget=Budget()):
    """Return (wallet DTO or None, ready/unrecorded/unavailable).

    Only an already query-only connection is accepted. The caller owns its
    active generation, transaction/optimistic commit fence and publication.
    No init, settlement, history updates, source generation or schema writes.
    """
    if db.exec_driver_sql("PRAGMA query_only").scalar() != 1:
        raise ValueError("wallet summary requires query-only database")
    try:
        # SQLite with octet_length can measure a stored TEXT/BLOB from its
        # page metadata without first decoding a large ledger snapshot. If a
        # runtime lacks this option, do not fall back to loading the whole row.
        if not db.scalar(text("SELECT 1 FROM pragma_function_list WHERE name='octet_length' LIMIT 1")):
            raise WalletUnavailable("SQLite byte-length capability unavailable")
        count, total = latest_weekly_total(db, budget)
        total = economy.wire(total)
        wallet = dict(weeklyLdp=total, balance=None, recorded=False, lotCount=None) if count else None
        if surface.has(db, economy.STATE):
            record = bounded_payload(db, f"""
                SELECT revision, octet_length(record),
                    CASE WHEN octet_length(record) <= :limit THEN record END
                FROM {economy.STATE} WHERE id=1
                """, dict(limit=budget.wallet_bytes))
            if record is not None:
                state = json.loads(record[2])
                # Same revision check as economy.load; preserve corruption
                # failure instead of silently misreporting as unrecorded.
                economy.need(state.get("revision") == record[0], 409, "Wallet revision corrupted")
                wallet = {k: state[k] for k in ("revision", "balance", "issued", "spent",
                                                "weeklyLdp", "initialLdp", "ruleVersion")}
                wallet["settledWeeklyLdp"] = wallet.pop("weeklyLdp")
                wallet.update(weeklyLdp=total, recorded=True)
                # The old projection loads rule_history just to test emptiness.
                # Existing approved-rules schema guarantees a real row.
                if not state["cursor"] and not (
                    surface.has(db, rules.RULES) and
                    db.scalar(text(f"SELECT 1 FROM {rules.RULES} LIMIT 1"))
                ):
                    wallet.update(balance=None, issued=None, spent=None)
                wallet["lotCount"] = len(state["lots"])
        return economy.json_safe(wallet), ("ready" if wallet is not None else "unrecorded")
    except WalletUnavailable:
        return None, "unavailable"