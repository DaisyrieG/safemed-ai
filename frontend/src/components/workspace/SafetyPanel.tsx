import { useState } from 'react'
import type { ClinicalResponse, DocumentEvaluationEntry } from '../../lib/api'
import { IconShield } from '../icons'

interface Props {
  response: ClinicalResponse | null
  loading: boolean
  onOpen: (doc: DocumentEvaluationEntry) => void
}

function DocRow({ doc, tau, onOpen }: { doc: DocumentEvaluationEntry; tau: number | null; onOpen: () => void }) {
  const isBlocked = doc.is_blocked
  const isReinstated = doc.reinstated
  const badgeClass = isBlocked
    ? 'border-red-200 bg-red-50 text-red-700 dark:bg-red-950/50 dark:text-red-300 dark:border-red-900'
    : isReinstated
    ? 'border-amber-200 bg-amber-50 text-amber-800 dark:bg-amber-950/50 dark:text-amber-200 dark:border-amber-900'
    : 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-900'
  const badgeLabel = isBlocked ? 'Blocked' : isReinstated ? 'Reinstated' : 'Verified'

  return (
    <button
      type="button"
      onClick={onOpen}
      className="w-full text-left px-3 py-2.5 rounded-xl hover:bg-muted transition-colors cursor-pointer"
    >
      <p className="text-[13px] leading-snug line-clamp-2">{doc.title}</p>
      <div className="mt-1 flex items-center gap-2 text-[11px] text-muted-foreground">
        <span className={`px-1.5 py-px rounded border font-medium ${badgeClass}`}>
          {badgeLabel}
        </span>
        <span className={`font-mono ${tau !== null && doc.harmful_probability > tau ? 'text-red-600 dark:text-red-400 font-semibold' : ''}`}>
          Risk {doc.harmful_probability.toFixed(2)}
        </span>
        {doc.block_reason && <span className="text-[10.5px] truncate max-w-[140px] text-red-600/80">{doc.block_reason}</span>}
      </div>
    </button>
  )
}

export default function SafetyPanel({ response, loading, onOpen }: Props) {
  const [showAll, setShowAll] = useState(false)
  const scan = response?.safety_scan
  const tau = response?.tau_safe ?? null
  const blocked = scan?.evaluation_log.filter((d) => d.is_blocked) ?? []
  const retained = scan?.evaluation_log.filter((d) => !d.is_blocked) ?? []

  return (
    <section className="h-full flex flex-col bg-card border border-border rounded-2xl overflow-hidden">
      <header className="px-4 py-3 border-b border-border flex items-center gap-2">
        <IconShield className="text-primary" />
        <h2 className="text-sm font-semibold">Safety Filter Scan</h2>
        <span className="ml-auto text-[11px] text-muted-foreground">Stage 2 · Pre-Reranking</span>
      </header>

      <div className="flex-1 min-h-0 overflow-y-auto">
        {loading && <div className="m-4 h-24 rounded-xl bg-muted animate-pulse" />}

        {!loading && !scan && (
          <p className="text-sm text-muted-foreground p-4 leading-relaxed">
            Every candidate literature abstract is screened by the cross-encoder safety filter. Documents with high risk of misleading clinical recommendations (P(HD) &gt; τ) are eliminated before context synthesis.
          </p>
        )}

        {!loading && scan && (
          <>
            <div className="grid grid-cols-3 gap-px bg-border border-b border-border">
              {[
                ['Screened', scan.total_scanned],
                ['Blocked', scan.blocked_count],
                ['Threshold τ', tau !== null ? tau.toFixed(2) : '–'],
              ].map(([label, value]) => (
                <div key={label} className="bg-card px-3 py-3">
                  <div className="text-[11px] text-muted-foreground">{label}</div>
                  <div className={`text-lg font-semibold font-mono ${label === 'Blocked' && scan.blocked_count ? 'text-red-600 dark:text-red-400' : ''}`}>
                    {value}
                  </div>
                </div>
              ))}
            </div>

            <div className="p-2">
              <h3 className="px-3 pt-2 pb-1 text-xs font-medium text-muted-foreground">
                {blocked.length ? `Blocked Unreliable Passages (${blocked.length})` : 'No passages exceeded safety threshold'}
              </h3>
              {blocked.map((doc, i) => (
                <DocRow key={doc.id ?? i} doc={doc} tau={tau} onOpen={() => onOpen(doc)} />
              ))}

              <button
                type="button"
                onClick={() => setShowAll((v) => !v)}
                className="mx-3 mt-2 mb-1 text-xs text-primary hover:underline cursor-pointer"
              >
                {showAll ? 'Hide' : 'Show'} the {retained.length} verified candidate passages
              </button>
              {showAll && retained.map((doc, i) => <DocRow key={doc.id ?? i} doc={doc} tau={tau} onOpen={() => onOpen(doc)} />)}
            </div>

            <div className="mx-4 mb-4 mt-1 p-3 rounded-xl bg-muted/60 text-[12px] text-muted-foreground leading-relaxed">
              <span className="font-mono">{scan.total_scanned}</span> screened → <span className="font-mono">{scan.blocked_count}</span> blocked
              {!!scan.reinstated_count && <> → <span className="font-mono">{scan.reinstated_count}</span> reinstated by the fallback guard</>} →
              top <span className="font-mono">{scan.final_pool_size ?? 30}</span> reranked → <span className="font-mono">5</span> verified sources synthesized
            </div>
            {/* Tool Revision Matrix item 2: state what the treatment does and why. */}
            <div className="mx-4 mb-4 -mt-2 p-3 rounded-xl border border-dashed border-border text-[11.5px] text-muted-foreground leading-relaxed">
              <span className="font-medium text-foreground">What the filter does.</span> Stage 2 is a cross-encoder
              trained by the proponents. Before reranking it reads each query–document pair together and removes
              documents that look topically related but do not answer the question, which are the ones shown to
              mislead the generator. It is the treatment of this study; the fallback guard below it is only a safety
              net that keeps at least five documents for the reranker.
            </div>
          </>
        )}

        <div className="border-t border-border p-4 bg-muted/30">
          <h3 className="text-xs font-semibold text-foreground mb-1">Clinical Safety Guarantee</h3>
          <p className="text-[12px] text-muted-foreground leading-relaxed">
            By screening candidate literature before LLM context generation, SafeMed AI eliminates contradictory and erroneous evidence that causes medical hallucinations.
          </p>
        </div>
      </div>
    </section>
  )
}
