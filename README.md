# Lens

Proactive analytics intelligence platform built on the [Brazilian Olist E-commerce Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (~100k real orders).

Two products in one system:

- **Ask** — natural language questions answered with SQL-grounded narratives, with conversation memory
- **Discover** — an autonomous Explorer Agent that generates hypotheses, queries the data, and surfaces non-obvious insights unprompted

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                     Streamlit UI                        │
│              Ask (chat)  │  Discover (feed)             │
└──────────────────────────┬──────────────────────────────┘
                           │ HTTP
┌──────────────────────────▼──────────────────────────────┐
│                     FastAPI                             │
│  POST /query  GET /insights  POST /explore  GET /explore/status  │
└──────┬──────────────────────────────────┬───────────────┘
       │                                  │
┌──────▼──────────┐              ┌────────▼────────────┐
│  Analyst Agent  │              │   Explorer Agent    │
│  (LangGraph)    │              │   (LangGraph)       │
│                 │              │                     │
│ question_router │              │ schema_lookup       │
│ schema_rag      │◄─ POST /query┤ hypothesis_gen      │
│ sql_generator   │              │ hypothesis_ranker   │
│ sql_validator   │              │ answer_collector    │
│ sql_executor    │              │ insight_evaluator   │
│ narrator        │              └─────────┬───────────┘
└────────┬────────┘                        │
         │                        ┌────────▼────────┐
         │                        │  insight_feed   │
         │                        │  (PostgreSQL)   │
         │                        └─────────────────┘
┌────────▼────────────────────────────────────────────┐
│              PostgreSQL  │  ChromaDB                │
│  Olist tables (9)        │  schema_metadata         │
│  insight_feed            │  kpi_definitions         │
│                          │  domain_glossary         │
│                          │  seasonality_context     │
│                          │  insight_history         │
└─────────────────────────────────────────────────────┘
```

### Analyst Agent flow

```
START → question_router ──► direct_answer → END   (greetings / small talk)
                        └──► schema_rag_lookup
                              → sql_generator
                              → sql_validator ──► sql_generator (retry, max 3)
                              → sql_executor
                              → context_rag_lookup
                              → narrator → END
```

### Explorer Agent flow

```
START → schema_lookup → insight_history_lookup → hypothesis_generator
      → hypothesis_ranker → hypothesis_selector → answer_collector
      → insight_evaluator → END
```

The Explorer calls `POST /query` for each hypothesis — it is a client of the platform, not an internal component.

---

## Tech Stack

| Layer | Tool |
|---|---|
| Agent orchestration | LangGraph |
| RAG | LlamaIndex + ChromaDB |
| Embeddings | `text-embedding-3-small` |
| LLM (SQL + narration) | GPT-4o |
| LLM (ranking + scoring) | GPT-4o-mini |
| SQL validation | PostgreSQL `EXPLAIN` |
| API | FastAPI (async, SSE streaming) + slowapi rate limiting |
| Database | PostgreSQL + asyncpg |
| Observability | Langfuse v4 |
| Evaluation | RAGAS 0.4 + DeepEval |
| UI | Streamlit |

---

## Setup

### Prerequisites

- Python 3.12+
- [uv](https://github.com/astral-sh/uv)
- PostgreSQL
- OpenAI API key

### Install

```bash
uv sync
uv sync --group dev   # includes pytest, ragas, deepeval
```

### Environment variables

Create a `.env` file:

```env
# PostgreSQL
POSTGRES_USERNAME=
POSTGRES_PASSWORD=
POSTGRES_SERVER=localhost
POSTGRES_PORT=5432
POSTGRES_DB=

# OpenAI
OPENAI_API_KEY=

# ChromaDB
CHROMA_PERSIST_PATH=./chroma_db

# Langfuse (optional — all three required to enable tracing)
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=https://us.cloud.langfuse.com

# Explorer
EXPLORER_HYPOTHESIS_COUNT=20
EXPLORER_SELECT_TOP_K=5
EXPLORER_INSIGHT_THRESHOLD=6.5

# Security (optional)
# POST /explore requires this value in X-Explore-Secret header when set
EXPLORE_SECRET=
# Read-only Postgres role for the API — run infra/setup_readonly_user.sql first
API_DB_USERNAME=
API_DB_PASSWORD=

# Deployment (Docker Compose + Caddy)
DOMAIN=yourdomain.com
DOCKER_USERNAME=
```

### Ingest data

```bash
# Load Olist CSVs into PostgreSQL (place CSVs in data/)
python -m ingestion.load_olist

# Index RAG documents into ChromaDB
python -m ingestion.index_rag
```

### Run

```bash
# API (port 8000)
uvicorn api.main:app --reload

# UI (port 8501)
streamlit run ui/app.py
```

---

## Usage

### Ask tab

Type any question about the Olist dataset in natural language:

> *What are the top 5 product categories by revenue?*
> *Which sellers have the highest cancellation rate?*
> *How does delivery time vary by customer state?*

The agent remembers conversation context within a session — follow-up questions work:

> *Break that down by region.*

### Discover tab

Click **Run Explorer** to trigger an autonomous analysis run. The Explorer generates 20 hypotheses, ranks them, queries the top 5, evaluates the results, and surfaces accepted insights (score ≥ 6.5/10) to the feed.

Each insight card shows a **verdict badge** — *Confirmed*, *Not supported*, or *Mixed* — indicating how the data responds to the hypothesis, along with a confidence score.

---

## Evaluation

```bash
# Full suite (RAGAS faithfulness/relevancy + DeepEval correctness)
python -m eval.run_eval

# Quick smoke test — no LLM scoring
python -m eval.run_eval --limit 5 --no-ragas --no-deepeval
```

Results written to `eval/eval_results.json`. Metrics: SQL execution rate, answer relevancy, faithfulness, correctness, token usage.

---

## Deployment

### VPS (Docker Compose + Caddy)

**Requirements:** any Linux VPS with Docker installed, and a domain pointing at it.

```bash
# 1. Clone the repo and create your .env from the example
cp .env.example .env
# Edit .env — set POSTGRES_*, OPENAI_API_KEY, DOMAIN

# 2. Place Olist CSVs in data/ then build and start everything
docker compose up -d --build

# 3. One-time data ingestion (after containers are running)
docker compose exec api python -m ingestion.load_olist
docker compose exec api python -m ingestion.index_rag
```

Caddy automatically provisions a TLS certificate via Let's Encrypt once DNS is pointed at your server. The app will be live at `https://yourdomain.com`.

**Services:**

| Service | Role | Exposed |
|---|---|---|
| `api` | FastAPI + ChromaDB | internal only |
| `ui` | Streamlit | via Caddy (443) |
| `postgres` | PostgreSQL 16 | internal only |
| `caddy` | Reverse proxy + HTTPS | 80, 443 |

Data is persisted in named Docker volumes (`postgres_data`, `chroma_data`) and survives container restarts.

---

## Development

```bash
# Unit tests (no API calls)
pytest -m "not integration"

# Integration tests (requires live OpenAI + Postgres)
pytest -m integration

# Visualise agent graphs
python -m agents.visualize
```

Agent graph PNGs are saved to `agents/analyst_graph.png` and `agents/explorer_graph.png`.
