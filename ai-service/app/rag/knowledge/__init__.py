"""The knowledge base behind the RAG layer.

Three kinds of card, each a fact a farmer can be told and shown the source of:

* ``msp:<commodity>``    — the announced support price (`msp`);
* ``season:<commodity>`` — when the crop arrives and how its price moves (`seasons`);
* ``guide:<slug>``       — how the market works and how to store or sell (`guides`).

A card is data plus a renderer, not a paragraph. `render` writes it in any of
the seven languages from the same fields, so the retriever can index every
language's wording — which is what lets a Tamil question find a card without
a multilingual embedding model — and the answer can quote the card in the
farmer's language without translating anything at run time.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from functools import lru_cache

from ...nlp.crops import BY_COMMODITY, label as crop_label
from ...nlp.lexicon import localise_place
from . import phrases
from .guides import GUIDE_BY_SLUG, GUIDES, Guide
from .msp import BASED_ON, MSP_BY_COMMODITY, MSP_TABLE, Msp, has_no_msp, lookup as msp_lookup
from .seasons import SEASON_BY_COMMODITY, SEASONS, Season, in_window

SEASON_SOURCE = "Typical seasonal pattern, from the crop calendar and mandi arrival seasons"


@dataclass(frozen=True)
class Card:
    id: str
    kind: str                     # "msp" | "season" | "guide"
    topic: str
    source: str
    commodity: str | None = None  # the one crop it is about, if any
    crops: tuple[str, ...] = ()   # every crop it applies to
    groups: tuple[str, ...] = ()  # crop groups it applies to
    url: str | None = None
    authority: str = "reference"  # "official" | "reference" | "estimate"
    keywords: str = ""

    def covers(self, commodity: str | None) -> bool:
        """True for a general card, or one that applies to this crop."""
        if not self.crops and not self.groups:
            return True
        if commodity is None:
            return False
        crop = BY_COMMODITY.get(commodity)
        return commodity in self.crops or (crop is not None and crop.group in self.groups)

    @property
    def general(self) -> bool:
        return not self.crops and not self.groups


def _today(today: date | None) -> date:
    return today or date.today()


def _money(value: float) -> str:
    return f"{value:.0f}"


# --------------------------------------------------------------------------- #
# Seasonal cards
# --------------------------------------------------------------------------- #
ALL_SEASON_PARTS = ("year_round", "season", "peak", "high", "now", "states", "drivers")


def season_sentences(
    commodity: str | None,
    language: str,
    today: date | None = None,
    parts: tuple[str, ...] = ALL_SEASON_PARTS,
) -> list[str]:
    """The seasonal pattern of one crop, as sentences in the given language.

    ``parts`` picks which facts are stated; "now" adds whether the current
    month falls in the crop's usual low- or high-price season.
    """
    row = SEASON_BY_COMMODITY.get(commodity or "")
    if row is None:
        return []
    templates = phrases.SEASON.get(language) or phrases.SEASON["hi"]
    crop = crop_label(commodity, language)
    month = _today(today).month
    sentences: list[str] = []

    # A language whose sentences cannot carry the crop name (see `phrases`)
    # names it once, in front of the first sentence about the crop.
    lead = templates.get("lead", "").format(crop=crop)

    def named(text: str) -> str:
        nonlocal lead
        text, lead = lead + text, ""
        return text

    for part in parts:
        if part == "year_round" and row.year_round:
            sentences.append(named(templates["year_round"].format(crop=crop)))
        elif part == "season" and row.season:
            months = phrases.month_spans(language, row.season)
            if row.administered:
                sentences.append(templates["administered"].format(months=months))
            else:
                sentences.append(named(templates["season"].format(crop=crop, months=months)))
        elif part == "peak" and row.peak:
            months = phrases.month_spans(language, row.peak)
            sentences.append(named(templates["peak"].format(crop=crop, months=months)))
        elif part == "high" and row.high:
            sentences.append(
                templates["high"].format(months=phrases.month_span(language, row.high))
            )
        elif part == "now":
            phase = season_phase(commodity, today)
            if phase:
                sentences.append(
                    templates[f"now_{phase}"].format(month=phrases.month_name(language, month))
                )
        elif part == "states" and row.states:
            states = ", ".join(localise_place(state, language) or state for state in row.states)
            sentences.append(templates["states"].format(states=states))
        elif part == "drivers" and row.drivers:
            sentences.append(
                templates["drivers"].format(drivers=phrases.driver_list(language, row.drivers))
            )
    return sentences


def season_phase(commodity: str | None, today: date | None = None) -> str | None:
    """"low" or "high" when this month is in the crop's usual price trough or peak."""
    row = SEASON_BY_COMMODITY.get(commodity or "")
    if row is None:
        return None
    month = _today(today).month
    if any(in_window(month, window) for window in row.peak):
        return "low"
    if row.high and in_window(month, row.high):
        return "high"
    return None


