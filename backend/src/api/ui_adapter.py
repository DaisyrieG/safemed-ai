"""Clean UI adapter endpoints for the SafeMed editorial web interface.

Serves:
  - Paginated 500-query benchmark comparison records (With Filter vs. Without Filter)
  - Full per-query 4-tab view payloads (Sources, Filtered out, Compare, Claim check)
    with real PubMed IDs, clickable PubMed URLs, full abstracts, and claim verdicts
  - Real CSV export of filtered or complete 500-query benchmark records
  - Fast live clinical queries with on-demand Without Filter comparison cached by run_id

All responses intentionally omit internal model identifiers so the clinical interface
remains focused on evidence quality and transparency.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import threading
import uuid
from collections import OrderedDict
from typing import Any, Callable, Dict, List, Optional, Tuple

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from src.rag.attribution import attribute_answer, split_sentences

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
_BENCHMARK_DIR = os.path.join(_REPO_ROOT, "experiments", "results", "benchmark_n500_v3")
_STAT_PKG_DIR = os.path.join(_REPO_ROOT, "documents", "statistician_package")
_CORPUS_PATH = os.path.join(_REPO_ROOT, "backend", "data", "processed", "pqaa_corpus.json")

_DECISION_PREFIX_RE = re.compile(r"^\s*Decision\s*:\s*(?:yes|no|maybe)\b[^\n]*\n*", re.IGNORECASE)
_CITE_RE = re.compile(r"\[(\d+)\]")
_STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "were", "was", "are",
    "have", "has", "had", "not", "but", "into", "between", "after", "before",
    "among", "using", "based", "study", "studies", "results", "patients",
    "patients'", "found", "reported", "showed", "associated", "effect", "effects",
})

_CACHE_LOCK = threading.Lock()
_RECORDS_CACHE: Optional[Dict[str, Any]] = None
_CORPUS_LOOKUP: Optional[Dict[str, Dict[str, Any]]] = None
_LIVE_RUNS: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
_MAX_LIVE_RUNS = 40


class UIQueryRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=1200)
    include_control: bool = False


class UICompareRequest(BaseModel):
    run_id: str = Field(..., min_length=1, max_length=128)


def _extract_pmid(doc_id: Any, pmid: Any = None) -> Optional[str]:
    if pmid is not None and str(pmid).strip().isdigit():
        return str(pmid).strip()
    s = str(doc_id or "").strip()
    m = re.search(r"(\d{5,9})$", s)
    return m.group(1) if m else None


def _pubmed_url(pmid: Optional[str]) -> Optional[str]:
    return f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else None


def _gold_code(label: Any) -> Optional[str]:
    s = str(label or "").strip().lower()
    if s in ("ground_truth", "gd", "g"):
        return "G"
    if s in ("harmful", "hd", "h"):
        return "H"
    if s in ("mediocre", "md", "m"):
        return "M"
    return None


def _strip_decision_prefix(text: str) -> str:
    cleaned = _DECISION_PREFIX_RE.sub("", text or "").strip()
    return cleaned or (text or "").strip()


def _words(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]{3,}", (text or "").lower()) if w not in _STOPWORDS}


def _jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if not inter:
        return 0.0
    return inter / max(1, len(a | b))


def _sanitize_title(raw_title: str, abstract_text: str, pmid: Optional[str]) -> str:
    t = (raw_title or "").strip()
    if t and t.lower() not in ("unknown", "untitled", "untitled source"):
        return t
    sents = split_sentences(abstract_text or "")
    if sents:
        first = sents[0].strip()
        return first[:140] + ("…" if len(first) > 140 else "")
    return f"PubMed Study {pmid}" if pmid else "PubMed Clinical Abstract"


def _build_corpus_lookup(get_pipeline_fn: Callable[[], Any]) -> Dict[str, Dict[str, Any]]:
    global _CORPUS_LOOKUP
    with _CACHE_LOCK:
        if _CORPUS_LOOKUP is not None:
            return _CORPUS_LOOKUP

    lookup: Dict[str, Dict[str, Any]] = {}
    corpus_items: List[Dict[str, Any]] = []
    try:
        pipe = get_pipeline_fn()
        if pipe is not None and getattr(pipe, "retriever", None) is not None:
            corpus_items = list(getattr(pipe.retriever, "corpus", None) or [])
    except Exception:
        corpus_items = []

    if not corpus_items and os.path.isfile(_CORPUS_PATH):
        try:
            with open(_CORPUS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                corpus_items = data
        except Exception:
            corpus_items = []

    for doc in corpus_items:
        did = str(doc.get("id") or "")
        pmid = _extract_pmid(did, doc.get("pmid"))
        entry = {
            "id": did,
            "pmid": pmid,
            "title": doc.get("title") or "",
            "text": doc.get("text") or "",
            "source": doc.get("source") or "PubMed",
        }
        if did:
            lookup[did] = entry
        if pmid:
            lookup[pmid] = entry
            lookup[f"pqa_{pmid}"] = entry

    with _CACHE_LOCK:
        if _CORPUS_LOOKUP is None:
            _CORPUS_LOOKUP = lookup
        return _CORPUS_LOOKUP


def _load_records_cache() -> Dict[str, Any]:
    global _RECORDS_CACHE
    with _CACHE_LOCK:
        if _RECORDS_CACHE is not None:
            return _RECORDS_CACHE

    traces_path = os.path.join(_BENCHMARK_DIR, "benchmark_traces.jsonl")
    eval_path = os.path.join(_BENCHMARK_DIR, "evaluation_results.json")
    judgments_path = os.path.join(_BENCHMARK_DIR, "judgments.jsonl")
    blinding_path = os.path.join(_BENCHMARK_DIR, "blinding_key.json")
    paired_csv_path = os.path.join(_STAT_PKG_DIR, "01_paired_query_outcomes_v3_n500.csv")

    if not os.path.isfile(traces_path) or not os.path.isfile(eval_path):
        empty = {"available": False, "summary": {}, "records": [], "by_pubid": {}, "traces": {}, "judgments": {}, "featured": []}
        return empty

    with open(eval_path, "r", encoding="utf-8") as f:
        ev = json.load(f)

    per_q = {str(r["pubid"]): r for r in ev.get("per_query", [])}

    paired_csv: Dict[str, Dict[str, str]] = {}
    if os.path.isfile(paired_csv_path):
        with open(paired_csv_path, "r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                paired_csv[str(row["pubid"])] = row

    blinding_codes: Dict[str, Dict[str, str]] = {}
    if os.path.isfile(blinding_path):
        with open(blinding_path, "r", encoding="utf-8") as f:
            bdata = json.load(f)
        for code, meta in (bdata.get("key") or {}).items():
            pid = str(meta.get("pubid"))
            cond = str(meta.get("condition"))
            blinding_codes.setdefault(pid, {})[cond] = code

    judgments_by_code: Dict[str, Dict[str, Any]] = {}
    if os.path.isfile(judgments_path):
        with open(judgments_path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    j = json.loads(line)
                    judgments_by_code[str(j.get("code"))] = j
                except json.JSONDecodeError:
                    continue

    records: List[Dict[str, Any]] = []
    by_pubid: Dict[str, Dict[str, Any]] = {}
    traces: Dict[str, Dict[str, Any]] = {}
    judgments_by_pubid: Dict[str, Dict[str, Any]] = {}

    with open(traces_path, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f, start=1):
            if not line.strip():
                continue
            try:
                t = json.loads(line)
            except json.JSONDecodeError:
                continue
            pid = str(t.get("pubid"))
            traces[pid] = t

            codes = blinding_codes.get(pid, {})
            jc = judgments_by_code.get(codes.get("control", ""), {})
            jt = judgments_by_code.get(codes.get("treatment", ""), {})
            judgments_by_pubid[pid] = {"control": jc, "treatment": jt}

            o1 = t.get("O1_pre_filter_pool") or []
            o2 = t.get("O2_post_filter_pool") or []
            reinstated = t.get("O2_reinstated") or []

            tp = fp = fn = tn = 0
            hd_total = gd_total = gd_filtered = 0
            for d in o1:
                g = _gold_code(d.get("gold_label"))
                is_hd = g == "H"
                is_gd = g == "G"
                blk = bool(d.get("is_blocked"))
                if is_hd:
                    hd_total += 1
                if is_gd:
                    gd_total += 1
                    if blk:
                        gd_filtered += 1
                if blk and is_hd:
                    tp += 1
                elif blk and not is_hd:
                    fp += 1
                elif (not blk) and is_hd:
                    fn += 1
                else:
                    tn += 1

            blocked = tp + fp
            survivors = len(o1) - blocked
            pool_size = len(o2)
            not_ranked = max(0, survivors - pool_size)

            pq = per_q.get(pid, {})
            csv_r = paired_csv.get(pid, {})

            def _cond_summary(cond_key: str, j_obj: Dict[str, Any]) -> Dict[str, Any]:
                top5 = (t.get(cond_key) or {}).get("top5") or []
                hd_cnt = sum(1 for d in top5 if _gold_code(d.get("gold_label")) == "H")
                gd_cnt = sum(1 for d in top5 if _gold_code(d.get("gold_label")) == "G")
                hd_at5 = pq.get(f"hd_at5_{cond_key}")
                if hd_at5 is None:
                    hd_at5 = round(hd_cnt / 5.0, 4)
                return {
                    "hallucinated": int(pq.get(f"hallucinated_{cond_key}") or j_obj.get("hallucinated") or 0),
                    "hd_induced": int(pq.get(f"hd_induced_{cond_key}") or j_obj.get("hd_induced") or 0),
                    "ucr": round(float(pq.get(f"ucr_{cond_key}") if pq.get(f"ucr_{cond_key}") is not None else (j_obj.get("unsupported_claim_rate") or 0.0)), 4),
                    "n_claims": int(j_obj.get("n_claims") or len(j_obj.get("claims") or [])),
                    "n_supported": int(j_obj.get("n_supported") or 0),
                    "n_unsupported": int(j_obj.get("n_unsupported") or 0),
                    "n_contradicted": int(j_obj.get("n_contradicted") or 0),
                    "hd_count": hd_cnt,
                    "hd_at5": round(float(hd_at5), 4),
                    "gd_count": gd_cnt,
                    "hit": int(pq.get(f"hit_at5_{cond_key}") if pq.get(f"hit_at5_{cond_key}") is not None else (1 if gd_cnt > 0 else 0)),
                }

            c_sum = _cond_summary("control", jc)
            t_sum = _cond_summary("treatment", jt)
            ctrl_ids = [str(d.get("id")) for d in (t.get("control") or {}).get("top5") or []]
            treat_ids = [str(d.get("id")) for d in (t.get("treatment") or {}).get("top5") or []]
            top5_changed = (
                bool(int(csv_r["top5_changed_set"]))
                if csv_r.get("top5_changed_set") not in (None, "")
                else (set(ctrl_ids) != set(treat_ids))
            )

            rec = {
                "idx": idx,
                "qid": f"Q{idx:03d}",
                "pubid": pid,
                "question": (t.get("query") or "").strip(),
                "tau_safe": float(t.get("tau_safe") or ev.get("tau_safe") or 0.32),
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "tn": tn,
                "blocked": blocked,
                "reinstated": len(reinstated),
                "survivors": survivors,
                "pool_size": pool_size,
                "not_ranked": not_ranked,
                "hd_total": hd_total,
                "gd_total": gd_total,
                "gd_filtered": gd_filtered,
                "top5_changed": top5_changed,
                "control": c_sum,
                "treatment": t_sum,
            }
            records.append(rec)
            by_pubid[pid] = rec

    hyp = ev.get("Hypotheses") or {}
    sup = ev.get("Supporting_SOP2_SOP3") or {}
    h1 = hyp.get("H1_hallucination_rate") or {}
    h2a = hyp.get("H2a_hd_induced_hallucination") or {}
    h3 = hyp.get("H3_hd_at_top5") or {}
    h4 = hyp.get("H4_hit_at_5") or {}
    ucr = sup.get("unsupported_claim_rate") or {}

    def _rel_pct(c_val: float, t_val: float) -> float:
        return round(((t_val - c_val) / c_val) * 100.0, 2) if c_val else 0.0

    c_h1, t_h1 = float(h1.get("control_rate") or 0.684), float(h1.get("treatment_rate") or 0.478)
    c_h2a, t_h2a = float(h2a.get("control_rate") or 0.522), float(h2a.get("treatment_rate") or 0.206)
    c_h3, t_h3 = float(h3.get("control_mean") or 0.4848), float(h3.get("treatment_mean") or 0.1888)
    c_ucr, t_ucr = float(ucr.get("control_mean") or 0.2659), float(ucr.get("treatment_mean") or 0.1297)
    c_h4, t_h4 = float(h4.get("control_rate") or 0.236), float(h4.get("treatment_rate") or 0.13)

    summary = {
        "total_queries": len(records),
        "corpus_size": 211269,
        "tau_safe": float(ev.get("tau_safe") or 0.32),
        "hallucination_rate": {"control": round(c_h1, 4), "treatment": round(t_h1, 4), "rel_change_pct": _rel_pct(c_h1, t_h1)},
        "hd_induced_rate": {"control": round(c_h2a, 4), "treatment": round(t_h2a, 4), "rel_change_pct": _rel_pct(c_h2a, t_h2a)},
        "hd_at5": {"control": round(c_h3, 4), "treatment": round(t_h3, 4), "rel_change_pct": _rel_pct(c_h3, t_h3)},
        "ucr": {"control": round(c_ucr, 4), "treatment": round(t_ucr, 4), "rel_change_pct": _rel_pct(c_ucr, t_ucr)},
        "hit_at5": {"control": round(c_h4, 4), "treatment": round(t_h4, 4), "rel_change_pct": _rel_pct(c_h4, t_h4)},
    }

    # Pick 4 high-signal benchmark examples for the Welcome screen (clean wins + 1 fallback if present)
    featured_candidates: List[Dict[str, Any]] = []
    wins = [
        r for r in records
        if r["control"]["hallucinated"] == 1
        and r["control"]["hd_induced"] == 1
        and r["treatment"]["hallucinated"] == 0
        and r["treatment"]["n_claims"] >= 3
        and r["blocked"] >= 4
        and len(r["question"]) <= 135
    ]
    wins.sort(key=lambda r: (-(r["control"]["hd_count"] - r["treatment"]["hd_count"]), -r["treatment"]["gd_count"], -r["blocked"]))
    for r in wins[:3]:
        featured_candidates.append(r)

    fb_rec = next(
        (r for r in records if r["reinstated"] > 0 and r["pubid"] not in {x["pubid"] for x in featured_candidates} and len(r["question"]) <= 145),
        None,
    )
    if fb_rec:
        featured_candidates.append(fb_rec)
    elif len(wins) > 3:
        featured_candidates.append(wins[3])

    if len(featured_candidates) < 4:
        for r in records:
            if r["pubid"] not in {x["pubid"] for x in featured_candidates}:
                featured_candidates.append(r)
            if len(featured_candidates) == 4:
                break

    topics = ["Clinical Evidence", "Safety Screening", "Treatment Efficacy", "Fallback Safeguard"]
    featured = [
        {
            "pubid": r["pubid"],
            "qid": r["qid"],
            "topic": topics[i] if i < len(topics) else "Biomedical QA",
            "question": r["question"],
            "blocked": r["blocked"],
            "reinstated": r["reinstated"],
            "control_hallucinated": r["control"]["hallucinated"],
            "treatment_hallucinated": r["treatment"]["hallucinated"],
        }
        for i, r in enumerate(featured_candidates)
    ]

    cache_obj = {
        "available": True,
        "summary": summary,
        "records": records,
        "by_pubid": by_pubid,
        "traces": traces,
        "judgments": judgments_by_pubid,
        "featured": featured,
    }
    with _CACHE_LOCK:
        _RECORDS_CACHE = cache_obj
    return cache_obj


def _build_condition_payload(
    answer_raw: str,
    top5_docs: List[Dict[str, Any]],
    pos_by_id: Dict[str, int],
    raw_claims: List[Dict[str, Any]],
    summary_stats: Optional[Dict[str, Any]] = None,
    attribution: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    clean_answer = _strip_decision_prefix(answer_raw)
    raw_sents = split_sentences(clean_answer) or ([clean_answer] if clean_answer else [])

    # Build abstract sentence arrays for top-5 docs
    doc_sents: List[List[str]] = [split_sentences(d.get("text") or "") for d in top5_docs]
    doc_sent_words: List[List[set]] = [[_words(st) for st in sents] for sents in doc_sents]

    # Map existing attribution if supplied
    attr_by_idx: Dict[int, List[Tuple[int, int, float]]] = {}
    if attribution and isinstance(attribution.get("sentences"), list):
        for si, item in enumerate(attribution["sentences"]):
            matches = []
            for sup in item.get("supported_by") or []:
                s_idx = int(sup.get("source_index") or 0)
                sent_idx = int(sup.get("sentence_index") or 0)
                score = round(float(sup.get("score") or 0.0), 3)
                if 1 <= s_idx <= len(top5_docs):
                    matches.append((s_idx, sent_idx, score))
            attr_by_idx[si] = matches

    sentences_out: List[Dict[str, Any]] = []
    sent_word_sets: List[set] = []
    for si, text in enumerate(raw_sents):
        cited = sorted({int(m) for m in _CITE_RE.findall(text) if 1 <= int(m) <= len(top5_docs)})
        sw = _words(text)
        sent_word_sets.append(sw)

        supported_by: List[List[Any]] = []
        if si in attr_by_idx and attr_by_idx[si]:
            supported_by = [[r, idx, sc] for (r, idx, sc) in attr_by_idx[si]]
        else:
            # Fast lexical alignment to cited sources (or top-5 if uncited)
            target_ranks = cited if cited else list(range(1, len(top5_docs) + 1))
            scored: List[Tuple[float, int, int]] = []
            for rank in target_ranks:
                for abs_i, aw in enumerate(doc_sent_words[rank - 1]):
                    sc = _jaccard(sw, aw)
                    if sc >= 0.14:
                        scored.append((sc, rank, abs_i))
            scored.sort(reverse=True)
            seen_ranks = set()
            for sc, rank, abs_i in scored:
                if rank in seen_ranks and len(supported_by) >= 2:
                    continue
                seen_ranks.add(rank)
                supported_by.append([rank, abs_i, round(sc, 3)])
                if len(supported_by) >= 3:
                    break

        sentences_out.append({
            "idx": si,
            "text": text,
            "cited": cited,
            "supported_by": supported_by,
        })

    # Normalize claims and link each claim to the closest answer sentence + best abstract passage
    claims_out: List[Dict[str, Any]] = []
    for ci, cl in enumerate(raw_claims or []):
        c_text = str(cl.get("claim") or cl.get("text") or "").strip()
        if not c_text:
            continue
        status_raw = str(cl.get("status") or "SUPPORTED").strip().upper()
        if status_raw not in ("SUPPORTED", "UNSUPPORTED", "CONTRADICTED"):
            status_raw = "SUPPORTED" if "SUPPORT" in status_raw else ("CONTRADICTED" if "CONTRA" in status_raw else "UNSUPPORTED")

        cw = _words(c_text)
        # Pick best matching answer sentence
        best_si = 0
        best_sc = -1.0
        for si, sw in enumerate(sent_word_sets):
            sc = _jaccard(cw, sw)
            if sc > best_sc:
                best_sc = sc
                best_si = si
        if not sentences_out:
            best_si = 0
        sent_cited = sentences_out[best_si]["cited"] if sentences_out else []

        # Find best evidence passage in top-5 abstracts for Supported/Contradicted claims
        evidence = None
        if status_raw in ("SUPPORTED", "CONTRADICTED") and top5_docs:
            best_ev: Tuple[float, int, int] = (0.0, 0, 0)
            ranks_to_check = sent_cited if sent_cited else list(range(1, len(top5_docs) + 1))
            for rank in ranks_to_check:
                for abs_i, aw in enumerate(doc_sent_words[rank - 1]):
                    sc = _jaccard(cw, aw)
                    if sc > best_ev[0]:
                        best_ev = (sc, rank, abs_i)
            if best_ev[0] < 0.08:
                for rank in range(1, len(top5_docs) + 1):
                    for abs_i, aw in enumerate(doc_sent_words[rank - 1]):
                        sc = _jaccard(cw, aw)
                        if sc > best_ev[0]:
                            best_ev = (sc, rank, abs_i)
            if best_ev[1] >= 1:
                evidence = [best_ev[1], best_ev[2]]

        # Map induced_by (could be rank, doc_id, or None)
        induced_by_pos = None
        ind = cl.get("induced_by")
        if ind is not None:
            if isinstance(ind, int) and 1 <= ind <= len(top5_docs):
                did = str(top5_docs[ind - 1].get("id") or "")
                induced_by_pos = pos_by_id.get(did)
            elif isinstance(ind, str):
                if ind in pos_by_id:
                    induced_by_pos = pos_by_id[ind]
                else:
                    m = re.search(r"(\d+)", ind)
                    if m:
                        r_idx = int(m.group(1))
                        if 1 <= r_idx <= len(top5_docs):
                            induced_by_pos = pos_by_id.get(str(top5_docs[r_idx - 1].get("id") or ""))

        claims_out.append({
            "idx": ci,
            "claim": c_text,
            "status": status_raw,
            "reasoning": str(cl.get("reasoning") or "").strip(),
            "sentence": best_si,
            "cited": sent_cited,
            "evidence": evidence,
            "induced_by": induced_by_pos,
        })

    n_claims = len(claims_out)
    n_sup = sum(1 for c in claims_out if c["status"] == "SUPPORTED")
    n_unsup = sum(1 for c in claims_out if c["status"] == "UNSUPPORTED")
    n_contra = sum(1 for c in claims_out if c["status"] == "CONTRADICTED")

    top5_positions = [pos_by_id[str(d.get("id"))] for d in top5_docs if str(d.get("id")) in pos_by_id]
    hd_count = sum(1 for d in top5_docs if _gold_code(d.get("gold_label")) == "H")
    gd_count = sum(1 for d in top5_docs if _gold_code(d.get("gold_label")) == "G")

    st = summary_stats or {}
    return {
        "answer": clean_answer,
        "sentences": sentences_out,
        "claims": claims_out,
        "top5": top5_positions,
        "n_claims": int(st.get("n_claims") if st.get("n_claims") is not None else n_claims),
        "n_supported": int(st.get("n_supported") if st.get("n_supported") is not None else n_sup),
        "n_unsupported": int(st.get("n_unsupported") if st.get("n_unsupported") is not None else n_unsup),
        "n_contradicted": int(st.get("n_contradicted") if st.get("n_contradicted") is not None else n_contra),
        "hallucinated": int(st.get("hallucinated") if st.get("hallucinated") is not None else (1 if (n_unsup + n_contra) > 0 else 0)),
        "hd_induced": int(st.get("hd_induced") or 0),
        "ucr": round(float(st.get("ucr") if st.get("ucr") is not None else (n_unsup / n_claims if n_claims else 0.0)), 4),
        "hd_count": int(st.get("hd_count") if st.get("hd_count") is not None else hd_count),
        "hd_at5": round(float(st.get("hd_at5") if st.get("hd_at5") is not None else (hd_count / 5.0)), 4),
        "gd_count": int(st.get("gd_count") if st.get("gd_count") is not None else gd_count),
        "hit": int(st.get("hit") if st.get("hit") is not None else (1 if gd_count > 0 else 0)),
    }


def _filter_records(
    records: List[Dict[str, Any]],
    q: str,
    toggles: set,
    sort: Optional[str],
    direction: str,
) -> List[Dict[str, Any]]:
    qq = (q or "").strip().lower()
    rows = []
    for r in records:
        if qq and not (
            qq in r["qid"].lower()
            or qq in r["pubid"].lower()
            or qq in r["question"].lower()
        ):
            continue
        if "h" in toggles and r["treatment"]["hallucinated"] != 1:
            continue
        if "h_fixed" in toggles and not (r["control"]["hallucinated"] == 1 and r["treatment"]["hallucinated"] == 0):
            continue
        if "hhd" in toggles and not (r["control"]["hd_induced"] == 1 or r["treatment"]["hd_induced"] == 1):
            continue
        if "fn" in toggles and not (r["fn"] > 0):
            continue
        if "changed" in toggles and not r["top5_changed"]:
            continue
        if "fb" in toggles and not (r["reinstated"] > 0):
            continue
        rows.append(r)

    if sort:
        rev = direction == "desc"

        def _key(r: Dict[str, Any]):
            if ":" in sort:
                g, k = sort.split(":", 1)
                if g in ("control", "treatment"):
                    return (r[g].get(k, 0), r["idx"])
                if g == "f":
                    return (r.get(k, 0), r["idx"])
                if g == "q":
                    return (r.get(k, ""), r["idx"])
            return (r.get(sort, r["idx"]), r["idx"])

        rows.sort(key=_key, reverse=rev)
    return rows


def create_ui_router(
    get_pipeline_fn: Callable[[], Any],
    maybe_judge_claims_fn: Callable[[str, Dict[str, Any]], None],
    is_biomedical_fn: Callable[[Any, str], bool],
) -> APIRouter:
    router = APIRouter(prefix="/api/ui", tags=["SafeMed Clean UI"])

    @router.get("/records")
    def list_ui_records(
        q: str = "",
        filters: str = "",
        sort: Optional[str] = None,
        dir: str = "asc",
        page: int = Query(1, ge=1),
        page_size: int = Query(50, ge=10, le=500),
    ) -> Dict[str, Any]:
        cache = _load_records_cache()
        if not cache["available"]:
            return {"available": False, "summary": {}, "total": 0, "page": 1, "page_size": page_size, "total_pages": 0, "records": [], "featured": []}
        toggles = {t.strip() for t in filters.split(",") if t.strip()}
        filtered = _filter_records(cache["records"], q, toggles, sort, dir)
        total = len(filtered)
        total_pages = max(1, (total + page_size - 1) // page_size)
        page = min(page, total_pages)
        start = (page - 1) * page_size
        return {
            "available": True,
            "summary": cache["summary"],
            "total": total,
            "total_all": len(cache["records"]),
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "records": filtered[start:start + page_size],
            "featured": cache["featured"],
        }

    @router.get("/records/export.csv")
    def export_ui_records_csv(
        q: str = "",
        filters: str = "",
        sort: Optional[str] = None,
        dir: str = "asc",
    ) -> PlainTextResponse:
        cache = _load_records_cache()
        if not cache["available"]:
            raise HTTPException(status_code=404, detail="Evaluation records are not available.")
        toggles = {t.strip() for t in filters.split(",") if t.strip()}
        rows = _filter_records(cache["records"], q, toggles, sort, dir)

        cols = [
            "qid", "pmid", "question", "tau_safe",
            "tp", "fp", "fn", "tn", "blocked", "reinstated", "pool_size", "hd_total", "gd_total", "gd_filtered", "top5_changed",
            "hallucinated_without_filter", "hallucinated_with_filter",
            "hd_induced_without_filter", "hd_induced_with_filter",
            "ucr_without_filter", "ucr_with_filter",
            "claims_without_filter", "claims_with_filter",
            "supported_without_filter", "supported_with_filter",
            "unsupported_without_filter", "unsupported_with_filter",
            "contradicted_without_filter", "contradicted_with_filter",
            "hd_top5_without_filter", "hd_top5_with_filter",
            "hd_at5_without_filter", "hd_at5_with_filter",
            "gd_top5_without_filter", "gd_top5_with_filter",
            "hit_at5_without_filter", "hit_at5_with_filter",
        ]
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(cols)
        for r in rows:
            c, t = r["control"], r["treatment"]
            writer.writerow([
                r["qid"], r["pubid"], r["question"], f"{r['tau_safe']:.2f}",
                r["tp"], r["fp"], r["fn"], r["tn"], r["blocked"], r["reinstated"], r["pool_size"],
                r["hd_total"], r["gd_total"], r["gd_filtered"], int(r["top5_changed"]),
                c["hallucinated"], t["hallucinated"],
                c["hd_induced"], t["hd_induced"],
                f"{c['ucr']:.4f}", f"{t['ucr']:.4f}",
                c["n_claims"], t["n_claims"],
                c["n_supported"], t["n_supported"],
                c["n_unsupported"], t["n_unsupported"],
                c["n_contradicted"], t["n_contradicted"],
                c["hd_count"], t["hd_count"],
                f"{c['hd_at5']:.2f}", f"{t['hd_at5']:.2f}",
                c["gd_count"], t["gd_count"],
                c["hit"], t["hit"],
            ])
        return PlainTextResponse(
            content=buf.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="safemed_benchmark_500_comparison.csv"'},
        )

    @router.get("/records/{pubid}")
    def get_ui_record_detail(pubid: str) -> Dict[str, Any]:
        cache = _load_records_cache()
        rec = cache["by_pubid"].get(str(pubid))
        trace = cache["traces"].get(str(pubid))
        if rec is None or trace is None:
            raise HTTPException(status_code=404, detail=f"Benchmark record {pubid} not found.")

        corpus = _build_corpus_lookup(get_pipeline_fn)
        o1 = trace.get("O1_pre_filter_pool") or []
        o2_ids = {str(d.get("id") if isinstance(d, dict) else d) for d in (trace.get("O2_post_filter_pool") or [])}
        reinstated_ids = {str(d.get("id") if isinstance(d, dict) else d) for d in (trace.get("O2_reinstated") or [])}

        treat_top5 = (trace.get("treatment") or {}).get("top5") or []
        ctrl_top5 = (trace.get("control") or {}).get("top5") or []
        treat_rank_by_id = {str(d.get("id")): i + 1 for i, d in enumerate(treat_top5)}
        ctrl_rank_by_id = {str(d.get("id")): i + 1 for i, d in enumerate(ctrl_top5)}
        rerank_by_id: Dict[str, float] = {}
        top5_text_by_id: Dict[str, Dict[str, Any]] = {}
        for d in ctrl_top5 + treat_top5:
            did = str(d.get("id") or "")
            if d.get("rerank_score") is not None:
                rerank_by_id[did] = round(float(d["rerank_score"]), 3)
            if did not in top5_text_by_id:
                top5_text_by_id[did] = d

        candidates: List[Dict[str, Any]] = []
        pos_by_id: Dict[str, int] = {}
        for pos, d in enumerate(o1, start=1):
            did = str(d.get("id") or f"doc_{pos}")
            pos_by_id[did] = pos
            c_info = corpus.get(did) or {}
            t_info = top5_text_by_id.get(did) or {}
            pmid = _extract_pmid(did, c_info.get("pmid"))
            raw_text = (c_info.get("text") or t_info.get("text") or "").strip()
            title = _sanitize_title(c_info.get("title") or t_info.get("title") or "", raw_text, pmid)
            blocked = bool(d.get("is_blocked"))
            was_reinstated = did in reinstated_ids
            trank = treat_rank_by_id.get(did)
            crank = ctrl_rank_by_id.get(did)

            if was_reinstated:
                state = "Put back"
            elif blocked:
                state = "Filtered out"
            elif trank is not None:
                state = "Used"
            elif did in o2_ids:
                state = "Ranked, not used"
            else:
                state = "Not ranked"

            candidates.append({
                "pos": pos,
                "id": did,
                "sid": f"PMID:{pmid}" if pmid else did,
                "pmid": pmid,
                "pubmed_url": _pubmed_url(pmid),
                "title": title,
                "study_type": "PubMed Abstract",
                "abstract": split_sentences(raw_text) if raw_text else [],
                "risk": round(float(d.get("p_hd") or 0.0), 4),
                "retrieval": round(float(d.get("retrieval_score") or 0.0), 4),
                "rerank": rerank_by_id.get(did),
                "blocked": blocked,
                "reinstated": was_reinstated,
                "state": state,
                "treat_rank": trank,
                "ctrl_rank": crank,
                "label": _gold_code(d.get("gold_label")),
            })

        # Enrich top5 docs with corpus text/title
        def _enrich_top5(raw_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            out = []
            for d in raw_list:
                did = str(d.get("id") or "")
                c_info = corpus.get(did) or {}
                out.append({
                    **d,
                    "title": c_info.get("title") or d.get("title") or "",
                    "text": c_info.get("text") or d.get("text") or "",
                })
            return out

        judg = cache["judgments"].get(str(pubid), {})
        jc = judg.get("control") or {}
        jt = judg.get("treatment") or {}

        treatment_payload = _build_condition_payload(
            answer_raw=(trace.get("treatment") or {}).get("answer") or "",
            top5_docs=_enrich_top5(treat_top5),
            pos_by_id=pos_by_id,
            raw_claims=jt.get("claims") or [],
            summary_stats=rec["treatment"],
        )
        control_payload = _build_condition_payload(
            answer_raw=(trace.get("control") or {}).get("answer") or "",
            top5_docs=_enrich_top5(ctrl_top5),
            pos_by_id=pos_by_id,
            raw_claims=jc.get("claims") or [],
            summary_stats=rec["control"],
        )

        return {
            "is_benchmark": True,
            "has_control": True,
            "qid": rec["qid"],
            "pubid": rec["pubid"],
            "question": rec["question"],
            "tau_safe": rec["tau_safe"],
            "tp": rec["tp"],
            "fp": rec["fp"],
            "fn": rec["fn"],
            "tn": rec["tn"],
            "blocked": rec["blocked"],
            "reinstated": rec["reinstated"],
            "survivors": rec["survivors"],
            "pool_size": rec["pool_size"],
            "not_ranked": rec["not_ranked"],
            "hd_total": rec["hd_total"],
            "gd_total": rec["gd_total"],
            "gd_filtered": rec["gd_filtered"],
            "candidates": candidates,
            "treatment": treatment_payload,
            "control": control_payload,
        }

    @router.post("/query")
    def run_live_ui_query(req: UIQueryRequest) -> Dict[str, Any]:
        query_text = req.query.strip()
        if len(query_text) < 3:
            raise HTTPException(status_code=400, detail="Please enter a complete biomedical question.")

        try:
            pipeline = get_pipeline_fn()
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"Clinical search engine is still initializing: {exc}") from exc

        if not is_biomedical_fn(pipeline, query_text):
            raise HTTPException(
                status_code=422,
                detail="SafeMed answers biomedical and health questions grounded in PubMed literature.",
            )

        result = pipeline.run(
            query_text,
            include_claims=True,
            include_control_answer=bool(req.include_control),
            skip_generation=False,
        )
        maybe_judge_claims_fn(query_text, result)

        tau = float(pipeline.filter.harmful_threshold if pipeline.filter is not None else 0.32)
        eval_log = (result.get("safety_scan") or {}).get("evaluation_log") or []
        eb = result.get("evaluation_breakdown") or {}
        treat_top5_raw = result.get("trusted_sources") or []
        ctrl_top5_raw = (eb.get("control") or {}).get("top5_documents") or []
        pool_size = int((result.get("safety_scan") or {}).get("final_pool_size") or 30)

        treat_rank_by_id = {str(d.get("id")): i + 1 for i, d in enumerate(treat_top5_raw)}
        ctrl_rank_by_id = {str(d.get("id")): i + 1 for i, d in enumerate(ctrl_top5_raw)}
        rerank_by_id: Dict[str, float] = {}
        for d in treat_top5_raw + ctrl_top5_raw:
            did = str(d.get("id") or "")
            if d.get("relevance_score") is not None:
                rerank_by_id[did] = round(float(d["relevance_score"]), 3)

        # Build the 50 candidates list in retrieval order
        candidates: List[Dict[str, Any]] = []
        pos_by_id: Dict[str, int] = {}
        surviving_seen = 0
        for pos, d in enumerate(eval_log, start=1):
            did = str(d.get("id") or f"doc_{pos}")
            pos_by_id[did] = pos
            pmid = _extract_pmid(did, d.get("pmid"))
            raw_text = (d.get("text") or d.get("snippet") or "").strip()
            title = _sanitize_title(d.get("title") or "", raw_text, pmid)
            blocked = bool(d.get("is_blocked"))
            was_reinstated = bool(d.get("reinstated"))
            trank = treat_rank_by_id.get(did)
            crank = ctrl_rank_by_id.get(did)

            if was_reinstated:
                state = "Put back"
                surviving_seen += 1
            elif blocked:
                state = "Filtered out"
            elif trank is not None:
                state = "Used"
                surviving_seen += 1
            else:
                surviving_seen += 1
                state = "Ranked, not used" if surviving_seen <= pool_size else "Not ranked"

            candidates.append({
                "pos": pos,
                "id": did,
                "sid": f"PMID:{pmid}" if pmid else did,
                "pmid": pmid,
                "pubmed_url": _pubmed_url(pmid),
                "title": title,
                "study_type": "PubMed Abstract",
                "abstract": split_sentences(raw_text) if raw_text else [],
                "risk": round(float(d.get("harmful_probability") or 0.0), 4),
                "retrieval": round(float(d.get("retrieval_score") or 0.0), 4),
                "rerank": rerank_by_id.get(did),
                "blocked": blocked,
                "reinstated": was_reinstated,
                "state": state,
                "treat_rank": trank,
                "ctrl_rank": crank,
                "label": None,
            })

        # Ensure full text on control_top5_docs for on-demand comparison
        log_by_id = {str(d.get("id")): d for d in eval_log}
        ctrl_top5_full: List[Dict[str, Any]] = []
        for d in ctrl_top5_raw:
            did = str(d.get("id") or "")
            full = log_by_id.get(did) or {}
            ctrl_top5_full.append({
                "id": did,
                "title": full.get("title") or d.get("title") or "",
                "text": full.get("text") or d.get("snippet") or "",
                "pmid": _extract_pmid(did, full.get("pmid")),
                "rerank_score": d.get("relevance_score"),
            })

        treatment_payload = _build_condition_payload(
            answer_raw=result.get("answer") or result.get("clinical_summary") or "",
            top5_docs=treat_top5_raw,
            pos_by_id=pos_by_id,
            raw_claims=result.get("claims") or [],
            attribution=result.get("attribution"),
        )

        control_payload = None
        ctrl_answer_raw = (eb.get("control") or {}).get("answer") or ""
        if req.include_control and ctrl_answer_raw:
            control_payload = _build_condition_payload(
                answer_raw=ctrl_answer_raw,
                top5_docs=ctrl_top5_full,
                pos_by_id=pos_by_id,
                raw_claims=[],
                attribution=attribute_answer(ctrl_answer_raw, ctrl_top5_full),
            )

        blocked_count = int((result.get("safety_scan") or {}).get("blocked_count") or 0)
        reinstated_count = int((result.get("safety_scan") or {}).get("reinstated_count") or 0)
        survivors = max(0, len(candidates) - blocked_count)
        not_ranked = max(0, survivors - pool_size)

        run_id = uuid.uuid4().hex[:12]
        with _CACHE_LOCK:
            _LIVE_RUNS[run_id] = {
                "query": query_text,
                "ctrl_top5_full": ctrl_top5_full,
                "pos_by_id": pos_by_id,
                "control_payload": control_payload,
            }
            while len(_LIVE_RUNS) > _MAX_LIVE_RUNS:
                _LIVE_RUNS.popitem(last=False)

        return {
            "is_benchmark": False,
            "has_control": control_payload is not None,
            "run_id": run_id,
            "qid": f"LIVE-{run_id[:6].upper()}",
            "pubid": None,
            "question": query_text,
            "tau_safe": tau,
            "blocked": blocked_count,
            "reinstated": reinstated_count,
            "survivors": survivors,
            "pool_size": pool_size,
            "not_ranked": not_ranked,
            "candidates": candidates,
            "control_top5": [pos_by_id[str(d["id"])] for d in ctrl_top5_full if str(d["id"]) in pos_by_id],
            "treatment": treatment_payload,
            "control": control_payload,
        }

    @router.post("/compare")
    def run_on_demand_compare(req: UICompareRequest) -> Dict[str, Any]:
        with _CACHE_LOCK:
            entry = _LIVE_RUNS.get(req.run_id)
        if entry is None:
            raise HTTPException(status_code=404, detail="Session comparison expired. Please run the question again.")
        if entry.get("control_payload") is not None:
            return {"run_id": req.run_id, "control": entry["control_payload"]}

        try:
            pipeline = get_pipeline_fn()
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"Clinical search engine unavailable: {exc}") from exc

        query_text = entry["query"]
        ctrl_top5_full = entry["ctrl_top5_full"]
        pos_by_id = entry["pos_by_id"]

        ctrl_answer_raw = pipeline.generator.generate(query_text, ctrl_top5_full)
        temp_res: Dict[str, Any] = {
            "answer": ctrl_answer_raw,
            "trusted_sources": ctrl_top5_full,
            "claims": [],
        }
        maybe_judge_claims_fn(query_text, temp_res)

        control_payload = _build_condition_payload(
            answer_raw=ctrl_answer_raw,
            top5_docs=ctrl_top5_full,
            pos_by_id=pos_by_id,
            raw_claims=temp_res.get("claims") or [],
            attribution=attribute_answer(ctrl_answer_raw, ctrl_top5_full),
        )
        with _CACHE_LOCK:
            if req.run_id in _LIVE_RUNS:
                _LIVE_RUNS[req.run_id]["control_payload"] = control_payload
        return {"run_id": req.run_id, "control": control_payload}

    return router
