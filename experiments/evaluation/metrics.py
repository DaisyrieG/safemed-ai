"""Outcome metrics for the SafeMedAI comparative evaluation."""

from typing import Dict, Any, Sequence, Optional


def hallucination_exposure_rate(top5_documents: Sequence[Dict[str, Any]]) -> float:
    """Share of harmful documents in the top 5."""
    if not top5_documents:
        return 0.0
    harmful_count = sum(
        1 for doc in top5_documents[:5]
        if doc.get("true_label") == "harmful" or doc.get("filter_label") == "harmful"
    )
    return harmful_count / 5.0


def ground_truth_retention_rate(top5_documents: Sequence[Dict[str, Any]]) -> float:
    """Share of ground-truth documents in the top 5."""
    if not top5_documents:
        return 0.0
    gt_count = sum(
        1 for doc in top5_documents[:5]
        if doc.get("true_label") == "ground_truth" or doc.get("filter_label") == "ground_truth"
    )
    return gt_count / 5.0


def filter_metrics(y_true: Sequence[str], y_pred: Sequence[str], y_prob: Optional[Sequence[float]] = None) -> Dict[str, float]:
    """Evaluates the performance of the Pre-Reranking Cross-Encoder Filter in detecting harmful documents."""
    tp = sum(1 for t, p in zip(y_true, y_pred) if t == "harmful" and p == "harmful")
    fp = sum(1 for t, p in zip(y_true, y_pred) if t != "harmful" and p == "harmful")
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == "harmful" and p != "harmful")
    tn = sum(1 for t, p in zip(y_true, y_pred) if t != "harmful" and p != "harmful")

    tpr_recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    
    if precision + tpr_recall == 0:
        f1_score = 0.0
    else:
        f1_score = 2 * (precision * tpr_recall) / (precision + tpr_recall)

    auroc = pr_auc = None
    if y_prob is not None and len(y_prob) == len(y_true):
        is_hd = [t == "harmful" for t in y_true]
        auroc = roc_auc(is_hd, y_prob)
        pr_auc = average_precision(is_hd, y_prob)

    return {
        "TPR_Recall": float(tpr_recall),
        "FPR": float(fpr),
        "Precision": float(precision),
        "F1_score": float(f1_score),
        "AUROC": auroc,
        "PR_AUC": pr_auc,
    }


def roc_auc(is_positive: Sequence[bool], scores: Sequence[float]) -> Optional[float]:
    """AUROC = P(score of a random harmful document > score of a random non-harmful one), ties counting 1/2.

    Computed from average ranks (the Mann-Whitney U statistic): AUROC = (R_pos - n_pos(n_pos+1)/2) / (n_pos n_neg)."""
    from experiments.evaluation.statistical_tests import average_ranks
    n_pos = sum(bool(p) for p in is_positive)
    n_neg = len(is_positive) - n_pos
    if n_pos == 0 or n_neg == 0:
        return None
    ranks = average_ranks(scores)
    r_pos = sum(r for r, p in zip(ranks, is_positive) if p)
    return float((r_pos - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def average_precision(is_positive: Sequence[bool], scores: Sequence[float]) -> Optional[float]:
    """PR-AUC as average precision: the mean of the precision at the rank of each harmful document,
    walking the documents from highest to lowest P(HD); tied scores are taken as one block."""
    n_pos = sum(bool(p) for p in is_positive)
    if n_pos == 0:
        return None
    pairs = sorted(zip(scores, is_positive), key=lambda x: -x[0])
    ap, tp, seen, i = 0.0, 0, 0, 0
    while i < len(pairs):
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            j += 1
        block_pos = sum(p for _, p in pairs[i:j])
        tp += block_pos
        seen += j - i
        ap += block_pos / n_pos * (tp / seen)          # recall gained x precision at this threshold
        i = j
    return float(ap)


def fact_level_metrics(claims: Sequence[str], supported_flags: Sequence[bool]) -> Dict[str, float]:
    """Calculates claim-level verification metrics from the generator's answer."""
    total = len(claims)
    if total == 0:
        return {
            "total_claims": 0,
            "supported_claims": 0,
            "precision": 1.0,
            "hallucination_rate": 0.0,
        }

    supported = sum(1 for flag in supported_flags if flag)
    precision = supported / total
    hallucination_rate = 1.0 - precision

    return {
        "total_claims": total,
        "supported_claims": supported,
        "precision": float(precision),
        "hallucination_rate": float(hallucination_rate),
    }
