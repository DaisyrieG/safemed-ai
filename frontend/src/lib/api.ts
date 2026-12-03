/**
 * SafeMed AI API client for the backend at http://127.0.0.1:8000.
 */

export const API_BASE = window.location.port === '8000' ? '' : 'http://127.0.0.1:8000'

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

export interface AtomicClaim {
  text: string
  label: 'supported' | 'unsupported' | 'contradicted' | 'unjudged'
  cited_docs: number[]
  rationale?: string | null
}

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
  corpus_size?: number | null
  stage_2_filter: {
    architecture: string
    threshold: number
    cutoff_k: number
    scorer?: string | null
    model_name?: string | null
  } | null
  stage_3_reranker: string
  stage_4_generator: string
  stage_4_endpoint?: string
  stage_4_ready?: boolean
  judge_model?: string | null
  judge_ready?: boolean
  benchmark_500_ready?: boolean
  benchmark_running?: boolean
}

export interface ClinicalQueryOptions {
  include_claims?: boolean
  include_control_answer?: boolean
  skip_generation?: boolean
}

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

export async function executeClinicalQuery(
  query: string,
  case_id?: string,
  options?: ClinicalQueryOptions,
): Promise<ClinicalResponse> {
  const res = await fetch(`${API_BASE}/api/query`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query: query.trim(),
      case_id,
      include_claims: options?.include_claims ?? false,
      include_control_answer: options?.include_control_answer ?? false,
      skip_generation: options?.skip_generation ?? false,
    }),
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

export async function fetchFullTextStatus(pmid: string): Promise<FullTextStatus> {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(pmid)}/fulltext`)
  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    throw new Error(typeof data.detail === 'string' ? data.detail : `Server responded with status ${res.status}`)
  }
  return await res.json()
}

/* ---------------------------------------------------------------- Benchmark 500 & Experiment API */

export interface ExperimentFigure {
  filename: string
  label: string
  url: string
}

export interface ExperimentSummary {
  available: boolean
  codebook?: string
  reason?: string
  generated_at?: string | null
  provenance?: Record<string, any> | null
  reliability?: Record<string, any> | null
  RQ1?: Record<string, any> | null
  RQ2?: Record<string, any> | null
  RQ3?: Record<string, any> | null
  stratified_accuracy?: Record<string, any> | null
  secondary?: Record<string, any> | null
  statistical_tests?: Array<Record<string, string>>
  figures?: ExperimentFigure[]
}

export interface ExperimentQueryRow {
  pubid: string
  query: string
  n_candidates: number
  n_blocked?: number
  n_reinstated?: number
  gold_decision?: string | null
  hd_at5_control?: number | null
  hd_at5_treatment?: number | null
  hallucinated_control?: number | null
  hallucinated_treatment?: number | null
  hd_induced_control?: number | null
  hd_induced_treatment?: number | null
  top5_changed?: boolean | null
}

export interface BenchmarkStatus {
  running: boolean
  status: 'idle' | 'running' | 'completed' | 'failed' | 'stopped'
  pid?: number | null
  mode?: string | null
  started_at?: string | null
  finished_at?: string | null
  duration_seconds?: number | null
  exit_code?: number | null
  command?: string | null
  output: string
  line_count: number
}

export async function fetchExperimentSummary(): Promise<ExperimentSummary> {
  const res = await fetch(`${API_BASE}/api/experiment/summary`)
  if (!res.ok) throw new Error('Could not load the Benchmark 500 summary')
  return res.json()
}

export async function fetchExperimentQueries(
  limit = 500,
): Promise<{ available: boolean; count?: number; reason?: string; queries: ExperimentQueryRow[] }> {
  const res = await fetch(`${API_BASE}/api/experiment/queries?limit=${limit}`)
  if (!res.ok) throw new Error('Could not load the Benchmark 500 query list')
  return res.json()
}

export async function fetchExperimentTrace(pubid: string): Promise<Record<string, any>> {
  const res = await fetch(`${API_BASE}/api/experiment/queries/${encodeURIComponent(pubid)}`)
  if (!res.ok) throw new Error(`No trace for ${pubid}`)
  return res.json()
}

export async function runBenchmark500(mode: 'analyze' | 'full' = 'analyze'): Promise<BenchmarkStatus> {
  const res = await fetch(`${API_BASE}/api/benchmark/run`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mode }),
  })
  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    throw new Error(data.detail || `Failed to start Benchmark 500 (HTTP ${res.status})`)
  }
  return res.json()
}

export async function fetchBenchmarkStatus(): Promise<BenchmarkStatus> {
  const res = await fetch(`${API_BASE}/api/benchmark/status`)
  if (!res.ok) throw new Error(`Failed to fetch Benchmark 500 status (HTTP ${res.status})`)
  return res.json()
}

export async function stopBenchmark500(): Promise<BenchmarkStatus> {
  const res = await fetch(`${API_BASE}/api/benchmark/stop`, { method: 'POST' })
  if (!res.ok) throw new Error(`Failed to stop Benchmark 500 (HTTP ${res.status})`)
  return res.json()
}
