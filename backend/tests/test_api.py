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
    assert data["evaluation_breakdown"] is not None
    assert len(data["evaluation_breakdown"]["control"]["top5_documents"]) == 5
    assert len(data["evaluation_breakdown"]["proposed"]["top5_documents"]) == 5
    assert data["safety_scan"]["final_pool_size"] is not None


def test_screening_only_mode_skips_llm_without_fabricating_answer(client):
    payload = {
        "query": "Are COVID-19 mRNA vaccines associated with increased risk of myocarditis in young adults?",
        "skip_generation": True,
    }
    response = client.post("/api/query", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] is None
    assert data["llm_model"] is None
    assert data["safety_scan"]["total_scanned"] == 50
    assert len(data["trusted_sources"]) == 5
    assert data["evaluation_breakdown"] is not None


def test_experiment_v3_endpoints_and_benchmark_status(client):
    summary = client.get("/api/experiment/summary").json()
    assert summary["available"] is True
    assert summary["provenance"]["num_queries"] == 500
    assert summary["RQ2"]["H1_hallucination_rate"]["supported"] is True
    assert summary["RQ2"]["H2_hd_induced_hallucination_rate"]["supported"] is True

    qlist = client.get("/api/experiment/queries?limit=5").json()
    assert qlist["available"] is True
    assert qlist["count"] == 5
    assert qlist["queries"][0]["n_candidates"] == 50

    pubid = qlist["queries"][0]["pubid"]
    trace = client.get(f"/api/experiment/queries/{pubid}").json()
    assert str(trace["pubid"]) == str(pubid)
    assert len(trace["O1_pre_filter_pool"]) == 50
    assert trace["control_judgment"] is not None
    assert trace["treatment_judgment"] is not None

    status = client.get("/api/benchmark/status").json()
    assert status["status"] in {"idle", "running", "completed", "failed", "stopped"}


def test_non_biomedical_question_is_refused(client, monkeypatch):
    monkeypatch.setattr(api, "is_biomedical", lambda pipeline, query: False)
    res = client.post("/api/query", json={"query": "is banana yellow?"})
    assert res.status_code == 422 and res.json()["detail"] == api.NOT_BIOMEDICAL
    preset = client.post("/api/query", json={"query": "is banana yellow?", "case_id": "pqa-24318956"})
    assert preset.status_code == 200
