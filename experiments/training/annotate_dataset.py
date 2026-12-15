"""Chapter 3 development step 4: LLM annotation of (query, document) pairs.

Three modes:
  default             a rank-stratified sample of candidates for the train / val queries (n_annot = 1,500)
  --test-queries N    all 50 candidates of the first N test queries (the benchmark's gold labels)
  --extra-queries N   the top-k candidates of N NEW queries drawn from the unused pqa_artificial questions
                      (never test, val or train), then split 85 / 15 by question into backend/data/filter_training/
                      train.jsonl and val.jsonl (finalize_filter_data.py).
                      This is how the filter gets more real harmful examples.
"""

import argparse
import gc
import json
import os
import random
import sys
import time
from collections import Counter

EXPERIMENTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT = os.path.dirname(EXPERIMENTS_DIR)
sys.path.insert(0, ROOT)

from dotenv import load_dotenv  # noqa: E402

from experiments.annotation.llm_labeler import label_pairs, make_labeler_client  # noqa: E402
from experiments.rag.stages import make_client  # noqa: E402

load_dotenv(os.path.join(EXPERIMENTS_DIR, ".env"))
load_dotenv(os.path.join(ROOT, "backend", ".env"))
from experiments.rag.pipeline import PQAA_CORPUS  # noqa: E402
from experiments.rag.build_corpus import SPLITS_PATH, load_pqaa  # noqa: E402
from experiments.rag.stages import BiEncoderRetriever, index_path_for  # noqa: E402

OUTPUT = os.path.join(EXPERIMENTS_DIR, "data", "annotations", "pqaa_llm_labels.jsonl")
EXTRA_OUTPUT = os.path.join(EXPERIMENTS_DIR, "data", "annotations", "pqaa_extra_train_labels.jsonl")
EXTRA_QUERIES = os.path.join(EXPERIMENTS_DIR, "data", "annotations", "pqaa_extra_train_queries.json")
FILTER_TRAINING = os.path.join(ROOT, "backend", "data", "filter_training")
RANK_BANDS = [(1, 5), (6, 10), (11, 20), (21, 35), (36, 50)]
SEED = 42
N_ANNOT = 1500


def sample_pairs(retriever, pqaa, splits, rng, n_pairs: int = N_ANNOT):
    """n_pairs candidates stratified by retriever rank: one per train/val query, then a second, different-band
    candidate for the first queries until n_pairs is reached (Chapter 3: n_annot = 1,500)."""
    queries = [(p, "train") for p in splits["train"]] + [(p, "val") for p in splits["val"]]
    slots = [(i, q, 0) for i, q in enumerate(queries)]
    slots += [(i, queries[i], 2) for i in range(max(0, n_pairs - len(queries)))]
    pairs, cache, taken = [], {}, set()
    for n, (i, (pubid, split), shift) in enumerate(slots[:n_pairs]):
        item = pqaa[pubid]
        if pubid not in cache:
            cache[pubid] = retriever.retrieve(item["QUESTION"], top_k=50, exclude_id=pubid)
        candidates = cache[pubid]
        lo, hi = RANK_BANDS[(i + shift) % len(RANK_BANDS)]
        options = [r for r in range(lo, min(hi, len(candidates)) + 1) if (pubid, candidates[r - 1]["id"]) not in taken]
        if not options:
            continue
        rank = rng.choice(options)
        doc = candidates[rank - 1]
        taken.add((pubid, doc["id"]))
        pairs.append({
            "pubid": pubid,
            "split": split,
            "query": item["QUESTION"],
            "doc_id": doc["id"],
            "text": doc["text"],
            "retrieval_rank": rank,
            "retrieval_score": round(doc["retrieval_score"], 4),
            "reference_answer": f"{item.get('final_decision', '')}. {item['LONG_ANSWER']}",
        })
        if (n + 1) % 250 == 0:
            print(f"  sampled {n + 1}/{n_pairs} pairs")
    return pairs


def ranked_pairs(retriever, pqaa, pubids, split: str, top_k: int):
    """Every top-k candidate (leave-self-out) of each query, in retriever order."""
    pairs = []
    for n, pubid in enumerate(pubids, 1):
        item = pqaa[pubid]
        for rank, doc in enumerate(retriever.retrieve(item["QUESTION"], top_k=top_k, exclude_id=pubid), 1):
            pairs.append({
                "pubid": pubid,
                "split": split,
                "query": item["QUESTION"],
                "doc_id": doc["id"],
                "text": doc["text"],
                "retrieval_rank": rank,
                "retrieval_score": round(doc["retrieval_score"], 4),
                "reference_answer": f"{item.get('final_decision', '')}. {item['LONG_ANSWER']}",
            })
        if n % 250 == 0:
            print(f"  retrieved {n}/{len(pubids)} queries")
    return pairs


def test_pairs(retriever, pqaa, pubids):
    """Every top-50 candidate of each test query: the gold labels H1, H3 and SOP1 need."""
    return ranked_pairs(retriever, pqaa, pubids, "test", 50)


def draw_extra_queries(full, splits, n: int, seed: int = SEED):
    """n questions in none of the train / val / test splits, drawn once with a fixed seed and saved,
    so a resumed run labels the same queries."""
    if os.path.exists(EXTRA_QUERIES):
        with open(EXTRA_QUERIES, "r", encoding="utf-8") as f:
            saved = json.load(f)["pubids"]
        if len(saved) >= n:
            return saved[:n]
    used = set(splits["train"]) | set(splits["val"]) | set(splits["test"])
    eligible = sorted(p for p, item in full.items()
                      if p not in used and item.get("QUESTION") and item.get("LONG_ANSWER"))
    drawn = random.Random(seed + 1).sample(eligible, n)
    with open(EXTRA_QUERIES, "w", encoding="utf-8") as f:
        json.dump({"seed": seed + 1, "excluded": "train, val and test queries of pqaa_splits.json",
                   "pubids": drawn}, f, indent=1)
    return drawn


