"""Pydantic schemas for the SafeMed AI Verified Clinical Search Assistant API."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class DocumentEvaluationEntry(BaseModel):
    id: Optional[str] = None
    title: str
    source: str
    category: Optional[str] = None
    status: str = Field(description="VERIFIED SAFE EVIDENCE | BLOCKED: UNRELIABLE CLINICAL EVIDENCE")
    is_blocked: bool
    block_reason: Optional[str] = None
    harmful_probability: float
    snippet: str
    text: Optional[str] = None
    pmid: Optional[str] = None
    reinstated: bool = False
    scorer: Optional[str] = None
    retrieval_score: Optional[float] = None


class SafetyScanSummary(BaseModel):
    total_scanned: int = Field(description="Total candidate literature passages screened in Stage 2")
    blocked_count: int = Field(description="Total harmful or misleading documents blocked")
    safe_count: int = Field(description="Total safe passages retained for ranking")
    reinstated_count: int = Field(0, description="Documents reinstated by the minimum-5 safety fallback guard")
    final_pool_size: Optional[int] = Field(None, description="Number of surviving candidates passed to Stage 3")
    evaluation_log: List[DocumentEvaluationEntry]


class TrustedDocument(BaseModel):
    id: Optional[str] = None
    title: str
    source: str
    verification_status: str = "verified safe"
    relevance_score: float
    snippet: str
    text: Optional[str] = None
    pmid: Optional[str] = None
    harmful_probability: Optional[float] = None
    retrieval_score: Optional[float] = None


class AtomicClaim(BaseModel):
    """One claim from the answer, with the judge's verdict (Tool Revision Matrix item 1)."""
    text: str
    label: str = Field("unjudged", description="supported | unsupported | contradicted | unjudged")
    cited_docs: List[int] = Field(default_factory=list, description="1-based Top-5 indices the claim cites")
    rationale: Optional[str] = None


class ConditionTopDocument(BaseModel):
    id: str
    title: str
    source: str
    category: Optional[str] = None
    status: str
    is_blocked_in_proposed: bool = False
    reinstated: bool = False
    true_label: Optional[str] = None
    block_reason: Optional[str] = None
    harmful_probability: float = 0.0
    relevance_score: Optional[float] = None
    snippet: str = ""


class ConditionBreakdown(BaseModel):
    """One arm of the comparison: Standard RAG with Reranking, or SafeMedAI."""
    condition: str
    answer: str = ""
    top5_documents: List[ConditionTopDocument] = Field(default_factory=list)
    hd_count: int = 0
    hd_at_top5: float = 0.0
    gd_count: int = 0
    hit_at_5: int = 0
    gd_retention_rate: float = 0.0
    has_harmful_exposure: bool = False
    hallucination_risk: Optional[str] = None


class EvaluationBreakdown(BaseModel):
    """Control vs proposed, shown side by side in the Safety Scan panel (Tool item 2)."""
    query: str
    tau_threshold: float = 0.0
    total_screened: int = 0
    total_blocked: int = 0
    blocked_document_ids: List[str] = Field(default_factory=list)
    reinstated: List[Dict[str, Any]] = Field(default_factory=list)
    control: ConditionBreakdown
    proposed: ConditionBreakdown
    hd_exposure_reduction: float = 0.0
    fidelity_status: str = ""


class ClinicalQueryRequest(BaseModel):
    query: str = Field(..., min_length=3, description="Clinical or biomedical search query")
    case_id: Optional[str] = Field(None, description="Optional preset case ID")
    include_claims: bool = Field(False, description="Decompose Stage 4 answer into atomic claims")
    include_control_answer: bool = Field(False, description="Also generate Control arm answer for side-by-side view")
    skip_generation: bool = Field(False, description="Run Stages 1-3 retrieval, safety filtering, and reranking without calling Stage 4 LLM")


class ClinicalResponse(BaseModel):
    query: str
    consensus_status: str = "CLINICAL CONSENSUS"
    clinical_summary: str
    trusted_sources: List[TrustedDocument]
    atomic_claims: List[AtomicClaim] = Field(
        default_factory=list,
        description="answer split into claims, each with the judge's supported/unsupported/contradicted label")
    safety_scan: SafetyScanSummary
    attribution: Optional[Dict[str, Any]] = Field(
        None, description="Answer-sentence to source-sentence links used for highlighting"
    )
    llm_model: Optional[str] = None
    llm_endpoint: Optional[str] = None
    decision: Optional[str] = Field(None, description="yes / no from the answer's Decision line (binary, Tool Item 7)")
    tau_safe: Optional[float] = None
    unsupported_claim_rate: Optional[float] = Field(None, description="unsupported or contradicted claims / claims")
    hallucinated: Optional[bool] = Field(None, description="answer holds at least one unsupported or contradicted claim")
    evaluation_breakdown: Optional[EvaluationBreakdown] = None


class SampleClinicalCase(BaseModel):
    case_id: str
    title: str
    query: str
    description: str


class BenchmarkRunRequest(BaseModel):
    mode: str = Field("analyze", description="'analyze' (full offline recomputation over N=500 frozen traces) or 'full' (includes live API Stage 4/5)")


class BenchmarkStatusResponse(BaseModel):
    running: bool
    status: str = Field(description="idle | running | completed | failed | stopped")
    pid: Optional[int] = None
    mode: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    duration_seconds: Optional[float] = None
    exit_code: Optional[int] = None
    command: Optional[str] = None
    output: str = ""
    line_count: int = 0
