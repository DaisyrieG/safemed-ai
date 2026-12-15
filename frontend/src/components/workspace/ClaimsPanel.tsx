import type { AtomicClaim, ClinicalResponse } from '../../lib/api'

/** Tool Revision Matrix item 1: the answer split into claims, each carrying the judge's verdict.
 *  A claim is only ever shown as supported / unsupported / contradicted when a judge actually ran;
 *  otherwise it is marked "not judged" rather than given an invented verdict. */

const CLAIM_STYLE: Record<string, string> = {
  supported:
    'bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-200 dark:border-emerald-900',
  unsupported:
    'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-200 dark:border-amber-900',
  contradicted:
    'bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-950/50 dark:text-rose-200 dark:border-rose-900',
  unjudged:
    'bg-muted text-muted-foreground border-border',
}

const CLAIM_LABEL: Record<string, string> = {
  supported: 'Supported',
  unsupported: 'Unsupported',
  contradicted: 'Contradicted',
  unjudged: 'Not judged',
}

function ClaimRow({ claim, index }: { claim: AtomicClaim; index: number }) {
  const label = CLAIM_LABEL[claim.label] ?? CLAIM_LABEL.unjudged
  const style = CLAIM_STYLE[claim.label] ?? CLAIM_STYLE.unjudged
  return (
    <li className="flex items-start gap-2.5 py-2 border-b border-border/60 last:border-0">
      <span className="mt-0.5 w-5 h-5 shrink-0 rounded-md bg-muted text-[11px] font-semibold flex items-center justify-center">
        {index + 1}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-[13px] leading-snug">{claim.text}</p>
        <div className="mt-1 flex flex-wrap items-center gap-1.5">
          <span className={`px-1.5 py-px rounded border text-[10.5px] font-medium ${style}`}>{label}</span>
          {claim.cited_docs.length > 0 && (
            <span className="text-[10.5px] text-muted-foreground font-mono">
              cites {claim.cited_docs.map((d) => `[${d}]`).join(' ')}
            </span>
          )}
          {claim.rationale && (
            <span className="text-[10.5px] text-muted-foreground/80 truncate max-w-[220px]" title={claim.rationale}>
              {claim.rationale}
            </span>
          )}
        </div>
      </div>
    </li>
  )
}

export default function ClaimsPanel({ response }: { response: ClinicalResponse | null }) {
  const claims = response?.atomic_claims ?? []
  if (!response || claims.length === 0) return null

  const judged = claims.filter((c) => c.label !== 'unjudged')
  const bad = judged.filter((c) => c.label === 'unsupported' || c.label === 'contradicted')
  const ucr = response.unsupported_claim_rate
  const hallucinated = response.hallucinated

  return (
    <section className="mt-5 border border-border rounded-xl overflow-hidden">
      <header className="px-3 py-2 bg-muted/50 border-b border-border flex flex-wrap items-center gap-2">
        <h3 className="text-[12.5px] font-semibold">Claim-level check</h3>
        <span className="text-[11px] text-muted-foreground">
          {claims.length} claim{claims.length === 1 ? '' : 's'}
          {judged.length > 0 && ` · ${bad.length} unsupported or contradicted`}
        </span>
        <span className="ml-auto flex items-center gap-1.5">
          {ucr !== null && ucr !== undefined && (
            <span className="text-[11px] font-mono" title="unsupported or contradicted claims / claims">
              UCR {(ucr * 100).toFixed(0)}%
            </span>
          )}
          {hallucinated !== null && hallucinated !== undefined && (
            <span
              className={`px-1.5 py-px rounded border text-[10.5px] font-medium ${
                hallucinated ? CLAIM_STYLE.contradicted : CLAIM_STYLE.supported
              }`}
            >
              {hallucinated ? 'Hallucinated' : 'No hallucination'}
            </span>
          )}
        </span>
      </header>

      <ul className="px-3 py-1">
        {claims.map((c, i) => (
          <ClaimRow key={i} claim={c} index={i} />
        ))}
      </ul>

      {judged.length === 0 && (
        <p className="px-3 pb-3 pt-1 text-[11px] text-muted-foreground leading-relaxed">
          No judge model is configured, so these claims carry no verdict. Set <code>SAFEMED_JUDGE_MODEL</code>
          {' '}(and <code>SAFEMED_JUDGE_BASE_URL</code> for a local endpoint) to have each claim labelled
          supported, unsupported or contradicted. Verdicts are never inferred without a judge.
        </p>
      )}
    </section>
  )
}
