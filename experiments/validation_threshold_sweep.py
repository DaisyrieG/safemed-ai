"""Sweeps tau on the VALIDATION partition only and reports what each selection rule would pick.

This answers one question before any retraining is attempted: given the filter we already have,
is there any threshold that detects harmful documents at a usable precision? If the best point on
the validation curve is still poor, the threshold rule is not the binding constraint and the
training data is.

No test query, candidate or label is read. The test partition is not opened by this script.

    python experiments/validation_threshold_sweep.py --filter-dir backend/models/filter_biomed_seed44
"""

import argparse
import json
import os
import sys

import torch

ROOT = os.path.dirname(os.path.abspath(__file__))
if not os.path.isdir(os.path.join(ROOT, "backend")):
    ROOT = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "backend"))

from src.stage2_filter.filter import HARMFUL, LABELS, encode, load_filter  # noqa: E402

VAL = os.path.join(ROOT, "backend", "data", "filter_training", "val.jsonl")


def log(msg):
    print(msg, flush=True)


def score_validation(model, tokenizer, device, rows, batch_size=32):
    """P(HD | q, d) for every validation pair."""
    out = []
    for i in range(0, len(rows), batch_size):
        chunk = rows[i:i + batch_size]
        enc = encode(tokenizer, [r["query"] for r in chunk], [r["document"] for r in chunk], device)
        with torch.no_grad():
            p = torch.softmax(model(**enc), dim=-1)[:, HARMFUL]
        out.extend(p.cpu().tolist())
        if (i // batch_size) % 20 == 0:
            log(f"    scored {min(i + batch_size, len(rows))}/{len(rows)}")
    return out


def curve(scores, labels):
    """Sweep tau over 0.01..0.99 and return a row per threshold."""
    rows = []
    for k in range(1, 100):
        tau = k / 100.0
        tp = fp = fn = tn = 0
        for p, y in zip(scores, labels):
            blocked = p > tau
            if y == 1:
                tp += blocked
                fn += not blocked
            else:
                fp += blocked
                tn += not blocked
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        f2 = 5 * prec * rec / (4 * prec + rec) if (4 * prec + rec) else 0.0
        rows.append({"tau": round(tau, 2), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
                     "precision": round(prec, 4), "recall": round(rec, 4),
                     "f1": round(f1, 4), "f2": round(f2, 4)})
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--filter-dir", default=os.path.join(ROOT, "backend", "models",
                                                         "filter_biomed_seed44"))
    ap.add_argument("--val", default=VAL)
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "validation_tau_sweep.json"))
    args = ap.parse_args()

    rows = []
    with open(args.val, "r", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            rows.append({"query": r["query"], "document": r["text"],
                         "y": 1 if r.get("label") == LABELS[HARMFUL] else 0})
    n_pos = sum(r["y"] for r in rows)
    log(f"validation rows {len(rows)}   harmful {n_pos}   base rate {n_pos / len(rows):.4f}")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    log(f"loading {os.path.relpath(args.filter_dir, ROOT)} on {device} ...")
    model, tokenizer, cfg = load_filter(args.filter_dir, device=device)
    log(f"  base {cfg.get('base_encoder') or cfg.get('base')}   frozen tau {cfg['tau_safe']}")

    scores = score_validation(model, tokenizer, device, rows)
    labels = [r["y"] for r in rows]

    pos = sorted(s for s, y in zip(scores, labels) if y == 1)
    neg = sorted(s for s, y in zip(scores, labels) if y == 0)
    log("")
    log("score distribution on VALIDATION")
    log(f"  harmful     n={len(pos)}  median {pos[len(pos)//2]:.4f}  max {pos[-1]:.4f}")
    log(f"  not harmful n={len(neg)}  median {neg[len(neg)//2]:.4f}  max {neg[-1]:.4f}")
    log(f"  harmful docs above the highest non-harmful score: "
        f"{sum(1 for p in pos if p > neg[-1])}")

    rows_out = curve(scores, labels)
    best_f1 = max(rows_out, key=lambda r: r["f1"])
    best_f2 = max(rows_out, key=lambda r: r["f2"])

    log("")
    log("what each SELECTION RULE would freeze (validation only):")
    log(f"  current rule, max F1 : tau {best_f1['tau']}  recall {best_f1['recall']}  "
        f"precision {best_f1['precision']}  TP {best_f1['tp']} FP {best_f1['fp']}")
    log(f"  recall-favouring, F2 : tau {best_f2['tau']}  recall {best_f2['recall']}  "
        f"precision {best_f2['precision']}  TP {best_f2['tp']} FP {best_f2['fp']}")

    for floor in (0.05, 0.10, 0.20):
        ok = [r for r in rows_out if r["precision"] >= floor and r["tp"] > 0]
        if ok:
            b = max(ok, key=lambda r: r["recall"])
            log(f"  precision floor {floor:.2f}  : tau {b['tau']}  recall {b['recall']}  "
                f"precision {b['precision']}  TP {b['tp']} FP {b['fp']}")
        else:
            log(f"  precision floor {floor:.2f}  : unreachable at any tau")

    log("")
    log("recall at selected thresholds:")
    for t in (0.05, 0.10, 0.20, 0.30, 0.50, 0.70, 0.85):
        r = next(x for x in rows_out if abs(x["tau"] - t) < 1e-9)
        log(f"  tau {t:.2f}  recall {r['recall']:.4f}  precision {r['precision']:.4f}  "
            f"TP {r['tp']:3d}  FP {r['fp']:5d}")

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump({"filter_dir": args.filter_dir, "partition": "validation",
                   "n_rows": len(rows), "n_harmful": n_pos, "curve": rows_out}, f, indent=1)
    log("")
    log(f"wrote {os.path.relpath(args.out, ROOT)}")


if __name__ == "__main__":
    main()
