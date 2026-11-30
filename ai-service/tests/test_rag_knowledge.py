"""Retrieval-augmented answering: the knowledge base, the topic detector, the
answer plan, conversation carry-over and the multilingual fact-checker."""

from __future__ import annotations

import importlib
import re
from datetime import date

import pytest

from app.agents.answer import weather_sentences
from app.agents.plan import settle_topic
from app.agents.specialists import FactCheckAgent, amounts_in
from app.data.weather import DayWeather, WeatherOutlook
from app.i18n.detect import detect_language
from app.nlp.crops import CROPS
from app.nlp.entities import extract_crop
from app.nlp.pipeline import run as parse
from app.nlp.topics import detect_topic
from app.rag import knowledge
from app.rag.knowledge.msp import MSP_TABLE
from app.rag.knowledge.seasons import SEASON_BY_COMMODITY
from app.schemas import FactCheckClaim, QueryRequest

LANGUAGES = ("en", "hi", "bho", "mai", "mr", "bn", "ta")
# Devanagari letters. The danda (।, U+0964) is shared: Bengali ends sentences with it too.
DEVANAGARI = re.compile(r"[ऀ-ॣ०-ॿ]")
TAMIL = re.compile(r"[஀-௿]")
BENGALI = re.compile(r"[ঀ-৿]")


def ask(orchestrator, query: str, **extra):
    return orchestrator.run(QueryRequest(query=query, **extra))


# --- the knowledge base ------------------------------------------------------
def test_every_crop_has_a_season_row():
    assert [c.commodity for c in CROPS if c.commodity not in SEASON_BY_COMMODITY] == []


@pytest.mark.parametrize("row", MSP_TABLE, ids=lambda row: row.commodity)
def test_msp_rows_are_valid(row):
    assert row.kind in {"kharif", "rabi", "season", "frp"}
    assert row.source
    starts = [price.starts for price in row.prices]
    assert starts == sorted(starts), "support prices must be listed oldest first"
    for earlier, later in zip(row.prices, row.prices[1:]):
        assert earlier.ends < later.starts, "marketing seasons must not overlap"
    for price in row.prices:
        assert price.value > 0 and price.starts < price.ends
        # "2026-27" for a marketing season, "2026" for copra's calendar year.
        assert re.fullmatch(r"\d{4}(?:-\d{2})?", price.season)


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("row", MSP_TABLE, ids=lambda row: row.commodity)
def test_msp_cards_render_their_figure_in_every_language(row, language):
    card = knowledge.msp_card(row.commodity)
    text = knowledge.render(card.id, language, asked=row.commodity)
    current = row.current(date.today())
    assert f"{current.value:.0f}" in text.replace(",", "")


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_card_renders_in_every_language(language):
    empty = [
        card.id for card in knowledge.all_cards()
        if not knowledge.render(card.id, language, asked=card.commodity).strip()
    ]
    assert empty == []


# --- reading money and enforcing it ------------------------------------------
@pytest.mark.parametrize(
    "text, value",
    [
        ("The best rate is Rs 2,415 per quintal.", 2415.0),
        ("भाव ₹1,462 है", 1462.0),
        ("भाव लगभग 2172 रुपये प्रति क्विंटल है।", 2172.0),
        ("দাম প্রায় 923 টাকা প্রতি কুইন্টাল।", 923.0),
        ("விலை சுமார் 1210 ரூபாய்.", 1210.0),
    ],
)
def test_amounts_are_read_in_every_script(text, value):
    assert value in amounts_in(text)


def test_unverified_figures_are_stripped_from_indic_text():
    claims = [FactCheckClaim(claim="Price of Rs 9999 per quintal", status="insufficient_evidence")]
    text = "पटना में आलू का भाव 923 रुपये है। कल भाव 9999 रुपये हो जाएगा। मंडी जाकर पक्का कर लें।"
    stripped = FactCheckAgent.strip_unverified(text, claims)
    assert "9999" not in stripped
    assert "923" in stripped and "पक्का" in stripped
    assert FactCheckAgent.has_unverified(text, claims)
    assert not FactCheckAgent.has_unverified(stripped, claims)


# --- topics --------------------------------------------------------------------
def _nlp_cases():
    for module in ("eval.dataset", "eval.challenge", "eval.holdout_v1", "eval.holdout"):
        loaded = importlib.import_module(module)
        cases = next(v for k, v in vars(loaded).items() if k.endswith("_CASES"))
        yield from cases


def test_topics_do_not_fire_on_ordinary_market_questions():
    # The 587 NLP questions are market questions. A handful genuinely ask about
    # the support price, procurement or the season; no other topic may fire,
    # because a topic replaces the price answer.
    fired = {}
    for case in _nlp_cases():
        nlp = parse(case.query)
        topic = settle_topic(case.query, nlp, detect_topic(case.query, nlp.crop))
        if topic:
            fired[case.query] = topic.name
    assert set(fired.values()) <= {"msp", "procurement", "season"}, fired
    assert len(fired) <= 10, fired


