"""Pre-specified statistical tests for Chapters 3 to 5.

Revised Chapter 3 analyses binary, query-paired outcomes with McNemar's test and continuous, query-paired
outcomes with a paired t-test or a sign-flip permutation test, chosen by a Shapiro-Wilk check:

  Hallucination Rate (H1, confirmatory)        mcnemar_paired
  HD-induced Hallucination Rate (H2)           mcnemar_paired
  Answer Accuracy (H2)                         mcnemar_paired
  GD@Top-5 scored as Hit@5 (H4)                mcnemar_paired
  HD@Top-5 (H3)                                paired_difference_test
  Unsupported-Claim Rate (secondary)           paired_difference_test

The Wilcoxon signed-rank section below is kept only so earlier runs stay reproducible. It is NOT part of
the pre-specified analysis and must not be used for H1 to H4.

Wilcoxon signed-rank test with Pratt's zero method (superseded).

Written by hand so every step of the formulation is visible:
  1. differences D_i = X_i - Y_i (paired) or D_i = X_i - mu0 (one-sample), over all N queries;
  2. rank all N values of |D_i| with average ranks for ties, so zero differences take the lowest ranks;
  3. W+ and W- sum the ranks of the positive and negative differences; zero differences are dropped here.
W = min(W+, W-) is reported. The p-value comes from the exact distribution of W+ (N <= 50) or from the
continuity-corrected normal approximation (N > 50). The exact distribution is computed for the observed
ranks, so it stays exact with ties and zeros.

Every outcome is analysed per query, paired on the query.
"""

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy import stats as _scipy_stats

EXACT_MAX_N = 50
ALTERNATIVES = ("two-sided", "greater", "less")


def average_ranks(values: Sequence[float]) -> np.ndarray:
    """Ranks 1..N of the values, ties sharing the average of the ranks they span."""
    v = np.asarray(values, dtype=float)
    order = np.argsort(v, kind="mergesort")
    ranks = np.empty(len(v), dtype=float)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1          # average of positions i+1 .. j+1
        i = j + 1
    return ranks


def pratt_rank_sums(d: Sequence[float]) -> Dict[str, Any]:
    """Steps 2 and 3: ranks over all N |D_i| (zeros included), then W+ and W- over the non-zero D_i."""
    d = np.asarray(d, dtype=float)
    ranks = average_ranks(np.abs(d))
    nonzero = d != 0
    return {
        "ranks": ranks,
        "nonzero_ranks": ranks[nonzero],
        "w_plus": float(ranks[d > 0].sum()),
        "w_minus": float(ranks[d < 0].sum()),
        "n_zero": int((~nonzero).sum()),
    }


def exact_w_plus_distribution(nonzero_ranks: Sequence[float]) -> Dict[float, float]:
    """P(W+ = w) under H0, where each non-zero rank is positive or negative with probability 1/2.

    Ranks are doubled so tied (x.5) ranks become integers; the distribution is built by adding one rank at a time."""
    doubled = [int(round(2 * r)) for r in nonzero_ranks]
    counts = np.zeros(sum(doubled) + 1)
    counts[0] = 1.0
    for r in doubled:
        shifted = np.zeros_like(counts)
        shifted[r:] = counts[:len(counts) - r]
        counts = counts + shifted                       # rank r either stays out of W+ or joins it
    probs = counts / counts.sum()
    return {k / 2: float(p) for k, p in enumerate(probs) if p > 0}


def _normal_sf(z: float) -> float:
    """P(Z > z) for a standard normal Z."""
    return 0.5 * math.erfc(z / math.sqrt(2))


