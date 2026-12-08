"""The live price client when data.gov.in is blocked, slow or failing.

data.gov.in refuses connections from some cloud regions: from Azure UAE North
every call was refused or timed out. Each price question then waited on three
tries per call, and the gateway gave up at 38 s. These tests pin the fix: a
network failure is not retried, live calls pause after a failure, and the API
key never reaches an error message or the log.
"""

from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import get_settings
from app.data import agmarknet_gov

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


@pytest.fixture(autouse=True)
def _live_portal(monkeypatch):
    monkeypatch.setenv("OFFLINE_MODE", "0")
    monkeypatch.setenv("AGMARKNET_API_KEY", KEY)
    get_settings.cache_clear()
    agmarknet_gov.resume_live()
    monkeypatch.setattr(agmarknet_gov.time, "sleep", lambda seconds: None)
    yield
    agmarknet_gov.resume_live()


class FakeGet:
    """Stands in for httpx.get: plays its outcomes in order, then repeats the last."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.calls: list[dict] = []

    def __call__(self, url, params=None, timeout=None):
        self.calls.append({"url": url, "params": params, "timeout": timeout})
        outcome = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _response(status: int, body: dict) -> httpx.Response:
    url = f"https://api.data.gov.in/resource/x?api-key={KEY}&format=json"
    return httpx.Response(status, json=body, request=httpx.Request("GET", url))


def _ask():
    return agmarknet_gov.fetch_prices("Tomato", "Telangana", "Warangal")


@pytest.mark.parametrize(
    "failure",
    [
        httpx.ConnectError("[Errno 111] Connection refused"),
        httpx.ConnectTimeout("timed out"),
        httpx.ReadTimeout("timed out"),
    ],
)
def test_a_network_failure_is_not_retried(monkeypatch, failure):
    fake = FakeGet(failure)
    monkeypatch.setattr(httpx, "get", fake)

    result = _ask()

    assert len(fake.calls) == 1
    assert result.records and not result.live  # the bundled data still answers
    assert str(failure) in result.error


def test_after_a_failure_live_calls_pause(monkeypatch):
    fake = FakeGet(httpx.ConnectError("[Errno 111] Connection refused"))
    monkeypatch.setattr(httpx, "get", fake)

    _ask()
    second = agmarknet_gov.fetch_prices("Onion", "Telangana", "Warangal")

    assert len(fake.calls) == 1  # the second question never waited on the portal
    assert agmarknet_gov.live_paused()
    assert second.records and not second.live
    assert "skipped after a recent failure" in second.error


def test_live_calls_resume_when_the_pause_ends(monkeypatch):
    monkeypatch.setenv("AGMARKNET_PAUSE_SECONDS", "0")
    get_settings.cache_clear()
    fake = FakeGet(httpx.ConnectError("refused"), _response(200, {"records": [RECORD]}))
    monkeypatch.setattr(httpx, "get", fake)

    _ask()
    result = _ask()

    assert len(fake.calls) == 2
    assert result.live
    assert result.records[0].market == "Kesamudram"


def test_an_error_status_from_the_portal_is_still_retried(monkeypatch):
    fake = FakeGet(_response(503, {}), _response(200, {"records": [RECORD]}))
    monkeypatch.setattr(httpx, "get", fake)

    result = _ask()

    assert len(fake.calls) == 2
    assert result.live


def test_the_key_never_reaches_an_error_or_the_log(monkeypatch, caplog):
    monkeypatch.setattr(httpx, "get", FakeGet(_response(403, {"message": "Invalid key"})))

    with caplog.at_level("WARNING"):
        result = _ask()
        paused = _ask()

    assert "403" in result.error
    assert "api-key=***" in result.error
    for text in (result.error, paused.error, caplog.text):
        assert KEY not in text


def test_connecting_has_a_shorter_limit_than_reading(monkeypatch):
    fake = FakeGet(_response(200, {"records": [RECORD]}))
    monkeypatch.setattr(httpx, "get", fake)

    _ask()

    timeout = fake.calls[0]["timeout"]
    assert (timeout.connect, timeout.read) == (3.0, 10.0)


def test_health_reports_a_pause(monkeypatch):
    monkeypatch.setattr(main, "settings", get_settings())
    monkeypatch.setattr(httpx, "get", FakeGet(httpx.ConnectError("refused")))
    client = TestClient(main.app)

    assert client.get("/health").json()["agmarknet_paused"] is False
    _ask()
    body = client.get("/health").json()
    assert body["agmarknet_live"] is True
    assert body["agmarknet_paused"] is True
