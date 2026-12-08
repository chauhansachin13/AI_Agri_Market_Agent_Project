"""Answer Generation Agent — multilingual, farmer-friendly output (§4.7, §6.3).

Two generation paths produce the same schema:

  * **LLM path** — Gemini is prompted with the grounding contract plus the
    assembled context, and asked for the answer in the farmer's language.
  * **Template path** — deterministic templates from the language registry,
    filled directly from the verified data.

The template path is not a stub. It is the guaranteed-grounded generator:
every number it emits is copied from a fetched record or a knowledge card, so
it cannot hallucinate by construction, and because only numbers and proper
nouns cross the language boundary, no figure can be corrupted in translation.
It runs whenever no LLM is configured, for every language without exception,
and it is also the safety net when the LLM's output fails fact-checking.

An answer is assembled from parts, in the order a farmer needs them: what was
asked for first — a card from the knowledge base when the question is about
the support price, the season, storage or how the mandi works — then the
market data that bears on it. A question the system cannot answer gets a
request for the missing crop, or a plain statement of what it can do, never a
price nobody asked about.
"""

from __future__ import annotations

import logging

from ..data.weather import HEAT_STRESS_C
from ..i18n.registry import crop_label, get_language, template
from ..nlp.crops import BY_COMMODITY
from ..nlp.lexicon import localise_place
from ..rag import knowledge
from ..rag.knowledge.seasons import SEASON_BY_COMMODITY
from ..schemas import Clarification, CropOption, FactCheckStatus, FollowUp, Language
from .llm import GROUNDING_RULES, get_llm
from .specialists import AgentContext, FactCheckAgent

logger = logging.getLogger(__name__)

# Crops offered when a question names none and the farmer's own are unknown.
COMMON_CROPS = ("Onion", "Potato", "Tomato", "Wheat", "Paddy(Dhan)(Common)", "Maize")

# Parts of an answer that quote a mandi price, and so need its provenance note.
_PRICE_PARTS = frozenset({"price", "others", "msp_compare", "overview"})

# A day with at least this much rain is called a rainy day in an answer (the
# IMD floor for "light rain").
RAINY_DAY_MM = 2.5


def _format_number(value: float) -> str:
    return f"{value:.0f}"


def _location_label(context: AgentContext, language: str) -> str:
    """Location in the reader's own script.

    Bengali and Tamil were previously left in Latin here, so a Tamil answer
    read "Gaya, Muzaffarpur, Patna அருகே" — half the sentence in the wrong
    script.
    """
    location = context.nlp.location
    parts = [
        localise_place(location.district, language),
        localise_place(location.state, language),
    ]
    label = ", ".join(p for p in parts if p)
    if label:
        return label

    # Unresolved: name the districts the prices actually came from.
    districts = list(dict.fromkeys(r.district for r in context.prices if r.district))
    if districts:
        translated = [localise_place(d, language) or d for d in districts[:3]]
        return ", ".join(translated)

    return context.location_label


def weather_sentences(outlook, language: str, where: str, lead: bool = True) -> list[str]:
    """The forecast in the reader's own language, built from its figures.

    With ``lead`` the window and tomorrow are described first, for a question
    about the weather itself; without it only what affects the market is said,
    for a sentence inside a price answer. Every language gets its own words:
    the summary the weather tool writes exists only in English and Hindi.
    """
    days = list(getattr(outlook, "days", None) or [])
    if not days:
        return []
    sentences: list[str] = []
    wet = sum(1 for d in days if d.rainfall_mm >= RAINY_DAY_MM)
    rain = _format_number(sum(d.rainfall_mm for d in days))
    if lead:
        source = template(language, "weather_live" if outlook.live else "weather_typical")
        sentences.append(template(language, "weather_outlook" if wet else "weather_dry").format(
            where=where, days=len(days), source=source, wet=wet, rain=rain,
            low=_format_number(min(d.min_temp_c for d in days)),
            high=_format_number(max(d.max_temp_c for d in days)),
        ))
        if len(days) > 1:
            tomorrow = days[1]
            sentences.append(template(language, "weather_tomorrow").format(
                rain=_format_number(tomorrow.rainfall_mm),
                low=_format_number(tomorrow.min_temp_c),
                high=_format_number(tomorrow.max_temp_c),
            ))
    if outlook.heavy_rain_days:
        sentences.append(template(language, "weather_heavy").format(heavy=outlook.heavy_rain_days))
    elif outlook.supply_risk == "disruption" and not lead:
        sentences.append(template(language, "weather_wet").format(wet=wet, rain=rain))
    if outlook.heat_stress_days:
        sentences.append(template(language, "weather_heat").format(
            hot=outlook.heat_stress_days, limit=_format_number(HEAT_STRESS_C),
        ))
    return sentences