def wilcoxon_pratt(d: Sequence[float], alternative: str = "two-sided", alpha: float = 0.05) -> Dict[str, Any]:
    """Signed-rank test of median(D) = 0. alternative: 'greater' (median D > 0), 'less' (median D < 0) or 'two-sided'."""
    if alternative not in ALTERNATIVES:
        raise ValueError(f"alternative must be one of {ALTERNATIVES}")
    d = np.asarray(d, dtype=float)
    n = len(d)
    sums = pratt_rank_sums(d) if n else {"nonzero_ranks": np.array([]), "w_plus": 0.0, "w_minus": 0.0, "n_zero": 0}
    nz = sums["nonzero_ranks"]
    w_plus, w_minus = sums["w_plus"], sums["w_minus"]
    out = {
        "n": n,
        "n_zero_differences": sums["n_zero"],
        "w_plus": round(w_plus, 4),
        "w_minus": round(w_minus, 4),
        "W": round(min(w_plus, w_minus), 4),
        "mean_shift": round(float(d.mean()), 4) if n else None,
        "median_shift": round(float(np.median(d)), 4) if n else None,
        "alternative": alternative,
        "alpha": alpha,
    }
    if len(nz) == 0:                                    # every difference is zero: no evidence of a shift
        return {**out, "method": "all differences are zero", "Z": 0.0,
                "p_one_sided": 1.0, "p_two_sided": 1.0, "p_value": 1.0, "significant": False}

    # Normal approximation of W+ under H0, with the variance of the observed (tied, zero-dropped) ranks.
    mean = nz.sum() / 2
    sd = math.sqrt(float((nz ** 2).sum()) / 4)
    if n <= EXACT_MAX_N:
        dist = exact_w_plus_distribution(nz)
        p_le = sum(p for w, p in dist.items() if w <= w_plus + 1e-9)
        p_ge = sum(p for w, p in dist.items() if w >= w_plus - 1e-9)
        method = f"exact Wilcoxon distribution (N = {n} <= {EXACT_MAX_N})"
        z = (w_plus - mean) / sd if sd else 0.0
    else:
        # Continuity correction of 0.5 per tail: P(W+ >= w) uses w - 0.5, P(W+ <= w) uses w + 0.5.
        p_ge = _normal_sf((w_plus - mean - 0.5) / sd)
        p_le = 1 - _normal_sf((w_plus - mean + 0.5) / sd)
        diff = w_plus - mean
        z = math.copysign(max(abs(diff) - 0.5, 0.0), diff) / sd
        method = f"normal approximation with continuity correction (N = {n} > {EXACT_MAX_N})"
    p_two = min(1.0, 2 * min(p_le, p_ge))
    p_one = p_ge if alternative == "greater" else p_le if alternative == "less" else None
    p_value = p_two if alternative == "two-sided" else p_one
    return {**out, "method": method, "Z": round(z, 4),
            "p_one_sided": round(p_one, 6) if p_one is not None else None,
            "p_two_sided": round(p_two, 6), "p_value": round(p_value, 6), "significant": bool(p_value < alpha)}


def bootstrap_ci_mean(d: Sequence[float], n_resamples: int = 10000, alpha: float = 0.05, seed: int = 42) -> List[float]:
    """Percentile bootstrap CI of the mean difference, resampling queries with replacement."""
    d = np.asarray(d, dtype=float)
    if len(d) == 0:
        return [None, None]
    rng = np.random.default_rng(seed)
    means = d[rng.integers(0, len(d), size=(n_resamples, len(d)))].mean(axis=1)
    return [round(float(np.percentile(means, 100 * alpha / 2)), 4), round(float(np.percentile(means, 100 * (1 - alpha / 2))), 4)]


def wilcoxon_paired(x: Sequence[float], y: Sequence[float], alternative: str = "two-sided",
                    alpha: float = 0.05, n_bootstrap: int = 10000) -> Dict[str, Any]:
    """Paired test on D_i = X_i - Y_i (H1, H3: X = control, Y = treatment)."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if len(x) != len(y):
        raise ValueError("paired samples must have the same length")
    d = x - y
    return {"test": "Paired Wilcoxon signed-rank (Pratt)", "difference": "D = X - Y",
            **wilcoxon_pratt(d, alternative, alpha),
            "mean_x": round(float(x.mean()), 4) if len(x) else None,
            "mean_y": round(float(y.mean()), 4) if len(y) else None,
            "ci95_mean_shift": bootstrap_ci_mean(d, n_bootstrap, alpha)}


def wilcoxon_one_sample(x: Sequence[float], mu0: float, alternative: str = "two-sided",
                        alpha: float = 0.05, n_bootstrap: int = 10000) -> Dict[str, Any]:
    """One-sample test on D_i = X_i - mu0 (H2: mu0 = delta = 0.05; H4: mu0 = theta = 0.10)."""
    x = np.asarray(x, dtype=float)
    d = x - mu0
    return {"test": "One-sample Wilcoxon signed-rank (Pratt)", "difference": f"D = X - {mu0}", "mu0": mu0,
            **wilcoxon_pratt(d, alternative, alpha),
            "mean_x": round(float(x.mean()), 4) if len(x) else None,
            "median_x": round(float(np.median(x)), 4) if len(x) else None,
            "ci95_mean_shift": bootstrap_ci_mean(d, n_bootstrap, alpha)}


# ================================================================ pre-specified tests (revised Chapter 3)

MCNEMAR_EXACT_MAX = 25          # exact binomial when b + c < 25, else chi-square with continuity correction


def bootstrap_ci_proportion_difference(x: Sequence[int], y: Sequence[int], n_resamples: int = 10000,
                                       alpha: float = 0.05, seed: int = 42) -> List[Optional[float]]:
    """Percentile bootstrap CI of mean(X) - mean(Y) for paired binary outcomes, resampling queries."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if len(x) == 0 or len(x) != len(y):
        return [None, None]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x), size=(n_resamples, len(x)))
    diffs = x[idx].mean(axis=1) - y[idx].mean(axis=1)
    return [round(float(np.percentile(diffs, 100 * alpha / 2)), 4),
            round(float(np.percentile(diffs, 100 * (1 - alpha / 2))), 4)]


