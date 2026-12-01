/**
 * SafeMed AI API client for the backend at http://127.0.0.1:8000.
 */

export interface DocumentEvaluationEntry {
  id?: string
  title: string
  source: string
  category?: string | null
  status: string
  is_blocked: boolean
  block_reason?: string | null
  harmful_probability: number
  snippet: string
  text?: string | null
  pmid?: string | null
  reinstated?: boolean
  scorer?: string | null
  retrieval_score?: number | null
}

export interface SafetyScanSummary {
  total_scanned: number
  blocked_count: number
  safe_count: number
  reinstated_count?: number
  final_pool_size?: number
  evaluation_log: DocumentEvaluationEntry[]
}

export interface TrustedDocument {
  id?: string
  title: string
  source: string
  verification_status: string
  relevance_score: number
  snippet: string
  text?: string | null
  pmid?: string | null
  harmful_probability?: number | null
  retrieval_score?: number | null
}

export interface AttributionSupport {
  source: number
  sentence: number
  score: number
}

export interface AttributionAnswerSentence {
  index: number
  text: string
  cited: number[]
  supported_by: AttributionSupport[]
}

export interface AttributionSourceSentence {
  text: string
  answer_sentences: number[]
  score: number
}

export interface Attribution {
  method: 'embedding' | 'lexical'
  threshold: number
  answer_sentences: AttributionAnswerSentence[]
  sources: { rank: number; sentences: AttributionSourceSentence[] }[]
}

/** One claim of the answer with the judge's verdict (Tool Revision Matrix item 1).
 *  `label` is "unjudged" when no judge ran; a verdict is never inferred. */
export interface AtomicClaim {
  text: string
  label: 'supported' | 'unsupported' | 'contradicted' | 'unjudged'
  cited_docs: number[]
  rationale?: string | null
}

/** One condition's Top-5, as built by experiments/rag/pipeline.py (Tool Revision Matrix item 2). */
export interface ConditionTopDocument {
  id: string
  title: string
  source: string
  category: string | null
  status: string
  is_blocked_in_proposed: boolean
  reinstated: boolean
  true_label?: string | null
  block_reason?: string | null
  harmful_probability: number
  relevance_score: number | null
  snippet: string
}

export interface ConditionBreakdown {
  condition: string
  answer: string
  top5_documents: ConditionTopDocument[]
  hd_count: number
  hd_at_top5: number
  gd_count: number
  hit_at_5: number
  gd_retention_rate: number
  has_harmful_exposure: boolean
  hallucination_risk?: string
}

export interface EvaluationBreakdown {
  query: string
  tau_threshold: number
  total_screened: number
  total_blocked: number
  blocked_document_ids: string[]
  reinstated: Array<{ id?: string; title?: string; harmful_probability?: number; block_reason?: string | null }>
  control: ConditionBreakdown
  proposed: ConditionBreakdown
  hd_exposure_reduction: number
  fidelity_status: string
}

export interface ClinicalResponse {
  query: string
  consensus_status: string
  clinical_summary: string
  trusted_sources: TrustedDocument[]
  atomic_claims: AtomicClaim[]
  safety_scan: SafetyScanSummary
  attribution?: Attribution | null
  llm_model?: string | null
  llm_endpoint?: string | null
  decision?: string | null
  tau_safe?: number | null
  unsupported_claim_rate?: number | null
  hallucinated?: boolean | null
  evaluation_breakdown?: EvaluationBreakdown | null
}

export interface SampleCase {
  case_id: string
  title: string
  query: string
  description: string
}

export interface SystemHealth {
  status: string
  service: string
  pipeline: string
  stage_1_retriever: string
  stage_2_filter: {
    architecture: string
    threshold: number
    cutoff_k: number
    scorer?: string | null
  }
  stage_3_reranker: string
  stage_4_generator: string
  stage_4_endpoint?: string
  stage_4_ready?: boolean
}

