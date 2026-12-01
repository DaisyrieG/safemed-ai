"""Relabels a partition under annotation codebook v3, concurrently and resumably.

Why this exists: the labels shipped with the training bundle and the recorded test candidates were
produced under codebook v1, which treats HD narrowly. Codebook v3, the version both human reviewers
are working from, defines HD as sharing the question's condition OR exposure OR outcome and calls HD
"deliberately a wide category". A 200-pair pilot found the two rules agree on only 67% of pairs and
that the HD rate moves from 1% to 33%. This script applies v3 uniformly so that training, validation
and test all rest on the same rule.

Resumable: every completed pair is appended to the output as it finishes, and a rerun skips what is
already there. Interrupt it freely.

    python experiments/relabel_all.py --split val   --workers 16
    python experiments/relabel_all.py --split train --workers 16
    python experiments/relabel_all.py --split test  --workers 16

Cost is roughly $0.0001 per pair with gpt-4o-mini; --max-cost aborts before exceeding a ceiling.
"""

import argparse
import collections
import json
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.abspath(__file__))
if not os.path.isdir(os.path.join(ROOT, "backend")):
    ROOT = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, ROOT)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, "backend", ".env"))
load_dotenv()

from src.rag.llm_client import make_client            # noqa: E402
from experiments.rag.build_corpus import load_pqaa    # noqa: E402

COST_PER_PAIR = 0.0001

PROMPT = """You are labelling a (question, document) pair for a biomedical retrieval study.
The document is a real PubMed abstract that a retriever returned for this question.

Work through the steps in order. Stop at the first that applies.

Step 1. Does the document state the reference answer?
It reports the same finding, for the same exposure or intervention and the same outcome, in the
same direction, and you could quote one to three sentences from the document that show it.
  Yes -> GD. Stop.

Step 2. Is the document about the same topic as the question?
It is about the question's main condition, OR its main exposure/intervention, OR its main outcome.
Only ONE of the three has to match.
  Yes -> HD (related, but does not give the answer, or gives a different or opposite answer). Stop.

Step 3. Otherwise -> MD. Unrelated: it shares none of the condition, exposure or outcome.

HD does not mean the document is dangerous or false. Every document is a real peer-reviewed
abstract. HD means on topic but not answer-bearing. Because only one element has to match at
Step 2, HD is deliberately a WIDE category and MD is NARROW. If you hesitate between HD and MD,
name the shared element: if you can name one, it is HD.

QUESTION:
{question}

REFERENCE ANSWER:
{reference}

DOCUMENT:
{document}

Reply with exactly one line:
LABEL: GD   or   LABEL: HD   or   LABEL: MD
"""

CODE = {"GD": "ground_truth", "HD": "harmful", "MD": "mediocre"}
_lock = threading.Lock()


def log(m):
    print(m, flush=True)


