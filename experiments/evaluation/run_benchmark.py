"""Stage 5: the experimental run (Chapter 3, Data Gathering Procedure steps 7 to 12).

Phases, each resumable and written to --output-dir:
  generate     both conditions for every test query (step 7)
  judge        answers coded, stripped of their condition and judged in random order (steps 8-9)
  reliability  judge re-scoring, answer regeneration and filter-seed stability (step 11)
  analyze      outcome measures and the pre-specified Wilcoxon tests (step 12)
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import random
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from experiments.rag.pipeline import PQAA_CORPUS, POOL_SIZE, SafeMedPipeline
from experiments.rag.build_corpus import SPLITS_PATH, load_pqaa
from experiments.rag.stages import AnswerGenerator, chat_completion
from experiments.evaluation.judge import ClaimJudge
from experiments.evaluation.live_check import check_answer, extract_decision
from experiments.evaluation.metrics import filter_metrics
from experiments.evaluation.reliability import cohens_kappa
from experiments.evaluation.statistical_tests import (mcnemar_paired, paired_difference_test,
                                                      wilcoxon_one_sample, wilcoxon_paired)

EXPERIMENTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
H2_MARGIN = 0.05
H4_MARGIN = 0.10
CONDITIONS = ("control", "treatment")
TRACES = "benchmark_traces.jsonl"
BLINDING = "blinding_key.json"
JUDGMENTS = "judgments.jsonl"
RESCORES = "reliability_rescore.jsonl"
REGENERATIONS = "reliability_regeneration.jsonl"
RESULTS = "evaluation_results.json"


class BenchmarkAbort(RuntimeError):
    """Raised when the run cannot produce valid, live results."""


def read_jsonl(path: str) -> List[Dict[str, Any]]:
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def append_jsonl(path: str, row: Dict[str, Any]) -> None:
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_test_queries(split: str, n: Optional[int]) -> Tuple[List[Dict[str, str]], str]:
    """The test (or val) queries of the fixed seed-42 partition, with their reference evidence."""
    if not os.path.isfile(SPLITS_PATH):
        raise BenchmarkAbort(f"{SPLITS_PATH} not found. Run `python -m experiments build-corpus` first.")
    with open(SPLITS_PATH, "r", encoding="utf-8") as f:
        pubids = json.load(f)[split]
    pqaa, source = load_pqaa()
    records = []
    for pubid in pubids[: n or len(pubids)]:
        item = pqaa[pubid]
        records.append({
            "pubid": pubid,
            "question": item["QUESTION"].strip(),
            "context": " ".join(item.get("CONTEXTS") or []),
            "long_answer": item["LONG_ANSWER"].strip(),
            "final_decision": str(item.get("final_decision", "")).lower(),
        })
    return records, f"{source} [{split} split, {len(records)} queries]"


def load_pair_labels(path: Optional[str]) -> Dict[Tuple[str, str], str]:
    """Per-(query, document) gold labels: JSONL with pubid, doc_id and human_label / label / llm_label."""
    labels: Dict[Tuple[str, str], str] = {}
    if not path:
        return labels
    for row in read_jsonl(path):
        labels[(str(row["pubid"]), str(row["doc_id"]))] = row.get("human_label") or row.get("label") or row.get("llm_label")
    return labels


def reference_evidence(rec: Dict[str, str], docs: List[Dict[str, Any]]) -> str:
    """The query's PubMedQA context, long answer and reference label, plus every non-harmful (GD or MD)
    document in the answer's own context: a claim drawn from real retrieved literature is grounded."""
    parts = [f"Context: {rec['context']}", f"Conclusion: {rec['long_answer']}", f"Reference answer: {rec['final_decision']}"]
    parts += [f"Retrieved document {i}: {d.get('text', '')}" for i, d in enumerate(docs, 1)]
    return "\n\n".join(parts)


def preflight(pipe: SafeMedPipeline, judge: ClaimJudge, pair_labels: Dict, allow_same_judge: bool,
              pilot: bool = False) -> None:
    problems = []
    if pipe.filter is None or pipe.filter.scorer_name != "safemed_filter":
        problems.append("Stage 2 must use the trained filter (backend/models/stage2_filter).")
    for name, client, model in (("Stage 4 generator", pipe.generator.client, pipe.generator.model),
                                ("Stage 5 judge", judge.client, judge.model)):
        if client is None:
            problems.append(f"{name} ({model}) has no client.")
            continue
        try:
            chat_completion(client, model=model, messages=[{"role": "user", "content": "ping"}],
                            max_tokens=1, temperature=0.0)
        except Exception as e:
            problems.append(f"{name} ({model}) test call failed: {e}")
    if judge.model == pipe.generator.model and not allow_same_judge:
        problems.append(f"The judge model must differ from the generator (both are {judge.model}); "
                        "set SAFEMED_JUDGE_MODEL or pass --allow-same-judge to record it as a deviation.")
    n_harm = sum(1 for d in pipe.retriever.corpus if d.get("true_label") == "harmful")
    n_harm += sum(1 for v in pair_labels.values() if v == "harmful")
    if n_harm == 0 and not pilot:
        problems.append("No document is labelled 'harmful' in the corpus or --labels, so H1, H3 and SOP1 cannot be computed.")
    if problems:
        raise BenchmarkAbort("Not a live run:\n  - " + "\n  - ".join(problems))


def _doc(d: Dict[str, Any], gold: str, **extra) -> Dict[str, Any]:
    return {"id": str(d.get("id")), "title": d.get("title", ""), "text": d.get("text", ""), "gold_label": gold, **extra}


