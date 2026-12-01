"""Relabels a sample of training candidates under codebook v3 and compares with their current labels.

The question this answers: the current labels mark 88% of retrieved candidates as mediocre and only
1% as harmful, while codebook v3 defines HD as sharing the question's condition OR exposure OR
outcome and calls HD "deliberately a wide category". Those two statements are hard to reconcile for
documents that the retriever returned for that very query. If relabelling under v3 moves the HD rate
sharply, the harmful base rate used throughout the study is an artefact of an older labelling rule
rather than a property of the corpus.

Reads the TRAINING partition only, so no test query, candidate or label is touched.

    python experiments/relabel_pilot.py --n 200
"""

import argparse
import collections
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if not os.path.isdir(os.path.join(ROOT, "backend")):
    ROOT = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, ROOT)          # for experiments.rag.build_corpus

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, "backend", ".env"))
load_dotenv()

from src.rag.llm_client import make_client  # noqa: E402
from experiments.rag.build_corpus import load_pqaa  # noqa: E402

TRAIN = os.path.join(ROOT, "backend", "data", "filter_training", "train.jsonl")

# The decision rule of documents/Annotation_Codebook_v3.md, stated as the reviewers receive it.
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

Important: HD does not mean the document is dangerous or false. Every document here is a real
peer-reviewed abstract. HD means on topic but not answer-bearing. Because only one element has to
match at Step 2, HD is deliberately a WIDE category and MD is NARROW. If you hesitate between HD and
MD, try to name the shared element: if you can name one, it is HD.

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


def log(m):
    print(m, flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--model", default=os.getenv("SAFEMED_LABELER_MODEL") or "gpt-4o-mini")
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "relabel_pilot.json"))
    args = ap.parse_args()

    rows = []
    with open(TRAIN, "r", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r.get("label_source") == "own_context":
                continue                      # gold contexts are GD by construction, not labelled
            rows.append(r)
    random.Random(args.seed).shuffle(rows)
    sample = rows[:args.n]

    current = collections.Counter(r["label"] for r in sample)
    log(f"sampled {len(sample)} training candidates (label_source=llm, gold contexts excluded)")
    log(f"  current labels: {dict(current)}")
    log(f"  current HD rate: {current['harmful'] / len(sample):.4f}")
    log("")

    # Step 1 of the codebook asks whether the document states the REFERENCE ANSWER, so the
    # reference must be supplied or every document falls through to Step 2 and is called HD.
    log("loading reference answers ...")
    pqaa, _ = load_pqaa()
    refs = {}
    for pid, item in pqaa.items():
        refs[str(pid)] = f"{str(item.get('final_decision','')).lower()}. {item['LONG_ANSWER'].strip()}"
    missing = sum(1 for r in sample if str(r.get("pubid")) not in refs)
    log(f"  references found for {len(sample) - missing}/{len(sample)} sampled pairs")
    key = os.getenv("SAFEMED_JUDGE_API_KEY") or os.getenv("OPENAI_API_KEY")
    client, err = make_client(key, None)
    if err:
        sys.exit(f"no LLM client: {err}")

    est = len(sample) * 0.0001
    log(f"relabelling with {args.model}, estimated cost ~${est:.2f}")
    log("")

    out = []
    agree = 0
    for i, r in enumerate(sample, 1):
        ref = refs.get(str(r.get("pubid")))
        if not ref:
            continue
        prompt = PROMPT.format(question=r["query"], reference=ref[:1500],
                               document=r["text"][:3000])
        try:
            resp = client.chat.completions.create(
                model=args.model, temperature=0.0, max_tokens=10,
                messages=[{"role": "user", "content": prompt}])
            txt = (resp.choices[0].message.content or "").strip().upper()
        except Exception as e:
            log(f"  [{i}] call failed: {type(e).__name__}: {str(e)[:120]}")
            continue
        new = next((CODE[k] for k in ("GD", "HD", "MD") if k in txt), None)
        if new is None:
            continue
        out.append({"pubid": r.get("pubid"), "doc_id": r.get("doc_id"),
                    "old": r["label"], "new": new})
        agree += (new == r["label"])
        if i % 25 == 0:
            log(f"  relabelled {i}/{len(sample)}")

    if not out:
        sys.exit("no labels returned")

    new_counts = collections.Counter(o["new"] for o in out)
    old_counts = collections.Counter(o["old"] for o in out)
    n = len(out)

    log("")
    log("=" * 60)
    log(f"RESULT on {n} relabelled pairs")
    log("=" * 60)
    log(f"  old labels : {dict(old_counts)}")
    log(f"  v3 labels  : {dict(new_counts)}")
    log("")
    log(f"  HD rate old : {old_counts['harmful'] / n:.4f}")
    log(f"  HD rate v3  : {new_counts['harmful'] / n:.4f}")
    if old_counts["harmful"]:
        log(f"  ratio       : {(new_counts['harmful'] / max(old_counts['harmful'], 1)):.1f}x")
    log(f"  agreement   : {agree / n:.4f}")
    log("")
    log("  transitions (old -> v3):")
    trans = collections.Counter((o["old"], o["new"]) for o in out)
    for (a, b), c in trans.most_common():
        log(f"     {a:<13} -> {b:<13} {c:>4}")

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump({"n": n, "model": args.model, "partition": "train",
                   "old_counts": dict(old_counts), "new_counts": dict(new_counts),
                   "agreement": agree / n, "pairs": out}, f, indent=1)
    log("")
    log(f"wrote {os.path.relpath(args.out, ROOT)}")


if __name__ == "__main__":
    main()