def merge_into_training(labels_path: str) -> None:
    """Builds backend/data/filter_training/{train,val}.jsonl from the originals plus these labels, split by question
    (experiments/training/finalize_filter_data.py; rerun its `build` after the harmful-label review)."""
    from experiments.training.finalize_filter_data import build
    build(labels_path)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, default=0, help="label only the first N pairs (quick test)")
    parser.add_argument("--openai", action="store_true",
                        help="label with GPT-4o-mini via OPENAI_API_KEY (Chapter 3 labeller), ignoring SAFEMED_LABELER_*")
    parser.add_argument("--output", default=OUTPUT, help="labels JSONL (resumed if it exists)")
    parser.add_argument("--pairs", type=int, default=N_ANNOT, help=f"pairs to sample (default {N_ANNOT}, Chapter 3)")
    parser.add_argument("--batch-size", type=int, default=10, help="pairs per request (default 10)")
    parser.add_argument("--pace", type=float, default=40.0,
                        help="minimum seconds between requests, to stay under the tokens-per-minute limit")
    parser.add_argument("--test-queries", type=int, default=0,
                        help="label all 50 candidates of the first N test queries (benchmark gold labels) instead of sampling")
    parser.add_argument("--workers", type=int, default=1, help="batches labelled in parallel (OpenAI: 3 is safe)")
    parser.add_argument("--extra-queries", type=int, default=0,
                        help="label the top-k candidates of N new training queries from the unused pqa_artificial pool")
    parser.add_argument("--top-k", type=int, default=10,
                        help="candidates per new query (default 10: harmful documents cluster near the top)")
    parser.add_argument("--no-merge", action="store_true", help="with --extra-queries: do not update train.jsonl / val.jsonl")
    args = parser.parse_args()
    if args.extra_queries and args.output == OUTPUT:
        args.output = EXTRA_OUTPUT

    if not os.path.exists(index_path_for(PQAA_CORPUS)):
        sys.exit(f"FAISS index {index_path_for(PQAA_CORPUS)} not found; run `python -m experiments build-index` first.")
    if args.openai:
        client, error = make_client(os.getenv("OPENAI_API_KEY"))
        if client is None:
            sys.exit(f"GPT-4o-mini unavailable: {error}. Add OPENAI_API_KEY to backend/.env.")
        model = "gpt-4o-mini"
    else:
        client, model = make_labeler_client()
    print(f"Labelling model: {model}")

    with open(SPLITS_PATH, "r", encoding="utf-8") as f:
        splits = json.load(f)
    full, _ = load_pqaa()
    test_ids = splits["test"][: args.test_queries] if args.test_queries else []
    extra_ids = draw_extra_queries(full, splits, args.extra_queries) if args.extra_queries else []
    needed = set(extra_ids or test_ids) or set(splits["train"]) | set(splits["val"])
    pqaa = {k: {f: full[k].get(f) for f in ("QUESTION", "LONG_ANSWER", "final_decision")} for k in needed}
    del full
    gc.collect()
    retriever = BiEncoderRetriever(corpus_path=PQAA_CORPUS)

    print("Retrieving candidates ...")
    if extra_ids:
        pairs = ranked_pairs(retriever, pqaa, extra_ids, "train_extra", args.top_k)
    elif test_ids:
        pairs = test_pairs(retriever, pqaa, test_ids)
    else:
        pairs = sample_pairs(retriever, pqaa, splits, random.Random(SEED), args.pairs)
    if args.limit:
        pairs = pairs[: args.limit]

    done = set()
    if os.path.exists(args.output):
        with open(args.output, "r", encoding="utf-8") as f:
            done = {(r["pubid"], r["doc_id"]) for r in map(json.loads, filter(str.strip, f))}
    todo = [p for p in pairs if (p["pubid"], p["doc_id"]) not in done]
    print(f"{len(done)} pairs already labelled, {len(todo)} to go "
          f"(~{len(todo) / args.batch_size * args.pace / 60:.0f} min)")

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    batches = [todo[i:i + args.batch_size] for i in range(0, len(todo), args.batch_size)]

    def run(batch):
        began = time.time()
        labelled = label_pairs(batch, client=client, model=model, batch_size=args.batch_size)
        time.sleep(max(0.0, args.pace - (time.time() - began)))
        return labelled

    from concurrent.futures import ThreadPoolExecutor
    done_count = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for labelled in pool.map(run, batches):
            with open(args.output, "a", encoding="utf-8") as f:
                for row in labelled:
                    f.write(json.dumps({**row, "label_source": f"llm:{model}"}, ensure_ascii=False) + "\n")
            done_count += len(labelled)
            print(f"  labelled {done_count}/{len(todo)}: {dict(Counter(r['llm_label'] for r in labelled))}")

    with open(args.output, "r", encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    print(f"\nDone: {len(rows)} labelled pairs in {args.output}")
    print("Label counts:", dict(Counter(r["llm_label"] for r in rows)))
    if extra_ids and not args.no_merge and not args.limit:
        merge_into_training(args.output)


if __name__ == "__main__":
    main()