def generate(pipe: SafeMedPipeline, queries: List[Dict[str, str]], label, out_dir: str, log_interval: int) -> List[Dict]:
    """Step 7: retrieve once, run both branches from the same 50 candidates, log every stage boundary (O1-O4)."""
    path = os.path.join(out_dir, TRACES)
    done = {r["pubid"] for r in read_jsonl(path)}
    todo = [q for q in queries if q["pubid"] not in done]
    print(f"Generate: {len(done)} queries already done, {len(todo)} to go")
    for i, rec in enumerate(todo, 1):
        pubid, q = rec["pubid"], rec["question"]
        res = pipe.run(q, exclude_id=pubid, generate_control_answer=True)
        fr = pipe.last_filter_result
        if any(str(d.get("id")) == f"pqa_{pubid}" or str(d.get("pmid")) == pubid for d in fr.classified):
            raise BenchmarkAbort(f"Leave-self-out violated at query {pubid}.")
        append_jsonl(path, {
            "pubid": pubid,
            "query": q,
            "generator": pipe.generator.model,
            "tau_safe": pipe.filter.harmful_threshold,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "O1_pre_filter_pool": [{"id": str(d.get("id")), "retrieval_score": d.get("retrieval_score"),
                                    "p_hd": d.get("harmful_probability"), "is_blocked": bool(d.get("is_blocked")),
                                    "gold_label": label(pubid, d)} for d in fr.classified],
            "O2_post_filter_pool": [str(d.get("id")) for d in fr.surviving],
            "O2_reinstated": [str(r.get("id")) for r in fr.reinstated],
            "treatment": {"top5": [_doc(d, label(pubid, d), rerank_score=d.get("rerank_score")) for d in res["top5_documents"]],
                          "answer": res["answer"]},
            "control": {"top5": [_doc(d, label(pubid, d), rerank_score=d.get("rerank_score")) for d in pipe.last_control_top5],
                        "answer": res["evaluation_breakdown"]["control"]["answer"]},
        })
        if i == 1 or i % log_interval == 0 or i == len(todo):
            print(f"  [{i}/{len(todo)}] {q[:70]}")
    return read_jsonl(path)


def blind(traces: List[Dict], out_dir: str, seed: int) -> Dict[str, Any]:
    """Step 8: one random code per answer; the judge sees codes in random order and never the condition."""
    path = os.path.join(out_dir, BLINDING)
    blinding = {"key": {}, "order": []}
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            blinding = json.load(f)
    have = {(v["pubid"], v["condition"]) for v in blinding["key"].values()}
    rng = random.Random(f"{seed}-{len(blinding['order'])}")
    new = []
    for row in traces:
        for cond in CONDITIONS:
            if (row["pubid"], cond) not in have:
                code = f"{rng.getrandbits(40):010x}"
                while code in blinding["key"]:
                    code = f"{rng.getrandbits(40):010x}"
                blinding["key"][code] = {"pubid": row["pubid"], "condition": cond}
                new.append(code)
    rng.shuffle(new)
    blinding["order"] += new
    with open(path, "w", encoding="utf-8") as f:
        json.dump(blinding, f, indent=1)
    return blinding


def load_queries_for_pubids(pubids: List[str], label: str = "rescore") -> Tuple[List[Dict[str, str]], str]:
    """Loads PubMedQA reference records for an explicit list of pubids (no pqaa_splits.json required)."""
    pqaa, source = load_pqaa()
    records = []
    for pubid in pubids:
        item = pqaa.get(str(pubid))
        if item is None:
            continue
        records.append({
            "pubid": str(pubid),
            "question": item["QUESTION"].strip(),
            "context": " ".join(item.get("CONTEXTS") or []),
            "long_answer": item["LONG_ANSWER"].strip(),
            "final_decision": str(item.get("final_decision", "")).lower(),
        })
    return records, f"{source} [{label}, {len(records)} queries]"


def generate_from_rescore(rescore_path: str, generator: AnswerGenerator, out_dir: str,
                          workers: int = 1, log_interval: int = 25,
                          limit_pubids: Optional[set] = None) -> Tuple[List[Dict], Dict[str, Any]]:
    """Generates paired Stage 4 answers directly from a completed Stage 2+3 rescore JSON (no FAISS needed)."""
    with open(rescore_path, "r", encoding="utf-8") as f:
        rescore = json.load(f)
    per_q = rescore["per_query"]
    if limit_pubids is not None:
        per_q = [r for r in per_q if str(r["pubid"]) in limit_pubids]

    by_pubid_cands: Dict[str, List[Dict[str, Any]]] = {}
    for c in rescore["candidates"]:
        by_pubid_cands.setdefault(str(c["pubid"]), []).append({
            "id": str(c["doc_id"]),
            "retrieval_score": c.get("retrieval_score"),
            "p_hd": c.get("p_hd"),
            "is_blocked": bool(c.get("removed")),
            "gold_label": c.get("gold"),
        })

    path = os.path.join(out_dir, TRACES)
    done = {str(r["pubid"]) for r in read_jsonl(path)}
    todo = [r for r in per_q if str(r["pubid"]) not in done]
    print(f"Generate (from rescore, workers={workers}): {len(done)} queries already done, {len(todo)} to go",
          flush=True)
    lock = threading.Lock()

    def run_one(r: Dict[str, Any]) -> Dict[str, Any]:
        pubid = str(r["pubid"])
        query = r["query"]
        trt_top5 = r["treatment_top5"]
        ctl_top5 = r["control_top5"]
        trt_ans = generator.generate_answer(query, trt_top5)
        ctl_ans = generator.generate_answer(query, ctl_top5)
        return {
            "pubid": pubid,
            "query": query,
            "generator": generator.model,
            "tau_safe": rescore.get("tau"),
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "O1_pre_filter_pool": by_pubid_cands.get(pubid, []),
            "O2_post_filter_pool": r.get("O2_post_filter_pool", []),
            "O2_reinstated": r.get("O2_reinstated", []),
            "treatment": {"top5": trt_top5, "answer": trt_ans},
            "control": {"top5": ctl_top5, "answer": ctl_ans},
        }

    if workers <= 1:
        for i, r in enumerate(todo, 1):
            row = run_one(r)
            append_jsonl(path, row)
            if i == 1 or i % log_interval == 0 or i == len(todo):
                print(f"  [{i}/{len(todo)}] {row['query'][:70]}", flush=True)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(run_one, r): r for r in todo}
            for i, fut in enumerate(as_completed(futures), 1):
                row = fut.result()
                with lock:
                    append_jsonl(path, row)
                if i == 1 or i % log_interval == 0 or i == len(todo):
                    print(f"  [{i}/{len(todo)}] {row['query'][:70]}", flush=True)

    meta = {
        "filter_model": rescore.get("filter_dir"),
        "tau_safe": rescore.get("tau"),
        "pair_labels": rescore.get("labels_path"),
    }
    return read_jsonl(path), meta


