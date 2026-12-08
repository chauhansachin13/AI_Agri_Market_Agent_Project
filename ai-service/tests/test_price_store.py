"""The price history store: daily load, data checks, real-history reads and the
weekly retrain. Every test runs on its own SQLite file. To run the same tests on
PostgreSQL, point PRICE_STORE_TEST_URL at a throwaway database: each test
empties the store's tables there first."""

from __future__ import annotations

import json
import math
import os
import time
from datetime import date, timedelta

import pytest
from sqlalchemy import text

from app.config import get_settings
from app.data import agmarknet_gov
from app.forecast.models import TunedRidgeForecaster
from app.jobs import ingest_prices, price_report, retrain_forecasts
from app.schemas import PriceRecord
from app.store import get_engine, reset_engine
from app.store.status import store_status
from app.tools.forecast_tool import forecast_price
from app.tools.prediction_tool import _daily_modal_series

DAY = date(2026, 12, 8)


def raw(day: date, market: str = "Patna Mandi", commodity: str = "Wheat", modal: float = 2500,
        low: float | None = None, high: float | None = None, state: str = "Bihar",
        district: str = "Patna", variety: str = "Dara") -> dict:
    """One record as data.gov.in returns it: strings, and a dd/mm/yyyy date."""
    return {
        "state": state, "district": district, "market": market, "commodity": commodity,
        "variety": variety, "grade": "FAQ", "arrival_date": day.strftime("%d/%m/%Y"),
        "min_price": str(modal - 100 if low is None else low),
        "max_price": str(modal + 100 if high is None else high),
        "modal_price": str(modal),
    }


@pytest.fixture
def db(monkeypatch, tmp_path):
    url = os.getenv("PRICE_STORE_TEST_URL") or f"sqlite:///{tmp_path / 'prices.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    reset_engine()
    engine = get_engine()
    if engine.dialect.name != "sqlite":
        with engine.begin() as conn:
            conn.execute(text(
                "TRUNCATE mandi_prices, quality_issues, forecast_runs, load_runs RESTART IDENTITY"
            ))
    yield engine
    reset_engine()


def seed(days: int, until: date, markets=("Patna Mandi", "Danapur"), base: float = 2400.0,
         commodity: str = "Wheat") -> None:
    """Load `days` consecutive days, one load per day, as the daily job would."""
    for offset in range(days - 1, -1, -1):
        day = until - timedelta(days=offset)
        step = days - 1 - offset
        level = base + 4.0 * step + 60.0 * math.sin(step / 3)
        ingest_prices.run_daily_load(
            [raw(day, market=m, commodity=commodity, modal=round(level + 15 * k, 2))
             for k, m in enumerate(markets)],
            run_day=day,
        )


def scalar(engine, sql: str, **params):
    with engine.connect() as conn:
        return conn.execute(text(sql), params).scalar()


def issues(engine) -> dict[str, int]:
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT check_name, SUM(row_count) FROM quality_issues GROUP BY check_name"
        )).all()
    return {name: int(count) for name, count in rows}


# --------------------------------------------------------------------------- #
# Off by default
# --------------------------------------------------------------------------- #
def test_store_is_off_without_a_database_url():
    assert get_engine() is None
    history = agmarknet_gov.fetch_price_history("Wheat", "Bihar", "Patna", days=10)
    assert history and {r.source for r in history} == {"sample"}
    assert store_status() == {"store": "off", "history": "bundled sample series"}


