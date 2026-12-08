"""Reads and writes on the price history table, written out in plain SQL.

Each query is written out rather than generated, so it can be read, EXPLAINed
and tuned as it runs. All of them work on PostgreSQL and on SQLite.
"""

from __future__ import annotations

import logging
import re
from datetime import date, timedelta

from sqlalchemy import Date, DateTime, bindparam, text

from ..schemas import PriceRecord
from .engine import get_engine, mark_unavailable

logger = logging.getLogger(__name__)

UPSERT_CHUNK = 1000


def district_key(name: str | None) -> str:
    """The district name as lookups compare it: trimmed, single-spaced, lower case."""
    return re.sub(r"\s+", " ", (name or "").strip()).casefold()


def to_date(value) -> date | None:
    """A date from what a driver returns: a date (psycopg) or ISO text (SQLite)."""
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


# Re-loading a day replaces its rows instead of duplicating them, so a load
# that failed halfway can simply be run again.
UPSERT_SQL = text(
    """
INSERT INTO mandi_prices
    (arrival_date, state, district, district_key, market, commodity, variety, grade,
     min_price, max_price, modal_price, quality, load_id, loaded_at)
VALUES
    (:arrival_date, :state, :district, :district_key, :market, :commodity, :variety, :grade,
     :min_price, :max_price, :modal_price, :quality, :load_id, :loaded_at)
ON CONFLICT (arrival_date, state, district_key, market, commodity, variety, grade)
DO UPDATE SET
    min_price   = excluded.min_price,
    max_price   = excluded.max_price,
    modal_price = excluded.modal_price,
    quality     = excluded.quality,
    load_id     = excluded.load_id,
    loaded_at   = excluded.loaded_at
"""
).bindparams(
    bindparam("arrival_date", type_=Date),
    bindparam("loaded_at", type_=DateTime(timezone=True)),
)


def upsert_rows(conn, rows: list[dict]) -> None:
    for start in range(0, len(rows), UPSERT_CHUNK):
        conn.execute(UPSERT_SQL, rows[start:start + UPSERT_CHUNK])


ROWS_ON_DATES_SQL = text(
    "SELECT COUNT(*) FROM mandi_prices WHERE arrival_date IN :dates"
).bindparams(bindparam("dates", expanding=True, type_=Date))


def count_rows_on(conn, dates: list[date]) -> int:
    if not dates:
        return 0
    return int(conn.execute(ROWS_ON_DATES_SQL, {"dates": dates}).scalar() or 0)


def _history_sql(by_state: bool, by_district: bool):
    where = ["commodity = :commodity"]
    if by_state:
        where.append("state = :state")
    if by_district:
        where.append("district_key = :district_key")
    where += ["arrival_date BETWEEN :since AND :until", "quality = 'ok'"]
    return text(
        f"""
SELECT arrival_date, state, district, market, commodity, variety, grade,
       min_price, max_price, modal_price
FROM mandi_prices
WHERE {' AND '.join(where)}
ORDER BY arrival_date, market
"""
    ).bindparams(bindparam("since", type_=Date), bindparam("until", type_=Date))


def history(
    commodity: str,
    state: str | None = None,
    district: str | None = None,
    days: int = 45,
    until: date | None = None,
) -> list[PriceRecord]:
    """Stored real records for a crop in a state or district, oldest first.

    Empty when the store is off, the place is unknown or the database cannot be
    reached: the caller then falls back to the sample series, so a database
    outage degrades answers instead of failing them.
    """
    if not commodity or not (state or district):
        return []
    until = until or date.today()
    params = {
        "commodity": commodity,
        "state": state,
        "district_key": district_key(district),
        "since": until - timedelta(days=max(1, days) - 1),
        "until": until,
    }
    try:
        engine = get_engine()
        if engine is None:
            return []
        with engine.connect() as conn:
            rows = conn.execute(_history_sql(bool(state), bool(district)), params).mappings().all()
    except Exception as exc:  # database down, credentials wrong, …
        logger.warning("Price store unavailable (%s); using the sample series", exc)
        mark_unavailable()
        return []
    return [
        PriceRecord(
            state=row["state"],
            district=row["district"],
            market=row["market"],
            commodity=row["commodity"],
            variety=row["variety"],
            grade=row["grade"],
            arrival_date=to_date(row["arrival_date"]).isoformat(),
            min_price=float(row["min_price"]),
            max_price=float(row["max_price"]),
            modal_price=float(row["modal_price"]),
            source="agmarknet",
        )
        for row in rows
    ]


