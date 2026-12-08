"""One SQLAlchemy engine per database URL, created on first use.

If the database cannot be reached, readers fall back to the sample series and
call `mark_unavailable()`; for the next minute `get_engine()` then fails at
once instead of making every answer wait for another connection timeout.
"""

from __future__ import annotations

import threading
import time

from ..config import get_settings

CONNECT_TIMEOUT_SECONDS = 5
RETRY_AFTER_SECONDS = 60

_ENGINES: dict[str, object] = {}
_LOCK = threading.Lock()
_down_until = 0.0


class StoreUnavailable(RuntimeError):
    """The database failed recently; it is not tried again until the pause ends."""


def normalise_url(url: str) -> str:
    """Point PostgreSQL URLs at the psycopg 3 driver.

    Cloud consoles hand out `postgres://` or `postgresql://` URLs; SQLAlchemy
    reads both as psycopg2, which this project does not install.
    """
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def store_enabled() -> bool:
    return bool(get_settings().database_url)


def mark_unavailable() -> None:
    global _down_until
    _down_until = time.monotonic() + RETRY_AFTER_SECONDS


def get_engine():
    """The engine for `DATABASE_URL`, with the tables created; None when unset."""
    url = get_settings().database_url
    if not url:
        return None
    if time.monotonic() < _down_until:
        raise StoreUnavailable("the price database failed less than a minute ago")
    with _LOCK:
        engine = _ENGINES.get(url)
        if engine is None:
            from sqlalchemy import create_engine

            from .schema import create_schema

            url = normalise_url(url)
            connect_args = {"connect_timeout": CONNECT_TIMEOUT_SECONDS} if url.startswith("postgresql") else {}
            engine = create_engine(url, pool_pre_ping=True, connect_args=connect_args)
            create_schema(engine)  # fails here, uncached, if the database is down
            _ENGINES[get_settings().database_url] = engine
    return engine


def reset_engine() -> None:
    """Close every pooled connection and forget the engines (tests use this)."""
    global _down_until
    with _LOCK:
        for engine in _ENGINES.values():
            engine.dispose()
        _ENGINES.clear()
        _down_until = 0.0
