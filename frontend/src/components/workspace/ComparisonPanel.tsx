import type { ClinicalResponse, ConditionBreakdown, ConditionTopDocument } from '../../lib/api'

/** Tool Revision Matrix item 2: the control and proposed Top-5 side by side, so the effect of the
 *  pre-reranking filter is visible rather than asserted. Data comes from evaluation_breakdown, which
 *  experiments/rag/pipeline.py builds for both conditions from the same 50 retrieved candidates. */

const CATEGORY_STYLE: Record<string, string> = {
  HD: 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-950/50 dark:text-rose-200 dark:border-rose-900',
  GD: 'bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-200 dark:border-emerald-900',
  MD: 'bg-muted text-muted-foreground border-border',
}

function DocRow({ doc, rank, tau }: { doc: ConditionTopDocument; rank: number; tau: number }) {
  const cat = doc.category ?? 'MD'
  const overTau = doc.harmful_probability > tau
  return (
    <li className="py-1.5 border-b border-border/50 last:border-0">
      <div className="flex items-start gap-2">
        <span className="mt-0.5 w-4 h-4 shrink-0 rounded bg-muted text-[10px] font-semibold flex items-center justify-center">
          {rank}
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-[12px] leading-snug line-clamp-2">{doc.title}</p>
          <div className="mt-0.5 flex flex-wrap items-center gap-1">
            <span className={`px-1 py-px rounded border text-[9.5px] font-medium ${CATEGORY_STYLE[cat] ?? CATEGORY_STYLE.MD}`}>
              {cat}
            </span>
            {doc.reinstated && (
              <span className="px-1 py-px rounded border text-[9.5px] font-medium bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-200 dark:border-amber-900">
                reinstated
              </span>
            )}
            {doc.is_blocked_in_proposed && (
              <span className="px-1 py-px rounded border text-[9.5px] font-medium bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-950/50 dark:text-rose-200 dark:border-rose-900">
                blocked by filter
              </span>
            )}
            <span className={`font-mono text-[9.5px] ${overTau ? 'text-rose-600 dark:text-rose-400 font-semibold' : 'text-muted-foreground'}`}>
              P(HD) {doc.harmful_probability.toFixed(3)}
            </span>
            {doc.relevance_score !== null && (
              <span className="font-mono text-[9.5px] text-muted-foreground">rerank {doc.relevance_score.toFixed(2)}</span>
            )}
          </div>
          {doc.block_reason && <p className="mt-0.5 text-[9.5px] text-rose-600/80">{doc.block_reason}</p>}
        </div>
      </div>
    </li>
  )
}

function Column({ arm, tau, tone }: { arm: ConditionBreakdown; tau: number; tone: 'control' | 'proposed' }) {
  return (
    <div className="min-w-0 flex-1">
      <div
        className={`px-2.5 py-1.5 rounded-t-lg border border-b-0 text-[11.5px] font-semibold ${
          tone === 'proposed'
            ? 'bg-primary/10 text-primary border-primary/20'
            : 'bg-muted text-muted-foreground border-border'
        }`}
      >
        {arm.condition}
      </div>
      <div className="border border-border rounded-b-lg px-2.5 py-1">
        <div className="flex flex-wrap gap-2 py-1.5 text-[10.5px] text-muted-foreground border-b border-border/60">
          <span>
            HD@Top-5 <span className="font-mono text-foreground">{(arm.hd_at_top5 * 100).toFixed(0)}%</span>
          </span>
          <span>
            Hit@5 <span className="font-mono text-foreground">{arm.hit_at_5 ? 'yes' : 'no'}</span>
          </span>
          <span>
            GD <span className="font-mono text-foreground">{arm.gd_count}</span>
          </span>
        </div>
        <ul>
          {arm.top5_documents.map((d, i) => (
            <li key={d.id || i}>
              <DocRow doc={d} rank={i + 1} tau={tau} />
            </li>
          ))}
          {arm.top5_documents.length === 0 && (
            <li className="py-2 text-[11px] text-muted-foreground">No documents.</li>
          )}
        </ul>
        {tone === 'control' && arm.answer && (
          <div className="mt-1 mb-1.5 p-2 rounded-lg bg-muted/50 border border-border/60 text-[11px] leading-relaxed">
            <div className="font-semibold text-[10px] uppercase tracking-wide text-muted-foreground mb-0.5">
              Control Arm Answer
            </div>
            <p className="text-foreground/90 whitespace-pre-line">{arm.answer}</p>
          </div>
        )}
      </div>
    </div>
  )
}

export default function ComparisonPanel({ response }: { response: ClinicalResponse | null }) {
  const eb = response?.evaluation_breakdown
  if (!eb) return null
  const tau = eb.tau_threshold

  return (
    <section className="mt-5 border border-border rounded-xl overflow-hidden">
      <header className="px-3 py-2 bg-muted/50 border-b border-border">
        <h3 className="text-[12.5px] font-semibold">Control vs SafeMedAI — final Top-5</h3>
        <p className="mt-0.5 text-[11px] text-muted-foreground leading-relaxed">
          Both arms start from the same {eb.total_screened} retrieved candidates. The filter removed{' '}
          <span className="font-mono">{eb.total_blocked}</span> at frozen τ ={' '}
          <span className="font-mono">{tau.toFixed(2)}</span>
          {eb.reinstated.length > 0 && (
            <>
              , and the fallback guard reinstated <span className="font-mono">{eb.reinstated.length}</span> to keep five
              documents for the reranker
            </>
          )}
          .
        </p>
      </header>

      <div className="p-3 flex flex-col sm:flex-row gap-3">
        <Column arm={eb.control} tau={tau} tone="control" />
        <Column arm={eb.proposed} tau={tau} tone="proposed" />
      </div>

      <footer className="px-3 pb-3 text-[11px] text-muted-foreground">
        HD exposure change: <span className="font-mono text-foreground">{(eb.hd_exposure_reduction * 100).toFixed(0)} pp</span>
        {' · '}
        {eb.fidelity_status}
      </footer>
    </section>
  )
}
