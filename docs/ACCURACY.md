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
| `holdout_v3` | 125 | before the December 2026 pass | after its second run | see below |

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

### Answering what was asked (knowledge-base RAG)

The retrieval figures above are about evidence for a *price* answer. Farmers
also ask things a price does not answer — the support price, when a crop is
cheapest, how to store it, what the mandi deducts — and the original system
answered every one of them with a mandi rate. The knowledge-base layer (see
[ARCHITECTURE.md](ARCHITECTURE.md#answering-knowledge-questions)) is measured
by `eval/rag_eval.py`, which asks the question a farmer would: *was I told
what I asked, in my language?* Each case names the card that answers it and
facts the answer must state.

**Protocol.** The 164-question development set (`eval/rag_cases.py`) was
written before the knowledge base existed and then used to build it. The
148-question holdout (`eval/rag_holdout.py`) was written blind, in all seven
languages, and scored **once, untouched, on 28 November 2026**. The original
system (commit `cbf20de`) was scored on both from a worktree with
`--answers-only`, which reads only the answer text.

| Unseen holdout, first run (148 questions) | Original system | Knowledge base |
|---|---|---|
| Whole answer right | 14.9% | **74.3%** |
| Knowledge questions answered with the fact (105) | 2.9% | **68.6%** |
| Market questions still answered with their price (20) | 95.0% | 90.0% |
| Answered in the language asked | 95.3% | 95.3% |
| Right answer mode (knowledge, market, overview, ask, decline) | — | 75.7% |
| Answered from the right card | — | 69.5% |

It narrowly missed its own 75% gate. Finding the answering card, first in the
list (Hit@1), with each part of the retriever on its own:

| Retriever | Dev set (164), at that time | Holdout, first run (105 answerable) |
|---|---|---|
| Dense vectors only (384-d hashing encoder) | 0.214 | 0.219 |
| BM25 keywords only | 0.748 | 0.695 |
| Hybrid: BM25 + dense | 0.763 | 0.676 |
| Hybrid + detected topic | **1.000** | **0.857** |

The dense encoder is a hashing stand-in, so keywords carry the retrieval; the
detected topic is what lifts it, and it is also where the first run failed.

**What the first run showed, and what changed.** Most misses were knowledge
questions phrased between the fixed phrases — words in the middle ("pyaz ko
lambe samay tak kaise surakshit rakhe"), or a different verb ("धान सरकार
कितने में खरीदेगी" — *at what price will the government buy paddy*). Fixes,
all general rather than per-question:

1. **Cue pairs** in any order and with words between them: *when* + *cheap /
   arrives* is a season question; *where* + *grown* too; *how* + *keep*,
   *how long* + *keep / last* and *green* + *keep* are storage; *government*
   + *buy* is the support price and *government* + *sell* (or *how*, or
   *papers*) is procurement; two units are a conversion; *why* + *customer*
   is the retail gap. Rise and fall are deliberately not cues: "when will it
   rise" asks for a forecast.
2. **A topic word in a plain price question stays a price question** —
   "wheat price per kg in Patna", "season ka pehla aam kya bhav hai" — unless
   it asks *why* or *when*.
3. **Planning:** a place with no crop and a market word gets the overview of
   that place's rates; a place inside a question about something else ("the
   capital of Bihar") gets a polite decline instead of prices.
4. **Language detection:** one non-crop Hindi word is enough when nothing in
   the question is English ("rate batao", "tum kaun ho"); Bhojpuri *-ेला*
   verbs and Marathi *-ायचे*, *-साठी* and romanised genitives ("mungachi")
   count; a crop or place name is never read as an inflection (इलायची is
   cardamom, "Pollachi" a town).
5. **Crops:** romanised "aam" is mango only beside a market word; Marathi
   genitives on crop names are read ("mungachi" → moong).

Every fix was checked against the four NLP sets as well, so none of them
regressed (holdout-v1 language accuracy rose from 0.986 to 0.993).

**After the fixes** — development data now, not an estimate: 164/164 on the
development set and 148/148 on the former holdout (answer, language, mode,
topic and card). One holdout label changed after the first run: "weather
tomorrow in Pune" expected a decline, and the service now answers weather
questions with the forecast (tagged `relabelled` in the file). The next
unseen figure needs a new holdout.

### The December 2026 pass: fresh questions before and after

Every development set already scored 100%, so a better number could only mean
something on questions the system had never been tuned against. Two sets were
written for the pass **before any of its code changed**, and committed first
(`f1a0f78`):

- `eval/holdout_v3.py`, 125 questions in seven languages leaning on what real
  questions carry and the older sets rarely do: the mandi town instead of the
  district (Lasalgaon, Pollachi, Unjha, Azadpur), old place names (Gurgaon,
  Allahabad, Mysore, Burdwan), PIN codes, romanised Hindi, spelling slips, and
  five crops outside the 73 then covered (tagged `uncovered-crop`);
- `eval/rag_holdout_v2.py`, 85 knowledge questions on cards the first RAG
  holdout never asked about (procurement, warehouse loans, FPOs, mandi
  charges, retail prices), more Bhojpuri and Maithili, place-changing
  follow-ups, and market questions salted with knowledge words.

Each was scored before the pass and again after it, with **only totals read
in between**, so no fix could lean on a particular question.

| | Before the pass | After the pass |
|---|---|---|
| Understanding the question (125) | **80.8%** | **93.6%** |
| — intent / language / crop / place | 89.6 / 96.8 / 94.4 / 97.4% | 96.8 / 98.4 / 98.4 / 100% |
| Knowledge answers (85) | **90.6%** | **90.6%** |
| — answered from the right card | 81.4% | 83.1% |

The honest reading: **80.8% is an unseen figure** for the system before the
pass. **93.6% is optimistic**: the same developer wrote the set and the fixes,
and some phrasings the pass added are close to ones in the set, even though
its failures were never read until the second run. One of its sentences was
also spot-checked by hand once during the pass (no change followed). The
knowledge answers did not move on that second run; the routing did, slightly.

What the pass changed, each a class of question rather than one sentence:

- **35 more commodities** (73 → 108): horse gram, cowpea, linseed, niger seed,
  safflower, guar, seed spices (coriander seed, fennel, ajwain, methi seed,
  dry ginger, tamarind), eleven vegetables, sapota, custard apple, amla,
  jackfruit, muskmelon, pear, walnut, raisins, makhana, cashew, jasmine and
  marigold, each named in all seven languages, with a season card that
  states months only where they hold across the growing states. Niger seed
  and safflower have an MSP the table does not carry yet; they are marked so
  the service never tells a farmer "there is no MSP".
- **A crop word beats a place it resembles**: kathal is jackfruit, not
  Kaithal; karela is not Kerala; भिंडीला is okra, not Bhind; "apply for a
  subsidy" is not a question about apples. A place written out exactly, or
  one that explains more of the word (நெல்லையில் is Nellai, not paddy), still
  wins.
- **About 200 more mandi towns and native-script spellings** (तरावड़ी, Tiptur,
  Sinnar, गोहाना, Bodinayakanur …), with town names that are also ordinary
  words (हिलसा the fish, लश्कर "army", बीना a name) counted only with a
  market around them.
- **A place name shared by two states follows the question's language**:
  a Marathi speaker's औरंगाबाद is Chhatrapati Sambhajinagar.
- **Phrase families** for trend ("kab sudhrega", "how is it moving", "असर"),
  sell ("what should I do", "क्या करूं", "विकावं की थांबावं") and buyer
  questions ("कहां बेचीं", "পাইকার", "யாருக்கு விற்பது") in every language;
  romanised Hindi with a crop name ("jalandhar aloo mandi rate"); Bhojpuri
  "कि ना" and Maithili "नहि", "एखन"; Marathi crop names and the fused -ला.
- **Topic cues** where a language had almost none (Bengali and Tamil had one
  to four for most topics), and "which mandi" kept as a market question even
  beside "MSP" or "transport".
- **A named district leads the answer.** Prices are ranked by what the farmer
  takes home after transport, so "पुण्यात?" (in Pune?) was answered with an
  Ahilyanagar mandi described as "near Pune". The answer now opens with the
  best mandi in the district asked about and lists the neighbours after it.
  This was also the one question on the first RAG holdout that had begun to
  fail as the synthetic prices moved with the date.

After the second run both sets were fixed against, so they are development
data now: 123/125 and 85/85. The two NLP misses left are labels a reader
could dispute (a Bhojpuri buyer question with no buyer word, and a Motihari
question in Hindi-shaped Bhojpuri). The PIN code inside a three-digit region
shared by two districts (413512 is Latur; the region, 413, is Solapur's) is
fixed since with a short table of exact six-digit codes for such regions
(`gazetteer.PINCODE_EXACT_DISTRICTS`). Still open: eggs, which are in
Agmarknet but are not a crop. The next unseen figure needs another fresh set,
ideally written by someone else.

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

Found while finishing the knowledge base and testing the app in a browser
(November 2026):

- Tamil **நெல்லுக்கு** ("for paddy") was read as the town Nellai: the stem
  rule dropped a final ை, which Tamil never does before a case ending.
- Market answers in **Marathi, Bengali and Tamil carried a Hindi weather
  note** — the weather tool writes its summary in English and Hindi only.
  Weather sentences are now built per language from the forecast's figures.
- A weather question asked after a crop question became a **price answer for
  that crop**: the conversation carried the crop into it. Weather questions
  now keep the place and never the crop.
- The service **sent the client's IP address to a geolocation API even
  offline**, and even the loopback address `::1`; it now does so only when
  `IP_GEOLOCATION=1`, never offline, never for a private address.
- On a phone the chat page grew **3,700 px wide** once an answer cited a long
  card: unwrapped passage text set the width of the page's only grid column.

## Caveats

- One person wrote the labels. A second annotator would find some to disagree
  with, especially intent on genuinely mixed questions (tagged `hard`).
- The holdouts are 100–141 questions; a single query moves v2 by 1%.
- Bhojpuri and Maithili are the thinnest sets (4–10 queries each).
- Forecasting is measured on synthetic reference series (see above).
- The RAG holdout is 148 questions written by the same person; it has been
  fixed against since its first run, so only that run is an unseen figure.
- The December 2026 sets were written by the developer who made the pass's
  fixes; their "after" figures are optimistic, and both have been fixed
  against since.
- Nothing here is a field accuracy figure: that needs logs from real farmers.

## Reproduce

```bash
cd ai-service
.venv/bin/python -m eval.run_eval --nlp --set holdout -v     # or dataset, challenge, holdout-v1
.venv/bin/python -m eval.run_eval --retrieval --set challenge
.venv/bin/python -m eval.run_eval --forecast
.venv/bin/python -m eval.run_eval --grounding --set challenge
.venv/bin/python -m eval.rag_eval -v                          # knowledge base, development set
.venv/bin/python -m eval.rag_eval --set holdout -v            # the former RAG holdout
.venv/bin/python -m eval.run_eval --nlp --set holdout-v3 -v  # the December 2026 set
.venv/bin/python -m eval.rag_eval --set holdout-v2 -v         # the December 2026 RAG set
.venv/bin/python -m eval.report                               # refreshes the Accuracy page
```

The original parser's figures were produced by running the same scoring over
the four sets in a checkout of commit `a2d984c`; they are carried in the
`history` section of `frontend/src/data/accuracy.json`.