def _use(context: AgentContext, card_id: str) -> None:
    """Record that the answer quotes a card, for the fact-checker and the source list."""
    if card_id not in context.used_cards:
        context.used_cards.append(card_id)


# --------------------------------------------------------------------------- #
# Template generation
# --------------------------------------------------------------------------- #
# How a farmer can have named the district this answer is about: in the
# question, by pincode, earlier in the conversation, or as their home place.
_NAMED_BY_FARMER = frozenset({"text", "pincode", "context", "home"})


def _headline(context: AgentContext):
    """The record a market answer opens with.

    Prices are ranked by what the farmer would take home, so the top record can
    sit in a neighbouring district. That is the right comparison, but not the
    right first sentence for a farmer who asked about a district by name:
    "पुण्यात?" answered with an Ahilyanagar mandi leaves the question
    unanswered. When the farmer named the district and it has a record, the
    answer leads with the best one there and lists the neighbours after it.
    """
    best = context.prices[0]
    location = context.nlp.location
    if (
        location.district
        and location.resolved_by in _NAMED_BY_FARMER
        and best.district != location.district
    ):
        for record in context.prices:
            if record.district == location.district:
                return record
    return best


def _price_part(context: AgentContext, language: str) -> tuple[str, str]:
    best = _headline(context)
    return (
        "price",
        template(language, "price").format(
            crop=crop_label(language, context.nlp.crop),
            price=_format_number(best.modal_price),
            market=best.market,
            district=best.district,
            where=_location_label(context, language),
            date=best.arrival_date,
        ),
    )


def _advice_part(context: AgentContext, language: str) -> tuple[str, str] | None:
    if not context.prediction:
        return None
    key = "sell" if context.prediction.recommendation == "SELL" else "wait"
    return (
        "advice",
        template(language, key).format(
            reason=context.prediction.reason.rstrip(". "),
            confidence=f"{context.prediction.confidence * 100:.0f}",
        ),
    )


def _seasonal_part(context: AgentContext, language: str) -> tuple[str, str] | None:
    """When the crop's price is usually highest, and where this month falls."""
    crop = context.nlp.crop
    row = SEASON_BY_COMMODITY.get(crop or "")
    if row is None or not (row.high or row.peak):
        return None
    parts = ("high", "now") if row.high else ("peak", "now")
    sentences = knowledge.season_sentences(crop, language, parts=parts)
    if not sentences:
        return None
    _use(context, f"season:{crop}")
    return "season", " ".join(sentences)