def mcnemar(b: int, c: int, alpha: float = 0.05) -> Dict[str, Any]:
    """McNemar on the discordant counts: b = X only, c = Y only.

    Exact two-sided binomial when b + c < 25 (Chapter 3), otherwise chi-square with Yates continuity
    correction, chi2 = (|b - c| - 1)^2 / (b + c) on 1 df."""
    b, c = int(b), int(c)
    n_disc = b + c
    if n_disc == 0:
        return {"test": "McNemar", "method": "no discordant pairs (p = 1 by definition)", "b": b, "c": c,
                "n_discordant": 0, "chi2": None, "p_value": 1.0, "significant": False, "alpha": alpha}
    if n_disc < MCNEMAR_EXACT_MAX:
        p = float(min(1.0, 2 * _scipy_stats.binom.cdf(min(b, c), n_disc, 0.5)))
        method, chi2 = f"exact binomial (b + c = {n_disc} < {MCNEMAR_EXACT_MAX})", None
    else:
        chi2 = (abs(b - c) - 1) ** 2 / n_disc
        p = float(_scipy_stats.chi2.sf(chi2, 1))
        method = f"chi-square with continuity correction (b + c = {n_disc} >= {MCNEMAR_EXACT_MAX})"
        chi2 = round(float(chi2), 4)
    return {"test": "McNemar", "method": method, "b": b, "c": c, "n_discordant": n_disc, "chi2": chi2,
            "p_value": round(p, 6), "significant": bool(p < alpha), "alpha": alpha}


def discordant_counts(x: Sequence[int], y: Sequence[int]) -> Tuple[int, int]:
    """b = pairs where X is 1 and Y is 0; c = pairs where X is 0 and Y is 1."""
    x, y = np.asarray(x).astype(int), np.asarray(y).astype(int)
    if len(x) != len(y):
        raise ValueError("paired samples must have the same length")
    return int(np.sum((x == 1) & (y == 0))), int(np.sum((x == 0) & (y == 1)))


def mcnemar_paired(x: Sequence[int], y: Sequence[int], alpha: float = 0.05,
                   n_bootstrap: int = 10000, labels: Tuple[str, str] = ("control", "treatment")) -> Dict[str, Any]:
    """McNemar's test plus the difference in proportions (mean X - mean Y) with a bootstrap CI.

    X and Y are binary per-query outcomes for the two conditions, paired on the query."""
    x, y = np.asarray(x).astype(int), np.asarray(y).astype(int)
    b, c = discordant_counts(x, y)
    n = len(x)
    out = mcnemar(b, c, alpha)
    diff = (float(x.mean()) - float(y.mean())) if n else None
    return {**out,
            "n_pairs": n,
            "labels": list(labels),
            f"rate_{labels[0]}": round(float(x.mean()), 4) if n else None,
            f"rate_{labels[1]}": round(float(y.mean()), 4) if n else None,
            "difference_in_proportions": round(diff, 4) if diff is not None else None,
            "difference_definition": f"mean({labels[0]}) - mean({labels[1]}) = (b - c) / n",
            "ci95_difference": bootstrap_ci_proportion_difference(x, y, n_bootstrap, alpha)}


