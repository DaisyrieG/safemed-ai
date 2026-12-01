import { useEffect, useState } from 'react'
import {
  fetchExperimentQueries,
  fetchExperimentSummary,
  fetchExperimentTrace,
  type ExperimentQueryRow,
  type ExperimentSummary,
} from '../lib/api'

/** Tool Revision Matrix item 6: every SOP measure, plus a clickable per-query trace.
 *  Nothing is computed here — the figures are read from results/ so the tool and the manuscript
 *  cannot disagree. Missing values render as "–" rather than 0, so an absent number is never
 *  mistaken for a measured one. */

const n = (v: unknown, digits = 4): string =>
  typeof v === 'number' && Number.isFinite(v) ? v.toFixed(digits) : '–'

const pct = (v: unknown): string =>
  typeof v === 'number' && Number.isFinite(v) ? `${(v * 100).toFixed(1)}%` : '–'

const ci = (v: unknown): string =>
  Array.isArray(v) && v.length === 2 && typeof v[0] === 'number'
    ? `[${v[0].toFixed(4)}, ${v[1].toFixed(4)}]`
    : '–'

function get(obj: unknown, ...path: string[]): unknown {
  let cur: any = obj
  for (const k of path) {
    if (cur == null || typeof cur !== 'object') return undefined
    cur = cur[k]
  }
  return cur
}

function Card({ title, subtitle, children }: { title: string; subtitle?: string; children: React.ReactNode }) {
  return (
    <section className="border border-border rounded-xl overflow-hidden bg-card">
      <header className="px-3 py-2 bg-muted/50 border-b border-border">
        <h3 className="text-[13px] font-semibold">{title}</h3>
        {subtitle && <p className="text-[11px] text-muted-foreground mt-0.5">{subtitle}</p>}
      </header>
      <div className="p-3 overflow-x-auto">{children}</div>
    </section>
  )
}

