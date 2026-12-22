# AI-Powered Local Agri-Market Intelligence and Farmer–Buyer Connect System

A multi-agent, multilingual, explainable AI platform that lets Indian farmers
ask about mandi prices, buyers and selling decisions in **their own language** —
Hindi, Bhojpuri, Maithili, Marathi, Bengali, Tamil or English — and answers them
from **live Government of India data**, never from the language model's memory.

Farmers can reach it through the web app or over **WhatsApp**, see a **trained
price forecast** for the week ahead, get a **weather-driven supply warning**,
and sell directly through a **farmer–buyer marketplace**. It understands
**108 Agmarknet commodities** and **555 districts in every state and union
territory with mandis**, however the farmer spells them.

> Sachin Chauhan (25CSM1S13) · M.Tech CSE, National Institute of Technology
> Warangal · Summer Internship Project

---

## The problem

India's agricultural output is not the bottleneck; what happens *after* the
harvest is. A farmer usually cannot find out which nearby mandi is paying best
for their crop today, or whether prices are likely to rise next week. Agmarknet
and eNAM publish the data, but as dense tables in English, with no
personalisation, no trend analysis and no answer to the only question that
matters: *should I sell now, or wait?*

This system closes that gap. It turns raw government price records into a
conversation in the farmer's own language, and shows its working.

## What makes it different

**Government data is the only source of truth for prices.** The LLM reasons and
explains; it is never permitted to produce a price. Every rupee figure in an
answer is traced back to a fetched record, a moving average over those records,
or arithmetic across them — and a dedicated Fact-Check Agent verifies that
claim by claim before the answer is released. Anything it cannot substantiate
is *stripped from the response*, not merely labelled.

**Every step is visible.** The reasoning trail is returned with each answer and
rendered in an Explainable AI panel. The farmer study in the report found this
to be the single most valued feature: seeing what the assistant checked is what
made participants willing to act on its advice.

**Accuracy is measured on questions it was not built around.** The test set
written with the parser scored 100% and meant little: on blind questions the
original parser got 13–22% of queries fully right. On a holdout scored once,
before any fix was made against it, this version gets **85%** — crop 97%,
district 95.5%, intent 94% — and an Accuracy page in the app shows every figure
with how it was measured. See [docs/ACCURACY.md](docs/ACCURACY.md).

**It answers the question that was asked.** "What is the MSP of wheat?",
"when is onion cheapest?", "how do I store potatoes?" and "will it rain in
Pune this week?" each get the fact — from a knowledge base of 151 cards
written in all seven languages, or a live Open-Meteo forecast — instead of a
mandi rate nobody asked for. A question with no crop gets crop buttons, not a
guess; every answer lists its sources, marked official or estimate, and offers
one-tap follow-ups that remember the crop and place. On 148 blind questions,
scored once, the original system answered **14.9%** correctly and this one
**74.3%**.

**It runs without any API keys.** With no credentials configured the service
still executes the complete pipeline — deterministic tool orchestration, a
384-dimensional hashing encoder in place of the transformer, a bundled
reference dataset, and grounded response templates. Responses are flagged
`degraded: true` and the UI says so plainly, so simulated figures can never be
mistaken for live government data.

---

## Architecture

Three tiers, communicating over REST.

```
┌─────────────────────────────────────────────────────────────┐
│  Presentation — React 18 + Tailwind + Framer Motion         │
│  voice chat · mandi board · trend charts · XAI panel        │
└───────────────────────────┬─────────────────────────────────┘
                            │ REST + JWT
┌───────────────────────────▼─────────────────────────────────┐
│  Business logic — Node.js + Express + MongoDB               │
│  auth · query history · price cache · API gateway           │
└───────────────────────────┬─────────────────────────────────┘
                            │ REST
┌───────────────────────────▼─────────────────────────────────┐
│  Intelligence — Python + FastAPI                            │
│  ReAct orchestrator · 13 agents · 7 tools · FAISS RAG       │
└───────────────────────────┬─────────────────────────────────┘
                            │
              Agmarknet API · eNAM · Tavily · Gemini 2.5 Flash
```

### The orchestrator and thirteen agents

