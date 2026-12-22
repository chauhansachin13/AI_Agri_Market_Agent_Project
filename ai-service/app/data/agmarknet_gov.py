"""Agmarknet daily mandi price integration (§4.4.1).

Live records come from the Government of India open-data portal
(api.data.gov.in, "Agricultural Marketing - Daily Mandi Prices").  The client
implements the safety policies the report specifies: commodity/state/district
filtering, a record limit, a 10-second timeout with exponential-backoff retry,
and error recovery when the API is unavailable.

data.gov.in refuses or ignores connections from some cloud regions, so a
farmer's request never waits to find out whether it answers. Live calls are
made only once the portal is known to answer. Until then, and after a failure,
the bundled dataset answers at once while one small request in the background
(a probe) finds out; after a failure the next probe waits
`AGMARKNET_PAUSE_SECONDS`. A network failure (refused, unreachable, timed out)
is not retried. The daily load (`app/jobs/ingest_prices.py`) has its own
client and always asks the portal.

When no API key is configured — or the portal is down — the module falls back
to a bundled deterministic dataset.  That keeps the system demonstrable
offline while never silently passing simulated numbers off as live government
data: every record carries its `source`, and the caller is told when the
response was degraded.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from dataclasses import dataclass
from datetime import date, timedelta

from ..config import get_settings
from ..schemas import PriceRecord
from .sample_dataset import synthesize_price_series

logger = logging.getLogger(__name__)


@dataclass
class FetchResult:
    """Price records plus the provenance the fact-check agent needs."""

    records: list[PriceRecord]
    live: bool
    error: str | None = None

    @property
    def degraded(self) -> bool:
        return not self.live


def _parse_float(value: object, default: float = 0.0) -> float:
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return default


def _normalise(raw: dict) -> PriceRecord | None:
    """Map one portal record onto the internal schema.

    Portal field names have changed casing across dataset revisions, so each
    field is looked up through a small list of accepted aliases.
    """

    def pick(*names: str, default: str = "") -> str:
        for name in names:
            value = raw.get(name)
            if value not in (None, ""):
                return str(value).strip()
        return default

    market = pick("market", "Market")
    commodity = pick("commodity", "Commodity")
    if not market or not commodity:
        return None

    modal = _parse_float(pick("modal_price", "Modal_Price", "modal_x0020_price"))
    if modal <= 0:
        return None

    minimum = _parse_float(pick("min_price", "Min_Price", "min_x0020_price"), modal)
    maximum = _parse_float(pick("max_price", "Max_Price", "max_x0020_price"), modal)

    state = pick("state", "State")
    return PriceRecord(
        state=_FROM_AGMARKNET_STATE.get(state, state),
        district=pick("district", "District"),
        market=market,
        commodity=commodity,
        variety=pick("variety", "Variety", default="Other"),
        grade=pick("grade", "Grade", default="FAQ"),
        arrival_date=pick("arrival_date", "Arrival_Date", default=date.today().isoformat()),
        min_price=min(minimum, maximum) if minimum and maximum else modal,
        max_price=max(minimum, maximum) if minimum and maximum else modal,
        modal_price=modal,
        source="agmarknet",
    )


# The Agmarknet feed spells a few states its own way. Requests use its
# spelling, and records are mapped back so every downstream comparison sees the
# gazetteer's names.
_AGMARKNET_STATE_NAMES: dict[str, str] = {
    "Chhattisgarh": "Chattisgarh",
    "Uttarakhand": "Uttrakhand",
    "Delhi": "NCT of Delhi",
    "Puducherry": "Pondicherry",
}
_FROM_AGMARKNET_STATE = {feed: ours for ours, feed in _AGMARKNET_STATE_NAMES.items()}


# httpx puts the full request URL in some error messages, and the key is a
# query parameter of that URL.
_KEY_IN_TEXT = re.compile(r"(api-key=)[^&\s'\"]+")


def _safe_error(exc: object) -> str:
    """The error's text with the API key masked, fit for logs and answers."""
    return _KEY_IN_TEXT.sub(r"\1***", str(exc))