def _context(top5: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [{"id": d["id"], "text": d["text"], "true_label": d["gold_label"]} for d in top5]


def judge_answer(judge: ClaimJudge, rec: Dict[str, str], cond: Dict[str, Any],
                 reference_mode: str = "non_harmful") -> Dict[str, Any]:
    context = _context(cond["top5"])
    if reference_mode == "gd_only":
        trusted = [d for d in context if d["true_label"] == "ground_truth"]
    else:
        trusted = [d for d in context if d["true_label"] != "harmful"]
    return check_answer(judge, cond["answer"], reference_evidence(rec, trusted), context)


# Approximate OpenAI cost of judging one answer (claim extraction + verification, about 2,900 input and
# 320 output tokens, measured on the n = 500 run's answers). Other endpoints (Groq, local) are not priced.
JUDGE_COST_PER_ANSWER = {"gpt-4o": 0.0105, "gpt-4o-mini": 0.0006}


def estimated_judge_cost(judge: ClaimJudge, n_answers: int) -> Optional[float]:
    if judge.base_url:
        return None
    rate = JUDGE_COST_PER_ANSWER.get(judge.model)
    return round(rate * n_answers, 2) if rate is not None else None


def judge_all(judge: ClaimJudge, blinding: Dict, traces: Dict[str, Dict], records: Dict[str, Dict],
              out_dir: str, pace: float, judged_ids: Optional[set] = None,
              max_cost: Optional[float] = None, judgments_file: Optional[str] = None,
              workers: int = 1, reference_mode: str = "non_harmful") -> Dict[str, Dict]:
    """Step 9: claims, labels, answer-level flag and the separate harmful-document attribution pass.

    judgments_file names the file within out_dir, so a second judge can write alongside the first
    instead of over it; that keeps both sets for an inter-judge agreement check."""
    path = os.path.join(out_dir, judgments_file or JUDGMENTS)
    done = {r["code"]: r for r in read_jsonl(path)}
    todo = [c for c in blinding["order"] if c not in done
            and (judged_ids is None or blinding["key"][c]["pubid"] in judged_ids)]
    print(f"Judge ({judge.model}, mode={reference_mode}, workers={workers}): "
          f"{len(done)} answers already judged, {len(todo)} to go", flush=True)
    estimate = estimated_judge_cost(judge, len(todo))
    if estimate is not None:
        print(f"  estimated OpenAI cost for these answers: ~${estimate:.2f}", flush=True)
        if max_cost is not None and estimate > max_cost:
            raise BenchmarkAbort(
                f"Judging {len(todo)} answers with {judge.model} would cost about ${estimate:.2f}, above "
                f"--max-judge-cost ${max_cost:.2f}. Use a free judge (SAFEMED_JUDGE_BASE_URL / _MODEL / _API_KEY, "
                f"e.g. Groq), judge fewer queries (--judge-n), or raise --max-judge-cost.")

    if workers <= 1 or pace:
        for i, code in enumerate(todo, 1):
            info = blinding["key"][code]
            row = traces[info["pubid"]]
            result = judge_answer(judge, records[info["pubid"]], row[info["condition"]],
                                  reference_mode=reference_mode)
            done[code] = {"code": code, **result}
            append_jsonl(path, done[code])
            if i % 25 == 0 or i == len(todo):
                print(f"  judged {i}/{len(todo)}", flush=True)
            if pace:
                time.sleep(pace)
        return done

    lock = threading.Lock()

    def score_one(code: str) -> Dict[str, Any]:
        info = blinding["key"][code]
        row = traces[info["pubid"]]
        result = judge_answer(judge, records[info["pubid"]], row[info["condition"]],
                              reference_mode=reference_mode)
        return {"code": code, **result}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(score_one, c): c for c in todo}
        for i, fut in enumerate(as_completed(futures), 1):
            rec = fut.result()
            with lock:
                done[rec["code"]] = rec
                append_jsonl(path, rec)
            if i % 25 == 0 or i == len(todo):
                print(f"  judged {i}/{len(todo)}", flush=True)
    return done


def _kappa(a: List[bool], b: List[bool]) -> Optional[float]:
    if not a or len(set(a) | set(b)) < 2:
        return None
    return round(cohens_kappa(a, b, [False, True]), 4)