| Agent | Responsibility |
|---|---|
| **ReAct Orchestrator** | Drives Thought–Action–Observation cycles; selects tools dynamically |
| **Intent Detection** | Classifies into `price_query`, `buyer_search`, `sell_advice`, `trend_analysis` |
| **Location Resolution** | Resolves via text → pincode → IP → GPS, then maps to nearby mandis |
| **Mandi Intelligence** | Fetches and normalises live Agmarknet records; finds the best-price mandi |
| **Buyer Connect** | Retrieves APMC and buyer contacts from eNAM |
| **Internet Search** | Pulls current trends, demand signals and farm news via Tavily |
| **Historical Context** | FAISS similarity search over indexed price history |
| **Price Prediction** | EMA-7/14/30 trend classification with volatility-aware confidence |
| **Price Forecasting** | Fits a trained model to the price history and projects it forward |
| **Weather Impact** | Turns the district forecast into an anticipated supply signal |
| **Reasoning** | Synthesises all evidence into a structured analysis |
| **Sell Decision** | Weighs trend, range position and cross-mandi spread into SELL/WAIT, with the threshold shifted for this farmer's storage, risk and track record (personalisation) |
| **Fact-Check** | Verifies each claim against government data; suppresses unsupported figures |
| **Answer Generation** | Writes the answer in the farmer's language, plus English and Hindi for the response schema |

### The seven tools

`mandi_prices` · `internet_search` · `resolve_location` · `historical_context` ·
`price_trend` · `price_forecast` · `weather_outlook`

The same tool implementations back both execution modes, so the offline
pipeline exercises exactly the code the live agent runs.

### Channels

| Surface | What it offers |
|---|---|
| Web app | Voice chat, mandi board, trend + forecast charts, XAI panel, marketplace |
| WhatsApp | The same answers over the channel rural India actually uses |

### Languages

हिंदी · भोजपुरी · मैथिली · मराठी · বাংলা · தமிழ் · English

Detection separates the four Devanagari languages by dialect markers, including
morphological ones. See [docs/LANGUAGES.md](docs/LANGUAGES.md).

---

## Running it

Requirements: **Python 3.11+** and **Node.js 20+**. That is all — MongoDB and
every API key are optional.

```bash
git clone https://github.com/chauhansachin13/AI_Agri_Market_Agent_Project.git
cd AI_Agri_Market_Agent_Project
./run.sh
```

That installs everything, builds the frontend, starts both services and prints
the URL — the whole app on **one port**, typically <http://localhost:4000>.

| Command | What it does |
|---|---|
| `./run.sh` | Build and serve everything on one port |
| `./run.sh dev` | Hot-reloading dev servers (Vite on 5173) |
| `./run.sh test` | Run all three test suites |
| `./run.sh status` | Report what is running, and on which ports |
| `./run.sh stop` | Stop everything it started |
| `docker compose up --build` | Same thing, in containers |

It picks a free port if the default is taken — worth knowing on macOS, where
AirPlay Receiver permanently occupies port 5000.

### Running the pieces separately

<details>
<summary>Manual, three-terminal setup</summary>

#### 1. AI service

```bash
cd ai-service
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-core.txt     # or requirements.txt for Gemini/FAISS
cp .env.example .env
OFFLINE_MODE=1 uvicorn app.main:app --reload --port 8000
```

#### 2. Backend gateway

```bash
cd backend
npm install
cp .env.example .env
npm run dev
```

#### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>.

</details>

## Beyond the report

Chapter 6.3 lists future work. All of it is built:

| Roadmap item | Status |
|---|---|
| WhatsApp Business API | Webhook with HMAC verification, bilingual replies |
| Regional languages | 7 languages, auto-detected, answered in their own script |
| Advanced price forecasting | Trained ridge autoregression (optional LSTM), backtested |
| Farmer–buyer marketplace | Listings, offers, accept/reject, priced against the mandi |
| Weather integration | Forecast → supply-shock signal feeding the sell decision |
| Federated personalisation | Local profile + clipped, noised, aggregated updates |

Plus things the report does not mention but a farmer needs:

- **All of India, however it is spelled.** 108 commodities named in all seven
  languages, 555 districts with their old names (Allahabad, Gurgaon, Calcutta)
  and the market towns farmers actually name (Lasalgaon, Unjha, Khanna,
  Koyambedu), 369 PIN regions, inflected forms (नाशिकमध्ये, কলকাতায়,
  சேலத்தில்) and typos ("tomatoe", "oinon"). See [docs/LANGUAGES.md](docs/LANGUAGES.md).
