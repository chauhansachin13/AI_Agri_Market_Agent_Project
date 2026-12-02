"""Deciding how a question should be answered, before any price is fetched.

Every question used to get the same treatment: fetch prices, compute a trend,
print the price template. A question about storage got a price; a question
with no crop got the price of whichever crop came back first. The plan makes
the choice explicit, and there are five ways it can go:

* ``market``    — the Section 4.7 answer, built from live prices;
* ``knowledge`` — a card from the knowledge base answers the question, with
  market data added only where it bears on it;
* ``overview``  — a price question about a place but no crop: the best rate
  for each crop traded there;
* ``clarify``   — a market question that cannot be answered without a crop;
* ``help``      — not a question this service can answer; it says what it can.

The last two are what keep the system honest: it asks, or declines, instead
of answering a question nobody put to it.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..nlp import intents
from ..nlp.textnorm import mask, normalise
from ..nlp.topics import Topic
from ..rag import knowledge
from ..rag.lexical import tokenize
from ..schemas import NLPResult

# A guide may answer a question no topic phrase matched only if it holds at
# least this share of the question's informative words, and at least this
# many of them: one shared word is a coincidence, not an answer.
LEAD_COVERAGE = 0.5
LEAD_MATCHED = 2

# A market question with no crop is asked for one — unless it carries this many
# words found nowhere in the market vocabulary, the crop table or the knowledge
# base (which is written in all seven languages). Then it is a question about
# something else, and "which crop?" would be a non-answer.
UNEXPLAINED_LIMIT = 2

# A topic word a plain price question can carry without being about it:
# "wheat price per kg in Patna" wants the price, and "season ka pehla aam kya
# bhav hai" the price of the season's first mangoes. Below this score the
# price question wins; "how many kg in a quintal" scores far above it.
STRONG_TOPIC = 4
_PRICE_ASIDES = frozenset({"units", "season"})

# Topics whose answer is better with today's price beside it.
_WITH_PRICES = frozenset({"msp", "season", "transport"})
# Topics a sell-or-wait question still wants advice on.
_WITH_ADVICE = frozenset({"msp", "season"})


@dataclass(frozen=True)
class AnswerPlan:
    mode: str = "market"
    lead: str | None = None     # id of the card that answers the question
    no_msp: bool = False        # the answer is that this crop has no support price
    depth: str = "full"         # market data to gather: "none" | "prices" | "full"
    advise: bool = True         # whether a sell-or-wait call belongs in the answer
    need: str = "crop"          # what a "clarify" answer asks for: "crop" | "place"


# "Why" and "when" ask for an explanation or a time of year, never for the
# rate itself: "why are tomato prices so volatile", "हल्दी का भाव कब कम रहता है".
_WHY_OR_WHEN = frozenset(normalise(word) for word in (
    "why", "when", "kyu", "kyun", "kyon", "kab", "क्यों", "क्यूं", "कब", "कहिया", "कधी",
    "केव्हा", "কেন", "কখন", "ஏன்", "எப்போது",
))


# "Which mandi" asks for the mandis and their rates even when the question
# also mentions the support price or the cost of getting there: "MSP se upar
# kis mandi me gehu bik raha hai" wants the mandis paying above MSP, and
# "transport kharcha nikal ke kaunsi mandi me pyaz bechna sahi rahega" the
# mandis ranked by what is left after transport, not the transport card.
_WHICH_MANDI = tuple(normalise(phrase) for phrase in (
    "kis mandi", "kaun si mandi", "konsi mandi", "kaunsi mandi", "which mandi",
    "which mandis", "किस मंडी", "कौन सी मंडी", "कौनसी मंडी", "कोणत्या मंडई",
    "কোন মান্ডি", "কোন বাজারে", "எந்த மண்டி", "எந்த சந்தை",
))


def settle_topic(query: str, nlp: NLPResult, topic: Topic) -> Topic:
    """The detected topic, unless it is an aside in a plain price question."""
    padded = f" {normalise(query)} "
    if (
        topic
        and topic.name in ("msp", "transport")
        and nlp.crop is not None
        and any(f" {phrase} " in padded for phrase in _WHICH_MANDI)
    ):
        return Topic(None)
    if (
        topic
        and topic.name in _PRICE_ASIDES
        and not _WHY_OR_WHEN & set(normalise(query).split())
        and topic.score < STRONG_TOPIC
        and nlp.crop is not None
        and nlp.intent == "price_query"
        and sum(intents.score_intents(query).values()) > 0
    ):
        return Topic(None)
    return topic


def unexplained_words(query: str) -> int:
    """How many content words of a question this service has no vocabulary for.

    "aaj ka bhav kya hai" has none: every word is a function word or a price
    trigger. "kisan credit card interest rate" has three, and is not a
    question about a crop's price however much "rate" looks like one.
    """
    from ..nlp.entities import crop_matches
    from ..nlp.location import place_spans
    from ..rag.faiss_store import get_store

    norm = normalise(query)
    spans = intents.trigger_spans(query)
    spans += [(match.start, match.end) for match in crop_matches(query)]
    spans += place_spans(norm, raw=query)
    store = get_store()
    return sum(1 for word in set(tokenize(mask(norm, spans))) if not store.knows(word))


def _lead_card(nlp: NLPResult, topic: Topic, hits: list[dict], asked_market: bool):
    """(card id, no_msp) for the card that answers the question, if one does."""
    crop = nlp.crop
    if topic.name == "msp":
        card = knowledge.msp_card(crop)
        if card is not None:
            return card.id, False
        return "guide:msp-explained", knowledge.has_no_msp(crop)

    if topic.name == "season":
        card = knowledge.season_card(crop)
        return (card.id, False) if card is not None else (None, False)

    cards = [hit for hit in hits if hit["metadata"].get("id")]
    if topic.name:
        # Retrieval ranks the cards on the topic, the one written for this
        # crop first; the first of them is the answer.
        for hit in cards:
            if hit["metadata"].get("topic") == topic.name:
                return hit["metadata"]["id"], False
        guides = knowledge.guides_for(topic.name, crop)
        return (guides[0].id, False) if guides else (None, False)

    # No topic phrase matched. A guide may still answer, on the strength of
    # the words it shares with the question — but a question that names a crop
    # and uses a market word is a market question, and gets its price; and so
    # is "Kolkata market rates", which names a place instead.
    located_price = (
        crop is None and asked_market and nlp.intent == "price_query"
        and bool(nlp.location.state or nlp.location.district)
    )
    if (crop is None or not asked_market) and not located_price:
        for hit in cards:
            if (
                hit["metadata"].get("type") == "market_note"
                and hit["coverage"] >= LEAD_COVERAGE
                and hit["matched"] >= LEAD_MATCHED
            ):
                return hit["metadata"]["id"], False
    return None, False


def plan_answer(query: str, nlp: NLPResult, topic: Topic, hits: list[dict]) -> AnswerPlan:
    """Choose the answer mode from what the question named and what was retrieved."""
    crop = nlp.crop
    located = bool(nlp.location.state or nlp.location.district)
    named_place = nlp.location.resolved_by in ("text", "context")
    asked_market = sum(intents.score_intents(query).values()) > 0

    lead, no_msp = _lead_card(nlp, topic, hits, asked_market)
    if lead is not None and topic.name == "weather":
        # The forecast is fetched only for a place it can be fetched for.
        return AnswerPlan("knowledge", lead, depth="weather" if located else "none",
                          advise=False)
    if lead is not None:
        wants_advice = (
            crop is not None and nlp.intent == "sell_advice" and topic.name in _WITH_ADVICE
        )
        if wants_advice:
            depth = "full"
        elif crop is not None and topic.name in _WITH_PRICES and not no_msp:
            depth = "prices"
        else:
            depth = "none"
        return AnswerPlan("knowledge", lead, no_msp, depth, advise=wants_advice)

    if crop is not None:
        return AnswerPlan("market")
    if nlp.intent == "buyer_search":
        # A buyer question needs no crop — the mandis near a place buy many —
        # but it does need the place, and with no crop there is no price to
        # quote beside them.
        if located:
            return AnswerPlan("market", depth="none", advise=False)
        return AnswerPlan("clarify", depth="none", advise=False, need="place")
    # A place alone ("Pune?") asks for its rates; a place inside a question
    # about something else ("the capital of Bihar") does not.
    if nlp.intent == "price_query" and located and (
        asked_market or (named_place and unexplained_words(query) == 0)
    ):
        return AnswerPlan("overview", depth="prices", advise=False)
    if asked_market and unexplained_words(query) < UNEXPLAINED_LIMIT:
        return AnswerPlan("clarify", depth="none", advise=False)
    return AnswerPlan("help", depth="none", advise=False)
