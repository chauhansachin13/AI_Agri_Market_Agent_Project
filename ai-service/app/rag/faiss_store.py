"""FAISS-backed vector store for the RAG pipeline (§4.5).

The index holds historical mandi price records, seasonal pattern summaries and
market news, each encoded to a 384-dimensional vector.  At query time the k
nearest documents (k=5 by default) are retrieved by cosine similarity and
injected into the prompt as source-attributed context, so the model reasons
about current prices against real historical precedent rather than its
parametric memory.

`faiss` is used when installed (`IndexFlatIP` over L2-normalised vectors gives
exact cosine search).  Otherwise an equivalent brute-force search runs in pure
Python — same ranking, slower on large corpora, which is acceptable at the
corpus sizes this service holds in memory.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import date

from ..config import get_settings
from .embeddings import cosine_similarity, get_encoder

logger = logging.getLogger(__name__)


@dataclass
class Document:
    """One retrievable unit of historical context."""

    text: str
    metadata: dict = field(default_factory=dict)

    @property
    def citation(self) -> str:
        """Source-attributed one-liner handed to the LLM and the fact-checker."""
        parts = [
            self.metadata.get("commodity"),
            self.metadata.get("market") or self.metadata.get("district"),
            self.metadata.get("arrival_date"),
        ]
        label = " / ".join(str(p) for p in parts if p)
        source = self.metadata.get("source", "corpus")
        return f"[{source}{': ' + label if label else ''}] {self.text}"


def _as_date(value: str) -> date:
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return date.min


@dataclass
class SearchHit:
    document: Document
    score: float


class VectorStore:
    """Dense retrieval index with an exact-search fallback."""

    def __init__(self) -> None:
        self._documents: list[Document] = []
        self._vectors: list[list[float]] = []
        self._faiss_index = None
        self._encoder = get_encoder()
        self._histories: set[tuple[str, str]] = set()
        # Document indices per commodity, and those about no single crop, so a
        # crop-anchored search scores only the documents it could return.
        self._by_commodity: dict[str, list[int]] = {}
        self._general: list[int] = []

    # --- construction -------------------------------------------------------

    def add(self, documents: list[Document]) -> None:
        if not documents:
            return
        vectors = self._encoder.encode([d.text for d in documents])
        for offset, document in enumerate(documents, start=len(self._documents)):
            commodity = document.metadata.get("commodity")
            if commodity:
                self._by_commodity.setdefault(commodity, []).append(offset)
            else:
                self._general.append(offset)
        self._documents.extend(documents)
        self._vectors.extend(vectors)
        self._faiss_index = None  # invalidate; rebuilt lazily on next search

    def _build_faiss(self):  # pragma: no cover - optional dependency
        try:
            import faiss  # type: ignore
            import numpy as np
        except Exception:
            return None
        if not self._vectors:
            return None
        matrix = np.asarray(self._vectors, dtype="float32")
        faiss.normalize_L2(matrix)
        index = faiss.IndexFlatIP(matrix.shape[1])
        index.add(matrix)
        return index

    # --- retrieval ----------------------------------------------------------

    def _dense_scores(self, query: str, pool: int) -> list[tuple[float, int]]:
        """(cosine, document index) for the ``pool`` nearest documents."""
        query_vector = self._encoder.encode_one(query)

        if self._faiss_index is None:
            self._faiss_index = self._build_faiss()

        if self._faiss_index is not None:  # pragma: no cover - optional dependency
            import faiss  # type: ignore
            import numpy as np

            probe = np.asarray([query_vector], dtype="float32")
            faiss.normalize_L2(probe)
            scores, indices = self._faiss_index.search(probe, pool)
            return [(float(score), int(idx)) for score, idx in zip(scores[0], indices[0]) if idx >= 0]

        return sorted(
            (
                (cosine_similarity(query_vector, vector), index)
                for index, vector in enumerate(self._vectors)
            ),
            reverse=True,
        )[:pool]

    def search(
        self,
        query: str,
        k: int | None = None,
        *,
        commodity: str | None = None,
        state: str | None = None,
        district: str | None = None,
        intent: str | None = None,
    ) -> list[SearchHit]:
        """The k most useful documents for a query about one crop and place.

        Dense similarity alone ranks by surface overlap, which for a short
        farmer question means "mentions Patna" beats "is about onions". When
        the parser has resolved the crop and place, retrieval therefore:

        1. drops passages about a *different* crop — they are not neutral
           padding but evidence about the wrong market;
        2. boosts price records from the asked district (then state), the
           most recent first, and the crop's seasonal note when the question
           is about direction or timing;
        3. keeps the result mixed — at most three price records, one seasonal
           note, the rest general market notes — so five near-identical daily
           records cannot crowd out the context that explains them.

        Without a crop or place it is plain dense retrieval, as before.
        """
        if not self._documents:
            return []

        k = min(k or get_settings().rag_top_k, len(self._documents))
        if not (commodity or state or district):
            return [
                SearchHit(document=self._documents[i], score=score)
                for score, i in self._dense_scores(query, k)
            ]

        if commodity:
            query_vector = self._encoder.encode_one(query)
            pool = self._general + self._by_commodity.get(commodity, [])
            candidates = [(cosine_similarity(query_vector, self._vectors[i]), i) for i in pool]
        else:
            candidates = self._dense_scores(query, len(self._documents))
        newest: dict[tuple, str] = {}
        for _, index in candidates:
            meta = self._documents[index].metadata
            if meta.get("type") == "price_record":
                key = (meta.get("commodity"), meta.get("district"))
                if meta.get("arrival_date", "") > newest.get(key, ""):
                    newest[key] = meta.get("arrival_date", "")

        ranked: list[tuple[float, int]] = []
        for score, index in candidates:
            meta = self._documents[index].metadata
            kind = meta.get("type")
            doc_crop = meta.get("commodity")
            if commodity and doc_crop and doc_crop != commodity:
                continue
            boost = 0.0
            if kind == "price_record":
                if district and meta.get("district") == district:
                    boost += 0.20
                elif state and meta.get("state") == state:
                    boost += 0.10
                elif state or district:
                    boost -= 0.10  # another state's mandi is weak evidence here
                latest = newest.get((doc_crop, meta.get("district")))
                if latest and meta.get("arrival_date"):
                    age = (_as_date(latest) - _as_date(meta["arrival_date"])).days
                    boost += 0.05 * max(0.0, 1.0 - age / 30.0)
            elif kind == "seasonal_summary" and commodity:
                boost += 0.30 if intent in ("trend_analysis", "sell_advice") else 0.15
            ranked.append((score + boost, index))
        ranked.sort(reverse=True)

        quotas = {"price_record": 3, "seasonal_summary": 1}
        taken: dict[str, int] = {}
        hits: list[SearchHit] = []
        for score, index in ranked:
            kind = self._documents[index].metadata.get("type", "")
            if taken.get(kind, 0) >= quotas.get(kind, k):
                continue
            taken[kind] = taken.get(kind, 0) + 1
            hits.append(SearchHit(document=self._documents[index], score=score))
            if len(hits) == k:
                break
        return hits

    def ensure_history(self, commodity: str, state: str | None, district: str) -> int:
        """Index a crop's recent price history for a district the corpus lacks.

        The default corpus covers a handful of districts. A question about
        Nashik onions should be answered from Nashik's history, so the first
        query for a (crop, district) pair indexes its last 30 days. Returns
        the number of documents added.
        """
        key = (commodity, district)
        if key in self._histories:
            return 0
        self._histories.add(key)
        if any(
            self._documents[i].metadata.get("district") == district
            for i in self._by_commodity.get(commodity, [])
        ):
            return 0
        from ..data import agmarknet_gov
        from .corpus import DEFAULT_HISTORY_DAYS, price_documents

        records = agmarknet_gov.fetch_price_history(
            commodity=commodity, state=state, district=district, days=DEFAULT_HISTORY_DAYS
        )
        documents = price_documents(records)
        self.add(documents)
        return len(documents)

    # --- persistence --------------------------------------------------------

    def save(self, path=None) -> None:
        settings = get_settings()
        path = path or settings.corpus_path
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = [{"text": d.text, "metadata": d.metadata} for d in self._documents]
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def load(self, path=None) -> int:
        settings = get_settings()
        path = path or settings.corpus_path
        if not path.exists():
            return 0
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.add([Document(text=item["text"], metadata=item.get("metadata", {})) for item in payload])
        return len(payload)

    def __len__(self) -> int:
        return len(self._documents)

    @property
    def encoder_name(self) -> str:
        return self._encoder.name


_store: VectorStore | None = None


def get_store() -> VectorStore:
    """Return the process-wide store, building the corpus on first access."""
    global _store
    if _store is not None:
        return _store

    _store = VectorStore()
    loaded = _store.load()
    if loaded == 0:
        from .corpus import build_default_corpus

        documents = build_default_corpus()
        _store.add(documents)
        logger.info("Built default RAG corpus: %d documents", len(documents))
    else:
        logger.info("Loaded RAG corpus from disk: %d documents", loaded)

    return _store


def reset_store() -> None:
    """Drop the cached store — used by the test suite."""
    global _store
    _store = None
