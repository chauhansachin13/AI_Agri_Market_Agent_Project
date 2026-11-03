"""All-India coverage: the gazetteer, the commodity table, spelling-tolerant
matching, retrieval anchoring and the tuned forecaster.

Most tests here pin an error the blind challenge set (eval/challenge.py)
exposed, or a trap the new matching had to be built around — a crop word
inside a place name, a district that is also a verb.
"""

from __future__ import annotations

import pytest

from app.nlp import pipeline
from app.nlp.entities import extract_crop
from app.nlp.intents import classify_intent
from app.nlp.location import from_pincode, from_text, haversine_km
from app.nlp.textnorm import edit_distance, normalise


# --------------------------------------------------------------------------- #
# Gazetteer integrity
# --------------------------------------------------------------------------- #
def test_every_state_and_union_territory_with_mandis_is_covered():
    from app.nlp.lexicon import STATE_DISTRICTS

    for state in ("Maharashtra", "West Bengal", "Tamil Nadu", "Gujarat", "Karnataka",
                  "Andhra Pradesh", "Telangana", "Odisha", "Kerala", "Assam", "Delhi"):
        assert STATE_DISTRICTS.get(state), f"{state} has no districts"
    assert sum(len(d) for d in STATE_DISTRICTS.values()) >= 500


def test_district_coordinates_are_plausible():
    """A swapped digit would strand a district hundreds of km from any other."""
    from app.nlp.lexicon import DISTRICT_CENTROIDS

    points = list(DISTRICT_CENTROIDS.items())
    for key, (lat, lon) in points:
        assert 6.0 <= lat <= 37.5 and 68.0 <= lon <= 97.5, key
        nearest = min(
            haversine_km((lat, lon), other) for other_key, other in points if other_key != key
        )
        assert nearest < 250, f"{key} is {nearest:.0f} km from its nearest district"


def test_pincode_prefixes_resolve_to_known_districts():
    from app.nlp.lexicon import PINCODE_PREFIXES, STATE_DISTRICTS

    for prefix, (state, district) in PINCODE_PREFIXES.items():
        assert district in STATE_DISTRICTS[state], prefix
    assert len(PINCODE_PREFIXES) >= 300


@pytest.mark.parametrize(
    "pincode,state,district",
    [
        ("800001", "Bihar", "Patna"),
        ("422001", "Maharashtra", "Nashik"),
        ("641001", "Tamil Nadu", "Coimbatore"),
        ("700001", "West Bengal", "Kolkata"),
        ("110001", "Delhi", "Delhi"),
        ("560001", "Karnataka", "Bengaluru Urban"),
        ("834001", "Jharkhand", "Ranchi"),
        ("248001", "Uttarakhand", "Dehradun"),
    ],
)
def test_pincodes_across_india(pincode, state, district):
    context = from_pincode(pincode)
    assert (context.state, context.district) == (state, district)


def test_an_unlisted_prefix_still_yields_its_state():
    context = from_pincode("476999")  # 47x is Madhya Pradesh
    assert context.state == "Madhya Pradesh"


# --------------------------------------------------------------------------- #
# Places: inflection, old names, market towns, ambiguous names
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "query,district",
    [
        ("नाशिकमध्ये कांद्याचा भाव", "Nashik"),
        ("पुण्यात टोमॅटोचा भाव", "Pune"),
        ("চালের দাম কলকাতায়", "Kolkata"),
        ("சேலத்தில் மரவள்ளிக்கிழங்கு விலை", "Salem"),
        ("price of wheat in Allahabad", "Prayagraj"),
        ("onion rate Gurgaon", "Gurugram"),
        ("Bhai onion ka rate batao Lasalgaon ka", "Nashik"),
        ("jeera ka bhav unjha", "Mehsana"),
        ("छपरा में धान के भाव का बा", "Saran"),
        ("Muzzafarpur me aloo", "Muzaffarpur"),
    ],
)
def test_places_resolve_however_they_are_written(query, district):
    assert from_text(query).district == district


@pytest.mark.parametrize(
    "query",
    [
        "टमाटर सस्ता क्यों हो गया",     # गया: "has become", not Gaya
        "भाव दो गुना हो गया",           # गुना: "times", not Guna
        "mandi mein aaj kya bhav hai",  # mandi: "market", not Mandi district
        "tamatar sasta ho gaya",
    ],
)
def test_a_district_that_is_also_a_word_needs_a_place_context(query):
    assert from_text(query) is None


@pytest.mark.parametrize(
    "query,district",
    [
        ("सरसों का रेट गया में", "Gaya"),
        ("गया मंडी में आलू", "Gaya"),
        ("wheat price in Kota", "Kota"),
        ("Mandi district me seb ka bhav", "Mandi"),
    ],
)
def test_ambiguous_districts_resolve_with_context(query, district):
    assert from_text(query).district == district


