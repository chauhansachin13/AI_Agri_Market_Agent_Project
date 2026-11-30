"""Corpus construction for the RAG index (§4.5).

Three document classes are indexed, matching the report:

  1. historical daily mandi price records,
  2. seasonal price-pattern summaries per crop,
  3. agricultural market notes (support prices, storage, charges, selling).

Price records are written here, one sentence per district per day. The other
two come from the knowledge base (`knowledge`), where each is a card that can
be rendered in every supported language and carries its own source.
"""

from __future__ import annotations

from datetime import date

from ..data.sample_dataset import synthesize_price_series
from ..nlp.crops import label as crop_label
from ..nlp.lexicon import CROP_HINDI_LABEL
from ..schemas import PriceRecord
from . import knowledge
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

    documents.extend(knowledge.documents(reference_date))
    return documents