class _MaskKey(logging.Filter):
    """httpx logs every request's URL at INFO, and the key is in that URL."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:  # a malformed record must not fail httpx's request
            return True
        masked = _safe_error(message)
        if masked != message:
            record.msg, record.args = masked, ()
        return True


logging.getLogger("httpx").addFilter(_MaskKey())


# Whether data.gov.in answers from this server. Nothing is known at start-up;
# a probe finds out in the background, and live calls are made only while up.
UNKNOWN, UP, DOWN = "unknown", "up", "down"

_lock = threading.Lock()
_state = UNKNOWN
# While down, no probe starts before this time.monotonic() value.
_paused_until = 0.0
_pause_reason: str | None = None
_probe: threading.Thread | None = None


def live_state() -> str:
    """What is known about reaching the portal: "unknown", "up" or "down"."""
    return _state


def live_paused() -> bool:
    """True while live calls are skipped after a failure."""
    return _state == DOWN


def _mark(state: str, reason: str | None = None) -> None:
    """Set the state; down also starts the pause. The caller holds _lock."""
    global _state, _paused_until, _pause_reason
    _state, _pause_reason = state, reason
    _paused_until = (
        time.monotonic() + get_settings().agmarknet_pause_seconds if state == DOWN else 0.0
    )


def _pause_live(reason: str) -> None:
    with _lock:
        _mark(DOWN, reason)


def resume_live() -> None:
    """Mark the portal reachable: a live call or a probe just succeeded."""
    with _lock:
        _mark(UP)


def reset_live_state() -> None:
    """Back to the start-up state, nothing known; the tests use it."""
    wait_for_probe()
    with _lock:
        _mark(UNKNOWN)


def start_probe() -> bool:
    """Start one background check of the portal if one is due; True if started.

    One is due in live mode when no check is running and the state is unknown
    or the pause after a failure has run out.
    """
    global _probe
    if not get_settings().agmarknet_live:
        return False
    with _lock:
        if _probe is not None and _probe.is_alive():
            return False
        if _state == UP or (_state == DOWN and time.monotonic() < _paused_until):
            return False
        _probe = threading.Thread(target=_run_probe, name="agmarknet-probe", daemon=True)
        _probe.start()
    return True


def _run_probe() -> None:
    """One small live request; its outcome sets the state up or down."""
    global _probe
    error: str | None = None
    try:
        # No retry: on a rate limit, retries would triple the load on the key,
        # and the next check comes after the pause anyway.
        _request_live(None, None, None, 1, retries=1)
    except Exception as exc:
        error = _safe_error(exc)
    # The outcome and the end of the check are one step, so a request never
    # sees the old state with no check running.
    with _lock:
        if error is None:
            _mark(UP)
        else:
            _mark(DOWN, error)
        _probe = None
    if error is None:
        logger.info("Agmarknet answered a check; live prices are on")
    else:
        logger.warning(
            "Agmarknet check failed (%s); using bundled dataset, next check in %.0f s",
            error,
            get_settings().agmarknet_pause_seconds,
        )


def wait_for_probe(timeout: float | None = 30.0) -> bool:
    """Wait for a running check to end; True when none is running."""
    probe = _probe
    if probe is not None:
        probe.join(timeout)
        return not probe.is_alive()
    return True


def _skip_reason() -> str | None:
    """Why the portal is not asked now; None while it is known to answer."""
    with _lock:
        if _state == UP:
            return None
        if _state == DOWN:
            return f"Agmarknet skipped after a recent failure ({_pause_reason})"
    return "Agmarknet not checked yet from this server; checking in the background"


def _request_live(
    commodity: str | None,
    state: str | None,
    district: str | None,
    limit: int,
    retries: int | None = None,
) -> list[dict]:
    """Authenticated REST call with exponential-backoff retry.

    ``retries`` is the number of tries for an HTTP error status, by default
    `HTTP_MAX_RETRIES`.
    """
    import httpx

    settings = get_settings()
    retries = settings.http_max_retries if retries is None else retries
    params: dict[str, object] = {
        "api-key": settings.agmarknet_api_key,
        "format": "json",
        "limit": limit,
    }
    if commodity:
        params["filters[commodity]"] = commodity
    if state:
        params["filters[state]"] = _AGMARKNET_STATE_NAMES.get(state, state)
    if district:
        params["filters[district]"] = district

    url = f"{settings.agmarknet_base_url}/{settings.agmarknet_resource_id}"
    timeout = httpx.Timeout(
        settings.http_timeout_seconds,
        connect=min(settings.http_connect_timeout_seconds, settings.http_timeout_seconds),
    )
    last_error: Exception | None = None

    for attempt in range(retries):
        try:
            response = httpx.get(url, params=params, timeout=timeout)
            response.raise_for_status()
            payload = response.json()
            return list(payload.get("records", []))
        except httpx.TransportError as exc:
            # Refused, unreachable or timed out: another try a second later
            # will not get through, and each try holds up the farmer's answer.
            raise RuntimeError(f"Agmarknet request failed: {_safe_error(exc)}") from None
        except Exception as exc:  # an HTTP error status or a body that is not JSON
            last_error = exc
            if attempt < retries - 1:
                time.sleep(2**attempt)  # 1s, 2s, 4s

    raise RuntimeError(f"Agmarknet request failed: {_safe_error(last_error)}")


def fetch_prices(
    commodity: str | None = None,
    state: str | None = None,
    district: str | None = None,
    limit: int | None = None,
) -> FetchResult:
    """Fetch current mandi prices, falling back to the bundled dataset.

    The portal is asked only while it is known to answer. Otherwise the
    bundled dataset answers at once, and a background check starts if due.
    """
    settings = get_settings()
    limit = limit or settings.agmarknet_record_limit
    error = None if settings.offline_mode else "AGMARKNET_API_KEY not configured"
    skipped = _skip_reason() if settings.agmarknet_live else None

    if skipped:
        error = skipped
        start_probe()
    elif settings.agmarknet_live:
        try:
            raw = _request_live(commodity, state, district, limit)
        except Exception as exc:
            error = _safe_error(exc)
            _pause_live(error)
            logger.warning(
                "Agmarknet unavailable (%s); using bundled dataset, next check in %.0f s",
                error,
                settings.agmarknet_pause_seconds,
            )
        else:
            resume_live()
            records = [r for r in (_normalise(item) for item in raw) if r is not None]
            if records:
                return FetchResult(records=records, live=True)
            logger.warning("Agmarknet returned no usable records; using bundled dataset")
            error = "Agmarknet returned no records for this crop and place"

    return FetchResult(
        records=_offline_records(commodity, state, district, limit),
        live=False,
        error=error,
    )


def _offline_records(
    commodity: str | None,
    state: str | None,
    district: str | None,
    limit: int,
) -> list[PriceRecord]:
    series = synthesize_price_series(
        commodity=commodity, state=state, district=district, days=1
    )
    return series[:limit]


def fetch_price_history(
    commodity: str,
    state: str | None = None,
    district: str | None = None,
    days: int = 45,
) -> list[PriceRecord]:
    """Historical daily records feeding the trend, the forecast and the charts.

    The open-data resource exposes only the current arrival day, so history
    has to be collected: the daily load (`app/jobs/ingest_prices.py`) saves
    each day's records in the price store. Once the store holds at least
    `HISTORY_MIN_REAL_DAYS` days for this crop and place, those real records
    are used. Until then, or with no store configured, the bundled sample
    series is used, every record tagged `source="sample"`. The two are never
    mixed in one series: a series spliced from real and simulated prices would
    show a jump that never happened.
    """
    from ..store import prices as price_store

    stored = price_store.history(commodity, state, district, days)
    if len({r.arrival_date for r in stored}) >= get_settings().history_min_real_days:
        return stored
    return synthesize_price_series(
        commodity=commodity, state=state, district=district, days=days
    )


def best_price_mandi(records: list[PriceRecord]) -> PriceRecord | None:
    """The record with the highest modal price — the mandi worth travelling to."""
    return max(records, key=lambda r: r.modal_price) if records else None


def price_dispersion_index(records: list[PriceRecord]) -> float:
    """Spread of modal prices across mandis, normalised by the mean.

    A high index means a farmer stands to gain materially by choosing a
    different mandi; the sell-decision agent treats it as an arbitrage signal.
    """
    if len(records) < 2:
        return 0.0
    prices = [r.modal_price for r in records]
    mean = sum(prices) / len(prices)
    if mean == 0:
        return 0.0
    return round((max(prices) - min(prices)) / mean, 4)


def recent_dates(days: int) -> list[str]:
    today = date.today()
    return [(today - timedelta(days=offset)).isoformat() for offset in range(days)]
