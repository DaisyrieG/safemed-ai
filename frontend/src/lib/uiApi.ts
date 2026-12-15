export interface HealthInfo {
  status: string;
  corpus_size?: number;
  tau_safe?: number;
}

export interface ConditionSummary {
  hallucinated: number;
  hd_induced: number;
  ucr: number;
  n_claims: number;
  n_supported: number;
  n_unsupported: number;
  n_contradicted: number;
  hd_count: number;
  hd_at5: number;
  gd_count: number;
  hit: number;
}

export interface BenchmarkRecordRow {
  idx: number;
  qid: string;
  pubid: string;
  question: string;
  tau_safe: number;
  tp: number;
  fp: number;
  fn: number;
  tn: number;
  blocked: number;
  reinstated: number;
  survivors: number;
  pool_size: number;
  not_ranked: number;
  hd_total: number;
  gd_total: number;
  gd_filtered: number;
  top5_changed: boolean;
  control: ConditionSummary;
  treatment: ConditionSummary;
}

export interface FeaturedExample {
  pubid: string;
  qid: string;
  topic: string;
  question: string;
  blocked: number;
  reinstated: number;
  control_hallucinated: number;
  treatment_hallucinated: number;
}

export interface SummaryMetric {
  control: number;
  treatment: number;
  rel_change_pct: number;
}

export interface RecordsListResponse {
  available: boolean;
  summary: {
    total_queries: number;
    corpus_size: number;
    tau_safe: number;
    hallucination_rate: SummaryMetric;
    hd_induced_rate: SummaryMetric;
    hd_at5: SummaryMetric;
    ucr: SummaryMetric;
    hit_at5: SummaryMetric;
  };
  total: number;
  total_all?: number;
  page: number;
  page_size: number;
  total_pages: number;
  records: BenchmarkRecordRow[];
  featured: FeaturedExample[];
}

export interface CandidateItem {
  pos: number;
  id: string;
  sid: string;
  pmid: string | null;
  pubmed_url: string | null;
  title: string;
  study_type: string;
  abstract: string[];
  risk: number;
  retrieval: number;
  rerank: number | null;
  blocked: boolean;
  reinstated: boolean;
  state: 'Used' | 'Put back' | 'Ranked, not used' | 'Not ranked' | 'Filtered out';
  treat_rank: number | null;
  ctrl_rank: number | null;
  label: 'G' | 'M' | 'H' | null;
}

export interface SentenceItem {
  idx: number;
  text: string;
  cited: number[];
  supported_by: [number, number, number][];
}

export interface ClaimItem {
  idx: number;
  claim: string;
  status: 'SUPPORTED' | 'UNSUPPORTED' | 'CONTRADICTED';
  reasoning: string;
  sentence: number;
  cited: number[];
  evidence: [number, number] | null;
  induced_by: number | null;
}

export interface ConditionDetail extends ConditionSummary {
  answer: string;
  sentences: SentenceItem[];
  claims: ClaimItem[];
  top5: number[];
}

export interface QueryViewData {
  is_benchmark: boolean;
  has_control: boolean;
  run_id?: string;
  qid: string;
  pubid: string | null;
  question: string;
  tau_safe: number;
  tp?: number;
  fp?: number;
  fn?: number;
  tn?: number;
  blocked: number;
  reinstated: number;
  survivors: number;
  pool_size: number;
  not_ranked: number;
  hd_total?: number;
  gd_total?: number;
  gd_filtered?: number;
  candidates: CandidateItem[];
  control_top5?: number[];
  treatment: ConditionDetail;
  control: ConditionDetail | null;
}

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body && typeof body.detail === 'string') msg = body.detail;
    } catch {
      // ignore json parse failure
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export function fetchHealth(): Promise<HealthInfo> {
  return fetchJson<HealthInfo>('/api/health');
}

export function fetchRecords(params: {
  q?: string;
  filters?: string[];
  sort?: string | null;
  dir?: 'asc' | 'desc';
  page?: number;
  page_size?: number;
}): Promise<RecordsListResponse> {
  const sp = new URLSearchParams();
  if (params.q) sp.set('q', params.q);
  if (params.filters && params.filters.length) sp.set('filters', params.filters.join(','));
  if (params.sort) sp.set('sort', params.sort);
  if (params.dir) sp.set('dir', params.dir);
  if (params.page) sp.set('page', String(params.page));
  if (params.page_size) sp.set('page_size', String(params.page_size));
  const qs = sp.toString();
  return fetchJson<RecordsListResponse>(`/api/ui/records${qs ? `?${qs}` : ''}`);
}

export function buildExportCsvUrl(params: {
  q?: string;
  filters?: string[];
  sort?: string | null;
  dir?: 'asc' | 'desc';
}): string {
  const sp = new URLSearchParams();
  if (params.q) sp.set('q', params.q);
  if (params.filters && params.filters.length) sp.set('filters', params.filters.join(','));
  if (params.sort) sp.set('sort', params.sort);
  if (params.dir) sp.set('dir', params.dir);
  const qs = sp.toString();
  return `/api/ui/records/export.csv${qs ? `?${qs}` : ''}`;
}

export function fetchRecordDetail(pubid: string): Promise<QueryViewData> {
  return fetchJson<QueryViewData>(`/api/ui/records/${encodeURIComponent(pubid)}`);
}

export function runLiveQuery(query: string, includeControl = false): Promise<QueryViewData> {
  return fetchJson<QueryViewData>('/api/ui/query', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, include_control: includeControl }),
  });
}

export function runOnDemandCompare(runId: string): Promise<{ run_id: string; control: ConditionDetail }> {
  return fetchJson<{ run_id: string; control: ConditionDetail }>('/api/ui/compare', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ run_id: runId }),
  });
}
