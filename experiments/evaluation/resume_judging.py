"""Judge the test queries that are still unjudged, in resumable batches (Chapter 3, Matrix item 5).

The frozen run generated answers for all 500 test queries but only 200 were judged in both conditions,
so H1 and H2 currently rest on 200 pairs. Chapter 3 reports N = 500, so the remaining 300 queries have to
be judged with the SAME judge model, then the whole 500 re-analysed.

    # see what is left, and what it would cost, without calling anything
    python -m experiments.evaluation.resume_judging --status

    # rehearse the whole path against a local model first (free): LM Studio, Ollama, vLLM, ...
    SAFEMED_JUDGE_BASE_URL=http://localhost:1234/v1 SAFEMED_JUDGE_MODEL=qwen2.5-7b-instruct \
        python -m experiments.evaluation.resume_judging --limit 2 --dry-run-judge

    # the real thing, 100 queries at a time, resumable: re-run the same command to continue
    python -m experiments.evaluation.resume_judging --limit 100

    # once nothing is left, re-analyse all 500
    python -m experiments.evaluation.resume_judging --analyze-only

IMPORTANT. The judge is the measuring instrument. The 200 queries already judged used the model named in
`provenance.judge_model` of results/statistical_report.json (gpt-4o). Judging the remaining 300 with a
different model would make H1 and H2 rest on two different instruments, which is not a defensible result.
This script refuses to mix judges unless --allow-judge-change is passed, and records the deviation.
"""

import argparse
import json
import os
import sys
import types
from collections import Counter

EXPERIMENTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_ROOT = os.path.dirname(EXPERIMENTS_DIR)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from experiments.evaluation import run_benchmark as rb              # noqa: E402
from experiments.evaluation.judge import ClaimJudge                 # noqa: E402

# Same two .env files the CLI reads, so the judge finds its key without extra setup.
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(EXPERIMENTS_DIR, ".env"))
    load_dotenv(os.path.join(_ROOT, "backend", ".env"))
except ImportError:
    pass

DEFAULT_RUN = os.path.join(EXPERIMENTS_DIR, "results", "benchmark_n500")
REPORT = os.path.join(_ROOT, "results", "statistical_report.json")