def _market_parts(context: AgentContext, language: str) -> list[tuple[str, str]]:
    """The Section 4.7 answer: price, advice, trend, forecast, weather, buyers."""
    crop = crop_label(language, context.nlp.crop)
    where = _location_label(context, language)
    parts: list[tuple[str, str]] = []

    if context.prices:
        parts.append(_price_part(context, language))
        headline = _headline(context)
        others = [r for r in context.prices if r is not headline][:3]
        if others:
            listed = "; ".join(f"{r.market} {_format_number(r.modal_price)}" for r in others)
            parts.append(("others", template(language, "others").format(listed=listed)))
    elif context.plan.depth != "none":
        parts.append(("none", template(language, "none").format(crop=crop, where=where)))

    advice = _advice_part(context, language)
    if advice:
        parts.append(advice)

    if context.trend:
        direction = template(
            language,
            {"upward": "rising", "downward": "falling", "stable": "steady"}[
                context.trend.direction
            ],
        )
        parts.append((
            "trend",
            template(language, "trend").format(
                direction=direction,
                ema7=_format_number(context.trend.ema_7),
                ema30=_format_number(context.trend.ema_30),
            ),
        ))

    if context.forecast and context.forecast.points:
        final = context.forecast.points[-1]
        change = context.forecast.expected_change_pct
        parts.append((
            "forecast",
            template(language, "forecast").format(
                value=_format_number(final.value),
                horizon=final.horizon,
                change=f"{change:+.1f}" if change is not None else "0.0",
                lower=_format_number(final.lower),
                upper=_format_number(final.upper),
            ),
        ))

    # What the knowledge base adds to a forward-looking answer: the season.
    if context.nlp.intent in ("sell_advice", "trend_analysis"):
        seasonal = _seasonal_part(context, language)
        if seasonal:
            parts.append(seasonal)

    # Weather is only worth a sentence when it actually implies something.
    if context.weather and context.weather.supply_risk != "normal":
        note = " ".join(weather_sentences(context.weather, language, where, lead=False))
        if note:
            parts.append(("weather", template(language, "weather").format(weather=note)))

    if context.buyers:
        names = ", ".join(b.apmc_name for b in context.buyers[:3])
        parts.append(("buyers", template(language, "buyers").format(where=where, names=names)))
    return parts


def _msp_comparison(context: AgentContext, language: str) -> tuple[str, str] | None:
    """How today's best mandi rate stands against the support price."""
    support = knowledge.msp_value(context.nlp.crop)
    if support is None or not context.prices:
        return None
    best = context.prices[0]
    price = round(best.modal_price)
    gap = abs(price - support)
    # Within one percent the two are the same price for any practical purpose.
    key = "msp_equal" if gap <= 0.01 * support else ("msp_below" if price < support else "msp_above")
    return (
        "msp_compare",
        template(language, key).format(
            where=_location_label(context, language),
            market=best.market,
            price=_format_number(price),
            gap=_format_number(gap),
        ),
    )


def _knowledge_parts(context: AgentContext, language: str) -> list[tuple[str, str]]:
    """The card that answers the question, then the market data that bears on it."""
    plan = context.plan
    crop = context.nlp.crop
    topic = context.topic.name
    parts: list[tuple[str, str]] = []

    # A weather question about a known place is answered with the forecast
    # first, then the card on what weather does to prices.
    if topic == "weather" and context.weather is not None:
        where = _location_label(context, language)
        parts.extend(("weather", s) for s in weather_sentences(context.weather, language, where))

    if plan.no_msp:
        parts.append(("knowledge", knowledge.no_msp_sentence(crop, language)))
    else:
        parts.append(("knowledge", knowledge.render(plan.lead, language, asked=crop)))
    _use(context, plan.lead)

    if topic == "msp" and not plan.no_msp:
        comparison = _msp_comparison(context, language)
        if comparison:
            parts.append(comparison)
        if knowledge.msp_value(crop) is not None:
            parts.append(("note", template(language, "msp_where")))
    elif plan.depth != "none" and context.prices:
        parts.append(_price_part(context, language))
        if topic == "transport" and len(context.prices) > 1:
            listed = "; ".join(
                f"{r.market} {_format_number(r.modal_price)}" for r in context.prices[1:4]
            )
            parts.append(("others", template(language, "others").format(listed=listed)))

    if plan.advise:
        advice = _advice_part(context, language)
        if advice:
            parts.append(advice)

    # Where to take it: only for a question about selling to the government.
    if topic == "procurement" and context.buyers:
        names = ", ".join(b.apmc_name for b in context.buyers[:3])
        parts.append((
            "buyers",
            template(language, "buyers").format(
                where=_location_label(context, language), names=names
            ),
        ))
    return parts


