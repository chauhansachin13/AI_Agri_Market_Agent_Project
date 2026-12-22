"""Questions add price history to the shared index while others search it.

The first question about a crop in a district the corpus lacks adds that
district's history to the index from its request thread (`ensure_history`).
Two such batches added at once used to get the same positions, so one crop's
entries pointed at the other crop's records, and a search during an add could
read past the end of the documents. Now a batch is placed and filled in under
the store's lock, and a search waits for a batch being added.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from app.rag import lexical
from app.rag.faiss_store import VectorStore

# Pairs a new store lacks; each first question adds a month of records.
ONION = ("Onion", "Maharashtra", "Nashik")
TOMATO = ("Tomato", "Karnataka", "Kolar")
WHEAT = ("Wheat", "Bihar", "Patna")
POTATO = ("Potato", "Uttar Pradesh", "Agra")


def _records_found(store: VectorStore, crop: str, state: str, district: str) -> set:
    hits = store.search(f"{crop} price", commodity=crop, state=state, district=district)
    assert hits
    return {(hit.document.metadata["commodity"], hit.document.metadata["district"]) for hit in hits}


def test_two_first_questions_at_once_keep_each_crop_on_its_own_records(monkeypatch):
    store = VectorStore()
    placing = {"onion": threading.Event(), "tomato": threading.Event()}
    add = lexical.LexicalIndex.add

    def watched(index, document, wordings, keywords=""):
        name = threading.current_thread().name
        if name in placing and not placing[name].is_set():
            placing[name].set()
            if name == "onion":
                # The onion batch has placed its first record. Without the
                # lock the tomato batch is placed now, at the same positions.
                placing["tomato"].wait(0.5)
        return add(index, document, wordings, keywords)

    monkeypatch.setattr(lexical.LexicalIndex, "add", watched)
    onion = threading.Thread(target=store.ensure_history, args=ONION, name="onion")
    tomato = threading.Thread(target=store.ensure_history, args=TOMATO, name="tomato")
    onion.start()
    assert placing["onion"].wait(5)
    tomato.start()
    onion.join(10)
    tomato.join(10)

    assert len(store) == 60
    assert _records_found(store, *ONION) == {("Onion", "Nashik")}
    assert _records_found(store, *TOMATO) == {("Tomato", "Kolar")}


def test_a_search_during_an_add_waits_for_the_whole_batch(monkeypatch):
    store = VectorStore()
    store.ensure_history(*TOMATO)  # the store already holds some records
    before = len(store)
    inside, go_on = threading.Event(), threading.Event()
    add = lexical.LexicalIndex.add

    def held(index, document, wordings, keywords=""):
        if threading.current_thread().name == "adder" and not inside.is_set():
            inside.set()
            go_on.wait(10)
        return add(index, document, wordings, keywords)

    monkeypatch.setattr(lexical.LexicalIndex, "add", held)
    answers = []

    def search():
        try:
            answers.append(_records_found(store, *ONION))
        except Exception as exc:  # the old store raised IndexError here
            answers.append(exc)

    adder = threading.Thread(target=store.ensure_history, args=ONION, name="adder")
    searcher = threading.Thread(target=search)
    adder.start()
    try:
        assert inside.wait(5)  # the onion batch is half placed
        counted = len(store)  # the count /health shows does not wait ...
        searcher.start()
        searcher.join(0.3)
        assert searcher.is_alive()  # ... but a search waits for the whole batch
    finally:
        go_on.set()
    adder.join(10)
    searcher.join(10)

    assert counted == before
    assert answers == [{("Onion", "Nashik")}]
    assert len(store) == before + 30


def test_many_first_questions_at_once_each_load_their_history_once():
    store = VectorStore()
    pairs = [ONION, TOMATO, WHEAT, POTATO] * 2  # each pair asked twice at once
    together = threading.Barrier(len(pairs))

    def first_question(pair):
        together.wait(5)
        return store.ensure_history(*pair)

    with ThreadPoolExecutor(len(pairs)) as pool:
        added = list(pool.map(first_question, pairs))

    alone = [VectorStore().ensure_history(*pair) for pair in pairs[:4]]
    assert sorted(added) == sorted([*alone, 0, 0, 0, 0])
    assert len(store) == sum(alone)
    for crop, state, district in pairs[:4]:
        assert _records_found(store, crop, state, district) == {(crop, district)}
