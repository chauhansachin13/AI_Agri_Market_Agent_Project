"""What the price store holds, for `GET /data/status`."""

from __future__ import annotations

import logging
from datetime import date, timedelta

from sqlalchemy import Date, bindparam, select, text

from ..config import get_settings
from .engine import get_engine, store_enabled
from .prices import to_date
from .schema import load_runs

logger = logging.getLogger(__name__)

TOTALS_SQL = text(
    "SELECT COUNT(*) AS rows_stored, MIN(arrival_date) AS first_day, MAX(arrival_date) AS last_day "
    "FROM mandi_prices"
)

ISSUES_SQL = text(
    """
SELECT check_name, severity, SUM(row_count) AS row_count
FROM quality_issues
WHERE load_id = :load_id
GROUP BY check_name, severity
ORDER BY check_name
"""
)

# Crop-and-district series with enough real days to replace the sample series.
READY_SQL = text(
    """
SELECT COUNT(*) FROM (
    SELECT commodity, state, district_key
    FROM mandi_prices
    WHERE quality = 'ok' AND arrival_date BETWEEN :since AND :until
    GROUP BY commodity, state, district_key
    HAVING COUNT(DISTINCT arrival_date) >= :min_days
) AS ready
"""
).bindparams(bindparam("since", type_=Date), bindparam("until", type_=Date))

RETRAIN_SQL = text(
    """
SELECT batch,
       COUNT(*)                                        AS series,
       AVG(mape)                                       AS mean_mape,
       AVG(naive_mape)                                 AS mean_naive_mape,
       SUM(CASE WHEN mape < naive_mape THEN 1 ELSE 0 END) AS beat_naive
FROM forecast_runs
WHERE batch = (SELECT MAX(batch) FROM forecast_runs)
  AND mape IS NOT NULL
GROUP BY batch
"""
)


def _iso(value) -> str | None:
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def store_status() -> dict:
    if not store_enabled():
        return {"store": "off", "history": "bundled sample series"}
    today = date.today()
    try:
        with get_engine().connect() as conn:
            totals = conn.execute(TOTALS_SQL).mappings().one()
            last = conn.execute(
                select(load_runs).order_by(load_runs.c.id.desc()).limit(1)
            ).mappings().first()
            issues = (
                conn.execute(ISSUES_SQL, {"load_id": last["id"]}).mappings().all() if last else []
            )
            ready = conn.execute(READY_SQL, {
                "since": today - timedelta(days=44),
                "until": today,
                "min_days": get_settings().history_min_real_days,
            }).scalar()
            retrain = conn.execute(RETRAIN_SQL).mappings().first()
    except Exception as exc:
        # The reason goes to the log, not to the caller: it can name hosts.
        logger.warning("Price store status failed: %s", exc)
        return {"store": "error", "detail": "the price database could not be reached"}

    return {
        "store": "on",
        "rows_stored": int(totals["rows_stored"] or 0),
        "first_day": _iso(to_date(totals["first_day"])),
        "last_day": _iso(to_date(totals["last_day"])),
        "series_with_real_history": int(ready or 0),
        "last_load": None if last is None else {
            "id": last["id"],
            "status": last["status"],
            "source": last["source"],
            "arrival_date": _iso(last["arrival_date"]),
            "started_at": _iso(last["started_at"]),
            "finished_at": _iso(last["finished_at"]),
            "rows_fetched": last["rows_fetched"],
            "rows_saved": last["rows_saved"],
            "rows_new": last["rows_new"],
            "rows_rejected": last["rows_rejected"],
            "rows_suspect": last["rows_suspect"],
            "issues": [
                {"check": row["check_name"], "severity": row["severity"],
                 "rows": int(row["row_count"] or 0)}
                for row in issues
            ],
        },
        "last_retrain": None if retrain is None else {
            "batch": retrain["batch"],
            "series": int(retrain["series"]),
            "mean_mape": round(float(retrain["mean_mape"]), 2),
            "mean_naive_mape": round(float(retrain["mean_naive_mape"]), 2),
            "beat_naive": int(retrain["beat_naive"] or 0),
        },
    }