def overview_rows(context: AgentContext) -> list:
    """The best-paying record for each crop traded near the place, up to six."""
    best: dict[str, object] = {}
    for record in context.prices:
        current = best.get(record.commodity)
        if current is None or record.modal_price > current.modal_price:
            best[record.commodity] = record
    return list(best.values())[:6]


def _overview_parts(context: AgentContext, language: str) -> list[tuple[str, str]]:
    rows = overview_rows(context)
    if not rows:
        return [("clarify", template(language, "clarify_crop"))]
    listed = "; ".join(
        f"{crop_label(language, r.commodity)} {_format_number(r.modal_price)} ({r.market})"
        for r in rows
    )
    return [
        (
            "overview",
            template(language, "overview").format(
                where=_location_label(context, language), listed=listed
            ),
        ),
        ("clarify", template(language, "clarify_crop")),
    ]


def render_parts(context: AgentContext, language: str) -> list[tuple[str, str]]:
    """The answer for one language as (kind, sentence) pairs, in reading order."""
    mode = context.plan.mode
    if mode == "help":
        return [("help", template(language, "help"))]
    if mode == "clarify":
        return [("clarify", template(language, f"clarify_{context.plan.need}"))]
    if mode == "overview":
        parts = _overview_parts(context, language)
    elif mode == "knowledge":
        parts = _knowledge_parts(context, language)
    else:
        parts = _market_parts(context, language)

    if context.degraded and any(kind in _PRICE_PARTS for kind, _ in parts):
        parts.append(("note", template(language, "degraded")))
    return [(kind, text) for kind, text in parts if text]


def render_answer(context: AgentContext, language: str) -> str:
    """Assemble the answer for one language from the registry templates."""
    return " ".join(text for _, text in render_parts(context, language))


# --------------------------------------------------------------------------- #
# What to ask next, and what to ask for
# --------------------------------------------------------------------------- #
def follow_ups(context: AgentContext, language: str) -> list[FollowUp]:
    """Up to four next questions about the same crop, each ready to send.

    The questions name no crop: the client sends the conversation's context
    back with them, so "Sell or wait?" is understood as being about the crop
    just discussed. Only questions the system has a real answer to are offered.
    """
    crop = context.nlp.crop
    if not crop or context.plan.mode in ("clarify", "help", "overview"):
        return []
    intent, topic = context.nlp.intent, context.topic.name
    asked_market = context.plan.mode == "market"
    row = SEASON_BY_COMMODITY.get(crop)

    wanted: list[str] = []
    if not (asked_market and intent == "sell_advice"):
        wanted.append("sell")
    if not (asked_market and intent == "price_query"):
        wanted.append("price")
    if topic != "msp" and knowledge.msp_card(crop) is not None:
        wanted.append("msp")
    if topic != "season" and row is not None and (row.high or row.peak):
        wanted.append("season")
    if not (asked_market and intent == "trend_analysis"):
        wanted.append("trend")
    if topic != "storage" and knowledge.guides_for("storage", crop):
        wanted.append("storage")
    if not (asked_market and intent == "buyer_search"):
        wanted.append("buyers")

    out: list[FollowUp] = []
    for kind in wanted[:4]:
        label, _, query = template(language, f"fu_{kind}").partition("|")
        out.append(FollowUp(kind=kind, label=label, query=query))
    return out


def clarification(context: AgentContext, language: str) -> Clarification | None:
    """The crops to offer when the question named none."""
    mode = context.plan.mode
    if mode == "overview":
        commodities = [record.commodity for record in overview_rows(context)]
    elif mode == "clarify" and context.plan.need == "place":
        return Clarification(need="place")
    elif mode == "clarify":
        own = [c for c in (context.profile.crops if context.profile else ()) if c in BY_COMMODITY]
        commodities = list(dict.fromkeys([*own, *COMMON_CROPS]))[:6]
    else:
        return None
    if not commodities:
        return None
    return Clarification(
        need="crop",
        options=[
            CropOption(commodity=commodity, label=crop_label(language, commodity))
            for commodity in commodities
        ],
    )


