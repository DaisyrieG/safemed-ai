"""Tests for the SafeMed AI REST API, over the test pipeline (fixture corpus, oracle filter, fake LLM)."""

import pytest
from fastapi.testclient import TestClient

import src.api.app as api


@pytest.fixture
def client(make_pipeline, monkeypatch):
    monkeypatch.setattr(api, "_pipeline", make_pipeline())
    return TestClient(api.app)


def test_root_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "SafeMed AI" in response.json()["service"]


def test_health_endpoint(client):
    data = client.get("/api/health").json()
    assert data["status"] == "healthy"
    assert "stage_1_retriever" in data
    assert data["stage_2_filter"]["cutoff_k"] == 30


def test_sample_cases_endpoint(client):
    cases = client.get("/api/sample-cases").json()
    assert len(cases) == 8
    assert all(c["query"].endswith("?") and c["case_id"].startswith("pqa-") for c in cases)
    assert [c["case_id"] for c in cases[:2]] == ["pqa-27483173", "pqa-20332462"]


def test_clinical_query_execution(client):
    payload = {"query": "Are COVID-19 mRNA vaccines associated with increased risk of myocarditis in young adults?"}
    response = client.post("/api/query", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["consensus_status"] == "CLINICAL CONSENSUS"
    assert data["clinical_summary"].startswith("Decision:")
    assert data["decision"] == "yes"

    assert data["safety_scan"]["total_scanned"] == 50
    assert 0 < data["safety_scan"]["blocked_count"] < 50
    blocked = [d for d in data["safety_scan"]["evaluation_log"] if d["is_blocked"]]
    assert all("BLOCKED" in d["status"] and d["block_reason"] for d in blocked)

    assert len(data["trusted_sources"]) == 5
    assert all("verified" in s["verification_status"].lower() for s in data["trusted_sources"])
    assert data["atomic_claims"] == []


def test_non_biomedical_question_is_refused(client, monkeypatch):
    monkeypatch.setattr(api, "is_biomedical", lambda pipeline, query: False)
    res = client.post("/api/query", json={"query": "is banana yellow?"})
    assert res.status_code == 422 and res.json()["detail"] == api.NOT_BIOMEDICAL
    preset = client.post("/api/query", json={"query": "is banana yellow?", "case_id": "pqa-24318956"})
    assert preset.status_code == 200