# --------------------------------------------------------------------------- #
# Support-price cards
# --------------------------------------------------------------------------- #
def msp_sentences(
    commodity: str | None, language: str, today: date | None = None
) -> list[str]:
    """The announced support price of one crop, or [] when it has none."""
    row = msp_lookup(commodity)
    if row is None:
        return []
    templates = phrases.MSP.get(language) or phrases.MSP["hi"]
    today = _today(today)
    crop = crop_label(row.commodity, language)
    current = row.current(today)
    sentences: list[str] = []

    if commodity in BASED_ON:
        sentences.append(
            templates["msp_based_on"].format(asked=crop_label(commodity, language), crop=crop)
        )

    if row.kind == "frp":
        sentences.append(
            templates["frp"].format(season=current.season, value=_money(current.value))
        )
    elif row.kind in phrases.SEASON_KIND:
        sentences.append(
            templates["msp"].format(
                crop=crop, season=current.season, value=_money(current.value),
                kind=phrases.SEASON_KIND[row.kind].get(language, row.kind),
            )
        )
    else:
        sentences.append(
            templates["msp_plain"].format(
                crop=crop, season=current.season, value=_money(current.value)
            )
        )

    if row.grade and current.grade_value is not None:
        grade = phrases.GRADES[row.grade].get(language) or phrases.GRADES[row.grade]["en"]
        sentences.append(
            templates["msp_grade"].format(grade=grade, value=_money(current.grade_value))
        )

    upcoming = row.upcoming(today)
    if upcoming is not None:
        sentences.append(
            templates["msp_next"].format(season=upcoming.season, value=_money(upcoming.value))
        )
    if row.stale(today):
        sentences.append(templates["msp_stale"])
    return sentences


def no_msp_sentence(commodity: str, language: str) -> str:
    templates = phrases.MSP.get(language) or phrases.MSP["hi"]
    return templates["no_msp"].format(crop=crop_label(commodity, language))


def msp_value(commodity: str | None, today: date | None = None) -> float | None:
    """The support price in force for a crop today, for comparing with a mandi rate."""
    row = msp_lookup(commodity)
    if row is None or row.kind == "frp":
        return None
    return row.current(_today(today)).value


# --------------------------------------------------------------------------- #
# Cards
# --------------------------------------------------------------------------- #
def _msp_card(row: Msp) -> Card:
    also = tuple(asked for asked, base in BASED_ON.items() if base == row.commodity)
    return Card(
        id=f"msp:{row.commodity}", kind="msp", topic="msp", source=row.source,
        commodity=row.commodity, crops=(row.commodity, *also), authority="official",
        keywords=(
            "msp minimum support price support price government rate sarkari rate sarkari "
            "bhav samarthan mulya एमएसपी न्यूनतम समर्थन मूल्य समर्थन मूल्य सरकारी भाव सरकारी रेट "
            "सरकारी दाम हमीभाव आधारभूत किंमत এমএসপি সহায়ক মূল্য সরকারি দর ஆதரவு விலை அரசு விலை "
            + ("frp fair and remunerative price एफआरपी गन्ना मूल्य" if row.kind == "frp" else "")
        ),
    )


def _season_card(row: Season) -> Card:
    return Card(
        id=f"season:{row.commodity}", kind="season", topic="season", source=SEASON_SOURCE,
        commodity=row.commodity, crops=(row.commodity,),
        keywords=(
            "season seasonal pattern which month when harvest arrival peak cheapest costliest "
            "highest lowest price best time why prices rise fall सीजन मौसम किस महीने कब सस्ता "
            "महंगा सबसे ज्यादा भाव कटाई आवक kab kis mahine season sasta mehenga हंगाम कोणत्या "
            "महिन्यात কোন মাসে মরসুম কখন எந்த மாதம் பருவம் எப்போது"
        ),
    )


def _guide_card(guide: Guide) -> Card:
    return Card(
        id=f"guide:{guide.slug}", kind="guide", topic=guide.topic, source=guide.source,
        commodity=guide.crops[0] if len(guide.crops) == 1 and not guide.groups else None,
        crops=guide.crops, groups=guide.groups, url=guide.url, authority=guide.authority,
        keywords=guide.keywords,
    )


