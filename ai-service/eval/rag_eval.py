"""Evaluation of retrieval-augmented answering: was the farmer told what they asked?

    python -m eval.rag_eval                   # development set, everything
    python -m eval.rag_eval --set holdout     # the blind holdout
    python -m eval.rag_eval --answers-only    # only what can be read off the answer text
    python -m eval.rag_eval -v                # list every failure

Three things are measured, from the outside in:

* **Answers** — does the reply state the fact the question was after, in the
  language it was asked in, and does it refrain from quoting a price when it
  should be asking for the crop or declining? Judged from the answer text
  alone, so the same check can be run against any version of the system.
* **Routing** — was the question recognised for what it is (topic, answer
  mode) and answered from the right card?
* **Retrieval** — where does the right card rank, and how much of that is the
  dense encoder, the BM25 index, and the detected topic?

Exits non-zero if answer accuracy on the chosen set falls below its gate.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("OFFLINE_MODE", "1")

from eval.rag_cases import DEV_CASES, RagCase  # noqa: E402

# The development set was used to build the system; the holdout was not.
GATES = {"dev": 0.95, "holdout": 0.75, "holdout-v2": 0.75}

_MODE_FOR = {
    "answer": "knowledge", "market": "market", "overview": "overview",
    "clarify": "clarify", "decline": "help",
}

# A rupee amount in any supported language. Kept here rather than imported so
# this file can score a version of the service that predates the fact-checker's
# own multilingual reader.
_NUMBER = r"\d[\d,]*(?:\.\d+)?"
_AMOUNT = re.compile(
    rf"(?:Rs\.?|₹|INR|रु\.?)\s*({_NUMBER})"
    rf"|({_NUMBER})\s*(?:रुपये|रुपए|रुपया|रुपिया|टाका|টাকা|ரூபாய்|rupees?)",
    re.IGNORECASE,
)


def amounts(text: str) -> list[str]:
    return [(a or b).replace(",", "") for a, b in _AMOUNT.findall(text or "")]


# A price can also be listed with no currency word at all — "Wheat 2292
# (Lasalgaon)" — so an answer that should quote no price is checked for bare
# figures too. Dates and helpline numbers are not prices.
_DATE = re.compile(r"\d{4}-\d{2}(?:-\d{2})?")
_PHONE = re.compile(r"\d{4}[- ]\d{3}[- ]\d{4}")
_BARE = re.compile(r"(?<![\d.,])\d{3,6}(?![\d])")


def figures(text: str) -> list[str]:
    """Every price-like figure in a text, with or without a currency word."""
    cleaned = _PHONE.sub(" ", _DATE.sub(" ", text or ""))
    return list(dict.fromkeys(amounts(cleaned) + _BARE.findall(cleaned.replace(",", ""))))


def case_set(name: str) -> list[RagCase]:
    if name == "dev":
        return DEV_CASES
    if name == "holdout":
        from eval.rag_holdout import HOLDOUT_CASES
        return HOLDOUT_CASES
    if name == "holdout-v2":
        from eval.rag_holdout_v2 import HOLDOUT_V2_CASES
        return HOLDOUT_V2_CASES
    raise ValueError(f"unknown case set {name!r}")


def banner(title: str) -> None:
    print(f"\n\033[1m{title}\033[0m")
    print("=" * max(54, len(title)))


def ask(case: RagCase):
    from app.agents.orchestrator import get_orchestrator
    from app.schemas import QueryRequest

    payload = {"query": case.query}
    if case.context:
        payload["context"] = case.context
    return get_orchestrator().run(QueryRequest(**payload))


# --------------------------------------------------------------------------- #
# Answers
# --------------------------------------------------------------------------- #
def check_answer(case: RagCase, response) -> list[str]:
    """Reasons the answer is wrong, judged from its text alone; [] when right."""
    text = response.answer or ""
    problems: list[str] = []

    for group in case.facts:
        if not any(fact in text for fact in group):
            problems.append(f"missing {' / '.join(group)}")
    for fact in case.absent:
        if fact in text:
            problems.append(f"should not say {fact}")

    if case.expect in ("clarify", "decline") and figures(text):
        problems.append(f"quoted a price ({', '.join(figures(text)[:2])}) it was not asked for")
    if case.expect == "market":
        prices = response.live_mandi_prices
        if not prices:
            problems.append("no prices fetched")
        else:
            # The price must be what the answer opens with, not an afterthought
            # to a card the farmer did not ask for.
            position = text.replace(",", "").find(f"{prices[0].modal_price:.0f}")
            if position < 0:
                problems.append("the best price is not in the answer")
            elif position > 260:
                problems.append("the price is not what the answer leads with")
    return problems


def evaluate_answers(cases: list[RagCase], verbose: bool = False) -> dict[str, float]:
    by_expect: dict[str, list[bool]] = defaultdict(list)
    by_language: dict[str, list[bool]] = defaultdict(list)
    language_right = 0
    failures: list[tuple[RagCase, list[str], str]] = []

    for case in cases:
        response = ask(case)
        problems = check_answer(case, response)
        ok = not problems
        by_expect[case.expect].append(ok)
        by_language[case.language].append(ok)
        language_right += response.answer_language == case.language
        if not ok:
            failures.append((case, problems, response.answer or ""))

    total = sum(len(v) for v in by_expect.values())
    correct = sum(sum(v) for v in by_expect.values())

    banner(f"Answers ({total} questions)")
    labels = {
        "answer": "knowledge question answered with the fact asked for",
        "market": "market question still answered with its price",
        "overview": "place without a crop: several crops' prices",
        "clarify": "no crop named: asked for it, quoted no price",
        "decline": "not a market question: no price invented",
    }
    for expect, label in labels.items():
        results = by_expect.get(expect)
        if results:
            print(f"  {label:<52} {sum(results):>3}/{len(results):<3} "
                  f"{sum(results) / len(results):.3f}")
    print(f"  {'all':<52} {correct:>3}/{total:<3} {correct / total:.3f}")

    print("\n  by language of the question:")
    for language in sorted(by_language):
        results = by_language[language]
        print(f"    {language:<4} {sum(results):>3}/{len(results):<3} "
              f"{sum(results) / len(results):.3f}")
    print(f"\n  answered in the language asked  {language_right}/{total} "
          f"{language_right / total:.3f}")

    if failures and verbose:
        print("\n  Failures:")
        for case, problems, answer in failures:
            print(f"    [{case.language}] {case.query}")
            print(f"        {'; '.join(problems)}")
            print(f"        -> {answer[:150]}")

    knowledge = by_expect.get("answer", [])
    abstain = by_expect.get("clarify", []) + by_expect.get("decline", [])
    return {
        "answer_accuracy": correct / total,
        "knowledge_accuracy": sum(knowledge) / len(knowledge) if knowledge else 1.0,
        "abstention_accuracy": sum(abstain) / len(abstain) if abstain else 1.0,
        "answer_language_accuracy": language_right / total,
        "answers_n": float(total),
    }


# --------------------------------------------------------------------------- #
# Routing
# --------------------------------------------------------------------------- #
def evaluate_routing(cases: list[RagCase], verbose: bool = False) -> dict[str, float]:
    mode_right = topic_right = lead_right = lead_total = 0
    false_cards = market_total = 0
    wrong: list[str] = []

    for case in cases:
        response = ask(case)
        expected_mode = _MODE_FOR[case.expect]
        mode_ok = response.answer_mode == expected_mode
        topic_ok = response.topic == case.topic
        mode_right += mode_ok
        topic_right += topic_ok

        lead = response.sources[0].id if response.sources else None
        lead_ok = True
        if case.expect == "answer":
            lead_total += 1
            lead_ok = lead == case.doc
            lead_right += lead_ok
        elif case.expect == "market":
            market_total += 1
            false_cards += response.answer_mode == "knowledge"

        if not (mode_ok and topic_ok and lead_ok):
            wrong.append(
                f"    [{case.language}] {case.query}\n"
                f"        mode {response.answer_mode} (want {expected_mode}), "
                f"topic {response.topic} (want {case.topic}), lead {lead} (want {case.doc})"
            )

    total = len(cases)
    banner(f"Routing ({total} questions)")
    print(f"  answer mode right             {mode_right}/{total}  {mode_right / total:.3f}")
    print(f"  topic right                   {topic_right}/{total}  {topic_right / total:.3f}")
    print(f"  answered from the right card  {lead_right}/{lead_total}  "
          f"{lead_right / lead_total if lead_total else 1.0:.3f}")
    print(f"  market questions hijacked by a card  {false_cards}/{market_total}")
    if wrong and verbose:
        print("\n  Misrouted:")
        print("\n".join(wrong))

    return {
        "mode_accuracy": mode_right / total,
        "topic_accuracy": topic_right / total,
        "lead_accuracy": lead_right / lead_total if lead_total else 1.0,
        "hijacked": float(false_cards),
    }


# --------------------------------------------------------------------------- #
# Retrieval
# --------------------------------------------------------------------------- #
def evaluate_retrieval(cases: list[RagCase]) -> dict[str, float]:
    """Where the right card ranks, with each part of the retriever on its own.

    The question goes through the real parser; the crop it finds (or the one
    carried from the previous turn) restricts the pool exactly as in service.
    """
    from app.nlp import pipeline
    from app.nlp.topics import detect_topic
    from app.rag.faiss_store import get_store
    from app.tools.vector_tool import question_only

    store = get_store()
    scored = [case for case in cases if case.expect == "answer" and case.doc]
    setups = [
        ("dense vectors only", "dense", False),
        ("BM25 only", "lexical", False),
        ("hybrid (BM25 + dense)", "hybrid", False),
        ("hybrid + detected topic", "hybrid", True),
    ]
    results: dict[str, dict[str, float]] = {}

    for label, mode, use_topic in setups:
        hit1 = hit3 = 0
        reciprocal = 0.0
        for case in scored:
            parsed = pipeline.run(case.query)
            crop = parsed.crop or (case.context or {}).get("crop")
            topic = detect_topic(case.query, crop).name if use_topic else None
            hits = store.search_knowledge(
                question_only(case.query), commodity=crop, topic=topic, mode=mode
            )
            ids = [hit.document.metadata.get("id") for hit in hits]
            rank = ids.index(case.doc) + 1 if case.doc in ids else None
            if rank:
                hit1 += rank == 1
                hit3 += rank <= 3
                reciprocal += 1.0 / rank
        n = len(scored)
        results[label] = {"hit1": hit1 / n, "hit3": hit3 / n, "mrr": reciprocal / n}

    banner(f"Retrieval of the answering card ({len(scored)} questions, "
           f"{sum(1 for d in store._documents if d.metadata.get('id'))} cards, "
           f"encoder {store.encoder_name})")
    print(f"  {'':<28} {'Hit@1':>7} {'Hit@3':>7} {'MRR':>7}")
    for label, metrics in results.items():
        print(f"  {label:<28} {metrics['hit1']:>7.3f} {metrics['hit3']:>7.3f} "
              f"{metrics['mrr']:>7.3f}")

    final = results["hybrid + detected topic"]
    return {
        "retrieval_hit1": final["hit1"],
        "retrieval_hit3": final["hit3"],
        "retrieval_mrr": final["mrr"],
        "retrieval_hit1_dense": results["dense vectors only"]["hit1"],
        "retrieval_hit1_lexical": results["BM25 only"]["hit1"],
        "retrieval_hit1_hybrid": results["hybrid (BM25 + dense)"]["hit1"],
        "retrieval_n": float(len(scored)),
    }


# --------------------------------------------------------------------------- #
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", default="dev", choices=("dev", "holdout", "holdout-v2"))
    parser.add_argument("--answers-only", action="store_true",
                        help="skip routing and retrieval (works on any version of the service)")
    parser.add_argument("-v", "--verbose", action="store_true", help="list every failure")
    args = parser.parse_args()

    cases = case_set(args.set)
    results = evaluate_answers(cases, verbose=args.verbose)
    if not args.answers_only:
        results.update(evaluate_routing(cases, verbose=args.verbose))
        results.update(evaluate_retrieval(cases))

    gate = GATES[args.set]
    ok = results["answer_accuracy"] >= gate
    mark = "\033[32mPASS\033[0m" if ok else "\033[31mFAIL\033[0m"
    print(f"\n  answer accuracy {results['answer_accuracy']:.3f}  gate ≥ {gate}  {mark}\n")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
