"""Daily load: the day's Agmarknet prices into the price history table.

    python -m app.jobs.ingest_prices                       # download from data.gov.in
    python -m app.jobs.ingest_prices --from-file day.json  # load a saved API response
    python -m app.jobs.ingest_prices --dry-run             # run the checks, save nothing

Run it once a day (a scheduled cloud job or cron), after the portal has
published the day's prices. It needs DATABASE_URL, and AGMARKNET_API_KEY unless
it reads a file. A whole load is one transaction: either every row is saved
together with its log entry, or nothing is, so a failed load can simply be run
again. Every run is logged in `load_runs`, and every problem the checks find
in `quality_issues` (see app/store/quality.py).
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import insert, update

from ..config import get_settings
from ..data import agmarknet_gov
from ..store import get_engine, prices, quality
from ..store.quality import Issue
from ..store.schema import load_runs, quality_issues

logger = logging.getLogger("ingest_prices")


@dataclass
class LoadSummary:
    load_id: int | None = None
    status: str = "running"
    arrival_date: date | None = None
    fetched: int = 0
    saved: int = 0
    new: int = 0
    rejected: int = 0
    suspect: int = 0
    dry_run: bool = False
    issues: Counter = field(default_factory=Counter)  # check name -> rows

    def line(self) -> str:
        checks = ", ".join(f"{name} {count}" for name, count in sorted(self.issues.items()))
        return (
            f"load {self.load_id or '-'} {self.status}{' (dry run, nothing saved)' if self.dry_run else ''}: "
            f"day {self.arrival_date or '-'}, fetched {self.fetched}, saved {self.saved} "
            f"({self.new} new), rejected {self.rejected}, suspect {self.suspect}"
            + (f"; checks: {checks}" if checks else "")
        )


# --------------------------------------------------------------------------- #
# Download
# --------------------------------------------------------------------------- #
def _get_json(get, url: str, params: dict, retries: int, timeout: float) -> dict:
    # Asks the portal itself, never through the service's reachability check:
    # the load runs once a day and must fail loudly when the portal is down.
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            response = get(url, params=params, timeout=timeout)
            response.raise_for_status()
            return response.json()
        except Exception as exc:  # network, HTTP or decode failure
            last_error = exc
            if attempt < retries - 1:
                time.sleep(2**attempt)
    # An HTTP error's text holds the request URL, and the key is in it.
    raise RuntimeError(
        f"Agmarknet request failed after {retries} tries: {agmarknet_gov._safe_error(last_error)}"
    )


def fetch_all_records(page_size: int | None = None, max_pages: int | None = None,
                      get=None) -> list[dict]:
    """Every record the portal currently publishes, page by page."""
    settings = get_settings()
    if settings.offline_mode:
        raise RuntimeError("OFFLINE_MODE is set, so nothing can be downloaded")
    if not settings.agmarknet_api_key:
        raise RuntimeError("AGMARKNET_API_KEY is not set")
    if get is None:
        import httpx

        get = httpx.get
    page_size = page_size or settings.ingest_page_size
    max_pages = max_pages or settings.ingest_max_pages
    url = f"{settings.agmarknet_base_url}/{settings.agmarknet_resource_id}"

    records: list[dict] = []
    for page in range(max_pages):
        payload = _get_json(
            get,
            url,
            {"api-key": settings.agmarknet_api_key, "format": "json",
             "limit": page_size, "offset": len(records)},
            settings.http_max_retries,
            settings.http_timeout_seconds,
        )
        batch = list(payload.get("records") or [])
        records.extend(batch)
        try:
            total = int(payload.get("total") or 0)
        except (TypeError, ValueError):
            total = 0
        logger.info("page %d: %d records (%d of %s)", page + 1, len(batch), len(records), total or "?")
        if not batch or (total and len(records) >= total):
            return records
    logger.warning("stopped after %d pages; raise INGEST_MAX_PAGES to read further", max_pages)
    return records


# --------------------------------------------------------------------------- #
# Load
# --------------------------------------------------------------------------- #
def _now() -> datetime:
    return datetime.now(timezone.utc)


def _row(record, arrival: date) -> dict:
    return {
        "arrival_date": arrival,
        "state": record.state,
        "district": record.district,
        "district_key": prices.district_key(record.district),
        "market": record.market,
        "commodity": record.commodity,
        "variety": record.variety or "Other",
        "grade": record.grade or "FAQ",
        "min_price": float(record.min_price),
        "max_price": float(record.max_price),
        "modal_price": float(record.modal_price),
        "quality": "ok",
    }


def run_daily_load(raw_records, *, source: str = "agmarknet", run_day: date | None = None,
                   dry_run: bool = False) -> LoadSummary:
    """Check and save one batch of portal records; returns what happened."""
    engine = get_engine()
    if engine is None:
        raise RuntimeError("DATABASE_URL is not set, so there is nowhere to save prices")
    run_day = run_day or date.today()
    started = _now()
    raw_records = list(raw_records)
    summary = LoadSummary(fetched=len(raw_records), dry_run=dry_run)

    # 1. Read every row; reject what cannot be stored, keep the last duplicate.
    rows_by_key: dict[tuple, dict] = {}
    rejected: Counter[str] = Counter()
    duplicates: Counter[str] = Counter()
    swapped: Counter[str] = Counter()
    for raw in raw_records:
        arrival = quality.parse_arrival_date(quality.pick(raw, "arrival_date", "Arrival_Date"))
        reason = quality.reject_reason(raw, arrival, run_day)
        record = None if reason else agmarknet_gov._normalise(raw)
        if reason is None and record is None:
            reason = "could not be read"
        if reason:
            rejected[reason] += 1
            continue
        if quality.min_max_swapped(raw):
            swapped[record.state] += 1
        row = _row(record, arrival)
        key = (arrival, *quality.series_key(row))
        if key in rows_by_key:
            duplicates[record.state] += 1
        rows_by_key[key] = row
    rows = list(rows_by_key.values())
    summary.rejected = sum(rejected.values())
    days = Counter(row["arrival_date"] for row in rows)
    summary.arrival_date = days.most_common(1)[0][0] if days else None

    with engine.connect() as conn:
        transaction = conn.begin()
        try:
            summary.load_id = conn.execute(
                insert(load_runs).values(
                    started_at=started, source=source, status="running",
                    arrival_date=summary.arrival_date, rows_fetched=summary.fetched,
                )
            ).inserted_primary_key[0]

            # 2. Flag rows that are stored but must not feed a trend or forecast.
            outside: Counter[str] = Counter()
            for row in rows:
                if quality.modal_outside_range(row):
                    row["quality"] = "suspect"
                    outside[row["state"]] += 1
            issues: list[Issue] = []
            if summary.arrival_date:
                baselines = quality.price_baselines(conn, summary.arrival_date)
                for row in rows:
                    baseline = baselines.get(quality.series_key(row))
                    if row["quality"] == "ok" and baseline and quality.is_jump(row["modal_price"], baseline):
                        row["quality"] = "suspect"
                        issues.append(Issue(
                            check="price_jump", severity="warn", arrival_date=row["arrival_date"],
                            state=row["state"], district=row["district"], market=row["market"],
                            commodity=row["commodity"],
                            detail=(f"modal Rs {row['modal_price']:.0f} against a two-week average "
                                    f"of Rs {baseline:.0f}"),
                        ))
            late: Counter[str] = Counter()
            for row in rows:
                if row["arrival_date"] < run_day - timedelta(days=quality.LATE_AFTER_DAYS):
                    late[row["state"]] += 1
            summary.suspect = sum(1 for row in rows if row["quality"] == "suspect")

            # 3. Save. Re-running a day replaces its rows rather than adding copies.
            for row in rows:
                row["load_id"] = summary.load_id
                row["loaded_at"] = started
            before = prices.count_rows_on(conn, list(days))
            prices.upsert_rows(conn, rows)
            summary.saved = len(rows)
            summary.new = prices.count_rows_on(conn, list(days)) - before

            # 4. Log what the checks found, one line per state where rows are many.
            missing = quality.missing_markets(conn, summary.arrival_date) if summary.arrival_date else []
            missing_by_state: dict[str, list[str]] = defaultdict(list)
            for item in missing:
                missing_by_state[item["state"]].append(item["market"])
            day = summary.arrival_date
            issues += [
                Issue(check="rejected", severity="warn", rows=count, detail=f"{count} rows: {reason}")
                for reason, count in sorted(rejected.items())
            ]
            issues += quality.per_state("modal_outside_range", "warn", outside,
                                        "rows with a modal price outside their own min..max", day)
            issues += quality.per_state("duplicate", "info", duplicates,
                                        "duplicate rows in the feed; the last copy was kept", day)
            issues += quality.per_state("min_max_swapped", "info", swapped,
                                        "rows with min above max, put back in order", day)
            issues += quality.per_state("late", "info", late,
                                        f"rows {quality.LATE_AFTER_DAYS + 1}+ days older than the load", day)
            issues += quality.per_state(
                "missing_market", "info",
                {state: len(names) for state, names in missing_by_state.items()},
                f"markets reported in the {quality.MISSING_LOOKBACK_DAYS} days before but not today",
                day, examples=missing_by_state,
            )
            for issue in issues:
                summary.issues[issue.check] += issue.rows
            if issues:
                conn.execute(insert(quality_issues), [
                    {"load_id": summary.load_id, "check_name": i.check, "severity": i.severity,
                     "arrival_date": i.arrival_date, "state": i.state, "district": i.district,
                     "market": i.market, "commodity": i.commodity, "row_count": i.rows,
                     "detail": i.detail[:2000]}
                    for i in issues
                ])

            summary.status = "ok"
            conn.execute(
                update(load_runs).where(load_runs.c.id == summary.load_id).values(
                    finished_at=_now(), status="ok", rows_saved=summary.saved,
                    rows_new=summary.new, rows_rejected=summary.rejected,
                    rows_suspect=summary.suspect,
                )
            )
            if dry_run:
                transaction.rollback()
            else:
                transaction.commit()
        except Exception as exc:
            transaction.rollback()
            summary.status = "failed"
            if not dry_run:
                _log_failure(engine, started, source, summary, exc)
            raise
    return summary


def _log_failure(engine, started: datetime, source: str, summary: LoadSummary, exc: Exception) -> None:
    """Record a failed load in its own transaction, after the load rolled back."""
    try:
        with engine.begin() as conn:
            summary.load_id = conn.execute(
                insert(load_runs).values(
                    started_at=started, finished_at=_now(), source=source, status="failed",
                    arrival_date=summary.arrival_date, rows_fetched=summary.fetched,
                    note=str(exc)[:2000],
                )
            ).inserted_primary_key[0]
    except Exception:  # the database itself may be what failed
        logger.exception("could not record the failed load")


# --------------------------------------------------------------------------- #
# Command line
# --------------------------------------------------------------------------- #
def _read_file(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return list(payload.get("records", [])) if isinstance(payload, dict) else list(payload)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--from-file", type=Path, help="load a saved API response instead of downloading")
    parser.add_argument("--dry-run", action="store_true", help="run every check but save nothing")
    parser.add_argument("--date", type=date.fromisoformat,
                        help="the day the load counts as run on (default: today)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=get_settings().log_level, format="%(levelname)s %(name)s: %(message)s")

    if get_engine() is None:
        print("DATABASE_URL is not set, so there is nowhere to save prices.", file=sys.stderr)
        return 2
    try:
        if args.from_file:
            records, source = _read_file(args.from_file), "file"
        else:
            records, source = fetch_all_records(), "agmarknet"
        summary = run_daily_load(records, source=source, run_day=args.date, dry_run=args.dry_run)
    except Exception as exc:
        logger.error("load failed: %s", exc)
        return 1
    print(summary.line())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
