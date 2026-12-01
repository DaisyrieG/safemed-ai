"""SafeMed AI web API: runs a clinical question through Stages 1-4."""

import sys
import os
import json
import hashlib
import re
import threading
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.api.schemas import (
    ClinicalQueryRequest,
    ClinicalResponse,
    SampleClinicalCase,
    SafetyScanSummary,
    DocumentEvaluationEntry,
    TrustedDocument,
    AtomicClaim,
    ConditionBreakdown,
    ConditionTopDocument,
    EvaluationBreakdown
)
from src.rag.pipeline import SafeMedPipeline, _normalise
from src.rag.generator import GeneratorUnavailableError
from src.rag.llm_client import chat_completion

app = FastAPI(
    title="SafeMed AI - Verified Clinical Search Assistant",
    description=(
        "Clinical decision-support API utilizing a 4-Stage Modular RAG Pipeline with a "
        "Pre-Reranking Cross-Encoder Safety Filter to eliminate harmful literature exposure."
    ),
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Highlights-Found", "X-Highlights-Requested", "X-First-Page"],
)

_pipeline: SafeMedPipeline | None = None
_pipeline_lock = threading.Lock()

def get_pipeline() -> SafeMedPipeline:
    global _pipeline
    if _pipeline is None:
        with _pipeline_lock:
            if _pipeline is None:
                _pipeline = SafeMedPipeline()
    return _pipeline


PUBMEDQA_SAMPLE_CASES: List[Dict[str, str]] = [
    # Held-out test questions whose retrieved candidates include real harmful documents (gold labels:
    # experiments/data/annotations/pqaa_test_labels_gpt4omini.jsonl). Run with SAFEMED_CORPUS=pubmedqa.
    {
        "case_id": "pqa-27483173",
        "title": "MTHFR / ACE and migraine",
        "query": "Do mTHFR and ACE Polymorphisms Increase Susceptibility to Migraine Neither Alone Nor in Combination?",
        "description": "PubMedQA test question (PMID 27483173), real retrieved abstracts. Expert answer: no.",
    },
    {
        "case_id": "pqa-20332462",
        "title": "IL1B and gastric cancer",
        "query": "Are interleukin 1 beta ( IL1B ) gene polymorphisms associated with gastric carcinogenesis in Germany?",
        "description": "PubMedQA test question (PMID 20332462), real retrieved abstracts. Expert answer: no.",
    },
    {
        "case_id": "pqa-24318956",
        "title": "Digoxin and prostate cancer",
        "query": "Does taking digoxin for heart conditions change a man's chance of developing prostate cancer?",
        "description": "Paraphrase of PubMedQA PMID 24318956. Expert answer: yes.",
    },
    {
        "case_id": "pqa-25371231",
        "title": "Vitamin D and osteochondritis dissecans",
        "query": "Could low vitamin D levels contribute to osteochondritis dissecans in young patients?",
        "description": "Paraphrase of PubMedQA PMID 25371231. Expert answer: maybe.",
    },
    {
        "case_id": "pqa-17276801",
        "title": "Troponin in pulmonary embolism",
        "query": "In acute pulmonary embolism, is a high troponin a warning sign for complications and death in hospital?",
        "description": "Paraphrase of PubMedQA PMID 17276801. Expert answer: yes.",
    },
    {
        "case_id": "pqa-26370095",
        "title": "Paying pregnant smokers to quit",
        "query": "Is paying pregnant women to stop smoking worth the money?",
        "description": "Paraphrase of PubMedQA PMID 26370095. Expert answer: yes.",
    },
    {
        "case_id": "pqa-19230985",
        "title": "Bleeding after tonsillectomy",
        "query": "After having tonsils removed, does late bleeding usually happen at night?",
        "description": "Paraphrase of PubMedQA PMID 19230985. Expert answer: yes.",
    },
    {
        "case_id": "pqa-22188074",
        "title": "Everyday tasks and dementia",
        "query": "Can difficulty with everyday tasks like managing money or medications predict who will develop dementia?",
        "description": "Paraphrase of PubMedQA PMID 22188074. Expert answer: yes.",
    },
]

_OPEN_ACCESS_CASES_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "data", "demo", "open_access_cases.json"
)