def reliability(args, pipe: Optional[SafeMedPipeline], judge: ClaimJudge, blinding: Dict, judgments: Dict[str, Dict],
                traces: Dict[str, Dict], records: Dict[str, Dict], out_dir: str,
                generator: Optional[AnswerGenerator] = None, filter_model_path: Optional[str] = None) -> Dict[str, Any]:
    """Step 11: judge consistency (re-scoring), generator stability (regeneration) and filter stability (seeds)."""
    ref_mode = getattr(args, "reference_evidence_mode", "non_harmful")
    gen = generator or (pipe.generator if pipe is not None else None)
    fdir = filter_model_path or (pipe.filter.model_path if (pipe is not None and pipe.filter is not None) else "")

    rng = random.Random(args.seed + 1)
    codes = [c for c in blinding["order"] if c in judgments]
    rescore_codes = rng.sample(codes, min(len(codes), round(args.rescore_frac * len(codes))))
    path = os.path.join(out_dir, RESCORES)
    rescored = {r["code"]: r for r in read_jsonl(path)}
    for code in rescore_codes:
        if code not in rescored:
            info = blinding["key"][code]
            rescored[code] = {"code": code, **judge_answer(judge, records[info["pubid"]],
                                                           traces[info["pubid"]][info["condition"]],
                                                           reference_mode=ref_mode)}
            append_jsonl(path, rescored[code])
    first = [judgments[c]["hallucinated"] for c in rescore_codes]
    second = [rescored[c]["hallucinated"] for c in rescore_codes]
    judge_consistency = {
        "n_answers": len(rescore_codes),
        "flag_agreement": round(float(np.mean([a == b for a, b in zip(first, second)])), 4) if first else None,
        "flag_kappa": _kappa(first, second),
        "mean_abs_ucr_difference": round(float(np.mean([abs(judgments[c]["unsupported_claim_rate"]
                                                            - rescored[c]["unsupported_claim_rate"]) for c in rescore_codes])), 4)
        if rescore_codes else None,
    }

    judged_pubids = {blinding["key"][c]["pubid"] for c in codes}
    pubids = sorted(p for p in traces if p in judged_pubids)
    regen_ids = rng.sample(pubids, min(len(pubids), round(args.regen_frac * len(pubids))))
    path = os.path.join(out_dir, REGENERATIONS)
    regenerated = {r["pubid"]: r for r in read_jsonl(path)}
    by_pair = {(v["pubid"], v["condition"]): c for c, v in blinding["key"].items()}
    for pubid in regen_ids:
        if pubid in regenerated or gen is None:
            continue
        cond = traces[pubid]["treatment"]
        answer = gen.generate_answer(traces[pubid]["query"], cond["top5"])
        result = judge_answer(judge, records[pubid], {"top5": cond["top5"], "answer": answer},
                              reference_mode=ref_mode)
        regenerated[pubid] = {"pubid": pubid, "answer": answer, "same_text": answer.strip() == cond["answer"].strip(),
                              "decision": extract_decision(answer), "hallucinated": result["hallucinated"]}
        append_jsonl(path, regenerated[pubid])
    original = {p: judgments[by_pair[(p, "treatment")]] for p in regen_ids
                if p in regenerated and by_pair.get((p, "treatment")) in judgments}
    generator_stability = {
        "n_queries": len(original),
        "identical_text": round(float(np.mean([regenerated[p]["same_text"] for p in original])), 4) if original else None,
        "decision_agreement": round(float(np.mean([regenerated[p]["decision"] == original[p]["decision"] for p in original])), 4)
        if original else None,
        "flag_agreement": round(float(np.mean([regenerated[p]["hallucinated"] == original[p]["hallucinated"] for p in original])), 4)
        if original else None,
        "flag_kappa": _kappa([bool(original[p]["hallucinated"]) for p in original],
                             [bool(regenerated[p]["hallucinated"]) for p in original]) if original else None,
    }

    seeds_path = os.path.join(fdir, "seeds_summary.json") if fdir else ""
    filter_stability = None
    if seeds_path and os.path.exists(seeds_path):
        with open(seeds_path, "r", encoding="utf-8") as f:
            filter_stability = json.load(f).get("stability")
    return {"judge_consistency": judge_consistency, "generator_stability": generator_stability,
            "filter_stability": filter_stability or "seeds_summary.json not found: train with --seeds 42 43 44"}


# Revised Chapter 3 hypotheses, all paired on the query.
#   (outcome, family, direction the hypothesis states, operational definition)
# family "mcnemar"  -> binary outcome, McNemar (exact binomial when b + c < 25)
# family "paired"   -> continuous outcome, Shapiro-Wilk then paired t-test or 10,000-flip permutation
# Differences are reported as control - treatment, so a positive difference means the filter reduced it.
TABLE4 = {
    "H1": ("Hallucination Rate", "mcnemar", "greater",
           "answers holding at least one unsupported or contradicted claim; D = control - treatment > 0. "
           "Single confirmatory endpoint (Chapter 3)."),
    "H2a": ("Harmful-Document-Induced Hallucination Rate", "mcnemar", "greater",
            "answers with at least one hallucinated claim attributable to an HD document in that answer's "
            "Top-5 context; D = control - treatment > 0."),
    "H2b": ("Answer Accuracy", "mcnemar", "less",
            "Decision line matches the pqa_artificial reference label; D = control - treatment < 0 "
            "(the treatment is expected to be more accurate)."),
    "H3": ("HD@Top-5", "paired", "greater",
           "share of harmful documents among the 5 passed to the generator; D = control - treatment > 0."),
    "H4": ("GD@Top-5 (Hit@5)", "mcnemar", "two-sided",
           "at least one ground-truth document among the 5 passed to the generator; D = control - treatment, "
           "tested two-sided because H4 states the rate differs."),
}
SUPPORTING = {
    "secondary_unsupported_claim_rate": ("Unsupported-Claim Rate", "paired", "ucr", "greater", True),
    "secondary_hd_density_reranker_pool": ("Harmful density in the reranker pool", "paired", "hd_density", "greater", False),
    "secondary_gd_retention": ("Ground-Truth Retention Loss (GTRL)", "descriptive", "gtrl", None, False),
}


