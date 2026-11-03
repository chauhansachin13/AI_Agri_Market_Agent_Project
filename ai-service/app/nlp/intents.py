"""Stage 2: hybrid rule-based intent classification (§4.1.2).

A deterministic scorer was chosen over a neural classifier so that the
system's behaviour stays predictable and auditable — the report's stated
rationale, given that the output is advice farmers act on.  Each intent owns a
weighted trigger vocabulary across the seven languages; the highest aggregate
score wins, with `price_query` as the fallback.

Three rules sit on top of the plain sum, each fixing a class of real error:

* **A longer phrase consumes the shorter triggers inside it.** "Where can I
  sell" is a buyer question; summing it with the sell trigger "sell" inside it
  made it a coin toss.
* **Negated sell words do not count.** "मुझे टमाटर नहीं बेचना, बस भाव बताओ" is a
  price question.
* **A decisive phrase settles the question.** A first-person decision ("should
  I wait", बेचूं, थांबू) is a sell question however many trend words surround
  it, and a direct request for a buyer ("who will buy", कहाँ बेचूँ) is a buyer
  question.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from ..i18n.registry import LANGUAGES
from ..schemas import Intent
from .lexicon import DEFAULT_INTENT, INTENT_TRIGGERS, NEGATORS, POST_NEGATORS
from .textnorm import normalise

# Ties go to the more specific question; price is the fallback, not a winner.
_TIE_ORDER = ("sell_advice", "buyer_search", "trend_analysis", "price_query")
DECISIVE = 4


@dataclass(frozen=True)
class _Trigger:
    key: str
    intent: str
    weight: int
    whole_word: bool


def _regional_triggers() -> dict[str, dict[str, int]]:
    """Trigger words contributed by the regional language registry.

    The vocabulary in `lexicon` is weighted by hand and stays authoritative.
    Each registry language contributes its triggers at a uniform weight, which
    only matters for a phrase the curated vocabulary does not already cover.
    """
    # A word for "price" appears in almost every query, including ones that are
    # really asking whether to sell, so the more specific intents weigh more.
    weights = {"price_query": 2, "buyer_search": 3, "sell_advice": 3, "trend_analysis": 3}

    merged: dict[str, dict[str, int]] = {intent: {} for intent in INTENT_TRIGGERS}
    for spec in LANGUAGES.values():
        for intent, phrases in spec.intent_triggers.items():
            if intent not in merged:
                continue
            for phrase in phrases:
                merged[intent].setdefault(phrase.lower(), weights.get(intent, 2))
    return merged


@lru_cache(maxsize=1)
def _triggers() -> tuple[_Trigger, ...]:
    combined: dict[tuple[str, str], tuple[int, str]] = {}
    for intent, phrases in _regional_triggers().items():
        for phrase, weight in phrases.items():
            combined[(normalise(phrase), intent)] = (weight, phrase)
    for intent, phrases in INTENT_TRIGGERS.items():
        for phrase, weight in phrases.items():
            combined[(normalise(phrase), intent)] = (weight, phrase)
    triggers = []
    for (key, intent), (weight, phrase) in combined.items():
        if not key:
            continue
        # Short words must stand alone: "msp" inside a longer word, or बढ़ि
        # (Maithili "rising") at the start of बढ़िया ("fine"). Latin phrases are
        # judged as written, because folding shortens "badh" to "bad" and
        # "badha" must still count; Indic ones by their folded key.
        length = len(phrase) if phrase.isascii() else len(key)
        triggers.append(_Trigger(key, intent, weight, whole_word=length <= 3))
    # Longest first, so a phrase claims its span before the words inside it.
    return tuple(sorted(triggers, key=lambda t: -len(t.key)))


def _matches(text: str) -> list[tuple[int, int, _Trigger]]:
    norm = normalise(text)
    padded = f" {norm} "
    taken: list[tuple[int, int]] = []
    found: list[tuple[int, int, _Trigger]] = []
    for trigger in _triggers():
        start = padded.find(" " + trigger.key)
        while start != -1:
            begin, end = start + 1, start + 1 + len(trigger.key)
            whole = padded[end] == " "
            if (whole or not trigger.whole_word) and all(
                end <= s or begin >= e for s, e in taken
            ):
                taken.append((begin, end))
                found.append((begin, end, trigger))
            start = padded.find(" " + trigger.key, start + 1)
    return found


def _negated(tokens: list[str], index: int) -> bool:
    if any(token in _NEGATORS for token in tokens[max(0, index - 2):index]):
        return True
    following = tokens[index + 1:index + 2]
    return bool(following) and following[0] in _POST_NEGATORS and index + 2 == len(tokens)


_NEGATORS = frozenset(normalise(word) for word in NEGATORS)
_POST_NEGATORS = frozenset(normalise(word) for word in POST_NEGATORS)


def _scored(text: str) -> tuple[dict[str, float], dict[str, int]]:
    norm = normalise(text)
    tokens = norm.split(" ")
    starts: list[int] = []
    position = 0
    for token in tokens:
        starts.append(position)
        position += len(token) + 1

    scores: dict[str, float] = {intent: 0.0 for intent in INTENT_TRIGGERS}
    strongest: dict[str, int] = {intent: 0 for intent in INTENT_TRIGGERS}
    for begin, _end, trigger in _matches(text):
        if trigger.intent == "sell_advice":
            # `begin` is an offset into " " + norm + " ".
            index = max(i for i, s in enumerate(starts) if s <= begin - 1)
            if _negated(tokens, index):
                continue
        # Multi-word phrases are far more discriminative than single tokens.
        multiplier = 1.5 if " " in trigger.key else 1.0
        scores[trigger.intent] += trigger.weight * multiplier
        strongest[trigger.intent] = max(strongest[trigger.intent], trigger.weight)
    return scores, strongest


def score_intents(text: str) -> dict[str, float]:
    """Aggregate trigger weights per intent class, across all languages."""
    return _scored(text)[0]


def classify_intent(text: str) -> tuple[Intent, float]:
    """Return the winning intent and a normalised confidence in [0, 1]."""
    scores, strongest = _scored(text)
    total = sum(scores.values())

    if total == 0:
        return DEFAULT_INTENT, 0.25  # type: ignore[return-value]

    if strongest["buyer_search"] >= DECISIVE:
        best = "buyer_search"
    elif strongest["sell_advice"] >= DECISIVE:
        best = "sell_advice"
    else:
        best = max(_TIE_ORDER, key=lambda k: (scores[k], -_TIE_ORDER.index(k)))
    best_score = scores[best]

    # Confidence blends dominance (how far ahead the winner is) with absolute
    # evidence, so a single weak keyword never yields a high-confidence label.
    dominance = best_score / total
    evidence = min(best_score / 6.0, 1.0)
    confidence = round(0.6 * dominance + 0.4 * evidence, 3)

    return best, min(confidence, 1.0)  # type: ignore[return-value]


def is_ambiguous(text: str, margin: float = 0.15) -> bool:
    """True when the top two intents are within ``margin`` of each other.

    Section 6.2 records that sell_advice and trend_analysis are linguistically
    close in colloquial Hindi; callers use this to widen the data they gather.
    """
    scores = score_intents(text)
    total = sum(scores.values())
    if total == 0:
        return True

    ranked = sorted(scores.values(), reverse=True)
    if len(ranked) < 2:
        return False
    return (ranked[0] - ranked[1]) / total < margin
