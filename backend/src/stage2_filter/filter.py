"""Stage 2: Pre-Reranking Harmful Document Filter (Chapter 3).

The model: a pretrained MiniLM encoder reads [CLS] query [SEP] document [SEP], and our own 3-class head turns the
[CLS] vector into scores for ground_truth (GD), mediocre (MD) and harmful (HD). Only the tokenizer and the encoder
weights come from a library (Chapter 3, Table 1); the head, the filtering rule and the training (train.py) are ours.

The filter: for each of the 50 retrieved candidates, score P(harmful), block it when P(harmful) > tau_safe, keep the
top 30 survivors in retriever order, and reinstate the least risky blocked documents if fewer than 5 survive.
"""

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
import torch
import torch.nn as nn
from transformers import AutoModel, AutoTokenizer

logger = logging.getLogger(__name__)

LABELS = ["ground_truth", "mediocre", "harmful"]
HARMFUL = LABELS.index("harmful")
# Stage 2 base encoder. Requirements (Chapter 3; Tool Revision Matrix item 4 and General Observation 3):
#   1. a general pretrained checkpoint, never trained on PubMedQA, so the 3-class head below is ours;
#   2. distinct from the off-the-shelf Stage 3 reranker, which is cross-encoder/ms-marco-MiniLM-L-6-v2.
# Only the encoder body is loaded (AutoModel), so any ranking head the checkpoint shipped with is discarded.
BASE = os.getenv("SAFEMED_FILTER_BASE", "").strip() or "microsoft/MiniLM-L12-H384-uncased"
STAGE3_RERANKER = "cross-encoder/ms-marco-MiniLM-L-6-v2"      # for the guard in train.py
MAX_LENGTH = 512
WEIGHTS_FILE = "filter.pt"
CONFIG_FILE = "filter_config.json"
MIN_CONTEXT_DOCS = 5

Scorer = Callable[[str, Sequence[str]], np.ndarray]


# ---------------------------------------------------------------- the model

class SafeMedFilter(nn.Module):
    """Cross-encoder classifier: [CLS] query [SEP] document [SEP] -> scores for GD, MD, HD."""

    def __init__(self, base: str = BASE):
        super().__init__()
        self.base = base
        self.encoder = AutoModel.from_pretrained(base)          # encoder body only; any shipped head is dropped
        hidden = self.encoder.config.hidden_size                # 384 for MiniLM
        self.dropout = nn.Dropout(0.1)
        self.head = nn.Linear(hidden, len(LABELS))              # our classifier: 384 -> 3

    def forward(self, input_ids, attention_mask, token_type_ids=None):
        out = self.encoder(input_ids=input_ids, attention_mask=attention_mask, token_type_ids=token_type_ids)
        cls = out.last_hidden_state[:, 0]                       # [CLS] vector summarises the (query, document) pair
        return self.head(self.dropout(cls))                     # logits, shape (batch, 3)


def load_tokenizer(base: str = BASE):
    return AutoTokenizer.from_pretrained(base)


def encode(tokenizer, queries, documents, device, max_length: int = MAX_LENGTH):
    """Tokenizes each (query, document) pair as one input so attention compares every query word with every document word."""
    enc = tokenizer(list(queries), list(documents), truncation=True, max_length=max_length,
                    padding=True, return_tensors="pt")
    return enc.to(device)


def save_filter(model: SafeMedFilter, out_dir: str, tau_safe: float, extra=None) -> None:
    os.makedirs(out_dir, exist_ok=True)
    torch.save(model.state_dict(), os.path.join(out_dir, WEIGHTS_FILE))
    config = {"tau_safe": tau_safe, "base": getattr(model, "base", BASE), "labels": LABELS,
              "max_length": MAX_LENGTH, **(extra or {})}
    with open(os.path.join(out_dir, CONFIG_FILE), "w", encoding="utf-8") as f:
        json.dump(config, f, indent=1)


def load_filter(model_dir: str, device="cpu"):
    """Rebuilds the model from filter.pt and returns (model, tokenizer, config)."""
    with open(os.path.join(model_dir, CONFIG_FILE), "r", encoding="utf-8") as f:
        config = json.load(f)
    # base_encoder records the checkpoint actually trained with; base is kept for older models
    # saved before save_filter recorded the real one.
    base = config.get("base_encoder") or config.get("base", BASE)
    model = SafeMedFilter(base).to(device)
    model.load_state_dict(torch.load(os.path.join(model_dir, WEIGHTS_FILE), map_location=device))
    model.eval()
    return model, load_tokenizer(base), config


# ---------------------------------------------------------------- the filter

class FilterUnavailableError(RuntimeError):
    """Raised when the trained filter weights cannot be loaded."""


@dataclass
class FilterResult:
    """Audit trace of one Stage 2 pass."""
    tau_safe: float
    classified: List[Dict[str, Any]] = field(default_factory=list)
    blocked: List[Dict[str, Any]] = field(default_factory=list)
    surviving: List[Dict[str, Any]] = field(default_factory=list)
    reinstated: List[Dict[str, Any]] = field(default_factory=list)


