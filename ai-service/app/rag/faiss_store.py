"""The retrieval index of the RAG pipeline (§4.5).

The index holds two kinds of passage:

* **price history** — one sentence per district per day, from Agmarknet;
* **knowledge cards** — support prices, seasonal patterns and market guides
  (`knowledge`), each written in all seven languages.

They answer different needs, so they are ranked differently. A price record is
useful when it is about the asked crop, from the asked district, and recent;
that is metadata, and the ranking uses it directly. A knowledge card is useful
when it is about what the question asks, which has to be read from the words:
cards are ranked by a hybrid of BM25 (`lexical`) and dense cosine similarity,
with the topic the parser detected as a strong prior.

`faiss` is used for the dense half when installed (`IndexFlatIP` over
L2-normalised vectors gives exact cosine search). Otherwise an equivalent
brute-force search runs in pure Python — same ranking, slower on large
corpora, which is acceptable at the corpus sizes this service holds in memory.
"""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass, field
from datetime import date

from ..config import get_settings
from ..nlp.crops import BY_COMMODITY
from .embeddings import cosine_similarity, get_encoder
from .lexical import LexicalIndex

logger = logging.getLogger(__name__)

KNOWLEDGE_TYPES = frozenset({"msp", "seasonal_summary", "market_note"})

# How the two halves of the hybrid score are weighed, chosen on the
# development set (`eval/rag_eval.py` prints each half on its own). Lexical
# evidence leads: with the dependency-free hashing encoder the dense half is a
# character n-gram overlap, a tie-breaker rather than a judge of meaning.
LEXICAL_WEIGHT = 0.85
# Among cards of the same standing, one written for the asked crop beats one
# for its group, which beats one for every crop.
CROP_BOOST = 0.15
GROUP_BOOST = 0.05
# A guide enters the context only if it shares this much of the question's
# weight in words. Below it the passage is padding, and padding is what a
# language model quotes when it has nothing better.
GUIDE_FLOOR = 0.34


@dataclass
class Document:
    """One retrievable unit of context."""

    text: str
    metadata: dict = field(default_factory=dict)
    # The same passage in other languages, keyed by language code. Knowledge
    # cards carry all seven; a price record is written once, in English.
    texts: dict[str, str] = field(default_factory=dict)

    def in_language(self, language: str) -> str:
        return self.texts.get(language) or self.text

    @property
    def kind(self) -> str:
        return self.metadata.get("type", "")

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
    # Share of the question's content words the passage contains, weighted by
    # rarity, in [0, 1]. Unlike `score` it means the same thing in any corpus,
    # so it is what callers compare against a threshold.
    coverage: float = 0.0
    # How many distinct informative words of the question the passage contains.
    matched: int = 0
    # How squarely the passage is on the question's topic: 2 when it is on the
    # detected topic and written for the asked crop, 1 when it is on the
    # topic, 0 otherwise. A higher tier outranks any amount of word overlap.
    tier: int = 0


