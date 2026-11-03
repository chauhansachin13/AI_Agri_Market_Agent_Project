"""Corpus construction for the RAG index (§4.5).

Three document classes are indexed, matching the report:

  1. historical daily mandi price records,
  2. seasonal price-pattern summaries per crop,
  3. agricultural market notes (arrival, storage and transport context).

Each document is written as a short natural-language sentence carrying its own
source attribution, so a retrieved passage is directly quotable as evidence by
the fact-check agent.
"""

from __future__ import annotations

from datetime import date

from ..data.sample_dataset import CROP_BASELINES, synthesize_price_series
from ..nlp.crops import label as crop_label
from ..nlp.lexicon import CROP_HINDI_LABEL
from ..schemas import PriceRecord
from .faiss_store import Document

# Kept modest so the default corpus builds in well under a second; the
# deployment corpus described in the report is loaded from disk instead.
DEFAULT_HISTORY_DAYS = 30
DEFAULT_CROPS = ["Tomato", "Onion", "Wheat", "Potato", "Rice"]
DEFAULT_LOCATIONS = [
    ("Bihar", "Patna"),
    ("Bihar", "Muzaffarpur"),
    ("Bihar", "Gaya"),
    ("Uttar Pradesh", "Lucknow"),
    ("Madhya Pradesh", "Indore"),
]

