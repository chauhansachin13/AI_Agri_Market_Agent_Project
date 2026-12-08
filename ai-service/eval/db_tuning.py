"""Measure the price store's queries on PostgreSQL, before and after the series index.

    DATABASE_URL=postgresql://postgres@127.0.0.1:55440/agri python -m eval.db_tuning

Use a throwaway database: it empties the store's tables, then generates a year
of rows shaped like Agmarknet's daily feed (generated, not real prices: they
exist only for timing). For each query the app runs it records EXPLAIN
(ANALYZE, BUFFERS) with the series index dropped and again with it in place,
compares two query rewrites tried on the daily checks, then shows what
pg_stat_statements traced and what pg_stats tells the planner, and times one
10,000-row daily load through the real job. docs/DATABASE.md reports the
numbers.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from datetime import date, timedelta

from sqlalchemy import text

from app.jobs import ingest_prices
from app.store import get_engine, prices, quality

START = date(2025, 12, 1)
MARKETS = 3000
DISTRICTS = 600
STATES = 30
COMMODITIES = 150
RUNS = 7

GENERATE_SQL = """
INSERT INTO mandi_prices
    (arrival_date, state, district, district_key, market, commodity, variety, grade,
     min_price, max_price, modal_price, quality, load_id, loaded_at)
SELECT CAST(:start AS date) + d,
       'State ' || (r % {markets} % {districts} % {states}),
       'District ' || (r % {markets} % {districts}),
       'district ' || (r % {markets} % {districts}),
       'Market ' || (r % {markets}),
       'Commodity ' || (((r % {markets}) * 7 + (r / {markets}) * 31) % {commodities}),
       'Other', 'FAQ',
       round(p.modal * 0.95, 2), round(p.modal * 1.05, 2), p.modal,
       CASE WHEN (r + d) % 200 = 0 THEN 'suspect' ELSE 'ok' END,
       NULL, now()
FROM generate_series(0, :days - 1) AS d
CROSS JOIN generate_series(0, :rows - 1) AS r
CROSS JOIN LATERAL (
    SELECT round((1000
                  + ((((r % {markets}) * 7 + (r / {markets}) * 31) % {commodities}) * 37) % 4000
                  + 200 * sin(d / 20.0)
                  + (r % {markets}) % 50)::numeric, 2) AS modal
) AS p
""".format(markets=MARKETS, districts=DISTRICTS, states=STATES, commodities=COMMODITIES)

# Rewrites tried on the two daily-check queries, which the index cannot help.
# The baseline query as it was before the rewrite that the app now runs:
BASELINE_COUNT_DISTINCT_SQL = """
SELECT state, district_key, market, commodity, variety, grade,
       AVG(modal_price)             AS baseline,
       COUNT(DISTINCT arrival_date) AS days
FROM mandi_prices
WHERE arrival_date BETWEEN :since AND :before
  AND quality = 'ok'