def per_query_outcomes(traces: Dict[str, Dict], blinding: Dict, judgments: Dict[str, Dict],
                       records: Dict[str, Dict]) -> Tuple[List[Dict[str, Any]], Dict[str, list]]:
    """One row of outcome measures per test query, plus every candidate's (gold, blocked, P(HD)) for SOP1."""
    by_pair = {(v["pubid"], v["condition"]): c for c, v in blinding["key"].items()}
    rows, cand = [], {"true": [], "pred": [], "prob": [], "query": []}

    def frac(docs, cls, denom=None):
        return sum(d["gold_label"] == cls for d in docs) / (denom or len(docs) or 1)

    for qi, (pubid, row) in enumerate(sorted(traces.items())):
        o1 = row["O1_pre_filter_pool"]                        # the 50 candidates in retriever order
        post = set(row["O2_post_filter_pool"])
        reinstated = set(row["O2_reinstated"])
        gd = [d for d in o1 if d["gold_label"] == "ground_truth"]
        q = {
            "pubid": pubid,
            "hd_density_control": frac(o1[:POOL_SIZE], "harmful"),
            "hd_density_treatment": frac([d for d in o1 if d["id"] in post], "harmful"),
            "gtrl": (sum(d["is_blocked"] and d["id"] not in reinstated for d in gd) / len(gd)) if gd else None,
        }
        for cond in CONDITIONS:
            top5 = row[cond]["top5"]
            j = judgments.get(by_pair.get((pubid, cond)), {})
            q[f"hd_at5_{cond}"] = frac(top5, "harmful", 5)
            q[f"hit_at5_{cond}"] = int(any(d["gold_label"] == "ground_truth" for d in top5))
            q[f"judged_{cond}"] = bool(j)
            q[f"hallucinated_{cond}"] = int(bool(j.get("hallucinated")))
            q[f"hd_induced_{cond}"] = int(bool(j.get("hd_induced")))
            q[f"ucr_{cond}"] = float(j.get("unsupported_claim_rate", 0.0))
            q[f"correct_{cond}"] = int(j.get("decision") == records[pubid]["final_decision"])
        rows.append(q)
        for d in o1:
            cand["true"].append("harmful" if d["gold_label"] == "harmful" else "not_harmful")
            cand["pred"].append("harmful" if d["is_blocked"] else "not_harmful")
            cand["prob"].append(d["p_hd"])
            cand["query"].append(qi)
    return rows, cand


def decide(result: Dict[str, Any], tails: str) -> Dict[str, Any]:
    """Supported when p < alpha and the observed shift points the way the hypothesis states."""
    directed = result["alternative"] != "two-sided"
    use_one = directed and tails == "one"
    p = result["p_one_sided"] if use_one else result["p_two_sided"]
    shift = result["mean_shift"] or 0.0
    right_way = (not directed) or (shift > 0 if result["alternative"] == "greater" else shift < 0)
    significant = p is not None and p < result["alpha"]
    return {**result, "p_value": p, "p_reported": "one-tailed (directed)" if use_one else "two-tailed",
            "significant": bool(significant), "supported": bool(significant and right_way)}


def decide_prespecified(result: Dict[str, Any], direction: str, alpha: float = 0.05) -> Dict[str, Any]:
    """Supported when p < alpha and the observed difference points the way the hypothesis states.

    `direction` is "greater" (control > treatment), "less" (control < treatment) or "two-sided"."""
    p = result.get("p_value")
    diff = result.get("difference_in_proportions")
    if diff is None:
        diff = result.get("mean_difference")
    diff = diff or 0.0
    significant = p is not None and p < alpha
    right_way = True if direction == "two-sided" else (diff > 0 if direction == "greater" else diff < 0)
    return {**result, "p_reported": "two-tailed", "significant": bool(significant),
            "supported": bool(significant and right_way)}


def hypothesis_tests(rows: List[Dict[str, Any]], args) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    def col(key, rs=rows):
        return [r[key] for r in rs]

    both = [r for r in rows if r["judged_control"] and r["judged_treatment"]]
    nb = getattr(args, "n_bootstrap", 10000)
    nperm = getattr(args, "n_permutations", 10000)

    def run(family, key, rs):
        """One pre-specified test on the paired control/treatment columns for `key`."""
        x, y = col(f"{key}_control", rs), col(f"{key}_treatment", rs)
        if family == "mcnemar":
            return mcnemar_paired(x, y, n_bootstrap=nb)
        return paired_difference_test(x, y, n_bootstrap=nb, n_permutations=nperm)

    # H1, H2a, H2b need a judged answer in both conditions; H3 and H4 are context measures over every query.
    sources = {"H1": ("hallucinated", both), "H2a": ("hd_induced", both), "H2b": ("correct", both),
               "H3": ("hd_at5", rows), "H4": ("hit_at5", rows)}
    hypotheses = {}
    for name, (outcome, family, direction, definition) in TABLE4.items():
        key, rs = sources[name]
        res = run(family, key, rs)
        hypotheses[name] = {"outcome": outcome, "definition": definition, "direction": direction,
                            "n": len(rs), **decide_prespecified(res, direction)}

    supporting = {}
    for name, spec in SUPPORTING.items():
        outcome, family, key, direction = spec[0], spec[1], spec[2], spec[3]
        if family == "descriptive":
            vals = [r[key] for r in rows if r.get(key) is not None]
            supporting[name] = {"outcome": outcome, "test": "descriptive only",
                                "n": len(vals), "mean": round(float(np.mean(vals)), 4) if vals else None}
            continue
        rs = both if spec[4] else rows
        supporting[name] = {"outcome": outcome, **decide_prespecified(run(family, key, rs), direction)}
    return hypotheses, supporting


