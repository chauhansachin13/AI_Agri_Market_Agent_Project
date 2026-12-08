"""Weekly retrain: fit the forecaster on real prices and keep its scores.

    python -m app.jobs.retrain_forecasts                 # every series with enough real days
    python -m app.jobs.retrain_forecasts --min-days 42

For each crop and district with at least --min-days days of real prices in the
store, it:

1. backtests on the last four weeks: fits on the days before each week,
   forecasts that week, and compares with what the mandis reported, next to
   the naive forecast that repeats last week's average level;
2. chooses the ridge penalty on the whole series;
3. writes one row to `forecast_runs`.

The forecast tool then reuses the stored penalty for that series and quotes the
scores, so an answer says whether the model beat the naive forecast on real
prices, not on the sample series.
"""

from __future__ import annotations

import argparse
import logging
import statistics
import sys
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import Date, bindparam, text

from ..config import get_settings
from ..forecast.models import MIN_TRAINING_POINTS, SeasonalNaiveForecaster, TunedRidgeForecaster
from ..store import get_engine, prices
from ..store.forecasts import save_runs
from ..tools.forecast_tool import series_start_day
from ..tools.prediction_tool import _daily_modal_series

logger = logging.getLogger("retrain_forecasts")

HORIZON = 7
FOLDS = 4

SERIES_SQL = text(
    """
SELECT commodity, state, district_key,
       MIN(district)                AS district,
       COUNT(DISTINCT arrival_date) AS days,
       MIN(arrival_date)            AS first_date,
       MAX(arrival_date)            AS last_date
FROM mandi_prices
WHERE quality = 'ok'
  AND arrival_date BETWEEN :since AND :until
GROUP BY commodity, state, district_key
HAVING COUNT(DISTINCT arrival_date) >= :min_days
ORDER BY commodity, state, district_key
"""
).bindparams(bindparam("since", type_=Date), bindparam("until", type_=Date))


def _mape(points, actual: list[float]) -> float:
    return sum(abs(p.value - a) / a for p, a in zip(points, actual) if a) / len(actual) * 100


def backtest(series: list[float], start_day: int, folds: int = FOLDS,
             horizon: int = HORIZON) -> dict:
    """Forecast each of the last `folds` weeks from the days before it."""
    model_errors: list[float] = []
    naive_errors: list[float] = []
    covered = points = 0
    for fold in range(folds, 0, -1):
        origin = len(series) - fold * horizon
        if origin < MIN_TRAINING_POINTS + horizon:
            continue
        train, actual = series[:origin], series[origin:origin + horizon]
        forecast = TunedRidgeForecaster().fit_predict(train, horizon, start_day)
        naive = SeasonalNaiveForecaster().fit_predict(train, horizon)
        model_errors.append(_mape(forecast.points, actual))
        naive_errors.append(_mape(naive.points, actual))
        for point, value in zip(forecast.points, actual):
            points += 1
            covered += point.lower <= value <= point.upper
    if not model_errors:
        return {"windows": 0, "mape": None, "naive_mape": None, "interval_coverage": None}
    return {
        "windows": len(model_errors),
        "mape": round(statistics.mean(model_errors), 3),
        "naive_mape": round(statistics.mean(naive_errors), 3),
        "interval_coverage": round(covered / points, 3),
    }


def run_weekly_retrain(min_days: int = 42, history_days: int = 180,
                       today: date | None = None) -> dict:
    engine = get_engine()
    if engine is None:
        raise RuntimeError("DATABASE_URL is not set, so there are no real prices to train on")
    today = today or date.today()
    started = datetime.now(timezone.utc)
    batch = started.isoformat(timespec="seconds")
    with engine.connect() as conn:
        found = conn.execute(SERIES_SQL, {
            "since": today - timedelta(days=history_days - 1), "until": today, "min_days": min_days,
        }).mappings().all()

    runs: list[dict] = []
    for item in found:
        records = prices.history(item["commodity"], item["state"], item["district"],
                                 days=history_days, until=today)
        series = _daily_modal_series(records)
        if len(series) < MIN_TRAINING_POINTS:
            continue
        start_day = series_start_day(records)
        scores = backtest(series, start_day)
        runs.append({
            "batch": batch,
            "trained_at": started,
            "commodity": item["commodity"],
            "state": item["state"],
            "district": item["district"],
            "district_key": item["district_key"],
            "days": int(item["days"]),
            "first_date": prices.to_date(item["first_date"]),
            "last_date": prices.to_date(item["last_date"]),
            "model": TunedRidgeForecaster.name,
            "penalty": TunedRidgeForecaster().choose_penalty(series, start_day),
            **scores,
        })
    with engine.begin() as conn:
        save_runs(conn, runs)

    scored = [r for r in runs if r["mape"] is not None]
    return {
        "batch": batch,
        "series": len(runs),
        "scored": len(scored),
        "median_mape": statistics.median(r["mape"] for r in scored) if scored else None,
        "median_naive_mape": statistics.median(r["naive_mape"] for r in scored) if scored else None,
        "beat_naive": sum(r["mape"] < r["naive_mape"] for r in scored),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--min-days", type=int, default=42,
                        help="real days a series needs before it is retrained (default 42)")
    parser.add_argument("--history-days", type=int, default=180,
                        help="how far back each series is read (default 180)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=get_settings().log_level, format="%(levelname)s %(name)s: %(message)s")
    if get_engine() is None:
        print("DATABASE_URL is not set, so there are no real prices to train on.", file=sys.stderr)
        return 2
    try:
        result = run_weekly_retrain(args.min_days, args.history_days)
    except Exception as exc:
        logger.error("retrain failed: %s", exc)
        return 1
    if not result["scored"]:
        print(f"retrain {result['batch']}: {result['series']} series, none with enough real "
              f"days to backtest yet")
        return 0
    print(
        f"retrain {result['batch']}: {result['series']} series; backtest MAPE median "
        f"{result['median_mape']:.2f}% against {result['median_naive_mape']:.2f}% for the naive "
        f"forecast; the model beat naive on {result['beat_naive']} of {result['scored']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
