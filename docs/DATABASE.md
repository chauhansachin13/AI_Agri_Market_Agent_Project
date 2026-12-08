# Price history database

The open Agmarknet API on data.gov.in serves only the current day's prices.
So without a database, the trend chart, the moving averages and the forecast
ran on a seeded sample series, even in live mode. Those records are tagged
`source: "sample"`, and the fact-checker downgrades anything resting on them.

The price history store fixes that. A daily job saves each day's feed in
PostgreSQL, checks it, and logs what the checks found. Once a crop in a
district has 14 days of real prices, the app reads those instead of the
sample. A weekly job then retrains the forecaster on the real series and
stores its scores.

The store is optional. Without `DATABASE_URL` everything works as before.

## Running it

With Docker, `docker compose up --build` starts PostgreSQL next to the app.
Load a day's prices with:

```bash
docker compose run --rm ai-service python -m app.jobs.ingest_prices
```

Without Docker, put `DATABASE_URL=postgresql://user:password@host:5432/agri`
in `ai-service/.env` and install the driver with `pip install "psycopg[binary]"`.
The tables are created on first use.

| Command (in `ai-service`) | What it does |
|---|---|
| `python -m app.jobs.ingest_prices` | Downloads today's feed (needs `AGMARKNET_API_KEY`), checks it and saves it |
| `python -m app.jobs.ingest_prices --dry-run` | Runs every check, saves nothing |
| `python -m app.jobs.ingest_prices --from-file feed.json` | Loads a saved API response; no key needed |
| `python -m app.jobs.retrain_forecasts` | The weekly retrain: backtests each real series and stores the scores |
| `python -m app.jobs.price_report --crop Wheat --state Bihar --district Patna` | Best mandis, moving averages and the daily spread, answered in SQL |
| `GET /data/status` | Rows stored, the last load and what its checks found, the last retrain |

`/health` also reports `price_store: true` when a database is configured. It
does not query the database, so the health check stays fast.

The jobs are meant to run on a schedule: the load once a day after the feed
updates, the retrain once a week. On Azure they run as scheduled Container Apps
jobs against Azure Database for PostgreSQL (see "Azure" in the README).

## Tables

| Table | One row per |
|---|---|
| `mandi_prices` | day, state, district, market, crop, variety and grade (the unique key) |
| `load_runs` | daily load: when, from where, rows fetched, saved, new, rejected and suspect |
| `quality_issues` | check that found something, per state, with example markets |
| `forecast_runs` | series per weekly retrain: penalty, backtest error, naive error, interval coverage |

Each load is one transaction. If anything fails, nothing from that load is
kept, and a separate `failed` row records the reason. Loading a day again
replaces its rows instead of duplicating them (`INSERT … ON CONFLICT DO
UPDATE`), so a failed load can simply be run again.

## Checks on every load

| Check | What happens to the row |
|---|---|
| No market or crop, no state or district, modal price 0 or less, unreadable date, date in the future | Rejected and counted |
| Modal price outside min–max (0.5% tolerance) | Saved as `suspect`, never read |
| Modal price 10× above or below the market's two-week average (needs 3 days) | Saved as `suspect`, never read |
| Same row twice in one feed | The last one is kept; logged |
| Min and max swapped | Put back in order; logged |
| Dated more than 2 days before the load | Saved under its own date; logged as late |
| A market that reported in the past week sent nothing today | Logged as missing |

## How the app reads it

- The trend, the chart and the forecast ask the store first. Stored rows are
  used only when the series has at least 14 days (`HISTORY_MIN_REAL_DAYS`).
  Real and sample days are never mixed in one series.
- A mandi closed for a day (or up to a week) keeps its last price for those
  days, so holidays do not look like price moves.
- Suspect rows are never read.
- If the database cannot be reached, the request waits at most 5 seconds,
  then uses the sample series. The database is not tried again for a minute,
  so an outage slows one request, not every request.

## Weekly retrain

For every series with at least 42 days in the last 180, the retrain backtests
the tuned ridge model on the last 4 weeks, one week at a time, against the
naive forecast. It stores the error (MAPE) of both, how often the 95% interval
held, and the penalty it chose on the full series.

When a forecast runs on a series' real prices, it uses that penalty and
quotes the backtest in the answer: *"Weekly retrain on real prices (08 Dec 2026): backtest error X%
against Y% for a naive forecast, over the last 4 weeks."* A run older than 8
days is ignored.

These scores do not exist yet. They need six weeks of daily loads first.

## SQL tuning, measured

**The data is generated, not real prices.** `eval/db_tuning.py` fills the
table with a year of rows shaped like the feed: 365 days × 10,000 rows =
3.65 million rows (3,000 markets, 600 districts, 30 states, 150 crops). Real
prices are not needed to time queries. They only need the right shape and size.

Measured on an Apple M4 laptop, PostgreSQL 16.16 in Docker (4 CPUs, 8 GB),
default settings (`work_mem` 4 MB, `shared_buffers` 128 MB). Times are the
execution time from `EXPLAIN (ANALYZE, BUFFERS)`, median of 7 runs after one
warm-up. Pages are 8 KB buffers, read or found in cache.

### The series index

```sql
CREATE INDEX ix_mandi_prices_series
    ON mandi_prices (commodity, state, district_key, arrival_date);
```

