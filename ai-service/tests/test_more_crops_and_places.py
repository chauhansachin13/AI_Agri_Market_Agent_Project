"""What the December 2026 accuracy pass added, pinned so it stays added.

Each test is a class of question rather than one sentence: more commodities,
crop words that look like place names, mandi towns in the farmer's own
script, town names that are also ordinary words, place names shared by two
states, romanised Hindi, and the phrasings of a trend, sell or buyer
question the vocabulary used to miss.
"""

from __future__ import annotations

import pytest

from app.i18n.detect import detect_language
from app.nlp.entities import extract_crop
from app.nlp.intents import classify_intent
from app.nlp.location import from_text
from app.nlp.pipeline import run as parse
from app.rag.knowledge.msp import has_no_msp
from app.schemas import QueryRequest


@pytest.mark.parametrize(
    "query,crop",
    [
        ("कुलथी का भाव", "Kulthi(Horse Gram)"),
        ("makhana rate darbhanga", "Makhana"),
        ("சப்போட்டா விலை", "Chikoos(Sapota)"),
        ("cashew rate", "Cashewnuts"),
        ("मोगरा भाव", "Jasmine"),
        ("அக்ரூட் விலை", "Walnut"),
        ("सांगलीत बेदाण्याला काय भाव आहे", "Raisins"),
        ("धनिया दाना का भाव", "Corriander seed"),
        ("धनिया का भाव", "Coriander(Leaves)"),        # the leaves, as before
        ("मेथी दाना का रेट", "Methi Seeds"),
        ("मेथी का रेट", "Methi(Leaves)"),
        ("Byadagi chilli price", "Dry Chillies"),
        ("गेंदा फूल का भाव", "Marigold(loose)"),
        ("सौंफ का भाव ऊंझा", "Soanf"),
    ],
)
def test_more_commodities_are_understood(query, crop):
    assert extract_crop(query)[0] == crop


@pytest.mark.parametrize(
    "query,crop",
    [
        ("kathal ka bhav", "Jack Fruit"),          # not Kaithal
        ("karela ka rate", "Bitter gourd"),        # not Kerala
        ("cheeku rate", "Chikoos(Sapota)"),        # not Cheeka
        ("chameli ka bhav", "Jasmine"),            # not Chamoli
        ("parwal ka bhav", "Pointed gourd (Parval)"),  # not Palwal
        ("बासमती का भाव", "Paddy(Dhan)(Basmati)"),   # not an inflected बांसी
        ("banana kis mausam me milta hai", "Banana"),
    ],
)
def test_a_crop_word_is_not_taken_by_a_place_it_resembles(query, crop):
    assert extract_crop(query)[0] == crop
    assert from_text(query) is None


def test_a_place_written_out_still_wins_over_a_crop_it_resembles():
    assert from_text("palwal mandi rate").district == "Palwal"
    assert from_text("Kaithal paddy rate").district == "Kaithal"
    assert from_text("நெல்லையில் நெல் விலை").district == "Tirunelveli"


@pytest.mark.parametrize(
    "query,district",
    [
        ("basmati ka rate तरावड़ी", "Karnal"),
        ("coconut rate Tiptur", "Tumakuru"),
        ("गोहाना मंडी गेहूं", "Sonipat"),
        ("Sinnar onion rate", "Nashik"),
        ("हिलसा मंडी में धान", "Nalanda"),
        ("बीना मंडी गेहूं भाव", "Sagar"),
    ],
)
def test_mandi_towns_resolve_to_their_district(query, district):
    assert from_text(query).district == district


@pytest.mark.parametrize("query", ["हिलसा मछली", "मेरी बहन बीना", "लश्कर की खबर"])
def test_town_names_that_are_ordinary_words_need_a_market_around_them(query):
    assert from_text(query) is None


def test_a_name_shared_by_two_states_follows_the_language_of_the_question():
    assert from_text("औरंगाबादला कांदा भाव", "mr").district == "Chhatrapati Sambhajinagar"
    assert from_text("औरंगाबाद में गेहूं का भाव", "hi").state == "Bihar"
    assert parse("औरंगाबादला कांदा भाव काय आहे").location.state == "Maharashtra"


@pytest.mark.parametrize(
    "query,language",
    [
        ("jalandhar aloo mandi rate", "hi"),
        ("mehsana mandi isabgol rate", "hi"),
        ("aloo price", "en"),                  # a crop name alone is not enough
        ("tomato mandi price", "en"),
        ("मकई के भाव बढ़ी कि ना", "bho"),
        ("धान एखन नहि बेचब", "mai"),
    ],
)
def test_romanised_hindi_and_dialect_markers(query, language):
    assert detect_language(query) == language


def test_crops_with_an_msp_not_in_the_table_are_never_told_there_is_none():
    assert not has_no_msp("Niger Seed (Ramtil)")
    assert not has_no_msp("Safflower")
    assert has_no_msp("Makhana")


@pytest.mark.parametrize(
    "query,intent",
    [
        ("how are tomato prices moving this month", "trend_analysis"),
        ("gehu ka bhav kab sudhrega", "trend_analysis"),
        ("बारिश का प्याज के भाव पर क्या असर होगा", "trend_analysis"),
        ("காய்கறி விலை அடுத்த வாரம் கூடுமா", "trend_analysis"),
        ("मेरे पास 20 क्विंटल चना है क्या करूं", "sell_advice"),
        ("பருத்தியை விற்பதா வைத்திருப்பதா", "sell_advice"),
        ("সয়াবিন ধরে রাখব নাকি বেচব", "sell_advice"),
        ("धान कहां बेचीं", "buyer_search"),
        ("কলা কেনার লোক কোথায় পাব", "buyer_search"),
        ("கரும்பு யாருக்கு விற்பது", "buyer_search"),
    ],
)
def test_phrase_families_settle_the_question_type(query, intent):
    assert classify_intent(query)[0] == intent


def test_a_named_district_leads_the_answer_even_when_a_neighbour_pays_more():
    from app.agents.orchestrator import ReActOrchestrator

    response = ReActOrchestrator().run(QueryRequest(
        query="पुण्यात?",
        context={"crop": "Onion", "state": "Maharashtra", "district": "Nashik",
                 "intent": "price_query"},
    ))
    pune = {r.market for r in response.live_mandi_prices if r.district == "Pune"}
    assert pune, "Pune's own mandis must be in the evidence"
    first_sentence = response.answer_parts[0].text if response.answer_parts else ""
    assert any(market in first_sentence for market in pune)