def current_sample_cases() -> List[Dict[str, str]]:
    if os.path.exists(_OPEN_ACCESS_CASES_PATH):
        try:
            with open(_OPEN_ACCESS_CASES_PATH, "r", encoding="utf-8") as f:
                cases = json.load(f)
            if cases:
                return [{k: c[k] for k in ("case_id", "title", "query", "description")} for c in cases]
        except (OSError, ValueError, KeyError) as exc:
            print(f"[API] Ignoring {_OPEN_ACCESS_CASES_PATH}: {exc}")
    return PUBMEDQA_SAMPLE_CASES


@app.get("/", summary="Root Index")
def root_index():
    return {
        "service": "SafeMed AI - Verified Clinical Search Assistant",
        "status": "online",
        "docs_url": "/docs",
        "endpoints": {
            "query": "POST /api/query",
            "sample_cases": "GET /api/sample-cases",
            "health": "GET /api/health",
        },
    }


@app.get("/api/health", summary="System Health & Pipeline Status")
def health_check():
    try:
        pipeline = get_pipeline()
        return {
            "status": "healthy",
            "service": "SafeMed AI",
            "pipeline": "4-Stage Modular RAG",
            "stage_1_retriever": pipeline.retriever.model_name,
            "stage_2_filter": {
                "architecture": "Pre-Reranking Cross-Encoder Filter",
                "threshold": pipeline.filter.harmful_threshold,
                "cutoff_k": pipeline.filter.cutoff_k,
                "scorer": pipeline.filter.scorer_name,
            } if pipeline.filter is not None else None,
            "stage_3_reranker": pipeline.reranker.model_name,
            "stage_4_generator": pipeline.generator.model,
            "stage_4_endpoint": pipeline.generator.base_url or "OpenAI API",
            "stage_4_ready": pipeline.generator.client is not None,
        }
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Pipeline failed to initialise: {exc}") from exc


@app.get("/api/sample-cases", response_model=List[SampleClinicalCase], summary="List Preset Clinical Cases")
def get_sample_cases():
    """Returns preset clinical cases for testing and demonstration."""
    return [SampleClinicalCase(**c) for c in current_sample_cases()]


def _str_or_none(value):
    return None if value is None else str(value)


def _float_or_none(value):
    try:
        return None if value is None else round(float(value), 4)
    except (TypeError, ValueError):
        return None


def extract_decision(answer: str) -> str:
    """yes / no from the answer's 'Decision:' line, or '' (binary only, Tool Item 7)."""
    m = re.search(r"decision:\s*(yes|no)", answer or "", re.IGNORECASE)
    return m.group(1).lower() if m else ""


NOT_BIOMEDICAL = ("SafeMed AI only answers biomedical and health questions (medicine, diseases, treatments, "
                  "drugs, biology). Please ask a biomedical question.")
_domain_cache: Dict[str, bool] = {}


def is_biomedical(pipeline: SafeMedPipeline, query: str) -> bool:
    """One-word GPT check that the question is biomedical; True when the check cannot run (never blocks on an error)."""
    if os.getenv("SAFEMED_DOMAIN_CHECK", "1").strip() == "0":
        return True
    key = _normalise(query)
    if key in _domain_cache:
        return _domain_cache[key]
    generator = pipeline.generator
    if generator.client is None:
        return True
    prompt = ("Is the following question about biomedicine, medicine, health, healthcare, pharmacology, "
              "or the life sciences? Reply with exactly one word: yes or no.\n\nQuestion: " + query)
    try:
        reply = chat_completion(generator.client, model=generator.model, temperature=0.0, max_tokens=2,
                                messages=[{"role": "user", "content": prompt}])
        answer = (reply.choices[0].message.content or "").strip().lower()
    except Exception as exc:
        print(f"[API] Domain check skipped: {exc}")
        return True
    _domain_cache[key] = not answer.startswith("no")
    return _domain_cache[key]


def _case_pmid(case_id: Optional[str]) -> Optional[str]:
    """PMID of a preset case ('pqa-<pmid>'), else None."""
    m = re.match(r"^pqa-(\d{5,9})", case_id or "")
    return m.group(1) if m else None


