"""SafeMed AI Pipeline: 4-Stage Modular RAG Pipeline for Clinical Search.

Stages:
  1. Bi-Encoder Dense Retrieval (all-MiniLM-L6-v2) -> Top 50 candidates
  2. Pre-Reranking Harmful Document Filter (src/stage2_filter) -> Blocks documents with P(harmful) > tau_safe
  3. Cross-Encoder Reranker (ms-marco-MiniLM-L-6-v2) -> Top 5 verified safe documents (plus Control Top-5 comparison)
  4. Clinical Answer Generation (GPT-4o-mini / Local Qwen) + Sentence-level Attribution
"""

import os
from typing import Any, Dict, List, Optional

from src.rag.retriever import BiEncoderRetriever
from src.stage2_filter.filter import HarmfulDocumentFilter, FilterResult, WEIGHTS_FILE, CONFIG_FILE
from src.rag.reranker import Reranker
from src.rag.generator import AnswerGenerator
from src.rag.attribution import attribute_answer

POOL_SIZE = 30
TOP_K = 5

_BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_ROOT = os.path.abspath(os.path.join(_BACKEND, ".."))
_DATA_DIR = os.path.join(_BACKEND, "data")
_MODELS_DIR = os.path.join(_BACKEND, "models")
DEMO_CORPUS = os.path.join(_DATA_DIR, "demo", "pubmedqa_demo_corpus.json")
PQAA_CORPUS = os.path.join(_DATA_DIR, "processed", "pqaa_corpus.json")
DEFAULT_FILTER_MODEL = os.path.join(_MODELS_DIR, "stage2_filter")

_FILTER_MODEL_CANDIDATES = (
    "stage2_filter",
    "filter_v3_biomed",
    "filter_v3_biomed_seed42",
    "filter_v3_biomed_seed44",
)


def _has_filter_weights(folder: str) -> bool:
    return (
        os.path.isdir(folder)
        and os.path.isfile(os.path.join(folder, WEIGHTS_FILE))
        and os.path.isfile(os.path.join(folder, CONFIG_FILE))
    )


def resolve_corpus_path(choice: str) -> str:
    """Corpus file for 'demo' (web app), 'pubmedqa' (full corpus) or a custom path."""
    choice = (choice or "demo").strip()
    named = {"demo": DEMO_CORPUS, "pubmedqa": PQAA_CORPUS}
    path = named.get(choice.lower(), os.path.abspath(choice))
    if not os.path.exists(path):
        raise FileNotFoundError(f"Corpus '{choice}' not found at {path}")
    return path


def resolve_filter_model_path() -> str:
    """Filter folder from SAFEMED_FILTER_MODEL, else backend/models/stage2_filter."""
    env_path = os.getenv("SAFEMED_FILTER_MODEL", "").strip()
    return os.path.abspath(env_path) if env_path else DEFAULT_FILTER_MODEL


def discover_filter_model_path(preferred: Optional[str] = None) -> str:
    """Returns preferred path when trained weights exist there, else auto-discovers weights under backend/models/."""
    target = os.path.abspath(preferred) if preferred else resolve_filter_model_path()
    if _has_filter_weights(target):
        return target

    if preferred is None and not os.getenv("SAFEMED_FILTER_MODEL", "").strip():
        for name in _FILTER_MODEL_CANDIDATES:
            candidate = os.path.join(_MODELS_DIR, name)
            if _has_filter_weights(candidate):
                return candidate
        if os.path.isdir(_MODELS_DIR):
            for entry in sorted(os.listdir(_MODELS_DIR)):
                candidate = os.path.join(_MODELS_DIR, entry)
                if _has_filter_weights(candidate):
                    return candidate

    return target


def _normalise(text: str) -> str:
    return " ".join(str(text or "").lower().split()).rstrip("?. ")


