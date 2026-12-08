"""Checks every daily load runs on the feed before its rows are saved.

Rejected (not saved): no market or crop, no positive modal price, an
unreadable arrival date, or one in the future.

Saved but flagged `suspect`, which every read skips: a modal price outside the
row's own min..max, or ten times above or below that market's average for the
crop over the previous two weeks — the usual sign of a unit slip, Rs/kg typed
as Rs/quintal.

Logged only: duplicate rows in the feed (the last copy is kept), min and max
swapped (put back in order), late rows (an arrival date three or more days
before the load) and markets that reported in the last week but not today.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import Date, bindparam, text

from .prices import to_date

JUMP_RATIO = 10.0
JUMP_LOOKBACK_DAYS = 14
JUMP_MIN_DAYS = 3  # a baseline needs at least this many earlier days
LATE_AFTER_DAYS = 2
MISSING_LOOKBACK_DAYS = 7
MODAL_TOLERANCE = 0.005  # half a percent of rounding


@dataclass
class Issue:
    check: str
    severity: str  # "info" | "warn"
    detail: str
    rows: int = 1
    arrival_date: date | None = None
    state: str | None = None
    district: str | None = None
    market: str | None = None
    commodity: str | None = None


def pick(raw: dict, *names: str) -> str:
    """The first non-empty field among the spellings the portal has used."""
    for name in names:
        value = raw.get(name)
        if value not in (None, ""):
            return str(value).strip()
    return ""


def parse_arrival_date(value: str) -> date | None:
    """Agmarknet writes 08/12/2026; older dumps and our own files use ISO."""
    value = (value or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(value[:10], fmt).date()
        except ValueError:
            continue
    return None


def _number(value: str) -> float | None:
    try:
        return float(value.replace(",", ""))
    except (AttributeError, ValueError):
        return None


def reject_reason(raw: dict, arrival: date | None, run_day: date) -> str | None:
    """Why a feed row cannot be stored, or None when it can."""
    if not pick(raw, "market", "Market") or not pick(raw, "commodity", "Commodity"):
        return "no market or commodity"
    if not pick(raw, "state", "State") or not pick(raw, "district", "District"):
        return "no state or district"
    modal = _number(pick(raw, "modal_price", "Modal_Price", "modal_x0020_price"))
    if modal is None or modal <= 0:
        return "no positive modal price"
    if arrival is None:
        return "unreadable arrival date"
    if arrival > run_day + timedelta(days=1):
        return "arrival date in the future"
    return None


def min_max_swapped(raw: dict) -> bool:
    low = _number(pick(raw, "min_price", "Min_Price", "min_x0020_price"))
    high = _number(pick(raw, "max_price", "Max_Price", "max_x0020_price"))
    return low is not None and high is not None and low > high > 0


def modal_outside_range(row: dict) -> bool:
    low, high, modal = row["min_price"], row["max_price"], row["modal_price"]
    return modal < low * (1 - MODAL_TOLERANCE) or modal > high * (1 + MODAL_TOLERANCE)


def is_jump(modal: float, baseline: float) -> bool:
    return baseline > 0 and (modal >= baseline * JUMP_RATIO or modal <= baseline / JUMP_RATIO)


def series_key(row: dict) -> tuple:
    return (row["state"], row["district_key"], row["market"], row["commodity"],
            row["variety"], row["grade"])


# Each market's average modal price per crop over the two weeks before `day`.
# The unique key allows one row per series per day, so COUNT(*) is the number
# of days. COUNT(DISTINCT arrival_date) gives the same number but measured
# slower on PostgreSQL (docs/DATABASE.md).
BASELINE_SQL = text(
    """
SELECT state, district_key, market, commodity, variety, grade,
       AVG(modal_price) AS baseline,
       COUNT(*)         AS days
FROM mandi_prices
WHERE arrival_date BETWEEN :since AND :before
  AND quality = 'ok'
GROUP BY state, district_key, market, commodity, variety, grade
"""
).bindparams(bindparam("since", type_=Date), bindparam("before", type_=Date))


def price_baselines(conn, day: date) -> dict[tuple, float]:
    rows = conn.execute(
        BASELINE_SQL,
        {"since": day - timedelta(days=JUMP_LOOKBACK_DAYS), "before": day - timedelta(days=1)},
    ).mappings().all()
    return {
        (r["state"], r["district_key"], r["market"], r["commodity"], r["variety"], r["grade"]):
            float(r["baseline"])
        for r in rows
        if int(r["days"]) >= JUMP_MIN_DAYS
    }


# Markets that reported in the week before `day` and have no row on `day`.
MISSING_MARKETS_SQL = text(
    """
SELECT p.state, MIN(p.district) AS district, p.market
FROM mandi_prices p
WHERE p.arrival_date BETWEEN :since AND :before
  AND NOT EXISTS (
      SELECT 1
      FROM mandi_prices t
      WHERE t.arrival_date = :day
        AND t.state = p.state
        AND t.district_key = p.district_key
        AND t.market = p.market
  )
GROUP BY p.state, p.district_key, p.market
ORDER BY p.state, p.market
"""
).bindparams(
    bindparam("since", type_=Date), bindparam("before", type_=Date), bindparam("day", type_=Date)
)


def missing_markets(conn, day: date) -> list[dict]:
    rows = conn.execute(
        MISSING_MARKETS_SQL,
        {
            "since": day - timedelta(days=MISSING_LOOKBACK_DAYS),
            "before": day - timedelta(days=1),
            "day": day,
        },
    ).mappings().all()
    return [dict(row) for row in rows]


def per_state(check: str, severity: str, counts: dict[str, int], what: str,
              day: date | None = None, examples: dict[str, list[str]] | None = None) -> list[Issue]:
    """One issue per state rather than per row, so a bad day stays readable."""
    issues = []
    for state, count in sorted(counts.items()):
        names = (examples or {}).get(state, [])
        sample = f": {', '.join(names[:5])}" + (f" and {len(names) - 5} more" if len(names) > 5 else "")
        issues.append(Issue(
            check=check, severity=severity, rows=count, arrival_date=day, state=state,
            detail=f"{count} {what}" + (sample if names else ""),
        ))
    return issues


__all__ = [
    "Issue", "parse_arrival_date", "reject_reason", "min_max_swapped", "modal_outside_range",
    "is_jump", "series_key", "price_baselines", "missing_markets", "per_state", "pick", "to_date",
]
