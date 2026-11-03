# Accuracy

What this system gets right, measured on questions it was not built around,
and how each figure was produced.

## Why the old numbers meant little

The original evaluation set (`eval/dataset.py`, 124 queries) scored 100% on
every metric. It was written alongside the parser, so it measured whether the
parser handled the phenomena it was built for. A first blind test showed what
that hid:

| Blind challenge set, original parser | |
|---|---|
| Whole question right (every labelled field) | **21.6%** |
| Crop | 50.9% |
| District / state | 17.9% |
| Intent | 89.2% (trend questions: 47% recall) |
| Language | 91.4% |

The parser knew 15 crops and 54 districts in 6 states, while answering in
Marathi, Bengali and Tamil — but with no district in Maharashtra, West Bengal
or Tamil Nadu. A Nashik farmer asking in Marathi was silently answered about
Patna.

## Protocol

Four labelled sets, each with a different relationship to the code:

| Set | Size | Written | Used to fix? | What its score means |
|---|---|---|---|---|
| `dataset` | 124 | alongside the original parser | yes | regression floor |
| `challenge` | 222 | blind, before reading the lexicon | yes | development set |
| `holdout_v1` | 141 | after the challenge fixes | after its first run | first run = unseen |
| `holdout` (v2) | 100 | after every fix above | after its first run, 3 bugs | first run = unseen |

A holdout is scored **once, untouched**, and that first run is the number
quoted as unseen. Fixing anything it exposed turns it into development data.
Both holdouts deliberately include market towns, crops and phrasings that were
never added (tagged `known-gap`: Byadagi, Tiptur, kinnow, cardamom, mushroom,
makhana), so the score shows coverage limits instead of hiding them.

Labels are Agmarknet commodity names (`Paddy(Dhan)(Common)`, not "rice", for
धान — a farmer selling paddy quoted the price of milled rice would be misled by
about half), and official district names (Prayagraj for Allahabad, Purba
Bardhaman for Burdwan). A question is right only if every labelled field is.

## Results

### Understanding the question

Original parser (commit `a2d984c`) against this version, same harness:

| Set | Original | This version | |
|---|---|---|---|
| `challenge` (dev, 222) | 21.6% | 100% | development set — expected high |
| `holdout_v1` (141) | 9.9% | **78.7%** first run → 96.5% after fixes | |
| `holdout` v2 (100) | 13.0% | **85.0%** first run → 88.0% after 3 fixes | |
| `dataset` (124) | 100% | 100% | |

The unseen figure is **85.0%** of questions fully right on holdout v2, against
13.0% for the original parser. Per field on that first run:

| Field | Original | This version |
|---|---|---|
| Crop | 42.0% | 97.0% |
| District / state | 16.7% | 95.5% |
| Intent | 78.0% | 94.0% |
| Language | 91.0% | 97.0% |

Holdout v2's 15 first-run misses were: 5 deliberate gaps (mushroom, egg,
makhana, तरावड़ी written in Devanagari, Tiptur), 4 genuinely ambiguous intents
("क्या असर होगा", "how are arecanut prices moving?"), 2 romanised-Hindi queries
with no function word ("jalandhar aloo mandi rate", read as English), and
4 bugs. Three of the bugs were then fixed — which is why v2 is now development
data:

- folding shortened `badh` to `bad`, which then had to stand alone, so "badha"
  (rose) was missed;
- वाशीमध्ये ("in Vashi") folded into something that begins with Washim, and the
  longer district won; the matcher now prefers the reading that leaves a real
  case ending;
- the Maithili कियो किनत ("will anyone buy") was read as Hindi.

### Retrieval (RAG)

How relevant is what the retrieval layer hands the reasoning agents? Each
labelled query runs through the real parser, then the retrieval tool exactly as
the context agent calls it (`eval/run_eval.py --retrieval`). Challenge set:

| Metric | Plain similarity search | Now |
|---|---|---|
| Crop-specific passages about the asked crop | 34.9% | 100% |
| Answers with no passage about a different crop | 28.3% | 100% |
| Crop's seasonal note retrieved (trend and sell questions) | 22.2% | 100% |
| Price records from the asked district (or state) | 5.8% | 100% |

On holdout v2 crop precision is 96.5%: the misses are queries whose crop is
not in the table, so retrieval cannot anchor on it.

What changed:

1. **Anchored retrieval.** With the crop and place resolved, passages about a
   different crop are dropped — they are not neutral padding but evidence about
   the wrong market. Price records from the asked district (then state) and
   recent days are boosted, and so is the crop's seasonal note for trend and
   sell questions. The result is kept mixed: at most three price records, one
   seasonal note, the rest general market notes.
