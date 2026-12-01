import type { ClinicalResponse } from '../../lib/api'
import { displaySource } from '../../lib/display'
import { IconBook } from '../icons'

interface Props {
  response: ClinicalResponse | null
  loading: boolean
  onOpen: (idx: number) => void
}

export default function SourcesPanel({ response, loading, onOpen }: Props) {
  return (
    <section className="h-full flex flex-col bg-card border border-border rounded-2xl overflow-hidden">
      <header className="px-4 py-3 border-b border-border flex items-center gap-2">
        <IconBook className="text-muted-foreground" />
        <h2 className="text-sm font-semibold">Evidence Sources</h2>
        {response && <span className="text-xs text-muted-foreground">{response.trusted_sources.length}</span>}
      </header>

      <div className="flex-1 min-h-0 overflow-y-auto p-2">
        {loading && (
          <div className="space-y-2 p-2">
            {[0, 1, 2, 3, 4].map((i) => (
              <div key={i} className="h-16 rounded-xl bg-muted animate-pulse" />
            ))}
          </div>
        )}

        {!loading && !response && (
          <p className="text-sm text-muted-foreground p-3 leading-relaxed">
            The verified literature sources selected for clinical synthesis appear here after safety screening and reranking.
          </p>
        )}

        {!loading &&
          response?.trusted_sources.map((src, idx) => {
            const used = (response.attribution?.sources[idx]?.sentences ?? []).some((s) => s.answer_sentences.length > 0)
            const reinstated = src.verification_status?.includes('reinstated')
            return (
              <button
                key={src.id ?? idx}
                type="button"
                onClick={() => onOpen(idx)}
                className="w-full text-left p-3 rounded-xl hover:bg-muted transition-colors cursor-pointer group"
              >
                <div className="flex items-start gap-2.5">
                  <span className="mt-0.5 w-5 h-5 shrink-0 rounded-md bg-primary/10 text-primary text-[11px] font-semibold flex items-center justify-center">
                    {idx + 1}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-[13px] font-medium leading-snug line-clamp-2 group-hover:text-primary">{src.title}</p>
                    <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[11px] text-muted-foreground">
                      <span className="px-1.5 py-px rounded border border-emerald-200 bg-emerald-50 text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-200 dark:border-emerald-900 font-medium">
                        {reinstated ? 'Reinstated' : 'Verified'}
                      </span>
                      {/* Tool Revision Matrix item 4: rank order by reranker score.
                          Item 5: the Stage 1 bi-encoder score is shown too, so a weak semantic match
                          caused by a typo in the query is visible. */}
                      <span className="font-mono text-[10.5px]" title="Stage 3 reranker score">
                        Rerank: {src.relevance_score.toFixed(2)}
                      </span>
                      {src.retrieval_score !== null && src.retrieval_score !== undefined && (
                        <span className="font-mono text-[10.5px] text-muted-foreground/80" title="Stage 1 bi-encoder retrieval similarity">
                          Retr: {src.retrieval_score.toFixed(2)}
                        </span>
                      )}
                      <span className="truncate">{displaySource(src.source)}</span>
                    </div>
                    {response.attribution && (
                      <p className={`mt-1 text-[11px] ${used ? 'text-primary font-medium' : 'text-muted-foreground/70'}`}>
                        {used ? 'Cited in clinical decision' : 'Background context'}
                      </p>
                    )}
                  </div>
                </div>
              </button>
            )
          })}
      </div>
    </section>
  )
}
