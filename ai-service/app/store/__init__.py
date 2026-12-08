"""Price history store: one row per crop, market and day, kept in SQL.

The open-data portal only publishes the current arrival day, so history has to
be collected: a daily load (`app/jobs/ingest_prices.py`) saves each day's
records here, and trends, forecasts and charts read them back.

PostgreSQL in production (`DATABASE_URL=postgresql://...`); SQLite works for
tests and local runs. With no `DATABASE_URL` the store is off and the service
behaves exactly as before, reading the bundled sample series.
"""

from .engine import get_engine, reset_engine, store_enabled

__all__ = ["get_engine", "reset_engine", "store_enabled"]