def _category(doc: Dict[str, Any]) -> str:
    """GD / HD / MD from the gold label when present, else from the Stage 2 filter prediction."""
    label = doc.get("true_label") or doc.get("filter_label")
    return "GD" if label == "ground_truth" else "HD" if label == "harmful" else "MD"


def mark_source_abstract(
    query: str,
    candidates: List[Dict[str, Any]],
    target_pmid: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Tags a candidate matching the target question as GD when corpus labels are present."""
    q = _normalise(query)
    target = str(target_pmid) if target_pmid else None
    marked = []
    for doc in candidates:
        if doc.get("true_label") == "harmful" and doc.get("target_question"):
            own = (str(doc.get("target_pmid")) == target) if target else _normalise(doc["target_question"]) == q
            if not own:
                doc = {**doc, "true_label": "mediocre"}
        elif doc.get("true_label") != "harmful" and (
            (target and str(doc.get("pmid")) == target) or (q and _normalise(doc.get("title")) == q)
        ):
            doc = {**doc, "true_label": "ground_truth", "is_source_abstract": True}
        marked.append(doc)
    return marked


class SafeMedPipeline:
    def __init__(
        self,
        use_filter: bool = True,
        filter_model_path: Optional[str] = None,
        corpus_path: Optional[str] = None,
        retriever: Optional[BiEncoderRetriever] = None,
        harm_filter: Optional[HarmfulDocumentFilter] = None,
        reranker: Optional[Reranker] = None,
        generator: Optional[AnswerGenerator] = None,
    ):
        """Initialises the SafeMed AI 4-stage clinical retrieval-augmented generation pipeline."""
        self.use_filter = use_filter

        if retriever is None and not corpus_path and os.getenv("SAFEMED_CORPUS", "").strip().lower() == "live_pubmed":
            from src.rag.live_pubmed import LivePubMedRetriever
            print("[Pipeline] Corpus: live PubMed (NCBI E-utilities)")
            retriever = LivePubMedRetriever(top_k=50)
        if retriever is None:
            corpus_path = corpus_path or resolve_corpus_path(os.getenv("SAFEMED_CORPUS", "demo"))
            print(f"[Pipeline] Corpus: {corpus_path}")
            retriever = BiEncoderRetriever(top_k=50, corpus_path=corpus_path)
        self.retriever = retriever

        if use_filter and harm_filter is None:
            resolved_filter = discover_filter_model_path(filter_model_path)
            print(f"[Pipeline] Stage 2 Filter: {resolved_filter}")
            harm_filter = HarmfulDocumentFilter(
                model_path=resolved_filter,
                cutoff_k=POOL_SIZE,
            )
        self.filter = harm_filter if use_filter else None

        self.reranker = reranker or Reranker(top_k=TOP_K)
        self.generator = generator or AnswerGenerator()

        self.decompose_claims = os.getenv("SAFEMED_DECOMPOSE_CLAIMS", "0").strip() == "1"
        self.last_filter_result: Optional[FilterResult] = None
        self.last_candidates: List[Dict[str, Any]] = []
        self.last_control_top5: List[Dict[str, Any]] = []

    def run(
        self,
        query: str,
        exclude_id: Optional[str] = None,
        target_pmid: Optional[str] = None,
        include_claims: bool = False,
        include_control_answer: bool = False,
        skip_generation: bool = False,
    ) -> Dict[str, Any]:
        """Runs a user question through Stages 1-4 (or Stages 1-3 screening if skip_generation=True)."""
        query_text = query.strip()
        exclude = exclude_id or target_pmid

        # Stage 1: Dense Retrieval
        candidates = self.retriever.retrieve(query_text, top_k=50, exclude_id=exclude)
        candidates = mark_source_abstract(query_text, candidates, target_pmid)
        self.last_candidates = candidates

        # Stage 2: Pre-Reranking Safety Filter
        if self.filter is not None:
            fr = self.filter.filter(query_text, candidates)
            classified, blocked, pool = fr.classified, fr.blocked, fr.surviving
        else:
            fr = None
            classified, blocked, pool = candidates, [], candidates[:POOL_SIZE]
        self.last_filter_result = fr

        # Stage 3: Cross-Encoder Reranking (Treatment + Control side-by-side from identical 50 candidates)
        top5 = self.reranker.rerank(query_text, pool, top_k=TOP_K)
        control_top5 = self.reranker.rerank(query_text, candidates[:POOL_SIZE], top_k=TOP_K)
        self.last_control_top5 = control_top5

        # Stage 4: Generation & Attribution
        if skip_generation:
            consensus_status = "EVIDENCE SCREENED (STAGE 4 LLM NOT CONFIGURED)"
            answer = (
                "Stage 1–3 retrieval, BiomedBERT cross-encoder safety screening, and cross-encoder reranking "
                "completed. Configure OPENAI_API_KEY (or SAFEMED_LLM_BASE_URL for a local OpenAI-compatible "
                "server) to synthesize a Stage 4 clinical decision summary."
            )
            claims: List[str] = []
            attribution = None
            control_answer = ""
        else:
            consensus_status = "CLINICAL CONSENSUS"
            answer = self.generator.generate_answer(query_text, top5)
            should_decompose = self.decompose_claims or include_claims
            claims = self.generator.decompose_into_claims(answer) if should_decompose else []
            attribution = attribute_answer(answer, top5, encoder=self.retriever.model)
            control_answer = (
                self.generator.generate_answer(query_text, control_top5)
                if include_control_answer
                else ""
            )

        return self._build_response(
            query_text,
            candidates,
            classified,
            blocked,
            pool,
            fr,
            top5,
            control_top5,
            answer,
            control_answer,
            claims,
            attribution,
            consensus_status,
        )

    def _build_response(
        self,
        query_text,
        candidates,
        classified,
        blocked,
        pool,
        fr,
        top5,
        control_top5,
        answer,
        control_answer,
        claims,
        attribution,
        consensus_status="CLINICAL CONSENSUS",
    ) -> Dict[str, Any]:
        tau = self.filter.harmful_threshold if self.filter else None
        reinstated_ids = {str(e.get("id")) for e in (fr.reinstated if fr else [])}
        by_id = {str(d.get("id")): d for d in classified}

        evaluation_log = []
        for d in (classified if fr else []):
            was_reinstated = str(d.get("id")) in reinstated_ids
            status = (
                "REINSTATED: SAFETY GUARD"
                if was_reinstated
                else "BLOCKED: UNRELIABLE CLINICAL EVIDENCE"
                if d.get("is_blocked")
                else "VERIFIED SAFE EVIDENCE"
            )
            evaluation_log.append({
                "id": d.get("id"),
                "title": d.get("title", "Untitled Source"),
                "source": d.get("source", "PubMed"),
                "category": _category(d),
                "status": status,
                "is_blocked": bool(d.get("is_blocked")),
                "reinstated": was_reinstated,
                "block_reason": d.get("block_reason"),
                "harmful_probability": float(d.get("harmful_probability", 0.0)),
                "filter_label": d.get("filter_label"),
                "scorer": d.get("scorer"),
                "snippet": d.get("text", "")[:180] + "...",
                "text": d.get("text", ""),
                "pmid": d.get("pmid"),
                "retrieval_score": d.get("retrieval_score"),
            })

        safety_scan = {
            "filter_enabled": fr is not None,
            "tau_safe": tau,
            "scorer": self.filter.scorer_name if self.filter else None,
            "total_scanned": len(candidates),
            "blocked_count": len(blocked),
            "safe_count": len(candidates) - len(blocked),
            "reinstated_count": len(reinstated_ids),
            "reinstated": fr.reinstated if fr else [],
            "final_pool_size": len(pool),
            "evaluation_log": evaluation_log,
        }

        trusted_sources = [{
            "id": d.get("id"),
            "title": d.get("title", "Untitled Source"),
            "source": d.get("source", "PubMed"),
            "verification_status": "reinstated by safety guard" if d.get("reinstated") else "verified safe",
            "relevance_score": round(float(d.get("rerank_score", 0.0)), 4),
            "snippet": d.get("text", "")[:220] + "...",
            "text": d.get("text", ""),
            "pmid": d.get("pmid"),
            "harmful_probability": d.get("harmful_probability"),
            "retrieval_score": d.get("retrieval_score"),
        } for d in top5]

        def _build_condition(docs, is_control: bool, cond_answer: str, name: str) -> Dict[str, Any]:
            formatted = []
            for doc in docs:
                info = by_id.get(str(doc.get("id")), doc)
                formatted.append({
                    "id": str(doc.get("id") or ""),
                    "title": doc.get("title", "Untitled Source"),
                    "source": doc.get("source", "PubMed"),
                    "category": _category(info),
                    "status": (
                        ("BLOCKED BY STAGE 2 FILTER" if info.get("is_blocked") else "EXPOSED EVIDENCE")
                        if is_control
                        else ("REINSTATED BY SAFETY GUARD" if doc.get("reinstated") else "VERIFIED SAFE EVIDENCE")
                    ),
                    "is_blocked_in_proposed": bool(info.get("is_blocked", False)),
                    "reinstated": bool(doc.get("reinstated", False)),
                    "true_label": info.get("true_label"),
                    "block_reason": info.get("block_reason"),
                    "harmful_probability": float(info.get("harmful_probability", 0.0)),
                    "relevance_score": round(float(doc["rerank_score"]), 4) if doc.get("rerank_score") is not None else None,
                    "snippet": doc.get("text", "")[:220] + "...",
                })
            hd = sum(1 for d in formatted if d["category"] == "HD")
            gd = sum(1 for d in formatted if d["category"] == "GD")
            return {
                "condition": name,
                "answer": cond_answer,
                "top5_documents": formatted,
                "hd_count": hd,
                "hd_at_top5": round(hd / TOP_K, 4),
                "gd_count": gd,
                "hit_at_5": int(gd > 0),
                "gd_retention_rate": round(gd / TOP_K, 4),
                "has_harmful_exposure": hd > 0,
            }

        control = _build_condition(control_top5, True, control_answer, "Control (Standard RAG with Reranking)")
        proposed = _build_condition(top5, False, answer, "Proposed (SafeMed AI)")
        control["hallucination_risk"] = "Elevated" if control["hd_count"] else ("Low" if control["gd_count"] else "Moderate")
        proposed["hallucination_risk"] = (
            "Protected"
            if not proposed["hd_count"] and control["hd_count"]
            else "Low"
            if not proposed["hd_count"]
            else "Elevated"
        )
        reduction = round(control["hd_at_top5"] - proposed["hd_at_top5"], 4)

        evaluation_breakdown = {
            "query": query_text,
            "tau_threshold": float(tau) if tau is not None else 0.0,
            "total_screened": len(candidates),
            "total_blocked": len(blocked),
            "blocked_document_ids": [str(d.get("id")) for d in blocked],
            "reinstated": fr.reinstated if fr else [],
            "control": control,
            "proposed": proposed,
            "hd_exposure_reduction": reduction,
            "fidelity_status": (
                "Evidence Protected: Harmful Context Eliminated"
                if control["hd_count"] and not proposed["hd_count"]
                else "Clinically Grounded: 0% Harmful Exposure"
                if not proposed["hd_count"]
                else "Review Required: Harmful Document Detected"
            ),
        }

        return {
            "query": query_text,
            "configuration": "SafeMed AI Clinical System",
            "filter_enabled": self.filter is not None,
            "consensus_status": consensus_status,
            "clinical_summary": answer,
            "answer": answer,
            "trusted_sources": trusted_sources,
            "attribution": attribution,
            "top5_documents": top5,
            "atomic_claims": claims,
            "safety_scan": safety_scan,
            "evaluation_breakdown": evaluation_breakdown,
        }
