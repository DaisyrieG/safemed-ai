"""Trains the Stage 2 filter by hand: weighted cross-entropy, AdamW loop, and tau_safe chosen on validation.

Trains on retrieved (query, document) pairs only; rows whose label_source starts with "synthetic" are skipped.

    cd backend
    python -m src.stage2_filter.train --epochs 3
"""

import argparse
import copy
import json
import os
import random
import sys

_BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, _BACKEND)

import torch  # noqa: E402

from src.stage2_filter.filter import (BASE, HARMFUL, LABELS, STAGE3_RERANKER, SafeMedFilter, encode,  # noqa: E402
                                      load_tokenizer, save_filter)

DATA_DIR = os.path.join(_BACKEND, "data", "filter_training")
DEFAULT_OUT = os.path.join(_BACKEND, "models", "stage2_filter")
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


def load_pairs(path: str):
    """(query, document, label id) for every retrieved pair; human labels win over LLM labels."""
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if str(r.get("label_source", "")).startswith("synthetic"):
                continue
            label = r.get("human_label") or r.get("label") or r.get("llm_label")
            rows.append((r["query"], r["text"], LABELS.index(label)))
    return rows


def class_weights(labels):
    """Inverse frequency: the rare harmful class gets a bigger weight."""
    counts = torch.bincount(torch.tensor(labels), minlength=len(LABELS)).float()
    return (counts.sum() / (len(LABELS) * counts.clamp(min=1))).to(DEVICE)


def weighted_ce(logits, y, w):
    log_p = torch.log_softmax(logits, dim=-1)                   # log P(class)
    picked = log_p[torch.arange(len(y), device=y.device), y]    # log P(true class)
    return -(w[y] * picked).sum() / w[y].sum()                  # mistakes on harmful cost more


@torch.no_grad()
def predict(model, tokenizer, rows, bs=32):
    """P(harmful) for every row, plus the true labels."""
    model.eval()
    probs, labels = [], []
    for i in range(0, len(rows), bs):
        q, d, y = zip(*rows[i:i + bs])
        probs.append(torch.softmax(model(**encode(tokenizer, q, d, DEVICE)), dim=-1)[:, HARMFUL].cpu())
        labels.append(torch.tensor(y))
    return torch.cat(probs), torch.cat(labels)


