"""Vector Tool — retrieval over price history and the knowledge base (§4.5)."""

from __future__ import annotations

from ..config import get_settings
from ..nlp.crops import label as crop_label
from ..nlp.lexicon import STATE_DISTRICTS
from ..nlp.textnorm import normalise, without_spans
from ..rag.faiss_store import KNOWLEDGE_TYPES, get_store
from .base import Tool, ToolResult

# What each kind of question needs from the price history, in its words.
INTENT_HINTS: dict[str, str] = {
    "price_query": "modal price mandi rate per quintal",
    "sell_advice": "sell or wait seasonal pattern price rise fall storage",
    "trend_analysis": "seasonal pattern price trend rise fall months",
    "buyer_search": "mandi buyers traders market commission",
}


def _split_location(location: str | None) -> tuple[str | None, str | None]:
    """(state, district) from a "District, State" or "State" label."""
    if not location:
        return None, None
    parts = [part.strip() for part in location.split(",") if part.strip()]
    if len(parts) >= 2 and parts[-1] in STATE_DISTRICTS:
        district = parts[0] if parts[0] in STATE_DISTRICTS[parts[-1]] else None
        return parts[-1], district
    if parts and parts[0] in STATE_DISTRICTS:
        return parts[0], None
    return None, None


def question_only(query: str) -> str:
    """The question with its crop and place names taken out.

    The parser has already resolved those, and every card retrieval considers
    is about that crop. Left in, the crop's name would rank a card by how
    often it repeats the name rather than by what it says — the seasonal card
    for onion above the guide to storing them.
    """
    from ..nlp.entities import crop_matches
    from ..nlp.location import place_spans

    norm = normalise(query)
    spans = [(match.start, match.end) for match in crop_matches(query)]
    spans += place_spans(norm, raw=query)
    return without_spans(query, spans) or query


def retrieve_context(
    query: str,
    crop: str | None = None,
    location: str | None = None,
    k: int | None = None,
    intent: str | None = None,
    topic: str | None = None,
) -> ToolResult:
    """Retrieve the passages most useful for a question about a crop and place."""
    settings = get_settings()
    k = k or settings.rag_top_k
    state, district = _split_location(location)

    # Price records are English; a Hindi or Tamil question shares almost no
    # characters with them. The probe therefore restates what the parser found
    # — the crop's English name, the place, and what kind of answer is wanted
    # — alongside the question itself. Knowledge cards are written in every
    # language, so they are ranked on the question as the farmer asked it.
    probe = " ".join(
        part for part in (query, crop_label(crop) if crop else None, crop, location,
                          INTENT_HINTS.get(intent or ""))
        if part
    )

    store = get_store()
    if crop and (district or state):
        # A state-only question is answered from the state's largest market,
        # the same district the mandi tool samples first.
        store.ensure_history(crop, state, district or STATE_DISTRICTS[state][0])
    hits = store.search(
        probe, k=k, commodity=crop, state=state, district=district, intent=intent,
        topic=topic, knowledge_query=question_only(query),
    )

    if not hits:
        return ToolResult(
            ok=False,
            data={"citations": [], "hits": [], "cards": [], "encoder": store.encoder_name},
            summary="Nothing in the index is relevant to this question.",
            source="faiss",
            error="no_relevant_passage",
        )

    citations = [hit.document.citation for hit in hits]
    lines = [f"Retrieved {len(hits)} passages:"]
    lines += [f"  ({hit.score:.3f}) {hit.document.citation}" for hit in hits]

    return ToolResult(
        ok=True,
        data={
            "citations": citations,
            "hits": [
                {
                    "text": hit.document.text,
                    "metadata": hit.document.metadata,
                    "score": round(hit.score, 4),
                    "coverage": round(hit.coverage, 4),
                    "matched": hit.matched,
                }
                for hit in hits
            ],
            # The knowledge cards among them, by id, best first.
            "cards": [
                hit.document.metadata["id"] for hit in hits
                if hit.document.kind in KNOWLEDGE_TYPES and hit.document.metadata.get("id")
            ],
            "encoder": store.encoder_name,
        },
        summary="\n".join(lines),
        source="faiss",
        degraded=not store.encoder_name.startswith("sentence-transformers"),
    )


TOOL = Tool(
    name="historical_context",
    description=(
        "Search the index of historical mandi price records, announced support "
        "prices, seasonal price patterns and market guides for passages relevant "
        "to the query. Use this to reason about whether a current price is high "
        "or low relative to precedent, and to answer questions about MSP, "
        "seasons, storage and how the mandi works. Each passage carries its own "
        "source attribution."
    ),
    func=retrieve_context,
    args_schema={
        "query": "Natural language query text",
        "crop": "Crop name to anchor retrieval",
        "location": "District or state to anchor retrieval",
        "k": "Number of passages to retrieve (integer, default 5)",
        "intent": "price_query, sell_advice, trend_analysis or buyer_search (optional)",
        "topic": "Knowledge topic, e.g. msp, season, storage (optional)",
    },
)
