"""SafeMed AI experiments: terminal-only command-line interface (no web UI is started).

    python -m experiments benchmark              run both conditions on the 500 test queries, judge, analyse
    python -m experiments stats                  re-run only the statistical analysis on a finished run
    python -m experiments report                 print a saved evaluation_results.json
    python -m experiments kappa annotation       Cohen's kappa: LLM labeller vs human reviewers
    python -m experiments kappa export-hallucination / hallucination
                                                 Cohen's kappa: judge vs human reviewers (blinded sheet)
    python -m experiments check -q "..."         one query through both conditions, with the judge
    python -m experiments build-corpus | build-index
    python -m experiments train-filter           train the Stage 2 filter (backend/src/stage2_filter)
"""

import argparse
import json
import os
import subprocess
import sys
from typing import Optional

EXPERIMENTS_DIR = os.path.abspath(os.path.dirname(__file__))
ROOT = os.path.dirname(EXPERIMENTS_DIR)
DEFAULT_RESULTS_DIR = os.path.join(EXPERIMENTS_DIR, "results", "benchmark")
DEFAULT_LABELS = os.path.join(EXPERIMENTS_DIR, "data", "annotations", "pqaa_test_labels_gpt4omini.jsonl")
ANNOTATIONS = os.path.join(EXPERIMENTS_DIR, "data", "annotations")


def _benchmark_argv(args: argparse.Namespace, phase: str) -> list:
    argv = ["--phase", phase, "--output-dir", args.output_dir, "--tails", args.tails]
    if getattr(args, "n", None):
        argv += ["--n", str(args.n)]
    if getattr(args, "split", None):
        argv += ["--split", args.split]
    labels = getattr(args, "labels", None) or (DEFAULT_LABELS if os.path.exists(DEFAULT_LABELS) else None)
    if labels:
        argv += ["--labels", labels]
    if getattr(args, "filter_model", None):
        argv += ["--filter-model", args.filter_model]
    if getattr(args, "judge_n", 0):
        argv += ["--judge-n", str(args.judge_n)]
    if getattr(args, "allow_same_judge", False):
        argv.append("--allow-same-judge")
    if getattr(args, "judge_pace", None):
        argv += ["--judge-pace", str(args.judge_pace)]
    if getattr(args, "max_judge_cost", None) is not None:
        argv += ["--max-judge-cost", str(args.max_judge_cost)]
    return argv


def cmd_benchmark(args: argparse.Namespace) -> int:
    """Generate (both conditions) -> blinded judging -> reliability -> Wilcoxon analysis."""
    from experiments.evaluation.run_benchmark import main as benchmark_main
    benchmark_main(_benchmark_argv(args, args.phase))
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    """Only the statistical analysis, from the traces and judgments already saved in --output-dir."""
    from experiments.evaluation.run_benchmark import main as benchmark_main
    benchmark_main(_benchmark_argv(args, "analyze"))
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    from experiments.evaluation.run_benchmark import print_summary
    path = args.results or os.path.join(DEFAULT_RESULTS_DIR, "evaluation_results.json")
    if not os.path.exists(path):
        print(f"No results at {path}. Run `python -m experiments benchmark` first.", file=sys.stderr)
        return 1
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if "Supporting_SOP2_SOP3" not in data:
        print(f"{path} was produced by the previous analysis (before Pratt's exact test); "
              "rerun `python -m experiments stats` on its folder.", file=sys.stderr)
        return 1
    print(f"Queries: {data['num_queries']} | generator {data.get('generator_model')} | judge {data.get('judge_model')} | "
          f"filter {data.get('filter_model')} (tau_safe {data.get('tau_safe')})")
    print_summary(data)
    print("\nDescriptive (control vs treatment):")
    for key in ("hallucination_rate", "hd_induced_hallucination_rate", "answer_accuracy", "hit_at_5",
                "mean_hd_at_top5", "mean_unsupported_claim_rate"):
        print(f"  {key:32s} {data['Descriptive']['control'][key]!s:>8}  {data['Descriptive']['treatment'][key]!s:>8}")
    return 0