| Query | Used by | Rows | Before | After | Pages before → after |
|---|---|---:|---:|---:|---:|
| History of one crop in one district, 90 days | trend, chart, forecast | 450 | 22.84 ms | 0.26 ms | 11,524 → 454 |
| Moving averages, 60 days (CTE + window functions) | price report | 60 | 12.31 ms | 0.19 ms | 7,684 → 304 |
| Best mandis on one day | price report | 5 | 0.03 ms | 0.07 ms | 28 → 39 |
| Missing markets (`NOT EXISTS` anti-join) | daily check | 0 | 71.39 ms | 71.08 ms | 32,588 → 32,588 |
| Two-week price averages (`GROUP BY`) | daily check | 10,000 | 160.07 ms | 162.42 ms | 4,402 → 4,402 |

**Why the history query was slow.** Before the index, the only index was the
unique key, and it starts with the date. To find one crop in one district,
PostgreSQL walked 90 days of that index past every other market and crop:
11,524 pages for 450 rows.

`pg_stats` shows why the table order cannot help either:

| Column | Distinct values | Correlation with the table order |
|---|---:|---:|
| `arrival_date` | 365 | 1.000 |
| `state` | 30 | 0.035 |
| `district_key` | 600 | 0.013 |
| `commodity` | 150 | 0.005 |
| `market` | 3,000 | 0.003 |

Each day is loaded in one go, so rows sit in date order (correlation 1.000).
But one crop's rows are scattered across the whole table (0.005).

**What the index changes.** It keeps each crop–state–district's days
together, in date order. The query reads one short stretch of the index, then
one table page per row: 450 rows, 454 pages. That is 88 times faster
(22.84 → 0.26 ms). The moving averages go through the same stretch, and are
65 times faster.

**Best mandis was already fast.** The unique key starts with the date and the
state, and this query fixes both. After the new index the
planner switched to it and read 39 pages instead of 28 (0.07 ms against
0.03 ms). In the first full run it kept the unique key. The two costs are that
close, and a few hundredths of a millisecond is not worth a fix.

**The daily checks did not change.** They read the last one or two weeks of
every series (about 70,000 and 140,000 rows), so no index can narrow them. They run
once a day.

The index costs 74 MB on 3.65 million rows (the table is 541 MB, the unique
key's index 353 MB), and it took 5.4 s to build.

### Rewrites tried on the daily checks

Both measured with the series index in place, on the same data. Both
versions of each query return the same rows.

| Query | Rewrite | Old | New | Result |
|---|---|---:|---:|---|
| Two-week price averages | `COUNT(DISTINCT arrival_date)` → `COUNT(*)` | 220.53 ms | 161.20 ms | Kept |
| Missing markets | Group the week's markets first, then the anti-join | 71.64 ms | 95.14 ms | Rejected |

**Why `COUNT(*)` is safe and faster.** The unique key allows one row per
series per day, so counting rows counts days. PostgreSQL cannot split a
`DISTINCT` aggregate across parallel workers, so the old version sent all of
the roughly 140,000 rows to one process to be grouped. With `COUNT(*)`, each worker groups
its share first (the plan gains a partial `Aggregate` under `Gather Merge`).

**Why the other rewrite lost.** PostgreSQL already ran the original as a
parallel merge anti-join. The grouped version's plan ran in one process, so it
was slower. The original stays.

### What the server traced

`pg_stat_statements`, after the index, each query run 20 times the way the
app runs it:

| Query | Calls | Mean |
|---|---:|---:|
| Two-week price averages | 20 | 133.90 ms |
| Missing markets | 20 | 90.22 ms |
| History | 20 | 0.46 ms |
| Moving averages | 20 | 0.17 ms |
| Best mandis | 20 | 0.08 ms |

The two checks take the most total time, but they run once a day. The history
query runs on every question, and that is the one the index was for.

### The daily load

One day of 10,000 rows through the real job, on top of the year of rows:
1.0 s, including every check, the upsert and the issue log (0.8 s in the
first full run).

### Reproducing it

Use a throwaway database: the script empties the store's tables.

```bash
docker run -d --name agri-pg-tuning -p 127.0.0.1:55440:5432 -e POSTGRES_HOST_AUTH_METHOD=trust -e POSTGRES_DB=agri postgres:16 -c shared_preload_libraries=pg_stat_statements -c pg_stat_statements.track=all
```

```bash
cd ai-service && DATABASE_URL=postgresql://postgres@127.0.0.1:55440/agri .venv/bin/python -m eval.db_tuning
```

```bash
docker rm -f agri-pg-tuning
```

## Tests

`tests/test_price_store.py` has 22 tests: the load, every check, the rollback
on failure, the switch to real history, closed days, the retrain, the status
endpoint and the jobs' command lines. CI runs them on SQLite files. To run the
same tests on PostgreSQL, point `PRICE_STORE_TEST_URL` at a throwaway
database. All 22 passed on PostgreSQL 16.16.

## Limits

- History builds up one day at a time from the first load: 14 days before a
  series uses real prices, 42 before it is retrained.
- The tuning numbers come from generated data on a laptop. A small cloud
  database will be slower; the gap between before and after is the point, not
  the absolute times.
- Some states publish 24–48 hours late. Late rows are saved under their own
  date and logged, but a forecast made before they arrive cannot use them.
