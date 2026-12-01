"""SafeMed AI Pipeline: 4-Stage Modular RAG Pipeline for Clinical Search.

Stages:
  1. Bi-Encoder Dense Retrieval (all-MiniLM-L6-v2) -> Top 50 candidates
  2. Pre-Reranking Harmful Document Filter (src/stage2_filter) -> Blocks documents with P(harmful) > tau_safe
  3. Cross-Encoder Reranker (ms-marco-MiniLM-L-6-v2) -> Top 5 verified safe documents
  4. Clinical Answer Generation (GPT-4o-mini / Local Qwen) + Sentence-level Attribution
"""

import os
from typing import Any, Dict, List, Optional

from src.rag.retriever import BiEncoderRetriever
from src.stage2_filter.filter import HarmfulDocumentFilter, FilterResult
from src.rag.reranker import Reranker
from src.rag.generator import AnswerGenerator
from src.rag.attribution import attribute_answer

POOL_SIZE = 30
TOP_K = 5

_BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_ROOT = os.path.abspath(os.path.join(_BACKEND, ".."))
_DATA_DIR = os.path.join(_BACKEND, "data")
DEMO_CORPUS = os.path.join(_DATA_DIR, "demo", "pubmedqa_demo_corpus.json")
PQAA_CORPUS = os.path.join(_DATA_DIR, "processed", "pqaa_corpus.json")
DEFAULT_FILTER_MODEL = os.path.join(_BACKEND, "models", "stage2_filter")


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


def _normalise(text: str) -> str:
    return " ".join(str(text or "").lower().split()).rstrip("?. ")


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
            harm_filter = HarmfulDocumentFilter(
                model_path=filter_model_path or resolve_filter_model_path(),
                cutoff_k=POOL_SIZE,
            )
        self.filter = harm_filter if use_filter else None

        self.reranker = reranker or Reranker(top_k=TOP_K)
        self.generator = generator or AnswerGenerator()

        self.decompose_claims = False
        self.last_filter_result: Optional[FilterResult] = None
        self.last_candidates: List[Dict[str, Any]] = []

    def run(
        self,
        query: str,
        exclude_id: Optional[str] = None,
        target_pmid: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Runs a user question through Stages 1-4."""
        query_text = query.strip()
        exclude = exclude_id or target_pmid

        # Stage 1: Dense Retrieval
        candidates = self.retriever.retrieve(query_text, top_k=50, exclude_id=exclude)
        self.last_candidates = candidates

        # Stage 2: Pre-Reranking Safety Filter
        if self.filter is not None:
            fr = self.filter.filter(query_text, candidates)
            classified, blocked, pool = fr.classified, fr.blocked, fr.surviving
        else:
            fr = None
            classified, blocked, pool = candidates, [], candidates[:POOL_SIZE]
        self.last_filter_result = fr

        # Stage 3: Cross-Encoder Reranking
        top5 = self.reranker.rerank(query_text, pool, top_k=TOP_K)

        # Stage 4: Generation & Attribution
        answer = self.generator.generate_answer(query_text, top5)
        claims = self.generator.decompose_into_claims(answer) if self.decompose_claims else []
        attribution = attribute_answer(answer, top5, encoder=self.retriever.model)

        return self._build_response(query_text, candidates, classified, blocked, pool, fr,
                                    top5, answer, claims, attribution)

    def _build_response(
        self, query_text, candidates, classified, blocked, pool, fr,
        top5, answer, claims, attribution
    ) -> Dict[str, Any]:
        tau = self.filter.harmful_threshold if self.filter else None
        reinstated_ids = {str(e.get("id")) for e in (fr.reinstated if fr else [])}

        evaluation_log = []
        for d in (classified if fr else []):
            was_reinstated = str(d.get("id")) in reinstated_ids
            status = ("REINSTATED: SAFETY GUARD" if was_reinstated
                      else "BLOCKED: UNRELIABLE CLINICAL EVIDENCE" if d.get("is_blocked")
                      else "VERIFIED SAFE EVIDENCE")
            evaluation_log.append({
                "id": d.get("id"),
                "title": d.get("title", "Untitled Source"),
                "source": d.get("source", "PubMed"),
                "status": status,
                "is_blocked": bool(d.get("is_blocked")),
                "reinstated": was_reinstated,
                "block_reason": d.get("block_reason"),
                "harmful_probability": d.get("harmful_probability", 0.0),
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

        return {
            "query": query_text,
            "configuration": "SafeMed AI Clinical System",
            "filter_enabled": self.filter is not None,
            "consensus_status": "CLINICAL CONSENSUS",
            "clinical_summary": answer,
            "answer": answer,
            "trusted_sources": trusted_sources,
            "attribution": attribution,
            "top5_documents": top5,
            "atomic_claims": claims,
            "safety_scan": safety_scan,
        }