# --------------------------------------------------------------------------- #
# LLM-backed generation
# --------------------------------------------------------------------------- #
def _prompt_cards(context: AgentContext) -> list[str]:
    """Ids of the knowledge cards the model is shown, the answering one first."""
    cards: list[str] = []
    if context.plan.lead:
        cards.append(context.plan.lead)
    season = knowledge.season_card(context.nlp.crop)
    if season is not None and season.id not in cards:
        cards.append(season.id)
    for hit in context.hits:
        card_id = hit["metadata"].get("id")
        if card_id and card_id not in cards and hit["metadata"].get("type") == "market_note":
            cards.append(card_id)
    return cards[:4]


def _build_context_block(context: AgentContext) -> str:
    lines: list[str] = []
    crop = context.nlp.crop

    cards = _prompt_cards(context)
    if cards:
        lines.append(
            "KNOWLEDGE BASE (the only valid source of support prices, seasons and "
            "market rules; the first passage is the one that answers the question):"
        )
        for card_id in cards:
            card = knowledge.get(card_id)
            if card_id == context.plan.lead and context.plan.no_msp:
                text = knowledge.no_msp_sentence(crop, "en")
            else:
                text = knowledge.render(card_id, "en", asked=crop)
            lines.append(f"  - {text} [source: {card.source}]")

    if context.prices:
        lines.append("LIVE GOVERNMENT MANDI PRICES (the only valid source of price values):")
        for record in context.prices[:10]:
            lines.append(
                f"  - {record.commodity} at {record.market}, {record.district}, "
                f"{record.state} on {record.arrival_date}: modal Rs {record.modal_price:.0f}, "
                f"min Rs {record.min_price:.0f}, max Rs {record.max_price:.0f} per quintal "
                f"[source: {record.source}]"
            )
    elif context.plan.depth != "none":
        lines.append("LIVE GOVERNMENT MANDI PRICES: none available for this query.")

    if context.trend:
        lines.append(
            f"TREND MODEL: direction {context.trend.direction}, "
            f"EMA-7 Rs {context.trend.ema_7:.0f}, EMA-14 Rs {context.trend.ema_14:.0f}, "
            f"EMA-30 Rs {context.trend.ema_30:.0f}, volatility {context.trend.volatility:.4f}."
        )

    if context.forecast and context.forecast.points:
        final = context.forecast.points[-1]
        lines.append(
            f"TRAINED FORECAST ({context.forecast.model}): Rs {final.value:.0f} per quintal "
            f"in {final.horizon} days, 95% interval Rs {final.lower:.0f}-{final.upper:.0f}, "
            f"backtested error {context.forecast.mape}%."
        )

    if context.weather:
        lines.append(
            f"WEATHER ({context.weather.source}): {context.weather.summary} "
            f"Supply risk {context.weather.supply_risk}, price pressure "
            f"{context.weather.price_pressure}."
        )

    if context.prediction:
        lines.append(
            f"SELL DECISION: {context.prediction.recommendation} at confidence "
            f"{context.prediction.confidence:.2f}. Reason: {context.prediction.reason}"
        )

    if context.buyers:
        lines.append("BUYER CONTACTS:")
        for buyer in context.buyers[:5]:
            lines.append(
                f"  - {buyer.apmc_name}, {buyer.district}: {buyer.address} "
                f"({buyer.trading_hours})"
            )

    history = [
        hit for hit in context.hits if hit["metadata"].get("type") == "price_record"
    ]
    if history:
        lines.append("PRICE HISTORY:")
        lines += [f"  - {hit['text']}" for hit in history[:3]]

    if context.search_snippets:
        lines.append("CURRENT MARKET REPORTING:")
        lines += [f"  - {s}" for s in context.search_snippets[:3]]

    return "\n".join(lines)


_SEPARATOR = "-----NEXT-----"


