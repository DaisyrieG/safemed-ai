"""SafeMed AI web API: runs clinical questions through Stages 1-4 and serves/runs Benchmark 500."""

import csv
import hashlib
import inspect
import json
import mimetypes
import os
import re
import signal
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

# Guard against Windows registry mapping .js to text/plain, which blocks ES module scripts.
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.api.schemas import (
    AtomicClaim,
    BenchmarkRunRequest,
    BenchmarkStatusResponse,
    ClinicalQueryRequest,
    ClinicalResponse,
    ConditionBreakdown,
    ConditionTopDocument,
    DocumentEvaluationEntry,
    EvaluationBreakdown,
    SafetyScanSummary,
    SampleClinicalCase,
    TrustedDocument,
)
from src.rag.generator import GeneratorUnavailableError
from src.rag.llm_client import chat_completion
from src.rag.pipeline import SafeMedPipeline, _normalise

app = FastAPI(
    title="SafeMed AI - Verified Clinical Search Assistant",
    description=(
        "Clinical decision-support API utilizing a 4-Stage Modular RAG Pipeline with a "
        "Pre-Reranking Cross-Encoder Safety Filter to eliminate harmful literature exposure."
    ),
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Highlights-Found", "X-Highlights-Requested", "X-First-Page"],
)

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
_RESULTS_DIR = os.path.join(_REPO_ROOT, "results")
_FIGURES_DIR = os.path.join(_RESULTS_DIR, "figures")
_V3_BENCHMARK_DIR = os.path.join(_REPO_ROOT, "experiments", "results", "benchmark_n500_v3")
_LEGACY_BENCHMARK_DIR = os.path.join(_REPO_ROOT, "experiments", "results", "benchmark_n500")
_BENCHMARK_DIR = _V3_BENCHMARK_DIR if os.path.isdir(_V3_BENCHMARK_DIR) else _LEGACY_BENCHMARK_DIR
_STAT_PKG_DIR = _V3_BENCHMARK_DIR if os.path.isdir(_V3_BENCHMARK_DIR) else _LEGACY_BENCHMARK_DIR
_BENCHMARK_RUNNER_SCRIPT = os.path.join(_REPO_ROOT, "experiments", "run_benchmark_500.py")
_FRONTEND_DIST_DIR = os.path.join(_REPO_ROOT, "frontend", "dist")
_FRONTEND_INDEX = os.path.join(_FRONTEND_DIST_DIR, "index.html")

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


# ---------------------------------------------------------------- Isolated Benchmark 500 Runner

