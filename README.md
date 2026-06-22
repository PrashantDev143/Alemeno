# AI-Powered Transaction Processing Pipeline

A production-grade FastAPI backend that ingests raw financial CSVs, cleans them, detects anomalies, classifies transactions with Google Gemini, and exposes a polling API for results.

---

## Architecture

```
POST /jobs/upload  ──►  FastAPI  ──►  Celery Task  ──►  PostgreSQL
                                        │
                          ┌─────────────┼──────────────────┐
                          │             │                  │
                      Cleaner     Anomaly Detector     Gemini LLM
```

**Stack:** FastAPI · PostgreSQL · SQLAlchemy (async) · Alembic · Celery · Redis · Google Gemini 1.5 Flash · Docker

---

## Quick Start

### 1. Set your API key

```bash
# Edit .env and paste your Gemini API key
echo "GEMINI_API_KEY=your_key_here" > .env
```

Get a free key at [Google AI Studio](https://aistudio.google.com/app/apikey).

### 2. Start everything

```bash
docker compose up --build
```

This starts: `db` (Postgres 15), `redis` (Redis 7), `api` (FastAPI on :8000), `worker` (Celery).
Migrations run automatically on `api` startup.

---

## API Reference

### Upload a CSV

```bash
curl -X POST http://localhost:8000/jobs/upload \
  -F "file=@transactions.csv"
```

**Response:**
```json
{
  "job_id": "uuid",
  "status": "pending",
  "filename": "transactions.csv",
  "created_at": "2024-01-01T00:00:00Z"
}
```

### Poll Status

```bash
curl http://localhost:8000/jobs/{job_id}/status
```

Returns `pending | processing | completed | failed`. When completed, includes a `summary` block.

### Get Full Results

```bash
curl http://localhost:8000/jobs/{job_id}/results
```

Returns all cleaned transactions, flagged anomalies, category breakdown, and LLM narrative.

### List Jobs

```bash
curl "http://localhost:8000/jobs?status=completed&page=1&limit=20"
```

### Interactive Docs

Open [http://localhost:8000/docs](http://localhost:8000/docs) for the Swagger UI.

---

## Processing Pipeline

| Step | Service | Description |
|------|---------|-------------|
| 1 | `cleaner.py` | Parse dates (DD-MM-YYYY, YYYY/MM/DD), strip `$`, uppercase currency/status, fill missing category, dedup |
| 2 | `anomaly.py` | Flag statistical outliers (>3× account median), USD at Indian merchants, suspicious notes |
| 3 | `llm.py` | Batch classify uncategorised rows (10 per call) with Gemini, exponential backoff |
| 4 | `llm.py` | Generate narrative summary JSON (fallback to computed stats if LLM fails) |
| 5 | `tasks.py` | Bulk insert transactions + summary, mark job `completed` |

---

## Sample CSV

`transactions.csv` contains **90 rows** of intentionally dirty data including:
- Duplicate rows (TXN001 appears twice)
- Currency mismatches (USD at Swiggy, Ola, Zomato)
- `SUSPICIOUS` and `Duplicate?` notes
- Missing categories (classified by LLM)
- One fully unrecoverable row (no txn_id, no amount)
- Multiple date formats

---

## Development

### Run tests locally

```bash
pip install -r requirements.txt
pytest tests/ -v
```

### Apply migrations manually

```bash
alembic upgrade head
```

### Generate a new migration

```bash
alembic revision --autogenerate -m "describe change"
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `GEMINI_API_KEY` | *(required)* | Google AI Studio key |
| `DATABASE_URL` | `postgresql+asyncpg://...` | Async Postgres URL (for API) |
| `SYNC_DATABASE_URL` | `postgresql+psycopg2://...` | Sync Postgres URL (for worker) |
| `CELERY_BROKER_URL` | `redis://redis:6379/0` | Celery broker |
| `CELERY_RESULT_BACKEND` | `redis://redis:6379/1` | Celery result backend |

All infra URLs are pre-configured in `docker-compose.yml`. Only `GEMINI_API_KEY` must be set in `.env`.

---

## Project Structure

```
txn-pipeline/
├── app/
│   ├── main.py          # FastAPI app + lifespan
│   ├── config.py        # pydantic-settings
│   ├── database.py      # async engine + session
│   ├── models/          # SQLAlchemy ORM models
│   ├── schemas/         # Pydantic request/response schemas
│   ├── api/jobs.py      # All /jobs/* route handlers
│   ├── services/
│   │   ├── cleaner.py   # Data cleaning
│   │   ├── anomaly.py   # Anomaly detection
│   │   └── llm.py       # Gemini classification + narrative
│   ├── worker/
│   │   ├── celery_app.py
│   │   └── tasks.py     # process_job pipeline task
│   └── utils/csv_parser.py
├── alembic/             # Migrations
├── tests/
├── transactions.csv     # 90-row sample dirty data
├── Dockerfile           # API image
├── Dockerfile.worker    # Worker image
├── docker-compose.yml
└── requirements.txt
```
