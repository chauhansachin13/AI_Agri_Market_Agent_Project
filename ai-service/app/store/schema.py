"""Tables of the price history store.

`mandi_prices` holds one row per arrival date, market, commodity, variety and
grade, as Agmarknet publishes it. `district_key` is the district name folded to
lower case: lookups compare it directly, so they do not depend on how a record
or a question spelled the name, and they can use an index (a `lower()` call in
the WHERE clause could not).

`load_runs` logs every daily load and `quality_issues` every problem its checks
found, so what was loaded, rejected or flagged can be traced afterwards.
`forecast_runs` keeps the scores of each weekly retrain.
"""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
)

metadata = MetaData()

load_runs = Table(
    "load_runs",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("finished_at", DateTime(timezone=True)),
    Column("source", String(32), nullable=False),
    Column("status", String(16), nullable=False),  # running | ok | failed
    Column("arrival_date", Date),  # the day most of the rows are for
    Column("rows_fetched", Integer, nullable=False, default=0),
    Column("rows_saved", Integer, nullable=False, default=0),
    Column("rows_new", Integer, nullable=False, default=0),
    Column("rows_rejected", Integer, nullable=False, default=0),
    Column("rows_suspect", Integer, nullable=False, default=0),
    Column("note", Text),
)

mandi_prices = Table(
    "mandi_prices",
    metadata,
    Column("id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True),
    Column("arrival_date", Date, nullable=False),
    Column("state", String(64), nullable=False),
    Column("district", String(96), nullable=False),
    Column("district_key", String(96), nullable=False),
    Column("market", String(128), nullable=False),
    Column("commodity", String(96), nullable=False),
    Column("variety", String(96), nullable=False),
    Column("grade", String(32), nullable=False),
    Column("min_price", Numeric(12, 2, asdecimal=False), nullable=False),
    Column("max_price", Numeric(12, 2, asdecimal=False), nullable=False),
    Column("modal_price", Numeric(12, 2, asdecimal=False), nullable=False),
    # "ok", or "suspect" when a check flagged the row; reads skip suspect rows.
    Column("quality", String(16), nullable=False),
    Column("load_id", Integer, ForeignKey("load_runs.id")),
    Column("loaded_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint(
        "arrival_date", "state", "district_key", "market", "commodity", "variety", "grade",
        name="uq_mandi_prices_row",
    ),
)

# The query behind every trend, forecast and chart: one crop in one district
# over a date range. docs/DATABASE.md measures it with and without this index.
SERIES_INDEX = Index(
    "ix_mandi_prices_series",
    mandi_prices.c.commodity,
    mandi_prices.c.state,
    mandi_prices.c.district_key,
    mandi_prices.c.arrival_date,
)

quality_issues = Table(
    "quality_issues",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("load_id", Integer, ForeignKey("load_runs.id"), nullable=False),
    Column("check_name", String(32), nullable=False),
    Column("severity", String(8), nullable=False),  # info | warn
    Column("arrival_date", Date),
    Column("state", String(64)),
    Column("district", String(96)),
    Column("market", String(128)),
    Column("commodity", String(96)),
    Column("row_count", Integer, nullable=False, default=1),
    Column("detail", Text, nullable=False),
)
Index("ix_quality_issues_load", quality_issues.c.load_id)

forecast_runs = Table(
    "forecast_runs",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("batch", String(32), nullable=False),  # one weekly run, e.g. "2026-12-13T02:00:00"
    Column("trained_at", DateTime(timezone=True), nullable=False),
    Column("commodity", String(96), nullable=False),
    Column("state", String(64), nullable=False),
    Column("district", String(96), nullable=False),
    Column("district_key", String(96), nullable=False),
    Column("days", Integer, nullable=False),  # real days in the series
    Column("first_date", Date),
    Column("last_date", Date),
    Column("model", String(32), nullable=False),
    Column("penalty", Float),
    Column("mape", Float),
    Column("naive_mape", Float),
    Column("interval_coverage", Float),
    Column("windows", Integer, nullable=False, default=0),
)
Index(
    "ix_forecast_runs_series",
    forecast_runs.c.commodity,
    forecast_runs.c.state,
    forecast_runs.c.district_key,
    forecast_runs.c.trained_at,
)


def create_schema(engine) -> None:
    """Create any missing table or index; existing ones are left alone."""
    metadata.create_all(engine)
