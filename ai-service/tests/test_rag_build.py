"""The retrieval index is built once, in the background, from start-up.

It used to be built by the first /health call or question, and a question that
arrived meanwhile could be answered from a half-built index: no passages, or
the wrong ones. Now start-up builds it in a thread, it is published only when
complete, a question waits for the build, and /health neither starts nor waits
for it.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app import main
from app.rag import faiss_store
from app.tools.vector_tool import retrieve_context

QUESTION = {
    "query": "wheat price in Patna",
    "crop": "Wheat",
    "location": "Patna, Bihar",
    "intent": "price_query",
}


def test_a_question_during_the_build_waits_for_the_whole_store(monkeypatch):
    faiss_store.reset_store()
    whole = len(faiss_store.get_store())
    expected = retrieve_context(**QUESTION).data["citations"]
    faiss_store.reset_store()

    halfway, finish = threading.Event(), threading.Event()
    add = faiss_store.VectorStore.add

    def add_in_two_halves(self, documents):
        if halfway.is_set() or len(documents) < 2:
            return add(self, documents)
        add(self, documents[: len(documents) // 2])
        halfway.set()
        finish.wait(10)
        add(self, documents[len(documents) // 2:])

    monkeypatch.setattr(faiss_store.VectorStore, "add", add_in_two_halves)
    answers = []
    builder = faiss_store.build_in_background()
    try:
        assert halfway.wait(10)  # the store is half built
        health = TestClient(main.app).get("/health").json()
        asker = threading.Thread(target=lambda: answers.append(retrieve_context(**QUESTION)))
        asker.start()
        asker.join(0.5)
        assert asker.is_alive()  # the question waits for the build ...
    finally:
        finish.set()
    asker.join(10)
    builder.join(10)

    assert (health["rag_ready"], health["vector_documents"]) == (False, 0)
    assert len(faiss_store.get_store()) == whole
    assert answers[0].ok  # ... and is answered from the whole store
    assert answers[0].data["citations"] == expected


def test_health_never_builds_the_store():
    faiss_store.reset_store()

    body = TestClient(main.app).get("/health").json()

    assert (body["rag_ready"], body["vector_documents"]) == (False, 0)
    assert faiss_store.ready_store() is None


def test_start_up_builds_the_store_in_the_background(monkeypatch):
    faiss_store.reset_store()
    entered, finish = threading.Event(), threading.Event()
    build = faiss_store._build_store

    def slow_build():
        entered.set()
        finish.wait(10)
        return build()

    monkeypatch.setattr(faiss_store, "_build_store", slow_build)
    try:
        with TestClient(main.app) as client:
            assert entered.wait(5)  # start-up began the build ...
            during = client.get("/health").json()  # ... and did not wait for it
            finish.set()
            store = faiss_store.get_store()  # waits for that build
            after = client.get("/health").json()
    finally:
        finish.set()

    assert (during["rag_ready"], during["vector_documents"]) == (False, 0)
    assert (after["rag_ready"], after["vector_documents"]) == (True, len(store))
    assert len(store) > 0


def test_first_questions_at_once_build_the_store_once(monkeypatch):
    faiss_store.reset_store()
    builds = []
    build = faiss_store._build_store

    def counted_build():
        builds.append(1)
        return build()

    monkeypatch.setattr(faiss_store, "_build_store", counted_build)
    together = threading.Barrier(6)

    def first_question(_):
        together.wait(5)
        return faiss_store.get_store()

    with ThreadPoolExecutor(6) as pool:
        stores = list(pool.map(first_question, range(6)))

    assert len(builds) == 1
    assert all(store is stores[0] for store in stores)
    assert len(stores[0]) > 0


def test_a_failed_background_build_is_tried_again_by_the_next_question(monkeypatch, caplog):
    faiss_store.reset_store()
    attempts = []
    build = faiss_store._build_store

    def fails_once():
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("disk full")
        return build()

    monkeypatch.setattr(faiss_store, "_build_store", fails_once)
    with caplog.at_level("ERROR"):
        faiss_store.build_in_background().join(10)

    assert faiss_store.ready_store() is None
    assert "Building the RAG corpus failed" in caplog.text
    assert len(faiss_store.get_store()) > 0
    assert len(attempts) == 2