function Table({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <table className="w-full text-[11.5px] border-collapse">
      <thead>
        <tr className="text-left text-muted-foreground">
          {head.map((h) => (
            <th key={h} className="font-medium py-1 pr-3 whitespace-nowrap">{h}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={i} className="border-t border-border/60">
            {r.map((c, j) => (
              <td key={j} className={`py-1.5 pr-3 whitespace-nowrap ${j === 0 ? 'font-medium' : 'font-mono'}`}>{c}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function McNemarTable({ block, rows }: { block: unknown; rows: Array<[string, string]> }) {
  return (
    <Table
      head={['Outcome', 'Control', 'Treatment', 'b', 'c', 'Method', 'p', 'Difference', '95% CI']}
      rows={rows.map(([label, key]) => {
        const o = get(block, key)
        return [
          label,
          pct(get(o, 'rate_control')),
          pct(get(o, 'rate_treatment')),
          String(get(o, 'b_control1_treatment0') ?? '–'),
          String(get(o, 'c_control0_treatment1') ?? '–'),
          String(get(o, 'method') ?? '–'),
          n(get(o, 'p_value'), 6),
          n(get(o, 'difference_b_minus_c_over_n')),
          ci(get(o, 'ci_95')),
        ]
      })}
    />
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
  const keptIds = new Set(post.map((d) => String(d?.id ?? d?.doc_id)))
  const reinstatedIds = new Set(reinstated.map((d) => String(d?.id ?? d?.doc_id)))

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4" onClick={onClose}>
      <div
        className="bg-card border border-border rounded-2xl max-w-4xl w-full max-h-[85vh] overflow-y-auto"
        onClick={(e) => e.stopPropagation()}
      >
        <header className="px-4 py-3 border-b border-border flex items-start gap-3 sticky top-0 bg-card">
          <div className="min-w-0 flex-1">
            <h3 className="text-[13px] font-semibold">Trace · pubid {pubid}</h3>
            {trace?.query && <p className="text-[11.5px] text-muted-foreground mt-0.5">{trace.query}</p>}
          </div>
          <button onClick={onClose} className="text-[12px] text-muted-foreground hover:text-foreground cursor-pointer">
            Close
          </button>
        </header>

        <div className="p-4 space-y-3">
          {error && <p className="text-[12px] text-rose-600">{error}</p>}
          {!trace && !error && <p className="text-[12px] text-muted-foreground">Loading…</p>}

          {trace && (
            <>
              <p className="text-[11.5px] text-muted-foreground">
                τ = <span className="font-mono">{n(trace.tau_safe, 2)}</span> · candidates{' '}
                <span className="font-mono">{pre.length}</span> · kept{' '}
                <span className="font-mono">{post.length}</span> · reinstated{' '}
                <span className="font-mono">{reinstated.length}</span>
              </p>

              <Card title="Candidates" subtitle="Every retrieved candidate with its filter probability and fate">
                <Table
                  head={['#', 'P(HD)', 'Gold', 'Fate']}
                  rows={pre.slice(0, 50).map((d: any, i: number) => {
                    const id = String(d?.id ?? d?.doc_id)
                    const fate = reinstatedIds.has(id) ? 'reinstated' : keptIds.has(id) ? 'kept' : 'blocked'
                    return [i + 1, n(d?.p_hd ?? d?.harmful_probability, 4), String(d?.gold_label ?? d?.true_label ?? '–'), fate]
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

  useEffect(() => {
    fetchExperimentSummary().then(setSummary).catch((e) => setError(String(e)))
    fetchExperimentQueries().then((d) => setQueries(d.queries ?? [])).catch(() => setQueries([]))
  }, [])

  if (error) return <div className="p-6 text-[13px] text-rose-600">{error}</div>
  if (!summary) return <div className="p-6 text-[13px] text-muted-foreground">Loading benchmark results…</div>

  if (!summary.available) {
    return (
      <div className="p-6 max-w-2xl">
        <h2 className="text-[15px] font-semibold">No benchmark results yet</h2>
        <p className="mt-2 text-[12.5px] text-muted-foreground leading-relaxed">{summary.reason}</p>
      </div>
    )
  }

  const rq1m = get(summary.RQ1, 'metrics')
  const cm = get(summary.RQ1, 'confusion_matrix')
  const h3 = get(summary.RQ3, 'H3_hd_at_top5')
  const h4 = get(summary.RQ3, 'H4_hit_at_5')
  const rel = summary.reliability
  const shown = queries.filter(
    (q) => !filter || q.query.toLowerCase().includes(filter.toLowerCase()) || q.pubid.includes(filter),
  )

  return (
    <div className="h-full overflow-y-auto p-4 space-y-4">
      <header>
        <h2 className="text-[15px] font-semibold">Experiment view</h2>
        <p className="mt-1 text-[11.5px] text-muted-foreground">
          Read from <code>results/statistical_report.json</code>
          {summary.generated_at && <> · generated {String(summary.generated_at).slice(0, 10)}</>}
          {' · '}generator {String(get(summary.provenance, 'generator_model') ?? '–')}
          {' · '}judge {String(get(summary.provenance, 'judge_model') ?? '–')}
          {' · '}τ {String(get(summary.provenance, 'tau_safe') ?? '–')}
        </p>
      </header>

      <Card
        title="Reliability and validation"
        subtitle="Chapter 3 requires these before any outcome is interpreted"
      >
        <Table
          head={['Check', 'n', 'Result']}
          rows={[
            [
              'Document labels, LLM vs human (κ ≥ 0.80)',
              String(get(rel, 'document_annotation_llm_vs_human', 'n_pairs_in_sheet') ?? '–'),
              String(get(rel, 'document_annotation_llm_vs_human', 'status') ?? '–'),
            ],
            [
              'Judge vs human hallucination scoring',
              '–',
              String(get(rel, 'judge_vs_human', 'status') ?? '–'),
            ],
            [
              'Judge re-scoring consistency',
              String(get(rel, 'judge_consistency', 'n_answers_rescored') ?? '–'),
              `agreement ${n(get(rel, 'judge_consistency', 'answer_flag_agreement'), 2)} · κ ${n(get(rel, 'judge_consistency', 'answer_flag_kappa'), 4)}`,
            ],
            [
              'Generator stability at temperature 0',
              String(get(rel, 'generator_stability', 'n_queries_regenerated') ?? '–'),
              `flag agreement ${n(get(rel, 'generator_stability', 'answer_flag_agreement'), 2)} · κ ${n(get(rel, 'generator_stability', 'answer_flag_kappa'), 4)}`,
            ],
            [
              'Filter 3-seed stability (validation)',
              '3',
              `TPR ${n(get(rel, 'filter_stability', 'TPR_mean'), 4)} ± ${n(get(rel, 'filter_stability', 'TPR_sd'), 4)}`,
            ],
            [
              'Fallback reinstatements',
              '–',
              String(get(rel, 'fallback_guard', 'total_reinstatements') ?? '–'),
            ],
          ]}
        />
      </Card>

      <Card title="RQ1 · Filter detection (descriptive)" subtitle="Harmful is the positive class; CIs resample queries">
        <Table
          head={['TP', 'FP', 'FN', 'TN', 'TPR', 'FPR', 'Precision', 'F1', 'AUROC', 'PR-AUC']}
          rows={[[
            String(get(cm, 'TP') ?? '–'),
            String(get(cm, 'FP') ?? '–'),
            String(get(cm, 'FN') ?? '–'),
            String(get(cm, 'TN') ?? '–'),
            n(get(rq1m, 'TPR', 'value')),
            n(get(rq1m, 'FPR', 'value')),
            n(get(rq1m, 'Precision', 'value')),
            n(get(rq1m, 'F1', 'value')),
            n(get(rq1m, 'AUROC', 'value')),
            n(get(rq1m, 'PR_AUC', 'value')),
          ]]}
        />
        <p className="mt-2 text-[11px] text-muted-foreground">
          95% CIs — TPR {ci(get(rq1m, 'TPR', 'ci_95'))} · Precision {ci(get(rq1m, 'Precision', 'ci_95'))} · AUROC{' '}
          {ci(get(rq1m, 'AUROC', 'ci_95'))} · PR-AUC {ci(get(rq1m, 'PR_AUC', 'ci_95'))}
        </p>
      </Card>

      <Card title="RQ2 · Hallucination and accuracy (H1, H2)" subtitle="McNemar, paired by query">
        <McNemarTable
          block={summary.RQ2}
          rows={[
            ['H1 Hallucination Rate', 'H1_hallucination_rate'],
            ['H2 HD-induced Hallucination Rate', 'H2_hd_induced_hallucination_rate'],
            ['H2 Answer Accuracy', 'H2_answer_accuracy'],
          ]}
        />
      </Card>

      <Card title="RQ3 · Final context composition (H3, H4)">
        <Table
          head={['Outcome', 'Control', 'Treatment', 'Test', 'p', 'Difference', '95% CI']}
          rows={[
            [
              'H3 HD@Top-5',
              n(get(h3, 'mean_control')),
              n(get(h3, 'mean_treatment')),
              String(get(h3, 'test') ?? '–').slice(0, 42),
              n(get(h3, 'p_value'), 6),
              n(get(h3, 'mean_difference_control_minus_treatment')),
              ci(get(h3, 'ci_95')),
            ],
            [
              'H4 Hit@5',
              pct(get(h4, 'rate_control')),
              pct(get(h4, 'rate_treatment')),
              'McNemar',
              n(get(h4, 'p_value'), 6),
              n(get(h4, 'difference_b_minus_c_over_n')),
              ci(get(h4, 'ci_95')),
            ],
          ]}
        />
      </Card>

      <Card title={`Per-query traces (${queries.length})`} subtitle="Click a query to inspect its candidates and filter decisions">
        <input
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder="Filter by pubid or text…"
          className="w-full mb-2 px-2.5 py-1.5 text-[12px] rounded-lg border border-border bg-background focus:outline-none focus:ring-1 focus:ring-primary"
        />
        <ul className="max-h-72 overflow-y-auto">
          {shown.slice(0, 200).map((q) => (
            <li key={q.pubid}>
              <button
                onClick={() => setSelected(q.pubid)}
                className="w-full text-left px-2 py-1.5 rounded-lg hover:bg-muted text-[11.5px] flex items-center gap-2 cursor-pointer"
              >
                <span className="font-mono text-muted-foreground shrink-0">{q.pubid}</span>
                <span className="truncate">{q.query}</span>
                <span className="ml-auto font-mono text-muted-foreground shrink-0">{q.n_candidates}</span>
              </button>
            </li>
          ))}
          {shown.length === 0 && <li className="py-2 text-[11.5px] text-muted-foreground">No matching queries.</li>}
        </ul>
      </Card>

      {selected && <TraceInspector pubid={selected} onClose={() => setSelected(null)} />}
    </div>
  )
}