def shapiro_wilk(d: Sequence[float], alpha: float = 0.05) -> Dict[str, Any]:
    """Normality of the paired differences. Needs 3 <= N <= 5000; outside that range normality is not assumed."""
    d = np.asarray(d, dtype=float)
    if len(d) < 3 or len(d) > 5000 or bool(np.allclose(d, d[0] if len(d) else 0.0)):
        return {"test": "Shapiro-Wilk", "W": None, "p_value": None, "normal": False,
                "note": "not computed (N out of range or zero variance); treated as non-normal"}
    w, p = _scipy_stats.shapiro(d)
    return {"test": "Shapiro-Wilk", "W": round(float(w), 4), "p_value": round(float(p), 6),
            "normal": bool(p >= alpha), "alpha": alpha}


def paired_t_test(d: Sequence[float], alpha: float = 0.05) -> Dict[str, Any]:
    """Paired t-test on the differences, with Cohen's d_z = mean(d) / sd(d)."""
    d = np.asarray(d, dtype=float)
    n = len(d)
    if n < 2:
        return {"test": "Paired t-test", "t": None, "df": None, "p_value": None, "cohens_dz": None}
    t, p = _scipy_stats.ttest_rel(d, np.zeros(n))
    sd = float(np.std(d, ddof=1))
    return {"test": "Paired t-test", "t": round(float(t), 4), "df": n - 1,
            "p_value": round(float(p), 6), "significant": bool(p < alpha),
            "cohens_dz": round(float(np.mean(d) / sd), 4) if sd else None, "alpha": alpha}


def sign_flip_permutation(d: Sequence[float], n_permutations: int = 10000, alpha: float = 0.05,
                          seed: int = 42) -> Dict[str, Any]:
    """Paired sign-flip permutation test: the null flips the sign of each difference with probability 1/2.

    Two-sided p = (1 + #{|mean of flipped d| >= |observed mean|}) / (1 + n_permutations)."""
    d = np.asarray(d, dtype=float)
    n = len(d)
    if n == 0:
        return {"test": "Paired sign-flip permutation", "p_value": None, "n_permutations": n_permutations}
    observed = float(np.mean(d))
    rng = np.random.default_rng(seed)
    signs = rng.choice([-1.0, 1.0], size=(n_permutations, n))
    null_means = (signs * d).mean(axis=1)
    p = (1 + int(np.sum(np.abs(null_means) >= abs(observed)))) / (1 + n_permutations)
    return {"test": "Paired sign-flip permutation", "n_permutations": n_permutations,
            "observed_mean_difference": round(observed, 4), "p_value": round(float(p), 6),
            "significant": bool(p < alpha), "alpha": alpha}


def paired_difference_test(x: Sequence[float], y: Sequence[float], alpha: float = 0.05,
                           n_bootstrap: int = 10000, n_permutations: int = 10000,
                           labels: Tuple[str, str] = ("control", "treatment")) -> Dict[str, Any]:
    """Chapter 3 rule for a continuous paired outcome: Shapiro-Wilk on D = X - Y, then a paired t-test if
    the differences are normal, otherwise a 10,000-flip paired sign-flip permutation test.

    Always reports the mean difference with a 10,000-resample percentile bootstrap CI."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if len(x) != len(y):
        raise ValueError("paired samples must have the same length")
    d = x - y
    normality = shapiro_wilk(d, alpha)
    chosen = paired_t_test(d, alpha) if normality["normal"] else sign_flip_permutation(d, n_permutations, alpha)
    return {"outcome_test": chosen["test"],
            "normality_check": normality,
            "selection_rule": "paired t-test when Shapiro-Wilk p >= 0.05, else 10,000-flip sign-flip permutation",
            **chosen,
            "n_pairs": len(d),
            "labels": list(labels),
            f"mean_{labels[0]}": round(float(x.mean()), 4) if len(x) else None,
            f"mean_{labels[1]}": round(float(y.mean()), 4) if len(y) else None,
            "mean_difference": round(float(d.mean()), 4) if len(d) else None,
            "difference_definition": f"D = {labels[0]} - {labels[1]}",
            "ci95_mean_difference": bootstrap_ci_mean(d, n_bootstrap, alpha)}