def load_run(run_dir: str, judgments_file: str = rb.JUDGMENTS):
    """blinding key, traces and the judgments written so far."""
    blinding_path = os.path.join(run_dir, "blinding_key.json")
    traces_path = os.path.join(run_dir, "benchmark_traces.jsonl")
    if not os.path.isfile(blinding_path) or not os.path.isfile(traces_path):
        sys.exit(f"no frozen run in {run_dir} (need blinding_key.json and benchmark_traces.jsonl)")
    with open(blinding_path, "r", encoding="utf-8") as f:
        blinding = json.load(f)
    traces = {}
    with open(traces_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                t = json.loads(line)
                traces[str(t["pubid"])] = t
    done = {r["code"] for r in rb.read_jsonl(os.path.join(run_dir, judgments_file))}
    return blinding, traces, done


def split_queries(blinding, done):
    """(fully judged pubids, pubids with nothing or only one condition judged)."""
    by_pubid = {}
    for code, meta in blinding["key"].items():
        by_pubid.setdefault(str(meta["pubid"]), []).append(code)
    judged, pending = set(), set()
    for pubid, codes in by_pubid.items():
        (judged if all(c in done for c in codes) else pending).add(pubid)
    return judged, pending


def recorded_judge(run_dir: str):
    """The judge model the already-judged answers used, from the report or the run's own results."""
    for path in (REPORT, os.path.join(run_dir, "evaluation_results.json")):
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except json.JSONDecodeError:
                continue
            model = (data.get("provenance") or {}).get("judge_model") or data.get("judge_model")
            if model:
                return str(model)
    return None


def build_records(traces):
    """The judge needs each query's PubMedQA context, long answer and reference decision, not just the
    decision. Pull them from the same source run_benchmark uses so nothing is re-derived."""
    pqaa, _ = rb.load_pqaa()
    records = {}
    for pubid in traces:
        item = pqaa.get(str(pubid))
        if item is None:
            continue
        records[str(pubid)] = {
            "pubid": str(pubid),
            "question": item["QUESTION"].strip(),
            "context": " ".join(item.get("CONTEXTS") or []),
            "long_answer": item["LONG_ANSWER"].strip(),
            "final_decision": str(item.get("final_decision", "")).lower(),
        }
    missing = [p for p in traces if str(p) not in records]
    if missing:
        sys.exit(f"{len(missing)} benchmarked queries are absent from the PubMedQA source "
                 f"(first few: {missing[:5]}); the judge cannot score them.")
    return records


def status(run_dir: str, args) -> None:
    blinding, traces, done = load_run(run_dir, args.judgments_file)
    judged, pending = split_queries(blinding, done)
    print(f"run directory      : {run_dir}")
    print(f"queries generated  : {len(traces)}")
    print(f"answers blinded    : {len(blinding['order'])}  ({len(traces)} queries x 2 conditions)")
    print(f"answers judged     : {len(done)}")
    print(f"queries fully judged: {len(judged)}")
    print(f"queries still to do : {len(pending)}")
    print(f"judge used so far   : {recorded_judge(run_dir) or 'unknown'}")
    if pending:
        todo_answers = sum(1 for c in blinding["order"]
                           if c not in done and str(blinding['key'][c]['pubid']) in pending)
        print(f"answers remaining   : {todo_answers}")
        judge = ClaimJudge()
        estimate = rb.estimated_judge_cost(judge, todo_answers)
        if estimate is not None:
            print(f"estimated cost      : ~${estimate:.2f} with {judge.model}")
        print(f"\nNext: python -m experiments.evaluation.resume_judging --limit 100")
    else:
        print("\nNothing left to judge. Next: --analyze-only")


def judge_batch(run_dir: str, args) -> None:
    blinding, traces, done = load_run(run_dir, args.judgments_file)
    judged, pending = split_queries(blinding, done)
    if not pending:
        print("Every query is already judged in both conditions; nothing to do.")
        return

    previous = recorded_judge(run_dir)
    judge = ClaimJudge()
    if judge.init_error:
        sys.exit(f"judge unavailable: {judge.init_error}\n"
                 "Set SAFEMED_JUDGE_API_KEY, or SAFEMED_JUDGE_BASE_URL for a local endpoint.")
    second_judge = args.judgments_file != rb.JUDGMENTS
    if previous and judge.model != previous and not (args.allow_judge_change or second_judge):
        sys.exit(
            f"\nThe {len(judged)} queries already judged used '{previous}', but this run would use "
            f"'{judge.model}'.\nMixing judges makes H1 and H2 rest on two different measuring "
            f"instruments.\nUse '{previous}', or pass --allow-judge-change to record the deviation "
            "and accept it.")

    batch = sorted(pending)[: args.limit] if args.limit else sorted(pending)
    print(f"Judging {len(batch)} queries with {judge.model} "
          f"({len(judged)} already done, {len(pending)} outstanding)")
    if args.dry_run_judge:
        print("  --dry-run-judge: listing only, no calls made")
        for pubid in batch:
            print(f"    {pubid}  {traces[pubid]['query'][:90]}")
        return

    records = build_records(traces)
    rb.judge_all(judge, blinding, traces, records, run_dir, pace=args.pace,
                 judged_ids=set(batch), max_cost=args.max_cost,
                 judgments_file=args.judgments_file)

    _, still = split_queries(blinding, {r["code"] for r in rb.read_jsonl(os.path.join(run_dir, args.judgments_file))})
    print(f"\n{len(still)} queries still outstanding.")
    print("Re-run the same command to continue." if still else "All judged. Run --analyze-only next.")


def analyze(run_dir: str, args) -> None:
    """Re-run the pre-specified Chapter 3 analysis over every judged query."""
    blinding, traces, _ = load_run(run_dir, args.judgments_file)
    judgments = {r["code"]: r for r in rb.read_jsonl(os.path.join(run_dir, args.judgments_file))}
    _, pending = split_queries(blinding, set(judgments))
    if pending and not args.force:
        sys.exit(f"{len(pending)} queries are not judged in both conditions. Judge them first, or pass "
                 "--force to analyse the partial set (and say so in Chapter 4).")

    records = build_records(traces)
    opts = types.SimpleNamespace(seed=42, n_bootstrap=args.n_bootstrap,
                                 n_permutations=args.n_permutations, tails="two")
    summary = rb.analyze(traces, blinding, judgments, records, opts,
                         {"judge_model": recorded_judge(run_dir)})
    rb.print_summary(summary)
    out = args.output or os.path.join(run_dir, "evaluation_results_full.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1)
    print(f"\nN = {summary['num_queries']} queries. Written to {out}")


def compare_judges(run_dir: str, file_a: str, file_b: str) -> None:
    """Cohen's kappa between two judges on the answers both of them scored.

    This is what makes a cheaper judge defensible. The expensive judge's existing work is not thrown
    away: it becomes an agreement check on the overlap, reported as a robustness analysis."""
    from experiments.evaluation.reliability import cohens_kappa

    a = {r["code"]: r for r in rb.read_jsonl(os.path.join(run_dir, file_a))}
    b = {r["code"]: r for r in rb.read_jsonl(os.path.join(run_dir, file_b))}
    shared = sorted(set(a) & set(b))
    print(f"{file_a}: {len(a)} answers | {file_b}: {len(b)} answers | both: {len(shared)}")
    if not shared:
        sys.exit("The two files share no answers, so they cannot be compared.")

    flags_a = [int(bool(a[c].get("hallucinated"))) for c in shared]
    flags_b = [int(bool(b[c].get("hallucinated"))) for c in shared]
    agree = sum(x == y for x, y in zip(flags_a, flags_b)) / len(shared)
    kappa = cohens_kappa(flags_a, flags_b, [0, 1])

    dec_a = [str(a[c].get("decision") or "") for c in shared]
    dec_b = [str(b[c].get("decision") or "") for c in shared]
    dec_agree = sum(x == y for x, y in zip(dec_a, dec_b)) / len(shared)

    ucr_diff = [abs(float(a[c].get("unsupported_claim_rate") or 0.0)
                    - float(b[c].get("unsupported_claim_rate") or 0.0)) for c in shared]

    print()
    print(f"Answer-level hallucination flag")
    print(f"  raw agreement        : {agree:.4f}")
    print(f"  Cohen's kappa        : {kappa:.4f}   ({'meets' if kappa >= 0.80 else 'below'} the 0.80 criterion)")
    print(f"  flagged by {file_a:<22s}: {sum(flags_a)}")
    print(f"  flagged by {file_b:<22s}: {sum(flags_b)}")
    print()
    print(f"Decision line agreement: {dec_agree:.4f}")
    print(f"Mean |difference| in unsupported-claim rate: {sum(ucr_diff) / len(ucr_diff):.4f}")
    out = os.path.join(run_dir, "judge_agreement.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"file_a": file_a, "file_b": file_b, "n_shared_answers": len(shared),
                   "answer_flag_agreement": round(agree, 4), "answer_flag_kappa": round(kappa, 4),
                   "meets_080": bool(kappa >= 0.80), "decision_agreement": round(dec_agree, 4),
                   "mean_abs_ucr_difference": round(sum(ucr_diff) / len(ucr_diff), 4)}, f, indent=1)
    print()
    print(f"Saved {out}")
    if kappa < 0.80:
        print("Kappa is below 0.80, so the two judges disagree materially. Report this as a limitation "
              "rather than presenting the cheaper judge's numbers as equivalent.")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run-dir", default=DEFAULT_RUN)
    p.add_argument("--status", action="store_true", help="what is left and what it would cost; no calls")
    p.add_argument("--limit", type=int, default=100, help="queries per batch (0 = all remaining)")
    p.add_argument("--pace", type=float, default=0.0, help="seconds between answers, for rate limits")
    p.add_argument("--max-cost", type=float, default=None, help="abort if the batch would cost more")
    p.add_argument("--dry-run-judge", action="store_true", help="list the batch without calling the judge")
    p.add_argument("--allow-judge-change", action="store_true",
                   help="permit a judge different from the one used so far (recorded as a deviation)")
    p.add_argument("--analyze-only", action="store_true", help="skip judging and re-run the analysis")
    p.add_argument("--force", action="store_true", help="analyse even if some queries are unjudged")
    p.add_argument("--n-bootstrap", type=int, default=10000)
    p.add_argument("--n-permutations", type=int, default=10000)
    p.add_argument("--judgments-file", default=rb.JUDGMENTS, dest="judgments_file",
                   help="judgments filename inside the run dir. Point a second, cheaper judge at its "
                        "own file (e.g. judgments_local.jsonl) so the first judge's work is kept and "
                        "the two can be compared.")
    p.add_argument("--compare-judges", nargs=2, metavar=("FILE_A", "FILE_B"),
                   help="Cohen's kappa between two judgments files on the answers both judged")
    p.add_argument("--output", default="")
    args = p.parse_args()

    if args.compare_judges:
        compare_judges(args.run_dir, *args.compare_judges)
    elif args.status:
        status(args.run_dir, args)
    elif args.analyze_only:
        analyze(args.run_dir, args)
    else:
        judge_batch(args.run_dir, args)


if __name__ == "__main__":
    main()
