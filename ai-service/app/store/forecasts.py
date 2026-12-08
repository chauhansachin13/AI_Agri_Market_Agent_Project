"""Scores of the weekly forecast retrain, and the latest run for one series."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import insert, select

from .engine import get_engine, mark_unavailable
from .prices import district_key
from .schema import forecast_runs

logger = logging.getLogger(__name__)


@dataclass
class ForecastRun:
    trained_at: datetime
    days: int
    penalty: float | None
    mape: float | None
    naive_mape: float | None
    interval_coverage: float | None
    windows: int


def save_runs(conn, rows: list[dict]) -> None:
    if rows:
        conn.execute(insert(forecast_runs), rows)


def latest_run(commodity: str, state: str | None, district: str | None,
               max_age_days: int = 8) -> ForecastRun | None:
    """The newest retrain of this series, if one ran in the last `max_age_days`."""
    if not (commodity and state and district):
        return None
    since = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    query = (
        select(forecast_runs)
        .where(
            forecast_runs.c.commodity == commodity,
            forecast_runs.c.state == state,
            forecast_runs.c.district_key == district_key(district),
            forecast_runs.c.trained_at >= since,
        )
        .order_by(forecast_runs.c.trained_at.desc())
        .limit(1)
    )
    try:
        engine = get_engine()
        if engine is None:
            return None
        with engine.connect() as conn:
            row = conn.execute(query).mappings().first()
    except Exception as exc:
        logger.warning("Price store unavailable (%s); forecasting without the retrain", exc)
        mark_unavailable()
        return None
    if row is None:
        return None
    return ForecastRun(
        trained_at=row["trained_at"],
        days=row["days"],
        penalty=row["penalty"],
        mape=row["mape"],
        naive_mape=row["naive_mape"],
        interval_coverage=row["interval_coverage"],
        windows=row["windows"],
    )