@pytest.mark.parametrize(
    "query, topic",
    [
        # when + cheap / arrives -> the crop calendar
        ("soyabean kab aati hai mandi me", "season"),
        ("आलू के भाव कब ऊँच रहेला", "season"),
        ("गहूम कहिया सस्त भेटैत अछि", "season"),
        ("আলু কোন সময়ে সবচেয়ে দামি হয়", "season"),
        ("வெங்காயம் எந்த மாதங்களில் மலிவாக கிடைக்கும்?", "season"),
        ("Where is most of India's cotton grown?", "season"),
        # how + keep -> storage, with words in between
        ("pyaz ko lambe samay tak kaise surakshit rakhe", "storage"),
        ("बटाटे जास्त दिवस कसे टिकवायचे?", "storage"),
        ("ধান ঘরে কীভাবে রাখলে পোকা ধরবে না", "storage"),
        ("how many months do rabi onions last", "storage"),
        ("आलू हरा क्यों पड़ जाता है रखने पर", "storage"),
        # government + buy -> the support price; + sell or "how" -> procurement
        ("धान सरकार कितने में खरीदेगी इस साल", "msp"),
        ("How do I register to sell paddy to the government?", "procurement"),
        ("सरकारी केंद्र पर धान बेचने के लिए क्या कागज़ चाहिए", "procurement"),
        # two units -> a conversion
        ("ek ton me kitne quintal hote hai", "units"),
        ("क्विंटल आणि किलो यात काय फरक", "units"),
        ("Will a ban on onion exports lower prices?", "policy"),
        ("mandi me kitna tax lagta hai", "charges"),
        ("weather tomorrow in Pune", "weather"),
    ],
)
def test_cue_pairs_find_the_topic(query, topic):
    assert detect_topic(query, extract_crop(query)[0]).name == topic


@pytest.mark.parametrize(
    "query",
    [
        "how was onion price last week",   # "how" + "last" is not storage
        "आता भाव कधी वाढणार",            # Marathi "now", not "comes"
        "kanda aata viku ki thambu",
        "pyaz ka bhav kab badhega",        # a forecast question, not the calendar
        "onion price in Nashik",
    ],
)
def test_market_questions_get_no_topic(query):
    nlp = parse(query)
    assert not settle_topic(query, nlp, detect_topic(query, nlp.crop))


def test_a_topic_word_in_a_price_question_does_not_displace_the_price():
    for query in ("wheat price per kg in Patna", "season ka pehla aam kya bhav hai"):
        nlp = parse(query)
        assert not settle_topic(query, nlp, detect_topic(query, nlp.crop)), query
    # ... but a real unit question, or a "why" question, keeps its topic.
    query = "how many kg in a quintal of wheat"
    nlp = parse(query)
    assert settle_topic(query, nlp, detect_topic(query, nlp.crop)).name == "units"
    query = "Why are tomato prices so volatile?"
    nlp = parse(query)
    assert settle_topic(query, nlp, detect_topic(query, nlp.crop)).name == "season"


# --- reading the question --------------------------------------------------------
@pytest.mark.parametrize(
    "query, language",
    [
        ("rate batao", "hi"),
        ("tum kaun ho", "hi"),
        ("crop insurance claim kaise kare", "hi"),
        ("soyabean ka samarthan mulya", "hi"),
        ("masoor dal msp", "en"),            # crop names alone are not Hindi
        ("coconut rate Pollachi", "en"),     # a town, not a Marathi genitive
        ("tapioca price Salem", "en"),
        ("mungachi adharbhut kimmat", "mr"),
        ("हमीभावाने सोयाबीन विकण्यासाठी नोंदणी कशी करायची", "mr"),
        ("इलायची का भाव", "hi"),             # cardamom, not Marathi "-ायची"
        ("पियाज के भाव कब जादे रहेला?", "bho"),
        ("करेला का भाव क्या है", "hi"),      # bitter gourd, not a -ेला verb
    ],
)
def test_language_detection(query, language):
    assert detect_language(query) == language


def test_romanised_mango_needs_a_market_word():
    assert extract_crop("aam ka bhav kya hai")[0] == "Mango"
    assert extract_crop("aam aadmi ka bhav")[0] is None
    assert extract_crop("I am a farmer")[0] is None
    assert extract_crop("mungachi adharbhut kimmat")[0] == "Green Gram (Moong)(Whole)"


# --- answer modes ------------------------------------------------------------------
@pytest.mark.parametrize(
    "query, mode",
    [
        ("onion price in Nashik", "market"),
        ("wheat price per kg in Patna", "market"),
        ("কলকাতার বাজার দর", "overview"),
        ("rate batao", "clarify"),
        ("what is the capital of Bihar", "help"),
        ("wheat MSP", "knowledge"),
        ("how to store onions", "knowledge"),
    ],
)
def test_answer_modes(orchestrator, query, mode):
    assert ask(orchestrator, query).answer_mode == mode