def _print_agreement(report: dict) -> None:
    for name, block in report.items():
        if isinstance(block, dict) and "cohens_kappa" in block:
            mark = "meets" if block["meets_threshold"] else "BELOW"
            print(f"  {name:24s} kappa {block['cohens_kappa']:.3f} ({mark} {block['threshold']}) | "
                  f"agreement {block['percent_agreement']:.1%} | n {block['n_items']}")
    if report.get("skipped_items"):
        print(f"  skipped (incomplete rows): {', '.join(report['skipped_items'])}")


def cmd_kappa(args: argparse.Namespace) -> int:
    from experiments.evaluation import reliability as rel
    if args.target == "annotation":
        sheet = args.sheet or os.path.join(ANNOTATIONS, "gpt300_annotation_sheet.csv")
        key = args.key or os.path.join(ANNOTATIONS, "gpt300_annotation_key.json")
        report = rel.score_annotation_sheet(sheet, key)
    elif args.target == "export-hallucination":
        paths = rel.export_hallucination_sheet(args.output_dir, n=args.n, seed=args.seed)
        print(f"Blinded sheet for reviewers: {paths['sheet']}\nJudge verdicts (keep from reviewers): {paths['key']}")
        print("Reviewers fill reviewer_A / reviewer_B with 1 (hallucinated) or 0, then run `kappa hallucination`.")
        return 0
    else:
        sheet = args.sheet or os.path.join(args.output_dir, "hallucination_sheet.csv")
        key = args.key or os.path.join(args.output_dir, "hallucination_key.json")
        report = rel.score_hallucination_sheet(sheet, key)
    print(f"Cohen's kappa, {report['check']} (criterion kappa >= {rel.KAPPA_THRESHOLD}):")
    _print_agreement(report)
    out = os.path.join(os.path.dirname(os.path.abspath(sheet)), f"kappa_{args.target}.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    print(f"Saved {out}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    """One query through both conditions in the terminal, judged claim by claim."""
    from experiments.evaluation.judge import ClaimJudge
    from experiments.evaluation.live_check import check_query
    from experiments.rag.pipeline import SafeMedPipeline

    pipe = SafeMedPipeline()
    res = pipe.run(args.query)
    print(f"\nQUERY: {args.query}\n\n[Treatment: proposed pipeline]\n{res['answer']}")
    control_answer = res["evaluation_breakdown"]["control"]["answer"]
    print(f"\n[Control: Standard RAG]\n{control_answer}")
    scan = res["safety_scan"]
    print(f"\nStage 2: {scan['total_scanned']} candidates, {scan['blocked_count']} blocked, "
          f"{scan['reinstated_count']} reinstated (tau_safe {scan['tau_safe']})")
    if args.no_judge:
        return 0
    judge = ClaimJudge()
    if judge.client is None:
        print(f"Judge unavailable ({judge.init_error}); set SAFEMED_JUDGE_* in experiments/.env", file=sys.stderr)
        return 1
    chk = check_query(judge, source=None,
                      proposed={"answer": res["answer"], "context": res["top5_documents"]},
                      control={"answer": control_answer, "context": pipe.last_control_top5})
    for name in ("proposed", "control"):
        c = chk.get(name, {})
        print(f"\n{name.upper()}: hallucinated {c.get('hallucinated')} | HD-induced "
              f"{c.get('hd_induced')} | UCR {c.get('unsupported_claim_rate', 0):.3f}")
        for cl in c.get("claims", []):
            print(f"  [{cl.get('status')}] {cl.get('claim')}")
    return 0


def cmd_build_corpus(args: argparse.Namespace) -> int:
    from experiments.rag.build_corpus import main as corpus_main
    corpus_main()
    return 0


def cmd_build_index(args: argparse.Namespace) -> int:
    from experiments.rag.build_corpus import CORPUS_PATH
    from experiments.rag.build_index import build_faiss_index
    build_faiss_index(args.corpus or CORPUS_PATH, batch_size=args.batch_size)
    return 0


def cmd_train_filter(args: argparse.Namespace) -> int:
    """The filter's training code lives with the filter in backend/src/stage2_filter."""
    cmd = [sys.executable, "-m", "src.stage2_filter.train", "--epochs", str(args.epochs), "--seed", str(args.seed)]
    return subprocess.call(cmd, cwd=os.path.join(ROOT, "backend"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m experiments", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def run_options(p, with_phase=False):
        p.add_argument("--output-dir", default=DEFAULT_RESULTS_DIR, help="run folder (traces, judgments, results)")
        p.add_argument("--tails", default="one", choices=["one", "two"],
                       help="one: p-value in the direction each hypothesis states (Table 4); two: two-tailed")
        p.add_argument("--labels", help="per-pair gold labels JSONL (default the GPT-4o-mini test labels)")
        p.add_argument("--n", type=int, help="only the first N test queries (default all 500)")
        p.add_argument("--split", default="test", choices=["test", "val"])
        if with_phase:
            p.add_argument("--phase", default="all", choices=["all", "generate", "judge", "reliability", "analyze"])
            p.add_argument("--filter-model", help="Stage 2 folder (default backend/models/stage2_filter)")
            p.add_argument("--judge-n", type=int, default=0, help="judge only the first N queries (default all)")
            p.add_argument("--allow-same-judge", action="store_true", help="allow judge = generator (recorded)")
            p.add_argument("--judge-pace", type=float, default=0.0, help="seconds between judged answers (rate limits)")
            p.add_argument("--max-judge-cost", type=float, default=1.0,
                           help="stop before judging if the estimated OpenAI cost is above this (dollars, default 1)")

    p = sub.add_parser("benchmark", help="run the 500-query benchmark (both conditions) end to end")
    run_options(p, with_phase=True)
    p.set_defaults(func=cmd_benchmark)

    p = sub.add_parser("stats", help="re-run the Wilcoxon analysis on a finished run")
    run_options(p)
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("report", help="print a saved evaluation_results.json")
    p.add_argument("--results", help="path to evaluation_results.json")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("kappa", help="Cohen's kappa for document annotation or hallucination scoring")
    p.add_argument("target", choices=["annotation", "export-hallucination", "hallucination"])
    p.add_argument("--sheet", help="filled CSV sheet")
    p.add_argument("--key", help="key file with the LLM labels / judge verdicts")
    p.add_argument("--output-dir", default=DEFAULT_RESULTS_DIR, help="benchmark run folder (hallucination)")
    p.add_argument("--n", type=int, default=100, help="answers to export for human scoring")
    p.add_argument("--seed", type=int, default=42)
    p.set_defaults(func=cmd_kappa)

    p = sub.add_parser("check", help="one query through both conditions, judged in the terminal")
    p.add_argument("--query", "-q", required=True)
    p.add_argument("--no-judge", action="store_true")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("build-corpus", help="pool pqa_artificial into the corpus and the train/val/test splits")
    p.set_defaults(func=cmd_build_corpus)

    p = sub.add_parser("build-index", help="embed the corpus into a FAISS index")
    p.add_argument("--corpus")
    p.add_argument("--batch-size", type=int, default=256)
    p.set_defaults(func=cmd_build_index)

    p = sub.add_parser("train-filter", help="train the Stage 2 filter (backend/src/stage2_filter/train.py)")
    p.add_argument("--epochs", type=int, default=3)
    p.add_argument("--seed", type=int, default=42)
    p.set_defaults(func=cmd_train_filter)
    return parser


def load_env() -> None:
    """Model names and API keys: experiments/.env first, then backend/.env for anything it does not set."""
    from dotenv import load_dotenv
    load_dotenv(os.path.join(EXPERIMENTS_DIR, ".env"))
    load_dotenv(os.path.join(ROOT, "backend", ".env"))


def main(argv: Optional[list] = None) -> int:
    load_env()
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
