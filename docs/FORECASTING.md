# Price forecasting

Section 6.2 of the report names the limitation plainly: the EMA model smooths,
it does not learn, so it cannot capture the harvest cycles and policy shocks
that actually move mandi prices. Section 6.3 asks for a trained time-series
model. This is that model.

The EMA triple is **not** removed. It still classifies the trend, because the
response schema exposes it and because three moving averages explain themselves
to a farmer in a way a fitted model does not. What it could never do is say
where prices are going. That is the forecaster's job, and the two answer
different questions.

## Models

| Model | When it runs | Notes |
|---|---|---|
| `ridge-ar` (tuned) | default | Ridge autoregression, penalty chosen per series, conformal interval |
| `lstm` | when PyTorch is installed | Single-layer LSTM, trained per request |
| `seasonal-naive` | fewer than 12 observations | The honest baseline |

### Ridge autoregression

Features per day, built from the standardised series:

- lags at 1, 2, 3, 5, 7 and 14 days — yesterday, the last few days, the weekly
  arrival rhythm, and a fortnight
- a 7-day rolling mean
- the first difference, giving the immediate direction of travel
- annual seasonality as a sine/cosine pair, so the harvest cycle can be placed
  without a discontinuity at the year boundary

Coefficients come from the ridge normal equations, `(XᵀX + λI)⁻¹Xᵀy`, solved by
Cholesky decomposition. The penalty is raised progressively if the system is
ill-conditioned, which happens whenever a price series is flat enough to make
the lag features collinear — common, and therefore handled rather than allowed
to raise.

Multi-step forecasts are produced recursively: each prediction is appended to
the history and becomes an input to the next step.

**The penalty is chosen per series.** One λ does not suit every series: what
steadies a volatile tomato series over-smooths a slow wheat one. For each of
λ ∈ {0.1, 0.3, 1, 3} the model is refitted on the history before each of the
last four week-long windows and scored on that window; the best λ is used. No
data after the forecast origin is involved, so this is model selection, not
tuning to an evaluation.

**The calendar is passed in.** The seasonal pair is computed from the day of
the year. Production used to call the model without it, so "annual" season
counted days from the start of whatever window it was given; the forecast tool
now passes the series' first date.

**Why the series is standardised.** Crop prices span sugarcane at ~₹340 and
garlic at ~₹7,800 per quintal. Fitting on raw levels would make a single ridge
penalty mean something completely different for each crop.

**Why pure Python.** It keeps the trained forecaster in the default install.
A model that only runs once someone has installed NumPy and PyTorch is a model
most deployments will never actually run.

### LSTM

A single-layer LSTM over a 14-day sliding window, 32 hidden units, trained for
120 epochs per request with Adam. Deliberately small: the goal is to capture
non-linear dynamics the linear model cannot, not to reach research accuracy
inside a web request. The seed is fixed, so the same input gives the same
forecast.

## Honesty about accuracy

`eval/run_eval.py --forecast` forecasts 50 crop–district series from twelve
monthly origins fixed in the calendar, 7 days ahead — 600 forecasts:

| Model | MAPE | Forecasts that beat naive | Series that beat naive | 95% interval held |
|---|---|---|---|---|
| Naive (last week's mean) | 2.04% | — | — | 99.6% |
| Ridge, fixed λ = 1 | 0.96% | 493/600 | 50/50 | 98.4% |
| Ridge, tuned λ | 0.92% | 495/600 | 50/50 | 96.7% |

It used to forecast each series once, from today. That score moved with the
calendar — 91.4% of series beat naive in August, 77.1% in November, with no
code change — because a single week of a seasonal curve decided it. At the
seasonal turning points any trend-following model overshoots and the naive
rule wins, so an evaluation that samples a few origins says little about the
model.

**What did not work.** A validation-weighted ensemble — ridge, damped Holt,
damped drift and two naive rules, weighted by inverse squared validation error
(Bates–Granger) — scored 1.03–1.08% MAPE across cutoffs and fold counts, worse
than ridge alone. On series this smooth the extra components mostly added
validation noise to the weights. It was not shipped.

Every forecast is also backtested on a held-out final 20% of its own series
and reported next to a naive baseline on the same split:

```json
{
  "model_name": "ridge-ar",
  "mape": 1.24,
  "baseline_mape": 2.19,
  "beats_baseline": true,
  "confidence": 0.71
}
```

Confidence blends absolute accuracy with *skill* — how much the model improves
on the baseline — and scales both by how much training data existed. A model
that cannot beat guessing is explicitly not trusted more than guessing, and the
UI says so in words: *"no better than a naive guess, so treat this as weak."*

This matters because the Sell Decision agent weighs the forecast. Without the
skill term, a confidently-drawn but useless projection would move real advice.

## Prediction intervals

The interval is calibrated on the series' own recent past (split-conformal):
the tuned model's errors on the last eight week-long validation windows are
divided by √t, and the half-width is their 95th percentile — with the
finite-sample correction, `⌈0.95 (n + 1)⌉`-th smallest — times √t. The √t term
is the random-walk result: a 14-day forecast is not as certain as a 1-day
forecast, and the chart draws that widening band.

The residual-based interval it replaced (`1.96 σ √t`, σ from the training fit)
still applies to the plain ridge and short series. It held 98.4% of outcomes
when it claimed 95% — honest, but wider than needed; the calibrated interval
holds 96.7% and is about a fifth narrower.

## Fact-checking a forecast

A forecast figure is a model output, not a government record, so it can never
be `verified`. It is `partially_verified`, with the model, its training window
and its backtested error recorded as the evidence:

> `Forecast value of Rs 2380 per quintal` — *point forecast at day 7 from the
> ridge-ar model trained on 90 days, backtested error 1.2%*

An earlier version had no rule for forecast values at all, so the fact-checker
classified them as unsupported and deleted the very sentence the forecasting
agent had just produced. The regression test
`test_a_forecast_value_is_traceable_not_a_hallucination` exists to keep that
from returning.

## Weekly retrain on real prices

With the price history database ([DATABASE.md](DATABASE.md)) the forecaster
also learns from real series. Once a week, `python -m app.jobs.retrain_forecasts`
takes every crop–district series with at least 42 real days in the last 180,
backtests the tuned ridge model on the last 4 weeks, one week at a time,
against the naive forecast, and stores both errors, the interval coverage and
the penalty it chose.

When a forecast runs on a series' real prices, it uses that stored penalty
instead of choosing one per request, and quotes the backtest in the answer:
*"Weekly retrain on real prices (08 Dec 2026): backtest error X% against Y% for
a naive forecast, over the last 4 weeks."* A run older than 8 days is ignored.

No real-price scores exist yet: they need six weeks of daily loads. The table
above is still measured on the sample series.

## Limitations

- Recursive multi-step forecasting compounds error; beyond about two weeks the
  interval is wide enough that the point value carries little information.
- The model sees only price history. Arrival volumes, MSP announcements and
  export policy all move prices and none of them are inputs.
- The offline dataset is smooth by construction, so backtested errors on it are
  flattering. Real Agmarknet series are noisier, and the reported MAPE on live
  data will be higher. The weekly retrain will measure it, once six weeks of
  real prices are stored.
- The LSTM trains per request rather than from a persisted checkpoint, which
  bounds how large it can usefully be.
