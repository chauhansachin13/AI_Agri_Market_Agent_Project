"""Pydantic contracts shared by the FastAPI layer and the agent pipeline.

The response schema mirrors Section 4.7 of the report verbatim, so a client
written against the thesis specification will deserialise it unchanged.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Intent = Literal["price_query", "buyer_search", "sell_advice", "trend_analysis"]
TrendDirection = Literal["upward", "downward", "stable"]
Recommendation = Literal["SELL", "WAIT"]
FactCheckStatus = Literal["verified", "partially_verified", "insufficient_evidence"]

# Section 6.3 expands beyond Hindi and English to the regional languages the
# report identifies as excluded: Bhojpuri, Maithili, Marathi, Bengali, Tamil.
Language = Literal["hi", "en", "bho", "mai", "mr", "bn", "ta"]

# How a question was answered. "market" is the Section 4.7 answer built from
# live prices; the others exist so the system never dresses up a question it
# cannot answer as a price quote.
AnswerMode = Literal["market", "knowledge", "overview", "clarify", "help"]

SupplyRisk = Literal["disruption", "surplus", "normal"]
PricePressure = Literal["upward", "downward", "neutral"]


class GeoPoint(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)


class ConversationContext(BaseModel):
    """What the previous answer in this conversation was about.

    Sent back by the client so a follow-up can leave things unsaid: after
    "onion price in Nashik", "should I sell?" is about Nashik onions. Each
    field only fills a gap — anything the new question names itself wins.
    """

    model_config = ConfigDict(extra="ignore")

    crop: str | None = None
    state: str | None = None
    district: str | None = None
    intent: Intent | None = None


class HomePlace(BaseModel):
    """Where the farmer farms, as the client knows it: the saved profile, else
    the app's default place. Used only when the question, a pincode, GPS and
    the IP address give no place at all."""

    model_config = ConfigDict(extra="ignore")

    state: str | None = Field(None, max_length=60)
    district: str | None = Field(None, max_length=60)


class QueryRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    query: str = Field(..., min_length=1, max_length=1000)
    coordinates: GeoPoint | None = None
    ip_address: str | None = None
    pincode: str | None = None
    session_id: str | None = None
    language_override: Language | None = None
    # Sent by the client per request and never persisted here, which is what
    # keeps personalisation local (§6.3).
    profile: FarmerProfileInput | None = None
    context: ConversationContext | None = None
    home: HomePlace | None = None


class PriceRecord(BaseModel):
    """A normalised Agmarknet daily-price record (Section 4.4.1)."""

    state: str
    district: str
    market: str
    commodity: str
    variety: str = "Other"
    grade: str = "FAQ"
    arrival_date: str
    min_price: float
    max_price: float
    modal_price: float
    price_range: float = 0.0
    source: str = "agmarknet"

    def model_post_init(self, __context: Any) -> None:  # noqa: D105
        object.__setattr__(self, "price_range", round(self.max_price - self.min_price, 2))


class BuyerRecord(BaseModel):
    """An eNAM APMC / buyer contact record (Section 4.4.2)."""

    apmc_name: str
    state: str
    district: str
    address: str = ""
    contact: str = ""
    trading_hours: str = ""
    commodities: list[str] = Field(default_factory=list)
    source: str = "enam"


class TrendAnalysis(BaseModel):
    direction: TrendDirection
    ema_7: float
    ema_14: float
    ema_30: float
    volatility: float = 0.0
    confidence: float = Field(0.0, ge=0.0, le=1.0)
    samples: int = 0


class Prediction(BaseModel):
    recommendation: Recommendation
    confidence: float = Field(..., ge=0.0, le=1.0)
    reason: str


class FactCheckClaim(BaseModel):
    claim: str
    status: FactCheckStatus
    evidence: list[str] = Field(default_factory=list)


class ForecastPointModel(BaseModel):
    """One step of a trained multi-step price forecast (§6.3)."""

    horizon: int
    value: float
    lower: float
    upper: float


class PriceForecast(BaseModel):
    """Trained forecast, reported with the evidence for trusting it."""

    model_config = ConfigDict(protected_namespaces=())

    model_name: str
    points: list[ForecastPointModel] = Field(default_factory=list)
    horizon_days: int = 0
    expected_change_pct: float | None = None
    mape: float | None = None
    baseline_mape: float | None = None
    beats_baseline: bool | None = None
    trained_on: int = 0
    confidence: float = Field(0.0, ge=0.0, le=1.0)
    notes: list[str] = Field(default_factory=list)


class WeatherDay(BaseModel):
    day: str
    rainfall_mm: float
    max_temp_c: float
    min_temp_c: float


class WeatherSignal(BaseModel):
    """Weather outlook and its implication for mandi supply (§6.3)."""

    district: str | None = None
    state: str | None = None
    source: str
    live: bool
    days: list[WeatherDay] = Field(default_factory=list)
    total_rain_mm: float = 0.0
    heavy_rain_days: int = 0
    wet_days: int = 0
    heat_stress_days: int = 0
    supply_risk: SupplyRisk = "normal"
    price_pressure: PricePressure = "neutral"
    confidence: float = Field(0.0, ge=0.0, le=1.0)
    summary: str = ""
    summary_hi: str = ""


class NetRealisationRow(BaseModel):
    """What a farmer actually takes home from one mandi, after the journey."""

    market: str
    district: str
    gross_price: float
    distance_km: float
    transport_cost: float
    net_price: float


class PersonalisationNote(BaseModel):
    """How the recommendation was adjusted for this farmer, and why (§6.3)."""

    applied: bool = False
    threshold_shift: float = 0.0
    reasons: list[str] = Field(default_factory=list)


class FarmerProfileInput(BaseModel):
    """The profile a client may send. Nothing here is stored by the service."""

    model_config = ConfigDict(extra="ignore")

    farmer_id: str | None = None
    risk_tolerance: Literal["cautious", "balanced", "patient"] = "balanced"
    has_storage: bool = False
    crops: list[str] = Field(default_factory=list)
    outcomes: list[bool] = Field(default_factory=list)
    typical_quantity_quintal: float | None = None


class LocationContext(BaseModel):
    state: str | None = None
    district: str | None = None
    pincode: str | None = None
    resolved_by: str = "unresolved"
    confidence: float = 0.0


class NLPResult(BaseModel):
    language: Language
    intent: Intent
    intent_confidence: float = Field(0.0, ge=0.0, le=1.0)
    # The knowledge topic the question is about — "msp", "season", "storage" —
    # or None for a plain market question.
    topic: str | None = None
    crop: str | None = None
    crop_hindi: str | None = None
    quantity_value: float | None = None
    quantity_unit: str | None = None
    location: LocationContext = Field(default_factory=LocationContext)


class AnswerPart(BaseModel):
    """One sentence of the answer and what it is, so a client can lay it out."""

    kind: str
    text: str


class Source(BaseModel):
    """A passage the answer rests on, in the answer's language where one exists."""

    id: str
    kind: str                 # "msp" | "season" | "guide" | "price" | "weather"
    title: str
    text: str = ""
    source: str = ""
    url: str | None = None
    authority: str = "reference"   # "official" | "reference" | "estimate"


