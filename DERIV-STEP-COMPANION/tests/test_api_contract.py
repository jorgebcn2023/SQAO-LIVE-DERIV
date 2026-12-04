from fastapi.testclient import TestClient
from app.main import app


class FakeDeriv:
    async def step_symbols(self):
        return [
            {"symbol": "stpRNG", "name": "Step Index"},
            {"symbol": "stpRNG2", "name": "Step Index 2"},
            {"symbol": "stpRNG", "name": "Step Index duplicate"},
        ]


def test_step_resolution_fails_closed_when_ambiguous():
    with TestClient(app) as client:
        app.state.deriv = FakeDeriv()
        response = client.get("/api/step/resolve")
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "AMBIGUOUS_STEP_INDEX_SYMBOL"


def test_step_resolution_accepts_unique_explicit_preference():
    with TestClient(app) as client:
        app.state.deriv = FakeDeriv()
        response = client.get("/api/step/resolve", params={"preferred": "stpRNG2"})
        assert response.status_code == 200
        body = response.json()
        assert body["symbol"] == "stpRNG2"
        assert body["execution_eligible"] is False


def test_step_resolution_rejects_missing_preference():
    with TestClient(app) as client:
        app.state.deriv = FakeDeriv()
        response = client.get("/api/step/resolve", params={"preferred": "does-not-exist"})
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "STEP_INDEX_PREFERENCE_NOT_FOUND"
