"""Write the measured accuracy figures the frontend's Accuracy page shows.

    python -m eval.report            # rewrites frontend/src/data/accuracy.json

The ``current`` section is recomputed from the harness on every run. The
``history`` section — the original parser's scores and each holdout's first,
untouched run — cannot be recomputed from this code, so it is carried over
from the existing file unchanged. Those figures are documented with their
provenance in docs/ACCURACY.md.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("OFFLINE_MODE", "1")

from eval import rag_eval  # noqa: E402
from eval.run_eval import (  # noqa: E402
    case_set,
    evaluate_forecast,
    evaluate_grounding,
    evaluate_nlp,
    evaluate_retrieval,
)

REPORT_PATH = (
    Path(__file__).resolve().parent.parent.parent / "frontend" / "src" / "data" / "accuracy.json"
)
NLP_KEYS = ("query_accuracy", "intent_accuracy", "crop_accuracy", "language_accuracy",
            "location_accuracy")


def _quiet(function, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args)


def _coverage() -> dict:
    from app.i18n.registry import LANGUAGES
    from app.nlp.crops import CROPS
    from app.nlp.lexicon import PINCODE_PREFIXES, STATE_DISTRICTS

    return {
        "crops": len(CROPS),
        "states": len(STATE_DISTRICTS),
        "districts": sum(len(d) for d in STATE_DISTRICTS.values()),
        "pincode_prefixes": len(PINCODE_PREFIXES),
        "languages": len(LANGUAGES),
    }


# Retrieval-augmented answering, as first measured. None of this can be
# recomputed: the first run of a blind set happens once, and the original
# system is commit cbf20de, scored on a worktree with `--answers-only`.
RAG_HISTORY = {
    "measured": "2026-11-28",
    "note": (
        "The RAG holdout (148 questions) was written before it was run, then scored once, "
        "untouched. Everything fixed after that run is development data."
    ),
    "first_unseen_run": {
        "n": 148,
        "answer_accuracy": 0.743,
        "knowledge_accuracy": 0.686,
        "answer_language_accuracy": 0.953,
        "mode_accuracy": 0.757,
        "topic_accuracy": 0.75,
        "lead_accuracy": 0.695,
        "retrieval_hit1": 0.857,
        "retrieval_hit3": 0.914,
        "retrieval_mrr": 0.894,
        "retrieval_hit1_dense": 0.219,
        "retrieval_hit1_lexical": 0.695,
        "retrieval_hit1_hybrid": 0.676,
    },
    "original_system": {
        "note": "Commit cbf20de, before the knowledge base, on the same questions.",
        "dev": {"n": 164, "answer_accuracy": round(17 / 164, 3)},
        "holdout": {"n": 148, "answer_accuracy": 0.149, "knowledge_accuracy": 0.029},
    },
}


# The December 2026 accuracy pass, measured on two sets written for it
# (eval/holdout_v3.py, eval/rag_holdout_v2.py) before any of its changes. Each
# was scored before the pass and again after it, totals only read until the
# second run; they were fixed against after that, so `current` reports them
# as development data. Not recomputable: the code they measured is gone.
DECEMBER_HISTORY = {
    "measured": "2026-12-01",
    "note": (
        "Two fresh sets, written before the pass and committed first (f1a0f78). "
        "'before' is their first run, on the system as it was; 'after' is the "
        "second run, after the pass and before anything was fixed against them. "
        "The same developer wrote the sets and the fixes, so 'after' is an "
        "optimistic estimate rather than an independent test."
    ),
    "nlp_holdout_v3": {
        "before": {"n": 125, "query_accuracy": 0.808, "intent_accuracy": 0.896,
                   "language_accuracy": 0.968, "crop_accuracy": 0.944,
                   "location_accuracy": 0.974},
        "after": {"n": 125, "query_accuracy": 0.936, "intent_accuracy": 0.968,
                  "language_accuracy": 0.984, "crop_accuracy": 0.984,
                  "location_accuracy": 1.0},
    },
    "rag_holdout_v2": {
        "before": {"n": 85, "answer_accuracy": 0.906, "knowledge_accuracy": 0.898,
                   "answer_language_accuracy": 0.929, "mode_accuracy": 0.824,
                   "topic_accuracy": 0.812, "lead_accuracy": 0.814, "hijacked": 2},
        "after": {"n": 85, "answer_accuracy": 0.906, "knowledge_accuracy": 0.898,
                  "answer_language_accuracy": 0.929, "mode_accuracy": 0.847,
                  "topic_accuracy": 0.824, "lead_accuracy": 0.831, "hijacked": 2},
    },
}


def _rag(name: str) -> dict:
    cases = rag_eval.case_set(name)
    metrics = _quiet(rag_eval.evaluate_answers, cases)
    metrics.update(_quiet(rag_eval.evaluate_routing, cases))
    metrics.update(_quiet(rag_eval.evaluate_retrieval, cases))
    skip = {"answers_n", "retrieval_n", "hijacked"}
    return {
        "n": len(cases),
        **{key: round(value, 3) for key, value in metrics.items() if key not in skip},
        "hijacked": int(metrics["hijacked"]),
    }


def build() -> dict:
    nlp = {}
    for name in ("dataset", "challenge", "holdout-v1", "holdout", "holdout-v3"):
        cases = case_set(name)
        metrics = _quiet(evaluate_nlp, cases)
        nlp[name] = {"n": len(cases), **{k: round(metrics[k], 3) for k in NLP_KEYS}}

    retrieval = _quiet(evaluate_retrieval, case_set("challenge"))
    forecast = _quiet(evaluate_forecast)
    grounding = _quiet(evaluate_grounding, case_set("challenge"))
    return {
        "generated": date.today().isoformat(),
        "coverage": _coverage(),
        "nlp": nlp,
        "retrieval": {k.removeprefix("retrieval_"): round(v, 3) for k, v in retrieval.items()},
        "forecast": {k.removeprefix("forecast_"): round(v, 3) for k, v in forecast.items()},
        "grounding": {k: round(v, 3) for k, v in grounding.items()},
        # The holdout here is the former blind set: fixed against since its
        # first run, so it is development data now (see history.rag).
        "rag": {"dev": _rag("dev"), "former_holdout": _rag("holdout"),
                "holdout_v2": _rag("holdout-v2")},
    }


def main() -> int:
    previous = json.loads(REPORT_PATH.read_text()) if REPORT_PATH.exists() else {}
    history = previous.get("history", {})
    history.setdefault("rag", RAG_HISTORY)
    history.setdefault("december_pass", DECEMBER_HISTORY)
    report = {"current": build(), "history": history}
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