2. **A probe in the corpus' language.** The corpus is English; a Tamil
   question shares no characters with it. The probe restates what the parser
   found — the crop's English name, the place, and what kind of answer is
   wanted.
3. **Local history on demand.** The default corpus covers five districts. The
   first question about a (crop, district) pair indexes that district's last 30
   days, so a Nashik question is answered from Nashik.
4. **More knowledge.** Seasonal notes for 40 crops (was 5) and six more market
   notes (MSP, eNAM, cold storage, grading, commission, weather shocks).
5. **Speed.** Documents are indexed by crop, so an anchored search scores only
   what it could return. End-to-end latency fell from 33 ms to about 20 ms.

### Forecasting

The old evaluation forecast each series from a single origin — today. The
score therefore moved with the calendar: 91.4% of series beat the naive
baseline in August, 77.1% in November, with no code change. It now runs twelve
monthly origins across a year, fixed in the calendar, 50 crop–district series,
7 days ahead — 600 forecasts:

| Model | MAPE | Forecasts that beat naive | Series that beat naive | 95% interval held |
|---|---|---|---|---|
| Naive (last week's mean) | 2.04% | — | — | 99.6% |
| Ridge, as shipped | 0.96% | 493/600 | 50/50 | 98.4% |
| **Ridge, tuned** | **0.92%** | **495/600** | **50/50** | **96.7%** |

The tuned ridge chooses its penalty per series on the series' own last four
weeks — no data after the forecast origin is involved — and calibrates its
interval on the same validation windows (split-conformal, finite-sample
corrected). The shipped interval was honest but wider than needed: day-7 width
fell from 11.0% to 9.0% of the price, still covering 96.7% of outcomes.

What did not work: a validation-weighted ensemble of ridge, damped Holt,
damped drift and two naive rules scored 1.03–1.08% MAPE — worse than ridge
alone on these series — and was not shipped. It is recorded in
`docs/FORECASTING.md`.

All of this is measured on the bundled reference series, which are smoother
than real mandi prices. The comparison with the naive forecast on the same
series is the meaningful number; the absolute error is not a field claim.

### Grounding

Unchanged, and re-verified on the new questions: 610 price figures in answers
to the challenge set, 100% traceable to a record, the trend model, the
forecast, or arithmetic over them, and 0 unsupported figures reaching an
answer.

## Bugs found on the way

- **Normalisation ate Indic vowel signs.** A regex `\w` treats ा and ी as
  punctuation, so सरसों was folded to "सरस". Caught on the first smoke test; the
  normaliser now keeps every letter, digit and combining mark.
- **गया is a district and a verb.** "टमाटर सस्ता क्यों हो गया" ("why has tomato
  become cheap") resolved to Gaya. Names that are also words (गया, गुना "times",
  Kota "quota", mandi "market") now need a place context.
- **A crop word inside a place name.** পাট (jute) begins পাটনা (Patna), நெல்
  (paddy) begins நெல்லை (Tirunelveli), and शिमला मिर्च is capsicum, not Shimla.
- **"Best mandi" was the best sticker price.** A Nashik onion answer
  headlined Valsad, in Gujarat, for Rs 7 a quintal more than Lasalgaon — less
  than the trip costs. With the farmer's district known, mandis now rank by
  what the farmer takes home.
- **A stale service worker blanked pages.** Only the shell was precached, so a
  route not opened while online had no code offline, and a cached shell from an
  older build referenced chunks that no longer existed. The build now emits a
  precache manifest, and a failed chunk reloads once and then explains itself.
- **The forecast score depended on the day it was run.** See above.

## Caveats

- One person wrote the labels. A second annotator would find some to disagree
  with, especially intent on genuinely mixed questions (tagged `hard`).
- The holdouts are 100–141 questions; a single query moves v2 by 1%.
- Bhojpuri and Maithili are the thinnest sets (4–10 queries each).
- Forecasting is measured on synthetic reference series (see above).
- Nothing here is a field accuracy figure: that needs logs from real farmers.

## Reproduce

```bash
cd ai-service
.venv/bin/python -m eval.run_eval --nlp --set holdout -v     # or dataset, challenge, holdout-v1
.venv/bin/python -m eval.run_eval --retrieval --set challenge
.venv/bin/python -m eval.run_eval --forecast
.venv/bin/python -m eval.run_eval --grounding --set challenge
.venv/bin/python -m eval.report                               # refreshes the Accuracy page
```

The original parser's figures were produced by running the same scoring over
the four sets in a checkout of commit `a2d984c`; they are carried in the
`history` section of `frontend/src/data/accuracy.json`.