def test_a_shared_district_name_follows_the_named_state():
    assert from_text("Hamirpur Himachal me seb").state == "Himachal Pradesh"
    assert from_text("Hamirpur me gehu").state == "Uttar Pradesh"


def test_state_abbreviations_are_case_sensitive():
    assert from_text("gehun ka bhav UP mein").state == "Uttar Pradesh"
    assert from_text("is the price going up") is None


# --------------------------------------------------------------------------- #
# Crops: the commodity table and its traps
# --------------------------------------------------------------------------- #
def test_every_crop_has_a_name_in_every_language_and_a_price():
    from app.data.sample_dataset import CROP_BASELINES
    from app.nlp.crops import CROPS, LANGUAGE_CODES

    assert len(CROPS) >= 50
    for crop in CROPS:
        for code in LANGUAGE_CODES:
            assert crop.labels.get(code), f"{crop.commodity} has no {code} name"
        assert crop.commodity in CROP_BASELINES


@pytest.mark.parametrize(
    "query,crop",
    [
        ("धान का भाव", "Paddy(Dhan)(Common)"),       # paddy, not milled rice
        ("चावल का भाव", "Rice"),
        ("लाल मिर्च का भाव", "Dry Chillies"),
        ("हरी मिर्च का भाव", "Green Chilli"),
        ("पत्ता गोभी का भाव", "Cabbage"),
        ("फूलगोभी का भाव", "Cauliflower"),
        ("मूंगफली का भाव", "Groundnut"),             # contains मूंग (moong)
        ("तुरीचा भाव वाढेल का?", "Arhar (Tur/Red Gram)(Whole)"),
        ("मक्याचा भाव जळगाव", "Maize"),
        ("गेंहू का भाव", "Wheat"),
        ("गेहूँ का भाव", "Wheat"),
        ("tomatoe rate kolar", "Tomato"),
        ("wheet price Karnal", "Wheat"),
        ("oinon price today", "Onion"),
    ],
)
def test_crops_resolve_however_they_are_written(query, crop):
    assert extract_crop(query)[0] == crop


@pytest.mark.parametrize(
    "query,crop,district",
    [
        ("शिमला मिर्च का भाव", "Capsicum", None),           # not Shimla
        ("மைசூர் பருப்பு விலை", "Lentil (Masur)(Whole)", None),  # not Mysuru
        ("পাটনায় আলুর দাম", "Potato", "Patna"),             # পাট (jute) begins পাটনা
        ("நெல்லையில் நெல் விலை", "Paddy(Dhan)(Common)", "Tirunelveli"),
    ],
)
def test_crop_and_place_names_that_contain_each_other(query, crop, district):
    result = pipeline.run(query)
    assert result.crop == crop
    assert result.location.district == district


@pytest.mark.parametrize(
    "query",
    [
        "तुरंत बेच दूं?",            # तुरंत starts with तुर (tur)
        "उस मंडी में क्या चल रहा है",  # उस folds onto Marathi ऊस (sugarcane)
        "hold till next week",       # till folds onto til (sesame)
        "good price kahan milega",   # good would fold onto gud (jaggery)
    ],
)
def test_ordinary_words_are_not_read_as_crops(query):
    assert extract_crop(query)[0] is None


# --------------------------------------------------------------------------- #
# Spelling folding
# --------------------------------------------------------------------------- #
def test_folding_merges_spelling_variants():
    assert len({normalise(w) for w in ("गेहूं", "गेहूँ", "गेंहू", "गेहू")}) == 1
    assert normalise("Muzzafarpur") == normalise("Mujaffarpur") == normalise("Muzaffarpur")
    assert normalise("pyaaz") == normalise("pyaz")
    assert normalise("नाशिक") == normalise("नासिक")


def test_folding_keeps_indic_vowel_signs():
    # A regex \w treats vowel signs as punctuation; सरसों must not become सरस.
    assert normalise("सरसों का रेट") == "सरसो का रेट"


def test_edit_distance_counts_a_transposition_once():
    assert edit_distance("oinon", "onion") == 1
    assert edit_distance("wheet", "wheat") == 1


