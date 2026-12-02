"""Trains the Stage 2 filter by hand: weighted cross-entropy, AdamW loop, and tau_safe chosen on validation.

Trains on retrieved (query, document) pairs only; rows whose label_source starts with "synthetic" are skipped.

    cd backend
    python -m src.stage2_filter.train --epochs 3
"""

import argparse
import gc
import json
import math
import os
import random
import shutil
import sys
import time

_BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, _BACKEND)

import numpy as np  # noqa: E402
import torch  # noqa: E402
from transformers import get_linear_schedule_with_warmup  # noqa: E402

from src.stage2_filter.filter import (BASE, HARMFUL, LABELS, MAX_LENGTH, STAGE3_RERANKER, SafeMedFilter, encode,  # noqa: E402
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


def class_weights(labels, mode: str = "inverse"):
    """Class weights for cross-entropy: inverse frequency, sqrt-inverse, or uniform ('none')."""
    if mode == "none":
        return torch.ones(len(LABELS), dtype=torch.float32, device=DEVICE)
    counts = torch.bincount(torch.tensor(labels), minlength=len(LABELS)).float()
    inv = counts.sum() / (len(LABELS) * counts.clamp(min=1))
    if mode == "sqrt":
        inv = torch.sqrt(inv)
    return inv.to(DEVICE)


def weighted_ce(logits, y, w):
    log_p = torch.log_softmax(logits, dim=-1)                   # log P(class)
    picked = log_p[torch.arange(len(y), device=y.device), y]    # log P(true class)
    return -(w[y] * picked).sum() / w[y].sum()                  # mistakes on harmful cost more


def _amp_config():
    use_amp = DEVICE.type == "cuda"
    if not use_amp:
        return False, torch.float32, False
    use_bf16 = bool(torch.cuda.is_bf16_supported())
    return True, (torch.bfloat16 if use_bf16 else torch.float16), (not use_bf16)


def _rank_metrics(p_hd: torch.Tensor, labels: torch.Tensor):
    """AUROC and PR-AUC for the harmful class (pure numpy fallback if sklearn is unavailable)."""
    y = (labels == HARMFUL).cpu().numpy().astype(int)
    p = p_hd.cpu().numpy().astype(float)
    if y.sum() == 0 or y.sum() == len(y):
        return None, None
    try:
        from sklearn.metrics import average_precision_score, roc_auc_score
        return round(float(roc_auc_score(y, p)), 6), round(float(average_precision_score(y, p)), 6)
    except Exception:
        order = np.argsort(-p)
        y_sorted = y[order]
        tps = np.cumsum(y_sorted)
        fps = np.cumsum(1 - y_sorted)
        rec = tps / y.sum()
        prec = tps / np.arange(1, len(y) + 1)
        fpr = fps / (len(y) - y.sum())
        auroc = float(np.trapezoid(rec, fpr)) if hasattr(np, "trapezoid") else float(np.trapz(rec, fpr))
        pr_auc = float(np.sum(prec * y_sorted) / y.sum())
        return round(auroc, 6), round(pr_auc, 6)


@torch.no_grad()
def predict(model, tokenizer, rows, bs=32, max_length=MAX_LENGTH):
    """P(harmful) for every row, plus the true labels."""
    model.eval()
    use_amp, amp_dtype, _ = _amp_config()
    probs, labels = [], []
    for i in range(0, len(rows), bs):
        q, d, y = zip(*rows[i:i + bs])
        enc = encode(tokenizer, q, d, DEVICE, max_length=max_length)
        with torch.amp.autocast("cuda", dtype=amp_dtype, enabled=use_amp):
            logits = model(**enc)
        probs.append(torch.softmax(logits.float(), dim=-1)[:, HARMFUL].cpu())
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


def _make_length_bucketed_batches(rows, bs, rng):
    """Groups similar-length pairs into batches (reduces padding waste ~40% on 512-tok inputs) then shuffles batches."""
    pool_size = bs * 32
    shuffled = list(rows)
    rng.shuffle(shuffled)
    batches = []
    for start in range(0, len(shuffled), pool_size):
        chunk = shuffled[start:start + pool_size]
        chunk.sort(key=lambda r: len(r[0]) + len(r[1]))
        for j in range(0, len(chunk), bs):
            batches.append(chunk[j:j + bs])
    rng.shuffle(batches)
    return batches


def train(train_rows, val_rows, epochs=3, bs=16, lr=2e-5, seed=42, base=BASE, beta=1.0,
          max_length=MAX_LENGTH, grad_accum=1, class_weighting="inverse", warmup_ratio=0.1):
    """Keeps the epoch with the best validation F-beta on the harmful class (CPU snapshot to prevent GPU OOM)."""
    torch.manual_seed(seed)
    random.seed(seed)
    rng = random.Random(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
        torch.cuda.empty_cache()
    tokenizer = load_tokenizer(base)
    model = SafeMedFilter(base).to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    steps_per_epoch = max(1, math.ceil(math.ceil(len(train_rows) / bs) / max(1, grad_accum)))
    total_steps = max(1, steps_per_epoch * epochs)
    sched = get_linear_schedule_with_warmup(opt, int(total_steps * warmup_ratio), total_steps)
    w = class_weights([y for _, _, y in train_rows], mode=class_weighting)
    use_amp, amp_dtype, use_scaler = _amp_config()
    scaler = torch.amp.GradScaler("cuda", enabled=use_scaler)

    best = (-1.0, None, 0)                                      # (val F-beta, CPU state_dict, epoch)
    t_start = time.time()
    for epoch in range(1, epochs + 1):
        model.train()
        batches = _make_length_bucketed_batches(train_rows, bs, rng)
        total = 0.0
        seen = 0
        opt.zero_grad(set_to_none=True)
        n_batches = len(batches)
        ep_t0 = time.time()
        for step_idx, batch in enumerate(batches, 1):
            q, d, y = zip(*batch)
            y = torch.tensor(y, device=DEVICE)
            enc = encode(tokenizer, q, d, DEVICE, max_length=max_length)
            with torch.amp.autocast("cuda", dtype=amp_dtype, enabled=use_amp):
                loss = weighted_ce(model(**enc), y, w)
            total += loss.item() * len(y)
            seen += len(y)
            scaled_loss = loss / max(1, grad_accum)
            if use_scaler:
                scaler.scale(scaled_loss).backward()
            else:
                scaled_loss.backward()
            if step_idx % max(1, grad_accum) == 0 or step_idx == n_batches:
                if use_scaler:
                    scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                if use_scaler:
                    scaler.step(opt)
                    scaler.update()
                else:
                    opt.step()
                sched.step()
                opt.zero_grad(set_to_none=True)
            if step_idx % 250 == 0 or step_idx == n_batches:
                mins = (time.time() - ep_t0) / 60.0
                print(f"  [seed {seed} | ep {epoch}/{epochs} | batch {step_idx}/{n_batches} | "
                      f"loss {total / max(seen, 1):.4f} | {mins:.1f}m]", flush=True)
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        p_val, y_val = predict(model, tokenizer, val_rows, bs=bs, max_length=max_length)
        fb, tau = choose_tau(p_val, y_val, beta=beta)
        auroc, pr_auc = _rank_metrics(p_val, y_val)
        print(f"epoch {epoch}: train loss {total / len(train_rows):.4f} | "
              f"val F{beta:g}(harmful) {fb:.4f} at tau {tau:.2f} | AUROC {auroc} PR-AUC {pr_auc} "
              f"({(time.time() - t_start)/60:.1f}m elapsed)",
              flush=True)
        if fb > best[0]:
            best = (fb, {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}, epoch)
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    model.load_state_dict({k: v.to(DEVICE) for k, v in best[1].items()})
    del opt, sched, scaler
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    print(f"kept epoch {best[2]}", flush=True)
    return model, tokenizer, best[2]


def _run_one_seed(seed, train_rows, val_rows, args, out_dir):
    cfg_path = os.path.join(out_dir, "filter_config.json")
    wt_path = os.path.join(out_dir, "filter.pt")
    if os.path.isfile(cfg_path) and os.path.isfile(wt_path):
        with open(cfg_path, "r", encoding="utf-8") as f:
            rep = json.load(f)
        if rep.get("seed") == seed and "validation" in rep and "tau_sweep" in rep:
            print(f"[seed {seed}] already saved in {out_dir} (tau={rep.get('tau_safe')}, "
                  f"val F{args.tau_beta:g}={rep['validation'].get('fbeta', rep['validation'].get('f1'))}) — skipping",
                  flush=True)
            return rep

    model, tokenizer, best_epoch = train(
        train_rows, val_rows, epochs=args.epochs, bs=args.bs, lr=args.lr, seed=seed,
        base=args.base, beta=args.tau_beta, max_length=args.max_length,
        grad_accum=args.grad_accum, class_weighting=args.class_weighting,
    )
    p_hd, labels = predict(model, tokenizer, val_rows, bs=args.bs, max_length=args.max_length)
    fb, tau = choose_tau(p_hd, labels, beta=args.tau_beta)
    auroc, pr_auc = _rank_metrics(p_hd, labels)
    val_sc = scores(p_hd, labels, tau)
    val_sc["fbeta"] = round(float(fb), 6)
    val_sc["auroc"] = auroc
    val_sc["pr_auc"] = pr_auc
    report = {
        "seed": seed, "epochs": args.epochs, "best_epoch": best_epoch,
        "base_encoder": args.base,
        "base_is_stage3_reranker": args.base == STAGE3_RERANKER,
        "max_length": args.max_length,
        "grad_accum": args.grad_accum,
        "class_weighting": args.class_weighting,
        "head": f"nn.Linear(hidden, {len(LABELS)}) trained here; the checkpoint's own head is not loaded",
        "tau_rule": (f"max harmful-class F-beta (beta={args.tau_beta:g}) on validation "
                     f"(block when P(HD) > tau)"),
        "tau_beta": args.tau_beta,
        "tau_sweep": {"low": 0.01, "high": 0.99, "step": 0.01, "partition": "validation only",
                      "selected_tau": tau, "validation_fbeta_at_tau": round(float(fb), 6),
                      "beta": args.tau_beta,
                      "frozen_before_test": True},
        "validation": val_sc,
        "data": {"train": args.train, "val": args.val, "test": args.test or None},
    }
    print(f"[seed {seed}] tau sweep 0.01..0.99 on the validation partition only", flush=True)
    print(f"[seed {seed}] FROZEN tau_safe = {tau:.2f} | val F{args.tau_beta:g}(harmful) = {fb:.4f} | "
          f"AUROC = {auroc} | PR-AUC = {pr_auc} | {val_sc}", flush=True)
    print("tau is now frozen; anything below this line is the first time the test set is touched.", flush=True)
    if args.test:
        p_t, y_t = predict(model, tokenizer, load_pairs(args.test), bs=args.bs, max_length=args.max_length)
        test_sc = scores(p_t, y_t, tau)
        t_auroc, t_prauc = _rank_metrics(p_t, y_t)
        test_sc["auroc"], test_sc["pr_auc"] = t_auroc, t_prauc
        report["test"] = test_sc
        print(f"[seed {seed}] test {test_sc}", flush=True)
    save_filter(model, out_dir, tau, report)
    del model, tokenizer
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    print(f"[seed {seed}] saved to {out_dir}", flush=True)
    return report


def _mean_sd(vals):
    arr = np.asarray(vals, dtype=float)
    return {"mean": round(float(arr.mean()), 6), "sd": round(float(arr.std(ddof=1)) if len(arr) > 1 else 0.0, 6),
            "values": [round(float(v), 6) for v in arr]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--train", default=os.path.join(DATA_DIR, "train.jsonl"))
    parser.add_argument("--val", default=os.path.join(DATA_DIR, "val.jsonl"))
    parser.add_argument("--test", default="", help="optional labelled test pairs (JSONL)")
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--bs", type=int, default=16)
    parser.add_argument("--grad-accum", type=int, default=1, dest="grad_accum",
                        help="gradient accumulation steps (effective batch = bs * grad_accum)")
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--seeds", type=int, nargs="+", default=None,
                        help="train multiple seeds (e.g. --seeds 42 43 44), copy the best validation seed to --out, "
                             "and write seeds_summary.json")
    parser.add_argument("--max-length", type=int, default=MAX_LENGTH, dest="max_length",
                        help=f"tokenizer max_length (default {MAX_LENGTH})")
    parser.add_argument("--class-weighting", default="inverse", choices=("inverse", "sqrt", "none"),
                        dest="class_weighting",
                        help="cross-entropy class weighting strategy (default inverse)")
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
    print(f"Stage 2 base encoder: {args.base} (max_length={args.max_length}, class_weighting={args.class_weighting})")

    train_rows, val_rows = load_pairs(args.train), load_pairs(args.val)
    if args.limit:
        random.Random(args.seed).shuffle(train_rows)
        random.Random(args.seed).shuffle(val_rows)
        train_rows, val_rows = train_rows[:args.limit], val_rows[:args.limit]
    count = lambda rows: {name: sum(y == i for _, _, y in rows) for i, name in enumerate(LABELS)}
    print(f"train {len(train_rows)} {count(train_rows)} | val {len(val_rows)} {count(val_rows)} | device {DEVICE}")

    if not args.seeds:
        _run_one_seed(args.seed, train_rows, val_rows, args, args.out)
        return

    per_seed = []
    best_pair = None
    for seed in args.seeds:
        seed_dir = f"{args.out}_seed{seed}"
        rep = _run_one_seed(seed, list(train_rows), val_rows, args, seed_dir)
        val_fb = rep["validation"]["fbeta"]
        per_seed.append({
            "seed": seed, "dir": seed_dir, "tau_safe": rep["tau_sweep"]["selected_tau"],
            "val_tpr": rep["validation"]["tpr"], "val_fpr": rep["validation"]["fpr"],
            "val_precision": rep["validation"]["precision"], "val_f1": rep["validation"]["f1"],
            "val_fbeta": val_fb, "val_auroc": rep["validation"]["auroc"], "val_pr_auc": rep["validation"]["pr_auc"],
        })
        if best_pair is None or val_fb > best_pair[0]:
            best_pair = (val_fb, seed, seed_dir)

    best_fb, best_seed, best_dir = best_pair
    os.makedirs(args.out, exist_ok=True)
    for fname in ("filter.pt", "filter_config.json"):
        shutil.copy2(os.path.join(best_dir, fname), os.path.join(args.out, fname))

    summary = {
        "selection_rule": f"highest validation harmful-class F-beta (beta={args.tau_beta:g})",
        "selected_seed": best_seed,
        "selected_val_fbeta": best_fb,
        "per_seed": per_seed,
        "stability": {
            "validation": {
                "hd_recall_at_tau": _mean_sd([r["val_tpr"] for r in per_seed]),
                "fpr_at_tau": _mean_sd([r["val_fpr"] for r in per_seed]),
                "hd_f1_at_tau": _mean_sd([r["val_f1"] for r in per_seed]),
                "hd_fbeta_at_tau": _mean_sd([r["val_fbeta"] for r in per_seed]),
                "auroc": _mean_sd([r["val_auroc"] for r in per_seed if r["val_auroc"] is not None]),
            }
        },
    }
    with open(os.path.join(args.out, "seeds_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"\nBest seed by validation F{args.tau_beta:g}: seed {best_seed} ({best_fb:.4f}) -> copied to {args.out}")
    print(f"Wrote {os.path.join(args.out, 'seeds_summary.json')}")


if __name__ == "__main__":
    main()