const API_BASE = window.location.port === '8000' ? '' : 'http://127.0.0.1:8000'

export async function fetchHealth(): Promise<SystemHealth> {
  const res = await fetch(`${API_BASE}/api/health`)
  if (!res.ok) throw new Error(`Health check failed with HTTP ${res.status}`)
  return res.json()
}

export async function fetchSampleCases(): Promise<SampleCase[]> {
  const res = await fetch(`${API_BASE}/api/sample-cases`)
  if (!res.ok) throw new Error(`Failed to load preset cases with HTTP ${res.status}`)
  return res.json()
}

export async function executeClinicalQuery(query: string, case_id?: string): Promise<ClinicalResponse> {
  const res = await fetch(`${API_BASE}/api/query`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query: query.trim(), case_id }),
  })

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}))
    throw new Error(errorData.detail || `Server responded with status ${res.status}`)
  }

  return await res.json()
}

export interface HighlightedPdf {
  url: string
  found: number
  requested: number
  firstPage: number
}

/**
 * Fetches the article's open-access PDF with the given sentences highlighted.
 * Throws with the server's reason (e.g. no open-access PDF) so the UI can fall back to the abstract.
 */
export async function fetchHighlightedPdf(pmid: string, sentences: string[], notes: string[]): Promise<HighlightedPdf> {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(pmid)}/highlighted-pdf`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sentences, notes }),
  })
  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    const detail = data.detail
    throw new Error(typeof detail === 'string' ? detail : detail?.reason || `Server responded with status ${res.status}`)
  }
  const blob = await res.blob()
  return {
    url: URL.createObjectURL(blob),
    found: Number(res.headers.get('X-Highlights-Found') ?? 0),
    requested: Number(res.headers.get('X-Highlights-Requested') ?? 0),
    firstPage: Number(res.headers.get('X-First-Page') ?? 1),
  }
}

export interface FullTextStatus {
  pmid: string
  pmcid?: string | null
  is_open_access: boolean
  license?: string | null
  has_pdf: boolean
  error?: string | null
}

/** Whether the article has an open-access PDF in PubMed Central (the backend downloads and caches it). */
export async function fetchFullTextStatus(pmid: string): Promise<FullTextStatus> {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(pmid)}/fulltext`)
  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    throw new Error(typeof data.detail === 'string' ? data.detail : `Server responded with status ${res.status}`)
  }
  return await res.json()
}

/* ---------------------------------------------------------------- Tool Revision Matrix item 6 */

export interface ExperimentSummary {
  available: boolean
  reason?: string
  generated_at?: string | null
  provenance?: Record<string, unknown> | null
  reliability?: Record<string, unknown> | null
  RQ1?: Record<string, unknown> | null
  RQ2?: Record<string, unknown> | null
  RQ3?: Record<string, unknown> | null
  secondary?: Record<string, unknown> | null
  hypotheses?: Record<string, unknown> | null
  reanalysis?: Record<string, unknown> | null
}

export interface ExperimentQueryRow {
  pubid: string
  query: string
  n_candidates: number
}

export async function fetchExperimentSummary(): Promise<ExperimentSummary> {
  const res = await fetch(`${API_BASE}/api/experiment/summary`)
  if (!res.ok) throw new Error('Could not load the benchmark summary')
  return res.json()
}

export async function fetchExperimentQueries(limit = 500): Promise<{ available: boolean; count?: number; reason?: string; queries: ExperimentQueryRow[] }> {
  const res = await fetch(`${API_BASE}/api/experiment/queries?limit=${limit}`)
  if (!res.ok) throw new Error('Could not load the query list')
  return res.json()
}

export async function fetchExperimentTrace(pubid: string): Promise<Record<string, any>> {
  const res = await fetch(`${API_BASE}/api/experiment/queries/${encodeURIComponent(pubid)}`)
  if (!res.ok) throw new Error(`No trace for ${pubid}`)
  return res.json()
}