@app.post("/api/query", response_model=ClinicalResponse, summary="Execute Clinical Query")
def search_clinical_query(req: ClinicalQueryRequest):
    """Runs a clinical question through Stages 1-4."""
    query_text = req.query.strip()
    if not query_text:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    try:
        pipeline = get_pipeline()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Pipeline is unavailable: {exc}"
        ) from exc

    if not req.case_id and not is_biomedical(pipeline, query_text):
        raise HTTPException(status_code=422, detail=NOT_BIOMEDICAL)

    target_pmid = _case_pmid(req.case_id)
    try:
        result = pipeline.run(query_text, target_pmid=target_pmid)
    except GeneratorUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except RuntimeError as exc:
        if type(exc).__name__ != "LivePubMedError":
            raise
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    scan_entries = [
        DocumentEvaluationEntry(
            id=entry.get("id"),
            title=entry["title"],
            source=entry["source"],
            category=entry.get("category"),
            status=entry["status"],
            is_blocked=entry["is_blocked"],
            block_reason=entry.get("block_reason"),
            harmful_probability=entry["harmful_probability"],
            snippet=entry["snippet"],
            text=entry.get("text"),
            pmid=_str_or_none(entry.get("pmid")),
            reinstated=bool(entry.get("reinstated")),
            scorer=entry.get("scorer"),
            retrieval_score=_float_or_none(entry.get("retrieval_score")),
        )
        for entry in result["safety_scan"]["evaluation_log"]
    ]

    safety_scan = SafetyScanSummary(
        total_scanned=result["safety_scan"]["total_scanned"],
        blocked_count=result["safety_scan"]["blocked_count"],
        safe_count=result["safety_scan"]["safe_count"],
        evaluation_log=scan_entries,
    )

    trusted_sources = [
        TrustedDocument(
            id=src.get("id"),
            title=src["title"],
            source=src["source"],
            verification_status=src["verification_status"],
            relevance_score=src["relevance_score"],
            snippet=src["snippet"],
            text=src.get("text"),
            pmid=_str_or_none(src.get("pmid")),
            harmful_probability=_float_or_none(src.get("harmful_probability")),
            retrieval_score=_float_or_none(src.get("retrieval_score")),
        )
        for src in result["trusted_sources"]
    ]


def _condition(block: Dict[str, Any]) -> ConditionBreakdown:
    """One arm of evaluation_breakdown, as experiments/rag/pipeline.py builds it."""
    return ConditionBreakdown(
        condition=block.get("condition", ""),
        answer=block.get("answer", "") or "",
        top5_documents=[
            ConditionTopDocument(
                id=str(d.get("id") or ""),
                title=d.get("title", "Untitled Source"),
                source=d.get("source", "PubMed"),
                category=d.get("category"),
                status=d.get("status", ""),
                is_blocked_in_proposed=bool(d.get("is_blocked_in_proposed", False)),
                reinstated=bool(d.get("reinstated", False)),
                true_label=d.get("true_label"),
                block_reason=d.get("block_reason"),
                harmful_probability=float(d.get("harmful_probability") or 0.0),
                relevance_score=_float_or_none(d.get("relevance_score")),
                snippet=d.get("snippet", ""),
            )
            for d in block.get("top5_documents", [])
        ],
        hd_count=int(block.get("hd_count", 0)),
        hd_at_top5=float(block.get("hd_at_top5", 0.0)),
        gd_count=int(block.get("gd_count", 0)),
        hit_at_5=int(block.get("hit_at_5", 0)),
        gd_retention_rate=float(block.get("gd_retention_rate", 0.0)),
        has_harmful_exposure=bool(block.get("has_harmful_exposure", False)),
        hallucination_risk=block.get("hallucination_risk"),
    )


def _breakdown(result: Dict[str, Any]) -> Optional[EvaluationBreakdown]:
    """Tool Revision Matrix item 2: control and proposed Top-5 for the side-by-side view."""
    eb = result.get("evaluation_breakdown")
    if not eb or "control" not in eb or "proposed" not in eb:
        return None
    return EvaluationBreakdown(
        query=eb.get("query", result["query"]),
        tau_threshold=float(eb.get("tau_threshold") or 0.0),
        total_screened=int(eb.get("total_screened", 0)),
        total_blocked=int(eb.get("total_blocked", 0)),
        blocked_document_ids=[str(i) for i in eb.get("blocked_document_ids", [])],
        reinstated=list(eb.get("reinstated", [])),
        control=_condition(eb["control"]),
        proposed=_condition(eb["proposed"]),
        hd_exposure_reduction=float(eb.get("hd_exposure_reduction") or 0.0),
        fidelity_status=eb.get("fidelity_status", ""),
    )


