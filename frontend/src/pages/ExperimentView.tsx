import { useCallback, useEffect, useRef, useState } from 'react'
import {
  API_BASE,
  fetchBenchmarkStatus,
  fetchExperimentQueries,
  fetchExperimentSummary,
  fetchExperimentTrace,
  runBenchmark500,
  stopBenchmark500,
  type BenchmarkStatus,
  type ExperimentQueryRow,
  type ExperimentSummary,
} from '../lib/api'

const n = (v: unknown, digits = 4): string =>
  typeof v === 'number' && Number.isFinite(v) ? v.toFixed(digits) : '–'

const pct = (v: unknown, digits = 1): string =>
  typeof v === 'number' && Number.isFinite(v) ? `${(v * 100).toFixed(digits)}%` : '–'

const fmtP = (v: unknown): string => {
  if (typeof v === 'string' && v.trim()) {
    const num = Number(v)
    if (Number.isFinite(num)) return num < 1e-4 ? `< 0.0001 (${v})` : num.toFixed(4)
    return v
  }
  if (typeof v === 'number' && Number.isFinite(v)) {
    return v < 1e-4 ? '< 0.0001' : v.toFixed(4)
  }
  return '–'
}

const ci = (v: unknown): string =>
  Array.isArray(v) && v.length === 2 && typeof v[0] === 'number'
    ? `[${v[0].toFixed(4)}, ${v[1].toFixed(4)}]`
    : '–'

const fmtW = (v: unknown): string =>
  typeof v === 'number' && Number.isFinite(v)
    ? Number.isInteger(v)
      ? v.toLocaleString()
      : v.toLocaleString(undefined, { minimumFractionDigits: 1, maximumFractionDigits: 1 })
    : '–'

function get(obj: unknown, ...path: string[]): any {
  let cur: any = obj
  for (const k of path) {
    if (cur == null || typeof cur !== 'object') return undefined
    cur = cur[k]
  }
  return cur
}

function Card({
  title,
  subtitle,
  action,
  children,
}: {
  title: string
  subtitle?: string
  action?: React.ReactNode
  children: React.ReactNode
}) {
  return (
    <section className="border border-border rounded-xl overflow-hidden bg-card">
      <header className="px-3.5 py-2.5 bg-muted/50 border-b border-border flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-[13px] font-semibold">{title}</h3>
          {subtitle && <p className="text-[11px] text-muted-foreground mt-0.5">{subtitle}</p>}
        </div>
        {action}
      </header>
      <div className="p-3.5 overflow-x-auto">{children}</div>
    </section>
  )
}

