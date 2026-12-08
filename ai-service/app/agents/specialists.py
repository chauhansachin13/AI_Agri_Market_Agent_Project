"""The specialist agents of Table 3.2.

Each agent is a thin, independently testable unit with one responsibility.
The ReAct orchestrator composes them; none of them calls another directly, so
the pipeline order lives in exactly one place (``orchestrator.py``).

Agents covered here:
    Intent Detection, Location Resolution, Mandi Intelligence, Tavily Search,
    Reasoning, Price Prediction, Fact-Check, Sell Decision.

The Answer Generation agent lives in ``answer.py`` and the ReAct Orchestrator
in ``orchestrator.py``.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from ..nlp import pipeline as nlp_pipeline
from ..nlp.intents import classify_intent, is_ambiguous
from ..nlp.language import response_language
from ..nlp.topics import Topic
from ..personalize.profile import FarmerProfile, Personalisation, personalise
from ..personalize.transport import (
    NetRealisation,
    distance_between,
    net_realisations,
    transport_cost,
)
from ..nlp.lexicon import CROP_HINDI_LABEL
from ..rag import knowledge
from ..schemas import (
    BuyerRecord,
    FactCheckClaim,
    GeoPoint,
    HomePlace,
    LocationContext,
    NLPResult,
    Prediction,
    PriceRecord,
    TrendAnalysis,
)
from ..tools import (
    forecast_tool,
    location_tool,
    mandi_tool,
    prediction_tool,
    tavily_tool,
    vector_tool,
    weather_tool,
)
from ..tools.base import ToolResult
from .plan import AnswerPlan

logger = logging.getLogger(__name__)


@dataclass
class AgentContext:
    """Mutable state threaded through the multi-agent workflow (§4.3)."""

    query: str
    nlp: NLPResult
    reasoning_steps: list[str] = field(default_factory=list)
    prices: list[PriceRecord] = field(default_factory=list)
    buyers: list[BuyerRecord] = field(default_factory=list)
    nearby_districts: list[tuple[str, str]] = field(default_factory=list)
    retrieved_context: list[str] = field(default_factory=list)
    search_snippets: list[str] = field(default_factory=list)
    trend: TrendAnalysis | None = None
    forecast: object | None = None       # app.forecast.models.Forecast
    weather: object | None = None        # app.data.weather.WeatherOutlook
    price_series: list[float] = field(default_factory=list)
    profile: FarmerProfile | None = None
    personalisation: Personalisation | None = None
    net_realisations: list[NetRealisation] = field(default_factory=list)
    narrative: str = ""
    response_language: str = "hi"
    prediction: Prediction | None = None
    claims: list[FactCheckClaim] = field(default_factory=list)
    degraded: bool = False
    price_source: str = "sample"
    # Retrieval-augmented answering: what the question is about, what was
    # retrieved for it, how it will be answered, and which cards the answer
    # ended up quoting (the fact-checker and the source list both need that).
    topic: Topic = field(default_factory=lambda: Topic(None))
    hits: list[dict] = field(default_factory=list)
    plan: AnswerPlan = field(default_factory=AnswerPlan)
    used_cards: list[str] = field(default_factory=list)
    answer_parts: list[tuple[str, str]] = field(default_factory=list)
    carried: list[str] = field(default_factory=list)

    def observe(self, agent: str, text: str) -> None:
        """Append one auditable step to the reasoning trail shown in the XAI panel."""
        self.reasoning_steps.append(f"{agent}: {text}")

    @property
    def location_label(self) -> str:
        parts = [self.nlp.location.district, self.nlp.location.state]
        label = ", ".join(p for p in parts if p)
        if label:
            return label
        # Location was never resolved, but prices were still fetched over a
        # default district set. Naming those districts is more honest — and more
        # useful — than telling the farmer the rate is "in your area".
        districts = list(dict.fromkeys(r.district for r in self.prices if r.district))
        if districts:
            return ", ".join(districts[:3]) + (" and nearby" if len(districts) > 3 else "")
        return "your area"

    @property
    def crop_label(self) -> str:
        return self.nlp.crop or "the crop"


# --------------------------------------------------------------------------- #
# 1. Intent Detection Agent
# --------------------------------------------------------------------------- #
class IntentDetectionAgent:
    """Classify the query into one of four intents using hybrid rule-based NLP."""

    name = "Intent Detection"

    def run(
        self,
        query: str,
        pincode: str | None = None,
        ip_address: str | None = None,
        coordinates: GeoPoint | None = None,
        language_override: str | None = None,
    ) -> AgentContext:
        result = nlp_pipeline.run(
            query,
            pincode=pincode,
            ip_address=ip_address,
            coordinates=coordinates,
            language_override=language_override,
        )
        context = AgentContext(query=query, nlp=result)
        context.response_language = response_language(result.language, query)
        context.observe(
            self.name,
            f"Detected language '{result.language}' and intent '{result.intent}' "
            f"(confidence {result.intent_confidence:.2f})"
            + (f", crop '{result.crop}'" if result.crop else ", no crop named")
            + ".",
        )
        if is_ambiguous(query):
            context.observe(
                self.name,
                "Intent is ambiguous between close classes, so both price and trend "
                "evidence will be gathered before answering.",
            )
        return context


# --------------------------------------------------------------------------- #
# 2. Location Resolution Agent
# --------------------------------------------------------------------------- #
class LocationResolutionAgent:
    """Resolve location via text, pincode, GPS, IP or the farmer's home place,
    then map it to nearby mandis."""

    name = "Location Resolution"

    def run(
        self,
        context: AgentContext,
        pincode: str | None = None,
        ip_address: str | None = None,
        coordinates: GeoPoint | None = None,
        home: HomePlace | None = None,
    ) -> AgentContext:
        result: ToolResult = location_tool.TOOL(
            text=context.query,
            pincode=pincode,
            ip_address=ip_address,
            latitude=coordinates.latitude if coordinates else None,
            longitude=coordinates.longitude if coordinates else None,
            home_state=home.state if home else None,
            home_district=home.district if home else None,
        )

        if result.ok:
            payload = result.data
            resolved: LocationContext = payload["context"]
            context.nlp.location = resolved
            context.nearby_districts = payload["nearby_districts"]
            context.observe(self.name, result.as_observation())
        else:
            # An unresolved location is a normal outcome, not a failure: the
            # farmer simply did not name a place. The reasoning panel is shown
            # to farmers, so it says what happened in words rather than
            # surfacing the raw tool error code.
            context.observe(
                self.name,
                "No location was named in the question and none could be inferred, "
                "so prices are shown for the main districts we cover. Naming your "
                "district will give a closer answer.",
            )
        return context


# --------------------------------------------------------------------------- #
# 3. Mandi Intelligence Agent
# --------------------------------------------------------------------------- #
class MandiIntelligenceAgent:
    """Fetch, filter and normalise live Agmarknet price records."""

    name = "Mandi Intelligence"

    def run(self, context: AgentContext) -> AgentContext:
        location = context.nlp.location
        result: ToolResult = mandi_tool.TOOL(
            crop=context.nlp.crop, state=location.state, district=location.district
        )
        records: list[PriceRecord] = result.data or []

        # A single district can be thin on a given arrival day. Widening to the
        # neighbouring districts gives the farmer a real comparison set — and it
        # is the same data the sell-decision agent needs for arbitrage. Each
        # neighbour carries its own state, since the nearest mandi to a border
        # district is often across the state line.
        for neighbour_state, neighbour_district in context.nearby_districts[:3]:
            extra: ToolResult = mandi_tool.TOOL(
                crop=context.nlp.crop, state=neighbour_state, district=neighbour_district
            )
            if extra.ok and extra.data:
                records.extend(extra.data)

        seen: set[tuple[str, str, str]] = set()
        deduped: list[PriceRecord] = []
        for record in records:
            key = (record.market, record.commodity, record.arrival_date)
            if key not in seen:
                seen.add(key)
                deduped.append(record)

        # Best first — by what the farmer would take home when we know where
        # they are. Ranked on sticker price, a mandi in the next state that pays
        # Rs 7 more was headlined as "the best rate near you" although the trip
        # costs Rs 60 a quintal; with the district known, transport is charged.
        location = context.nlp.location
        if location.state and location.district:
            origin = (location.state, location.district)
            cost = {
                (r.state, r.district): transport_cost(distance_between(origin, (r.state, r.district)))
                for r in deduped
            }
            context.prices = sorted(
                deduped, key=lambda r: r.modal_price - cost[(r.state, r.district)], reverse=True
            )
        else:
            context.prices = sorted(deduped, key=lambda r: r.modal_price, reverse=True)
        context.price_source = result.source
        context.degraded = context.degraded or result.degraded
        context.observe(self.name, result.as_observation())
        return context


# --------------------------------------------------------------------------- #
# 4. Buyer / eNAM lookup (serves the buyer_search intent)
# --------------------------------------------------------------------------- #
class BuyerConnectAgent:
    """Retrieve APMC and buyer contacts from eNAM for the resolved location."""

    name = "Buyer Connect"

    def run(self, context: AgentContext) -> AgentContext:
        from ..data import enam

        location = context.nlp.location
        result = enam.fetch_buyers(
            state=location.state, district=location.district, commodity=context.nlp.crop
        )
        context.buyers = result.buyers
        context.degraded = context.degraded or result.degraded
        context.observe(
            self.name,
            f"Retrieved {len(result.buyers)} APMC/buyer contacts for {context.location_label}"
            + (" (offline directory)" if result.degraded else " from eNAM")
            + ".",
        )
        return context


# --------------------------------------------------------------------------- #
# 5. Tavily Search Agent
# --------------------------------------------------------------------------- #
class TavilySearchAgent:
    """Pull current market trends, demand signals and agricultural news."""

    name = "Internet Search"

    def run(self, context: AgentContext) -> AgentContext:
        result: ToolResult = tavily_tool.TOOL(
            crop=context.nlp.crop, location=context.location_label
        )
        snippets = result.data or []
        context.search_snippets = [
            f"{item['title']}: {item['content'][:200]}" for item in snippets
        ]
        context.observe(self.name, result.as_observation())
        return context


# --------------------------------------------------------------------------- #
# 6. Vector retrieval feeding the Reasoning Agent
# --------------------------------------------------------------------------- #
class ContextRetrievalAgent:
    """Retrieve price history and knowledge cards from the index."""

    name = "Historical Context"

    def run(self, context: AgentContext) -> AgentContext:
        result: ToolResult = vector_tool.TOOL(
            query=context.query, crop=context.nlp.crop, location=context.location_label,
            intent=context.nlp.intent, topic=context.topic.name,
        )
        if result.ok:
            context.retrieved_context = result.data["citations"]
            context.hits = result.data["hits"]
            context.observe(self.name, result.as_observation())
        else:
            # Finding nothing relevant is an answer in itself, not a failure:
            # it is what stops an unrelated passage being quoted.
            context.observe(self.name, "Nothing in the index is relevant to this question.")
        return context


# --------------------------------------------------------------------------- #
# 7. Price Prediction Agent
# --------------------------------------------------------------------------- #
class PricePredictionAgent:
    """Classify the price trend with EMA-7/14/30 analysis."""

    name = "Price Prediction"

    def run(self, context: AgentContext) -> AgentContext:
        if not context.nlp.crop:
            context.observe(
                self.name, "No crop identified in the query, so no trend was computed."
            )
            return context

        location = context.nlp.location
        result: ToolResult = prediction_tool.TOOL(
            crop=context.nlp.crop, state=location.state, district=location.district
        )
        if result.ok:
            context.trend = result.data["analysis"]
            context.price_series = result.data["series"]
        context.observe(self.name, result.as_observation())
        return context


# --------------------------------------------------------------------------- #
# 7b. Price Forecasting Agent (§6.3)
# --------------------------------------------------------------------------- #
class PriceForecastingAgent:
    """Fit a trained model to the price history and project it forward.

    This is the model Section 6.2 says the EMA smoother should become. The EMA
    triple is kept for trend classification, because it is what the response
    schema exposes and it explains itself; this agent answers the different
    question of where prices are heading.
    """

    name = "Price Forecasting"

    def run(self, context: AgentContext, horizon: int = 7) -> AgentContext:
        if not context.nlp.crop:
            context.observe(self.name, "No crop identified, so no forecast was fitted.")
            return context

        location = context.nlp.location
        result: ToolResult = forecast_tool.TOOL(
            crop=context.nlp.crop,
            state=location.state,
            district=location.district,
            horizon=horizon,
        )
        if result.ok:
            context.forecast = result.data["forecast"]
        context.observe(self.name, result.as_observation())
        return context


# --------------------------------------------------------------------------- #
# 7c. Weather Impact Agent (§6.3)
# --------------------------------------------------------------------------- #
class WeatherImpactAgent:
    """Turn the district forecast into an anticipated supply signal."""

    name = "Weather Impact"

    def run(self, context: AgentContext, days: int = 7) -> AgentContext:
        location = context.nlp.location
        result: ToolResult = weather_tool.TOOL(
            state=location.state,
            district=location.district,
            crop=context.nlp.crop,
            days=days,
        )
        if result.ok:
            context.weather = result.data
        context.observe(self.name, result.as_observation())
        return context


# --------------------------------------------------------------------------- #
# 8. Reasoning Agent
# --------------------------------------------------------------------------- #
class ReasoningAgent:
    """Synthesise mandi data, retrieved history and search results into a narrative."""

    name = "Reasoning"

    def run(self, context: AgentContext) -> AgentContext:
        parts: list[str] = []

        if context.plan.mode in ("clarify", "help"):
            context.observe(self.name, "No evidence was gathered: the question needs a crop.")
            return context

        if context.prices and context.plan.mode != "overview":
            best = context.prices[0]
            worst = context.prices[-1]
            modal_values = [r.modal_price for r in context.prices]
            average = sum(modal_values) / len(modal_values)
            parts.append(
                f"Across {len(context.prices)} mandi records for {context.crop_label} "
                f"near {context.location_label}, the modal price averages "
                f"Rs {average:.0f} per quintal. The best rate is Rs {best.modal_price:.0f} "
                f"at {best.market} ({best.district}) and the lowest is "
                f"Rs {worst.modal_price:.0f} at {worst.market}."
            )
            gap = best.modal_price - worst.modal_price
            if worst.modal_price > 0 and gap / worst.modal_price > 0.08:
                parts.append(
                    f"The spread of Rs {gap:.0f} per quintal between mandis is wide enough "
                    f"to be worth the journey to {best.market} for a full load, after "
                    f"allowing for transport."
                )
        elif context.plan.depth != "none" and context.plan.mode != "overview":
            parts.append(
                f"No mandi price records were available for {context.crop_label} near "
                f"{context.location_label} for the requested arrival day."
            )

        if context.trend:
            parts.append(
                f"The {context.trend.direction} trend is supported by EMA-7 at "
                f"Rs {context.trend.ema_7:.0f} against EMA-30 at Rs {context.trend.ema_30:.0f}, "
                f"with measured volatility of {context.trend.volatility:.4f}."
            )

        if context.forecast is not None and getattr(context.forecast, "points", None):
            final = context.forecast.points[-1]
            change = context.forecast.expected_change_pct
            accuracy = (
                f", backtested at {context.forecast.mape:.1f}% error"
                if context.forecast.mape is not None
                else ""
            )
            parts.append(
                f"A {context.forecast.model} model trained on "
                f"{context.forecast.trained_on} days of history projects "
                f"Rs {final.value:.0f} per quintal in {final.horizon} days "
                f"({change:+.1f}% from today){accuracy}."
            )

        if context.weather is not None and context.weather.supply_risk != "normal":
            parts.append(context.weather.summary)

        # What the knowledge base says, in its own words: the card that
        # answers the question, and the season the crop is in.
        if context.plan.lead:
            parts.insert(0, knowledge.render(context.plan.lead, "en", asked=context.nlp.crop))
        seasonal = knowledge.season_sentences(
            context.nlp.crop, "en", parts=("peak", "high", "now")
        )
        if seasonal and context.plan.lead != f"season:{context.nlp.crop}":
            parts.append("Seasonal pattern: " + " ".join(seasonal))

        if context.search_snippets:
            parts.append(
                f"Current market reporting adds: {context.search_snippets[0][:180]}"
            )

        context.narrative = " ".join(parts)
        context.observe(self.name, "Synthesised the available evidence into an analysis.")
        return context


# --------------------------------------------------------------------------- #
# 9. Sell Decision Agent
# --------------------------------------------------------------------------- #
class SellDecisionAgent:
    """Turn trend, volatility and cross-mandi spread into a SELL/WAIT call.

    SELL when prices sit at or near a local maximum, the trend is downward, and
    a best-price mandi has been identified. WAIT when the trend is upward,
    prices sit below recent peaks, or the spread between nearby mandis suggests
    a materially better realisation elsewhere.
    """

    name = "Sell Decision"

    def run(self, context: AgentContext) -> AgentContext:
        if not context.prices and context.trend is None:
            context.observe(self.name, "Insufficient data for a sell-or-wait recommendation.")
            return context

        # Each signal contributes a weight and the reason it implies. Positive
        # weights argue for selling now, negative ones for waiting.
        signals: list[tuple[float, str]] = []
        confidence_inputs: list[float] = []

        trend = context.trend
        if trend is not None:
            confidence_inputs.append(trend.confidence)
            if trend.direction == "downward":
                signals.append((2.0, "prices have been easing over the last few weeks"))
            elif trend.direction == "upward":
                signals.append((-2.0, "prices have been climbing steadily"))
            else:
                signals.append((0.0, "prices have been broadly flat"))

            if trend.volatility > 0.05:
                signals.append(
                    (0.5, "day-to-day movement is unusually sharp, which adds risk to waiting")
                )

        # Position of today's price within its recent range. Sitting at the
        # bottom of the range is the strongest single argument for holding, so
        # it outweighs a soft downward trend rather than merely offsetting it.
        if len(context.price_series) >= 5:
            recent = context.price_series[-30:]
            low, high = min(recent), max(recent)
            current = context.price_series[-1]
            if high > low:
                position = (current - low) / (high - low)
                confidence_inputs.append(min(1.0, 0.5 + abs(position - 0.5)))
                if position >= 0.75:
                    signals.append((2.5, "the current rate is near the top of its recent range"))
                elif position <= 0.35:
                    signals.append(
                        (-2.5, "the current rate is near the bottom of its recent range")
                    )

        # Trained forecast (§6.3). This is forward-looking evidence, so it is
        # weighted by how well the model actually backtested — a forecast that
        # could not beat a naive baseline should not move the decision much.
        forecast = context.forecast
        if forecast is not None and getattr(forecast, "points", None):
            change = forecast.expected_change_pct
            if change is not None:
                weight = 3.0 * min(max(forecast.confidence, 0.0), 1.0)
                confidence_inputs.append(forecast.confidence)
                horizon = forecast.points[-1].horizon
                if change <= -3.0:
                    signals.append(
                        (
                            weight,
                            f"our forecast expects prices about {abs(change):.0f}% lower in "
                            f"{horizon} days",
                        )
                    )
                elif change >= 3.0:
                    signals.append(
                        (
                            -weight,
                            f"our forecast expects prices about {change:.0f}% higher in "
                            f"{horizon} days",
                        )
                    )

        # Weather-driven supply shock (§6.3). Rain that thins arrivals firms
        # prices, which argues for holding; a heat-driven glut argues for
        # selling before the surplus lands.
        weather = context.weather
        if weather is not None and weather.supply_risk != "normal":
            weight = 2.0 * weather.confidence
            confidence_inputs.append(weather.confidence)
            if weather.price_pressure == "upward":
                signals.append(
                    (-weight, "heavy rain is likely to disrupt arrivals and firm prices")
                )
            elif weather.price_pressure == "downward":
                signals.append(
                    (weight, "a hot dry spell is likely to increase arrivals and soften prices")
                )

        # Cross-mandi arbitrage, measured on what the farmer actually takes
        # home. Comparing sticker prices sends people on trips that cost more
        # than they gain: the system's own market notes put transport at
        # Rs 40-90 per quintal, which swallows most raw gaps.
        best_market = None
        if len(context.prices) >= 2:
            origin = (
                (context.nlp.location.state, context.nlp.location.district)
                if context.nlp.location.state and context.nlp.location.district
                else None
            )
            ranked = net_realisations(context.prices, origin)
            best_net_option = ranked[0]
            best_market = best_net_option.market

            # "Selling locally" means the best mandi in the farmer's own
            # district. Falling back to the worst mandi anywhere would compare
            # the best option against an irrelevant one and inflate the gain
            # into advice to travel that is not justified.
            local = next((r for r in ranked if r.distance_km == 0), None)

            # Keep every row the comparison rests on, so the figure quoted in
            # the answer stays traceable by the fact-checker.
            rows = ranked[:5]
            if local is not None and local not in rows:
                rows = rows + [local]
            context.net_realisations = rows

            gain = (best_net_option.net_price - local.net_price) if local else 0.0
            if local is not None and gain > 40 and best_net_option.market != local.market:
                signals.append(
                    (
                        -0.5,
                        f"after transport, {best_net_option.market} still nets about "
                        f"Rs {gain:.0f} more per quintal than selling locally",
                    )
                )
            elif (
                local is not None
                and best_net_option.market != local.market
                and best_net_option.gross_price - local.gross_price > 40
            ):
                # The headline gap looked worth it and the journey ate it.
                signals.append(
                    (
                        0.3,
                        f"the higher rate at {best_net_option.market} disappears once "
                        f"transport is paid, so travelling is not worth it",
                    )
                )

        sell_score = sum(weight for weight, _ in signals)

        # Personalisation (Section 6.3). Shifts the threshold rather than
        # overriding the evidence, so the same prices can still yield different
        # advice for a farmer who cannot store their crop.
        adjustment = personalise(context.profile, context.nlp.crop)
        if adjustment.applied:
            sell_score -= adjustment.threshold_shift
            context.personalisation = adjustment

        recommendation = "SELL" if sell_score > 0 else "WAIT"

        # Only cite the signals that actually support the call. Listing the
        # opposing ones alongside it reads as self-contradiction to a farmer.
        supporting = [
            reason for weight, reason in signals
            if (weight > 0) == (recommendation == "SELL") and weight != 0
        ]
        if not supporting:
            supporting = [reason for weight, reason in signals if weight == 0]

        base_confidence = sum(confidence_inputs) / len(confidence_inputs) if confidence_inputs else 0.4
        decisiveness = min(abs(sell_score) / 3.5, 1.0)
        confidence = round(min(0.95, 0.35 + 0.55 * (0.5 * base_confidence + 0.5 * decisiveness)), 3)

        reasons = supporting
        reason_text = "; ".join(reasons) if reasons else "based on the available price records"
        if recommendation == "SELL" and best_market:
            reason_text += f". Best net realisation right now is at {best_market}"
        if adjustment.applied:
            reason_text += f". Adjusted for you because {adjustment.describe()}"

        context.prediction = Prediction(
            recommendation=recommendation,  # type: ignore[arg-type]
            confidence=confidence,
            reason=reason_text.strip().rstrip(".") + ".",
        )
        context.observe(
            self.name,
            f"Recommendation {recommendation} at confidence {confidence:.2f} — {reason_text}.",
        )
        return context


# --------------------------------------------------------------------------- #
# 10. Fact-Check Agent
# --------------------------------------------------------------------------- #
# An amount of money, wherever the currency word sits. English writes it before
# the number ("Rs 2585"); Hindi, Marathi, Bengali and Tamil write it after
# ("2585 रुपये"). Matching only the first form left every figure in a
# non-English answer unchecked.
_NUMBER = r"\d[\d,]*(?:\.\d+)?"
_PRICE_IN_TEXT = re.compile(
    rf"(?:Rs\.?|₹|INR|रु\.?)\s*({_NUMBER})"
    rf"|({_NUMBER})\s*(?:रुपये|रुपए|रुपया|रुपिया|टाका|টাকা|ரூபாய்|rupees?)",
    re.IGNORECASE,
)


def amounts_in(text: str) -> list[float]:
    """Every rupee amount stated in a piece of text, in any supported language."""
    values: list[float] = []
    for before, after in _PRICE_IN_TEXT.findall(text or ""):
        try:
            values.append(float((before or after).replace(",", "").rstrip(".")))
        except ValueError:
            continue
    return values


class FactCheckAgent:
    """Verify every claim against government data, retrieved history and search.

    Verification is claim-by-claim (§4.6.2). A price assertion is *verified*
    only when it is traceable to an Agmarknet record; a claim supported only by
    search results or historical context is *partially verified*; anything
    unsupported is *insufficient evidence* and is suppressed from the answer.
    """

    name = "Fact-Check"

    TOLERANCE = 0.01  # 1% — absorbs rounding in generated text

    def _close(self, a: float, b: float) -> bool:
        return b > 0 and abs(a - b) / b <= self.TOLERANCE

    def _price_is_grounded(self, value: float, prices: list[PriceRecord]) -> PriceRecord | None:
        """Match a figure against a price that appears in a fetched record."""
        for record in prices:
            for candidate in (record.modal_price, record.min_price, record.max_price):
                if candidate > 0 and self._close(value, candidate):
                    return record
        return None

    def _from_forecast(self, value: float, forecast) -> str | None:
        """Match a figure against a forecast point or one of its interval bounds."""
        if forecast is None or not getattr(forecast, "points", None):
            return None

        for point in forecast.points:
            for candidate, kind in (
                (point.value, "point forecast"),
                (point.lower, "lower bound of the 95% interval"),
                (point.upper, "upper bound of the 95% interval"),
            ):
                if self._close(value, candidate):
                    accuracy = (
                        f", backtested error {forecast.mape:.1f}%"
                        if forecast.mape is not None
                        else ""
                    )
                    return (
                        f"{kind} at day {point.horizon} from the {forecast.model} model "
                        f"trained on {forecast.trained_on} days{accuracy}"
                    )
        return None

    def _derived_from_net(self, value: float, context: "AgentContext") -> str | None:
        """Recognise figures derived from net realisation.

        The sell-decision agent quotes the gain *after transport*, which is a
        real derivation from government records minus a documented haulage
        rate — but it appears in no record, so without this it is flagged as a
        hallucination and the recommendation is stripped from the answer.
        """
        rows = getattr(context, "net_realisations", None) or []
        if not rows or value <= 0:
            return None

        nets = [r.net_price for r in rows]
        for i, a in enumerate(nets):
            for b in nets[i + 1 :]:
                if self._close(value, abs(a - b)):
                    return (
                        f"Difference in net realisation between two fetched mandis, "
                        f"after transport (Rs {max(a, b):.0f} against Rs {min(a, b):.0f})"
                    )

        for row in rows:
            if self._close(value, row.transport_cost):
                return (
                    f"Estimated transport to {row.market} over {row.distance_km:.0f} km"
                )
            if self._close(value, row.net_price):
                return (
                    f"Net realisation at {row.market} after transport "
                    f"(gross Rs {row.gross_price:.0f} less Rs {row.transport_cost:.0f})"
                )
        return None

    def _from_knowledge(self, value: float, context: "AgentContext") -> FactCheckClaim | None:
        """Match a figure against a knowledge card the answer quoted.

        A support price is announced by the government, so it is verified; a
        figure from this service's own estimate (transport cost) is traceable
        but not official, so it is only partially verified.
        """
        for card_id in context.used_cards:
            if not any(self._close(value, figure) for figure in knowledge.figures(card_id)):
                continue
            card = knowledge.get(card_id)
            official = card.authority == "official"
            label = "Support price" if card.kind == "msp" else "Reference figure"
            return FactCheckClaim(
                claim=f"{label} of Rs {value:.0f} per quintal",
                status="verified" if official else "partially_verified",
                evidence=[card.source],
            )
        return None

    def _derived_from_msp(self, value: float, context: "AgentContext") -> str | None:
        """Recognise the gap between a fetched mandi rate and the support price."""
        if not any(card_id.startswith("msp:") for card_id in context.used_cards):
            return None
        support = knowledge.msp_value(context.nlp.crop)
        if support is None:
            return None
        for record in context.prices:
            gap = abs(round(record.modal_price) - support)
            if abs(value - gap) <= 1.0:
                return (
                    f"Difference between the mandi rate at {record.market} "
                    f"(Rs {record.modal_price:.0f}) and the support price (Rs {support:.0f})"
                )
        return None

    def _derived_from_records(self, value: float, prices: list[PriceRecord]) -> str | None:
        """Recognise a figure computed from fetched records rather than quoted.

        Answers legitimately contain arithmetic over government data — the gap
        between two mandis, an average across them. Those values appear in no
        single record, so without this check the fact-checker would flag its own
        correct arithmetic as a hallucination and suppress the recommendation.
        """
        if not prices or value <= 0:
            return None

        modals = [r.modal_price for r in prices]

        average = sum(modals) / len(modals)
        if self._close(value, average):
            return f"Average modal price across {len(prices)} fetched mandi records"

        best, worst = max(modals), min(modals)
        if self._close(value, best - worst):
            return (
                f"Difference between the highest (Rs {best:.0f}) and lowest "
                f"(Rs {worst:.0f}) modal price in the fetched records"
            )

        # Any pairwise gap between two fetched records is equally traceable.
        for i, a in enumerate(modals):
            for b in modals[i + 1 :]:
                if self._close(value, abs(a - b)):
                    return (
                        f"Difference between two fetched mandi records "
                        f"(Rs {max(a, b):.0f} and Rs {min(a, b):.0f})"
                    )
        return None

    def run(self, context: AgentContext, generated_text: str = "") -> AgentContext:
        claims: list[FactCheckClaim] = []
        text = generated_text or context.narrative

        # --- price claims ---------------------------------------------------
        for value in amounts_in(text):
            from_card = self._from_knowledge(value, context)
            if from_card is not None:
                claims.append(from_card)
                continue

            match = self._price_is_grounded(value, context.prices)
            if match is not None:
                claims.append(
                    FactCheckClaim(
                        claim=f"Price of Rs {value:.0f} per quintal",
                        status="verified" if match.source == "agmarknet" else "partially_verified",
                        evidence=[
                            f"{match.market}, {match.district} on {match.arrival_date} "
                            f"(modal Rs {match.modal_price:.0f}, source: {match.source})"
                        ],
                    )
                )
                continue

            if context.trend and any(
                self._close(value, ema)
                for ema in (context.trend.ema_7, context.trend.ema_14, context.trend.ema_30)
            ):
                claims.append(
                    FactCheckClaim(
                        claim=f"Moving-average value of Rs {value:.0f} per quintal",
                        status="partially_verified",
                        evidence=["Derived from the EMA trend model, not a single mandi record"],
                    )
                )
                continue

            # A forecast value is a model output, not a government record. It
            # is traceable — to a named model with a measured error — so it is
            # partially verified rather than unsupported. Without this the
            # fact-checker deletes the forecast sentence it was just asked to
            # produce.
            forecast_match = self._from_forecast(value, context.forecast)
            if forecast_match is not None:
                claims.append(
                    FactCheckClaim(
                        claim=f"Forecast value of Rs {value:.0f} per quintal",
                        status="partially_verified",
                        evidence=[forecast_match],
                    )
                )
                continue

            derivation = (
                self._derived_from_msp(value, context)
                or self._derived_from_records(value, context.prices)
                or self._derived_from_net(value, context)
            )
            if derivation is not None:
                claims.append(
                    FactCheckClaim(
                        claim=f"Derived figure of Rs {value:.0f} per quintal",
                        status="partially_verified",
                        evidence=[derivation],
                    )
                )
            else:
                claims.append(
                    FactCheckClaim(
                        claim=f"Price of Rs {value:.0f} per quintal",
                        status="insufficient_evidence",
                        evidence=[],
                    )
                )

        # --- knowledge claims -----------------------------------------------
        # Each card the answer quoted is a claim in its own right, traceable to
        # the body that published it or the practice it summarises.
        for card_id in context.used_cards:
            card = knowledge.get(card_id)
            if card is None:
                continue
            claims.append(
                FactCheckClaim(
                    claim=knowledge.title(card_id, "en"),
                    status="verified" if card.authority == "official" else "partially_verified",
                    evidence=[card.source],
                )
            )

        # --- trend claim ----------------------------------------------------
        if context.trend is not None:
            claims.append(
                FactCheckClaim(
                    claim=f"Price trend is {context.trend.direction}",
                    status="partially_verified",
                    evidence=[
                        f"EMA-7 {context.trend.ema_7:.0f} / EMA-14 {context.trend.ema_14:.0f} / "
                        f"EMA-30 {context.trend.ema_30:.0f} over {context.trend.samples} days"
                    ],
                )
            )

        # --- recommendation claim -------------------------------------------
        if context.prediction is not None:
            # A recommendation is evidenced by whatever it was actually built
            # from. Price records alone are enough to justify a cross-mandi
            # call; demanding a trend as well would mark sound advice unsupported
            # on the intents that never compute one.
            evidence: list[str] = []
            if context.prices:
                evidence.append(
                    f"{len(context.prices)} mandi price records from {context.price_source}"
                )
            if context.trend is not None:
                evidence.append(
                    f"EMA trend model over {context.trend.samples} days "
                    f"(direction {context.trend.direction})"
                )
            claims.append(
                FactCheckClaim(
                    claim=f"Recommendation to {context.prediction.recommendation}",
                    status="partially_verified" if evidence else "insufficient_evidence",
                    evidence=evidence,
                )
            )

        context.claims = claims
        context.observe(
            self.name,
            f"Checked {len(claims)} claims: "
            f"{sum(1 for c in claims if c.status == 'verified')} verified, "
            f"{sum(1 for c in claims if c.status == 'partially_verified')} partially verified, "
            f"{sum(1 for c in claims if c.status == 'insufficient_evidence')} unsupported.",
        )
        return context

    @staticmethod
    def overall_status(claims: list[FactCheckClaim]) -> str:
        """Roll individual claim statuses up into the response-level status."""
        if not claims:
            return "insufficient_evidence"
        if any(c.status == "insufficient_evidence" for c in claims):
            return "insufficient_evidence"
        if all(c.status == "verified" for c in claims):
            return "verified"
        return "partially_verified"

    @staticmethod
    def _unsupported_values(claims: list[FactCheckClaim]) -> set[float]:
        values: set[float] = set()
        for claim in claims:
            if claim.status != "insufficient_evidence" or not claim.claim.startswith("Price of Rs"):
                continue
            match = re.search(r"Rs\s*([\d.]+)", claim.claim)
            if match:
                values.add(float(match.group(1).rstrip(".")))
        return values

    @classmethod
    def has_unverified(cls, text: str, claims: list[FactCheckClaim]) -> bool:
        """True when the text states a figure the fact-checker could not trace."""
        return bool(cls._unsupported_values(claims).intersection(amounts_in(text)))

    @classmethod
    def strip_unverified(cls, text: str, claims: list[FactCheckClaim]) -> str:
        """Remove sentences carrying prices that no source supports.

        This is the enforcement half of the hallucination-prevention design:
        the fact-checker does not merely label a bad number, it stops it from
        reaching the farmer.
        """
        bad_values = cls._unsupported_values(claims)
        if not bad_values:
            return text

        sentences = re.split(r"(?<=[.!?।])\s+", text)
        kept = [s for s in sentences if not bad_values.intersection(amounts_in(s))]
        return " ".join(kept).strip() or text


def hindi_crop_label(crop: str | None) -> str:
    """Devanagari label for a crop, falling back to the English name."""
    if not crop:
        return "फसल"
    return CROP_HINDI_LABEL.get(crop, crop)


__all__ = [
    "AgentContext",
    "amounts_in",
    "IntentDetectionAgent",
    "LocationResolutionAgent",
    "MandiIntelligenceAgent",
    "BuyerConnectAgent",
    "TavilySearchAgent",
    "ContextRetrievalAgent",
    "PricePredictionAgent",
    "PriceForecastingAgent",
    "WeatherImpactAgent",
    "ReasoningAgent",
    "SellDecisionAgent",
    "FactCheckAgent",
    "hindi_crop_label",
    "classify_intent",
]
