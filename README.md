# Malaysian Property Affordability Engine

A production-ready FastAPI backend that calculates mortgage affordability for Malaysian property buyers.

## Features

| Feature | Description |
|---|---|
| Monthly instalment | Reducing balance mortgage formula |
| DSR analysis | Debt Service Ratio with safe / risky / high_risk bands |
| Approval probability | Bank-likelihood estimation from DSR |
| Stress test | Re-calculates payment at +1% and +2% rate shocks |
| Max affordable price | Reverse-calculates the ceiling property price at 60% DSR |
| Audit logging | Every request/response persisted to PostgreSQL |

---

## Project Structure

```
.
├── app/
│   ├── affordability/       # Pure business logic (no HTTP, no DB)
│   │   ├── calculator.py    # Loan & max-price maths
│   │   ├── dsr.py           # DSR computation & classification
│   │   ├── stress_test.py   # Rate-shock scenarios
│   │   └── eligibility.py   # Approval probability & risk level
│   ├── api/
│   │   └── routes.py        # FastAPI route handlers
│   ├── core/
│   │   └── config.py        # Pydantic settings (env vars)
│   ├── db/
│   │   └── session.py       # SQLAlchemy engine & session factory
│   ├── models/
│   │   └── affordability_log.py  # ORM model
│   ├── schemas/
│   │   └── affordability.py      # Pydantic request/response schemas
│   └── main.py              # FastAPI app factory
├── alembic/                 # Database migrations
│   ├── versions/
│   │   └── 0001_create_affordability_logs.py
│   └── env.py
├── tests/
│   ├── test_calculator.py   # Unit tests — pure logic
│   └── test_api.py          # Integration tests — HTTP layer
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml           # Poetry dependency manifest
└── .env.example             # Environment variable template
```

---

## Quick Start

### Option A — Docker Compose (recommended)

```bash
# 1. Copy and configure environment
cp .env.example .env
# Edit .env — at minimum change POSTGRES_PASSWORD

# 2. Build and start all services (PostgreSQL + API)
docker-compose up --build

# API is available at http://localhost:8000
# Interactive docs at http://localhost:8000/docs
```

### Option B — Local development

**Prerequisites:** Python 3.12+, Poetry, PostgreSQL

```bash
# 1. Install dependencies
poetry install

# 2. Configure environment
cp .env.example .env
# Edit .env — set DATABASE_URL to point to your local PostgreSQL

# 3. Run migrations
poetry run alembic upgrade head

# 4. Start the API server
poetry run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

---

## API Reference

### `POST /affordability/calculate`

**Request body:**

```json
{
  "monthly_income": 10000,
  "existing_commitments": 500,
  "property_price": 500000,
  "interest_rate": 0.04,
  "tenure_years": 30,
  "downpayment_rate": 0.10
}
```

> `interest_rate` is a **decimal fraction** — use `0.04` for 4%, not `4`.

**Response:**

```json
{
  "monthly_payment": 2148.37,
  "dsr": 0.2648,
  "dsr_status": "safe",
  "approval_probability": "high",
  "risk_level": "low",
  "max_affordable_price": 1134521.50,
  "stress_test": {
    "plus_1_percent": 2390.52,
    "plus_2_percent": 2643.49
  }
}
```

**Decimal Logic:**

Money → 2 decimal places

Ratios → 4 decimal places

**DSR status bands:**

| DSR | Status |
|---|---|
| < 60% | `safe` |
| 60%–70% | `risky` |
| > 70% | `high_risk` |

**Approval probability bands:**

| DSR | Probability |
|---|---|
| < 50% | `high` |
| 50%–70% | `medium` |
| > 70% | `low` |

### `GET /health`

Liveness probe — returns `{"status": "ok"}`.

---

## Running Tests

```bash
# All tests with coverage report
poetry run pytest

# Unit tests only (no DB / HTTP)
poetry run pytest tests/test_calculator.py -v
```

---

## Database Migrations

```bash
# Apply all pending migrations
poetry run alembic upgrade head

# Roll back one migration
poetry run alembic downgrade -1

# Generate a new migration from model changes
poetry run alembic revision --autogenerate -m "describe your change"
```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | *(required)* | Full PostgreSQL connection string |
| `POSTGRES_USER` | `afford_user` | Docker Compose only |
| `POSTGRES_PASSWORD` | `afford_pass` | Docker Compose only |
| `POSTGRES_DB` | `afford_db` | Docker Compose only |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `DEBUG` | `false` | Enables FastAPI debug mode |
| `DB_ECHO` | `false` | Logs all SQL statements |