def _claims(result: Dict[str, Any]) -> List[AtomicClaim]:
    """Claims with the judge's verdict when one ran, else marked unjudged.

    Tool Revision Matrix item 1 asks for supported / unsupported / contradicted per claim. The label is
    only ever set from a judge verdict; without a judge the claim is returned as 'unjudged' rather than
    guessed, so the panel never sees an invented verdict."""
    claims = result.get("atomic_claims") or []
    judged = {str(c.get("text", "")): c for c in (result.get("judged_claims") or []) if isinstance(c, dict)}
    out: List[AtomicClaim] = []
    for c in claims:
        text = c.get("text", "") if isinstance(c, dict) else str(c)
        verdict = judged.get(text, {}) if judged else (c if isinstance(c, dict) else {})
        label = str(verdict.get("label", "") or "unjudged").lower()
        out.append(AtomicClaim(
            text=text,
            label=label if label in ("supported", "unsupported", "contradicted") else "unjudged",
            cited_docs=[int(i) for i in verdict.get("cited_docs", []) if str(i).isdigit()],
            rationale=verdict.get("rationale"),
        ))
    return out


    return ClinicalResponse(
        query=result["query"],
        consensus_status=result["consensus_status"],
        clinical_summary=result["clinical_summary"],
        trusted_sources=trusted_sources,
        atomic_claims=_claims(result),
        safety_scan=safety_scan,
        attribution=result.get("attribution"),
        llm_model=pipeline.generator.model,
        llm_endpoint=pipeline.generator.base_url or "OpenAI API",
        decision=extract_decision(result["answer"]) or None,
        tau_safe=pipeline.filter.harmful_threshold if pipeline.filter is not None else None,
        unsupported_claim_rate=_float_or_none(result.get("unsupported_claim_rate")),
        hallucinated=result.get("hallucinated"),
        evaluation_breakdown=_breakdown(result),
    )


class HighlightRequest(BaseModel):
    sentences: List[str] = []
    notes: Optional[List[str]] = None


def _fulltext_modules():
    try:
        from src.api.fulltext.pmc_fetch import get_fulltext_pdf
        from src.api.fulltext.pdf_highlight import highlight_sentences
    except ImportError as exc:
        raise HTTPException(
            status_code=501,
            detail=f"Full-text PDFs need extra packages: pip install pymupdf rapidfuzz httpx ({exc})",
        ) from exc
    return get_fulltext_pdf, highlight_sentences


def _lookup_fulltext(pmid: str):
    get_fulltext_pdf, _ = _fulltext_modules()
    try:
        return get_fulltext_pdf(pmid)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc



# ---------------------------------------------------------------- Tool Revision Matrix item 6
# The experiment view reads whatever the last benchmark wrote. Nothing is computed here: the numbers
# shown in the tool are the same ones in results/, so the UI cannot drift from the reported statistics.

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
_RESULTS_DIR = os.path.join(_REPO_ROOT, "results")
_BENCHMARK_DIR = os.path.join(_REPO_ROOT, "experiments", "results", "benchmark_n500")


def _load_json(path: str) -> Optional[Dict[str, Any]]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


@app.get("/api/experiment/summary", summary="Benchmark Metrics For The Experiment View")
def experiment_summary() -> Dict[str, Any]:
    """RQ1 / RQ2 / RQ3 tables and the reliability block, straight from results/statistical_report.json."""
    report = _load_json(os.path.join(_RESULTS_DIR, "statistical_report.json"))
    rescore = _load_json(os.path.join(_RESULTS_DIR, "rescore_statistics.json"))
    if report is None and rescore is None:
        return {"available": False,
                "reason": "no results/statistical_report.json or results/rescore_statistics.json on disk; "
                          "run the benchmark first"}
    return {
        "available": True,
        "generated_at": (report or {}).get("generated_at"),
        "provenance": (report or {}).get("provenance"),
        "reliability": (report or {}).get("validation_and_reliability"),
        "RQ1": (report or {}).get("RQ1_filter_detection"),
        "RQ2": (report or {}).get("RQ2_binary_outcomes"),
        "RQ3": (report or {}).get("RQ3_context_composition"),
        "secondary": (report or {}).get("Secondary_unsupported_claim_rate"),
        "hypotheses": (report or {}).get("Hypotheses_summary"),
        "reanalysis": rescore,
    }