class VectorStore:
    """Hybrid retrieval index: BM25 plus dense vectors, with an exact-search fallback."""

    def __init__(self) -> None:
        self._documents: list[Document] = []
        self._vectors: list[list[float]] = []
        self._faiss_index = None
        self._encoder = get_encoder()
        self._lexical = LexicalIndex()
        self._histories: set[tuple[str, str]] = set()
        self._ids: dict[str, int] = {}
        # Document indices by what they are about, so a crop-anchored search
        # scores only the documents it could return: those written for the
        # crop, for its group, or for no crop in particular.
        self._by_commodity: dict[str, list[int]] = {}
        self._by_group: dict[str, list[int]] = {}
        self._general: list[int] = []
        # Questions add a district's history while others search. A batch's
        # positions are worked out and filled in under this lock, so two
        # batches never share positions and a search never sees half a batch.
        self._lock = threading.RLock()

    # --- construction -------------------------------------------------------

    def add(self, documents: list[Document]) -> None:
        if not documents:
            return
        vectors = self._encoder.encode([d.text for d in documents])
        with self._lock:
            for offset, document in enumerate(documents, start=len(self._documents)):
                meta = document.metadata
                crops = list(meta.get("crops") or ())
                if meta.get("commodity") and meta["commodity"] not in crops:
                    crops.append(meta["commodity"])
                groups = list(meta.get("groups") or ())
                for crop in crops:
                    self._by_commodity.setdefault(crop, []).append(offset)
                for group in groups:
                    self._by_group.setdefault(group, []).append(offset)
                if not crops and not groups:
                    self._general.append(offset)
                if meta.get("id"):
                    self._ids[meta["id"]] = offset
                wordings = dict.fromkeys([document.text, *document.texts.values()])
                self._lexical.add(offset, [w for w in wordings if w], meta.get("keywords", ""))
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

    def by_id(self, card_id: str) -> Document | None:
        with self._lock:
            index = self._ids.get(card_id)
            return self._documents[index] if index is not None else None

    def knows(self, word: str) -> bool:
        """True when a (stemmed) word appears anywhere in the corpus."""
        return self._lexical.knows(word)

    # --- scoring ------------------------------------------------------------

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

    def _eligible(self, commodity: str | None) -> list[int]:
        """Documents that can bear on a question about this crop."""
        if commodity is None:
            return list(range(len(self._documents)))
        crop = BY_COMMODITY.get(commodity)
        group = self._by_group.get(crop.group, []) if crop is not None else []
        return list(dict.fromkeys(
            self._general + self._by_commodity.get(commodity, []) + group
        ))

    def _hybrid(
        self, query: str, pool: list[int], mode: str = "hybrid"
    ) -> dict[int, tuple[float, float, int]]:
        """index -> (score in [0, 1], coverage, words matched) for the pool.

        Each half is scaled by its best score in the pool before the two are
        combined, so neither a long passage's BM25 total nor the encoder's
        scale decides the outcome. ``mode`` exists for the ablation in the
        evaluation: "dense" and "lexical" score with one half alone.
        """
        if not pool:
            return {}
        lexical = self._lexical.scores(query) if mode != "dense" else {}
        coverage = self._lexical.coverage(query)
        dense: dict[int, float] = {}
        if mode != "lexical":
            query_vector = self._encoder.encode_one(query)
            dense = {i: max(0.0, cosine_similarity(query_vector, self._vectors[i])) for i in pool}

        top_lexical = max((lexical.get(i, 0.0) for i in pool), default=0.0)
        top_dense = max(dense.values(), default=0.0)
        weight = {"dense": 0.0, "lexical": 1.0}.get(mode, LEXICAL_WEIGHT)
        scored = {}
        for i in pool:
            lexical_part = lexical.get(i, 0.0) / top_lexical if top_lexical else 0.0
            dense_part = dense.get(i, 0.0) / top_dense if top_dense else 0.0
            scored[i] = (
                weight * lexical_part + (1.0 - weight) * dense_part,
                *coverage.get(i, (0.0, 0)),
            )
        return scored

    # --- retrieval ----------------------------------------------------------

    def search_knowledge(
        self,
        query: str,
        *,
        commodity: str | None = None,
        topic: str | None = None,
        limit: int | None = None,
        mode: str = "hybrid",
    ) -> list[SearchHit]:
        """Knowledge cards for a question, best first.

        With a crop, only cards that apply to it are considered — its own
        support price and season, guides written for it or its group, and the
        general ones. Without a crop, crop-specific cards are left out: a
        support price or a season cannot answer a question that names no crop.
        """
        crop = BY_COMMODITY.get(commodity) if commodity else None
        with self._lock:
            pool = []
            for index in self._eligible(commodity):
                meta = self._documents[index].metadata
                if meta.get("type") not in KNOWLEDGE_TYPES:
                    continue
                if commodity is None and meta.get("type") != "market_note":
                    continue
                pool.append(index)

            hits: list[SearchHit] = []
            for index, (score, coverage, matched) in self._hybrid(query, pool, mode).items():
                meta = self._documents[index].metadata
                specific = bool(commodity) and commodity in (meta.get("crops") or ())
                if specific:
                    score += CROP_BOOST
                elif crop is not None and crop.group in (meta.get("groups") or ()):
                    score += GROUP_BOOST
                on_topic = bool(topic) and meta.get("topic") == topic
                tier = (2 if specific else 1) if on_topic else 0
                hits.append(SearchHit(self._documents[index], score, coverage, matched, tier))
        hits.sort(key=lambda hit: (hit.tier, hit.score), reverse=True)
        return hits[:limit] if limit else hits

    def _price_history(
        self,
        query: str,
        commodity: str,
        state: str | None,
        district: str | None,
        limit: int,
    ) -> list[SearchHit]:
        """Price records for a crop: the asked district first, then the newest."""
        query_vector = self._encoder.encode_one(query)
        pool = [
            index for index in self._by_commodity.get(commodity, [])
            if self._documents[index].metadata.get("type") == "price_record"
        ]
        newest: dict[str | None, str] = {}
        for index in pool:
            meta = self._documents[index].metadata
            place = meta.get("district")
            if meta.get("arrival_date", "") > newest.get(place, ""):
                newest[place] = meta.get("arrival_date", "")

        ranked: list[tuple[float, int]] = []
        for index in pool:
            meta = self._documents[index].metadata
            score = cosine_similarity(query_vector, self._vectors[index])
            if district and meta.get("district") == district:
                score += 0.20
            elif state and meta.get("state") == state:
                score += 0.10
            elif state or district:
                score -= 0.10  # another state's mandi is weak evidence here
            latest = newest.get(meta.get("district"))
            if latest and meta.get("arrival_date"):
                age = (_as_date(latest) - _as_date(meta["arrival_date"])).days
                score += 0.05 * max(0.0, 1.0 - age / 30.0)
            ranked.append((score, index))
        ranked.sort(reverse=True)
        return [SearchHit(self._documents[index], score) for score, index in ranked[:limit]]

    def search(
        self,
        query: str,
        k: int | None = None,
        *,
        commodity: str | None = None,
        state: str | None = None,
        district: str | None = None,
        intent: str | None = None,
        topic: str | None = None,
        knowledge_query: str | None = None,
    ) -> list[SearchHit]:
        """The k most useful passages for a question about one crop and place.

        Ranking by similarity alone favours surface overlap, which for a short
        farmer question means "mentions Patna" beats "is about onions". When
        the parser has resolved what the question is about, retrieval
        therefore assembles the context from what each part of an answer
        needs, in this order:

        1. the cards on the question's topic — a support price, a storage
           guide — when it has one;
        2. the crop's seasonal pattern, which explains any price level;
        3. up to three price records, from the asked district (then state),
           most recent first, and never about a different crop;
        4. guides that share enough of the question's words to be relevant.

        Nothing is added merely to reach k: an unrelated passage is not
        neutral padding, it is evidence about the wrong thing.

        ``knowledge_query`` is the question as the farmer wrote it, used to
        rank the cards; ``query`` may carry extra words that help find price
        records. Called with a query and nothing else, this is plain hybrid
        search over every document.
        """
        with self._lock:
            if not self._documents:
                return []

            k = min(k or get_settings().rag_top_k, len(self._documents))
            if knowledge_query is None and not (commodity or state or district or topic):
                return self._plain(query, k)

            question = knowledge_query or query
            cards = self.search_knowledge(question, commodity=commodity, topic=topic)
            hits: list[SearchHit] = []

            def take(hit: SearchHit) -> None:
                if len(hits) < k and all(hit.document is not chosen.document for chosen in hits):
                    hits.append(hit)

            if topic:
                for hit in [h for h in cards if h.tier][:2]:
                    take(hit)
            if commodity:
                for hit in cards:
                    if hit.document.kind == "seasonal_summary":
                        take(hit)
                        break
                wanted = 3 if intent != "buyer_search" or not topic else 2
                for hit in self._price_history(query, commodity, state, district, wanted):
                    take(hit)
            for hit in cards:
                if hit.document.kind == "market_note" and hit.coverage >= GUIDE_FLOOR:
                    take(hit)
            return hits

    def _plain(self, query: str, k: int) -> list[SearchHit]:
        """Hybrid search over every document, with no knowledge of crop or place."""
        candidates = {index for _, index in self._dense_scores(query, max(50, 5 * k))}
        lexical = self._lexical.scores(query)
        candidates.update(sorted(lexical, key=lexical.get, reverse=True)[: max(50, 5 * k)])
        scored = self._hybrid(query, sorted(candidates))
        ranked = sorted(scored.items(), key=lambda item: item[1][0], reverse=True)[:k]
        return [
            SearchHit(self._documents[index], score, coverage, matched)
            for index, (score, coverage, matched) in ranked
        ]

    def ensure_history(self, commodity: str, state: str | None, district: str) -> int:
        """Index a crop's recent price history for a district the corpus lacks.

        The default corpus covers a handful of districts. A question about
        Nashik onions should be answered from Nashik's history, so the first
        query for a (crop, district) pair indexes its last 30 days. Returns
        the number of documents added.
        """
        key = (commodity, district)
        with self._lock:  # claimed at once, so two first questions load it once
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

        # Loaded outside the lock: it may query the database, and a slow query
        # must not hold up every other question's search.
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
        payload = [
            {"text": d.text, "metadata": d.metadata, **({"texts": d.texts} if d.texts else {})}
            for d in self._documents
        ]
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def load(self, path=None) -> int:
        settings = get_settings()
        path = path or settings.corpus_path
        if not path.exists():
            return 0
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.add([
            Document(
                text=item["text"], metadata=item.get("metadata", {}), texts=item.get("texts", {})
            )
            for item in payload
        ])
        return len(payload)

    def __len__(self) -> int:
        return len(self._documents)

    @property
    def encoder_name(self) -> str:
        return self._encoder.name


