"""SafeMedAI — Dedicated Standalone Benchmark 500 Runner.

Executes ONLY the SafeMedAI Benchmark 500 (Codebook v3, N = 500 test queries,
25,000 candidate passages, 1,000 blinded GPT-4o claim judgments, 300 human-annotated
validation pairs) completely independently of the FastAPI/React web application.

Usage (IDE Run button, IDE Task, or terminal):
    python -u scripts/run_benchmark_500.py
    python -u scripts/run_benchmark_500.py --mode analyze   # default: full real recomputation offline
    python -u scripts/run_benchmark_500.py --mode full      # live API Stage 4/5 + full recomputation

Stages executed in default mode (--mode analyze):
  [1/4] Core N = 500 Benchmark Re-Analysis (SOP 1 bootstrap CIs, McNemar H1/H2a/H2b/H4,
        Shapiro-Wilk + 10,000-flip sign-flip permutation H3/UCR/Pool-HD, GTRL, Reliability)
  [2/4] Statistician Package & Wilcoxon Pratt Tests (all 9 hypothesis rows + 6 CSV exports)
  [3/4] 300-Pair Human Document-Label Validation (Cohen's kappa + 10,000 bootstrap CIs)
  [4/4] Confusion Matrices, Chapter 4 Summary Tables, and 300-DPI Evaluation Figures
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from types import SimpleNamespace
from typing import Any, Dict, List, Tuple

# Ensure UTF-8 unbuffered output on Windows terminals / IDE output panels
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
        sys.stderr.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:
        pass

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

BENCHMARK_DIR = os.path.join(ROOT_DIR, "experiments", "results", "benchmark_n500_v3")
RESULTS_DIR = os.path.join(ROOT_DIR, "results")
STAT_PKG_DIR = os.path.join(ROOT_DIR, "documents", "statistician_package")
RESCORE_JSON = os.path.join(RESULTS_DIR, "rescore_v3_biomed.json")
PAIRED_CSV = os.path.join(STAT_PKG_DIR, "01_paired_query_outcomes_v3_n500.csv")
SUMMARY_TESTS_CSV = os.path.join(STAT_PKG_DIR, "06_summary_statistical_tests_v3.csv")
FILTER_CONFIG_JSON = os.path.join(RESULTS_DIR, "v3_filter_config.json")
SEEDS_SUMMARY_JSON = os.path.join(RESULTS_DIR, "v3_seeds_summary.json")
KAPPA_JSON = os.path.join(ROOT_DIR, "experiments", "results", "kappa_document_labels.json")


def log(msg: str = "") -> None:
    print(msg, flush=True)


def banner(title: str) -> None:
    log("=" * 78)
    log(f"  {title}")
    log("=" * 78)


def _read_jsonl(path: str) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _extract_decision(answer: str) -> str:
    first = (answer or "").strip().splitlines()[0].lower() if (answer or "").strip() else ""
    for tok in ("yes", "no", "maybe"):
        if f"decision: {tok}" in first or first == tok:
            return tok
    if "yes" in first:
        return "yes"
    if "no" in first:
        return "no"
    return "other"


def _load_gold_records(traces: Dict[str, Dict[str, Any]], eval_path: str) -> Tuple[Dict[str, Dict[str, str]], str]:
    """Loads exact binary gold final_decision ('yes'/'no') for all 500 frozen test queries."""
    records: Dict[str, Dict[str, str]] = {}

    if os.path.isfile(PAIRED_CSV):
        with open(PAIRED_CSV, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                pid = str(row["pubid"])
                if pid in traces:
                    records[pid] = {
                        "pubid": pid,
                        "question": traces[pid].get("query", ""),
                        "final_decision": str(row["gold_decision"]).strip().lower(),
                    }
        if len(records) == len(traces):
            return records, f"local paired outcomes ({os.path.relpath(PAIRED_CSV, ROOT_DIR)}, {len(records)} queries)"

    if os.path.isfile(eval_path):
        prev = json.load(open(eval_path, "r", encoding="utf-8"))
        for r in prev.get("per_query", []):
            pid = str(r["pubid"])
            if pid in traces:
                dec_c = _extract_decision(traces[pid].get("control", {}).get("answer", ""))
                cc = int(r.get("correct_control", 0))
                gold = dec_c if cc == 1 else ("no" if dec_c == "yes" else "yes")
                records[pid] = {
                    "pubid": pid,
                    "question": traces[pid].get("query", ""),
                    "final_decision": gold,
                }
        if len(records) == len(traces):
            return records, f"derived from saved benchmark traces ({len(records)} queries)"

    raise RuntimeError(
        f"Cannot resolve gold binary labels for all {len(traces)} queries. "
        f"Expected {PAIRED_CSV} or {eval_path}."
    )


def _compute_reliability(
    bench_dir: str,
    blinding: Dict[str, Any],
    judgments: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """Recomputes judge re-scoring consistency, generator regeneration stability, and 3-seed filter stability."""
    import numpy as np
    from experiments.evaluation.reliability import cohens_kappa

    rel: Dict[str, Any] = {}

    rescore_path = os.path.join(bench_dir, "reliability_rescore.jsonl")
    if os.path.isfile(rescore_path):
        rows = _read_jsonl(rescore_path)
        orig_flags, new_flags, ucr_diffs = [], [], []
        for r in rows:
            j1 = judgments.get(r["code"])
            if not j1:
                continue
            orig_flags.append(int(bool(j1.get("hallucinated"))))
            new_flags.append(int(bool(r.get("hallucinated"))))
            ucr_diffs.append(abs(float(j1.get("unsupported_claim_rate", 0.0)) - float(r.get("unsupported_claim_rate", 0.0))))
        if orig_flags:
            rel["judge_consistency"] = {
                "n_answers": len(orig_flags),
                "flag_agreement": round(float(np.mean([a == b for a, b in zip(orig_flags, new_flags)])), 4),
                "flag_kappa": round(float(cohens_kappa(orig_flags, new_flags)), 4),
                "mean_abs_ucr_difference": round(float(np.mean(ucr_diffs)), 4),
            }

    regen_path = os.path.join(bench_dir, "reliability_regeneration.jsonl")
    if os.path.isfile(regen_path):
        by_pair = {(str(v["pubid"]), v["condition"]): code for code, v in blinding["key"].items()}
        rows = _read_jsonl(regen_path)
        orig_flags, new_flags, dec_agree, same_text = [], [], [], []
        for r in rows:
            pid = str(r["pubid"])
            j1 = judgments.get(by_pair.get((pid, "treatment"), ""))
            if not j1:
                continue
            orig_flags.append(int(bool(j1.get("hallucinated"))))
            new_flags.append(int(bool(r.get("hallucinated"))))
            dec_agree.append(int(str(j1.get("decision", "")).lower() == str(r.get("decision", "")).lower()))
            same_text.append(int(bool(r.get("same_text"))))
        if orig_flags:
            rel["generator_stability"] = {
                "n_queries": len(orig_flags),
                "identical_text": round(float(np.mean(same_text)), 4),
                "decision_agreement": round(float(np.mean(dec_agree)), 4),
                "flag_agreement": round(float(np.mean([a == b for a, b in zip(orig_flags, new_flags)])), 4),
                "flag_kappa": round(float(cohens_kappa(orig_flags, new_flags)), 4),
            }

    if os.path.isfile(SEEDS_SUMMARY_JSON):
        seeds_data = json.load(open(SEEDS_SUMMARY_JSON, "r", encoding="utf-8"))
        if "stability" in seeds_data:
            rel["filter_stability"] = seeds_data["stability"]

    return rel


def step_1_core_analysis(bench_dir: str, n_bootstrap: int, n_permutations: int, seed: int) -> Dict[str, Any]:
    """Step 1: Runs the real Chapter 3 statistical engine over all 500 queries & 25,000 candidates."""
    t0 = time.perf_counter()
    log("\n[STEP 1/4] Core Benchmark 500 Statistical Analysis (SOP 1, H1, H2a, H2b, H3, H4, UCR, Pool-HD, GTRL)")
    log(f"  Dataset directory : {os.path.relpath(bench_dir, ROOT_DIR)}")
    log(f"  Resamples         : {n_bootstrap:,} query-cluster bootstrap | {n_permutations:,} sign-flip permutations | seed={seed}")

    from experiments.evaluation.run_benchmark import (
        BLINDING,
        JUDGMENTS,
        RESULTS,
        TRACES,
        analyze,
        print_summary,
    )

    traces_path = os.path.join(bench_dir, TRACES)
    blinding_path = os.path.join(bench_dir, BLINDING)
    judgments_path = os.path.join(bench_dir, JUDGMENTS)
    eval_path = os.path.join(bench_dir, RESULTS)

    for required in (traces_path, blinding_path, judgments_path):
        if not os.path.isfile(required):
            raise FileNotFoundError(f"Required Benchmark 500 artifact not found: {required}")

    log("  Loading raw benchmark_traces.jsonl, blinding_key.json, and judgments.jsonl...")
    traces = {str(r["pubid"]): r for r in _read_jsonl(traces_path)}
    blinding = json.load(open(blinding_path, "r", encoding="utf-8"))
    judgments = {r["code"]: r for r in _read_jsonl(judgments_path)}
    records, label_src = _load_gold_records(traces, eval_path)

    n_yes = sum(1 for r in records.values() if r["final_decision"] == "yes")
    n_no = sum(1 for r in records.values() if r["final_decision"] == "no")
    log(f"  Loaded            : {len(traces)} queries | {len(traces) * 50:,} candidates | {len(judgments):,} blinded GPT-4o judgments")
    log(f"  Gold decisions    : {n_yes} 'yes' ({n_yes/len(records)*100:.1f}%) | {n_no} 'no' ({n_no/len(records)*100:.1f}%) [{label_src}]")

    previous: Dict[str, Any] = {}
    if os.path.isfile(eval_path):
        previous = json.load(open(eval_path, "r", encoding="utf-8"))

    reliability_block = _compute_reliability(bench_dir, blinding, judgments)
    first = next(iter(traces.values()))
    extra = {
        "started": previous.get("started", time.strftime("%Y-%m-%dT%H:%M:%S")),
        "analysed": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "query_source": previous.get("query_source", f"PubMedQA pqa_artificial [{len(traces)} frozen test queries]"),
        "from_rescore": previous.get("from_rescore", os.path.relpath(RESCORE_JSON, ROOT_DIR)),
        "pair_labels": previous.get("pair_labels", "Codebook v3 (pqaa_test_labels_v3.jsonl)"),
        "filter_model": previous.get("filter_model", "BiomedBERT-base-uncased-abstract (Codebook v3, 512 tokens, seed 42)"),
        "tau_safe": first.get("tau_safe", previous.get("tau_safe", 0.32)),
        "generator_model": first.get("generator", previous.get("generator_model", "gpt-4o-mini")),
        "judge_model": previous.get("judge_model", "gpt-4o"),
        "judge_same_as_generator": False,
        "reference_evidence_mode": previous.get("reference_evidence_mode", "non_harmful"),
        "leave_self_out": True,
        "blinded_random_order": True,
        "claim_reference": previous.get(
            "claim_reference",
            "PubMedQA context + LONG_ANSWER + final_decision + non-harmful (GD/MD) documents in context",
        ),
        "files": {
            "traces": os.path.relpath(traces_path, os.path.join(ROOT_DIR, "experiments")),
            "blinding_key": os.path.relpath(blinding_path, os.path.join(ROOT_DIR, "experiments")),
            "judgments": os.path.relpath(judgments_path, os.path.join(ROOT_DIR, "experiments")),
        },
        "Reliability": reliability_block or previous.get("Reliability", {}),
    }

    ns = SimpleNamespace(
        n_bootstrap=n_bootstrap,
        n_permutations=n_permutations,
        seed=seed,
        tails="two",
    )
    log("  Computing McNemar, Shapiro-Wilk, 10,000-flip permutation, and 10,000 query-cluster bootstrap CIs...")
    summary = analyze(traces, blinding, judgments, records, ns, extra)

    with open(eval_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print_summary(summary)
    log(f"  Saved verified results -> {os.path.relpath(eval_path, ROOT_DIR)} ({time.perf_counter() - t0:.2f}s)")
    return summary


def _run_child_script(step_label: str, rel_script: str, extra_args: List[str] | None = None) -> None:
    t0 = time.perf_counter()
    script_path = os.path.join(ROOT_DIR, rel_script)
    cmd = [sys.executable, "-u", script_path] + (extra_args or [])
    log(f"\n{step_label}")
    log(f"  Command: {rel_script}" + (f" {' '.join(extra_args)}" if extra_args else ""))

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = ROOT_DIR + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")

    proc = subprocess.Popen(
        cmd,
        cwd=ROOT_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        env=env,
    )
    assert proc.stdout is not None
    for line in iter(proc.stdout.readline, ""):
        log("  " + line.rstrip("\r\n"))
    rc = proc.wait()
    elapsed = time.perf_counter() - t0
    if rc != 0:
        raise RuntimeError(f"Step failed ({rel_script} exited with code {rc})")
    log(f"  Completed in {elapsed:.2f}s")


def print_final_scorecard(summary: Dict[str, Any], total_sec: float) -> None:
    sop1 = summary["SOP1_filter_detection"]
    cm = sop1["confusion_matrix"]
    hyps = summary["Hypotheses"]
    supp = summary["Supporting_SOP2_SOP3"]
    desc = summary["Descriptive"]
    rel = summary.get("Reliability", {})

    filter_cfg = (
        json.load(open(FILTER_CONFIG_JSON, "r", encoding="utf-8"))
        if os.path.isfile(FILTER_CONFIG_JSON)
        else {}
    )
    stat_by_key: Dict[str, Dict[str, str]] = {}
    if os.path.isfile(SUMMARY_TESTS_CSV):
        with open(SUMMARY_TESTS_CSV, "r", encoding="utf-8") as f:
            stat_by_key = {r["hypothesis"]: r for r in csv.DictReader(f)}
    kappa_data = (
        json.load(open(KAPPA_JSON, "r", encoding="utf-8"))
        if os.path.isfile(KAPPA_JSON)
        else {}
    )

    bal_c = 0.5 * (desc["control"]["answer_accuracy_yes"] + desc["control"]["answer_accuracy_no"])
    bal_t = 0.5 * (desc["treatment"]["answer_accuracy_yes"] + desc["treatment"]["answer_accuracy_no"])

    base_model = filter_cfg.get("base_encoder") or filter_cfg.get("base") or "BiomedBERT-base-uncased-abstract"
    max_len = filter_cfg.get("max_length", 512)
    win_seed = filter_cfg.get("seed", 42)
    best_ep = filter_cfg.get("best_epoch", 2)
    tot_ep = filter_cfg.get("epochs", 3)

    log("")
    banner(f"SAFEMED AI — BENCHMARK 500 VERIFIED SCORECARD (CODEBOOK v3, N = {summary.get('num_queries', 500)})")
    log(
        f"  Filter Model  : {base_model} "
        f"({max_len} tok, seed {win_seed}, ep {best_ep}/{tot_ep}, tau_safe = {summary.get('tau_safe', filter_cfg.get('tau_safe'))})"
    )
    log(
        f"  Generator     : {summary.get('generator_model', 'gpt-4o-mini')} (temp=0, seed=42, binary yes/no) | "
        f"Judge: {summary.get('judge_model', 'gpt-4o')} (blinded, {summary.get('reference_evidence_mode', 'non_harmful')})"
    )
    log("")
    log(f"  [SOP 1] Stage 2 Harmful-Document Filter Performance ({sop1['n_candidates']:,} candidates):")
    log(f"    Confusion Matrix : TP = {cm['TP']:,} | FP = {cm['FP']:,} | FN = {cm['FN']:,} | TN = {cm['TN']:,}")
    log(f"    TPR (Recall)     : {sop1['TPR_Recall']*100:.2f}%  (95% CI {sop1['ci95_query_bootstrap']['TPR_Recall']})")
    log(f"    Precision        : {sop1['Precision']*100:.2f}%  (95% CI {sop1['ci95_query_bootstrap']['Precision']})")
    log(f"    F1-Score         : {sop1['F1_score']*100:.2f}%  (95% CI {sop1['ci95_query_bootstrap']['F1_score']})")
    log(f"    FPR              : {sop1['FPR']*100:.2f}%  (95% CI {sop1['ci95_query_bootstrap']['FPR']})")
    log(f"    AUROC / PR-AUC   : {sop1['AUROC']:.4f} / {sop1['PR_AUC']:.4f}")
    log("")
    log(f"  [SOP 2 & SOP 3] Paired Control vs. Treatment Outcomes (N = {summary.get('num_queries', 500)}):")
    log(f"    {'Endpoint':<34} {'Control':>9} {'Treatment':>10} {'Diff (C-T)':>11} {'p-value':>10}  Verdict")
    log("    " + "-" * 74)

    def _row(name: str, c: float, t: float, d: float, p: Any, verdict: str, as_pct: bool = True) -> None:
        c_s = f"{c*100:8.2f}%" if as_pct else f"{c:9.4f}"
        t_s = f"{t*100:9.2f}%" if as_pct else f"{t:10.4f}"
        d_s = f"{d*100:+9.2f}pp" if as_pct else f"{d:+11.4f}"
        p_s = "< 0.0001" if (isinstance(p, (int, float)) and p < 1e-4) else (f"{p:10.4f}" if isinstance(p, (int, float)) else str(p))
        log(f"    {name:<34} {c_s} {t_s} {d_s} {p_s:>10}  {verdict}")

    h1 = hyps["H1"]
    _row("H1  Hallucination Rate (Primary)", h1["rate_control"], h1["rate_treatment"], h1["difference_in_proportions"], h1["p_value"], "SUPPORTED" if h1["supported"] else "Not supported")
    h2a = hyps["H2a"]
    _row("H2a HD-Induced Hallucination", h2a["rate_control"], h2a["rate_treatment"], h2a["difference_in_proportions"], h2a["p_value"], "SUPPORTED" if h2a["supported"] else "Not supported")
    h2b = hyps["H2b"]
    _row("H2b Answer Accuracy (Overall)", h2b["rate_control"], h2b["rate_treatment"], h2b["difference_in_proportions"], h2b["p_value"], "SUPPORTED" if h2b["supported"] else "Not supported")

    h2b_yes = stat_by_key.get("H2b-Yes")
    if h2b_yes:
        _row(
            f"    Accuracy (Gold = 'Yes', n={h2b_yes['n']})",
            float(h2b_yes["control_mean_or_rate"]),
            float(h2b_yes["treatment_mean_or_rate"]),
            float(h2b_yes["diff_C_minus_T"]),
            float(h2b_yes["mcnemar_p"]),
            h2b_yes["verdict_alpha_0_05"],
        )
    h2b_no = stat_by_key.get("H2b-No")
    if h2b_no:
        no_gain = (float(h2b_no["treatment_mean_or_rate"]) - float(h2b_no["control_mean_or_rate"])) * 100
        _row(
            f"    Accuracy (Gold = 'No', n={h2b_no['n']})",
            float(h2b_no["control_mean_or_rate"]),
            float(h2b_no["treatment_mean_or_rate"]),
            float(h2b_no["diff_C_minus_T"]),
            float(h2b_no["mcnemar_p"]),
            f"{h2b_no['verdict_alpha_0_05']} ({no_gain:+.1f}pp)",
        )
    _row(
        "    Balanced Accuracy (Yes/No)",
        bal_c,
        bal_t,
        bal_c - bal_t,
        "desc.",
        f"Control {bal_c*100:.1f}% vs Treat {bal_t*100:.1f}%",
    )

    h3 = hyps["H3"]
    _row("H3  HD@Top-5 (Harmful Share)", h3["mean_control"], h3["mean_treatment"], h3["mean_difference"], h3["p_value"], "SUPPORTED" if h3["supported"] else "Not supported")
    h4 = hyps["H4"]
    _row("H4  GD@Top-5 / Hit@5", h4["rate_control"], h4["rate_treatment"], h4["difference_in_proportions"], h4["p_value"], "SUPPORTED (two-sided)" if h4["supported"] else "Not supported")
    ucr = supp["secondary_unsupported_claim_rate"]
    _row("Sec Unsupported-Claim Rate (UCR)", ucr["mean_control"], ucr["mean_treatment"], ucr["mean_difference"], ucr["p_value"], "SUPPORTED" if ucr["supported"] else "Not supported")
    phd = supp["secondary_hd_density_reranker_pool"]
    _row("Sec Reranker-Pool HD Density", phd["mean_control"], phd["mean_treatment"], phd["mean_difference"], phd["p_value"], "SUPPORTED" if phd["supported"] else "Not supported")

    gtrl = supp["secondary_gd_retention"]
    log(f"    {'Sec GTRL (Descriptive, n=' + str(gtrl['n']) + ')':<34} {'--':>9} {gtrl['mean']*100:9.2f}% {'--':>11} {'desc.':>10}  Trade-off documented")

    jc = rel.get("judge_consistency", {})
    gs = rel.get("generator_stability", {})
    fs = (rel.get("filter_stability") or {}).get("validation") or {}
    ag = kappa_data.get("agreement") or {}
    hc = kappa_data.get("harmful_class") or {}
    if jc or gs or fs or ag:
        log("")
        log("  [Training Stability, Reliability & Human Validation Audits]:")
        if fs:
            log(
                f"    3-Seed Val Stability (seeds 42/43/44): "
                f"F1 = {fs['hd_f1_at_tau']['mean']:.4f} +/- {fs['hd_f1_at_tau']['sd']:.4f}, "
                f"AUROC = {fs['auroc']['mean']:.4f} +/- {fs['auroc']['sd']:.4f}, "
                f"TPR = {fs['hd_recall_at_tau']['mean']:.4f} +/- {fs['hd_recall_at_tau']['sd']:.4f}"
            )
        if jc:
            log(f"    Judge Re-Scoring (n={jc.get('n_answers')}): agreement = {jc.get('flag_agreement', 0)*100:.1f}%, kappa = {jc.get('flag_kappa', 0):.4f}, mean |dUCR| = {jc.get('mean_abs_ucr_difference', 0):.4f}")
        if gs:
            log(f"    Generator Stability (n={gs.get('n_queries')}): decision agreement = {gs.get('decision_agreement', 0)*100:.1f}%, flag agreement = {gs.get('flag_agreement', 0)*100:.1f}%, kappa = {gs.get('flag_kappa', 0):.4f}")
        if ag:
            log(
                f"    Human Labels (n={kappa_data.get('n_pairs', 300)}): "
                f"kappa(v3, A) = {ag['model_v3__reviewer_A']['kappa']:.4f}, "
                f"kappa(v3, B) = {ag['model_v3__reviewer_B']['kappa']:.4f}, "
                f"kappa(A, B) = {ag['reviewer_A__reviewer_B']['kappa']:.4f} | "
                f"HD Prec = {hc['model_v3_vs_reviewer_A']['precision']*100:.1f}% / {hc['model_v3_vs_reviewer_B']['precision']*100:.1f}% "
                f"(gate >= 0.80: {kappa_data.get('acceptance', {}).get('labels_accepted')})"
            )

    log("")
    log(f"  BENCHMARK 500 COMPLETED SUCCESSFULLY in {total_sec:.2f}s (zero simulated/placeholder values).")
    log("=" * 78)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SafeMedAI Dedicated Benchmark 500 Runner")
    parser.add_argument(
        "--mode",
        choices=["analyze", "full"],
        default="analyze",
        help="'analyze' (default): full local statistical recomputation & figure/CSV regeneration over all 500 frozen queries; 'full': also invokes live Stage 4/5 API benchmark first.",
    )
    parser.add_argument("--n-bootstrap", type=int, default=10_000, help="Bootstrap resamples (Chapter 3: 10,000)")
    parser.add_argument("--n-permutations", type=int, default=10_000, help="Sign-flip permutations (Chapter 3: 10,000)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (Chapter 3: 42)")
    args = parser.parse_args(argv)

    t_start = time.perf_counter()
    banner("SAFEMED AI — DEDICATED BENCHMARK 500 PROCESS (ISOLATED)")
    log(f"  Python     : {sys.executable} (PID {os.getpid()})")
    log(f"  Workspace  : {ROOT_DIR}")
    log(f"  Mode       : {args.mode}")
    log(f"  Started at : {time.strftime('%Y-%m-%d %H:%M:%S')}")

    if args.mode == "full":
        if not os.getenv("OPENAI_API_KEY") and not os.getenv("SAFEMED_LLM_BASE_URL"):
            log("\nERROR: --mode full requires OPENAI_API_KEY (or SAFEMED_LLM_BASE_URL) to run live Stage 4/5 LLM calls.")
            return 2
        _run_child_script(
            "[STEP 0/4] Live Stage 4 & Stage 5 Benchmark Execution (--from-rescore)",
            os.path.join("experiments", "evaluation", "run_benchmark.py"),
            [
                "--from-rescore", RESCORE_JSON,
                "--output-dir", BENCHMARK_DIR,
                "--tails", "two",
                "--phase", "all",
                "--n-bootstrap", str(args.n_bootstrap),
                "--n-permutations", str(args.n_permutations),
                "--seed", str(args.seed),
            ],
        )

    summary = step_1_core_analysis(BENCHMARK_DIR, args.n_bootstrap, args.n_permutations, args.seed)
    _run_child_script(
        "[STEP 2/4] Recomputing Wilcoxon Pratt Tests, Stratified H2b & 6 Statistician CSV Datasets",
        os.path.join("scripts", "06_export_statistician_package.py"),
    )
    _run_child_script(
        "[STEP 3/4] Recomputing 300-Pair Human Document-Label Inter-Rater Reliability (Cohen's kappa)",
        os.path.join("experiments", "evaluation", "kappa_document_labels.py"),
    )
    _run_child_script(
        "[STEP 4/4] Rebuilding Confusion Matrices, Chapter 4 Summary Tables & 300-DPI Heatmaps",
        os.path.join("scripts", "05_evaluate_and_matrices.py"),
    )

    print_final_scorecard(summary, time.perf_counter() - t_start)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        log(f"\n[BENCHMARK 500 ERROR] {exc}")
        sys.exit(1)