class FollowUp(BaseModel):
    """A next question worth asking, phrased so that it can be sent as it is."""

    kind: str
    label: str
    query: str


class CropOption(BaseModel):
    commodity: str
    label: str


class Clarification(BaseModel):
    """What the question left out, and choices that would complete it."""

    need: Literal["crop", "place"] = "crop"
    options: list[CropOption] = Field(default_factory=list)


class AgentResponse(BaseModel):
    """The standardised bilingual response object of Section 4.7."""

    intent: Intent
    crop: str | None
    location: str
    live_mandi_prices: list[PriceRecord] = Field(default_factory=list)
    buyers: list[BuyerRecord] = Field(default_factory=list)
    best_mandi: str | None = None
    trend_analysis: TrendAnalysis | None = None
    forecast: PriceForecast | None = None
    weather: WeatherSignal | None = None
    prediction: Prediction | None = None
    net_realisations: list[NetRealisationRow] = Field(default_factory=list)
    personalisation: PersonalisationNote | None = None
    confidence_score: float = Field(0.0, ge=0.0, le=1.0)
    fact_check_status: FactCheckStatus = "insufficient_evidence"
    fact_check_claims: list[FactCheckClaim] = Field(default_factory=list)
    english_answer: str = ""
    hindi_answer: str = ""
    # Section 6.3: the answer in the farmer's own language, which may be neither
    # Hindi nor English. The two fields above are retained so existing clients
    # written against the Section 4.7 schema keep working unchanged.
    answer: str = ""
    answer_language: Language = "hi"
    answers: dict[str, str] = Field(default_factory=dict)
    reasoning_steps: list[str] = Field(default_factory=list)
    retrieved_context: list[str] = Field(default_factory=list)
    search_snippets: list[str] = Field(default_factory=list)
    elapsed_ms: int = 0
    degraded: bool = False
    # Retrieval-augmented answering. None of these replace a Section 4.7
    # field; a client that ignores them sees the same response as before.
    answer_mode: AnswerMode = "market"
    topic: str | None = None
    state: str | None = None
    district: str | None = None
    answer_parts: list[AnswerPart] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    follow_ups: list[FollowUp] = Field(default_factory=list)
    clarification: Clarification | None = None


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    version: str
    llm_enabled: bool
    tavily_enabled: bool
    agmarknet_live: bool
    # A live price call or check failed, so the bundled dataset is answering
    # until a later check gets through (agmarknet_state "down").
    agmarknet_paused: bool = False
    # Whether data.gov.in answers from this server: "off" (no key, or offline
    # mode), "unknown" (not checked yet), "up" or "down".
    agmarknet_state: Literal["off", "unknown", "up", "down"] = "off"
    # 0 until the retrieval index, built in the background at start-up, is ready.
    vector_documents: int
    rag_ready: bool = False
    # DATABASE_URL is set. Whether it is reachable, and what it holds, is
    # GET /data/status: the health probe stays free of database calls.
    price_store: bool = False
