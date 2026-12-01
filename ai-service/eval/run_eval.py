"""Accuracy evaluation for the NLP pipeline, the forecaster and grounding.

    python -m eval.run_eval            # everything
    python -m eval.run_eval --nlp      # intent / crop / language / location only
    python -m eval.run_eval --forecast # forecaster against a naive baseline
    python -m eval.run_eval --grounding# hallucination audit over the full pipeline
    python -m eval.run_eval --nlp --set challenge   # the blind challenge set
    python -m eval.run_eval --nlp --set holdout     # the post-fix unseen holdout

Exits non-zero if any measured figure falls below the target the report states,
so this doubles as a regression gate rather than a report that is read once.
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("OFFLINE_MODE", "1")

from app.config import get_settings  # noqa: E402
from eval.dataset import ALL_CASES, Case, summary  # noqa: E402
from eval.metrics import Report, confusion  # noqa: E402

# Targets quoted in Section 5.1 / 5.2 of the report.
TARGETS = {
    "intent_accuracy": 0.90,
    "crop_accuracy": 0.90,
    "language_accuracy": 0.90,
    "location_accuracy": 0.85,
    "grounded_rate": 0.95,
    "forecast_skill": 0.60,  # share of series where the model beats naive
}


def banner(title: str) -> None:
    print(f"\n\033[1m{title}\033[0m")
    print("=" * max(54, len(title)))


# --------------------------------------------------------------------------- #
# NLP
# --------------------------------------------------------------------------- #
def case_set(name: str) -> list[Case]:
    """The labelled queries a run measures.

    `dataset` was written alongside the parser; `challenge` was written blind
    and then used to fix what it exposed; `holdout-v1` was measured once
    untouched and then fixed against too; `holdout` (v2) was written after all
    of that, and `holdout-v3` before the December 2026 pass, which never
    looked at it: it is the closest thing here to traffic nobody anticipated.
    """
    if name == "dataset":
        return ALL_CASES
    if name == "challenge":
        from eval.challenge import CHALLENGE_CASES
        return CHALLENGE_CASES
    if name == "holdout-v1":
        from eval.holdout_v1 import HOLDOUT_V1_CASES
        return HOLDOUT_V1_CASES
    if name == "holdout":
        from eval.holdout import HOLDOUT_CASES
        return HOLDOUT_CASES
    if name == "holdout-v3":
        from eval.holdout_v3 import HOLDOUT_V3_CASES
        return HOLDOUT_V3_CASES
    raise ValueError(f"unknown case set {name!r}")


def evaluate_nlp(cases: list[Case] = ALL_CASES, verbose: bool = False) -> dict[str, float]:
    from app.i18n.detect import detect_language
    from app.nlp import pipeline

    intent_report = Report("intent")
    language_report = Report("language")
    crop_report = Report("crop")
    location_report = Report("location")

    hard_intent = Report("intent (ambiguous subset)")
    latencies: list[float] = []
    # A case is right only when every field it labels is right, which is what
    # a farmer experiences: the right crop in the wrong district is a wrong answer.
    by_tag: dict[str, list[bool]] = {}
    fully_correct = 0

    for case in cases:
        started = time.perf_counter()
        result = pipeline.run(case.query)
        latencies.append((time.perf_counter() - started) * 1000)
        case_ok = True

        detected = detect_language(case.query)
        language_report.add(case.language, detected, case.query)
        case_ok &= detected == case.language

        intent_report.add(case.intent, result.intent, case.query)
        case_ok &= result.intent == case.intent
        if case.hard:
            hard_intent.add(case.intent, result.intent, case.query)

        # `crop=None` is a real label: nothing should be detected.
        expected_crop = case.crop or "<none>"
        crop_report.add(expected_crop, result.crop or "<none>", case.query)
        case_ok &= (result.crop or "<none>") == expected_crop

        if case.district or case.state:
            expected = case.district or case.state or ""
            got = result.location.district or result.location.state or "<none>"
            location_report.add(expected, got, case.query)
            case_ok &= got == expected

        fully_correct += case_ok
        for tag in case.tags or ("plain",):
            by_tag.setdefault(tag, []).append(case_ok)

    banner("Intent classification")
    print(intent_report.table())
    print("\nConfusion (rows = expected, columns = predicted):")
    print(confusion(intent_report))
    if hard_intent.total:
        print(
            f"\nOn the {hard_intent.total} deliberately ambiguous cases: "
            f"{hard_intent.accuracy:.3f} accuracy"
        )
        straightforward = (intent_report.correct - hard_intent.correct) / (
            intent_report.total - hard_intent.total
        )
        print(f"On the {intent_report.total - hard_intent.total} straightforward cases: "
              f"{straightforward:.3f}")

    banner("Language detection")
    print(language_report.table())

    banner("Crop extraction")
    print(f"accuracy {crop_report.accuracy:.3f} over {crop_report.total} cases "
          f"({len(crop_report.classes)} distinct labels)")

    banner("Location resolution")
    print(f"accuracy {location_report.accuracy:.3f} over {location_report.total} cases")

    banner("Per-language intent accuracy")
    by_language: dict[str, list[Case]] = {}
    for case in cases:
        by_language.setdefault(case.language, []).append(case)
    for language, members in sorted(by_language.items()):
        per = Report(language)
        for case in members:
            per.add(case.intent, pipeline.run(case.query).intent, case.query)
        print(f"  {language:<4} {per.accuracy:>6.3f}  ({per.total} cases)")

    banner("Whole-query accuracy (every labelled field right)")
    print(f"  {fully_correct}/{len(cases)} = {fully_correct / len(cases):.3f}")
    for tag, outcomes in sorted(by_tag.items(), key=lambda item: -len(item[1])):
        print(f"  {tag:<12} {sum(outcomes) / len(outcomes):>6.3f}  ({len(outcomes)} cases)")

    if verbose:
        for report in (intent_report, language_report, crop_report, location_report):
            if report.errors:
                banner(f"{report.name} errors")
                for source, expected, got in report.errors:
                    print(f"  expected {expected:<28} got {got:<28} {source}")

    banner("Pipeline latency")
    print(f"  mean {statistics.mean(latencies):.2f} ms · "
          f"p95 {sorted(latencies)[int(len(latencies) * 0.95)]:.2f} ms")

    return {
        "query_accuracy": fully_correct / len(cases),
        "intent_accuracy": intent_report.accuracy,
        "intent_weighted_f1": intent_report.weighted_f1,
        "language_accuracy": language_report.accuracy,
        "crop_accuracy": crop_report.accuracy,
        "location_accuracy": location_report.accuracy,
    }


# --------------------------------------------------------------------------- #
# Forecasting
# --------------------------------------------------------------------------- #
# A fixed calendar, so the number does not move with the day the harness runs:
# twelve monthly forecast origins spanning a full year of seasons.
FORECAST_ORIGINS = [date(2025, 11, 15) + timedelta(days=30 * k) for k in range(12)]
FORECAST_CROPS = ["Tomato", "Onion", "Wheat", "Potato", "Rice", "Maize", "Mustard",
                  "Soyabean", "Cotton", "Garlic"]
FORECAST_DISTRICTS = [("Bihar", "Patna"), ("Bihar", "Gaya"), ("Uttar Pradesh", "Lucknow"),
                      ("Madhya Pradesh", "Indore"), ("Punjab", "Ludhiana")]


def evaluate_forecast() -> dict[str, float]:
    """Rolling-origin backtest of each forecaster against the naive baseline.

    Every crop-district series is forecast from twelve origins a month apart,
    120 days of history each, 7 days ahead. One origin per series (what this
    harness used to do) made the score swing with the date it was run on —
    91% in August, 77% in November — because a single week of a seasonal
    curve decides it.
    """
    from app.data.sample_dataset import synthesize_price_series
    from app.forecast.models import (
        RidgeARForecaster,
        SeasonalNaiveForecaster,
        TunedRidgeForecaster,
    )
    from app.tools.forecast_tool import series_start_day
    from app.tools.prediction_tool import _daily_modal_series

    horizon, history_days = 7, 120
    models = {
        "naive": lambda train, day: SeasonalNaiveForecaster().fit_predict(train, horizon),
        # The model as it shipped: fixed penalty, residual-based interval.
        "ridge (fixed)": lambda train, day: RidgeARForecaster().fit_predict(train, horizon, day),
        "ridge (tuned)": lambda train, day: TunedRidgeForecaster().fit_predict(
            train, horizon, day),
    }

    # errors[model][(crop, district)] -> list of MAPE per origin
    errors: dict[str, dict[tuple[str, str], list[float]]] = {m: {} for m in models}
    wins = {m: 0 for m in models}
    covered = total_points = forecasts = 0

    for crop in FORECAST_CROPS:
        for state, district in FORECAST_DISTRICTS:
            for origin in FORECAST_ORIGINS:
                records = synthesize_price_series(
                    commodity=crop, state=state, district=district,
                    days=history_days + horizon, reference_date=origin + timedelta(days=horizon),
                )
                series = _daily_modal_series(records)
                train, test = series[:-horizon], series[-horizon:]
                day = series_start_day(records)
                forecasts += 1

                def mape(points) -> float:
                    return sum(abs(p.value - a) / a for p, a in zip(points, test)) / len(test) * 100

                results = {}
                for name, run in models.items():
                    forecast = run(train, day)
                    results[name] = mape(forecast.points)
                    errors[name].setdefault((crop, district), []).append(results[name])
                    if name == "ridge (tuned)":
                        for point, actual in zip(forecast.points, test):
                            total_points += 1
                            covered += point.lower <= actual <= point.upper
                for name in models:
                    wins[name] += results[name] < results["naive"]

    banner(f"Forecast accuracy ({horizon}-day horizon, {len(FORECAST_ORIGINS)} origins "
           f"x {len(FORECAST_CROPS) * len(FORECAST_DISTRICTS)} series)")
    if get_settings().offline_mode or not get_settings().agmarknet_live:
        print(
            "\033[33mNOTE:\033[0m measured on the bundled reference series, which is\n"
            "generated from smooth seasonal curves. A linear autoregressor fits that\n"
            "far more easily than real mandi prices, so treat the absolute MAPE as a\n"
            "sanity check on the implementation, not as a real-world accuracy claim.\n"
            "The comparison against the naive baseline on the same series is the\n"
            "meaningful number here.\n"
        )

    def mean_mape(name: str) -> float:
        return statistics.mean(v for values in errors[name].values() for v in values)

    naive_mean = mean_mape("naive")
    print(f"{'model':<22} {'MAPE':>7} {'vs naive':>9} {'forecasts won':>15} {'series won':>12}")
    print("-" * 70)
    summary_rows = {}
    for name in models:
        model_mean = mean_mape(name)
        series_won = sum(
            statistics.mean(errors[name][key]) < statistics.mean(errors["naive"][key])
            for key in errors[name]
        )
        summary_rows[name] = (model_mean, series_won)
        won = "—" if name == "naive" else f"{wins[name]}/{forecasts}"
        series_text = "—" if name == "naive" else f"{series_won}/{len(errors[name])}"
        print(f"{name:<22} {model_mean:>6.2f}% {(naive_mean - model_mean) / naive_mean:>+8.1%} "
              f"{won:>15} {series_text:>12}")

    tuned_mean, tuned_series = summary_rows["ridge (tuned)"]
    coverage = covered / total_points if total_points else 0.0
    print(f"\nTuned ridge 95% interval coverage: {coverage:.1%} of {total_points} held-out days")

    # Per crop, the production model against naive.
    print(f"\n{'crop':<14} {'tuned':>9} {'naive':>8}")
    for crop in FORECAST_CROPS:
        model_values = [v for (c, _), vs in errors["ridge (tuned)"].items() if c == crop for v in vs]
        naive_values = [v for (c, _), vs in errors["naive"].items() if c == crop for v in vs]
        print(f"{crop:<14} {statistics.mean(model_values):>8.2f}% "
              f"{statistics.mean(naive_values):>7.2f}%")

    return {
        "forecast_mape": tuned_mean,
        "forecast_baseline_mape": naive_mean,
        "forecast_skill": tuned_series / len(errors["ridge (tuned)"]),
        "forecast_win_rate": wins["ridge (tuned)"] / forecasts,
        "forecast_interval_coverage": coverage,
    }


# --------------------------------------------------------------------------- #
# Retrieval
# --------------------------------------------------------------------------- #
def evaluate_retrieval(cases: list[Case] = ALL_CASES) -> dict[str, float]:
    """How relevant is what the RAG layer hands the reasoning agents?

    Each labelled query goes through the real parser, then the retrieval tool
    exactly as the context agent calls it. A retrieved passage about a
    different crop is counted against it: it is not neutral padding, it is
    evidence about the wrong market that the LLM may quote.
    """
    from app.nlp import pipeline
    from app.rag.faiss_store import get_store
    from app.tools.vector_tool import retrieve_context

    store = get_store()
    seasonal_crops = {
        doc.metadata.get("commodity") for doc in store._documents
        if doc.metadata.get("type") == "seasonal_summary"
    }

    crop_docs = right_crop = 0
    price_docs = right_place = 0
    seasonal_needed = seasonal_found = 0
    clean_queries = scored_queries = 0
    for case in cases:
        if not case.crop:
            continue
        parsed = pipeline.run(case.query)
        location = ", ".join(p for p in (parsed.location.district, parsed.location.state) if p)
        result = retrieve_context(
            case.query, crop=parsed.crop, location=location or None,
            intent=parsed.intent,
        )
        hits = result.data["hits"] if result.ok else []
        scored_queries += 1
        wrong = 0
        for hit in hits:
            meta = hit["metadata"]
            commodity = meta.get("commodity")
            if commodity:
                crop_docs += 1
                right_crop += commodity == case.crop
                wrong += commodity != case.crop
            if meta.get("type") == "price_record" and commodity == case.crop and (
                case.district or case.state
            ):
                price_docs += 1
                right_place += (
                    meta.get("district") == case.district if case.district
                    else meta.get("state") == case.state
                )
        clean_queries += wrong == 0
        if case.crop in seasonal_crops and case.intent in ("trend_analysis", "sell_advice"):
            seasonal_needed += 1
            seasonal_found += any(
                h["metadata"].get("type") == "seasonal_summary"
                and h["metadata"].get("commodity") == case.crop
                for h in hits
            )

    crop_precision = right_crop / crop_docs if crop_docs else 1.0
    clean_rate = clean_queries / scored_queries if scored_queries else 1.0
    seasonal_recall = seasonal_found / seasonal_needed if seasonal_needed else 1.0
    place_precision = right_place / price_docs if price_docs else 0.0

    banner(f"Retrieval quality (top {get_settings().rag_top_k}, {scored_queries} queries)")
    print(f"  corpus                        {len(store)} documents, encoder {store.encoder_name}")
    print(f"  crop precision                {crop_precision:.3f}  ({right_crop}/{crop_docs} "
          "crop-specific passages about the asked crop)")
    print(f"  queries with no wrong-crop    {clean_rate:.3f}  ({clean_queries}/{scored_queries})")
    print(f"  seasonal note recall          {seasonal_recall:.3f}  ({seasonal_found}/"
          f"{seasonal_needed} trend/sell questions about a crop with a note)")
    print(f"  price-record place precision  {place_precision:.3f}  ({right_place}/{price_docs})")
    return {
        "retrieval_crop_precision": crop_precision,
        "retrieval_clean_rate": clean_rate,
        "retrieval_seasonal_recall": seasonal_recall,
        "retrieval_place_precision": place_precision,
    }


# --------------------------------------------------------------------------- #
# Grounding
# --------------------------------------------------------------------------- #
def evaluate_grounding(cases: list[Case] = ALL_CASES) -> dict[str, float]:
    """Audit every rupee figure the pipeline emits for traceability.

    This is the claim that matters most: a price a farmer acts on must come
    from a record, not from the model. The audit runs the whole pipeline and
    inspects the fact-check verdicts it produced.
    """
    import re

    from app.agents.orchestrator import get_orchestrator
    from app.schemas import QueryRequest

    orchestrator = get_orchestrator()
    total_claims = 0
    grounded_claims = 0
    unsupported: list[tuple[str, str]] = []
    leaked: list[tuple[str, str]] = []
    latencies: list[float] = []

    price_pattern = re.compile(r"(?:Rs\.?|₹|रुपये|रुपिया|टाका|ரூபாய்)\s*([\d,]+)")

    for case in cases:
        started = time.perf_counter()
        response = orchestrator.run(QueryRequest(query=case.query))
        latencies.append((time.perf_counter() - started) * 1000)

        for claim in response.fact_check_claims:
            total_claims += 1
            if claim.status == "insufficient_evidence":
                unsupported.append((case.query, claim.claim))
            else:
                grounded_claims += 1

        # Independent check: no figure may survive in the answer that the
        # fact-checker rejected.
        rejected = {
            match.group(1).replace(",", "")
            for claim in response.fact_check_claims
            if claim.status == "insufficient_evidence"
            for match in [re.search(r"Rs\s*([\d,.]+)", claim.claim)]
            if match
        }
        for text in (response.answer, response.english_answer, response.hindi_answer):
            for found in price_pattern.findall(text or ""):
                if found.replace(",", "") in rejected:
                    leaked.append((case.query, found))

    rate = grounded_claims / total_claims if total_claims else 1.0

    banner("Grounding audit")
    print(f"  queries run            {len(cases)}")
    print(f"  price/derived claims   {total_claims}")
    print(f"  traceable to a source  {grounded_claims}  ({rate:.1%})")
    print(f"  unsupported claims     {len(unsupported)}")
    print(f"  unsupported figures that reached the answer: {len(leaked)}")

    if unsupported[:5]:
        print("\n  Sample unsupported claims:")
        for query, claim in unsupported[:5]:
            print(f"    {claim}  ←  {query[:48]}")
    if leaked:
        print("\n  \033[31mLEAKED into the answer:\033[0m")
        for query, value in leaked[:10]:
            print(f"    {value}  ←  {query[:48]}")

    banner("End-to-end latency (offline, no network)")
    ordered = sorted(latencies)
    print(f"  mean {statistics.mean(latencies):.0f} ms · "
          f"p50 {ordered[len(ordered) // 2]:.0f} ms · "
          f"p95 {ordered[int(len(ordered) * 0.95)]:.0f} ms · "
          f"max {ordered[-1]:.0f} ms")

    return {"grounded_rate": rate, "leaked": float(len(leaked))}


# --------------------------------------------------------------------------- #
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nlp", action="store_true")
    parser.add_argument("--forecast", action="store_true")
    parser.add_argument("--grounding", action="store_true")
    parser.add_argument("--retrieval", action="store_true")
    parser.add_argument("-v", "--verbose", action="store_true", help="list every error")
    parser.add_argument("--set", default="dataset", choices=("dataset", "challenge", "holdout-v1", "holdout",
                                                          "holdout-v3"),
                        help="which labelled queries the NLP evaluation runs on")
    args = parser.parse_args()

    run_all = not (args.nlp or args.forecast or args.grounding or args.retrieval)
    results: dict[str, float] = {}

    banner("Evaluation set")
    for key, value in summary().items():
        print(f"  {key:<20} {value}")

    if run_all or args.nlp:
        cases = case_set(args.set)
        print(f"  {'nlp case set':<20} {args.set} ({len(cases)} queries)")
        results.update(evaluate_nlp(cases, verbose=args.verbose))
    if run_all or args.forecast:
        results.update(evaluate_forecast())
    if run_all or args.retrieval:
        results.update(evaluate_retrieval(case_set(args.set)))
    if run_all or args.grounding:
        results.update(evaluate_grounding(case_set(args.set)))

    banner("Against the report's targets")
    failures = []
    for metric, target in TARGETS.items():
        if metric not in results:
            continue
        value = results[metric]
        ok = value >= target
        mark = "\033[32mPASS\033[0m" if ok else "\033[31mFAIL\033[0m"
        print(f"  {metric:<22} {value:>7.3f}  target ≥ {target:<6}  {mark}")
        if not ok:
            failures.append(metric)

    if results.get("leaked", 0) > 0:
        print(f"  {'no leaked figures':<22} {'':>7}  target = 0       \033[31mFAIL\033[0m")
        failures.append("leaked")

    print()
    if failures:
        print(f"\033[31m{len(failures)} metric(s) below target: {', '.join(failures)}\033[0m")
        return 1
    print("\033[32mAll measured metrics meet their targets.\033[0m")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
