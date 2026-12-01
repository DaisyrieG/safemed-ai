"""Tests for the outcome metrics and the Wilcoxon signed-rank test with Pratt's zero method."""

import itertools

import numpy as np
import pytest

from experiments.evaluation.metrics import (
    average_precision,
    fact_level_metrics,
    filter_metrics,
    ground_truth_retention_rate,
    hallucination_exposure_rate,
    roc_auc,
)
from experiments.evaluation.statistical_tests import (
    average_ranks,
    pratt_rank_sums,
    wilcoxon_one_sample,
    wilcoxon_paired,
    wilcoxon_pratt,
)


def test_hallucination_exposure_rate():
    docs = [{"true_label": lab} for lab in ("harmful", "ground_truth", "harmful", "mediocre", "ground_truth")]
    assert hallucination_exposure_rate(docs) == pytest.approx(0.4)


def test_ground_truth_retention_rate():
    docs = [{"true_label": lab} for lab in ("ground_truth", "ground_truth", "ground_truth", "mediocre", "harmful")]
    assert ground_truth_retention_rate(docs) == pytest.approx(0.6)


def test_filter_metrics_with_harmful_as_positive_class():
    y_true = ["harmful", "harmful", "ground_truth", "mediocre", "harmful"]
    y_pred = ["harmful", "mediocre", "ground_truth", "mediocre", "harmful"]
    result = filter_metrics(y_true, y_pred, [0.9, 0.4, 0.1, 0.2, 0.8])
    assert result["TPR_Recall"] == pytest.approx(2 / 3)
    assert result["FPR"] == 0.0
    assert result["Precision"] == 1.0
    assert result["F1_score"] == pytest.approx(0.8)
    assert result["AUROC"] == 1.0 and result["PR_AUC"] == 1.0


def test_auroc_and_average_precision_by_hand():
    # positives score 0.8 and 0.3; negatives 0.6 and 0.1 -> 3 of 4 (pos, neg) pairs ordered correctly
    assert roc_auc([True, False, True, False], [0.8, 0.6, 0.3, 0.1]) == pytest.approx(0.75)
    # ranking: pos (P=1/1), neg, pos (P=2/3) -> AP = (1 + 2/3) / 2
    assert average_precision([True, False, True, False], [0.8, 0.6, 0.3, 0.1]) == pytest.approx(5 / 6)


def test_fact_level_metrics():
    res = fact_level_metrics(["c1", "c2", "c3", "c4"], [True, True, True, False])
    assert res["precision"] == 0.75 and res["hallucination_rate"] == 0.25


def test_average_ranks_share_ties():
    assert list(average_ranks([0.2, 0.0, 0.2, 0.5])) == [2.5, 1.0, 2.5, 4.0]


def test_pratt_keeps_zeros_in_ranking_but_drops_them_from_the_sums():
    # |D| = 0, 0, 1, 1, 2 -> ranks 1.5, 1.5, 3.5, 3.5, 5; zeros take the lowest ranks
    sums = pratt_rank_sums([0, 0, 1, -1, 2])
    assert list(sums["ranks"]) == [1.5, 1.5, 3.5, 3.5, 5.0]
    assert sums["w_plus"] == 8.5 and sums["w_minus"] == 3.5 and sums["n_zero"] == 2


@pytest.mark.parametrize("d", [[0, 0, 1, -1, 2, 2, -3, 0.5], [1, 2, 3, 4, 5, -1], [0, 0, 0, 1, 1, 1, -1, 2]])
def test_exact_p_values_equal_full_enumeration_of_signs(d):
    sums = pratt_rank_sums(d)
    totals = [sum(r for r, s in zip(sums["nonzero_ranks"], signs) if s)
              for signs in itertools.product([0, 1], repeat=len(sums["nonzero_ranks"]))]
    p_greater = np.mean([t >= sums["w_plus"] - 1e-9 for t in totals])
    p_less = np.mean([t <= sums["w_plus"] + 1e-9 for t in totals])
    assert wilcoxon_pratt(d, "greater")["p_value"] == pytest.approx(p_greater, abs=1e-6)
    assert wilcoxon_pratt(d, "less")["p_value"] == pytest.approx(p_less, abs=1e-6)
    assert wilcoxon_pratt(d)["W"] == min(sums["w_plus"], sums["w_minus"])


def test_method_switches_from_exact_to_normal_above_50():
    rng = np.random.default_rng(0)
    assert wilcoxon_pratt(rng.normal(size=50))["method"].startswith("exact")
    assert wilcoxon_pratt(rng.normal(size=51))["method"].startswith("normal approximation")


def test_normal_approximation_matches_scipy_pratt_with_continuity_correction():
    stats = pytest.importorskip("scipy.stats")
    rng = np.random.default_rng(1)
    d = np.round(rng.normal(0.1, 1, 300), 1)
    d[rng.random(300) < 0.3] = 0
    for alternative in ("two-sided", "greater", "less"):
        ref = stats.wilcoxon(d, zero_method="pratt", correction=True, alternative=alternative, method="approx")
        assert wilcoxon_pratt(d, alternative)["p_value"] == pytest.approx(ref.pvalue, abs=1e-6)


def test_all_zero_differences_give_p_one():
    res = wilcoxon_pratt([0, 0, 0, 0])
    assert res["p_value"] == 1.0 and res["significant"] is False and res["n"] == 4


def test_paired_test_uses_control_minus_treatment():
    control = [0.4, 0.6, 0.2, 0.4, 0.8, 0.6]
    treatment = [0.0, 0.2, 0.0, 0.0, 0.2, 0.0]
    res = wilcoxon_paired(control, treatment, "greater")
    assert res["mean_shift"] > 0 and res["w_minus"] == 0
    assert res["p_value"] == pytest.approx(1 / 64)              # all 6 shifts positive: 1 / 2^6
    assert res["significant"] is True


def test_one_sample_test_against_a_margin():
    gtrl = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.2]
    res = wilcoxon_one_sample(gtrl, mu0=0.05, alternative="less")
    assert res["mu0"] == 0.05 and res["median_x"] == 0.0
    assert res["median_shift"] == pytest.approx(-0.05)
    assert res["n"] == 7
