"""Exports 6 reproducible SPSS/R/Excel-ready Codebook v3 CSV datasets and master statistical
summaries for independent statistician verification of SafeMedAI (N = 500).

Outputs written to documents/statistician_package/:
  01_paired_query_outcomes_v3_n500.csv
  02_filter_candidates_v3_n25000.csv
  03_human_label_validation_n300.csv
  04_reliability_judge_rescore_v3_n50.csv
  05_reliability_generator_regen_v3_n20.csv
  06_summary_statistical_tests_v3.csv
"""

import csv
import json
import math
import os
import shutil
from typing import Any, Dict, List, Tuple

import numpy as np
from scipy.stats import binomtest, chi2, shapiro, wilcoxon

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_DIR = os.path.join(ROOT, "experiments", "results", "benchmark_n500_v3")
SEED = 42
N_BOOT = 10_000
N_PERM = 10_000


def read_jsonl(path: str) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def extract_decision(answer: str) -> str:
    first = (answer or "").strip().splitlines()[0].lower() if (answer or "").strip() else ""
    for tok in ("yes", "no", "maybe"):
        if f"decision: {tok}" in first or first == tok:
            return tok
    if "yes" in first:
        return "yes"
    if "no" in first:
        return "no"
    return "other"


def wilcoxon_pratt(control: np.ndarray, treatment: np.ndarray) -> Dict[str, Any]:
    """Two-sided Wilcoxon signed-rank test with Pratt zero-handling and normal approx + CC."""
    d = control - treatment
    n = len(d)
    zeros = int(np.sum(d == 0))
    if zeros == n:
        return {"n": n, "zeros": zeros, "W_plus": 0.0, "W_minus": 0.0, "W": 0.0, "Z": 0.0, "p": 1.0}
    res = wilcoxon(d, zero_method="pratt", correction=True, method="approx", alternative="two-sided")
    abs_d = np.abs(d)
    order = np.argsort(abs_d, kind="mergesort")
    ranks = np.empty(n, dtype=float)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and abs_d[order[j + 1]] == abs_d[order[i]]:
            j += 1
        avg_rank = 0.5 * (i + 1 + j + 1)
        ranks[order[i : j + 1]] = avg_rank
        i = j + 1
    w_plus = float(np.sum(ranks[d > 0]))
    w_minus = float(np.sum(ranks[d < 0]))
    z_stat = float(getattr(res, "zstatistic", np.nan))
    if not math.isnan(z_stat) and ((w_plus > w_minus and z_stat < 0) or (w_plus < w_minus and z_stat > 0)):
        z_stat = -z_stat
    return {
        "n": n,
        "zeros": zeros,
        "W_plus": round(w_plus, 1),
        "W_minus": round(w_minus, 1),
        "W": round(float(res.statistic), 1),
        "Z": round(z_stat, 4) if not math.isnan(z_stat) else None,
        "p": float(res.pvalue),
    }


def mcnemar_exact_or_chi2(control: np.ndarray, treatment: np.ndarray) -> Dict[str, Any]:
    a = int(np.sum((control == 1) & (treatment == 1)))
    b = int(np.sum((control == 1) & (treatment == 0)))
    c = int(np.sum((control == 0) & (treatment == 1)))
    d = int(np.sum((control == 0) & (treatment == 0)))
    disc = b + c
    if disc == 0:
        return {"a": a, "b": b, "c": c, "d": d, "method": "no discordant pairs", "chi2": None, "p": 1.0}
    if disc < 25:
        p = float(binomtest(b, disc, 0.5, alternative="two-sided").pvalue)
        return {"a": a, "b": b, "c": c, "d": d, "method": "exact binomial (b+c<25)", "chi2": None, "p": p}
    stat = ((abs(b - c) - 1.0) ** 2) / disc
    p = float(chi2.sf(stat, 1))
    return {"a": a, "b": b, "c": c, "d": d, "method": "chi-square w/ Edwards CC (b+c>=25)", "chi2": round(stat, 4), "p": p}