class _BenchmarkProcessManager:
    """Runs experiments/run_benchmark_500.py in its own OS process group without touching the web app."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen] = None
        self._status: str = "idle"
        self._pid: Optional[int] = None
        self._mode: Optional[str] = None
        self._started_at: Optional[str] = None
        self._finished_at: Optional[str] = None
        self._started_mono: Optional[float] = None
        self._duration_seconds: Optional[float] = None
        self._exit_code: Optional[int] = None
        self._command: Optional[str] = None
        self._lines: List[str] = []

    @staticmethod
    def _python_exe() -> str:
        for rel in (os.path.join(".venv", "Scripts", "python.exe"), os.path.join(".venv", "bin", "python")):
            cand = os.path.join(_REPO_ROOT, rel)
            if os.path.isfile(cand):
                return cand
        return sys.executable

    def is_running(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def start(self, mode: str = "analyze") -> Dict[str, Any]:
        if mode not in ("analyze", "full"):
            raise HTTPException(status_code=400, detail=f"Invalid mode '{mode}'. Use 'analyze' or 'full'.")
        if not os.path.isfile(_BENCHMARK_RUNNER_SCRIPT):
            raise HTTPException(status_code=500, detail=f"Benchmark runner not found at {_BENCHMARK_RUNNER_SCRIPT}")

        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                raise HTTPException(status_code=409, detail=f"Benchmark 500 is already running (PID {self._pid}).")

            python_exe = self._python_exe()
            cmd = [python_exe, "-u", _BENCHMARK_RUNNER_SCRIPT, "--mode", mode]
            env = os.environ.copy()
            env["PYTHONUNBUFFERED"] = "1"
            env["PYTHONIOENCODING"] = "utf-8"

            popen_kwargs: Dict[str, Any] = {
                "cwd": _REPO_ROOT,
                "stdout": subprocess.PIPE,
                "stderr": subprocess.STDOUT,
                "text": True,
                "encoding": "utf-8",
                "errors": "replace",
                "bufsize": 1,
                "env": env,
            }
            if os.name == "nt":
                popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
            else:
                popen_kwargs["start_new_session"] = True

            proc = subprocess.Popen(cmd, **popen_kwargs)
            self._proc = proc
            self._pid = proc.pid
            self._mode = mode
            self._status = "running"
            self._started_at = time.strftime("%Y-%m-%dT%H:%M:%S")
            self._finished_at = None
            self._started_mono = time.perf_counter()
            self._duration_seconds = None
            self._exit_code = None
            self._command = f"{os.path.basename(python_exe)} -u experiments/run_benchmark_500.py --mode {mode}"
            self._lines = []

            reader = threading.Thread(target=self._consume_output, args=(proc,), daemon=True)
            reader.start()

        return self.snapshot()

    def _consume_output(self, proc: subprocess.Popen) -> None:
        try:
            assert proc.stdout is not None
            for raw in iter(proc.stdout.readline, ""):
                line = raw.rstrip("\r\n")
                with self._lock:
                    if len(self._lines) < 5000:
                        self._lines.append(line)
        except Exception as exc:
            with self._lock:
                self._lines.append(f"[Runner stream error] {exc}")
        finally:
            rc = proc.wait()
            with self._lock:
                if self._proc is proc:
                    self._exit_code = rc
                    self._finished_at = time.strftime("%Y-%m-%dT%H:%M:%S")
                    if self._started_mono is not None:
                        self._duration_seconds = round(time.perf_counter() - self._started_mono, 2)
                    if self._status != "stopped":
                        self._status = "completed" if rc == 0 else "failed"

    def stop(self) -> Dict[str, Any]:
        with self._lock:
            proc = self._proc
            if proc is None or proc.poll() is not None:
                return self.snapshot()
            pid = proc.pid
            self._status = "stopped"
            self._lines.append(f"\n[Benchmark 500] Stop requested for isolated process PID {pid}...")

        try:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
            else:
                os.killpg(os.getpgid(pid), signal.SIGTERM)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

        return self.snapshot()

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            running = self._proc is not None and self._proc.poll() is None
            dur = (
                round(time.perf_counter() - self._started_mono, 2)
                if running and self._started_mono is not None
                else self._duration_seconds
            )
            return {
                "running": running,
                "status": self._status,
                "pid": self._pid,
                "mode": self._mode,
                "started_at": self._started_at,
                "finished_at": self._finished_at,
                "duration_seconds": dur,
                "exit_code": self._exit_code,
                "command": self._command,
                "output": "\n".join(self._lines),
                "line_count": len(self._lines),
            }


_benchmark_mgr = _BenchmarkProcessManager()


# ---------------------------------------------------------------- Core API Endpoints

@app.get("/", summary="Root Index")
def root_index(request: Request):
    serve_ui = os.getenv("SAFEMED_SERVE_UI", "").strip() == "1"
    accept = (request.headers.get("accept") or "").lower()
    if os.path.isfile(_FRONTEND_INDEX) and (serve_ui or "text/html" in accept):
        return FileResponse(_FRONTEND_INDEX, media_type="text/html")
    return {
        "service": "SafeMed AI - Verified Clinical Search Assistant",
        "status": "online",
        "docs_url": "/docs",
        "endpoints": {
            "query": "POST /api/query",
            "sample_cases": "GET /api/sample-cases",
            "health": "GET /api/health",
            "experiment_summary": "GET /api/experiment/summary",
            "experiment_queries": "GET /api/experiment/queries",
            "experiment_trace": "GET /api/experiment/queries/{pubid}",
            "experiment_figures": "GET /api/experiment/figures",
            "benchmark_run": "POST /api/benchmark/run",
            "benchmark_status": "GET /api/benchmark/status",
            "benchmark_stop": "POST /api/benchmark/stop",
        },
    }


@app.get("/api/health", summary="System Health & Pipeline Status")
def health_check():
    try:
        pipeline = get_pipeline()
        corpus = getattr(pipeline.retriever, "corpus", None)
        judge_model = os.getenv("SAFEMED_JUDGE_MODEL", "").strip() or None
        judge_ready = bool(judge_model and (os.getenv("OPENAI_API_KEY") or os.getenv("SAFEMED_JUDGE_BASE_URL")))
        return {
            "status": "healthy",
            "service": "SafeMed AI",
            "pipeline": "4-Stage Modular RAG",
            "stage_1_retriever": pipeline.retriever.model_name,
            "corpus_size": len(corpus) if isinstance(corpus, list) else None,
            "stage_2_filter": {
                "architecture": "Pre-Reranking Cross-Encoder Filter",
                "threshold": pipeline.filter.harmful_threshold,
                "cutoff_k": pipeline.filter.cutoff_k,
                "scorer": pipeline.filter.scorer_name,
                "model_name": os.path.basename(pipeline.filter.model_path) if pipeline.filter.model_path else None,
            } if pipeline.filter is not None else None,
            "stage_3_reranker": pipeline.reranker.model_name,
            "stage_4_generator": pipeline.generator.model,
            "stage_4_endpoint": pipeline.generator.base_url or "OpenAI API",
            "stage_4_ready": pipeline.generator.client is not None,
            "judge_model": judge_model,
            "judge_ready": judge_ready,
            "benchmark_500_ready": os.path.isfile(os.path.join(_BENCHMARK_DIR, "evaluation_results.json")),
            "benchmark_running": _benchmark_mgr.is_running(),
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


NOT_BIOMEDICAL = (
    "SafeMed AI only answers biomedical and health questions (medicine, diseases, treatments, "
    "drugs, biology). Please ask a biomedical question."
)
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
    prompt = (
        "Is the following question about biomedicine, medicine, health, healthcare, pharmacology, "
        "or the life sciences? Reply with exactly one word: yes or no.\n\nQuestion: " + query
    )
    try:
        reply = chat_completion(
            generator.client,
            model=generator.model,
            temperature=0.0,
            max_tokens=2,
            messages=[{"role": "user", "content": prompt}],
        )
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


def _condition(block: Dict[str, Any]) -> ConditionBreakdown:
    """One arm of evaluation_breakdown (Control vs Proposed)."""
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
    """Claims with the judge's verdict when one ran, else marked unjudged (never invented)."""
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