# --------------------------------------------------------------------------- #
# Intent rules
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "query,intent",
    [
        ("मुझे टमाटर नहीं बेचना, बस भाव बताओ", "price_query"),   # negated sell word
        ("Is the onion price rising, should I wait?", "sell_advice"),
        ("गेहूं का भाव कब तक सुधरेगा, रुकूँ?", "sell_advice"),
        ("where can I sell my apples", "buyer_search"),           # not a sell question
        ("मेरे पास धान है कहाँ बेचूँ", "buyer_search"),
        ("केला बेचना है, कौन व्यापारी लेगा", "buyer_search"),
        ("how much are tomatoes selling for", "price_query"),
        ("कपास का भाव कब बढ़ेगा", "trend_analysis"),
        ("টমেটোর দাম কমেছে কেন", "trend_analysis"),
        ("बढ़िया भाव कहाँ मिलेगा", "price_query"),               # बढ़िया is not "rising"
    ],
)
def test_intent_rules(query, intent):
    assert classify_intent(query)[0] == intent


# --------------------------------------------------------------------------- #
# Retrieval is anchored to the asked crop and place
# --------------------------------------------------------------------------- #
def test_retrieval_returns_only_the_asked_crop_and_its_seasonal_note(store):
    from app.tools.vector_tool import retrieve_context

    result = retrieve_context(
        "नासिक में प्याज का भाव बढ़ेगा क्या", crop="Onion", location="Nashik, Maharashtra",
        intent="trend_analysis",
    )
    hits = result.data["hits"]
    crops = {h["metadata"].get("commodity") for h in hits} - {None}
    assert crops == {"Onion"}
    assert any(h["metadata"].get("type") == "seasonal_summary" for h in hits)
    districts = {h["metadata"]["district"] for h in hits if h["metadata"].get("type") == "price_record"}
    assert districts == {"Nashik"}


# --------------------------------------------------------------------------- #
# Forecasting
# --------------------------------------------------------------------------- #
def _reference_series(crop: str, state: str, district: str, origin):
    from datetime import timedelta

    from app.data.sample_dataset import synthesize_price_series
    from app.tools.forecast_tool import series_start_day
    from app.tools.prediction_tool import _daily_modal_series

    records = synthesize_price_series(
        commodity=crop, state=state, district=district, days=127,
        reference_date=origin + timedelta(days=7),
    )
    return _daily_modal_series(records), series_start_day(records)


def test_the_default_forecaster_is_the_tuned_ridge():
    from app.forecast.models import TunedRidgeForecaster, select_forecaster

    assert isinstance(select_forecaster(prefer_neural=False), TunedRidgeForecaster)


def test_tuned_ridge_picks_a_candidate_penalty_and_calibrates_its_interval():
    from datetime import date

    from app.forecast.models import TunedRidgeForecaster

    series, day = _reference_series("Onion", "Bihar", "Patna", date(2026, 3, 1))
    model = TunedRidgeForecaster()
    assert model.choose_penalty(series[:-7], day) in model.PENALTIES
    forecast = model.fit_predict(series[:-7], 7, day)
    widths = [p.upper - p.lower for p in forecast.points]
    assert widths == sorted(widths) and widths[0] > 0
    assert any("calibrated" in note for note in forecast.notes)


def test_tuned_ridge_beats_naive_across_origins():
    """A small rolling-origin check; eval/run_eval.py --forecast runs the full one.

    The origins span all twelve months on purpose. At the seasonal turning
    points any trend-following model overshoots and the naive rule wins, so a
    handful of origins that happen to sit on peaks and troughs says nothing
    about the model.
    """
    from app.forecast.models import SeasonalNaiveForecaster, TunedRidgeForecaster
    from eval.run_eval import FORECAST_ORIGINS

    wins = attempts = 0
    for crop in ("Tomato", "Mustard"):
        for state, district in (("Bihar", "Patna"),):
            for origin in FORECAST_ORIGINS:
                series, day = _reference_series(crop, state, district, origin)
                train, test = series[:-7], series[-7:]

                def mape(points):
                    return sum(abs(p.value - a) / a for p, a in zip(points, test))

                attempts += 1
                wins += mape(TunedRidgeForecaster().fit_predict(train, 7, day).points) < mape(
                    SeasonalNaiveForecaster().fit_predict(train, 7).points
                )
    assert wins / attempts >= 0.75, f"beat naive on only {wins}/{attempts} forecasts"


# --------------------------------------------------------------------------- #
# The blind challenge set, as a floor
# --------------------------------------------------------------------------- #
def test_challenge_set_accuracy_floor():
    """A floor against regression, set below the measured figure (see ACCURACY.md)."""
    from app.i18n.detect import detect_language
    from eval.challenge import CHALLENGE_CASES

    correct = 0
    for case in CHALLENGE_CASES:
        result = pipeline.run(case.query)
        got_place = result.location.district or result.location.state
        want_place = case.district or case.state
        correct += (
            result.intent == case.intent
            and (result.crop or None) == case.crop
            and detect_language(case.query) == case.language
            and (want_place is None or got_place == want_place)
        )
    assert correct / len(CHALLENGE_CASES) >= 0.95