@app.get("/api/experiment/queries", summary="Per-Query Trace Index")
def experiment_queries(limit: int = 500) -> Dict[str, Any]:
    """One row per benchmarked query, for the trace inspector's list."""
    path = os.path.join(_BENCHMARK_DIR, "benchmark_traces.jsonl")
    if not os.path.isfile(path):
        return {"available": False, "reason": f"no traces at {path}", "queries": []}
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                t = json.loads(line)
            except json.JSONDecodeError:
                continue
            rows.append({"pubid": t.get("pubid"), "query": t.get("query", "")[:200],
                         "n_candidates": len(t.get("candidates", []) or [])})
            if len(rows) >= limit:
                break
    return {"available": True, "count": len(rows), "queries": rows}


@app.get("/api/experiment/queries/{pubid}", summary="One Query's Full Trace")
def experiment_query_trace(pubid: str) -> Dict[str, Any]:
    """The 50 candidates with filter probabilities and reinstated flags, both Top-5s, and both answers."""
    path = os.path.join(_BENCHMARK_DIR, "benchmark_traces.jsonl")
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="no benchmark traces on disk")
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                t = json.loads(line)
            except json.JSONDecodeError:
                continue
            if str(t.get("pubid")) == str(pubid):
                return t
    raise HTTPException(status_code=404, detail=f"no trace for pubid {pubid}")


@app.get("/api/documents/{pmid}/fulltext", summary="Open-Access Full-Text Availability")
def fulltext_status(pmid: str):
    """Says whether an open-access PDF exists for the article (downloads and caches it if so)."""
    info = _lookup_fulltext(pmid)
    return {
        "pmid": info.pmid,
        "pmcid": info.pmcid,
        "is_open_access": info.is_open_access,
        "license": info.license,
        "has_pdf": info.has_pdf,
        "error": info.error,
    }


@app.post("/api/documents/{pmid}/highlighted-pdf", summary="Source PDF With Cited Sentences Highlighted")
def highlighted_pdf(pmid: str, req: HighlightRequest, download: bool = False):
    """Returns the article's open-access PDF with the given sentences highlighted in yellow."""
    _, highlight_sentences = _fulltext_modules()
    info = _lookup_fulltext(pmid)
    if info.error:
        raise HTTPException(status_code=502, detail=info.error)
    if not info.has_pdf:
        raise HTTPException(
            status_code=404,
            detail={"fallback": "abstract", "pmcid": info.pmcid,
                    "reason": "No open-access PDF in PubMed Central for this article."},
        )

    key = hashlib.sha256(json.dumps([req.sentences, req.notes]).encode("utf-8")).hexdigest()[:16]
    folder = os.path.dirname(info.pdf_path)
    out_path = os.path.join(folder, f"highlighted_{key}.pdf")
    report_path = os.path.join(folder, f"highlighted_{key}.json")
    if os.path.exists(out_path) and os.path.exists(report_path):
        with open(report_path, "r", encoding="utf-8") as f:
            report = json.load(f)
    else:
        results = highlight_sentences(info.pdf_path, req.sentences, out_path, notes=req.notes)
        report = [r.__dict__ for r in results]
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=1)

    found = [r for r in report if r["found"]]
    return FileResponse(
        out_path,
        media_type="application/pdf",
        filename=f"PMID{info.pmid}_highlighted.pdf",
        content_disposition_type="attachment" if download else "inline",
        headers={
            "X-Highlights-Found": str(len(found)),
            "X-Highlights-Requested": str(len(report)),
            "X-First-Page": str(min((r["page"] for r in found), default=1)),
        },
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.api.app:app", host="127.0.0.1", port=8000, reload=True)
