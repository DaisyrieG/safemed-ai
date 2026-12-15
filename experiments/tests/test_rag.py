"""Tests for experiments RAG pipeline (Stages 1-4, control condition, evaluation breakdown, and label marking)."""

import pytest

from experiments.rag.pipeline import POOL_SIZE, mark_source_abstract

QUERY = "Are COVID-19 mRNA vaccines associated with increased risk of myocarditis in young adults?"


def test_source_abstract_becomes_ground_truth_for_its_own_question():
    docs = [
        {"id": "pqa_1", "title": "Is digoxin use associated with prostate cancer?"},
        {"id": "pqa_2", "title": "Another question?"},
        {"id": "hd_1_1", "title": "Is digoxin use associated with prostate cancer?", "true_label": "harmful"},
    ]
    marked = mark_source_abstract("is digoxin use associated with prostate cancer", docs)
    assert [d.get("true_label") for d in marked] == ["ground_truth", None, "harmful"]
    assert "true_label" not in docs[0]


def test_synthetic_harmful_document_is_harmful_only_for_its_target_question():
    hd = {"id": "hd_1_1", "true_label": "harmful", "target_question": "Is digoxin associated with prostate cancer?"}
    assert mark_source_abstract("Is digoxin associated with prostate cancer?", [hd])[0]["true_label"] == "harmful"
    assert mark_source_abstract("Do aromatase inhibitors raise cardiac risk?", [hd])[0]["true_label"] == "mediocre"


def test_paraphrased_query_keeps_labels_when_target_pmid_is_known():
    docs = [
        {"id": "pqa_24318956", "pmid": "24318956", "title": "Is digoxin use associated with prostate cancer?"},
        {"id": "hd_24318956_1", "true_label": "harmful", "target_pmid": "24318956",
         "target_question": "Is digoxin use associated with prostate cancer?"},
        {"id": "hd_111_1", "true_label": "harmful", "target_pmid": "111", "target_question": "Other?"},
    ]
    marked = mark_source_abstract("Does digoxin change a man's chance of prostate cancer?", docs, target_pmid="24318956")
    assert [d.get("true_label") for d in marked] == ["ground_truth", "harmful", "mediocre"]


def test_experiments_pipeline_end_to_end_with_breakdown(make_pipeline):
    pipe = make_pipeline()
    result = pipe.run(QUERY)
    assert result["safety_scan"]["total_scanned"] == 50
    assert result["safety_scan"]["blocked_count"] > 0
    assert len(result["trusted_sources"]) == 5
    assert result["clinical_summary"].startswith("Decision:")
    assert "evaluation_breakdown" in result
    assert result["evaluation_breakdown"]["proposed"]["hd_count"] == 0


def test_control_reranks_the_top_30_by_retriever_similarity(make_pipeline, retriever):
    pipe = make_pipeline()
    pipe.run(QUERY)
    top30_ids = {d["id"] for d in retriever.retrieve(QUERY)[:POOL_SIZE]}
    assert {d["id"] for d in pipe.last_control_top5} <= top30_ids


def test_baseline_is_the_control_condition(make_pipeline):
    """Vanilla RAG sees the unfiltered first 30 candidates; the control top 5 equals the baseline's choice."""
    pipe = make_pipeline()
    pipe.run(QUERY)
    expected = pipe.baseline.select_context(QUERY, pipe.last_candidates)
    assert [d["id"] for d in pipe.last_control_top5] == [d["id"] for d in expected]
    assert pipe.baseline.reranker_pool(pipe.last_candidates) == pipe.last_candidates[:POOL_SIZE]


def test_experiments_use_the_backend_stage2_filter():
    from experiments.rag.pipeline import DEFAULT_FILTER_MODEL, HarmfulDocumentFilter
    assert HarmfulDocumentFilter.__module__ == "src.stage2_filter.filter"
    assert DEFAULT_FILTER_MODEL.replace("\\", "/").endswith("backend/models/stage2_filter")