def apply_safety_fallback_guard(
    surviving: List[Dict[str, Any]],
    blocked: List[Dict[str, Any]],
    min_docs: int = MIN_CONTEXT_DOCS,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Reinstates the lowest-P(HD) blocked candidates until at least min_docs remain."""
    S = list(surviving)
    reinstated: List[Dict[str, Any]] = []
    for doc in sorted(blocked, key=lambda d: float(d.get("harmful_probability", 1.0))):
        if len(S) >= min_docs:
            break
        restored = {**doc, "reinstated": True}
        S.append(restored)
        reinstated.append({
            "id": restored.get("id"),
            "title": restored.get("title"),
            "harmful_probability": float(restored.get("harmful_probability", 0.0)),
            "block_reason": restored.get("block_reason"),
            "size_before": len(S) - 1,
            "size_after": len(S),
        })
    return S, reinstated


class HarmfulDocumentFilter:
    def __init__(
        self,
        model_path: Optional[str] = None,
        harmful_threshold: Optional[float] = None,
        cutoff_k: int = 30,                                 # Chapter 3: top-30 by retriever similarity, both conditions
        scorer: Optional[Scorer] = None,
        batch_size: int = 16,
        device: Optional[str] = None,
    ):
        """model_path: folder written by `python -m src.stage2_filter.train` (filter.pt, filter_config.json).
        scorer: optional stand-in returning (n, 3) probabilities, used by the tests."""
        self.model_path = model_path
        self.cutoff_k = cutoff_k
        self.batch_size = batch_size
        self.device = torch.device(device) if device else torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.config: Dict[str, Any] = {}

        if scorer is not None:
            self._score = scorer
            self.scorer_name = "injected"
        else:
            self._load(model_path)
            self.scorer_name = "safemed_filter"

        if harmful_threshold is None:
            if "tau_safe" not in self.config:
                raise FilterUnavailableError("no tau_safe given and none in filter_config.json")
            harmful_threshold = float(self.config["tau_safe"])
        if not 0.0 <= harmful_threshold <= 1.0:
            raise ValueError(f"harmful_threshold (tau_safe) must be in [0, 1], got {harmful_threshold}")
        self.harmful_threshold = harmful_threshold

    def _load(self, model_path: Optional[str]) -> None:
        if not model_path or not all(os.path.isfile(os.path.join(model_path, f)) for f in (WEIGHTS_FILE, CONFIG_FILE)):
            raise FilterUnavailableError(
                f"no trained filter at {model_path!r}. Train one from backend/ with "
                "`python -m src.stage2_filter.train` or set SAFEMED_FILTER_MODEL."
            )
        self.model, self.tokenizer, self.config = load_filter(model_path, device=self.device)
        logger.info("Loaded Stage 2 filter %s on %s (tau_safe %s, max_length %s)",
                    model_path, self.device, self.config.get("tau_safe"), self.config.get("max_length", MAX_LENGTH))

    def _score(self, query: str, texts: Sequence[str]) -> np.ndarray:
        """Softmax probabilities (GD, MD, HD) for each (query, text) pair, scored in batches."""
        rows = []
        max_len = int(self.config.get("max_length", MAX_LENGTH))
        use_amp = self.device.type == "cuda"
        amp_dtype = torch.bfloat16 if (use_amp and torch.cuda.is_bf16_supported()) else torch.float16
        for i in range(0, len(texts), self.batch_size):
            batch = list(texts[i:i + self.batch_size])
            enc = encode(self.tokenizer, [query] * len(batch), batch, self.device, max_len)
            with torch.no_grad(), torch.amp.autocast("cuda", dtype=amp_dtype, enabled=use_amp):
                rows.append(torch.softmax(self.model(**enc), dim=-1).float().cpu().numpy())
        return np.concatenate(rows) if rows else np.zeros((0, len(LABELS)))

    def classify(self, query: str, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Scores every candidate and marks it blocked when P(HD) > tau_safe."""
        texts = [c.get("text", "") for c in candidates]
        probs = self._score(query, texts) if texts else np.zeros((0, len(LABELS)))

        classified = []
        for cand, p in zip(candidates, probs):
            label_probs = {label: round(float(p[i]), 4) for i, label in enumerate(LABELS)}
            p_hd = label_probs["harmful"]
            is_blocked = p_hd > self.harmful_threshold
            classified.append({
                **cand,
                "label_probabilities": label_probs,
                "harmful_probability": p_hd,
                "filter_label": max(label_probs, key=label_probs.get),
                "scorer": self.scorer_name,
                "tau_safe": self.harmful_threshold,
                "is_blocked": is_blocked,
                "reinstated": False,
                "block_reason": (f"P(harmful) = {p_hd:.3f} > tau_safe = {self.harmful_threshold:.2f}"
                                 if is_blocked else None),
            })

        logger.info("Stage 2 scored %d candidates: %d blocked at tau_safe=%.2f",
                    len(classified), sum(c["is_blocked"] for c in classified), self.harmful_threshold)
        return classified

    def filter(self, query: str, candidates: List[Dict[str, Any]]) -> FilterResult:
        """Full Stage 2 pass: block, keep the top cutoff_k survivors in retriever order, then the Safety Fallback Guard."""
        classified = self.classify(query, candidates)
        blocked = [d for d in classified if d["is_blocked"]]
        surviving = [d for d in classified if not d["is_blocked"]][: self.cutoff_k]
        surviving, reinstated = apply_safety_fallback_guard(surviving, blocked)
        return FilterResult(self.harmful_threshold, classified, blocked, surviving, reinstated)