def test_the_card_for_the_asked_crop_answers_first(orchestrator):
    for query, card in (
        ("how do I store potatoes", "guide:potato-storage"),
        ("how do I store onions", "guide:onion-storage"),
        ("best way to keep garlic after harvest", "guide:onion-storage"),
        ("What is the MSP of maize?", "msp:Maize"),
    ):
        response = ask(orchestrator, query)
        assert response.sources and response.sources[0].id == card, query


def test_a_follow_up_carries_the_crop_and_place(orchestrator):
    first = ask(orchestrator, "onion price in Nashik")
    context = {"crop": first.crop, "state": first.state, "district": first.district,
               "intent": first.intent}
    follow = ask(orchestrator, "should I sell now?", context=context)
    assert follow.crop == "Onion"
    assert follow.district == "Nashik"
    assert follow.live_mandi_prices

    # A new crop keeps the place and the question: "and tomato?"
    other = ask(orchestrator, "and tomato?", context=context)
    assert other.crop == "Tomato" and other.district == "Nashik"

    # "thank you" is not a follow-up, so nothing is carried and no price quoted.
    thanks = ask(orchestrator, "thank you", context=context)
    assert thanks.answer_mode == "help"
    assert not thanks.live_mandi_prices


def test_a_weather_question_takes_the_place_but_not_the_crop(orchestrator):
    context = {"crop": "Wheat", "state": "Maharashtra", "district": "Pune",
               "intent": "price_query"}
    response = ask(orchestrator, "what will the weather be this week?", context=context)
    assert response.answer_mode == "knowledge" and response.topic == "weather"
    assert response.district == "Pune"
    assert not response.live_mandi_prices


# --- weather -------------------------------------------------------------------------
def _outlook(**extra) -> WeatherOutlook:
    days = [DayWeather(f"2026-07-0{i}", rain, 33.0, 24.0)
            for i, rain in enumerate((0.0, 80.0, 30.0, 5.0, 0.0, 0.0, 1.0), start=1)]
    values = {"heavy_rain_days": 1, "supply_risk": "disruption", **extra}
    return WeatherOutlook("Pune", "Maharashtra", days, "open-meteo", True, **values)


@pytest.mark.parametrize("language", LANGUAGES)
def test_weather_is_told_in_the_readers_own_words(language):
    sentences = weather_sentences(_outlook(), language, "Pune")
    text = " ".join(sentences)
    assert len(sentences) == 3          # the window, tomorrow, the heavy-rain warning
    assert "80" in text and "116" in text  # tomorrow's rain and the week's total
    if language == "ta":
        assert TAMIL.search(text) and not DEVANAGARI.search(text)
    elif language == "bn":
        assert BENGALI.search(text) and not DEVANAGARI.search(text)
    elif language == "en":
        assert not DEVANAGARI.search(text)


def test_a_market_answer_states_weather_in_its_own_language():
    # The weather tool writes its summary in English and Hindi only; a Tamil
    # answer used to carry the Hindi one.
    for language, script in (("ta", TAMIL), ("bn", BENGALI), ("mr", DEVANAGARI)):
        text = " ".join(weather_sentences(_outlook(), language, "Pune", lead=False))
        assert script.search(text), language
        if language != "mr":
            assert not DEVANAGARI.search(text), language


def test_a_weather_question_is_answered_with_the_forecast(orchestrator):
    response = ask(orchestrator, "weather tomorrow in Pune")
    assert response.answer_mode == "knowledge"
    assert response.topic == "weather"
    assert "mm" in response.answer and "°C" in response.answer
    assert not response.live_mandi_prices
    kinds = [source.kind for source in response.sources]
    assert "weather" in kinds and kinds.index("weather") >= 0
    weather = next(source for source in response.sources if source.kind == "weather")
    # Offline the forecast is the seasonal climatology, and it must say so.
    assert weather.authority == "estimate" and "not a live forecast" in weather.source


# --- locating by IP ----------------------------------------------------------
@pytest.mark.parametrize(
    "address", ["::1", "::ffff:127.0.0.1", "127.0.0.1", "10.1.2.3", "172.20.0.5",
                "192.168.1.9", "100.64.0.7", "fe80::1%en0", "not-an-ip"],
)
def test_ip_lookup_never_leaves_the_machine_for_local_addresses(monkeypatch, address):
    import httpx

    from app.config import get_settings
    from app.nlp import location

    def refuse(*_args, **_kwargs):
        raise AssertionError("no address that is not public may be sent out")

    monkeypatch.setattr(httpx, "get", refuse)
    monkeypatch.setenv("OFFLINE_MODE", "0")
    monkeypatch.setenv("IP_GEOLOCATION", "1")
    get_settings.cache_clear()
    assert location.from_ip(address) is None


def test_ip_lookup_is_opt_in(monkeypatch):
    import httpx

    from app.config import get_settings
    from app.nlp import location

    def refuse(*_args, **_kwargs):
        raise AssertionError("IP geolocation must be switched on before it is used")

    monkeypatch.setattr(httpx, "get", refuse)
    monkeypatch.setenv("OFFLINE_MODE", "0")
    monkeypatch.delenv("IP_GEOLOCATION", raising=False)
    get_settings.cache_clear()
    assert location.from_ip("203.0.113.9") is None