SEASONAL_NOTES: dict[str, str] = {
    "Tomato": (
        "Tomato prices in the Hindi belt peak in June-July when summer crop "
        "arrivals thin out, and fall sharply from November as the winter crop "
        "reaches mandis. Short shelf life makes prices volatile week to week."
    ),
    "Onion": (
        "Onion prices typically rise between August and October as stored rabi "
        "stock depletes, and soften from December with kharif arrivals. Storage "
        "losses and export policy changes drive most large swings."
    ),
    "Wheat": (
        "Wheat prices are anchored by the Minimum Support Price and stay stable "
        "through the April-June procurement window, drifting upward in the lean "
        "months from October to February."
    ),
    "Potato": (
        "Potato prices bottom out during the February-March harvest glut and "
        "climb through the monsoon as cold-storage stock is released. Storage "
        "capacity in a district strongly affects the local price floor."
    ),
    "Rice": (
        "Rice prices track paddy: they firm up during October-December kharif "
        "arrivals and hold steady afterwards, largely following the procurement "
        "price and the milling demand from local rice mills."
    ),
    "Paddy(Dhan)(Common)": (
        "Kharif paddy arrives from October to December, when government "
        "procurement at the Minimum Support Price sets the floor in states with "
        "strong procurement such as Punjab, Haryana, Chhattisgarh and Odisha. "
        "Where procurement is thin, mandi prices often trade below MSP at the "
        "peak of arrivals and recover in the lean months."
    ),
    "Maize": (
        "Kharif maize arrives from September to November and rabi maize, notably "
        "in Bihar, from March to May. Demand from poultry feed and ethanol "
        "distilleries supports prices; arrival peaks bring short-lived dips."
    ),
    "Bajra(Pearl Millet/Cumbu)": (
        "Bajra is a kharif crop harvested from September to November, mainly in "
        "Rajasthan, Uttar Pradesh, Haryana and Gujarat. Prices are lowest at "
        "harvest and follow MSP procurement and feed demand."
    ),
    "Jowar(Sorghum)": (
        "Kharif jowar arrives in October-November and the rabi crop of Maharashtra "
        "and Karnataka in February-April. Rabi jowar is preferred for food and "
        "usually commands a premium."
    ),
    "Bengal Gram (Gram)(Whole)": (
        "Chana is a rabi crop harvested from February to April. Heavy arrivals in "
        "March-April in Madhya Pradesh, Rajasthan and Maharashtra put prices at "
        "their seasonal low, with procurement at MSP as support; prices usually "
        "rise through the monsoon as stocks are drawn down."
    ),
    "Arhar (Tur/Red Gram)(Whole)": (
        "Arhar (tur) is harvested from December to February in Maharashtra, "
        "Karnataka and Madhya Pradesh, so prices are weakest from January to March. "
        "Import policy for pulses strongly affects prices, which tend to rise in "
        "the lean months before the next harvest."
    ),
    "Green Gram (Moong)(Whole)": (
        "Kharif moong arrives in September-October and the smaller summer crop in "
        "May-June. Rajasthan is the largest producer; prices dip at harvest and "
        "depend on MSP procurement and import quotas."
    ),
    "Black Gram (Urd Beans)(Whole)": (
        "Urad arrives mainly from September to November from the kharif crop of "
        "Madhya Pradesh, Uttar Pradesh and Maharashtra, with a smaller rabi crop in "
        "Andhra Pradesh and Tamil Nadu. Prices fall at harvest and are sensitive to "
        "imports from Myanmar."
    ),
    "Lentil (Masur)(Whole)": (
        "Masur is a rabi pulse harvested in February-March, mainly in Madhya "
        "Pradesh, Uttar Pradesh and Bihar. Prices are lowest at harvest and are "
        "strongly influenced by imports from Canada and Australia."
    ),
    "Mustard": (
        "Mustard is harvested in February-March and arrivals peak from March to May "
        "in Rajasthan, Haryana, Madhya Pradesh and Uttar Pradesh, when prices are "
        "seasonally weakest. Procurement at MSP and edible-oil import duties are "
        "the main price drivers; prices typically firm up from July onwards."
    ),
    "Soyabean": (
        "Soyabean is harvested in September-October in Madhya Pradesh, Maharashtra "
        "and Rajasthan, and arrivals peak in October-November, usually the seasonal "
        "low. Prices follow soymeal export demand and edible-oil import duties and "
        "tend to recover after the arrival peak."
    ),
    "Groundnut": (
        "Kharif groundnut arrives from October to December, chiefly from Saurashtra "
        "in Gujarat, Rajasthan and Andhra Pradesh. Prices are lowest during the "
        "arrival peak and are driven by edible-oil prices and export demand."
    ),
    "Cotton": (
        "Cotton (kapas) arrivals begin in October and peak from November to January "
        "in Gujarat, Maharashtra and Telangana. Prices track the international "
        "cotton market and MSP operations, and usually firm up after the arrival "
        "peak as ginning demand continues."
    ),
    "Jute": (
        "Raw jute is harvested from July to September in West Bengal, Bihar and "
        "Assam, and arrivals peak from August to October. Purchases at MSP and "
        "demand from jute mills for sacking set the price."
    ),
    "Sugarcane": (
        "Sugarcane is not freely priced like other mandi crops: mills pay the Fair "
        "and Remunerative Price set by the Centre, or a higher State Advised Price "
        "in states such as Uttar Pradesh. The crushing season runs from about "
        "October to April."
    ),
    "Turmeric": (
        "Turmeric is harvested from January to April; Erode, Sangli, Nizamabad and "
        "Warangal are the main markets. Fresh arrivals in February-April pressure "
        "prices, and the stock carried over from the previous year strongly "
        "affects the season's price."
    ),
    "Dry Chillies": (
        "Dry chilli arrivals run from January to April, with Guntur in Andhra "
        "Pradesh the largest market. Prices react to export demand and to "
        "cold-storage stocks, and often firm up after the arrival peak."
    ),
    "Cumin Seed(Jeera)": (
        "Cumin is a rabi crop of Gujarat and Rajasthan harvested in February-March, "
        "with Unjha the benchmark market. Prices are volatile and depend heavily on "
        "the size of the crop and export demand."
    ),
    "Garlic": (
        "Garlic is harvested in March-April in Madhya Pradesh and Rajasthan, where "
        "Mandsaur and Neemuch are leading markets. Prices are lowest at harvest and "
        "can swing sharply over the year as stored stock is released."
    ),
    "Ginger(Green)": (
        "Fresh ginger is harvested from December to March, and prices swing widely "
        "from year to year with acreage and stocks."
    ),
    "Green Chilli": (
        "Green chilli prices are highly volatile: they rise in summer and when "
        "monsoon rain disrupts supply, and fall during peak winter arrivals."
    ),
    "Cauliflower": (
        "Cauliflower is cheapest during the winter glut from November to February, "
        "when arrivals in north India are heaviest, and costliest in the summer "
        "and monsoon months."
    ),
    "Cabbage": (
        "Cabbage, like cauliflower, is cheapest in the winter months of peak "
        "arrivals and dearer from April to September."
    ),
    "Brinjal": (
        "Brinjal arrives through most of the year; prices fall during peak winter "
        "supply and rise when monsoon rains disrupt harvesting and transport."
    ),
    "Peas Wet": (
        "Green peas are a winter vegetable, cheapest from December to February when "
        "arrivals peak in north India."
    ),
    "Banana": (
        "Banana arrives throughout the year, with Jalgaon in Maharashtra, Andhra "
        "Pradesh, Tamil Nadu and Gujarat the major sources. Prices rise in the "
        "festival season and the summer months, when demand peaks."
    ),
    "Apple": (
        "Indian apples come from Himachal Pradesh and Jammu and Kashmir and are "
        "harvested from July to October. Prices are lowest in the peak harvest "
        "months and rise as cold-stored fruit is released over winter and spring."
    ),
    "Mango": (
        "Mango arrives from March in the south and runs to July-August in the "
        "north; prices fall as the main varieties reach peak arrivals in May-June."
    ),
    "Grapes": (
        "Table grapes from Nashik and Sangli arrive from January to April, with "
        "prices lowest at the March-April peak; export demand sets the price for "
        "the best lots."
    ),
    "Pomegranate": (
        "Pomegranate, grown mainly around Solapur, Nashik and Ahilyanagar in "
        "Maharashtra, arrives over two main seasons; prices depend heavily on fruit "
        "quality and export demand."
    ),
    "Orange": (
        "Nagpur oranges arrive in two flushes, the ambia crop from October to "
        "December and the mrig crop from February to April; prices fall during "
        "peak arrivals."
    ),
    "Coconut": (
        "Coconut arrives year-round from Kerala, Tamil Nadu and Karnataka, and its "
        "price moves with copra and coconut-oil prices."
    ),
    "Copra": (
        "Copra prices follow coconut oil and are supported by MSP procurement for "
        "milling and ball copra; they fall in peak harvest months and firm up when "
        "supply tightens."
    ),
}

