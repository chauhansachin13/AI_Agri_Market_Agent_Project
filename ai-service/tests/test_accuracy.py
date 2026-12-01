"""Accuracy floors, enforced as tests.

`eval/run_eval.py` prints the full report; this file pins the same metrics so a
change that quietly degrades classification fails the normal test run rather
than waiting to be noticed in a report nobody re-runs.

The thresholds are set a little below the measured figures. They are a floor
against regression, not a target to tune towards — tightening them to the
current numbers would make every harmless lexicon addition a test failure.
"""

from __future__ import annotations

import pytest

from eval.dataset import ALL_CASES, BY_LANGUAGE
from eval.metrics import Report

from app.i18n.detect import detect_language
from app.nlp import pipeline


@pytest.fixture(scope="module")
def reports():
    intent = Report("intent")
    language = Report("language")
    crop = Report("crop")
    location = Report("location")

    for case in ALL_CASES:
        result = pipeline.run(case.query)
        intent.add(case.intent, result.intent, case.query)
        language.add(case.language, detect_language(case.query), case.query)
        crop.add(case.crop or "<none>", result.crop or "<none>", case.query)
        if case.district or case.state:
            location.add(
                case.district or case.state or "",
                result.location.district or result.location.state or "<none>",
                case.query,
            )

    return {"intent": intent, "language": language, "crop": crop, "location": location}


def test_the_evaluation_set_is_substantial():
    # A floor that passes on three examples is not a floor.
    assert len(ALL_CASES) >= 100
    assert len(BY_LANGUAGE) == 7


def test_intent_accuracy_meets_the_reported_target(reports):
    assert reports["intent"].accuracy >= 0.90


def test_no_intent_class_collapses(reports):
    """Overall accuracy can hide a class that never fires.

    A classifier that answered `price_query` to everything would score well on
    this set, since price questions dominate it. Per-class recall is what
    catches that.
    """
    for label, metrics in reports["intent"].classes.items():
        if metrics.support:
            assert metrics.recall >= 0.75, f"{label} recall collapsed"


def test_language_detection_accuracy(reports):
    assert reports["language"].accuracy >= 0.90


def test_every_language_is_detected_at_least_sometimes(reports):
    for code in BY_LANGUAGE:
        metrics = reports["language"].classes.get(code)
        assert metrics and metrics.recall >= 0.70, f"{code} detection collapsed"


def test_crop_extraction_accuracy(reports):
    assert reports["crop"].accuracy >= 0.90


def test_location_resolution_accuracy(reports):
    assert reports["location"].accuracy >= 0.85


def test_no_crop_is_detected_when_none_is_named():
    """A false positive here sends the farmer prices for a crop they never asked about."""
    for case in ALL_CASES:
        if case.crop is None and "no-crop" in case.tags:
            assert pipeline.run(case.query).crop is None, case.query


# --------------------------------------------------------------------------- #
# Grounding
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def grounding():
    from app.agents.orchestrator import ReActOrchestrator
    from app.schemas import QueryRequest

    orchestrator = ReActOrchestrator()
    total = 0
    grounded = 0
    unsupported: list[str] = []

    # A subset keeps the test fast; run_eval covers the whole set.
    for case in ALL_CASES[::3]:
        response = orchestrator.run(QueryRequest(query=case.query))
        for claim in response.fact_check_claims:
            total += 1
            if claim.status == "insufficient_evidence":
                unsupported.append(f"{case.query} -> {claim.claim}")
            else:
                grounded += 1

    return {"total": total, "grounded": grounded, "unsupported": unsupported}


def test_every_price_claim_is_traceable(grounding):
    """The core guarantee: no figure reaches a farmer without a source."""
    assert grounding["total"] > 0
    assert not grounding["unsupported"], grounding["unsupported"][:5]


def test_grounded_rate_meets_the_reported_target(grounding):
    rate = grounding["grounded"] / grounding["total"]
    assert rate >= 0.95