GROUP BY state, district_key, market, commodity, variety, grade
"""

# Missing markets with the week's markets grouped before the anti-join
# (tried and kept out: it measured slower than the query the app runs).
MISSING_GROUP_FIRST_SQL = """
WITH recent AS (
    SELECT state, district_key, market, MIN(district) AS district
    FROM mandi_prices
    WHERE arrival_date BETWEEN :since AND :before
    GROUP BY state, district_key, market
)
SELECT r.state, r.district, r.market
FROM recent r
WHERE NOT EXISTS (
    SELECT 1
    FROM mandi_prices t
    WHERE t.arrival_date = :day
      AND t.state = r.state
      AND t.district_key = r.district_key
      AND t.market = r.market
)
ORDER BY r.state, r.market
"""


def plan_nodes(plan: dict) -> list[str]:
    """Every node of a plan, top down, with the aggregate strategy where there is one."""
    found = [plan["Node Type"] + (f" ({plan['Strategy']})" if plan.get("Strategy") else "")]
    for child in plan.get("Plans", []):
        found += plan_nodes(child)
    return found


def scan_nodes(plan: dict) -> list[str]:
    """How each node reading mandi_prices reads it: 'Index Scan using ix_…', 'Seq Scan', …"""
    found = []
    if plan.get("Relation Name") == "mandi_prices":
        index = plan.get("Index Name")
        found.append(plan["Node Type"] + (f" using {index}" if index else ""))
    for child in plan.get("Plans", []):
        found += scan_nodes(child)
    return found


def measure(conn, sql: str, params: dict) -> dict:
    explain = text("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql)
    conn.execute(explain, params)  # warm the cache once
    runs = []
    for _ in range(RUNS):
        result = conn.execute(explain, params).scalar()
        runs.append(result[0] if isinstance(result, list) else result)
    executions = [run["Execution Time"] for run in runs]
    plan = runs[-1]["Plan"]
    return {
        "ms": statistics.median(executions),
        "planning_ms": statistics.median(run["Planning Time"] for run in runs),
        "rows": plan.get("Actual Rows"),
        "buffers": plan.get("Shared Hit Blocks", 0) + plan.get("Shared Read Blocks", 0),
        "scans": sorted(set(scan_nodes(plan))),
        "nodes": plan_nodes(plan),
    }


def generated_day(day: date) -> list[dict]:
    """One day of the generated feed, as data.gov.in records, for timing the daily load."""
    records = []
    for r in range(10_000):
        market = r % MARKETS
        district = market % DISTRICTS
        commodity = (market * 7 + (r // MARKETS) * 31) % COMMODITIES
        modal = round(1000 + (commodity * 37) % 4000 + market % 50, 2)
        records.append({
            "state": f"State {district % STATES}", "district": f"District {district}",
            "market": f"Market {market}", "commodity": f"Commodity {commodity}",
            "variety": "Other", "grade": "FAQ", "arrival_date": day.strftime("%d/%m/%Y"),
            "min_price": str(round(modal * 0.95, 2)), "max_price": str(round(modal * 1.05, 2)),
            "modal_price": str(modal),
        })
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--rows-per-day", type=int, default=10_000)
    args = parser.parse_args(argv)

    engine = get_engine()
    if engine is None or engine.dialect.name != "postgresql":
        print("Point DATABASE_URL at a throwaway PostgreSQL database.", file=sys.stderr)
        return 2

    last = START + timedelta(days=args.days - 1)
    target = {"commodity": "Commodity 0", "state": "State 0", "district_key": "district 0"}
    queries = {
        "history (trend, forecast, chart)": (
            prices._history_sql(True, True).text,
            {**target, "since": last - timedelta(days=89), "until": last},
        ),
        "moving averages (window functions)": (
            prices.MOVING_AVERAGES_SQL.text,
            {**target, "since": last - timedelta(days=59), "until": last},
        ),
        "best mandis on a day": (
            prices.BEST_MANDIS_SQL.text,
            {"commodity": "Commodity 0", "state": "State 0", "day": last, "limit": 5},
        ),
        "missing markets (anti-join)": (
            quality.MISSING_MARKETS_SQL.text,
            {"since": last - timedelta(days=7), "before": last - timedelta(days=1), "day": last},
        ),
        "two-week price baselines": (
            quality.BASELINE_SQL.text,
            {"since": last - timedelta(days=14), "before": last - timedelta(days=1)},
        ),
    }

    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_stat_statements"))
        conn.execute(text("TRUNCATE mandi_prices, quality_issues, forecast_runs, load_runs"))
        conn.execute(text("DROP INDEX IF EXISTS ix_mandi_prices_series"))
        conn.commit()

        started = time.perf_counter()
        conn.execute(text(GENERATE_SQL), {"start": START, "days": args.days, "rows": args.rows_per_day})
        conn.commit()
        generate_s = time.perf_counter() - started
        conn.execute(text("ANALYZE mandi_prices"))
        conn.commit()
        total = conn.execute(text("SELECT COUNT(*) FROM mandi_prices")).scalar()
        print(f"generated {total:,} rows ({args.days} days x {args.rows_per_day:,}) in {generate_s:.1f} s")

        before = {name: measure(conn, sql, params) for name, (sql, params) in queries.items()}

        started = time.perf_counter()
        conn.execute(text(
            "CREATE INDEX ix_mandi_prices_series "
            "ON mandi_prices (commodity, state, district_key, arrival_date)"
        ))
        conn.commit()
        index_s = time.perf_counter() - started
        conn.execute(text("ANALYZE mandi_prices"))
        conn.commit()
        after = {name: measure(conn, sql, params) for name, (sql, params) in queries.items()}

        print(f"\nseries index built in {index_s:.1f} s\n")
        print("| Query | Rows | Before: plan | Before: ms | After: plan | After: ms | Buffers before → after |")
        print("|---|---:|---|---:|---|---:|---|")
        for name in queries:
            b, a = before[name], after[name]
            print(f"| {name} | {a['rows']} | {', '.join(b['scans'])} | {b['ms']:.2f} | "
                  f"{', '.join(a['scans'])} | {a['ms']:.2f} | {b['buffers']:,} → {a['buffers']:,} |")

        rewrites = {
            "two-week price baselines": (
                "COUNT(DISTINCT arrival_date) → COUNT(*) (kept)",
                BASELINE_COUNT_DISTINCT_SQL, queries["two-week price baselines"][0],
                queries["two-week price baselines"][1],
            ),
            "missing markets (anti-join)": (
                "group the week's markets before the anti-join (rejected)",
                queries["missing markets (anti-join)"][0], MISSING_GROUP_FIRST_SQL,
                queries["missing markets (anti-join)"][1],
            ),
        }
        print("\n| Query | Rewrite | Old: ms | Old: plan | New: ms | New: plan | Same rows |")
        print("|---|---|---:|---|---:|---|---|")
        for name, (what, old_sql, new_sql, params) in rewrites.items():
            o, n = measure(conn, old_sql, params), measure(conn, new_sql, params)
            same = (sorted(map(tuple, conn.execute(text(old_sql), params).all()))
                    == sorted(map(tuple, conn.execute(text(new_sql), params).all())))
            print(f"| {name} | {what} | {o['ms']:.2f} | {' → '.join(o['nodes'][:4])} | "
                  f"{n['ms']:.2f} | {' → '.join(n['nodes'][:4])} | {same} |")

        # SQL tracing: run each query as the app does, then read what the server recorded.
        conn.execute(text("SELECT pg_stat_statements_reset()"))
        for sql, params in queries.values():
            for _ in range(20):
                conn.execute(text(sql), params).all()
        traced = conn.execute(text(
            "SELECT calls, round(mean_exec_time::numeric, 3) AS mean_ms, "
            "round(total_exec_time::numeric, 1) AS total_ms, "
            "regexp_replace(left(query, 70), '\\s+', ' ', 'g') AS query "
            "FROM pg_stat_statements WHERE query LIKE '%mandi_prices%' "
            "AND query NOT LIKE 'EXPLAIN%' ORDER BY total_exec_time DESC LIMIT 5"
        )).mappings().all()
        print("\npg_stat_statements (20 calls each, after the index):")
        for row in traced:
            print(f"  {row['calls']:>3} calls  mean {row['mean_ms']:>8} ms  total {row['total_ms']:>8} ms  {row['query']}")

        stats = conn.execute(text(
            "SELECT attname, n_distinct, round(correlation::numeric, 3) AS correlation "
            "FROM pg_stats WHERE tablename = 'mandi_prices' "
            "AND attname IN ('commodity', 'state', 'district_key', 'arrival_date', 'market') "
            "ORDER BY attname"
        )).mappings().all()
        print("\npg_stats (what the planner knows):")
        for row in stats:
            print(f"  {row['attname']:<13} n_distinct {row['n_distinct']:>10}  correlation {row['correlation']}")

        sizes = conn.execute(text(
            "SELECT pg_size_pretty(pg_table_size('mandi_prices')) AS heap, "
            "pg_size_pretty(pg_relation_size('uq_mandi_prices_row')) AS unique_index, "
            "pg_size_pretty(pg_relation_size('ix_mandi_prices_series')) AS series_index"
        )).mappings().one()
        print(f"\nsizes: table {sizes['heap']}, unique index {sizes['unique_index']}, "
              f"series index {sizes['series_index']}")

    day = last + timedelta(days=1)
    records = generated_day(day)
    started = time.perf_counter()
    summary = ingest_prices.run_daily_load(records, source="generated", run_day=day)
    print(f"\ndaily load of {len(records):,} rows through the real job: "
          f"{time.perf_counter() - started:.1f} s; {summary.line()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
