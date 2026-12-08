"""The farmer's home place, and the weather where the farmer is now.

The web app sends its home place (the saved profile, else Warangal) with
every question. It answers only questions that name no place: a district in
the question, a pincode, GPS or the conversation so far always wins.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.data.sample_dataset import MARKETS
from app.main import app
from app.nlp import location
from app.schemas import ConversationContext, GeoPoint, HomePlace, QueryRequest

client = TestClient(app)
WARANGAL = HomePlace(state="Telangana", district="Warangal")


# --- resolution --------------------------------------------------------------


def test_home_answers_a_question_that_names_no_place():
    found = location.resolve("tomato price", home=("Telangana", "Warangal"))
    assert (found.state, found.district, found.resolved_by) == ("Telangana", "Warangal", "home")


def test_a_named_place_a_pincode_and_gps_all_beat_home():
    home = ("Telangana", "Warangal")
    assert location.resolve("onion price in Nashik", home=home).district == "Nashik"
    assert location.resolve("tomato price", pincode="823001", home=home).district == "Gaya"
    gps = GeoPoint(latitude=26.12, longitude=85.36)
    assert location.resolve("tomato price", coordinates=gps, home=home).district == "Muzaffarpur"


def test_a_state_named_in_the_question_beats_home():
    found = location.resolve("tomato price in Bihar", home=("Telangana", "Warangal"))
    assert found.state == "Bihar"
    assert found.resolved_by != "home"


def test_a_home_place_we_do_not_know_is_ignored():
    assert location.resolve("tomato price", home=("Atlantis", "Warangal")).resolved_by == "unresolved"
    # A district outside its state keeps only the state.
    found = location.resolve("tomato price", home=("Telangana", "Patna"))
    assert (found.state, found.district) == ("Telangana", None)


# --- answers -----------------------------------------------------------------


def test_an_unplaced_question_is_answered_for_warangal(orchestrator):
    response = orchestrator.run(QueryRequest(query="Should I sell onions now or wait?", home=WARANGAL))
    assert (response.state, response.district) == ("Telangana", "Warangal")
    # The answer leads with a mandi in Warangal itself, not a neighbour.
    assert any(market in response.english_answer for market in MARKETS["Warangal"])


def test_the_conversation_beats_home(orchestrator):
    previous = ConversationContext(crop="Onion", state="Maharashtra", district="Nashik")
    response = orchestrator.run(
        QueryRequest(query="should I sell now?", home=WARANGAL, context=previous)
    )
    assert response.district == "Nashik"


def test_without_a_home_place_nothing_changes(orchestrator):
    response = orchestrator.run(QueryRequest(query="tomato price"))
    assert response.district != "Warangal"


def test_the_api_takes_a_home_place():
    response = client.post(
        "/agent/query",
        json={"query": "tomato price", "home": {"state": "Telangana", "district": "Warangal"}},
    )
    assert response.status_code == 200
    assert response.json()["district"] == "Warangal"


# --- weather where the farmer is ----------------------------------------------


def test_weather_at_a_position_names_the_nearest_district():
    response = client.get("/weather/outlook", params={"lat": 17.97, "lon": 79.59, "days": 7})
    assert response.status_code == 200
    body = response.json()
    assert (body["state"], body["district"]) == ("Telangana", "Warangal")
    assert len(body["days"]) == 7


def test_a_position_overrides_the_place_sent_with_it():
    response = client.get(
        "/weather/outlook", params={"lat": 17.97, "lon": 79.59, "state": "Bihar", "district": "Patna"}
    )
    assert response.json()["district"] == "Warangal"


def test_weather_far_from_any_district_has_no_place_name():
    body = client.get("/weather/outlook", params={"lat": 51.5, "lon": -0.1}).json()
    assert body["state"] is None and body["district"] is None
    assert body["days"]


def test_a_position_off_the_globe_is_refused():
    assert client.get("/weather/outlook", params={"lat": 123, "lon": 79.6}).status_code == 422