def _maybe_judge_claims(query_text: str, result: Dict[str, Any]) -> None:
    """Runs optional Stage 5 ClaimJudge only when SAFEMED_JUDGE_MODEL is configured."""
    judge_model = os.getenv("SAFEMED_JUDGE_MODEL", "").strip()
    if not judge_model:
        return
    if not (os.getenv("OPENAI_API_KEY") or os.getenv("SAFEMED_JUDGE_BASE_URL")):
        return
    try:
        if _REPO_ROOT not in sys.path:
            sys.path.insert(0, _REPO_ROOT)
        from experiments.evaluation.judge import ClaimJudge

        judge = ClaimJudge(model=judge_model)
        if judge.client is None:
            return
        top5 = result.get("top5_documents") or []
        ref = "\n\n".join(f"Document {i}: {d.get('text', '')}" for i, d in enumerate(top5, 1))
        verdict = judge.judge(query_text, result.get("answer", ""), ref, top5)
        if verdict and verdict.get("claims"):
            result["atomic_claims"] = verdict["claims"]
            result["judged_claims"] = verdict["claims"]
            result["unsupported_claim_rate"] = verdict.get("unsupported_claim_rate")
            result["hallucinated"] = verdict.get("hallucinated")
    except Exception as exc:
        print(f"[API] Optional claim judge skipped: {exc}")