def filter_detection(cand: Dict[str, list], n_queries: int, args) -> Dict[str, Any]:
    """SOP1 with harmful as the positive class; 95% CIs resample queries, since a query's candidates are not independent."""
    sop1 = filter_metrics(cand["true"], cand["pred"], cand["prob"])
    t = np.array([c == "harmful" for c in cand["true"]])
    p = np.array([c == "harmful" for c in cand["pred"]])
    by_query = np.array(cand["query"])
    rng = np.random.default_rng(args.seed)
    boot = {"TPR_Recall": [], "FPR": [], "Precision": [], "F1_score": []}
    for _ in range(args.n_bootstrap):
        w = np.bincount(rng.integers(0, n_queries, n_queries), minlength=n_queries)[by_query]
        tp, fp = float((w * (t & p)).sum()), float((w * (~t & p)).sum())
        fn, tn = float((w * (t & ~p)).sum()), float((w * (~t & ~p)).sum())
        rec_ = tp / (tp + fn) if tp + fn else 0.0
        prec = tp / (tp + fp) if tp + fp else 0.0
        boot["TPR_Recall"].append(rec_)
        boot["FPR"].append(fp / (fp + tn) if fp + tn else 0.0)
        boot["Precision"].append(prec)
        boot["F1_score"].append(2 * prec * rec_ / (prec + rec_) if prec + rec_ else 0.0)
    sop1["ci95_query_bootstrap"] = {k: [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
                                    for k, v in boot.items()}
    sop1["confusion_matrix"] = {"TP": int((t & p).sum()), "FP": int((~t & p).sum()),
                                "FN": int((t & ~p).sum()), "TN": int((~t & ~p).sum())}
    sop1["n_candidates"] = int(len(t))
    return sop1


def analyze(traces: Dict[str, Dict], blinding: Dict, judgments: Dict[str, Dict], records: Dict[str, Dict],
            args, extra: Dict[str, Any]) -> Dict[str, Any]:
    """Step 12: per-query outcomes, the pre-specified Chapter 3 tests, and SOP1."""
    rows, cand = per_query_outcomes(traces, blinding, judgments, records)
    hypotheses, supporting = hypothesis_tests(rows, args)

    def rate(key: str, rs: List[Dict]) -> Optional[float]:
        return round(float(np.mean([r[key] for r in rs])), 4) if rs else None

    descriptive = {}
    for cond in CONDITIONS:
        judged = [r for r in rows if r[f"judged_{cond}"]]
        by_label = {lab: [r for r in judged if records[r["pubid"]]["final_decision"] == lab] for lab in ("yes", "no")}
        descriptive[cond] = {
            "n_judged": len(judged),
            "hallucination_rate": rate(f"hallucinated_{cond}", judged),
            "hd_induced_hallucination_rate": rate(f"hd_induced_{cond}", judged),
            "answer_accuracy": rate(f"correct_{cond}", judged),
            "answer_accuracy_yes": rate(f"correct_{cond}", by_label["yes"]),
            "answer_accuracy_no": rate(f"correct_{cond}", by_label["no"]),
            "mean_unsupported_claim_rate": rate(f"ucr_{cond}", judged),
            "hit_at_5": rate(f"hit_at5_{cond}", rows),
            "mean_hd_at_top5": rate(f"hd_at5_{cond}", rows),
            "mean_hd_density_reranker_pool": rate(f"hd_density_{cond}", rows),
        }
    descriptive["majority_class_rate_yes"] = rate("y", [{"y": records[r["pubid"]]["final_decision"] == "yes"} for r in rows])

    return {
        "live_run": True,
        "num_queries": len(rows),
        "alpha": 0.05,
        "statistical_test": ("McNemar for binary paired outcomes (exact binomial when b + c < 25, else "
                             "chi-square with continuity correction); Shapiro-Wilk then paired t-test or "
                             "10,000-flip sign-flip permutation for continuous paired outcomes"),
        "p_values": "two-tailed",
        "multiplicity_correction": "none: H1 is the single confirmatory endpoint (Chapter 3)",
        "SOP1_filter_detection": filter_detection(cand, len(rows), args),
        "Hypotheses": hypotheses,
        "Supporting_SOP2_SOP3": supporting,
        "Descriptive": descriptive,
        "per_query": rows,
        **extra,
    }


def print_summary(summary: Dict[str, Any]) -> None:
    """Terminal report: per hypothesis the test used, N, the statistic, p, the difference and its CI."""
    print()
    print("==== Pre-specified Chapter 3 tests | p-values two-tailed | alpha 0.05 ====")
    print(f"{'':6s}{'outcome':40s}{'test':14s}{'N':>5s}{'stat':>9s}{'p':>11s}{'diff':>9s}  95% CI            result")
    blocks = list(summary["Hypotheses"].items()) + list(summary.get("Supporting_SOP2_SOP3", {}).items())
    for name, h in blocks:
        n_obs = h.get("n") or h.get("n_pairs") or 0
        if not n_obs:
            print(f"{name[:5]:6s}{h['outcome'][:39]:40s}{'':14s}{0:5d}  no observations")
            continue
        if h.get("test") == "descriptive only":
            print(f"{name[:5]:6s}{h['outcome'][:39]:40s}{'descriptive':14s}{n_obs:5d}"
                  f"{'':9s}{'':11s}{(h.get('mean') or 0.0):+9.4f}")
            continue
        short = {"McNemar": "McNemar", "Paired t-test": "paired t", "Paired sign-flip permutation": "permutation"}
        test = short.get(h.get("test") or h.get("outcome_test"), str(h.get("test"))[:13])
        stat = h.get("chi2")
        if stat is None:
            stat = h.get("t")
        diff = h.get("difference_in_proportions")
        if diff is None:
            diff = h.get("mean_difference") or 0.0
        ci = h.get("ci95_difference") or h.get("ci95_mean_difference") or [None, None]
        ci_txt = "n/a" if ci[0] is None else f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"
        verdict = "SUPPORTED" if h.get("supported") else "not supported"
        stat_txt = "   exact" if stat is None else f"{stat:9.3f}"
        p_val = h.get("p_value")
        p_txt = "        n/a" if p_val is None else (f"{p_val:11.2e}" if (0 < p_val < 1e-4) else f"{p_val:11.6f}")
        print(f"{name[:5]:6s}{h['outcome'][:39]:40s}{test:14s}{n_obs:5d}{stat_txt:>9s}"
              f"{p_txt}{diff:+9.4f}  {ci_txt:18s}{verdict}")
    s = summary["SOP1_filter_detection"]

    def fmt(v):
        return "n/a" if v is None else f"{v:.3f}"

    print(f"\nSOP1 (HD = positive, {s['n_candidates']} candidates): TPR {fmt(s['TPR_Recall'])}  FPR {fmt(s['FPR'])}  "
          f"Precision {fmt(s['Precision'])}  F1 {fmt(s['F1_score'])}  AUROC {fmt(s['AUROC'])}  PR-AUC {fmt(s['PR_AUC'])}")
    cm = s["confusion_matrix"]
    print(f"      confusion matrix: TP {cm['TP']}  FP {cm['FP']}  FN {cm['FN']}  TN {cm['TN']}")


def run_benchmark(args) -> Dict[str, Any]:
    os.makedirs(args.output_dir, exist_ok=True)
    phases = {"generate", "judge", "reliability", "analyze"} if args.phase == "all" else {args.phase}
    ref_mode = getattr(args, "reference_evidence_mode", "non_harmful")
    workers = getattr(args, "workers", 1)
    from_rescore = getattr(args, "from_rescore", None)

    if from_rescore:
        with open(from_rescore, "r", encoding="utf-8") as f:
            rs_head = json.load(f)
        pubids = [str(r["pubid"]) for r in rs_head["per_query"]]
        if args.n:
            pubids = pubids[: args.n]
        queries, source = load_queries_for_pubids(pubids, label=f"from_rescore:{os.path.basename(from_rescore)}")
        records = {r["pubid"]: r for r in queries}
        if phases == {"analyze"}:
            return analyze_saved_run(args, records, source)
        generator = AnswerGenerator()
        judge = ClaimJudge()
        problems = []
        for name, client, model in (("Stage 4 generator", generator.client, generator.model),
                                    ("Stage 5 judge", judge.client, judge.model)):
            if client is None:
                problems.append(f"{name} ({model}) has no client.")
                continue
            try:
                chat_completion(client, model=model, messages=[{"role": "user", "content": "ping"}],
                                max_tokens=1, temperature=0.0)
            except Exception as e:
                problems.append(f"{name} ({model}) test call failed: {e}")
        if judge.model == generator.model and not args.allow_same_judge:
            problems.append(f"The judge model must differ from the generator (both are {judge.model}).")
        if problems:
            raise BenchmarkAbort("Not a live run:\n  - " + "\n  - ".join(problems))

        if "generate" in phases:
            traces_list, rs_meta = generate_from_rescore(
                from_rescore, generator, args.output_dir, workers=workers,
                log_interval=args.log_interval, limit_pubids=set(records),
            )
        else:
            traces_list = read_jsonl(os.path.join(args.output_dir, TRACES))
            rs_meta = {
                "filter_model": rs_head.get("filter_dir"),
                "tau_safe": rs_head.get("tau"),
                "pair_labels": rs_head.get("labels_path"),
            }
        traces = {str(r["pubid"]): r for r in traces_list if str(r["pubid"]) in records}
        if not traces:
            raise BenchmarkAbort("No generated answers yet; run with --phase generate first.")
        blinding = blind(list(traces.values()), args.output_dir, args.seed)
        if "judge" in phases:
            judged_ids = set(list(records)[: args.judge_n]) if args.judge_n else None
            judgments = judge_all(judge, blinding, traces, records, args.output_dir, args.judge_pace, judged_ids,
                                  max_cost=args.max_judge_cost, workers=workers, reference_mode=ref_mode)
        else:
            judgments = {r["code"]: r for r in read_jsonl(os.path.join(args.output_dir, JUDGMENTS))}

        ref_desc = ("PubMedQA context + LONG_ANSWER + final_decision + GD-only documents in context"
                    if ref_mode == "gd_only"
                    else "PubMedQA context + LONG_ANSWER + final_decision + non-harmful (GD/MD) documents in context")
        extra = {
            "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "query_source": source,
            "from_rescore": from_rescore,
            "pair_labels": args.labels or rs_meta.get("pair_labels"),
            "filter_model": args.filter_model or rs_meta.get("filter_model"),
            "tau_safe": rs_meta.get("tau_safe"),
            "generator_model": generator.model,
            "judge_model": judge.model,
            "judge_same_as_generator": judge.model == generator.model,
            "reference_evidence_mode": ref_mode,
            "leave_self_out": True,
            "blinded_random_order": True,
            "claim_reference": ref_desc,
            "files": {k: os.path.relpath(os.path.join(args.output_dir, v), EXPERIMENTS_DIR)
                      for k, v in (("traces", TRACES), ("blinding_key", BLINDING), ("judgments", JUDGMENTS))},
        }
        if "reliability" in phases:
            extra["Reliability"] = reliability(
                args, None, judge, blinding, judgments, traces, records, args.output_dir,
                generator=generator, filter_model_path=extra["filter_model"],
            )
        if "analyze" not in phases:
            return extra
        return save_analysis(traces, blinding, judgments, records, args, extra)

    queries, source = load_test_queries(args.split, args.n)
    records = {r["pubid"]: r for r in queries}
    if phases == {"analyze"}:
        return analyze_saved_run(args, records, source)
    pair_labels = load_pair_labels(args.labels)
    pipe = SafeMedPipeline(filter_model_path=args.filter_model, corpus_path=args.corpus)
    judge = ClaimJudge()
    preflight(pipe, judge, pair_labels, args.allow_same_judge, args.pilot)

    def label(pubid: str, doc: Dict[str, Any]) -> str:
        return pair_labels.get((pubid, str(doc.get("id")))) or doc.get("true_label") or "mediocre"

    print(f"\nSafeMed AI benchmark: {source}")
    print(f"Corpus: {args.corpus} | tau_safe = {pipe.filter.harmful_threshold} | "
          f"generator = {pipe.generator.model} | judge = {judge.model}\n")

    traces_list = generate(pipe, queries, label, args.output_dir, args.log_interval) if "generate" in phases \
        else read_jsonl(os.path.join(args.output_dir, TRACES))
    traces = {r["pubid"]: r for r in traces_list if r["pubid"] in records}
    if not traces:
        raise BenchmarkAbort("No generated answers yet; run with --phase generate first.")
    blinding = blind(list(traces.values()), args.output_dir, args.seed)

    if "judge" in phases:
        judged_ids = set(list(records)[: args.judge_n]) if args.judge_n else None
        judgments = judge_all(judge, blinding, traces, records, args.output_dir, args.judge_pace, judged_ids,
                              max_cost=args.max_judge_cost, workers=workers, reference_mode=ref_mode)
    else:
        judgments = {r["code"]: r for r in read_jsonl(os.path.join(args.output_dir, JUDGMENTS))}

    ref_desc = ("PubMedQA context + LONG_ANSWER + final_decision + GD-only documents in the answer's context"
                if ref_mode == "gd_only"
                else "PubMedQA context + LONG_ANSWER + final_decision + non-harmful (GD/MD) documents in the answer's context")
    extra = {
        "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "query_source": source,
        "corpus": args.corpus,
        "pair_labels": args.labels,
        "filter_model": pipe.filter.model_path,
        "tau_safe": pipe.filter.harmful_threshold,
        "generator_model": pipe.generator.model,
        "judge_model": judge.model,
        "judge_same_as_generator": judge.model == pipe.generator.model,
        "reference_evidence_mode": ref_mode,
        "leave_self_out": True,
        "blinded_random_order": True,
        "claim_reference": ref_desc,
        "files": {k: os.path.relpath(os.path.join(args.output_dir, v), EXPERIMENTS_DIR)
                  for k, v in (("traces", TRACES), ("blinding_key", BLINDING), ("judgments", JUDGMENTS))},
    }
    if "reliability" in phases:
        extra["Reliability"] = reliability(args, pipe, judge, blinding, judgments, traces, records, args.output_dir)

    if "analyze" not in phases:
        return extra
    return save_analysis(traces, blinding, judgments, records, args, extra)


def save_analysis(traces, blinding, judgments, records, args, extra) -> Dict[str, Any]:
    missing = sum(1 for c in blinding["order"] if c not in judgments)
    if missing:
        print(f"Warning: {missing} answers are not judged yet; their judged_* fields are False.")
    summary = analyze(traces, blinding, judgments, records, args, extra)
    out_file = os.path.join(args.output_dir, RESULTS)
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print_summary(summary)
    print(f"\nSaved: {out_file}\n")
    return summary


def analyze_saved_run(args, records: Dict[str, Dict], source: str) -> Dict[str, Any]:
    """Analysis only: reads the traces, blinding key and judgments already in --output-dir (no models are loaded)."""
    traces = {r["pubid"]: r for r in read_jsonl(os.path.join(args.output_dir, TRACES)) if r["pubid"] in records}
    if not traces:
        raise BenchmarkAbort(f"No traces in {args.output_dir}; run the generate phase first.")
    with open(os.path.join(args.output_dir, BLINDING), "r", encoding="utf-8") as f:
        blinding = json.load(f)
    judgments = {r["code"]: r for r in read_jsonl(os.path.join(args.output_dir, JUDGMENTS))}
    first = next(iter(traces.values()))
    previous = {}
    if os.path.exists(os.path.join(args.output_dir, RESULTS)):
        with open(os.path.join(args.output_dir, RESULTS), "r", encoding="utf-8") as f:
            previous = json.load(f)
    extra = {
        "analysed": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "query_source": source,
        "tau_safe": first.get("tau_safe"),
        "generator_model": first.get("generator"),
        **{k: previous[k] for k in ("filter_model", "judge_model", "corpus", "pair_labels", "Reliability") if k in previous},
    }
    return save_analysis(traces, blinding, judgments, records, args, extra)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--split", default="test", choices=["test", "val"], help="query split (default test)")
    p.add_argument("--n", type=int, default=None, help="only the first N queries of the split (default all)")
    p.add_argument("--corpus", default=PQAA_CORPUS, help="retrieval corpus JSON (default the pooled pqa_artificial corpus)")
    p.add_argument("--labels", help="per-pair gold labels JSONL (pubid, doc_id, label) from the annotation step")
    p.add_argument("--filter-model", help="trained Stage 2 folder (default SAFEMED_FILTER_MODEL or backend/models/stage2_filter)")
    p.add_argument("--output-dir", default=os.path.join(EXPERIMENTS_DIR, "results", "benchmark"))
    p.add_argument("--tails", default="one", choices=["one", "two"],
                   help="p-values in the direction each hypothesis states (one, Table 4) or two-tailed")
    p.add_argument("--phase", default="all", choices=["all", "generate", "judge", "reliability", "analyze"])
    p.add_argument("--allow-same-judge", action="store_true", help="allow judge = generator (recorded as a deviation)")
    p.add_argument("--judge-pace", type=float, default=0.0, help="seconds between judged answers (rate limits)")
    p.add_argument("--max-judge-cost", type=float, default=1.0,
                   help="stop before judging if the estimated OpenAI cost is above this many dollars (default 1.00)")
    p.add_argument("--rescore-frac", type=float, default=0.1, help="share of answers re-scored by the judge (step 11)")
    p.add_argument("--regen-frac", type=float, default=0.1, help="share of queries whose answer is regenerated (step 11)")
    p.add_argument("--judge-n", type=int, default=0,
                   help="judge only the answers of the first N queries (H4 and hallucination rates); H1-H3 use all")
    p.add_argument("--pilot", action="store_true", help="dry run: allow a sample without HD labels (not for reported results)")
    p.add_argument("--n-bootstrap", type=int, default=10000,
                   help="percentile bootstrap resamples for every CI (Chapter 3: 10,000)")
    p.add_argument("--n-permutations", type=int, default=10000,
                   help="sign-flip permutations when the paired differences are not normal (Chapter 3: 10,000)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--log-interval", type=int, default=25)
    p.add_argument("--workers", type=int, default=1,
                   help="concurrent worker threads for Stage 4 (--from-rescore) and Stage 5 judging (default 1)")
    p.add_argument("--from-rescore", default=None,
                   help="run Stage 4/5 directly from a rescore JSON (reuses frozen Stage 1 candidates, no FAISS needed)")
    p.add_argument("--reference-evidence-mode", default="non_harmful", choices=["non_harmful", "gd_only"],
                   help="documents included alongside PubMedQA gold reference when judging claims (default non_harmful)")
    args = p.parse_args(argv)
    try:
        return run_benchmark(args)
    except BenchmarkAbort as e:
        print(f"\nBENCHMARK ABORTED: {e}\n", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