- **Retrieval that stays on your crop and mandi.** The RAG layer drops passages
  about other crops, prefers your district's own recent history (indexed on
  demand) and the crop's seasonal pattern, and keeps the context mixed: on blind
  questions, passages about the asked crop rose from 35% to 100%.
- **A forecaster tuned per series**, with a calibrated interval, evaluated on
  600 forecasts across a whole year rather than on one date.
- **Real price history.** The open API serves only today, so a daily job saves
  each day's feed in PostgreSQL, checks it (missing markets, late rows, tenfold
  jumps, modal outside min–max) and logs what it found. After 14 days a crop's
  trend and forecast run on real prices, and a weekly job retrains on them. An
  index on the series made the history query 88 times faster, measured with
  `EXPLAIN ANALYZE`. See [docs/DATABASE.md](docs/DATABASE.md).
- **Answers about MSP, seasons, storage, mandi charges and the weather.** A
  knowledge base (support prices with the Cabinet decision behind each, a
  seasonal pattern for every crop, 22 guides) behind hybrid BM25 + dense
  retrieval, and an answer plan that asks for a missing crop instead of
  guessing. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#answering-knowledge-questions).
- **A conversation, not one-off questions.** Follow-up buttons ("Sell or
  wait?", "Best month to sell") and typed follow-ups keep the crop and place
  of the answer before; a pill shows what is being carried, and ✕ drops it.
- **Your own district first.** The app opens on the farmer's district: the one
  saved on their profile, else one where their language is spoken (Pune for
  Marathi, Kolkata for Bengali, Chennai for Tamil), else Warangal, Telangana.
  The price board, the trend, today's prices on the home screen and any
  question that names no place start there; a place the question names still
  wins. When the district has no live price for a crop that day, the board
  shows the state's live prices and says so.
- **Weather where you are.** The home screen shows the home district's weather
  at once and asks the browser for its position. If the browser shares it, the
  card switches to the week's weather there, named after the nearest district.
  Only a position rounded to about 11 km leaves the browser, and nothing
  stores it.

- **Price alerts.** A standing watch — "tell me when wheat in Patna reaches
  ₹2,600" — evaluated against the cached feed, so nobody has to check the board
  every morning.
- **Net realisation.** Mandis are ranked by what the farmer actually takes
  home. The system's own market notes put transport at ₹40–90 per quintal, so
  quoting gross gaps sends people on trips that cost more than they gain.
- **Installable and offline.** A service worker caches the shell and the last
  good price responses, and marks cached figures with `X-From-Cache` so the UI
  can say the number may be stale. On a slow link it shows the kept page after
  3 s and the kept prices after 6 s, and it fetches the other pages' code only
  once the page is idle (never on 2G or data saver). Installable to an Android
  home screen.
- **Light first load.** The page draws a static frame before its script runs,
  scripts and styles go out brotli-compressed (334 KB to about 90 KB), and the
  home screen makes four API calls: one for all six crops' rates, instead of
  twelve.
- **Phone and desktop.** A phone gets a bottom bar and one-hand sheets. A
  laptop (1024px and wider) gets a navigation rail, a wide screen (1280px and
  wider) a drawer with the full page names. Both have an ask box in the top
  bar of every page (press `/` to type in it; it offers the questions asked
  before), the answer language beside it, a full-height chat with the
  reasoning next to it, and the price board as a table that sorts by any
  column, finds a mandi by name and keeps its headings in view.
- **Share, print, alert.** Any price board, trend or answer goes out as a
  short message through the phone's share sheet (WhatsApp included) or the
  clipboard; a price board prints clean; "Alert" on the board opens a price
  alert for that crop; and the questions people ask next about a price are
  one tap away under it.

### How personalisation stays private

The report asks for personalisation "without centralizing sensitive personal
data". What makes that true rather than aspirational:

1. The profile is sent per request and **never stored** by either service.
2. A client's contribution to the shared model is a **four-number summary** —
   dispositions, not events.
3. It is **clipped** to a bounded norm, so no one farmer can move or poison the
   shared model.
4. **Laplace noise** calibrated to that bound is added *before* it leaves,
   giving local differential privacy. Clipping happens first; noising first
   would shrink the noise along with the signal and void the guarantee.
5. Rounds with **fewer than three clients are refused**, since averaging two
   updates would let the server infer an individual's.

Scope, honestly: this implements the aggregation protocol and its privacy
properties, and the server genuinely cannot reconstruct an individual's history
from what it receives. It is not a distributed training system — there is one
process, and rounds are simulated by passing updates in. The privacy argument
is about *what is transmitted*, which is the part that matters and the part
the tests check.

## Deploying it

The gateway serves the built frontend, so the whole product is **two services**:
the Python AI service, and one Node service that is both the API and the web
app. Neither needs a secret to boot.

### Render (one click, free tier)

The repo ships a [`render.yaml`](render.yaml) blueprint:

1. Render dashboard → **New** → **Blueprint** → pick this repo
2. Deploy

It wires the gateway to the AI service automatically and generates a
`JWT_SECRET`. Add any API keys afterwards in the dashboard — the app runs
offline against its bundled dataset until you do, and labels every answer
accordingly.

### Azure (Container Apps + PostgreSQL)

Live at <https://agri-web.salmontree-062a03ef.uaenorth.azurecontainerapps.io>.

[`infra/azure/main.bicep`](infra/azure/main.bicep) describes the whole Azure
deployment as code, and [`infra/azure/deploy.sh`](infra/azure/deploy.sh) runs
it. With the Azure CLI signed in (`az login`):

```bash
infra/azure/deploy.sh
```

| Piece | On Azure |
|---|---|
| Web app and API (the gateway) | Container App `agri-web`, public HTTPS |
| AI service | Container App `agri-ai`, reachable only from inside the environment |
| Price history | Azure Database for PostgreSQL flexible server, Burstable B1ms, PostgreSQL 16 |
| Daily load, 22:00 India time | Container Apps job `agri-daily-load` |
| Weekly retrain, Sundays 23:00 India time | Container Apps job `agri-weekly-retrain` |
| Images | Azure Container Registry, pulled with a managed identity: no registry password exists |
| Logs | Log Analytics, kept 30 days |

Each app keeps one small replica running (0.25 vCPU and 0.5 GiB; peak memory
measured at 223 MB for the web app and 182 MB for the AI service), so no visit
waits for a cold start. That costs about $10 a month at list prices. When they
scaled to zero instead, a first visit after 5 idle minutes waited 18-32 s for
the page and then 19-30 s more for the AI service, because each container
starts only when a request reaches it. To go back to scale-to-zero:

```bash
ALWAYS_ON=0 infra/azure/deploy.sh --no-build
```

`ALWAYS_ON=1` keeps them running again. A custom domain bound to `agri-web`
is kept on every redeploy. The script generates the
database password and the login-token secret on the first run and keeps them
as Container Apps secrets; nothing secret is printed or committed. To add the
data.gov.in key (live prices and the daily load) or the Gemini key:

```bash
infra/azure/deploy.sh --no-build --keys
```

It asks for each key without showing it; Enter keeps the current one.

data.gov.in refuses connections from UAE North. On 9 December 2026 every call
from the AI service was refused or timed out, while the same key answered in
under a second from India. So the hosted app answers from the bundled
reference prices, and the daily load fails the same way. No answer waits for
the portal: the AI service checks it once in the background at start-up, uses
it only after a check or a live call has succeeded, and after a failure checks
again only once the pause has run out (`AGMARKNET_PAUSE_SECONDS`, ten
minutes). `/health` reports `agmarknet_state` (`off`, `unknown`, `up` or
`down`) and still `agmarknet_paused`. Live prices on the hosted app need the
price calls to come from an Indian address.

What an Azure for Students subscription changes:

- It allows five regions. Container Apps runs in four of them, and in neither
  Indian one, so everything runs in UAE North.
- The registry may not build images (ACR Tasks are refused), so the script
  builds them on your machine for linux/amd64 and pushes them.
- New Container Apps environments now default to Express mode, which runs no
  jobs. The template asks for workload-profiles mode.

Cost at UAE North list prices (December 2026): the database about $19 a month
($14.60 for the server, $4.40 for 32 GB of storage), the registry about $5,
and the apps and jobs nothing while they stay within Container Apps' free
monthly allowance.

### Docker

```bash
docker compose up --build
```

Three containers: the app on <http://localhost:4000>, the AI service, and
PostgreSQL for the price history. Load a day's prices into it with
`docker compose run --rm ai-service python -m app.jobs.ingest_prices`.

### Anywhere else

Any host that can run a Node process and a Python process will do:

```bash
# AI service
cd ai-service && pip install -r requirements-core.txt
uvicorn app.main:app --host 0.0.0.0 --port $PORT

# Web app + API (build the frontend first)
cd frontend && npm ci && npm run build
cd ../backend && npm ci && NODE_ENV=production node src/server.js
```

Set `AI_SERVICE_URL` on the gateway to wherever the AI service is listening. A
bare `host:port` is fine — the scheme is filled in automatically. In production
`JWT_SECRET` must be set to a real secret; the server refuses to start
otherwise.

Both services expose `/health`, which also reports which integrations are
active — use it as your platform's health check.

### Going live

Everything above runs offline against the bundled dataset, and every answer
says so. To use real data, put the keys you have in `ai-service/.env` — each one
is independent, and the system reports which are active on `/health`:

| Key | Enables |
|---|---|
| `AGMARKNET_API_KEY` | Live government mandi prices ([data.gov.in](https://data.gov.in)) |
| `GEMINI_API_KEY` | The Gemini ReAct loop and LLM-written answers |
| `TAVILY_API_KEY` | Internet search for market news |
| `MONGO_URI` | Persistent accounts, history and listings |
| `DATABASE_URL` | The PostgreSQL price history: daily loads, real-price trends and forecasts, the weekly retrain ([docs/DATABASE.md](docs/DATABASE.md)) |
| `WHATSAPP_*` | The WhatsApp channel (see `backend/.env.example`) |

No answer waits for data.gov.in. The AI service checks it once in the
background at start-up and calls it only after a check or a live call has
succeeded. After a failure the bundled dataset answers, each answer marked as
such, and the portal is checked again after `AGMARKNET_PAUSE_SECONDS`
(default 600).

---

## Trying it from the command line

```bash
curl -s -X POST http://localhost:8000/agent/query \
  -H 'Content-Type: application/json' \
  -d '{"query":"क्या मुझे अभी गेहूं बेच देना चाहिए?"}'
```

```
intent          : sell_advice
crop            : Wheat
best mandi      : Biharsharif, Nalanda
recommendation  : WAIT (confidence 0.63)
trend           : downward
fact check      : partially_verified

पटना, बिहार के पास Biharsharif मंडी में गेहूं का भाव लगभग 2714 रुपये प्रति
क्विंटल है। … हमारी सलाह है कि अभी रुक जाएँ।
```

---

## API

### AI service (port 8000)

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/agent/query` | Full multi-agent pipeline; returns the §4.7 response schema |
| `POST` | `/nlp/parse` | NLP pipeline only — intent, crop, quantity, location |
| `GET` | `/mandi/prices` | Normalised Agmarknet records |
| `GET` | `/mandi/buyers` | eNAM APMC and buyer contacts |
| `GET` | `/mandi/trend` | EMA trend classification |
| `GET` | `/mandi/series` | Daily modal price series for charting |
| `GET` | `/mandi/forecast` | Trained forecast with prediction intervals |
| `GET` | `/weather/outlook` | Weather outlook and its supply implication |
| `GET` | `/languages` | Supported languages, for the picker |
| `GET` | `/catalog` | Every crop and place the parser knows, for the pickers |
| `GET` | `/data/status` | Price history: rows stored, the last daily load and its checks, the last retrain |
| `GET` | `/health` | Liveness, plus which integrations are active |

### Gateway (port 5000)

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `POST` | `/api/auth/register` | — | Create an account |
| `POST` | `/api/auth/login` | — | Sign in |
| `GET` | `/api/auth/me` | ✓ | Current profile |
| `POST` | `/api/queries` | optional | Ask the assistant |
| `POST` | `/api/queries/parse` | — | Parse without answering |
| `GET` | `/api/queries/history` | ✓ | Past questions |
| `GET` | `/api/queries/stats` | — | Aggregate query statistics |
| `GET` | `/api/catalog` | — | Crops and places for the pickers |
| `GET` | `/api/mandis` | — | Cached price records |
| `GET` | `/api/mandis/today` | — | Today's best rate for each staple crop, district first, in one call |
| `GET` | `/api/mandis/buyers` | — | Buyer contacts |
| `GET` | `/api/prices/trend` | — | Trend analysis |
| `GET` | `/api/prices/series` | — | Price series |
| `GET` | `/api/prices/forecast` | — | Trained price forecast |
| `GET` | `/api/prices/weather` | — | Weather supply signal |
| `PATCH` | `/api/users/profile` | ✓ | Update profile |
| `GET` | `/api/market/listings` | — | Browse produce listings |
| `POST` | `/api/market/listings` | ✓ | List your produce |
| `POST` | `/api/market/listings/:id/offers` | ✓ | Bid on a listing |
| `POST` | `/api/market/offers/:id/accept` | ✓ | Accept a bid (closes the rest) |
| `GET` | `/api/whatsapp/webhook` | — | Meta verification handshake |
| `POST` | `/api/whatsapp/webhook` | HMAC | Inbound WhatsApp messages |

### Response schema

```jsonc
{
  "intent": "sell_advice",
  "crop": "Wheat",
  "location": "Patna, Bihar",
  "live_mandi_prices": [ /* normalised Agmarknet records */ ],
  "buyers": [ /* eNAM APMC contacts */ ],
  "best_mandi": "Biharsharif, Nalanda",
  "trend_analysis": { "direction": "downward", "ema_7": 2260, "ema_14": 2280,
                      "ema_30": 2294, "volatility": 0.021, "confidence": 0.68 },
  "prediction": { "recommendation": "WAIT", "confidence": 0.63, "reason": "…" },
  "confidence_score": 0.477,
  "fact_check_status": "partially_verified",
  "fact_check_claims": [ { "claim": "…", "status": "verified", "evidence": ["…"] } ],
  "english_answer": "…",
  "hindi_answer": "…",
  "reasoning_steps": ["Intent Detection: …", "Mandi Intelligence: …"],
  "degraded": true
}
```

---

## Tests and measured accuracy

```bash
./run.sh test                                          # all three suites
cd ai-service && .venv/bin/python -m eval.run_eval     # accuracy report
```

The suites run fully offline — no API keys, no database, no network.

```bash
cd ai-service && .venv/bin/python -m pytest tests/ -q   # 761 tests
cd backend    && npm test                               # 214 tests
cd frontend   && npm test                               # 218 tests
```

### What the accuracy harness measures

Four labelled sets in seven languages, with different relationships to the
code — the full method is in [docs/ACCURACY.md](docs/ACCURACY.md):

| Set | Queries | Original parser | This version |
|---|---|---|---|
| Written with the parser (`dataset`) | 124 | 100% | 100% |
| Blind development set (`challenge`) | 222 | 21.6% | 100% (fixed against) |
| Holdout v1, first untouched run | 141 | 9.9% | **78.7%** |
| Holdout v2, first untouched run | 100 | 13.0% | **85.0%** |

The figure is whole-question accuracy: crop, place, intent and language all
right. On holdout v2's first run, per field: crop 97%, district/state 95.5%,
intent 94%, language 97%. Each holdout was scored once before anything was
fixed against it; both include crops and market towns deliberately left out
(mushroom, makhana, Tiptur) so the figure shows real coverage limits.

| Knowledge-base RAG (148 blind questions, first run) | Original system | This version |
|---|---|---|
| Whole answer right | 14.9% | **74.3%** |
| MSP, season, storage… questions answered with the fact | 2.9% | **68.6%** |
| Answering card found first (hybrid BM25 + dense + topic) | — | **85.7%** |

| Other measures | Before | Now |
|---|---|---|
| RAG passages about the asked crop (blind set) | 34.9% | **100%** |
| RAG answers with no wrong-crop evidence | 28.3% | **100%** |
| Crop's seasonal note retrieved for trend/sell questions | 22.2% | **100%** |
| Forecast MAPE, 600 forecasts over a year (naive: 2.04%) | 0.96% | **0.92%** |
| Forecast 95% interval actually held | 98.4% (too wide) | **96.7%** |
| Price figures traceable to a source (610 claims) | 100% | **100%** |
| Unsupported figures reaching an answer | 0 | **0** |
| End-to-end latency, offline | 33 ms mean | **~20 ms mean** |

**Read these honestly.**

- **None of this is field accuracy.** The holdouts were written by one person
  from how farmers ask; a genuine field figure needs logs from real farmers.
- **The forecast is measured on the bundled reference series**, which are
  smoother than real mandi prices. The comparison with the naive forecast on the
  same series is the meaningful number; the harness prints this warning itself.
- **A holdout stops being unseen once it is fixed against.** v1, v2 and the
  RAG holdout have all been fixed against since their first runs; the next
  unseen figure needs a new holdout.

Floors are pinned as tests (`tests/test_accuracy.py`,
`tests/test_india_coverage.py`) and run in CI, so a regression fails the build.
`python -m eval.report` regenerates the figures the in-app Accuracy page shows.

Coverage is otherwise weighted toward what would actually hurt a farmer: that a
price in an answer is always traceable, that a recommendation never cites
reasoning which contradicts it, that a neighbouring district is queried under
the state it truly belongs to, and that answers come back in the script they
were asked in.

## Design notes

**Why a rule-based intent classifier?** Predictability. The output is advice a
farmer will act on, so the classification path stays auditable rather than
opaque. A fine-tuned multilingual model is the documented next step.

**Why is the offline dataset seeded, not random?** Reproducibility. The same
query returns the same series on every run, which is what makes the tests and
the demo trustworthy. It is tagged `source: "sample"` end to end so the
fact-checker downgrades anything resting on it.

**Why does the fact-checker recognise derived figures?** Because answers
legitimately contain arithmetic over government records — the gap between two
mandis, an average across them. An earlier version flagged its own correct
subtraction as a hallucination and silently deleted the recommendation
sentence. Traceable arithmetic is now `partially_verified` with the derivation
recorded as its evidence.

**Why is the template generator not a stub?** It is the guaranteed-grounded
generator: every number it emits is copied from a fetched record, so it cannot
hallucinate by construction. It also means nothing that matters is
machine-translated — a mistranslated "₹2,714 per quintal" is a real risk to a
farmer. It runs when no LLM is configured, for every language, and it is the
fallback when the LLM's output fails fact-checking.

**Why report a forecast's error next to a baseline?** Because a confidently
drawn projection that cannot beat guessing would still move the sell/wait
advice. Confidence is scaled by measured skill, and the UI says plainly when a
model is no better than a naive guess. See
[docs/FORECASTING.md](docs/FORECASTING.md).

---

## Known limitations

- Speech recognition relies on the browser Web Speech API. Bhojpuri and
  Maithili have no recogniser and borrow Hindi, which degrades on those accents.
- The intent classifier weakens on queries spanning two intents, and on
  questions about *effects* ("what will the export ban do to onion prices");
  multi-label classification is the intended fix.
- The commodity table covers 108 of the 300+ commodities Agmarknet lists, and
  the gazetteer the market towns farmers name most; anything else falls back to
  the district or state, or to no crop.
- Romanised Hindi whose only Hindi words are crop names ("jalandhar aloo
  mandi rate") is read as English, and answered in English: Indian English
  uses those names too.
- The knowledge base is hand-written: support prices need one new row per crop
  when the Cabinet announces them, and its figures are only as current as that.
- Agmarknet data freshness varies by state, lagging 24–48 hours in some. The UI
  labels record age, but cannot correct it.
- The forecaster sees only price history. Arrival volumes, MSP announcements and
  export policy all move prices and none are inputs. Recursive multi-step
  forecasting compounds error beyond about two weeks.
- The offline dataset is smooth by construction, so backtested errors on it
  flatter the model; real Agmarknet series are noisier.
- Without the price history database, past days are a sample series even in
  live mode: the open API serves only the current day. With it, real history
  builds up one day at a time: 14 days before a series uses real prices, 42
  before the weekly retrain scores it.
- The marketplace has no payments, escrow or identity verification. It connects
  a farmer to a buyer; the transaction itself happens offline.

## Still on the roadmap

A React Native offline-capable mobile app, federated learning for
personalisation without centralising farmer data, and satellite-based crop
monitoring alongside the weather signal.

---

## Licence

MIT — see [LICENSE](LICENSE).

Price data belongs to the Government of India, published via
[Agmarknet](https://agmarknet.gov.in/) and [eNAM](https://www.enam.gov.in/).
Recommendations are decision support, not financial advice.
