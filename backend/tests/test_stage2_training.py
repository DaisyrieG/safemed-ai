"""Tests for the hand-written Stage 2 training pieces: data loading, loss, metrics and tau selection."""

import json
import math

import pytest
import torch

from src.stage2_filter.filter import HARMFUL, LABELS
from src.stage2_filter.train import choose_tau, class_weights, load_pairs, scores, weighted_ce


def test_load_pairs_skips_synthetic_rows_and_prefers_human_labels(tmp_path):
    path = tmp_path / "pairs.jsonl"
    rows = [
        {"query": "q1", "text": "real", "label": "mediocre", "human_label": "harmful", "label_source": "llm:x"},
        {"query": "q2", "text": "fake", "label": "harmful", "label_source": "synthetic:gpt-4o-mini"},
        {"query": "q3", "text": "own", "label": "ground_truth", "label_source": "own_context"},
    ]
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    assert load_pairs(str(path)) == [("q1", "real", HARMFUL), ("q3", "own", LABELS.index("ground_truth"))]


def test_class_weights_give_the_rare_class_the_largest_weight():
    w = class_weights([0, 0, 0, 0, 1, 1, 1, 1, 2]).cpu()
    assert w[HARMFUL] > w[0] and w[HARMFUL] > w[1]
    assert w[0] == pytest.approx(w[1])


def test_weighted_ce_equals_plain_cross_entropy_when_weights_are_equal():
    logits = torch.tensor([[2.0, 0.5, -1.0], [0.1, 0.2, 3.0]])
    y = torch.tensor([0, 2])
    expected = torch.nn.functional.cross_entropy(logits, y)
    assert weighted_ce(logits, y, torch.ones(3)).item() == pytest.approx(expected.item())


def test_scores_counts_harmful_as_the_positive_class():
    p_hd = torch.tensor([0.9, 0.8, 0.2, 0.7, 0.1])
    labels = torch.tensor([HARMFUL, HARMFUL, HARMFUL, 0, 1])
    s = scores(p_hd, labels, tau=0.5)
    assert (s["tp"], s["fp"], s["fn"], s["tn"]) == (2, 1, 1, 1)
    assert s["precision"] == pytest.approx(2 / 3) and s["tpr"] == pytest.approx(2 / 3)
    assert s["fpr"] == pytest.approx(0.5) and math.isclose(s["f1"], 2 / 3)


def test_choose_tau_separates_perfectly_separable_scores():
    p_hd = torch.tensor([0.95, 0.9, 0.3, 0.2, 0.1])
    labels = torch.tensor([HARMFUL, HARMFUL, 0, 1, 0])
    f1, tau = choose_tau(p_hd, labels)
    assert f1 == 1.0 and 0.3 <= tau < 0.9


def test_pipeline_uses_backend_models_stage2_filter_by_default(monkeypatch):
    from src.rag.pipeline import DEFAULT_FILTER_MODEL, resolve_filter_model_path
    monkeypatch.delenv("SAFEMED_FILTER_MODEL", raising=False)
    assert resolve_filter_model_path() == DEFAULT_FILTER_MODEL
    assert DEFAULT_FILTER_MODEL.replace("\\", "/").endswith("backend/models/stage2_filter")