# --------------------------------------------------------------------------- #
# Questions answered in SQL (used by `python -m app.jobs.price_report`)
# --------------------------------------------------------------------------- #
BEST_MANDIS_SQL = text(
    """
SELECT market, district, modal_price, min_price, max_price
FROM mandi_prices
WHERE commodity = :commodity
  AND state = :state
  AND arrival_date = :day
  AND quality = 'ok'
ORDER BY modal_price DESC
LIMIT :limit
"""
).bindparams(bindparam("day", type_=Date))

# Averages over the last 7, 14 and 30 reporting days, one row per day.
MOVING_AVERAGES_SQL = text(
    """
WITH daily AS (
    SELECT arrival_date, AVG(modal_price) AS modal
    FROM mandi_prices
    WHERE commodity = :commodity
      AND state = :state
      AND district_key = :district_key
      AND arrival_date BETWEEN :since AND :until
      AND quality = 'ok'
    GROUP BY arrival_date
)
SELECT arrival_date,
       modal,
       AVG(modal) OVER (ORDER BY arrival_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)  AS avg_7,
       AVG(modal) OVER (ORDER BY arrival_date ROWS BETWEEN 13 PRECEDING AND CURRENT ROW) AS avg_14,
       AVG(modal) OVER (ORDER BY arrival_date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW) AS avg_30
FROM daily
ORDER BY arrival_date
"""
).bindparams(bindparam("since", type_=Date), bindparam("until", type_=Date))

# How far apart the state's mandis were each day: what choosing the right
# mandi was worth.
SPREAD_SQL = text(
    """
SELECT arrival_date,
       COUNT(*)         AS markets,
       MIN(modal_price) AS low,
       MAX(modal_price) AS high,
       AVG(modal_price) AS mean
FROM mandi_prices
WHERE commodity = :commodity
  AND state = :state
  AND arrival_date BETWEEN :since AND :until
  AND quality = 'ok'
GROUP BY arrival_date
ORDER BY arrival_date
"""
).bindparams(bindparam("since", type_=Date), bindparam("until", type_=Date))


def best_mandis(conn, commodity: str, state: str, day: date, limit: int = 5) -> list[dict]:
    rows = conn.execute(
        BEST_MANDIS_SQL, {"commodity": commodity, "state": state, "day": day, "limit": limit}
    ).mappings().all()
    return [dict(row) for row in rows]


def moving_averages(
    conn, commodity: str, state: str, district: str, until: date, days: int = 60
) -> list[dict]:
    rows = conn.execute(
        MOVING_AVERAGES_SQL,
        {
            "commodity": commodity,
            "state": state,
            "district_key": district_key(district),
            "since": until - timedelta(days=days - 1),
            "until": until,
        },
    ).mappings().all()
    return [{**dict(row), "arrival_date": to_date(row["arrival_date"])} for row in rows]


def spread_by_day(conn, commodity: str, state: str, until: date, days: int = 30) -> list[dict]:
    rows = conn.execute(
        SPREAD_SQL,
        {
            "commodity": commodity,
            "state": state,
            "since": until - timedelta(days=days - 1),
            "until": until,
        },
    ).mappings().all()
    return [{**dict(row), "arrival_date": to_date(row["arrival_date"])} for row in rows]
