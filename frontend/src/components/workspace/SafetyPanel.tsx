import { useState } from 'react'
import type { ClinicalResponse, DocumentEvaluationEntry } from '../../lib/api'
import { IconShield } from '../icons'

interface Props {
  response: ClinicalResponse | null
  loading: boolean
  onOpen: (doc: DocumentEvaluationEntry) => void
}

function DocRow({ doc, onOpen }: { doc: DocumentEvaluationEntry; onOpen: () => void }) {
  const isBlocked = doc.is_blocked
  const badgeClass = isBlocked
    ? 'border-red-200 bg-red-50 text-red-700 dark:bg-red-950/50 dark:text-red-300 dark:border-red-900'
    : 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-900'
  const badgeLabel = isBlocked ? 'Filtered Out' : 'Verified'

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
        {isBlocked && (
          <span className="text-[10.5px] truncate text-muted-foreground">
            Flagged as misleading or off-topic
          </span>
        )}
      </div>
    </button>
  )
}

export default function SafetyPanel({ response, loading, onOpen }: Props) {
  const [showAll, setShowAll] = useState(false)
  const scan = response?.safety_scan
  const blocked = scan?.evaluation_log.filter((d) => d.is_blocked) ?? []
  const retained = scan?.evaluation_log.filter((d) => !d.is_blocked) ?? []

  return (
    <section className="h-full flex flex-col bg-card border border-border rounded-2xl overflow-hidden">
      <header className="px-4 py-3 border-b border-border flex items-center gap-2">
        <IconShield className="text-primary" />
        <h2 className="text-sm font-semibold">Evidence Screening</h2>
      </header>

      <div className="flex-1 min-h-0 overflow-y-auto">
        {loading && <div className="m-4 h-24 rounded-xl bg-muted animate-pulse" />}

        {!loading && !scan && (
          <p className="text-sm text-muted-foreground p-4 leading-relaxed">
            SAFEMED automatically screens candidate PubMed abstracts before summarizing the evidence, filtering out
            potentially misleading or off-topic studies.
          </p>
        )}

        {!loading && scan && (
          <>
            <div className="grid grid-cols-2 gap-px bg-border border-b border-border">
              {[
                ['Abstracts Reviewed', scan.total_scanned],
                ['Filtered Out', scan.blocked_count],
              ].map(([label, value]) => (
                <div key={label} className="bg-card px-3 py-3">
                  <div className="text-[11px] text-muted-foreground">{label}</div>
                  <div
                    className={`text-lg font-semibold ${
                      label === 'Filtered Out' && scan.blocked_count ? 'text-red-600 dark:text-red-400' : ''
                    }`}
                  >
                    {value}
                  </div>
                </div>
              ))}
            </div>

            <div className="p-2">
              <h3 className="px-3 pt-2 pb-1 text-xs font-medium text-muted-foreground">
                {blocked.length ? `Filtered Abstracts (${blocked.length})` : 'No abstracts were filtered out'}
              </h3>
              {blocked.map((doc, i) => (
                <DocRow key={doc.id ?? i} doc={doc} onOpen={() => onOpen(doc)} />
              ))}

              <button
                type="button"
                onClick={() => setShowAll((v) => !v)}
                className="mx-3 mt-2 mb-1 text-xs text-primary hover:underline cursor-pointer"
              >
                {showAll ? 'Hide' : 'Show'} the {retained.length} verified candidate abstracts
              </button>
              {showAll && retained.map((doc, i) => <DocRow key={doc.id ?? i} doc={doc} onOpen={() => onOpen(doc)} />)}
            </div>
          </>
        )}

        <div className="border-t border-border p-4 bg-muted/30">
          <h3 className="text-xs font-semibold text-foreground mb-1">Clinical Evidence Protection</h3>
          <p className="text-[12px] text-muted-foreground leading-relaxed">
            By screening retrieved studies before generating a clinical summary, SAFEMED helps prevent unsupported or
            contradictory citations from influencing the answer.
          </p>
        </div>
      </div>
    </section>
  )
}