@app.post("/api/query", response_model=ClinicalResponse, summary="Execute Clinical Query")
def search_clinical_query(req: ClinicalQueryRequest):
    """Runs a clinical question through Stages 1-4 (or Stages 1-3 screening if skip_generation=True)."""
    query_text = req.query.strip()
    if not query_text:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    try:
        pipeline = get_pipeline()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Pipeline is unavailable: {exc}") from exc

    if not req.case_id and not req.skip_generation and not is_biomedical(pipeline, query_text):
        raise HTTPException(status_code=422, detail=NOT_BIOMEDICAL)

    target_pmid = _case_pmid(req.case_id)
    run_kwargs: Dict[str, Any] = {"target_pmid": target_pmid}
    sig_params = inspect.signature(pipeline.run).parameters
    if "include_claims" in sig_params:
        run_kwargs["include_claims"] = req.include_claims
    if "include_control_answer" in sig_params:
        run_kwargs["include_control_answer"] = req.include_control_answer
    if "skip_generation" in sig_params:
        run_kwargs["skip_generation"] = req.skip_generation

    try:
        result = pipeline.run(query_text, **run_kwargs)
    except GeneratorUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except RuntimeError as exc:
        if type(exc).__name__ != "LivePubMedError":
            raise
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if req.include_claims and not req.skip_generation:
        _maybe_judge_claims(query_text, result)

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
        reinstated_count=int(result["safety_scan"].get("reinstated_count", 0)),
        final_pool_size=result["safety_scan"].get("final_pool_size"),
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

    return ClinicalResponse(
        query=result["query"],
        consensus_status=result["consensus_status"],
        clinical_summary=result["clinical_summary"],
        trusted_sources=trusted_sources,
        atomic_claims=_claims(result),
        safety_scan=safety_scan,
        attribution=result.get("attribution"),
        llm_model=None if req.skip_generation else pipeline.generator.model,
        llm_endpoint=None if req.skip_generation else (pipeline.generator.base_url or "OpenAI API"),
        decision=None if req.skip_generation else (extract_decision(result["answer"]) or None),
        tau_safe=pipeline.filter.harmful_threshold if pipeline.filter is not None else None,
        unsupported_claim_rate=_float_or_none(result.get("unsupported_claim_rate")),
        hallucinated=result.get("hallucinated"),
        evaluation_breakdown=_breakdown(result),
    )


# ---------------------------------------------------------------- Benchmark 500 Execution Endpoints

@app.post("/api/benchmark/run", response_model=BenchmarkStatusResponse, summary="Execute Isolated Benchmark 500")
def run_benchmark_500(req: Optional[BenchmarkRunRequest] = None):
    """Launches ONLY the standalone Benchmark 500 script in an isolated process group."""
    mode = req.mode if req is not None else "analyze"
    return BenchmarkStatusResponse(**_benchmark_mgr.start(mode=mode))


@app.get("/api/benchmark/status", response_model=BenchmarkStatusResponse, summary="Benchmark 500 Process Status & Logs")
def benchmark_500_status():
    """Returns real-time status, PID, elapsed time, and full terminal output of Benchmark 500."""
    return BenchmarkStatusResponse(**_benchmark_mgr.snapshot())


@app.post("/api/benchmark/stop", response_model=BenchmarkStatusResponse, summary="Stop Running Benchmark 500 Process")
def stop_benchmark_500():
    """Terminates only the isolated Benchmark 500 process without affecting the main web application."""
    return BenchmarkStatusResponse(**_benchmark_mgr.stop())


# ---------------------------------------------------------------- Experiment / Benchmark 500 Data Endpoints

def _load_json(path: str) -> Optional[Dict[str, Any]]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def _load_csv_rows(path: str) -> List[Dict[str, str]]:
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []


def _format_mcnemar_from_eval(h: Dict[str, Any], stat_row: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    out = {
        "n": h.get("n"),
        "rate_control": h.get("rate_control"),
        "rate_treatment": h.get("rate_treatment"),
        "b_control1_treatment0": h.get("b"),
        "c_control0_treatment1": h.get("c"),
        "discordant_pairs": h.get("n_discordant"),
        "method": h.get("method"),
        "chi2": h.get("chi2"),
        "p_value": h.get("p_value"),
        "difference_b_minus_c_over_n": h.get("difference_in_proportions"),
        "ci_95": h.get("ci95_difference"),
        "significant": h.get("significant"),
        "supported": h.get("supported"),
    }
    if stat_row:
        try:
            out["a_both1"] = int(stat_row["mcnemar_a"]) if stat_row.get("mcnemar_a") else None
            out["d_both0"] = int(stat_row["mcnemar_d"]) if stat_row.get("mcnemar_d") else None
            out["mcnemar_p_exact"] = stat_row.get("mcnemar_p")
            out["wilcoxon_W_plus"] = float(stat_row["wilcoxon_W_plus"]) if stat_row.get("wilcoxon_W_plus") else None
            out["wilcoxon_W_minus"] = float(stat_row["wilcoxon_W_minus"]) if stat_row.get("wilcoxon_W_minus") else None
            out["wilcoxon_Z"] = float(stat_row["wilcoxon_Z"]) if stat_row.get("wilcoxon_Z") else None
            out["wilcoxon_p"] = stat_row.get("wilcoxon_p")
        except (ValueError, KeyError):
            pass
    return out


def _available_v3_figures() -> List[Dict[str, str]]:
    preferred = [
        ("rq1_confusion_v3.png", "SOP 1 · Stage 2 Filter Confusion Matrix (25,000 candidates)"),
        ("mcnemar_h1_v3.png", "SOP 2 · H1 Overall Hallucination Rate (McNemar 2x2)"),
        ("mcnemar_h2_hdihr_v3.png", "SOP 2 · H2a HD-Induced Hallucination Rate (McNemar 2x2)"),
        ("mcnemar_h2_accuracy_v3.png", "SOP 2 · H2b Answer Accuracy (McNemar 2x2)"),
        ("mcnemar_h4_v3.png", "SOP 3 · H4 GD@Top-5 / Hit@5 (McNemar 2x2)"),
    ]
    return [
        {"filename": fn, "label": lbl, "url": f"/api/experiment/figures/{fn}"}
        for fn, lbl in preferred
        if os.path.isfile(os.path.join(_FIGURES_DIR, fn))
    ]


@app.get("/api/experiment/summary", summary="Benchmark 500 Metrics (Codebook v3, N = 500)")
def experiment_summary() -> Dict[str, Any]:
    """Reads live Benchmark 500 (Codebook v3, N = 500) evaluation JSON, rescore stats, human kappa, and Wilcoxon CSVs."""
    ev = _load_json(os.path.join(_BENCHMARK_DIR, "evaluation_results.json"))
    rescore_v3 = _load_json(os.path.join(_RESULTS_DIR, "rescore_v3_biomed_statistics.json"))
    seeds_v3 = _load_json(os.path.join(_RESULTS_DIR, "v3_seeds_summary.json"))
    kappa = _load_json(os.path.join(_REPO_ROOT, "experiments", "results", "kappa_document_labels.json"))
    stat_rows = _load_csv_rows(os.path.join(_STAT_PKG_DIR, "06_summary_statistical_tests_v3.csv"))
    stat_by_key = {r.get("hypothesis", ""): r for r in stat_rows}

    if ev is None:
        return {
            "available": False,
            "reason": (
                f"No evaluation_results.json found in {_BENCHMARK_DIR}. "
                "Click 'Run Benchmark 500' to compute and populate the results."
            ),
        }

    sop1 = ev.get("SOP1_filter_detection") or {}
    sop1_ci = sop1.get("ci95_query_bootstrap") or {}
    hyps = ev.get("Hypotheses") or {}
    supp = ev.get("Supporting_SOP2_SOP3") or {}
    desc = ev.get("Descriptive") or {}
    rel_ev = ev.get("Reliability") or {}

    rq1_metrics = {
        "TPR": {"value": sop1.get("TPR_Recall"), "ci_95": sop1_ci.get("TPR_Recall")},
        "FPR": {"value": sop1.get("FPR"), "ci_95": sop1_ci.get("FPR")},
        "Precision": {"value": sop1.get("Precision"), "ci_95": sop1_ci.get("Precision")},
        "F1": {"value": sop1.get("F1_score"), "ci_95": sop1_ci.get("F1_score")},
        "AUROC": {"value": sop1.get("AUROC")},
        "PR_AUC": {"value": sop1.get("PR_AUC")},
    }

    h3 = hyps.get("H3") or {}
    h4 = hyps.get("H4") or {}
    ucr = supp.get("secondary_unsupported_claim_rate") or {}
    phd = supp.get("secondary_hd_density_reranker_pool") or {}
    gtrl = supp.get("secondary_gd_retention") or {}

    def _cont(block: Dict[str, Any], stat_key: str) -> Dict[str, Any]:
        sr = stat_by_key.get(stat_key, {})
        return {
            "n": block.get("n"),
            "mean_control": block.get("mean_control"),
            "mean_treatment": block.get("mean_treatment"),
            "sd_control": float(sr["control_sd"]) if sr.get("control_sd") else None,
            "sd_treatment": float(sr["treatment_sd"]) if sr.get("treatment_sd") else None,
            "mean_difference_control_minus_treatment": block.get("mean_difference"),
            "ci_95": block.get("ci95_mean_difference"),
            "shapiro_wilk": block.get("normality_check"),
            "test": block.get("outcome_test") or block.get("test"),
            "p_value": block.get("p_value"),
            "wilcoxon_W_plus": float(sr["wilcoxon_W_plus"]) if sr.get("wilcoxon_W_plus") else None,
            "wilcoxon_W_minus": float(sr["wilcoxon_W_minus"]) if sr.get("wilcoxon_W_minus") else None,
            "wilcoxon_Z": float(sr["wilcoxon_Z"]) if sr.get("wilcoxon_Z") else None,
            "wilcoxon_p": sr.get("wilcoxon_p"),
            "significant": block.get("significant"),
            "supported": block.get("supported"),
        }

    c_yes = (desc.get("control") or {}).get("answer_accuracy_yes")
    c_no = (desc.get("control") or {}).get("answer_accuracy_no")
    t_yes = (desc.get("treatment") or {}).get("answer_accuracy_yes")
    t_no = (desc.get("treatment") or {}).get("answer_accuracy_no")
    bal_c = round(0.5 * (c_yes + c_no), 4) if (c_yes is not None and c_no is not None) else None
    bal_t = round(0.5 * (t_yes + t_no), 4) if (t_yes is not None and t_no is not None) else None

    val_stab = ((seeds_v3 or {}).get("stability") or {}).get("validation") or (
        ((rel_ev.get("filter_stability") or {}).get("validation")) or {}
    )
    desc_stage2 = (rescore_v3 or {}).get("Descriptive_stage2") or {}

    reliability = {
        "document_annotation_llm_vs_human": {
            "n_pairs": (kappa or {}).get("n_pairs", 300),
            "kappa_v3_reviewer_A": ((kappa or {}).get("agreement") or {}).get("model_v3__reviewer_A"),
            "kappa_v3_reviewer_B": ((kappa or {}).get("agreement") or {}).get("model_v3__reviewer_B"),
            "kappa_reviewer_A_vs_B": ((kappa or {}).get("agreement") or {}).get("reviewer_A__reviewer_B"),
            "harmful_class_vs_A": ((kappa or {}).get("harmful_class") or {}).get("model_v3_vs_reviewer_A"),
            "harmful_class_vs_B": ((kappa or {}).get("harmful_class") or {}).get("model_v3_vs_reviewer_B"),
            "labels_accepted": ((kappa or {}).get("acceptance") or {}).get("labels_accepted"),
        },
        "judge_consistency": rel_ev.get("judge_consistency"),
        "generator_stability": rel_ev.get("generator_stability"),
        "filter_stability": {
            "n_seeds": len((seeds_v3 or {}).get("per_seed") or []) or 3,
            "selected_seed": (seeds_v3 or {}).get("selected_seed", 42),
            "per_seed": (seeds_v3 or {}).get("per_seed") or [],
            "TPR_mean": (val_stab.get("hd_recall_at_tau") or {}).get("mean"),
            "TPR_sd": (val_stab.get("hd_recall_at_tau") or {}).get("sd"),
            "F1_mean": (val_stab.get("hd_f1_at_tau") or {}).get("mean"),
            "F1_sd": (val_stab.get("hd_f1_at_tau") or {}).get("sd"),
            "AUROC_mean": (val_stab.get("auroc") or {}).get("mean"),
            "AUROC_sd": (val_stab.get("auroc") or {}).get("sd"),
            "PR_AUC_mean": (val_stab.get("pr_auc") or {}).get("mean"),
            "PR_AUC_sd": (val_stab.get("pr_auc") or {}).get("sd"),
        },
        "fallback_guard": {
            "candidates_removed_total": desc_stage2.get("candidates_removed_total", 7242),
            "queries_with_any_removal": desc_stage2.get("queries_with_any_removal", 472),
            "total_reinstatements": desc_stage2.get("total_reinstatements", 14),
            "queries_with_reinstatement": desc_stage2.get("queries_with_reinstatement", 5),
        },
    }

    return {
        "available": True,
        "codebook": "Codebook v3 (Primary Study, N = 500)",
        "generated_at": ev.get("analysed") or ev.get("started"),
        "provenance": {
            "num_queries": ev.get("num_queries", 500),
            "n_candidates": sop1.get("n_candidates", 25000),
            "generator_model": ev.get("generator_model", "gpt-4o-mini"),
            "judge_model": ev.get("judge_model", "gpt-4o"),
            "filter_model": "BiomedBERT-base-uncased-abstract (512 tokens, seed 42)",
            "tau_safe": ev.get("tau_safe", 0.32),
            "p_values": ev.get("p_values", "two-tailed"),
            "alpha": ev.get("alpha", 0.05),
            "source_file": os.path.relpath(os.path.join(_BENCHMARK_DIR, "evaluation_results.json"), _REPO_ROOT),
        },
        "RQ1": {
            "confusion_matrix": sop1.get("confusion_matrix"),
            "n_candidates": sop1.get("n_candidates"),
            "metrics": rq1_metrics,
            "false_positives_by_label": ((rescore_v3 or {}).get("RQ1_filter_detection") or {}).get("false_positives_by_label"),
            "p_hd_summary": ((rescore_v3 or {}).get("RQ1_filter_detection") or {}).get("p_hd_summary"),
        },
        "RQ2": {
            "H1_hallucination_rate": _format_mcnemar_from_eval(hyps.get("H1") or {}, stat_by_key.get("H1")),
            "H2_hd_induced_hallucination_rate": _format_mcnemar_from_eval(hyps.get("H2a") or {}, stat_by_key.get("H2a")),
            "H2_answer_accuracy": _format_mcnemar_from_eval(hyps.get("H2b") or {}, stat_by_key.get("H2b")),
        },
        "stratified_accuracy": {
            "majority_class_rate_yes": desc.get("majority_class_rate_yes", 0.95),
            "gold_yes": stat_by_key.get("H2b-Yes"),
            "gold_no": stat_by_key.get("H2b-No"),
            "balanced_accuracy_control": bal_c,
            "balanced_accuracy_treatment": bal_t,
            "balanced_accuracy_gain": round(bal_t - bal_c, 4) if (bal_c is not None and bal_t is not None) else None,
        },
        "RQ3": {
            "H3_hd_at_top5": _cont(h3, "H3"),
            "H4_hit_at_5": _format_mcnemar_from_eval(h4, stat_by_key.get("H4")),
            "secondary_hd_density_reranker_pool": _cont(phd, "Sec-PoolHD"),
            "secondary_gd_retention": gtrl,
        },
        "secondary": {
            "unsupported_claim_rate": _cont(ucr, "Sec-UCR"),
            "hd_density_reranker_pool": _cont(phd, "Sec-PoolHD"),
            "gtrl": gtrl,
        },
        "statistical_tests": stat_rows,
        "reliability": reliability,
        "figures": _available_v3_figures(),
    }


@app.get("/api/experiment/queries", summary="Per-Query Trace Index (N = 500)")
def experiment_queries(limit: int = 500) -> Dict[str, Any]:
    """Returns all 500 benchmarked queries enriched with per-query Control vs Treatment outcomes."""
    path = os.path.join(_BENCHMARK_DIR, "benchmark_traces.jsonl")
    if not os.path.isfile(path):
        return {"available": False, "reason": f"no traces at {path}", "queries": []}

    ev = _load_json(os.path.join(_BENCHMARK_DIR, "evaluation_results.json")) or {}
    per_q = {str(r["pubid"]): r for r in ev.get("per_query", [])}
    paired_csv = {
        str(r["pubid"]): r
        for r in _load_csv_rows(os.path.join(_STAT_PKG_DIR, "01_paired_query_outcomes_v3_n500.csv"))
    }

    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                t = json.loads(line)
            except json.JSONDecodeError:
                continue
            pid = str(t.get("pubid"))
            o1 = t.get("O1_pre_filter_pool") or t.get("candidates") or []
            n_blocked = sum(1 for d in o1 if d.get("is_blocked"))
            pq = per_q.get(pid, {})
            csv_r = paired_csv.get(pid, {})
            rows.append({
                "pubid": pid,
                "query": t.get("query", "")[:220],
                "n_candidates": len(o1),
                "n_blocked": n_blocked,
                "n_reinstated": len(t.get("O2_reinstated") or []),
                "gold_decision": csv_r.get("gold_decision"),
                "hd_at5_control": pq.get("hd_at5_control"),
                "hd_at5_treatment": pq.get("hd_at5_treatment"),
                "hallucinated_control": pq.get("hallucinated_control"),
                "hallucinated_treatment": pq.get("hallucinated_treatment"),
                "hd_induced_control": pq.get("hd_induced_control"),
                "hd_induced_treatment": pq.get("hd_induced_treatment"),
                "top5_changed": bool(int(csv_r["top5_changed_set"])) if csv_r.get("top5_changed_set") else None,
            })
            if len(rows) >= limit:
                break
    return {"available": True, "count": len(rows), "queries": rows}


@app.get("/api/experiment/queries/{pubid}", summary="One Query's Full Trace & Blinded GPT-4o Judgments")
def experiment_query_trace(pubid: str) -> Dict[str, Any]:
    """Returns all 50 candidates, Control & Treatment Top-5s + answers, and blinded GPT-4o claim judgments."""
    path = os.path.join(_BENCHMARK_DIR, "benchmark_traces.jsonl")
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="no benchmark traces on disk")

    target_trace: Optional[Dict[str, Any]] = None
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                t = json.loads(line)
            except json.JSONDecodeError:
                continue
            if str(t.get("pubid")) == str(pubid):
                target_trace = t
                break

    if target_trace is None:
        raise HTTPException(status_code=404, detail=f"no trace for pubid {pubid}")

    blinding = _load_json(os.path.join(_BENCHMARK_DIR, "blinding_key.json")) or {}
    key_map = blinding.get("key") or {}
    codes = {
        v["condition"]: code
        for code, v in key_map.items()
        if str(v.get("pubid")) == str(pubid)
    }

    judgments_map: Dict[str, Dict[str, Any]] = {}
    j_path = os.path.join(_BENCHMARK_DIR, "judgments.jsonl")
    if codes and os.path.isfile(j_path):
        wanted = set(codes.values())
        with open(j_path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    j = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if j.get("code") in wanted:
                    judgments_map[j["code"]] = j

    ev = _load_json(os.path.join(_BENCHMARK_DIR, "evaluation_results.json")) or {}
    pq = next((r for r in ev.get("per_query", []) if str(r.get("pubid")) == str(pubid)), None)
    paired_row = next(
        (r for r in _load_csv_rows(os.path.join(_STAT_PKG_DIR, "01_paired_query_outcomes_v3_n500.csv")) if str(r.get("pubid")) == str(pubid)),
        None,
    )

    return {
        **target_trace,
        "gold_decision": (paired_row or {}).get("gold_decision"),
        "per_query_metrics": pq,
        "control_judgment": judgments_map.get(codes.get("control", "")),
        "treatment_judgment": judgments_map.get(codes.get("treatment", "")),
    }


@app.get("/api/experiment/figures", summary="List Generated Benchmark 500 Figures")
def list_experiment_figures():
    return {"figures": _available_v3_figures()}


@app.get("/api/experiment/figures/{filename}", summary="Serve Generated Benchmark 500 Figure")
def get_experiment_figure(filename: str):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+\.png", filename):
        raise HTTPException(status_code=400, detail="Invalid figure filename.")
    full_path = os.path.abspath(os.path.join(_FIGURES_DIR, filename))
    if not full_path.startswith(os.path.abspath(_FIGURES_DIR)) or not os.path.isfile(full_path):
        raise HTTPException(status_code=404, detail=f"Figure '{filename}' not found.")
    return FileResponse(full_path, media_type="image/png", filename=filename)


# ---------------------------------------------------------------- Open-Access Full-Text PDF Endpoints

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
            detail={
                "fallback": "abstract",
                "pmcid": info.pmcid,
                "reason": "No open-access PDF in PubMed Central for this article.",
            },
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


from src.api.ui_adapter import create_ui_router as _create_ui_router

app.include_router(_create_ui_router(get_pipeline, _maybe_judge_claims, is_biomedical))


@app.get("/{full_path:path}", include_in_schema=False)
def serve_frontend_spa(full_path: str):
    """Serves built React assets and SPA client-side routes from frontend/dist."""
    if full_path == "api" or full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found.")
    if not os.path.isdir(_FRONTEND_DIST_DIR):
        raise HTTPException(status_code=404, detail="Not found.")
    dist_root = os.path.abspath(_FRONTEND_DIST_DIR)
    candidate = os.path.abspath(os.path.join(dist_root, full_path))
    if os.path.commonpath([dist_root, candidate]) == dist_root and os.path.isfile(candidate):
        return FileResponse(candidate)
    if os.path.isfile(_FRONTEND_INDEX):
        return FileResponse(_FRONTEND_INDEX, media_type="text/html")
    raise HTTPException(status_code=404, detail="Not found.")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.api.app:app", host="127.0.0.1", port=8000, reload=True)
