"""The live price client when data.gov.in is blocked, slow or failing.

data.gov.in refuses connections from some cloud regions: from Azure UAE North
every call was refused or timed out, and each price lookup waited ten seconds
for it. These tests pin the fix: a farmer's request never waits to find out
whether the portal answers. The bundled dataset answers until one small
request in the background (a probe, never retried) has found that it does; a
network failure is not retried; after a failure the next probe waits for the
pause; the daily load still asks the portal itself; and the API key never
reaches an error message or the log.
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import get_settings
from app.data import agmarknet_gov
from app.jobs import ingest_prices
from app.rag import faiss_store

KEY = "test-key-not-real"
RECORD = {
    "state": "Telangana",
    "district": "Warangal",
    "market": "Kesamudram",
    "commodity": "Tomato",
    "variety": "Local",
    "grade": "FAQ",
    "arrival_date": "08/12/2026",
    "min_price": "1000",
    "max_price": "1300",
    "modal_price": "1150",
}
# The home page asks for these as soon as it opens.
CROPS = ["Onion", "Potato", "Tomato", "Wheat", "Paddy(Dhan)(Common)", "Maize"]


@pytest.fixture(autouse=True)
def _live_portal(monkeypatch):
    monkeypatch.setenv("OFFLINE_MODE", "0")
    monkeypatch.setenv("AGMARKNET_API_KEY", KEY)
    get_settings.cache_clear()
    agmarknet_gov.reset_live_state()
    monkeypatch.setattr(agmarknet_gov.time, "sleep", lambda seconds: None)
    yield
    # A probe still running would reach the real httpx.get once the fake is undone.
    assert agmarknet_gov.wait_for_probe(10)
    agmarknet_gov.reset_live_state()


@pytest.fixture
def portal_up():
    """As after a probe that got through: requests call the portal."""
    agmarknet_gov.resume_live()


class FakeGet:
    """Stands in for httpx.get: plays its outcomes in order, then repeats the last.

    With a gate, each call waits for it (at most 10 s): a portal slow to answer.
    """

    def __init__(self, *outcomes, gate: threading.Event | None = None):
        self.outcomes = list(outcomes)
        self.calls: list[dict] = []
        self.called = threading.Event()
        self.gate = gate
        self._lock = threading.Lock()

    def __call__(self, url, params=None, timeout=None):
        with self._lock:
            self.calls.append({"url": url, "params": params, "timeout": timeout})
            outcome = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        self.called.set()
        if self.gate is not None:
            self.gate.wait(10)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _response(status: int, body: dict) -> httpx.Response:
    url = f"https://api.data.gov.in/resource/x?api-key={KEY}&format=json"
    return httpx.Response(status, json=body, request=httpx.Request("GET", url))


def _ask(crop: str = "Tomato"):
    return agmarknet_gov.fetch_prices(crop, "Telangana", "Warangal")


# --- requests never wait to find out ----------------------------------------
def test_six_requests_at_start_up_answer_at_once_with_one_probe(monkeypatch):
    monkeypatch.setattr(faiss_store, "build_in_background", lambda: None)
    slow = threading.Event()
    fake = FakeGet(_response(200, {"records": [RECORD]}), gate=slow)
    monkeypatch.setattr(httpx, "get", fake)

    def ask(client, crop):
        params = {"crop": crop, "state": "Telangana", "district": "Warangal"}
        return client.get("/mandi/prices", params=params)

    try:
        with TestClient(main.app) as client:  # runs the start-up
            assert fake.called.wait(5)  # the start-up probe waits on a slow portal
            started = time.monotonic()
            with ThreadPoolExecutor(len(CROPS)) as pool:
                answers = list(pool.map(lambda crop: ask(client, crop), CROPS))
            waited = time.monotonic() - started
            calls_meanwhile = len(fake.calls)
    finally:
        slow.set()

    assert waited < 5  # one that waited on the portal would take 10 s
    assert all(answer.status_code == 200 and answer.json() for answer in answers)
    assert {row["source"] for answer in answers for row in answer.json()} == {"sample"}
    assert calls_meanwhile == 1  # the start-up probe, and nothing else
    assert agmarknet_gov.wait_for_probe(5)
    assert agmarknet_gov.live_state() == "up"


def test_six_requests_at_once_start_one_probe_between_them(monkeypatch):
    slow = threading.Event()
    fake = FakeGet(_response(200, {"records": [RECORD]}), gate=slow)
    monkeypatch.setattr(httpx, "get", fake)
    together = threading.Barrier(len(CROPS))

    def ask(crop):
        together.wait(5)
        return _ask(crop)

    try:
        with ThreadPoolExecutor(len(CROPS)) as pool:
            results = list(pool.map(ask, CROPS))
        assert fake.called.wait(5)
        calls_meanwhile = len(fake.calls)
    finally:
        slow.set()

    assert all(result.records and not result.live for result in results)
    assert calls_meanwhile == 1
    assert agmarknet_gov.wait_for_probe(5)
    assert len(fake.calls) == 1


def test_a_successful_probe_makes_the_next_call_live(monkeypatch):
    fake = FakeGet(_response(200, {"records": [RECORD]}))
    monkeypatch.setattr(httpx, "get", fake)

    first = _ask()
    assert agmarknet_gov.wait_for_probe(5)
    second = _ask()

    assert first.records and not first.live  # answered at once, from the bundled data
    assert "checking in the background" in first.error
    probe = fake.calls[0]["params"]
    assert probe["limit"] == 1 and not any(name.startswith("filters") for name in probe)
    assert agmarknet_gov.live_state() == "up"
    assert second.live and second.records[0].market == "Kesamudram"
    assert len(fake.calls) == 2


def test_a_failed_probe_answers_from_bundled_data_and_checks_again_after_the_pause(
    monkeypatch,
):
    monkeypatch.setenv("AGMARKNET_PAUSE_SECONDS", "0")
    get_settings.cache_clear()
    # The first probe is refused; the next probe and the live call get through.
    fake = FakeGet(httpx.ConnectError("refused"), _response(200, {"records": [RECORD]}))
    monkeypatch.setattr(httpx, "get", fake)

    _ask()
    assert agmarknet_gov.wait_for_probe(5)
    assert agmarknet_gov.live_state() == "down"
    after_failure = _ask()  # the pause is over: bundled data at once, and a new probe
    assert agmarknet_gov.wait_for_probe(5)
    live = _ask()

    assert after_failure.records and not after_failure.live
    assert "skipped after a recent failure" in after_failure.error
    assert len(fake.calls) == 3  # two probes, then one live call
    assert live.live


@pytest.mark.parametrize("status", [403, 429, 503])
def test_a_probe_sends_one_request_even_for_an_error_status(monkeypatch, status):
    slept_in = []
    monkeypatch.setattr(
        agmarknet_gov.time, "sleep", lambda s: slept_in.append(threading.current_thread().name)
    )
    fake = FakeGet(_response(status, {"message": "refused"}))
    monkeypatch.setattr(httpx, "get", fake)

    result = _ask()
    assert agmarknet_gov.wait_for_probe(5)

    assert len(fake.calls) == 1  # a live call tries an error status three times
    assert "agmarknet-probe" not in slept_in
    assert agmarknet_gov.live_state() == "down"
    assert result.records and not result.live


def test_no_probe_starts_while_the_pause_runs(monkeypatch):
    fake = FakeGet(httpx.ConnectError("refused"))
    monkeypatch.setattr(httpx, "get", fake)

    _ask()
    assert agmarknet_gov.wait_for_probe(5)
    later = [_ask(crop) for crop in CROPS]
    assert agmarknet_gov.wait_for_probe(5)

    assert len(fake.calls) == 1
    assert agmarknet_gov.live_paused()
    assert all(result.records and not result.live for result in later)


@pytest.mark.parametrize("setting", ["offline mode", "no key"])
def test_without_live_mode_the_portal_is_never_checked(monkeypatch, setting):
    if setting == "offline mode":
        monkeypatch.setenv("OFFLINE_MODE", "1")
    else:
        monkeypatch.delenv("AGMARKNET_API_KEY")
        monkeypatch.delenv("DATA_GOV_API_KEY", raising=False)
    get_settings.cache_clear()
    fake = FakeGet(_response(200, {"records": [RECORD]}))
    monkeypatch.setattr(httpx, "get", fake)

    assert agmarknet_gov.start_probe() is False
    result = _ask()
    assert agmarknet_gov.wait_for_probe(5)

    assert result.records and not result.live
    assert fake.calls == []


# --- live calls, once the portal is known to answer --------------------------
@pytest.mark.parametrize(
    "failure",
    [
        httpx.ConnectError("[Errno 111] Connection refused"),
        httpx.ConnectTimeout("timed out"),
        httpx.ReadTimeout("timed out"),
    ],
)
def test_a_network_failure_is_not_retried(monkeypatch, portal_up, failure):
    fake = FakeGet(failure)
    monkeypatch.setattr(httpx, "get", fake)

    result = _ask()

    assert len(fake.calls) == 1
    assert result.records and not result.live  # the bundled data still answers
    assert str(failure) in result.error


def test_after_a_failure_live_calls_pause(monkeypatch, portal_up):
    fake = FakeGet(httpx.ConnectError("[Errno 111] Connection refused"))
    monkeypatch.setattr(httpx, "get", fake)

    _ask()
    second = agmarknet_gov.fetch_prices("Onion", "Telangana", "Warangal")
    assert agmarknet_gov.wait_for_probe(5)

    assert len(fake.calls) == 1  # the second question never waited on the portal
    assert agmarknet_gov.live_paused()
    assert second.records and not second.live
    assert "skipped after a recent failure" in second.error


def test_a_failed_live_call_is_checked_again_after_the_pause(monkeypatch, portal_up):
    monkeypatch.setenv("AGMARKNET_PAUSE_SECONDS", "0")
    get_settings.cache_clear()
    fake = FakeGet(httpx.ConnectError("refused"), _response(200, {"records": [RECORD]}))
    monkeypatch.setattr(httpx, "get", fake)

    _ask()
    after_failure = _ask()  # a probe goes out instead of this request
    assert agmarknet_gov.wait_for_probe(5)
    result = _ask()

    assert not after_failure.live
    assert len(fake.calls) == 3
    assert result.live
    assert result.records[0].market == "Kesamudram"


def test_an_error_status_from_the_portal_is_still_retried(monkeypatch, portal_up):
    fake = FakeGet(_response(503, {}), _response(200, {"records": [RECORD]}))
    monkeypatch.setattr(httpx, "get", fake)

    result = _ask()

    assert len(fake.calls) == 2
    assert result.live


def test_connecting_has_a_shorter_limit_than_reading(monkeypatch, portal_up):
    fake = FakeGet(_response(200, {"records": [RECORD]}))
    monkeypatch.setattr(httpx, "get", fake)

    _ask()

    timeout = fake.calls[0]["timeout"]
    assert (timeout.connect, timeout.read) == (3.0, 10.0)


# --- the daily load ------------------------------------------------------------
def test_the_daily_load_asks_the_portal_whatever_the_service_knows(monkeypatch):
    agmarknet_gov._pause_live("refused")  # the service skips the portal now
    fake = FakeGet(_response(200, {"total": 1, "records": [RECORD]}))
    monkeypatch.setattr(httpx, "get", fake)

    assert ingest_prices.fetch_all_records() == [RECORD]
    assert len(fake.calls) == 1
    assert agmarknet_gov.live_state() == "down"  # and the load leaves that alone


def test_a_failed_daily_load_fails_loudly_without_the_key(monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'prices.db'}")
    get_settings.cache_clear()
    agmarknet_gov._pause_live("refused")
    fake = FakeGet(_response(403, {"message": "Invalid key"}))
    monkeypatch.setattr(httpx, "get", fake)

    with caplog.at_level("ERROR"):
        assert ingest_prices.main([]) == 1

    assert len(fake.calls) == get_settings().http_max_retries  # it tried, as before
    assert "load failed" in caplog.text and "403" in caplog.text
    assert "api-key=***" in caplog.text and KEY not in caplog.text


# --- the key ---------------------------------------------------------------------
def test_the_key_never_reaches_an_error_or_the_log(monkeypatch, caplog):
    monkeypatch.setattr(httpx, "get", FakeGet(_response(403, {"message": "Invalid key"})))

    with caplog.at_level("INFO"):
        _ask()  # the probe meets the error
        assert agmarknet_gov.wait_for_probe(5)
        skipped = _ask()
        agmarknet_gov.resume_live()
        live = _ask()  # and so does a live call
        paused = _ask()

    assert "Agmarknet check failed" in caplog.text
    assert "403" in live.error
    assert "api-key=***" in skipped.error and "api-key=***" in live.error
    for text in (skipped.error, live.error, paused.error, caplog.text):
        assert KEY not in text


def test_the_request_line_httpx_logs_never_shows_the_key(monkeypatch, portal_up, caplog):
    def answer(request):
        return httpx.Response(200, json={"records": [RECORD]})

    def through_httpx(url, params=None, timeout=None):
        # A real httpx client, so its own request log line is written.
        with httpx.Client(transport=httpx.MockTransport(answer)) as client:
            return client.get(url, params=params, timeout=timeout)

    monkeypatch.setattr(httpx, "get", through_httpx)

    with caplog.at_level("INFO"):
        assert _ask().live

    assert "HTTP Request" in caplog.text and "api-key=***" in caplog.text
    assert KEY not in caplog.text


# --- health ----------------------------------------------------------------------
def test_health_reports_what_is_known_about_the_portal(monkeypatch):
    monkeypatch.setattr(main, "settings", get_settings())
    monkeypatch.setattr(httpx, "get", FakeGet(httpx.ConnectError("refused")))
    client = TestClient(main.app)

    def portal():
        body = client.get("/health").json()
        return body["agmarknet_live"], body["agmarknet_state"], body["agmarknet_paused"]

    assert portal() == (True, "unknown", False)
    _ask()
    assert agmarknet_gov.wait_for_probe(5)
    assert portal() == (True, "down", True)
    agmarknet_gov.resume_live()
    assert portal() == (True, "up", False)