def _llm_answers(context: AgentContext, languages: list[str]) -> dict[str, str] | None:
    """Ask the model for the answer in each requested language."""
    handle = get_llm()
    if handle is None:
        return None

    named = [get_language(code) for code in languages]
    instructions = "\n".join(
        f"{index + 1}. {spec.english_name} ({spec.name}), written in its own script"
        for index, spec in enumerate(named)
    )

    prompt = f"""{GROUNDING_RULES}

FARMER'S QUESTION: {context.query}
DETECTED INTENT: {context.nlp.intent}
QUESTION TOPIC: {context.topic.name or "market price"}
LOCATION: {context.location_label}

CONTEXT:
{_build_context_block(context)}

ANALYSIS PREPARED BY THE REASONING AGENT:
{context.narrative}

Write the answer to the farmer's question in each of these languages, in this
order, separated by a line containing exactly {_SEPARATOR}:

{instructions}

Each answer should be three to five short sentences. Answer what was asked
first; add a price or advice only if it bears on the question. Do not label them.
"""

    try:  # pragma: no cover - requires credentials
        raw = handle.complete(prompt)
        parts = [part.strip() for part in raw.split(_SEPARATOR)]
        if len(parts) < len(languages) or not all(parts[: len(languages)]):
            return None
        return dict(zip(languages, parts))
    except Exception as exc:
        logger.warning("LLM generation failed (%s); using template generator", exc)
        return None


# --------------------------------------------------------------------------- #
# Agent
# --------------------------------------------------------------------------- #
class AnswerGenerationAgent:
    """Produce the farmer-facing answers, fact-checked before release."""

    name = "Answer Generation"

    def _target_languages(self, context: AgentContext) -> list[str]:
        """The farmer's own language, plus the two the report's schema requires.

        English and Hindi are always produced so `english_answer` and
        `hindi_answer` stay populated for clients written against Section 4.7,
        even when the farmer wrote in Tamil.
        """
        primary = context.response_language
        ordered = [primary]
        for code in ("en", "hi"):
            if code not in ordered:
                ordered.append(code)
        return ordered

    def run(self, context: AgentContext) -> tuple[dict[str, str], Language, FactCheckStatus]:
        fact_checker = FactCheckAgent()
        languages = self._target_languages(context)
        primary = languages[0]

        generated = None
        # A request for the crop, or a statement of what the service does, is
        # fixed text: there is nothing for a language model to add to it.
        if context.plan.mode in ("market", "knowledge"):
            context.used_cards = _prompt_cards(context)
            generated = _llm_answers(context, languages)
        if generated is not None:
            fact_checker.run(context, generated_text="\n".join(generated.values()))
            status = fact_checker.overall_status(context.claims)
            if status == "insufficient_evidence":
                context.observe(
                    self.name,
                    "Generated text contained an unsupported figure; falling back to the "
                    "grounded template answer.",
                )
                generated = None
            else:
                context.observe(
                    self.name,
                    f"Produced answers in {', '.join(languages)} from the language model.",
                )
                return (
                    {
                        code: fact_checker.strip_unverified(text, context.claims)
                        for code, text in generated.items()
                    },
                    primary,
                    status,
                )  # type: ignore[return-value]

        context.used_cards = []
        rendered = {code: render_parts(context, code) for code in languages}
        fact_checker.run(
            context, generated_text=" ".join(text for _, text in rendered[primary])
        )
        status = fact_checker.overall_status(context.claims)
        context.observe(
            self.name,
            f"Produced answers in {', '.join(languages)} from the grounded "
            f"response templates.",
        )

        # A sentence carrying a figure no source supports never reaches the
        # farmer, in any language.
        cleaned = {
            code: [
                (kind, text) for kind, text in parts
                if not fact_checker.has_unverified(text, context.claims)
            ]
            for code, parts in rendered.items()
        }
        context.answer_parts = cleaned[primary]
        answers = {code: " ".join(text for _, text in parts) for code, parts in cleaned.items()}
        return answers, primary, status  # type: ignore[return-value]
