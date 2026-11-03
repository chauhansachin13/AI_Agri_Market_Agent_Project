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


def build() -> dict:
    nlp = {}
    for name in ("dataset", "challenge", "holdout-v1", "holdout"):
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
    }


def main() -> int:
    previous = json.loads(REPORT_PATH.read_text()) if REPORT_PATH.exists() else {}
    report = {"current": build(), "history": previous.get("history", {})}
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