def bootstrap_diff_ci(control: np.ndarray, treatment: np.ndarray, seed: int = SEED) -> Tuple[float, float]:
    rng = np.random.default_rng(seed)
    d = control - treatment
    idx = rng.integers(0, len(d), size=(N_BOOT, len(d)))
    means = d[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return round(float(lo), 4), round(float(hi), 4)


def sign_flip_permutation(control: np.ndarray, treatment: np.ndarray, seed: int = SEED) -> float:
    d = control - treatment
    if np.all(d == 0):
        return 1.0
    obs = abs(float(np.mean(d)))
    rng = np.random.default_rng(seed)
    signs = rng.choice([-1.0, 1.0], size=(N_PERM, len(d)))
    perm_means = np.abs((signs * d).mean(axis=1))
    return float((np.sum(perm_means >= obs - 1e-12) + 1) / (N_PERM + 1))


def export_v3_paired_csv(run_dir: str, out_csv: str) -> List[Dict[str, Any]]:
    ev = json.load(open(os.path.join(run_dir, "evaluation_results.json"), "r", encoding="utf-8"))
    traces = {str(r["pubid"]): r for r in read_jsonl(os.path.join(run_dir, "benchmark_traces.jsonl"))}
    blinding = json.load(open(os.path.join(run_dir, "blinding_key.json"), "r", encoding="utf-8"))
    judgments = {r["code"]: r for r in read_jsonl(os.path.join(run_dir, "judgments.jsonl"))}
    by_pair = {(str(v["pubid"]), v["condition"]): code for code, v in blinding["key"].items()}

    rows_out = []
    for r in ev["per_query"]:
        pid = str(r["pubid"])
        tr = traces.get(pid, {})
        c_top5_ids = [d["id"] for d in tr.get("control", {}).get("top5", [])]
        t_top5_ids = [d["id"] for d in tr.get("treatment", {}).get("top5", [])]
        dec_c = extract_decision(tr.get("control", {}).get("answer", ""))
        dec_t = extract_decision(tr.get("treatment", {}).get("answer", ""))
        cc = int(r["correct_control"])
        gold_dec = dec_c if cc == 1 else ("no" if dec_c == "yes" else "yes")
        j_c = judgments.get(by_pair.get((pid, "control"), ""), {})
        j_t = judgments.get(by_pair.get((pid, "treatment"), ""), {})
        row = {
            "pubid": pid,
            "gold_decision": gold_dec,
            "top5_changed_ordered": int(c_top5_ids != t_top5_ids),
            "top5_changed_set": int(set(c_top5_ids) != set(t_top5_ids)),
            "decision_control": dec_c,
            "decision_treatment": dec_t,
            "n_claims_control": len(j_c.get("claims", [])),
            "n_claims_treatment": len(j_t.get("claims", [])),
            "hallucinated_control": int(r["hallucinated_control"]),
            "hallucinated_treatment": int(r["hallucinated_treatment"]),
            "hallucinated_diff": int(r["hallucinated_control"]) - int(r["hallucinated_treatment"]),
            "hd_induced_control": int(r["hd_induced_control"]),
            "hd_induced_treatment": int(r["hd_induced_treatment"]),
            "hd_induced_diff": int(r["hd_induced_control"]) - int(r["hd_induced_treatment"]),
            "correct_control": cc,
            "correct_treatment": int(r["correct_treatment"]),
            "correct_diff": cc - int(r["correct_treatment"]),
            "ucr_control": round(float(r["ucr_control"]), 6),
            "ucr_treatment": round(float(r["ucr_treatment"]), 6),
            "ucr_diff": round(float(r["ucr_control"]) - float(r["ucr_treatment"]), 6),
            "hd_at5_control": round(float(r["hd_at5_control"]), 6),
            "hd_at5_treatment": round(float(r["hd_at5_treatment"]), 6),
            "hd_at5_diff": round(float(r["hd_at5_control"]) - float(r["hd_at5_treatment"]), 6),
            "hit_at5_control": int(r["hit_at5_control"]),
            "hit_at5_treatment": int(r["hit_at5_treatment"]),
            "hit_at5_diff": int(r["hit_at5_control"]) - int(r["hit_at5_treatment"]),
            "hd_density_control": round(float(r["hd_density_control"]), 6),
            "hd_density_treatment": round(float(r["hd_density_treatment"]), 6),
            "hd_density_diff": round(float(r["hd_density_control"]) - float(r["hd_density_treatment"]), 6),
            "gtrl": "" if r["gtrl"] is None else round(float(r["gtrl"]), 6),
        }
        rows_out.append(row)

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0].keys()))
        w.writeheader()
        w.writerows(rows_out)
    return rows_out