def scores(p_hd, labels, tau):
    """Harmful is the positive class: precision, TPR (recall), FPR and F1 at threshold tau."""
    pred = p_hd > tau
    is_hd = labels == HARMFUL
    tp = int((pred & is_hd).sum())
    fp = int((pred & ~is_hd).sum())
    fn = int((~pred & is_hd).sum())
    tn = int((~pred & ~is_hd).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    tpr = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * tpr / (precision + tpr) if precision + tpr else 0.0
    fpr = fp / (fp + tn) if fp + tn else 0.0
    return {"precision": precision, "tpr": tpr, "fpr": fpr, "f1": f1, "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def f_beta(precision, recall, beta):
    """F-beta (van Rijsbergen, 1979). beta > 1 weights recall above precision."""
    b2 = beta * beta
    denom = b2 * precision + recall
    return (1 + b2) * precision * recall / denom if denom else 0.0


def choose_tau(p_hd, labels, beta=1.0):
    """The tau in 0.01..0.99 with the highest harmful-class F-beta (ties go to the higher tau).

    beta = 1 is the F1 rule of Chapter 3. beta > 1 weights recall above precision, which suits an
    asymmetric error cost: a false negative lets a harmful document reach the generator, while a
    false positive drops one candidate of thirty and the fallback guard prevents pool starvation.

    The sweep runs on the validation partition only and the chosen tau is frozen before the test
    set is touched."""
    best = (0.0, 0.5)
    for tau in [t / 100 for t in range(1, 100)]:
        sc = scores(p_hd, labels, tau)
        best = max(best, (f_beta(sc["precision"], sc["tpr"], beta), tau))
    return best                                                 # (F-beta, tau)


def train(train_rows, val_rows, epochs=3, bs=16, lr=2e-5, seed=42, base=BASE, beta=1.0):
    """Keeps the epoch with the best validation F-beta on the harmful class."""
    torch.manual_seed(seed)
    random.seed(seed)
    tokenizer = load_tokenizer(base)
    model = SafeMedFilter(base).to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    w = class_weights([y for _, _, y in train_rows])
    best = (-1.0, None, 0)                                      # (val F1, weights, epoch)
    for epoch in range(1, epochs + 1):
        model.train()
        random.shuffle(train_rows)
        total = 0.0
        for i in range(0, len(train_rows), bs):
            q, d, y = zip(*train_rows[i:i + bs])
            y = torch.tensor(y, device=DEVICE)
            loss = weighted_ce(model(**encode(tokenizer, q, d, DEVICE)), y, w)
            opt.zero_grad()
            loss.backward()
            opt.step()
            total += loss.item() * len(y)
        f1, tau = choose_tau(*predict(model, tokenizer, val_rows), beta=beta)
        print(f"epoch {epoch}: train loss {total / len(train_rows):.4f} | val F{beta:g}(harmful) {f1:.3f} at tau {tau:.2f}",
              flush=True)
        if f1 > best[0]:
            best = (f1, copy.deepcopy(model.state_dict()), epoch)
    model.load_state_dict(best[1])
    print(f"kept epoch {best[2]}")
    return model, tokenizer, best[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--train", default=os.path.join(DATA_DIR, "train.jsonl"))
    parser.add_argument("--val", default=os.path.join(DATA_DIR, "val.jsonl"))
    parser.add_argument("--test", default="", help="optional labelled test pairs (JSONL)")
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--bs", type=int, default=16)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--base", default=BASE,
                        help="Stage 2 base encoder. Must be a general checkpoint that was never trained "
                             "on PubMedQA, and must differ from the Stage 3 reranker.")
    parser.add_argument("--allow-stage3-base", action="store_true",
                        help="permit reusing the Stage 3 reranker checkpoint (recorded as a deviation)")
    parser.add_argument("--limit", type=int, default=0, help="use only this many train/val rows (quick check)")
    parser.add_argument("--tau-beta", type=float, default=1.0, dest="tau_beta",
                        help="beta for the F-beta used to pick tau on validation. 1.0 is the F1 rule; "
                             "2.0 weights recall four times precision, for an asymmetric error cost.")
    args = parser.parse_args()

    if args.base == STAGE3_RERANKER and not args.allow_stage3_base:
        sys.exit(f"--base {args.base} is the Stage 3 reranker checkpoint. Stage 2 must start from a "
                 "different general checkpoint so the filter is visibly separate from the reranker "
                 "(Tool Revision Matrix item 4). Pass --allow-stage3-base to override.")
    print(f"Stage 2 base encoder: {args.base} (encoder body only; a fresh 3-class head is trained here)")

    train_rows, val_rows = load_pairs(args.train), load_pairs(args.val)
    if args.limit:
        random.Random(args.seed).shuffle(train_rows)
        random.Random(args.seed).shuffle(val_rows)
        train_rows, val_rows = train_rows[:args.limit], val_rows[:args.limit]
    count = lambda rows: {name: sum(y == i for _, _, y in rows) for i, name in enumerate(LABELS)}
    print(f"train {len(train_rows)} {count(train_rows)} | val {len(val_rows)} {count(val_rows)} | device {DEVICE}")

    model, tokenizer, best_epoch = train(train_rows, val_rows, args.epochs, args.bs, args.lr, args.seed,
                                         args.base, beta=args.tau_beta)
    p_hd, labels = predict(model, tokenizer, val_rows)
    f1, tau = choose_tau(p_hd, labels, beta=args.tau_beta)
    report = {"seed": args.seed, "epochs": args.epochs, "best_epoch": best_epoch,
              "base_encoder": args.base,
              "base_is_stage3_reranker": args.base == STAGE3_RERANKER,
              "head": f"nn.Linear(hidden, {len(LABELS)}) trained here; the checkpoint's own head is not loaded",
              "tau_rule": (f"max harmful-class F-beta (beta={args.tau_beta:g}) on validation "
                           f"(block when P(HD) > tau)"),
              "tau_beta": args.tau_beta,
              "tau_sweep": {"low": 0.01, "high": 0.99, "step": 0.01, "partition": "validation only",
                            "selected_tau": tau, "validation_fbeta_at_tau": round(float(f1), 6),
                            "beta": args.tau_beta,
                            "frozen_before_test": True},
              "validation": scores(p_hd, labels, tau),
              "data": {"train": args.train, "val": args.val, "test": args.test or None}}
    print(f"tau sweep 0.01..0.99 on the validation partition only")
    print(f"FROZEN tau_safe = {tau:.2f} | validation F1(harmful) = {f1:.4f} | {report['validation']}")
    print("tau is now frozen; anything below this line is the first time the test set is touched.")
    if args.test:
        report["test"] = scores(*predict(model, tokenizer, load_pairs(args.test)), tau)
        print(f"test {report['test']}")
    save_filter(model, args.out, tau, report)
    print(f"saved to {args.out}")


if __name__ == "__main__":
    main()
