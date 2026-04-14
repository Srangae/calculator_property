"""
Integration tests for the POST /affordability/calculate endpoint.

Uses FastAPI's TestClient with the database layer mocked out so these
tests have no external dependencies and run in CI without a database.
"""

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app

# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def client():
    """
    Test client with the DB session replaced by a no-op mock so no real
    database is required.
    """
    mock_db = MagicMock()
    mock_db.add = MagicMock()

    with patch("app.api.routes.get_db", return_value=iter([mock_db])):
        with TestClient(app) as c:
            yield c


VALID_PAYLOAD = {
    "monthly_income": 10_000,
    "existing_commitments": 500,
    "property_price": 500_000,
    "interest_rate": 0.04,
    "tenure_years": 30,
}


# ── Happy path ────────────────────────────────────────────────────────────────

class TestCalculateAffordability:
    def test_returns_200(self, client):
        resp = client.post("/affordability/calculate", json=VALID_PAYLOAD)
        assert resp.status_code == 200

    def test_response_shape(self, client):
        data = client.post("/affordability/calculate", json=VALID_PAYLOAD).json()
        required_keys = {
            "monthly_payment", "dsr", "dsr_status", "approval_probability",
            "risk_level", "max_affordable_price", "stress_test",
        }
        assert required_keys.issubset(data.keys())

    def test_stress_test_keys(self, client):
        data = client.post("/affordability/calculate", json=VALID_PAYLOAD).json()
        assert "plus_1_percent" in data["stress_test"]
        assert "plus_2_percent" in data["stress_test"]

    def test_dsr_status_values(self, client):
        data = client.post("/affordability/calculate", json=VALID_PAYLOAD).json()
        assert data["dsr_status"] in ("safe", "risky", "high_risk")

    def test_approval_probability_values(self, client):
        data = client.post("/affordability/calculate", json=VALID_PAYLOAD).json()
        assert data["approval_probability"] in ("high", "medium", "low")

    def test_max_affordable_price_positive(self, client):
        data = client.post("/affordability/calculate", json=VALID_PAYLOAD).json()
        assert data["max_affordable_price"] > 0

    def test_stressed_payments_increase(self, client):
        data = client.post("/affordability/calculate", json=VALID_PAYLOAD).json()
        assert data["stress_test"]["plus_2_percent"] > data["stress_test"]["plus_1_percent"]
        assert data["stress_test"]["plus_1_percent"] > data["monthly_payment"]


# ── Validation errors ─────────────────────────────────────────────────────────

class TestValidation:
    def test_zero_income_rejected(self, client):
        payload = {**VALID_PAYLOAD, "monthly_income": 0}
        resp = client.post("/affordability/calculate", json=payload)
        assert resp.status_code == 422

    def test_negative_property_price_rejected(self, client):
        payload = {**VALID_PAYLOAD, "property_price": -1}
        resp = client.post("/affordability/calculate", json=payload)
        assert resp.status_code == 422

    def test_tenure_exceeds_max_rejected(self, client):
        payload = {**VALID_PAYLOAD, "tenure_years": 36}
        resp = client.post("/affordability/calculate", json=payload)
        assert resp.status_code == 422

    def test_interest_rate_above_1_rejected(self, client):
        # Rate must be a decimal fraction (0–1), not a percentage
        payload = {**VALID_PAYLOAD, "interest_rate": 4.0}
        resp = client.post("/affordability/calculate", json=payload)
        assert resp.status_code == 422

    def test_commitments_exceed_income_rejected(self, client):
        payload = {**VALID_PAYLOAD, "existing_commitments": 15_000}
        resp = client.post("/affordability/calculate", json=payload)
        assert resp.status_code == 422


# ── Health check ──────────────────────────────────────────────────────────────

def test_health_check(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