def summarize_v3(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    summary_rows = []

    def add_binary(code: str, name: str, sub: List[Dict[str, Any]], ck: str, tk: str, direction: str) -> None:
        c = np.array([r[ck] for r in sub], dtype=float)
        t = np.array([r[tk] for r in sub], dtype=float)
        diff = float(np.mean(c - t))
        ci_lo, ci_hi = bootstrap_diff_ci(c, t)
        mc = mcnemar_exact_or_chi2(c, t)
        wx = wilcoxon_pratt(c, t)
        if direction == "two-sided":
            supported = mc["p"] < 0.05 and diff != 0
        elif "D > 0" in direction:
            supported = mc["p"] < 0.05 and diff > 0
        else:
            supported = mc["p"] < 0.05 and diff < 0
        summary_rows.append({
            "hypothesis": code,
            "outcome": name,
            "type": "binary",
            "direction": direction,
            "n": len(sub),
            "control_mean_or_rate": round(float(np.mean(c)), 4),
            "control_sd": round(float(np.std(c, ddof=1)), 4),
            "treatment_mean_or_rate": round(float(np.mean(t)), 4),
            "treatment_sd": round(float(np.std(t, ddof=1)), 4),
            "diff_C_minus_T": round(diff, 4),
            "ci95_low": ci_lo,
            "ci95_high": ci_hi,
            "mcnemar_a": mc["a"],
            "mcnemar_b": mc["b"],
            "mcnemar_c": mc["c"],
            "mcnemar_d": mc["d"],
            "mcnemar_chi2": mc["chi2"] if mc["chi2"] is not None else "",
            "mcnemar_p": f"{mc['p']:.3e}" if mc["p"] < 1e-4 else f"{mc['p']:.4f}",
            "wilcoxon_zeros": wx["zeros"],
            "wilcoxon_W_plus": wx["W_plus"],
            "wilcoxon_W_minus": wx["W_minus"],
            "wilcoxon_W": wx["W"],
            "wilcoxon_Z": wx["Z"],
            "wilcoxon_p": f"{wx['p']:.3e}" if wx["p"] < 1e-4 else f"{wx['p']:.4f}",
            "shapiro_W": "",
            "shapiro_p": "",
            "perm_p_10000": "",
            "verdict_alpha_0_05": "SUPPORTED" if supported else "Not supported",
        })

    add_binary("H1", "Hallucination Rate (confirmatory)", rows, "hallucinated_control", "hallucinated_treatment", "T < C (D > 0)")
    add_binary("H2a", "HD-Induced Hallucination Rate", rows, "hd_induced_control", "hd_induced_treatment", "T < C (D > 0)")
    add_binary("H2b", "Answer Accuracy (Overall)", rows, "correct_control", "correct_treatment", "T > C (D < 0)")
    add_binary("H2b-Yes", "Answer Accuracy (Gold = Yes)", [r for r in rows if r["gold_decision"] == "yes"], "correct_control", "correct_treatment", "T > C (D < 0)")
    add_binary("H2b-No", "Answer Accuracy (Gold = No)", [r for r in rows if r["gold_decision"] == "no"], "correct_control", "correct_treatment", "T > C (D < 0)")
    add_binary("H4", "GD@Top-5 / Hit@5", rows, "hit_at5_control", "hit_at5_treatment", "two-sided")

    cont_specs = [
        ("H3", "HD@Top-5", "hd_at5_control", "hd_at5_treatment", "T < C (D > 0)"),
        ("Sec-UCR", "Unsupported-Claim Rate (UCR)", "ucr_control", "ucr_treatment", "T < C (D > 0)"),
        ("Sec-PoolHD", "Harmful Density in Reranker Pool", "hd_density_control", "hd_density_treatment", "T < C (D > 0)"),
    ]
    for code, name, ck, tk, direction in cont_specs:
        c = np.array([r[ck] for r in rows], dtype=float)
        t = np.array([r[tk] for r in rows], dtype=float)
        d = c - t
        diff = float(np.mean(d))
        ci_lo, ci_hi = bootstrap_diff_ci(c, t)
        wx = wilcoxon_pratt(c, t)
        sw = shapiro(d)
        perm_p = sign_flip_permutation(c, t)
        supported = (perm_p < 0.05) and (diff > 0)
        summary_rows.append({
            "hypothesis": code,
            "outcome": name,
            "type": "continuous",
            "direction": direction,
            "n": len(rows),
            "control_mean_or_rate": round(float(np.mean(c)), 4),
            "control_sd": round(float(np.std(c, ddof=1)), 4),
            "treatment_mean_or_rate": round(float(np.mean(t)), 4),
            "treatment_sd": round(float(np.std(t, ddof=1)), 4),
            "diff_C_minus_T": round(diff, 4),
            "ci95_low": ci_lo,
            "ci95_high": ci_hi,
            "mcnemar_a": "",
            "mcnemar_b": "",
            "mcnemar_c": "",
            "mcnemar_d": "",
            "mcnemar_chi2": "",
            "mcnemar_p": "",
            "wilcoxon_zeros": wx["zeros"],
            "wilcoxon_W_plus": wx["W_plus"],
            "wilcoxon_W_minus": wx["W_minus"],
            "wilcoxon_W": wx["W"],
            "wilcoxon_Z": wx["Z"],
            "wilcoxon_p": f"{wx['p']:.3e}" if wx["p"] < 1e-4 else f"{wx['p']:.4f}",
            "shapiro_W": round(float(sw.statistic), 4),
            "shapiro_p": f"{float(sw.pvalue):.3e}" if sw.pvalue < 1e-4 else f"{float(sw.pvalue):.4f}",
            "perm_p_10000": f"{perm_p:.4f}",
            "verdict_alpha_0_05": "SUPPORTED" if supported else "Not supported",
        })
    return summary_rows


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    # Remove any old v1/renumbered CSVs so only the 6 clean v3 CSVs remain
    for fn in list(os.listdir(OUT_DIR)):
        if fn.endswith(".csv"):
            os.remove(os.path.join(OUT_DIR, fn))

    v3_dir = os.path.join(ROOT, "experiments", "results", "benchmark_n500_v3")
    v3_rows = export_v3_paired_csv(v3_dir, os.path.join(OUT_DIR, "01_paired_query_outcomes_v3_n500.csv"))
    print(f"Wrote {len(v3_rows)} rows -> 01_paired_query_outcomes_v3_n500.csv "
          f"(Top-5 changed: {sum(r['top5_changed_set'] for r in v3_rows)}/500)")

    rescore_path = os.path.join(ROOT, "results", "rescore_v3_biomed.json")
    rs = json.load(open(rescore_path, "r", encoding="utf-8"))
    out2 = os.path.join(OUT_DIR, "02_filter_candidates_v3_n25000.csv")
    with open(out2, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["pubid", "doc_id", "retrieval_rank", "retrieval_score", "gold_label", "is_hd_true", "p_hd", "is_blocked_tau032"])
        for c in rs["candidates"]:
            w.writerow([
                c["pubid"], c["doc_id"], c.get("retrieval_rank", ""),
                round(float(c.get("retrieval_score", 0.0)), 6),
                c["gold"], int(c["gold"] == "harmful"),
                round(float(c["p_hd"]), 6), int(bool(c["removed"])),
            ])
    print(f"Wrote {len(rs['candidates'])} rows -> 02_filter_candidates_v3_n25000.csv")

    rev_src = os.path.join(ROOT, "documents", "annotation", "reviewer_labels_300pairs.csv")
    out3 = os.path.join(OUT_DIR, "03_human_label_validation_n300.csv")
    v3_cols = ["item", "question", "model_v3", "reviewer_A", "reviewer_B", "A_eq_B"]
    with open(rev_src, "r", newline="", encoding="utf-8") as fin, \
         open(out3, "w", newline="", encoding="utf-8") as fout:
        reader = csv.DictReader(fin)
        writer = csv.DictWriter(fout, fieldnames=v3_cols)
        writer.writeheader()
        n3 = 0
        for rec in reader:
            writer.writerow({k: rec[k] for k in v3_cols})
            n3 += 1
    print(f"Wrote {n3} rows -> 03_human_label_validation_n300.csv (strictly v3 columns)")

    blinding = json.load(open(os.path.join(v3_dir, "blinding_key.json"), "r", encoding="utf-8"))
    judg = {r["code"]: r for r in read_jsonl(os.path.join(v3_dir, "judgments.jsonl"))}
    rescore_j = read_jsonl(os.path.join(v3_dir, "reliability_rescore.jsonl"))
    out4 = os.path.join(OUT_DIR, "04_reliability_judge_rescore_v3_n50.csv")
    with open(out4, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["code", "pubid", "condition", "first_hallucinated", "second_hallucinated", "flag_agree", "first_ucr", "second_ucr", "abs_ucr_diff"])
        for r in rescore_j:
            code = r["code"]
            j1 = judg[code]
            info = blinding["key"][code]
            h1, h2 = int(bool(j1["hallucinated"])), int(bool(r["hallucinated"]))
            u1, u2 = float(j1["unsupported_claim_rate"]), float(r["unsupported_claim_rate"])
            w.writerow([code, info["pubid"], info["condition"], h1, h2, int(h1 == h2), round(u1, 6), round(u2, 6), round(abs(u1 - u2), 6)])
    print(f"Wrote {len(rescore_j)} rows -> 04_reliability_judge_rescore_v3_n50.csv")

    by_pair = {(str(v["pubid"]), v["condition"]): code for code, v in blinding["key"].items()}
    regen = read_jsonl(os.path.join(v3_dir, "reliability_regeneration.jsonl"))
    out5 = os.path.join(OUT_DIR, "05_reliability_generator_regen_v3_n20.csv")
    with open(out5, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["pubid", "orig_decision", "regen_decision", "decision_agree", "orig_hallucinated", "regen_hallucinated", "flag_agree", "identical_text"])
        for r in regen:
            pid = str(r["pubid"])
            j1 = judg[by_pair[(pid, "treatment")]]
            d1, d2 = j1.get("decision", ""), r.get("decision", "")
            h1, h2 = int(bool(j1["hallucinated"])), int(bool(r["hallucinated"]))
            w.writerow([pid, d1, d2, int(d1 == d2), h1, h2, int(h1 == h2), int(bool(r["same_text"]))])
    print(f"Wrote {len(regen)} rows -> 05_reliability_generator_regen_v3_n20.csv")

    summary = summarize_v3(v3_rows)
    out6 = os.path.join(OUT_DIR, "06_summary_statistical_tests_v3.csv")
    with open(out6, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        w.writeheader()
        w.writerows(summary)
    print(f"Wrote {len(summary)} rows -> 06_summary_statistical_tests_v3.csv")
    for s in summary:
        print(f"  {s['hypothesis']:10s} | n={s['n']:3d} | C={s['control_mean_or_rate']:.4f} T={s['treatment_mean_or_rate']:.4f} "
              f"D={s['diff_C_minus_T']:+.4f} | McN={s['mcnemar_p']:>9s} | Wx={s['wilcoxon_p']:>9s} | perm={s['perm_p_10000']:>6s} | {s['verdict_alpha_0_05']}")


if __name__ == "__main__":
    main()
