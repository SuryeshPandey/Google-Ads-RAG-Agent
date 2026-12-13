<div align="center">

# 🚀 Per4mance Guru

### An AI-native, multi-tenant Google Ads analytics assistant

**Ask your ad accounts anything in plain English — get grounded, data-anchored answers.**

Per4mance Guru ingests six months of Google Ads performance data for every client into
Postgres, then lets you *talk* to it. A Gemini-powered **Reactive Agent** plans the
analysis, writes its own SQL across nine performance tables, computes week-over-week and
month-over-month deltas, and returns a human-readable summary — all grounded in the
numbers actually in your database.

<p>
<img alt="Python" src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white" />
<img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.120-009688?logo=fastapi&logoColor=white" />
<img alt="React" src="https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black" />
<img alt="Vite" src="https://img.shields.io/badge/Vite-7-646CFF?logo=vite&logoColor=white" />
<img alt="Tailwind" src="https://img.shields.io/badge/Tailwind-3-06B6D4?logo=tailwindcss&logoColor=white" />
<img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white" />
<img alt="Gemini" src="https://img.shields.io/badge/Gemini-2.5%20Pro-8E75B2?logo=googlegemini&logoColor=white" />
<img alt="Google Ads API" src="https://img.shields.io/badge/Google%20Ads%20API-v28-4285F4?logo=googleads&logoColor=white" />
<img alt="Docker" src="https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white" />
<img alt="Cloud Run" src="https://img.shields.io/badge/Google%20Cloud%20Run-deployed-4285F4?logo=googlecloud&logoColor=white" />
</p>

</div>

---

## 📑 Table of Contents