# --------------------------------------------------------------------------- #
# Forecasting
# --------------------------------------------------------------------------- #
def test_the_forecaster_beats_the_naive_baseline_on_most_series():
    """A trained model that cannot beat repeating the last value is not worth shipping.

    Scored from the twelve fixed forecast dates `eval/run_eval.py` uses, not
    from today. The bundled series are built from the calendar, so when this
    test forecast only the week before the day it ran, one week of a seasonal
    curve decided it: it failed on every run from late November to mid
    December 2026 and passed the rest of the year, with no code changed. On
    the fixed dates the model wins 81 of the 96 windows; no single date drops
    below 4 of 8.
    """
    from datetime import timedelta

    from app.data.sample_dataset import synthesize_price_series
    from app.forecast.models import RidgeARForecaster, SeasonalNaiveForecaster
    from app.tools.forecast_tool import series_start_day
    from app.tools.prediction_tool import _daily_modal_series
    from eval.run_eval import FORECAST_ORIGINS

    horizon, history_days = 7, 120
    ridge, naive = RidgeARForecaster(), SeasonalNaiveForecaster()
    wins = attempts = 0

    for crop in ("Tomato", "Onion", "Wheat", "Potato"):
        for state, district in (("Bihar", "Patna"), ("Madhya Pradesh", "Indore")):
            for origin in FORECAST_ORIGINS:
                records = synthesize_price_series(
                    commodity=crop,
                    state=state,
                    district=district,
                    days=history_days + horizon,
                    reference_date=origin + timedelta(days=horizon),
                )
                series = _daily_modal_series(records)
                train, test = series[:-horizon], series[-horizon:]
                # Called as the app calls it, with the day of the year the
                # series starts on.
                day = series_start_day(records)

                def mape(predictions):
                    errors = [abs(p - a) / a for p, a in zip(predictions, test) if a]
                    return sum(errors) / len(errors) if errors else 0.0

                attempts += 1
                if mape([p.value for p in ridge.fit_predict(train, horizon, day).points]) < mape(
                    [p.value for p in naive.fit_predict(train, horizon, day).points]
                ):
                    wins += 1

    assert attempts == 96
    assert wins / attempts >= 0.6, f"beat the baseline on only {wins}/{attempts} windows"


# --------------------------------------------------------------------------- #
# Multi-script places
#
# These exist because their absence hid a real bug: every location case in the
# evaluation set was Hindi or English, so a Bengali or Tamil farmer naming their
# own district was silently not resolved at all — the query fell back to the
# default districts and answered about somewhere else.
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "query,district,state",
    [
        ("পাটনায় গমের দাম কত?", "Patna", "Bihar"),
        ("মুজাফফরপুরে আলুর দর", "Muzaffarpur", "Bihar"),
        ("পাটনায় গম কে কিনছে", "Patna", "Bihar"),
        ("பாட்னாவில் கோதுமை விலை என்ன?", "Patna", "Bihar"),
        ("கயாவில் தக்காளி விலை", "Gaya", "Bihar"),
        ("इंदौर मध्ये कांद्याचा भाव", "Indore", "Madhya Pradesh"),
    ],
)
def test_districts_named_in_any_script_resolve(query, district, state):
    result = pipeline.run(query)
    assert result.location.district == district
    assert result.location.state == state


def test_a_state_named_in_tamil_resolves():
    """Tamil's locative replaces the pulli: பீகார் + இல் -> பீகாரில்.

    The citation form is therefore not a prefix of the inflected one, so
    matching has to run against the stem.
    """
    assert pipeline.run("பீகாரில் வெங்காயம் விலை").location.state == "Bihar"


@pytest.mark.parametrize(
    "language,district,expected",
    [
        ("hi", "Patna", "पटना"),
        ("mr", "Patna", "पटना"),
        ("bn", "Patna", "পাটনা"),
        ("ta", "Patna", "பாட்னா"),
        ("en", "Patna", "Patna"),
    ],
)
def test_places_render_in_the_readers_script(language, district, expected):
    """A Tamil answer read "Gaya, Muzaffarpur, Patna அருகே" before this."""
    from app.nlp.lexicon import localise_place

    assert localise_place(district, language) == expected


def test_a_place_stem_never_shadows_another_places_name():
    """Stems are added for inflection, and must not capture a different place."""
    from app.nlp.lexicon import PLACE_ALIASES, PLACE_NAMES

    for canonical, forms in PLACE_NAMES.items():
        for form in forms.values():
            assert PLACE_ALIASES[form] == canonical


# --------------------------------------------------------------------------- #
# The last two classification errors
# --------------------------------------------------------------------------- #
def test_a_bare_interrogative_does_not_count_as_a_price_word():
    """"क्या" opens sell and trend questions as often as price ones.

    Crediting price_query for it produced an exact score tie on
    "गेहूं का भाव घटा है क्या", which the default intent then won — reading a
    question about a price *change* as a question about the price.
    """
    from app.nlp.intents import score_intents

    scores = score_intents("गेहूं का भाव घटा है क्या")
    assert scores["trend_analysis"] > scores["price_query"]
    assert pipeline.run("गेहूं का भाव घटा है क्या").intent == "trend_analysis"


@pytest.mark.parametrize(
    "query",
    [
        "आलू के भाव बताईं",
        "गेहूँ के दाम बताईं",
        "अभहीं आलू बेचीं कि रुकीं",
    ],
)
def test_the_bhojpuri_imperative_is_detected_in_both_spellings(query):
    """The polite imperative takes either the matra (बेचीं) or the vowel (बताईं).

    Matching only the matra form silently answered a Bhojpuri farmer in Hindi.
    """
    assert detect_language(query) == "bho"


@pytest.mark.parametrize("query", ["मुझे नहीं पता", "कहीं और भाव देखिए", "यहीं पर बेचूं"])
def test_common_hindi_words_are_not_mistaken_for_bhojpuri(query):
    """नहीं / कहीं / यहीं end in the same letters as the Bhojpuri imperative."""
    assert detect_language(query) != "bho"