_store: VectorStore | None = None
# Held while the store is built: the build runs once, and a question that
# arrives meanwhile waits for the whole store instead of seeing part of it.
_build_lock = threading.Lock()


def _build_store() -> VectorStore:
    store = VectorStore()
    loaded = store.load()
    if loaded == 0:
        from .corpus import build_default_corpus

        documents = build_default_corpus()
        store.add(documents)
        logger.info("Built default RAG corpus: %d documents", len(documents))
    else:
        # A corpus saved by an earlier version, or one holding only price
        # history, still gets the current knowledge cards.
        from .knowledge import documents as knowledge_documents

        missing = [
            doc for doc in knowledge_documents() if store.by_id(doc.metadata["id"]) is None
        ]
        store.add(missing)
        logger.info(
            "Loaded RAG corpus from disk: %d documents, %d knowledge cards added",
            loaded, len(missing),
        )
    return store


def get_store() -> VectorStore:
    """Return the process-wide store, building it or waiting for its build."""
    global _store
    store = _store
    if store is None:
        with _build_lock:
            if _store is None:
                _store = _build_store()  # published only once complete
            store = _store
    return store


def ready_store() -> VectorStore | None:
    """The store if it is built; never builds it and never waits."""
    return _store


def build_in_background() -> threading.Thread:
    """Build the store in a thread, so the first question finds it ready."""
    thread = threading.Thread(target=_build_quietly, name="rag-store-build", daemon=True)
    thread.start()
    return thread


def _build_quietly() -> None:
    try:
        get_store()
    except Exception:
        logger.exception("Building the RAG corpus failed; the next question will try again")


def reset_store() -> None:
    """Drop the cached store — used by the test suite."""
    global _store
    with _build_lock:
        _store = None