- [Why Per4mance Guru](#-why-per4mance-guru)
- [Key Features](#-key-features)
- [Live Demo Flow](#-live-demo-flow)
- [Architecture](#-architecture)
- [The Reactive Agent](#-the-reactive-agent-the-brain)
- [Data Model](#-data-model)
- [ETL & Data Pipeline](#-etl--data-pipeline)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [Configuration](#-configuration)
- [API Reference](#-api-reference)
- [Deployment](#-deployment-google-cloud-run)
- [Security & Secrets](#-security--secrets)
- [Roadmap](#-roadmap)

---

## 💡 Why Per4mance Guru

Media buyers and account managers spend hours every week pulling the same reports:
*"How did campaign X do last week vs the week before?"*, *"Which keywords wasted spend?"*,
*"Is my PMax asset group converting?"*. The data lives in Google Ads, but answering those
questions means exporting, pivoting, and eyeballing spreadsheets.

Per4mance Guru collapses that loop into a **chat box**. It is not a thin GPT wrapper over an
export — it maintains its own analytical warehouse and an agent that **reasons about which
tables and metrics a question needs**, writes the SQL, runs it, and narrates the result.
Every number in an answer traces back to a row in Postgres, so the output is *grounded*,
not hallucinated.

| Without Per4mance Guru | With Per4mance Guru |
| --- | --- |
| Export CSVs per account, per report type | Data auto-ingested nightly for every client |
| Manual pivots to compare periods | WoW / MoM deltas computed automatically |
| Context-switch between 9 report screens | One chat box spanning 9 performance tables |
| "What does this number mean?" | Plain-English summary with the *why* |

---

## ✨ Key Features

- 🧠 **Reactive SQL Agent** — Gemini 2.5 Pro plans the analysis, picks the right table(s)
  from a schema-driven registry, and generates safe, parameterized aggregations. No raw
  LLM SQL hits your DB blindly; everything is validated against a known schema.
- 📊 **Nine performance surfaces** — campaign, product, keyword, search term, auction
  insights, PMax asset groups, ad creatives, network/placement, and campaign settings.
- 📈 **Automatic period comparisons** — query-aware date windows with built-in
  **Week-over-Week** and **Month-over-Month** analysis.
- 💬 **Conversational memory** — follow-up questions (*"now break that down by device"*)
  mutate the previous plan instead of starting over; new clients reset the session.
- 🗣️ **Intent routing & small-talk detection** — greetings and gibberish are answered
  conversationally; only real analytical questions hit the data pipeline.
- 🔐 **Google OAuth SSO** — sign in with Google; sessions survive the third-party-cookie
  restrictions via a one-time token-exchange flow.
- 🏢 **Multi-tenant** — onboard a client and a Cloud Run backfill job pulls their last six
  months of data on demand.
- 💰 **Token & cost tracking** — every Gemini call is metered (prompt/output tokens → USD)
  and logged server-side.
- 🧾 **Chat history** — conversations are persisted per user and session in Postgres.
- 🎨 **Polished chat UI** — React + Tailwind + Framer Motion, dark/light mode, streaming
  typewriter responses, and markdown/table rendering. A Streamlit app ships as an
  alternate interface.

---

## 🎬 Live Demo Flow

```
You  ▸ How did Frankly Wearing do last week compared to the week before?

Guru ▸ Last week (Dec 1–7) Frankly Wearing spent ₹1,24,300 for 38 conversions
       at a 4.2x ROAS — up from 3.6x the prior week (+16.7% WoW). Clicks rose
       9% while CPC held flat, so the ROAS gain came from improved conversion
       value, not cheaper traffic. Your "Winter Sale – Shopping" campaign drove
       most of the lift…

You  ▸ break that down by device

Guru ▸ (re-runs the same window, now grouped by device) …
```

---

## 🏗️ Architecture

```mermaid
flowchart TB
    subgraph Client["🖥️ Frontend"]
        UI["React 18 + Vite + Tailwind<br/>Chat UI · Google OAuth · Sessions"]
        ST["Streamlit App<br/>(alternate UI)"]
    end

    subgraph API["⚙️ FastAPI Backend (Cloud Run Service)"]
        AUTH["/api/auth/google<br/>OAuth + token exchange"]
        AN["/api/analyze"]
        HIST["/api/chat/history"]
        CLI["/api/clients<br/>onboard → trigger backfill"]
        HLTH["/api/health"]
    end

    subgraph Brain["🧠 Reactive Agent (service/)"]
        INTENT["Intent classifier<br/>+ small-talk guard"]
        PLAN["Planner<br/>(table/metric/dim selection)"]
        SQLB["SQL builder<br/>(schema-validated)"]
        WOW["WoW / MoM<br/>date windows"]
        SUM["Gemini summary<br/>(FACTS_JSON grounded)"]
        USG["Usage & cost tracker"]
    end

    subgraph Data["🗄️ PostgreSQL"]
        T["9 performance tables<br/>+ ads_master_view<br/>180-day retention"]
        CHAT["chat_messages"]
    end

    subgraph ETL["🔄 ETL (Cloud Run Jobs + Cron)"]
        PULL["Google Ads API v28<br/>pull per client"]
        LOAD["JSON → Postgres loader"]
        DAILY["Daily cron runner<br/>(yesterday, append-only)"]
    end

    UI --> AUTH & AN & HIST & CLI
    ST --> Brain
    AN --> INTENT --> PLAN --> SQLB --> WOW --> SUM
    SQLB --> T
    SUM --> USG
    CLI --> PULL --> LOAD --> T
    DAILY --> PULL
    HIST --> CHAT
    AN --> CHAT
```

**Request lifecycle for an analytical query:**

1. Frontend posts the question to `POST /api/analyze` with the session cookie.
2. The backend resolves the authenticated user and stores the user message.
3. `run_reactive_analysis()` detects small-talk vs. analysis, loads session memory, and
   classifies intent (new query vs. follow-up).
4. The **planner** selects tables, metrics, and dimensions; the **SQL builder** emits
   schema-validated aggregations and runs them against Postgres.
5. Optional **WoW/MoM** windows are computed; results are packed into a trimmed
   `FACTS_JSON` payload (token-budgeted per table).
6. Gemini 2.5 Pro writes the final grounded summary; token usage and cost are logged.
7. The assistant message is persisted and returned as markdown to the UI.

---

## 🧠 The Reactive Agent (the brain)

The heart of the system lives in [`service/reactive_agent.py`](service/reactive_agent.py).
Its design principle: **the LLM reasons, but the schema is law.**

- **Schema registry (`TABLES`)** — a single source of truth mapping nine logical surfaces
  to their physical tables, allowed dimensions, metrics, date columns, and whether they
  support ROAS. The planner can only choose from this registry, so the model can never
  invent a column or query a table that doesn't exist.
- **Dimension reverse-index** — follow-up questions like *"by device"* or *"by keyword"*
  are mapped to the tables that actually support that breakdown, and the previous plan is
  mutated in place (deep-copied, dimension-aware, with dynamic row limits for
  high-cardinality dimensions).
- **Token-budgeted facts** — `MAX_ROWS_FOR_LLM` caps how many rows per table reach the
  model, keeping prompts affordable without losing the headline numbers (which are
  aggregated separately and always included).
- **Grounding** — the final summary is generated from a `FACTS_JSON` object derived
  entirely from DB query results, so answers stay anchored to real data.
- **Guards** — `is_small_talk()` / `is_gibberish()` short-circuit non-analytical input;
  session memory keys analyses per user and resets on client switch.

---

## 🗄️ Data Model

Nine Google Ads surfaces are modelled as append-only, date-partitioned tables, unified by
`ads_master_view` and kept to a rolling **180-day** window.

| Logical surface | Table | Key dimensions | ROAS |
| --- | --- | --- | :---: |
| Campaign performance | `google_ads_campaign_performance` | campaign, device | ✅ |
| Product (Shopping) | `google_ads_product_performance` | product title/type, campaign | ✅ |
| Keyword | `google_ads_keyword_performance` | campaign, ad group, keyword | ✅ |
| Search terms | `google_ads_search_term_performance` | campaign, ad group, search term | ✅ |
| Auction insights | `google_ads_auction_insights` | campaign (impression share, top IS…) | — |
| PMax asset groups | `google_ads_asset_group_performance` | campaign, asset group | ✅ |
| Ad creatives | `google_ads_ad_creative_performance` | campaign, ad group, ad | ✅ |
| Network / placement | `google_ads_network_placement_performance` | network, channel type/sub-type | ✅ |
| Campaign settings | `google_ads_campaign_settings` | status, bidding strategy, budget | — |

Core metrics across surfaces: `impressions`, `clicks`, `ctr`, `avg_cpc`, `cost`,
`conversions`, `conversion_value`, `all_conversions`, `all_conversion_value`. Every row is
tagged with `client_name`, `ads_account_id`, and `currency_code` for multi-tenancy.

Schema lives in [`scripts/schema.sql`](scripts/schema.sql);
the unified view in [`scripts/create_ads_master_view.sql`](scripts/create_ads_master_view.sql).

---

## 🔄 ETL & Data Pipeline

```mermaid
flowchart LR
    A["clients_ads_accounts.json<br/>(client → ads account)"] --> B["all_clients_data.py<br/>Google Ads API v28"]
    B --> C["JSON per report type<br/>(/tmp/google_ads_data)"]
    C --> D["load_google_ads_json_to_postgres.py"]
    D --> E[("PostgreSQL<br/>180-day retention")]
    F["daily_google_ads_runner.py<br/>(cron, yesterday only)"] --> B
    G["backfill_single_client_6_months.py<br/>(Cloud Run Job)"] --> B
```

- **Backfill** — onboarding a client (`POST /api/clients`) triggers a Cloud Run **Job**
  that runs `backfill_single_client_6_months.py` to pull ~180 days of history.
- **Daily refresh** — `daily_google_ads_runner.py` runs on a cron (≈10:00 local), fetches
  *only yesterday's* full day, appends to Postgres, and enforces the retention window.
- **Loader** — `load_google_ads_json_to_postgres.py` maps each report JSON to its table
  with bulk `execute_values` inserts and a 180-day cutoff.
- Additional utilities cover gap backfills, single-day manual loads, QC validators, and
  per-client currency overrides.

---

## 🛠️ Tech Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, Vite 7, Tailwind CSS 3, Framer Motion, react-markdown, lucide-react, Axios |
| **Backend** | FastAPI, Starlette, Uvicorn, Authlib (Google OAuth), Pydantic v2 |
| **AI** | Google Gemini 2.5 Pro (`google-generativeai`) |
| **Data** | PostgreSQL, psycopg2 / psycopg3, pandas, numpy |
| **Ingestion** | Google Ads API v28 (`google-ads`), Google API Python Client |
| **Infra** | Docker, Google Cloud Run (service + jobs), nginx, Google Cloud Run SDK |
| **Alt UI** | Streamlit |

---

## 📂 Project Structure

```
google_ads_api_project/
├── backend/                  # FastAPI app
│   ├── main.py               # app, CORS, session middleware, routers
│   ├── auth_google_oauth.py  # Google OAuth + one-time token exchange
│   ├── clients_api.py        # client CRUD → triggers Cloud Run backfill
│   ├── db.py                 # chat message persistence
│   └── routers/              # analyze, history, health
├── service/                  # the AI "Reactive Agent"
│   ├── reactive_agent.py     # planner + SQL + WoW/MoM + summary (core)
│   ├── intent_classifier.py  # analysis vs. chat routing
│   ├── sql_builder.py        # schema-validated SQL
│   ├── session_memory.py     # per-user follow-up state
│   ├── usage_tracker.py      # Gemini token/cost metering
│   ├── config.py             # env-driven config
│   └── db.py                 # Postgres helpers
├── scripts/                  # ETL & ops
│   ├── all_clients_data.py             # pull all clients from Ads API
│   ├── daily_google_ads_runner.py      # daily cron ETL
│   ├── backfill_single_client_6_months.py
│   ├── load_google_ads_json_to_postgres.py
│   ├── schema.sql / create_ads_master_view.sql
│   └── get_refresh_token.py            # OAuth refresh-token helper
├── frontend/                 # React + Vite + Tailwind chat UI
│   └── src/ (App.jsx, components/, auth/, lib/, pages/)
├── config/google-ads.yaml    # Google Ads API creds  (⚠️ gitignored)
├── streamlit_app.py          # alternate Streamlit UI
├── Dockerfile                # Cloud Run image (uvicorn backend.main:app)
└── requirements.txt
```

---

## 🚀 Getting Started

### Prerequisites

- Python **3.11**
- Node.js **18+**
- A **PostgreSQL** instance
- A **Google Cloud project** with the Google Ads API enabled + a developer token
- A **Gemini API key** ([ai.google.dev](https://ai.google.dev))
- Google OAuth 2.0 **client ID & secret**

### 1. Clone & enter the project

```bash
git clone git@github.com:SuryeshPandey/Google-Ads-RAG-Agent.git
cd Google-Ads-RAG-Agent
```

### 2. Backend

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# create your secrets (see Configuration below)
cp .env.example .env              # then fill in values
cp config/google-ads.example.yaml config/google-ads.yaml

# initialise the database
psql "$DATABASE_URL" -f scripts/schema.sql
psql "$DATABASE_URL" -f scripts/create_ads_master_view.sql

# run the API
uvicorn backend.main:app --reload --port 8080
```

### 3. Load some data

```bash
# one-time refresh token helper (interactive)
python scripts/get_refresh_token.py

# pull + load the last ~180 days for all configured clients
python scripts/all_clients_data.py
python scripts/load_google_ads_json_to_postgres.py
```

### 4. Frontend

```bash
cd frontend
npm install
cp .env.example .env              # set VITE_API_BASE etc.
npm run dev                       # http://localhost:5173
```

### 5. (Optional) Streamlit UI

```bash
streamlit run streamlit_app.py
```

---

## ⚙️ Configuration

The backend is driven entirely by environment variables. Create a `.env` in
`Ad-Manager/google_ads_api_project/`:

| Variable | Description |
| --- | --- |
| `DATABASE_URL` | Postgres connection string (required) |
| `GEMINI_API_KEY` | Google Gemini API key |
| `GEMINI_MODEL` | Model id (default `models/gemini-2.5-pro`) |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | OAuth 2.0 credentials |
| `SESSION_SECRET_KEY` | Secret for signed session cookies |
| `BACKEND_BASE_URL` | Public backend URL (for OAuth redirect) |
| `FRONTEND_BASE_URL` | Public frontend URL (CORS + redirect target) |
| `GCP_PROJECT_ID` | GCP project for Cloud Run backfill jobs |
| `TZ` | Timezone (default `Asia/Kolkata`) |

Google Ads API credentials live in `config/google-ads.yaml`
(`developer_token`, `client_id`, `client_secret`, `refresh_token`,
`login_customer_id`). The frontend reads `VITE_*` vars from `frontend/.env`.

> ℹ️ All of the above files are **gitignored**. Commit the `*.example` templates only.

---

## 📡 API Reference

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET`  | `/api/auth/google/login` | Start Google OAuth |
| `GET`  | `/api/auth/google/callback` | OAuth callback → issues one-time token |
| `GET`  | `/api/auth/google/exchange?token=` | Exchange token → sets session cookie |
| `GET`  | `/api/auth/google/session` | Current authenticated user |
| `POST` | `/api/auth/google/logout` | Clear session |
| `POST` | `/api/analyze` | Ask a question → grounded markdown answer |
| `GET`  | `/api/chat/history` | Chat sessions & messages for the user |
| `GET`  | `/api/clients` | List onboarded clients |
| `POST` | `/api/clients` | Onboard a client → trigger backfill job |
| `GET`  | `/api/health` | Health check |

**Analyze request**

```jsonc
POST /api/analyze
{
  "query": "How did campaign X perform last week vs the week before?",
  "client": "Frankly Wearing",   // optional
  "session_id": "default"        // optional
}
```

**Response**

```jsonc
{ "ok": true, "mode": "chat", "answer_markdown": "…", "payload": [] }
```

---

## ☁️ Deployment (Google Cloud Run)

The project ships as a single Docker image that serves the FastAPI backend and doubles as
the ETL job runner via a neutral `python` entrypoint.

```bash
# build & push
gcloud builds submit --tag gcr.io/$GCP_PROJECT_ID/per4mance-guru

# deploy the API as a Service
gcloud run deploy per4mance-guru \
  --image gcr.io/$GCP_PROJECT_ID/per4mance-guru \
  --region asia-south1 --allow-unauthenticated \
  --set-env-vars DATABASE_URL=...,GEMINI_API_KEY=...,SESSION_SECRET_KEY=...

# deploy the backfill as a Job (invoked per client via clients_api)
gcloud run jobs create ads-backfill-job \
  --image gcr.io/$GCP_PROJECT_ID/per4mance-guru \
  --region asia-south1 \
  --command python \
  --args scripts/backfill_single_client_6_months.py
```

The frontend builds to static assets (`npm run build`) served by nginx
(`frontend/Dockerfile` + `frontend/nginx.conf`). Session cookies use
`SameSite=None; Secure` and **no cookie domain** (`.run.app` is a public suffix) — a
one-time token-exchange flow bridges the third-party-cookie gap.

---

## 🔒 Security & Secrets

This repository handles live advertising data and credentials. **Never commit:**

- `config/google-ads.yaml` — Google Ads developer token, client secret, refresh token
- `.env`, `.env.production`, `frontend/.env`
- `scripts/clients_ads_accounts.json`, `scripts/client_currency_overrides.json` — real
  client names and ad-account IDs
- `*.dump`, `*.sql` database dumps, `reports/` usage logs

All of these are covered by `.gitignore`. Use the `*.example` templates to document the
expected shape without leaking values. OAuth sessions are signed with
`SESSION_SECRET_KEY`; one-time auth tokens expire after 5 minutes.

---

## 🗺️ Roadmap

- [ ] Chart/visualization rendering inline in chat answers
- [ ] Scheduled, pushed insight digests ("your weekly account brief")
- [ ] Budget-pacing and anomaly alerts
- [ ] Cross-client benchmarking
- [ ] Pluggable LLM backend (swap Gemini for others)

---

<div align="center">

**Built for media buyers who'd rather ask a question than build a pivot table.**

</div>