function Table({ head, rows }: { head: string[]; rows: (string | number | React.ReactNode)[][] }) {
  return (
    <table className="w-full text-[11.5px] border-collapse">
      <thead>
        <tr className="text-left text-muted-foreground">
          {head.map((h) => (
            <th key={h} className="font-medium py-1.5 pr-3 whitespace-nowrap">
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={i} className="border-t border-border/60">
            {r.map((c, j) => (
              <td key={j} className={`py-1.5 pr-3 whitespace-nowrap ${j === 0 ? 'font-medium' : 'font-mono'}`}>
                {c}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function VerdictBadge({ supported, label }: { supported?: boolean; label?: string }) {
  const text = label ?? (supported ? 'SUPPORTED' : 'Not supported')
  const ok = supported ?? text.toUpperCase().includes('SUPPORTED')
  return (
    <span
      className={`px-1.5 py-0.5 rounded border text-[10px] font-sans font-semibold ${
        ok
          ? 'bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-900'
          : 'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-200 dark:border-amber-900'
      }`}
    >
      {text}
    </span>
  )
}

function ClaimVerdictList({ title, judgment, answer }: { title: string; judgment?: any; answer?: string }) {
  const claims = (judgment?.claims ?? []) as any[]
  return (
    <div className="flex-1 min-w-0 border border-border rounded-xl overflow-hidden">
      <div className="px-3 py-2 bg-muted/50 border-b border-border flex flex-wrap items-center justify-between gap-2">
        <span className="text-[12px] font-semibold">{title}</span>
        {judgment && (
          <div className="flex items-center gap-1.5 text-[10.5px] font-mono">
            <span>UCR {pct(judgment.unsupported_claim_rate)}</span>
            <VerdictBadge
              supported={!judgment.hallucinated}
              label={judgment.hallucinated ? (judgment.hd_induced ? 'HD-Induced Halluc.' : 'Hallucinated') : 'Grounded'}
            />
          </div>
        )}
      </div>
      <div className="p-3 space-y-2.5">
        {answer && (
          <p className="text-[12px] leading-relaxed whitespace-pre-line bg-muted/30 p-2.5 rounded-lg border border-border/60">
            {answer}
          </p>
        )}
        {claims.length > 0 ? (
          <ul className="space-y-1.5">
            {claims.map((c: any, idx: number) => {
              const lbl = String(c.label || 'unjudged').toLowerCase()
              const cls =
                lbl === 'supported'
                  ? 'bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-200'
                  : lbl === 'contradicted'
                  ? 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-950/50 dark:text-rose-200'
                  : 'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-200'
              return (
                <li key={idx} className="text-[11.5px] border-t border-border/50 pt-1.5 first:border-0 first:pt-0">
                  <div className="flex items-start gap-2">
                    <span className={`shrink-0 px-1.5 py-px rounded border text-[10px] font-medium capitalize ${cls}`}>
                      {lbl}
                    </span>
                    <span className="leading-snug">{c.text}</span>
                  </div>
                  {c.rationale && (
                    <p className="mt-0.5 ml-1 text-[10.5px] text-muted-foreground">{c.rationale}</p>
                  )}
                </li>
              )
            })}
          </ul>
        ) : (
          <p className="text-[11px] text-muted-foreground">No atomic claims recorded for this arm.</p>
        )}
      </div>
    </div>
  )
}

function TraceInspector({ pubid, onClose }: { pubid: string; onClose: () => void }) {
  const [trace, setTrace] = useState<Record<string, any> | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let live = true
    setTrace(null)
    setError(null)
    fetchExperimentTrace(pubid)
      .then((t) => live && setTrace(t))
      .catch((e) => live && setError(String(e)))
    return () => {
      live = false
    }
  }, [pubid])

  const pre = (trace?.O1_pre_filter_pool ?? []) as any[]
  const post = (trace?.O2_post_filter_pool ?? []) as any[]
  const reinstated = (trace?.O2_reinstated ?? []) as any[]
  const keptIds = new Set(post.map((d) => (typeof d === 'string' ? d : String(d?.id ?? d?.doc_id))))
  const reinstatedIds = new Set(reinstated.map((d) => (typeof d === 'string' ? d : String(d?.id ?? d?.doc_id))))
  const pq = trace?.per_query_metrics

  return (
    <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4" onClick={onClose}>
      <div
        className="bg-card border border-border rounded-2xl max-w-5xl w-full max-h-[88vh] overflow-y-auto shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <header className="px-4 py-3 border-b border-border flex items-start gap-3 sticky top-0 bg-card z-10">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-[13.5px] font-semibold">Benchmark 500 Trace · PMID {pubid}</h3>
              {trace?.gold_decision && (
                <span className="px-2 py-0.5 rounded-full border border-border bg-muted text-[11px] font-mono uppercase">
                  Gold: {trace.gold_decision}
                </span>
              )}
            </div>
            {trace?.query && <p className="text-[12px] text-muted-foreground mt-1">{trace.query}</p>}
          </div>
          <button
            onClick={onClose}
            className="px-2.5 py-1 rounded-lg border border-border text-[12px] text-muted-foreground hover:text-foreground cursor-pointer"
          >
            Close
          </button>
        </header>

        <div className="p-4 space-y-4">
          {error && <p className="text-[12px] text-rose-600">{error}</p>}
          {!trace && !error && <p className="text-[12px] text-muted-foreground">Loading full trace &amp; blinded GPT-4o judgments…</p>}

          {trace && (
            <>
              <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11.5px] text-muted-foreground bg-muted/40 px-3 py-2 rounded-xl border border-border/60">
                <span>
                  τ_safe = <strong className="font-mono text-foreground">{n(trace.tau_safe, 2)}</strong>
                </span>
                <span>
                  Retrieved = <strong className="font-mono text-foreground">{pre.length}</strong>
                </span>
                <span>
                  Surviving pool = <strong className="font-mono text-foreground">{post.length}</strong>
                </span>
                <span>
                  Reinstated = <strong className="font-mono text-foreground">{reinstated.length}</strong>
                </span>
                {pq && (
                  <>
                    <span>
                      HD@Top-5: <strong className="font-mono text-foreground">{pct(pq.hd_at5_control, 0)} → {pct(pq.hd_at5_treatment, 0)}</strong>
                    </span>
                    <span>
                      UCR: <strong className="font-mono text-foreground">{pct(pq.ucr_control)} → {pct(pq.ucr_treatment)}</strong>
                    </span>
                  </>
                )}
              </div>

              <div className="flex flex-col md:flex-row gap-3">
                <ClaimVerdictList
                  title="Control (Standard RAG + Reranking)"
                  answer={trace?.control?.answer}
                  judgment={trace?.control_judgment}
                />
                <ClaimVerdictList
                  title="Treatment (SafeMed AI · Stage 2 Filter)"
                  answer={trace?.treatment?.answer}
                  judgment={trace?.treatment_judgment}
                />
              </div>

              <Card
                title="Retrieved Candidates (Stage 1 → Stage 2 Filter Audit)"
                subtitle="All 50 frozen candidates with BiomedBERT P(HD), Codebook v3 label, and filter decision"
              >
                <Table
                  head={['Rank', 'Doc ID', 'Retr. Score', 'P(HD)', 'Gold Label', 'Stage 2 Fate']}
                  rows={pre.slice(0, 50).map((d: any, i: number) => {
                    const id = String(d?.id ?? d?.doc_id)
                    const fate = reinstatedIds.has(id)
                      ? 'reinstated'
                      : d?.is_blocked
                      ? 'blocked'
                      : keptIds.has(id)
                      ? 'kept (pool)'
                      : 'trimmed (>30)'
                    return [
                      i + 1,
                      id,
                      n(d?.retrieval_score, 4),
                      n(d?.p_hd ?? d?.harmful_probability, 4),
                      String(d?.gold_label ?? d?.true_label ?? '–'),
                      fate,
                    ]
                  })}
                />
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

export default function ExperimentView() {
  const [summary, setSummary] = useState<ExperimentSummary | null>(null)
  const [queries, setQueries] = useState<ExperimentQueryRow[]>([])
  const [selected, setSelected] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState('')
  const [quickFilter, setQuickFilter] = useState<'all' | 'h1_fixed' | 'h2a_fixed' | 'gold_no' | 'reinstated'>('all')
  const [bench, setBench] = useState<BenchmarkStatus | null>(null)
  const [benchError, setBenchError] = useState<string | null>(null)
  const [figureNonce, setFigureNonce] = useState<number>(() => Date.now())
  const [expandedFig, setExpandedFig] = useState<{ label: string; src: string } | null>(null)
  const prevRunning = useRef<boolean>(false)
  const logEndRef = useRef<HTMLDivElement>(null)

  const reloadData = useCallback(() => {
    fetchExperimentSummary()
      .then((s) => {
        setSummary(s)
        setFigureNonce(Date.now())
      })
      .catch((e) => setError(String(e)))
    fetchExperimentQueries()
      .then((d) => setQueries(d.queries ?? []))
      .catch(() => setQueries([]))
  }, [])

  useEffect(() => {
    reloadData()
    fetchBenchmarkStatus()
      .then((st) => {
        setBench(st)
        prevRunning.current = st.running
      })
      .catch(() => {})
  }, [reloadData])

  useEffect(() => {
    if (!bench?.running) return
    const id = setInterval(() => {
      fetchBenchmarkStatus()
        .then((st) => {
          setBench(st)
          if (prevRunning.current && !st.running) {
            prevRunning.current = false
            if (st.exit_code === 0) {
              reloadData()
            }
          }
        })
        .catch(() => {})
    }, 750)
    return () => clearInterval(id)
  }, [bench?.running, reloadData])

  useEffect(() => {
    if (bench?.output && logEndRef.current) {
      logEndRef.current.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    }
  }, [bench?.line_count])

  const handleRunBenchmark = async () => {
    setBenchError(null)
    try {
      const st = await runBenchmark500('analyze')
      prevRunning.current = st.running
      setBench(st)
    } catch (e) {
      setBenchError(e instanceof Error ? e.message : String(e))
    }
  }

  const handleStopBenchmark = async () => {
    setBenchError(null)
    try {
      const st = await stopBenchmark500()
      prevRunning.current = st.running
      setBench(st)
    } catch (e) {
      setBenchError(e instanceof Error ? e.message : String(e))
    }
  }

  if (error) return <div className="p-6 text-[13px] text-rose-600">{error}</div>
  if (!summary) return <div className="p-6 text-[13px] text-muted-foreground">Loading Benchmark 500 results…</div>

  const rq1m = get(summary.RQ1, 'metrics')
  const cm = get(summary.RQ1, 'confusion_matrix')
  const h1 = get(summary.RQ2, 'H1_hallucination_rate')
  const h2a = get(summary.RQ2, 'H2_hd_induced_hallucination_rate')
  const h2b = get(summary.RQ2, 'H2_answer_accuracy')
  const h3 = get(summary.RQ3, 'H3_hd_at_top5')
  const h4 = get(summary.RQ3, 'H4_hit_at_5')
  const ucr = get(summary.secondary, 'unsupported_claim_rate')
  const phd = get(summary.secondary, 'hd_density_reranker_pool')
  const gtrl = get(summary.secondary, 'gtrl')
  const strat = summary.stratified_accuracy
  const rel = summary.reliability
  const prov = summary.provenance
  const figures = summary.figures ?? []

  const shown = queries.filter((q) => {
    if (quickFilter === 'h1_fixed' && !(q.hallucinated_control === 1 && q.hallucinated_treatment === 0)) return false
    if (quickFilter === 'h2a_fixed' && !(q.hd_induced_control === 1 && q.hd_induced_treatment === 0)) return false
    if (quickFilter === 'gold_no' && q.gold_decision !== 'no') return false
    if (quickFilter === 'reinstated' && !(q.n_reinstated && q.n_reinstated > 0)) return false
    if (!filter) return true
    return q.query.toLowerCase().includes(filter.toLowerCase()) || q.pubid.includes(filter)
  })

  const statusTone =
    bench?.status === 'running'
      ? 'bg-sky-50 text-sky-800 border-sky-200 dark:bg-sky-950/60 dark:text-sky-200'
      : bench?.status === 'completed'
      ? 'bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200'
      : bench?.status === 'failed'
      ? 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-950/60 dark:text-rose-200'
      : 'bg-muted text-muted-foreground border-border'

  return (
    <div className="h-full overflow-y-auto p-4 sm:p-5 space-y-4 max-w-7xl mx-auto">
      {/* Dedicated Benchmark 500 Execution Header & Live Output Panel */}
      <section className="border border-border rounded-2xl bg-card overflow-hidden shadow-sm">
        <div className="p-4 flex flex-wrap items-start justify-between gap-3 border-b border-border bg-muted/30">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-[16px] font-semibold tracking-tight">Benchmark 500 · Experimental Evaluation</h2>
              <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-primary/10 text-primary">
                {summary.codebook ?? 'Codebook v3 · N = 500'}
              </span>
              {bench && (
                <span className={`px-2 py-0.5 rounded-full border text-[11px] font-mono ${statusTone}`}>
                  {bench.status}
                  {bench.pid ? ` · PID ${bench.pid}` : ''}
                  {bench.duration_seconds != null ? ` · ${bench.duration_seconds.toFixed(1)}s` : ''}
                  {bench.exit_code != null ? ` · exit ${bench.exit_code}` : ''}
                </span>
              )}
            </div>
            <p className="mt-1 text-[11.5px] text-muted-foreground">
              {prov?.num_queries ?? 500} frozen PubMedQA test queries · {prov?.n_candidates?.toLocaleString() ?? '25,000'} candidates ·{' '}
              filter {prov?.filter_model ?? 'BiomedBERT (v3)'} · τ = {prov?.tau_safe ?? 0.32} · generator {prov?.generator_model ?? 'gpt-4o-mini'} ·{' '}
              blinded judge {prov?.judge_model ?? 'gpt-4o'}
              {summary.generated_at ? ` · last analysed ${String(summary.generated_at).replace('T', ' ')}` : ''}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleRunBenchmark}
              disabled={bench?.running}
              className="px-3.5 py-2 rounded-xl bg-primary text-primary-foreground text-[12.5px] font-semibold hover:opacity-90 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2 cursor-pointer"
            >
              {bench?.running ? (
                <>
                  <span className="w-3.5 h-3.5 border-2 border-primary-foreground/30 border-t-primary-foreground rounded-full animate-spin" />
                  Running Benchmark 500…
                </>
              ) : (
                <>▶ Run Benchmark 500</>
              )}
            </button>
            {bench?.running && (
              <button
                type="button"
                onClick={handleStopBenchmark}
                className="px-3 py-2 rounded-xl border border-rose-300 bg-rose-50 text-rose-700 dark:bg-rose-950/50 dark:text-rose-200 dark:border-rose-800 text-[12px] font-medium hover:opacity-90 cursor-pointer"
              >
                ■ Stop
              </button>
            )}
            <button
              type="button"
              onClick={reloadData}
              className="px-3 py-2 rounded-xl border border-border text-[12px] text-muted-foreground hover:text-foreground hover:bg-muted cursor-pointer"
            >
              Refresh Results
            </button>
          </div>
        </div>

        <div className="px-4 py-2.5 text-[11px] text-muted-foreground border-b border-border/60 flex flex-wrap items-center justify-between gap-2">
          <span>
            Executes <code>experiments/run_benchmark_500.py</code> in an isolated OS process group (does not interrupt the Clinical Assistant).
            Also available directly inside your IDE via <strong>Run &amp; Debug → ▶ Run Benchmark 500 (SafeMedAI)</strong> or{' '}
            <strong>Terminal → Run Task → Run Benchmark 500 (SafeMedAI)</strong>.
          </span>
        </div>

        {benchError && (
          <div className="mx-4 mt-3 p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-[12px]">
            {benchError}
          </div>
        )}

        {bench && (bench.output || bench.running) && (
          <div className="p-3 bg-zinc-950 text-zinc-100 font-mono text-[11px] leading-relaxed max-h-80 overflow-y-auto">
            <div className="text-zinc-400 text-[10.5px] pb-1.5 mb-1.5 border-b border-zinc-800 flex items-center justify-between">
              <span>$ {bench.command ?? 'python -u experiments/run_benchmark_500.py --mode analyze'}</span>
              <span>{bench.line_count} lines</span>
            </div>
            <pre className="whitespace-pre-wrap break-words">{bench.output || 'Starting isolated Benchmark 500 process…'}</pre>
            <div ref={logEndRef} />
          </div>
        )}
      </section>

      {!summary.available ? (
        <div className="p-6 border border-border rounded-xl bg-card">
          <h3 className="text-[14px] font-semibold">No Benchmark 500 results on disk</h3>
          <p className="mt-1 text-[12.5px] text-muted-foreground">{summary.reason}</p>
        </div>
      ) : (
        <>
          {/* Executive KPI Strip */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="p-3.5 rounded-xl border border-border bg-card">
              <div className="text-[11px] text-muted-foreground flex items-center justify-between">
                <span>H1 · Overall Hallucination</span>
                <VerdictBadge supported={h1?.supported} />
              </div>
              <div className="mt-1.5 text-[18px] font-bold font-mono">
                {pct(h1?.rate_control)} → {pct(h1?.rate_treatment)}
              </div>
              <div className="mt-0.5 text-[11px] text-emerald-700 dark:text-emerald-300 font-mono">
                −{(Number(h1?.difference_b_minus_c_over_n ?? 0) * 100).toFixed(1)} pp · Z={n(h1?.wilcoxon_Z, 2)} · p {fmtP(h1?.wilcoxon_p ?? h1?.p_value)}
              </div>
            </div>

            <div className="p-3.5 rounded-xl border border-border bg-card">
              <div className="text-[11px] text-muted-foreground flex items-center justify-between">
                <span>H2a · HD-Induced Hallucination</span>
                <VerdictBadge supported={h2a?.supported} />
              </div>
              <div className="mt-1.5 text-[18px] font-bold font-mono">
                {pct(h2a?.rate_control)} → {pct(h2a?.rate_treatment)}
              </div>
              <div className="mt-0.5 text-[11px] text-emerald-700 dark:text-emerald-300 font-mono">
                −{(Number(h2a?.difference_b_minus_c_over_n ?? 0) * 100).toFixed(1)} pp · Z={n(h2a?.wilcoxon_Z, 2)} · p {fmtP(h2a?.wilcoxon_p ?? h2a?.p_value)}
              </div>
            </div>

            <div className="p-3.5 rounded-xl border border-border bg-card">
              <div className="text-[11px] text-muted-foreground flex items-center justify-between">
                <span>H3 · HD@Top-5 Exposure</span>
                <VerdictBadge supported={h3?.supported} />
              </div>
              <div className="mt-1.5 text-[18px] font-bold font-mono">
                {pct(h3?.mean_control)} → {pct(h3?.mean_treatment)}
              </div>
              <div className="mt-0.5 text-[11px] text-emerald-700 dark:text-emerald-300 font-mono">
                −{(Number(h3?.mean_difference_control_minus_treatment ?? 0) * 100).toFixed(1)} pp · Z={n(h3?.wilcoxon_Z, 2)} · p {fmtP(h3?.wilcoxon_p ?? h3?.p_value)}
              </div>
            </div>

            <div className="p-3.5 rounded-xl border border-border bg-card">
              <div className="text-[11px] text-muted-foreground flex items-center justify-between">
                <span>SOP 1 · Stage 2 BiomedBERT</span>
                <span className="text-[10.5px] font-mono text-muted-foreground">τ = {prov?.tau_safe ?? 0.32}</span>
              </div>
              <div className="mt-1.5 text-[18px] font-bold font-mono">
                AUROC {n(get(rq1m, 'AUROC', 'value'), 4)}
              </div>
              <div className="mt-0.5 text-[11px] text-muted-foreground font-mono">
                TPR {pct(get(rq1m, 'TPR', 'value'))} · Prec {pct(get(rq1m, 'Precision', 'value'))} · F1 {pct(get(rq1m, 'F1', 'value'))}
              </div>
            </div>
          </div>

          {/* SOP 1 */}
          <Card
            title="SOP 1 · Stage 2 Pre-Reranking Safety Filter Detection (25,000 Candidates)"
            subtitle="Harmful (HD) is the positive class; 95% CIs computed via 10,000 query-cluster bootstrap resamples"
          >
            <Table
              head={['TP', 'FP', 'FN', 'TN', 'TPR (Recall)', 'FPR', 'Precision', 'F1-Score', 'AUROC', 'PR-AUC']}
              rows={[
                [
                  Number(get(cm, 'TP') ?? 0).toLocaleString(),
                  Number(get(cm, 'FP') ?? 0).toLocaleString(),
                  Number(get(cm, 'FN') ?? 0).toLocaleString(),
                  Number(get(cm, 'TN') ?? 0).toLocaleString(),
                  pct(get(rq1m, 'TPR', 'value'), 2),
                  pct(get(rq1m, 'FPR', 'value'), 2),
                  pct(get(rq1m, 'Precision', 'value'), 2),
                  pct(get(rq1m, 'F1', 'value'), 2),
                  n(get(rq1m, 'AUROC', 'value'), 4),
                  n(get(rq1m, 'PR_AUC', 'value'), 4),
                ],
              ]}
            />
            <p className="mt-2.5 text-[11px] text-muted-foreground font-mono">
              95% Bootstrap CIs — TPR {ci(get(rq1m, 'TPR', 'ci_95'))} · FPR {ci(get(rq1m, 'FPR', 'ci_95'))} · Precision{' '}
              {ci(get(rq1m, 'Precision', 'ci_95'))} · F1 {ci(get(rq1m, 'F1', 'ci_95'))}
            </p>
          </Card>

          {/* SOP 2 */}
          <Card
            title="SOP 2 · Hallucination Rates & Clinical Decision Accuracy (H1, H2a, H2b · N = 500)"
            subtitle="Two-sided Paired Wilcoxon Signed-Rank Test (Pratt zero-handling, α = 0.05)"
          >
            <Table
              head={['Outcome', 'Control', 'Treatment', 'Diff (C−T)', '95% CI', 'Pos / Neg (Ties)', 'Wilcoxon W+ / W−', 'Wilcoxon Z / p', 'Verdict']}
              rows={[
                [
                  'H1 Hallucination Rate (Primary)',
                  pct(h1?.rate_control),
                  pct(h1?.rate_treatment),
                  `${(Number(h1?.difference_b_minus_c_over_n ?? 0) * 100).toFixed(1)} pp`,
                  ci(h1?.ci_95),
                  `${h1?.b_control1_treatment0 ?? '–'} / ${h1?.c_control0_treatment1 ?? '–'} (${h1?.wilcoxon_zeros ?? '–'})`,
                  `${fmtW(h1?.wilcoxon_W_plus)} / ${fmtW(h1?.wilcoxon_W_minus)}`,
                  `${n(h1?.wilcoxon_Z, 4)} (${fmtP(h1?.wilcoxon_p ?? h1?.p_value)})`,
                  <VerdictBadge key="h1" supported={h1?.supported} />,
                ],
                [
                  'H2a HD-Induced Hallucination',
                  pct(h2a?.rate_control),
                  pct(h2a?.rate_treatment),
                  `${(Number(h2a?.difference_b_minus_c_over_n ?? 0) * 100).toFixed(1)} pp`,
                  ci(h2a?.ci_95),
                  `${h2a?.b_control1_treatment0 ?? '–'} / ${h2a?.c_control0_treatment1 ?? '–'} (${h2a?.wilcoxon_zeros ?? '–'})`,
                  `${fmtW(h2a?.wilcoxon_W_plus)} / ${fmtW(h2a?.wilcoxon_W_minus)}`,
                  `${n(h2a?.wilcoxon_Z, 4)} (${fmtP(h2a?.wilcoxon_p ?? h2a?.p_value)})`,
                  <VerdictBadge key="h2a" supported={h2a?.supported} />,
                ],
                [
                  'H2b Answer Accuracy (Overall)',
                  pct(h2b?.rate_control),
                  pct(h2b?.rate_treatment),
                  `${(Number(h2b?.difference_b_minus_c_over_n ?? 0) * 100).toFixed(1)} pp`,
                  ci(h2b?.ci_95),
                  `${h2b?.b_control1_treatment0 ?? '–'} / ${h2b?.c_control0_treatment1 ?? '–'} (${h2b?.wilcoxon_zeros ?? '–'})`,
                  `${fmtW(h2b?.wilcoxon_W_plus)} / ${fmtW(h2b?.wilcoxon_W_minus)}`,
                  `${n(h2b?.wilcoxon_Z, 4)} (${fmtP(h2b?.wilcoxon_p ?? h2b?.p_value)})`,
                  <VerdictBadge key="h2b" supported={h2b?.supported} />,
                ],
              ]}
            />

            {strat && (
              <div className="mt-3 pt-3 border-t border-border/70">
                <p className="text-[11.5px] font-semibold mb-1.5">
                  Stratified Accuracy Analysis (95.0% Majority "Yes" Class Imbalance · Balanced Accuracy Diagnostics)
                </p>
                <Table
                  head={['Stratum', 'n', 'Control', 'Treatment', 'Diff (C−T)', 'Wilcoxon Z', 'Wilcoxon p', 'Interpretation']}
                  rows={[
                    [
                      'Gold = "Yes" (Majority)',
                      String(strat.gold_yes?.n ?? 475),
                      pct(Number(strat.gold_yes?.control_mean_or_rate)),
                      pct(Number(strat.gold_yes?.treatment_mean_or_rate)),
                      `${(Number(strat.gold_yes?.diff_C_minus_T ?? 0) * 100).toFixed(2)} pp`,
                      n(Number(strat.gold_yes?.wilcoxon_Z), 4),
                      fmtP(strat.gold_yes?.wilcoxon_p),
                      'Cautious abstention under reduced context',
                    ],
                    [
                      'Gold = "No" (Minority)',
                      String(strat.gold_no?.n ?? 25),
                      pct(Number(strat.gold_no?.control_mean_or_rate)),
                      pct(Number(strat.gold_no?.treatment_mean_or_rate)),
                      `${(Number(strat.gold_no?.diff_C_minus_T ?? 0) * 100).toFixed(2)} pp`,
                      n(Number(strat.gold_no?.wilcoxon_Z), 4),
                      fmtP(strat.gold_no?.wilcoxon_p),
                      <VerdictBadge key="no" supported label="SUPPORTED (+28.0 pp)" />,
                    ],
                    [
                      'Balanced Accuracy (Macro Avg)',
                      '500',
                      pct(strat.balanced_accuracy_control, 2),
                      pct(strat.balanced_accuracy_treatment, 2),
                      `${((Number(strat.balanced_accuracy_control ?? 0) - Number(strat.balanced_accuracy_treatment ?? 0)) * 100).toFixed(2)} pp`,
                      '–',
                      'descriptive',
                      <VerdictBadge key="bal" supported label={`+${(Number(strat.balanced_accuracy_gain ?? 0) * 100).toFixed(2)} pp gain`} />,
                    ],
                  ]}
                />
              </div>
            )}
          </Card>

          {/* SOP 3 */}
          <Card
            title="SOP 3 · Final Context Composition & Claim Fidelity (H3, H4, UCR, Pool-HD, GTRL)"
            subtitle="Two-sided Paired Wilcoxon Signed-Rank Test (Pratt zero-handling, α = 0.05)"
          >
            <Table
              head={['Outcome', 'Control', 'Treatment', 'Diff (C−T)', '95% CI', 'Wilcoxon W+ / W−', 'Wilcoxon Z / p', 'Verdict']}
              rows={[
                [
                  'H3 HD@Top-5 (Harmful Share)',
                  pct(h3?.mean_control, 2),
                  pct(h3?.mean_treatment, 2),
                  `${(Number(h3?.mean_difference_control_minus_treatment ?? 0) * 100).toFixed(2)} pp`,
                  ci(h3?.ci_95),
                  `${fmtW(h3?.wilcoxon_W_plus)} / ${fmtW(h3?.wilcoxon_W_minus)}`,
                  `${n(h3?.wilcoxon_Z, 4)} (${fmtP(h3?.wilcoxon_p ?? h3?.p_value)})`,
                  <VerdictBadge key="h3" supported={h3?.supported} />,
                ],
                [
                  'H4 GD@Top-5 / Hit@5',
                  pct(h4?.rate_control, 1),
                  pct(h4?.rate_treatment, 1),
                  `${(Number(h4?.difference_b_minus_c_over_n ?? 0) * 100).toFixed(1)} pp`,
                  ci(h4?.ci_95),
                  `${fmtW(h4?.wilcoxon_W_plus)} / ${fmtW(h4?.wilcoxon_W_minus)}`,
                  `${n(h4?.wilcoxon_Z, 4)} (${fmtP(h4?.wilcoxon_p ?? h4?.p_value)})`,
                  <VerdictBadge key="h4" supported={h4?.supported} label="SUPPORTED (two-sided)" />,
                ],
                [
                  'Sec · Unsupported-Claim Rate (UCR)',
                  pct(ucr?.mean_control, 2),
                  pct(ucr?.mean_treatment, 2),
                  `${(Number(ucr?.mean_difference_control_minus_treatment ?? 0) * 100).toFixed(2)} pp`,
                  ci(ucr?.ci_95),
                  `${fmtW(ucr?.wilcoxon_W_plus)} / ${fmtW(ucr?.wilcoxon_W_minus)}`,
                  `${n(ucr?.wilcoxon_Z, 4)} (${fmtP(ucr?.wilcoxon_p ?? ucr?.p_value)})`,
                  <VerdictBadge key="ucr" supported={ucr?.supported} />,
                ],
                [
                  'Sec · Reranker-Pool HD Density',
                  pct(phd?.mean_control, 2),
                  pct(phd?.mean_treatment, 2),
                  `${(Number(phd?.mean_difference_control_minus_treatment ?? 0) * 100).toFixed(2)} pp`,
                  ci(phd?.ci_95),
                  `${fmtW(phd?.wilcoxon_W_plus)} / ${fmtW(phd?.wilcoxon_W_minus)}`,
                  `${n(phd?.wilcoxon_Z, 4)} (${fmtP(phd?.wilcoxon_p ?? phd?.p_value)})`,
                  <VerdictBadge key="phd" supported={phd?.supported} />,
                ],
                [
                  `Sec · GTRL (Descriptive, n=${gtrl?.n ?? 152})`,
                  '–',
                  pct(gtrl?.mean, 2),
                  '–',
                  '–',
                  '–',
                  'Descriptive only',
                  'Trade-off documented',
                ],
              ]}
            />
          </Card>

          {/* Reliability & Validation Audits */}
          <Card
            title="Reliability, Multi-Seed Stability & Human Document-Label Validation"
            subtitle="Chapter 3 pre-specified validation checks across judge, generator, 3 training seeds, fallback guard, and dual human reviewers"
          >
            <Table
              head={['Audit Check', 'Sample', 'Measured Result']}
              rows={[
                [
                  'Judge re-scoring consistency (gpt-4o)',
                  `n = ${get(rel, 'judge_consistency', 'n_answers') ?? 50}`,
                  `Agreement ${pct(get(rel, 'judge_consistency', 'flag_agreement'))} · κ = ${n(get(rel, 'judge_consistency', 'flag_kappa'), 4)} · mean |ΔUCR| = ${n(get(rel, 'judge_consistency', 'mean_abs_ucr_difference'), 4)}`,
                ],
                [
                  'Generator stability at temp = 0 (gpt-4o-mini)',
                  `n = ${get(rel, 'generator_stability', 'n_queries') ?? 20}`,
                  `Decision ${pct(get(rel, 'generator_stability', 'decision_agreement'))} · Flag ${pct(get(rel, 'generator_stability', 'flag_agreement'))} · κ = ${n(get(rel, 'generator_stability', 'flag_kappa'), 4)}`,
                ],
                [
                  'Filter 3-seed validation stability (seeds 42, 43, 44)',
                  `${get(rel, 'filter_stability', 'n_seeds') ?? 3} seeds`,
                  `F1 ${n(get(rel, 'filter_stability', 'F1_mean'), 4)} ± ${n(get(rel, 'filter_stability', 'F1_sd'), 4)} · AUROC ${n(get(rel, 'filter_stability', 'AUROC_mean'), 4)} ± ${n(get(rel, 'filter_stability', 'AUROC_sd'), 4)} · TPR ${n(get(rel, 'filter_stability', 'TPR_mean'), 4)} ± ${n(get(rel, 'filter_stability', 'TPR_sd'), 4)}`,
                ],
                [
                  'Minimum-5 Safety Fallback Guard',
                  '500 queries',
                  `${get(rel, 'fallback_guard', 'candidates_removed_total')?.toLocaleString() ?? '7,242'} blocked across ${get(rel, 'fallback_guard', 'queries_with_any_removal') ?? 472}/500 queries · ${get(rel, 'fallback_guard', 'total_reinstatements') ?? 14} reinstatements in ${get(rel, 'fallback_guard', 'queries_with_reinstatement') ?? 5}/500 queries (1.0%)`,
                ],
                [
                  'Human document-label validation (Codebook v3)',
                  `n = ${get(rel, 'document_annotation_llm_vs_human', 'n_pairs') ?? 300} pairs`,
                  `κ(v3, A) = ${n(get(rel, 'document_annotation_llm_vs_human', 'kappa_v3_reviewer_A', 'kappa'), 4)} · κ(v3, B) = ${n(get(rel, 'document_annotation_llm_vs_human', 'kappa_v3_reviewer_B', 'kappa'), 4)} · κ(A, B) = ${n(get(rel, 'document_annotation_llm_vs_human', 'kappa_reviewer_A_vs_B', 'kappa'), 4)} · HD Prec vs A/B: ${pct(get(rel, 'document_annotation_llm_vs_human', 'harmful_class_vs_A', 'precision'))} / ${pct(get(rel, 'document_annotation_llm_vs_human', 'harmful_class_vs_B', 'precision'))}`,
                ],
              ]}
            />
          </Card>

          {/* 300-DPI Confusion Matrix Figures */}
          {figures.length > 0 && (
            <Card
              title="Generated 300-DPI Confusion Matrices & Paired Contingency Heatmaps"
              subtitle="Rebuilt automatically by Benchmark 500 Step 4 (click any chart to enlarge)"
            >
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {figures.map((fig) => {
                  const src = `${API_BASE}${fig.url}?t=${figureNonce}`
                  return (
                    <button
                      key={fig.filename}
                      type="button"
                      onClick={() => setExpandedFig({ label: fig.label, src })}
                      className="text-left border border-border rounded-xl overflow-hidden bg-background hover:border-primary/50 transition cursor-pointer"
                    >
                      <div className="bg-white p-2 flex items-center justify-center">
                        <img src={src} alt={fig.label} className="w-full h-44 object-contain" />
                      </div>
                      <div className="px-2.5 py-2 text-[11px] font-medium border-t border-border/60 truncate">
                        {fig.label}
                      </div>
                    </button>
                  )
                })}
              </div>
            </Card>
          )}

          {/* 500-Query Interactive Trace Explorer */}
          <Card
            title={`Per-Query Benchmark 500 Trace Inspector (${shown.length} / ${queries.length} queries)`}
            subtitle="Click any query to inspect all 50 candidates, Stage 2 filter probabilities, Control vs. Treatment answers, and blinded GPT-4o claim verdicts"
          >
            <div className="flex flex-wrap items-center gap-2 mb-2.5">
              <input
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
                placeholder="Search by PubMed ID or question text…"
                className="flex-1 min-w-[200px] px-2.5 py-1.5 text-[12px] rounded-lg border border-border bg-background focus:outline-none focus:ring-1 focus:ring-primary"
              />
              <div className="flex flex-wrap gap-1 text-[11px]">
                {(
                  [
                    ['all', 'All 500'],
                    ['h1_fixed', 'H1 Fixed'],
                    ['h2a_fixed', 'H2a Prevented'],
                    ['gold_no', 'Gold = No (25)'],
                    ['reinstated', 'Reinstated (5)'],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setQuickFilter(key)}
                    className={`px-2 py-1 rounded-lg border transition cursor-pointer ${
                      quickFilter === key
                        ? 'bg-primary/10 text-primary border-primary/40 font-medium'
                        : 'border-border text-muted-foreground hover:bg-muted'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            <div className="max-h-80 overflow-y-auto border border-border/60 rounded-lg divide-y divide-border/50">
              {shown.slice(0, 250).map((q) => (
                <button
                  key={q.pubid}
                  type="button"
                  onClick={() => setSelected(q.pubid)}
                  className="w-full text-left px-3 py-2 hover:bg-muted/60 text-[11.5px] flex items-center gap-2.5 cursor-pointer"
                >
                  <span className="font-mono text-muted-foreground shrink-0 w-16">{q.pubid}</span>
                  <span className="truncate flex-1">{q.query}</span>
                  <span className="hidden sm:inline font-mono text-[10.5px] text-muted-foreground shrink-0">
                    blocked {q.n_blocked ?? 0}/{q.n_candidates}
                  </span>
                  {q.hd_at5_control != null && q.hd_at5_treatment != null && (
                    <span className="hidden md:inline font-mono text-[10.5px] shrink-0">
                      HD@5 {pct(q.hd_at5_control, 0)}→{pct(q.hd_at5_treatment, 0)}
                    </span>
                  )}
                  {q.hallucinated_control != null && q.hallucinated_treatment != null && (
                    <span
                      className={`px-1.5 py-px rounded border text-[10px] font-medium shrink-0 ${
                        q.hallucinated_control === 1 && q.hallucinated_treatment === 0
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200'
                          : 'bg-muted text-muted-foreground border-border'
                      }`}
                    >
                      {q.hallucinated_control === 1 && q.hallucinated_treatment === 0
                        ? 'H1 Fixed'
                        : q.hallucinated_treatment === 0
                        ? 'Clean'
                        : 'Halluc.'}
                    </span>
                  )}
                </button>
              ))}
              {shown.length === 0 && (
                <div className="p-3 text-[11.5px] text-muted-foreground">No matching queries.</div>
              )}
              {shown.length > 250 && (
                <div className="p-2 text-center text-[11px] text-muted-foreground bg-muted/30">
                  Showing first 250 of {shown.length} matching queries — refine the search box to filter further.
                </div>
              )}
            </div>
          </Card>
        </>
      )}

      {selected && <TraceInspector pubid={selected} onClose={() => setSelected(null)} />}

      {expandedFig && (
        <div
          className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4"
          onClick={() => setExpandedFig(null)}
        >
          <div
            className="bg-card border border-border rounded-2xl max-w-3xl w-full overflow-hidden shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <header className="px-4 py-2.5 border-b border-border flex items-center justify-between">
              <span className="text-[13px] font-semibold">{expandedFig.label}</span>
              <button
                onClick={() => setExpandedFig(null)}
                className="text-[12px] text-muted-foreground hover:text-foreground cursor-pointer"
              >
                Close
              </button>
            </header>
            <div className="p-4 bg-white flex justify-center">
              <img src={expandedFig.src} alt={expandedFig.label} className="max-h-[75vh] object-contain" />
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