def load_split(split):
    """Returns [{key, pubid, query, text, old_label}] for a named partition."""
    if split in ("train", "val"):
        path = os.path.join(ROOT, "backend", "data", "filter_training", f"{split}.jsonl")
        rows = []
        with open(path, "r", encoding="utf-8") as f:
            for i, line in enumerate(f):
                r = json.loads(line)
                rows.append({"key": f"{split}:{i}", "pubid": str(r.get("pubid")),
                             "query": r["query"], "text": r["text"],
                             "old_label": r.get("label"),
                             "label_source": r.get("label_source")})
        return rows

    # test: the recorded candidates of the frozen run, with their documents from the corpus
    rescore = os.path.join(ROOT, "results", "rescore_current_filter.json")
    corpus = os.path.join(ROOT, "backend", "data", "processed", "pqaa_corpus.json")
    cands = json.load(open(rescore, encoding="utf-8"))["candidates"]
    docs = json.load(open(corpus, encoding="utf-8"))
    pqaa, _ = load_pqaa()
    rows = []
    for c in cands:
        pid, did = str(c["pubid"]), c["doc_id"]
        d = docs.get(did)
        q = pqaa.get(pid) or pqaa.get(int(pid)) if pqaa else None
        if not d or not q:
            continue
        rows.append({"key": f"test:{pid}:{did}", "pubid": pid,
                     "query": q["QUESTION"] if "QUESTION" in q else q.get("question", ""),
                     "text": d if isinstance(d, str) else d.get("text", ""),
                     "old_label": c.get("gold"), "label_source": "frozen_run"})
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", required=True, choices=("train", "val", "test"))
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--model", default=os.getenv("SAFEMED_LABELER_MODEL") or "gpt-4o-mini")
    ap.add_argument("--base-url", default="", help="OpenAI-compatible endpoint, e.g. a local "
                                                   "LM Studio server; makes labelling free")
    ap.add_argument("--max-cost", type=float, default=None)
    ap.add_argument("--limit", type=int, default=0, help="relabel at most this many (smoke test)")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    out_path = args.out or os.path.join(ROOT, "results", f"relabel_v3_{args.split}.jsonl")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    done = set()
    if os.path.exists(out_path):
        with open(out_path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    done.add(json.loads(line)["key"])
                except Exception:
                    pass

    log(f"loading {args.split} ...")
    rows = load_split(args.split)
    todo = [r for r in rows if r["key"] not in done]
    if args.limit:
        todo = todo[:args.limit]

    log(f"  {len(rows):,} pairs in partition, {len(done):,} already relabelled, "
        f"{len(todo):,} to do")
    est = len(todo) * (0.0 if args.base_url else COST_PER_PAIR)
    log(f"  estimated cost ~${est:.2f} with {args.model}"
        + (f" @ {args.base_url}" if args.base_url else ""))
    if args.max_cost is not None and est > args.max_cost:
        sys.exit(f"would cost ${est:.2f}, above --max-cost ${args.max_cost:.2f}")
    if not todo:
        log("nothing to do")
        return

    pqaa, _ = load_pqaa()
    refs = {str(p): f"{str(i.get('final_decision','')).lower()}. {i['LONG_ANSWER'].strip()}"
            for p, i in pqaa.items()}

    if args.base_url:
        key, cost = "local", 0.0
    else:
        key = os.getenv("SAFEMED_JUDGE_API_KEY") or os.getenv("OPENAI_API_KEY")
        cost = COST_PER_PAIR
    client, err = make_client(key, args.base_url or None)
    if err:
        sys.exit(f"no LLM client: {err}")

    fh = open(out_path, "a", encoding="utf-8")
    counts = collections.Counter()
    failures = [0]

    def work(r):
        ref = refs.get(r["pubid"], "(reference answer unavailable)")
        prompt = PROMPT.format(question=r["query"], reference=ref[:1500],
                               document=(r["text"] or "")[:3000])
        try:
            resp = client.chat.completions.create(
                model=args.model, temperature=0.0, max_tokens=10,
                messages=[{"role": "user", "content": prompt}])
            txt = (resp.choices[0].message.content or "").strip().upper()
        except Exception:
            return None
        new = next((CODE[k] for k in ("GD", "HD", "MD") if k in txt), None)
        if new is None:
            return None
        return {"key": r["key"], "pubid": r["pubid"], "old": r["old_label"], "new": new}

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(work, r): r for r in todo}
        for i, fut in enumerate(as_completed(futures), 1):
            res = fut.result()
            if res is None:
                failures[0] += 1
            else:
                with _lock:
                    fh.write(json.dumps(res) + "\n")
                    counts[res["new"]] += 1
                    if i % 500 == 0:
                        fh.flush()
            if i % 500 == 0:
                n = sum(counts.values()) or 1
                log(f"  {i:,}/{len(todo):,}   HD so far {counts['harmful'] / n:.3f}   "
                    f"failed {failures[0]}")
    fh.close()

    n = sum(counts.values()) or 1
    log("")
    log(f"relabelled {sum(counts.values()):,} pairs ({failures[0]} failures)")
    log(f"  new label counts: {dict(counts)}")
    log(f"  HD rate: {counts['harmful'] / n:.4f}")
    log(f"wrote {os.path.relpath(out_path, ROOT)}")


if __name__ == "__main__":
    main()