MARKET_NOTES: list[str] = [
    "Modal price is the price at which most transactions in a mandi took place "
    "on the arrival day; it is a better guide for a farmer than the maximum "
    "price, which usually reflects a small premium-grade lot.",
    "A wide gap between the minimum and maximum price in a mandi on the same day "
    "usually indicates mixed produce quality rather than a genuine price rise.",
    "Transport cost between districts in the Hindi belt runs roughly 40 to 90 "
    "rupees per quintal for distances under 150 km, so a price gap smaller than "
    "that between two mandis is rarely worth travelling for.",
    "Arrival volumes and prices move inversely: a sudden jump in arrivals at a "
    "mandi is usually followed by a softening of the modal price within days.",
    "Agmarknet publishes prices per quintal. One quintal is 100 kg, and one ton "
    "is 10 quintals.",
    "Prices reported on Agmarknet can lag by 24 to 48 hours in some states, so a "
    "quoted price should be read as the most recent reported arrival, not "
    "necessarily today's spot rate.",
    "The Minimum Support Price is announced by the Government of India for 22 "
    "crops before each sowing season. It is the price at which the government "
    "procures, not a guarantee of the mandi rate, which can fall below MSP where "
    "procurement is limited.",
    "eNAM, the National Agriculture Market, links APMC mandis on one online "
    "platform, so traders in other markets can bid for a farmer's lot.",
    "Cold storage lets potato and onion farmers hold produce through the "
    "post-harvest glut; the storage charge and the weight lost in storage should "
    "be weighed against the price rise expected.",
    "Grading and drying produce to fair average quality before bringing it to the "
    "mandi usually earns a better price than selling ungraded or damp produce.",
    "Commission agents and mandi fees take a share of the sale in many states, so "
    "what a farmer takes home is the modal price less these charges and transport.",
    "Heavy rain or a heat wave in a producing region can raise the price of "
    "perishable vegetables within days by disrupting harvest and transport.",
]


def _price_document(record: PriceRecord) -> Document:
    hindi = CROP_HINDI_LABEL.get(record.commodity, record.commodity)
    text = (
        f"On {record.arrival_date}, {crop_label(record.commodity)} ({hindi}) traded at "
        f"{record.market} mandi in {record.district}, {record.state} with a modal "
        f"price of Rs {record.modal_price:.0f} per quintal "
        f"(range Rs {record.min_price:.0f} to Rs {record.max_price:.0f})."
    )
    return Document(
        text=text,
        metadata={
            "type": "price_record",
            "commodity": record.commodity,
            "state": record.state,
            "district": record.district,
            "market": record.market,
            "arrival_date": record.arrival_date,
            "modal_price": record.modal_price,
            "source": record.source,
        },
    )


def price_documents(records: list[PriceRecord]) -> list[Document]:
    """One document per day per district: the best-price market.

    That keeps the index informative without flooding it with near-duplicates.
    """
    by_day: dict[tuple[str, str], PriceRecord] = {}
    for record in records:
        key = (record.district, record.arrival_date)
        current = by_day.get(key)
        if current is None or record.modal_price > current.modal_price:
            by_day[key] = record
    return [_price_document(r) for r in by_day.values()]


def _seasonal_documents() -> list[Document]:
    documents: list[Document] = []
    for crop, note in SEASONAL_NOTES.items():
        base, swing = CROP_BASELINES.get(crop, (0.0, 0.0))
        text = (
            f"{crop_label(crop)} seasonal pattern: {note} Typical modal price is "
            f"around Rs {base:.0f} per quintal with an annual swing of about "
            f"{swing * 100:.0f} percent."
        )
        documents.append(
            Document(
                text=text,
                metadata={"type": "seasonal_summary", "commodity": crop, "source": "corpus"},
            )
        )
    return documents


def _market_note_documents() -> list[Document]:
    return [
        Document(text=note, metadata={"type": "market_note", "source": "corpus"})
        for note in MARKET_NOTES
    ]


def build_default_corpus(
    crops: list[str] | None = None,
    days: int = DEFAULT_HISTORY_DAYS,
    reference_date: date | None = None,
) -> list[Document]:
    """Assemble the default in-memory corpus."""
    crops = crops or DEFAULT_CROPS
    documents: list[Document] = []

    for state, district in DEFAULT_LOCATIONS:
        for crop in crops:
            records = synthesize_price_series(
                commodity=crop,
                state=state,
                district=district,
                days=days,
                reference_date=reference_date,
            )
            documents.extend(price_documents(records))

    documents.extend(_seasonal_documents())
    documents.extend(_market_note_documents())
    return documents
