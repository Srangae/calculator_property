You are a senior backend engineer.

Build a production-ready Affordability Engine for a Malaysian property platform using Python (FastAPI).

---

## 1. Core Features

Implement the following:

### A. Monthly Loan Calculation (Reducing Balance)

* Use standard mortgage formula:
  M = P * r * (1 + r)^n / ((1 + r)^n - 1)
* Inputs:

  * property_price
  * downpayment_rate (default 10%)
  * annual_interest_rate (e.g. 4%)
  * tenure_years (max 35)

---

### B. Debt Service Ratio (DSR)

* Formula:
  DSR = (existing_commitments + monthly_payment) / monthly_income
* Return:

  * dsr value
  * dsr_status:

    * < 0.6 = "safe"
    * 0.6–0.7 = "risky"
    * > 0.7 = "high_risk"

---

### C. Approval Probability

* Based on DSR:

  * < 50% → "high"
  * 50–70% → "medium"
  * > 70% → "low"

---

### D. Stress Test

* Recalculate monthly payment for:

  * +1% interest
  * +2% interest

---

### E. Max Affordable Property Price

* Reverse calculate:

  * Given max DSR = 60%
  * Solve max loan amount user can afford

---

## 2. API Design

POST /affordability/calculate

Request:
{
"monthly_income": number,
"existing_commitments": number,
"property_price": number,
"interest_rate": number,
"tenure_years": number
}

Response:
{
"monthly_payment": number,
"dsr": number,
"dsr_status": string,
"approval_probability": string,
"risk_level": string,
"max_affordable_price": number,
"stress_test": {
"plus_1_percent": number,
"plus_2_percent": number
}
}

---

## 3. Code Requirements

* Use FastAPI
* Use Pydantic for validation
* Modular structure (separate logic files)
* Handle edge cases:

  * zero income
  * negative values
  * unrealistic tenure
* Add clear comments for formulas
* Ensure clean, production-quality code

---

## 4. Extra (Important)

* Add helper function:
  calculate_loan_amount(property_price, downpayment_rate)

* Default:
  downpayment_rate = 0.1

---

## 5. Infrastructure & Environment

### A. Dependency Management (Poetry)

* Use Poetry (pyproject.toml) instead of requirements.txt
* Use latest stable versions of all packages
* Do NOT hardcode outdated versions
* Include:

  * poetry.lock
  * pyproject.toml
* Ensure project can run using:
  poetry install

---

### B. Database

* Use PostgreSQL
* Use SQLAlchemy ORM
* Create table:
  affordability_logs:

  * id
  * request_payload (JSON)
  * response_payload (JSON)
  * created_at (timestamp)

---

### C. Migration

* Use Alembic
* Provide:

  * proper Alembic setup
  * initial migration script
  * integration with SQLAlchemy models

---

### D. Docker

Provide:

1. Dockerfile:

* Use Python slim image
* Install Poetry
* Install dependencies using Poetry (no requirements.txt)
* Use multi-stage build if possible for optimization

2. docker-compose.yml:

* FastAPI service
* PostgreSQL service
* Environment variables for DB connection

---

### E. Project Structure

/app
/affordability
calculator.py
dsr.py
stress_test.py
eligibility.py
/api
/models
/schemas
/db
main.py

---

## 6. Best Practices

* Use environment variables for configs
* Do not hardcode DB credentials
* Add basic logging
* Add error handling for invalid inputs
* Ensure clean separation between:

  * business logic
  * API layer
  * database layer

---

## 7. Output

Provide:

* Full working FastAPI project
* All files with code
* pyproject.toml (Poetry)
* Dockerfile
* docker-compose.yml
* Alembic config + migration
* README with setup instructions:

Commands:

* poetry install
* docker-compose up

---

Ensure the project is runnable immediately after setup.