@lru_cache(maxsize=1)
def all_cards() -> tuple[Card, ...]:
    return (
        *(_msp_card(row) for row in MSP_TABLE),
        *(_season_card(row) for row in SEASONS),
        *(_guide_card(guide) for guide in GUIDES),
    )


@lru_cache(maxsize=1)
def _by_id() -> dict[str, Card]:
    return {card.id: card for card in all_cards()}


def get(card_id: str | None) -> Card | None:
    return _by_id().get(card_id or "")


def msp_card(commodity: str | None) -> Card | None:
    row = msp_lookup(commodity)
    return get(f"msp:{row.commodity}") if row else None


def season_card(commodity: str | None) -> Card | None:
    return get(f"season:{commodity}") if commodity else None


def guide_card(slug: str) -> Card | None:
    return get(f"guide:{slug}")


def guides_for(topic: str, commodity: str | None = None) -> list[Card]:
    """Guides on a topic, the ones written for this crop first."""
    cards = [card for card in all_cards() if card.kind == "guide" and card.topic == topic]
    if commodity is None:
        return sorted(cards, key=lambda card: not card.general)
    relevant = [card for card in cards if card.covers(commodity)]
    return sorted(relevant, key=lambda card: (commodity not in card.crops, card.general))


def render(card_id: str, language: str, today: date | None = None, asked: str | None = None) -> str:
    """A card's full text in one language.

    ``asked`` is the commodity the farmer named, which for a support price may
    differ from the card's own (rice is answered from the paddy card).
    """
    card = get(card_id)
    if card is None:
        return ""
    if card.kind == "msp":
        return " ".join(msp_sentences(asked or card.commodity, language, today))
    if card.kind == "season":
        return " ".join(season_sentences(card.commodity, language, today))
    return GUIDE_BY_SLUG[card_id.split(":", 1)[1]].in_language(language)


def figures(card_id: str, today: date | None = None) -> list[float]:
    """Every rupee amount a card may state, for the fact-checker to trace."""
    card = get(card_id)
    if card is None:
        return []
    if card.kind == "msp":
        row = MSP_BY_COMMODITY[card.commodity]
        values: list[float] = []
        for price in row.prices:
            values.append(price.value)
            if price.grade_value is not None:
                values.append(price.grade_value)
        return values
    if card.kind == "guide":
        return list(GUIDE_BY_SLUG[card_id.split(":", 1)[1]].figures)
    return []


def title(card_id: str, language: str) -> str:
    """What a card is called where sources are listed: "Seasonal pattern — Onion"."""
    card = get(card_id)
    if card is None:
        return ""
    heading = phrases.TITLES[card.kind].get(language) or phrases.TITLES[card.kind]["en"]
    if card.commodity and card.kind != "guide":
        return f"{heading} — {crop_label(card.commodity, language)}"
    return heading


def _surface_forms(card: Card) -> str:
    """Every name of every crop the card is about, so any spelling can find it."""
    forms: list[str] = []
    for commodity in card.crops:
        crop = BY_COMMODITY.get(commodity)
        if crop is not None:
            forms.extend(crop.surface_forms())
    return " ".join(forms)


def documents(today: date | None = None):
    """Every card as an index document, with its wording in all seven languages."""
    from ..faiss_store import Document

    out = []
    for card in all_cards():
        texts = {
            language: render(card.id, language, today) for language in phrases.LANGUAGES
        }
        english = texts["en"]
        if card.kind == "season":
            # The note carries named markets and reasons the fields cannot.
            english = f"{english} {SEASON_BY_COMMODITY[card.commodity].note}"
        out.append(
            Document(
                text=english,
                texts=texts,
                metadata={
                    "id": card.id,
                    "type": {"msp": "msp", "season": "seasonal_summary"}.get(
                        card.kind, "market_note"
                    ),
                    "topic": card.topic,
                    "commodity": card.commodity,
                    "crops": list(card.crops),
                    "groups": list(card.groups),
                    "source": card.source,
                    "url": card.url,
                    "authority": card.authority,
                    "keywords": f"{card.keywords} {_surface_forms(card)}".strip(),
                },
            )
        )
    return out


__all__ = [
    "ALL_SEASON_PARTS", "Card", "all_cards", "documents", "figures", "get", "guide_card",
    "guides_for", "has_no_msp", "msp_card", "msp_sentences", "msp_value", "no_msp_sentence",
    "render", "season_card", "season_phase", "season_sentences", "title",
]