def test_an_unreachable_database_falls_back_to_the_sample_series(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://agri:none@127.0.0.1:1/agri")
    get_settings.cache_clear()
    reset_engine()
    history = agmarknet_gov.fetch_price_history("Wheat", "Bihar", "Patna", days=10)
    assert {r.source for r in history} == {"sample"}
    started = time.monotonic()
    agmarknet_gov.fetch_price_history("Wheat", "Bihar", "Patna", days=10)
    assert time.monotonic() - started < 1.0  # not retried for a minute
    assert store_status()["store"] == "error"


# --------------------------------------------------------------------------- #
# Daily load
# --------------------------------------------------------------------------- #
def test_a_load_saves_rows_and_logs_the_run(db):
    summary = ingest_prices.run_daily_load(
        [raw(DAY), raw(DAY, market="Danapur", modal=2450)], run_day=DAY)
    assert (summary.status, summary.saved, summary.new, summary.rejected) == ("ok", 2, 2, 0)
    assert summary.arrival_date == DAY
    assert scalar(db, "SELECT COUNT(*) FROM mandi_prices") == 2
    assert scalar(db, "SELECT status FROM load_runs") == "ok"
    assert "saved 2 (2 new)" in summary.line()


def test_reloading_a_day_replaces_its_rows(db):
    ingest_prices.run_daily_load([raw(DAY, modal=2500)], run_day=DAY)
    again = ingest_prices.run_daily_load([raw(DAY, modal=2520)], run_day=DAY)
    assert (again.saved, again.new) == (1, 0)
    assert scalar(db, "SELECT COUNT(*) FROM mandi_prices") == 1
    assert scalar(db, "SELECT modal_price FROM mandi_prices") == 2520


def test_a_dry_run_saves_nothing(db):
    summary = ingest_prices.run_daily_load([raw(DAY)], run_day=DAY, dry_run=True)
    assert summary.saved == 1 and summary.dry_run
    assert scalar(db, "SELECT COUNT(*) FROM mandi_prices") == 0
    assert scalar(db, "SELECT COUNT(*) FROM load_runs") == 0


def test_unusable_rows_are_rejected_and_counted(db):
    bad_date = raw(DAY)
    bad_date["arrival_date"] = "31/02/2026"
    rows = [
        raw(DAY),
        {**raw(DAY), "market": ""},
        {**raw(DAY, market="Danapur"), "modal_price": "0"},
        bad_date,
        raw(DAY + timedelta(days=5), market="Barh"),
    ]
    summary = ingest_prices.run_daily_load(rows, run_day=DAY)
    assert (summary.saved, summary.rejected) == (1, 4)
    assert issues(db)["rejected"] == 4


def test_modal_outside_min_max_is_kept_but_never_read(db):
    summary = ingest_prices.run_daily_load(
        [raw(DAY), raw(DAY, market="Danapur", modal=3000, low=2000, high=2500)], run_day=DAY)
    assert summary.suspect == 1
    assert issues(db)["modal_outside_range"] == 1
    assert scalar(db, "SELECT quality FROM mandi_prices WHERE market = 'Danapur'") == "suspect"


def test_a_tenfold_jump_is_flagged(db):
    seed(14, until=DAY - timedelta(days=1))
    summary = ingest_prices.run_daily_load(
        [raw(DAY, modal=25000, low=24000, high=26000), raw(DAY, market="Danapur", modal=2500)],
        run_day=DAY)
    assert summary.suspect == 1
    assert issues(db)["price_jump"] == 1
    with db.connect() as conn:
        detail = conn.execute(text(
            "SELECT detail FROM quality_issues WHERE check_name = 'price_jump'")).scalar()
    assert "two-week average" in detail


def test_late_rows_duplicates_swaps_and_missing_markets_are_logged(db):
    seed(7, until=DAY - timedelta(days=1))  # Patna Mandi and Danapur every day
    rows = [
        raw(DAY, modal=2500),
        raw(DAY, modal=2510),  # the same row twice: the last copy wins
        raw(DAY, market="Barh", modal=2480, low=2550, high=2400),  # min above max
        raw(DAY - timedelta(days=5), commodity="Onion", modal=1800),  # five days late
    ]
    ingest_prices.run_daily_load(rows, run_day=DAY)
    found = issues(db)
    assert found["duplicate"] == 1
    assert found["min_max_swapped"] == 1
    assert found["late"] == 1
    assert found["missing_market"] == 1  # Danapur reported all week, not today
    assert scalar(db, "SELECT modal_price FROM mandi_prices "
                      "WHERE market = 'Patna Mandi' AND commodity = 'Wheat' "
                      "AND arrival_date = :day", day=DAY.isoformat()) == 2510
    low, high = (scalar(db, f"SELECT {col} FROM mandi_prices WHERE market = 'Barh'")
                 for col in ("min_price", "max_price"))
    assert low < high


def test_a_failed_load_rolls_back_and_is_logged(db, monkeypatch):
    def broken(conn, rows):
        raise RuntimeError("disk full")

    monkeypatch.setattr(ingest_prices.prices, "upsert_rows", broken)
    with pytest.raises(RuntimeError):
        ingest_prices.run_daily_load([raw(DAY)], run_day=DAY)
    assert scalar(db, "SELECT COUNT(*) FROM mandi_prices") == 0
    assert scalar(db, "SELECT status FROM load_runs") == "failed"
    assert scalar(db, "SELECT note FROM load_runs") == "disk full"


# --------------------------------------------------------------------------- #
# Reading real history
# --------------------------------------------------------------------------- #
def test_history_turns_real_once_enough_days_are_stored(db):
    today = date.today()
    seed(13, until=today)
    assert {r.source for r in agmarknet_gov.fetch_price_history("Wheat", "Bihar", "Patna", 30)} \
        == {"sample"}
    seed(14, until=today)
    history = agmarknet_gov.fetch_price_history("Wheat", "Bihar", "patna ", 30)
    assert {r.source for r in history} == {"agmarknet"}
    assert len({r.arrival_date for r in history}) == 14
    assert all(len(r.arrival_date) == 10 and r.arrival_date[4] == "-" for r in history)


def test_suspect_rows_stay_out_of_history(db):
    today = date.today()
    seed(14, until=today - timedelta(days=1))
    ingest_prices.run_daily_load(
        [raw(today, modal=25000, low=24000, high=26000), raw(today, market="Danapur", modal=2500)],
        run_day=today)
    history = agmarknet_gov.fetch_price_history("Wheat", "Bihar", "Patna", 30)
    assert max(r.modal_price for r in history) < 10000


def test_closed_days_carry_the_last_price_over():
    def record(day: str, modal: float) -> PriceRecord:
        return PriceRecord(state="Bihar", district="Patna", market="Patna Mandi", commodity="Wheat",
                           arrival_date=day, min_price=modal, max_price=modal, modal_price=modal)

    records = [record("2026-12-01", 100), record("2026-12-03", 110), record("2026-12-04", 120)]
    assert _daily_modal_series(records) == [100, 100, 110, 120]
    # A gap longer than a week is left alone rather than invented.
    assert _daily_modal_series([record("2026-11-01", 90), record("2026-12-01", 100)]) == [90, 100]


# --------------------------------------------------------------------------- #
# Weekly retrain
# --------------------------------------------------------------------------- #
def test_weekly_retrain_scores_each_series_and_the_forecast_uses_it(db):
    today = date.today()
    seed(60, until=today)
    result = retrain_forecasts.run_weekly_retrain(min_days=42, today=today)
    assert (result["series"], result["scored"]) == (1, 1)
    with db.connect() as conn:
        run = conn.execute(text("SELECT * FROM forecast_runs")).mappings().one()
    assert run["penalty"] in TunedRidgeForecaster.PENALTIES
    assert run["windows"] == 4 and run["mape"] is not None and run["naive_mape"] is not None
    assert 0.0 <= run["interval_coverage"] <= 1.0

    forecast = forecast_price("Wheat", "Bihar", "Patna", horizon=7, prefer_neural=False)
    assert forecast.ok
    assert "Weekly retrain on real prices" in forecast.summary
    assert "from the weekly retrain on real prices" in forecast.summary


def test_series_without_enough_days_are_not_retrained(db):
    seed(20, until=date.today())
    assert retrain_forecasts.run_weekly_retrain(min_days=42)["series"] == 0


# --------------------------------------------------------------------------- #
# Command line, download and status
# --------------------------------------------------------------------------- #
def test_the_load_reads_a_saved_api_response(db, tmp_path, capsys):
    path = tmp_path / "day.json"
    path.write_text(json.dumps({"records": [raw(DAY), raw(DAY, market="Danapur")]}), "utf-8")
    assert ingest_prices.main(["--from-file", str(path), "--date", DAY.isoformat()]) == 0
    assert "saved 2 (2 new)" in capsys.readouterr().out
    assert scalar(db, "SELECT source FROM load_runs") == "file"


def test_jobs_without_a_database_exit_with_2():
    assert ingest_prices.main([]) == 2
    assert retrain_forecasts.main([]) == 2
    assert price_report.main(["--crop", "Wheat", "--state", "Bihar", "--district", "Patna"]) == 2


def test_the_download_reads_every_page(monkeypatch):
    monkeypatch.setenv("OFFLINE_MODE", "0")
    monkeypatch.setenv("AGMARKNET_API_KEY", "test-key")
    get_settings.cache_clear()
    pages = [raw(DAY, market=f"Market {i}") for i in range(5)]
    offsets = []

    class Response:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self.payload

    def fake_get(url, params, timeout):
        offsets.append(params["offset"])
        start = params["offset"]
        return Response({"total": 5, "records": pages[start:start + params["limit"]]})

    records = ingest_prices.fetch_all_records(page_size=2, get=fake_get)
    assert len(records) == 5 and offsets == [0, 2, 4]


def test_the_download_refuses_in_offline_mode():
    with pytest.raises(RuntimeError, match="OFFLINE_MODE"):
        ingest_prices.fetch_all_records()


def test_status_reports_the_last_load_and_retrain(db):
    seed(60, until=date.today())
    retrain_forecasts.run_weekly_retrain(min_days=42)
    status = store_status()
    assert status["store"] == "on"
    assert status["rows_stored"] == 120
    assert status["series_with_real_history"] == 1
    assert status["last_load"]["status"] == "ok"
    assert status["last_retrain"]["series"] == 1


def test_the_price_report_answers_from_sql(db, capsys):
    seed(30, until=DAY)
    code = price_report.main(["--crop", "Wheat", "--state", "Bihar", "--district", "Patna"])
    out = capsys.readouterr().out
    assert code == 0
    assert "Best mandis for Wheat in Bihar on 2026-12-08" in out
    assert "30-day" in out and "gap Rs" in out


def test_health_and_status_routes_report_the_store(db):
    from fastapi.testclient import TestClient

    from app.main import app

    seed(3, until=date.today())
    client = TestClient(app)
    assert client.get("/health").json()["price_store"] is True
    status = client.get("/data/status").json()
    assert status["store"] == "on" and status["rows_stored"] == 6
