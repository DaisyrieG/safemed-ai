import React, { useEffect, useState } from 'react';
import type { CandidateItem, ConditionDetail } from '../../lib/uiApi';
import { Icon, LabelChip, RiskMeter, StatePill } from './Icons';

interface SourceDrawerProps {
  candidate: CandidateItem | null;
  tau: number;
  poolSize: number;
  condition: ConditionDetail | null;
  focusSentenceIdx: number | null;
  showLabels: boolean;
  onClose: () => void;
  onToast: (msg: string) => void;
}

export function SourceDrawer({
  candidate,
  tau,
  poolSize,
  condition,
  focusSentenceIdx,
  showLabels,
  onClose,
  onToast,
}: SourceDrawerProps) {
  const [revealBlocked, setRevealBlocked] = useState(false);
  const [activeAbsIdx, setActiveAbsIdx] = useState<number | null>(focusSentenceIdx);

  useEffect(() => {
    setRevealBlocked(false);
    setActiveAbsIdx(focusSentenceIdx);
  }, [candidate?.id, focusSentenceIdx]);

  useEffect(() => {
    if (!candidate) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [candidate, onClose]);

  useEffect(() => {
    if (activeAbsIdx == null || !candidate) return;
    const t = setTimeout(() => {
      const el = document.querySelector(`[data-abs-idx="${activeAbsIdx}"]`);
      if (el) el.scrollIntoView({ block: 'center', behavior: 'smooth' });
    }, 120);
    return () => clearTimeout(t);
  }, [activeAbsIdx, candidate, revealBlocked]);

  if (!candidate) return null;

  const tauPct = Math.round(tau * 100);
  const riskPct = Math.round(candidate.risk * 100);
  const isInterstitial = candidate.state === 'Filtered out' && !revealBlocked;

  // Determine which abstract sentences were matched in the active condition
  const rank = condition ? condition.top5.indexOf(candidate.pos) + 1 : 0;
  const evIndices = new Set<number>();
  const ctIndices = new Set<number>();
  if (condition && rank > 0) {
    condition.sentences.forEach((s) => {
      s.supported_by.forEach(([r, idx]) => {
        if (r === rank) evIndices.add(idx);
      });
    });
    condition.claims.forEach((cl) => {
      if (cl.status === 'CONTRADICTED' && cl.evidence && cl.evidence[0] === rank) {
        ctIndices.add(cl.evidence[1]);
      }
    });
  }

  const reason = {
    Used: `Not flagged · below the ${tauPct}% safety limit · ranked ${candidate.treat_rank ?? '–'} of ${poolSize} by relevance`,
    'Ranked, not used': `Not flagged · below the ${tauPct}% safety limit · ranked among the ${poolSize} candidates, outside the top 5`,
    'Not ranked': `Not flagged · below the ${tauPct}% safety limit · outside the top ${poolSize} candidates passed to ranking`,
    'Filtered out': `Misleading-risk ${riskPct}% exceeds the ${tauPct}% safety limit · set aside before ranking`,
    'Put back': `Above the ${tauPct}% safety limit · reinstated by safety fallback so 5 studies remained available`,
  }[candidate.state];

  const handleCopyQuote = async () => {
    const idx =
      activeAbsIdx ??
      (evIndices.size ? Array.from(evIndices)[0] : 0);
    const quoteText = candidate.abstract[idx] || candidate.title;
    try {
      await navigator.clipboard.writeText(
        `"${quoteText}" — ${candidate.title} (${candidate.sid}${candidate.pubmed_url ? `, ${candidate.pubmed_url}` : ''})`,
      );
      onToast('Quote copied to clipboard');
    } catch {
      onToast('Could not copy quote');
    }
  };

  return (
    <div className="layer" role="dialog" aria-modal="true" aria-labelledby="sourceDrawerTitle">
      <div className="scrim" onClick={onClose} />
      <aside className="drawer">
        <div className="d-scroll">
          <header className="d-head">
            <div className="r1">
              <StatePill candidate={candidate} long />
              <button type="button" className="iconbtn" onClick={onClose} aria-label="Close source viewer">
                <Icon name="x" size={18} />
              </button>
            </div>
            <h2 className="d-title" id="sourceDrawerTitle">
              {candidate.title}
            </h2>
            <div className="d-meta">
              <span>{candidate.study_type}</span>
              <span aria-hidden="true">·</span>
              <span className="mono">{candidate.sid}</span>
              {candidate.pubmed_url && (
                <a
                  href={candidate.pubmed_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn ghost sm"
                >
                  View on PubMed <Icon name="external-link" size={14} />
                </a>
              )}
            </div>
          </header>

          <div className="d-body">
            {isInterstitial ? (
              <div className="inter">
                <span className="ici">
                  <Icon name="funnel-x" size={26} />
                </span>
                <h3>Filtered out for this question</h3>
                <div style={{ width: 'min(360px, 100%)', display: 'grid', gap: 8 }}>
                  <RiskMeter risk={candidate.risk} tau={tau} large />
                  <span className="mono" style={{ color: 'var(--risk)', fontSize: 13 }}>
                    Misleading-risk {riskPct}% · Above the {tauPct}% safety limit
                  </span>
                </div>
                <LabelChip label={candidate.label} show={showLabels} />
                <p style={{ fontSize: 13.5, color: 'var(--text-2)', margin: '4px 0 8px', maxWidth: 400 }}>
                  This study was removed before ranking because its content may mislead or misapply to this clinical question.
                </p>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', justifyContent: 'center' }}>
                  <button type="button" className="btn primary" onClick={onClose}>
                    Back to filtered studies
                  </button>
                  <button type="button" className="btn ghost" onClick={() => setRevealBlocked(true)}>
                    View abstract anyway
                  </button>
                </div>
              </div>
            ) : (
              <>
                {candidate.state === 'Filtered out' && (
                  <div className="foband">
                    <Icon name="funnel-x" size={16} />
                    <span>
                      Filtered out · not used in the filtered answer
                      {candidate.ctrl_rank ? ` · ranked [${candidate.ctrl_rank}] without the filter` : ''}
                    </span>
                  </div>
                )}

                <section className="riskbox" aria-label="Safety screening score">
                  <div className="top">
                    <span className="eyebrow">Misleading-risk</span>
                    <span className={`big${candidate.risk > tau ? ' hi' : ''}`}>{riskPct}%</span>
                    <LabelChip label={candidate.label} show={showLabels} />
                  </div>
                  <div className="meterwrap">
                    <RiskMeter risk={candidate.risk} tau={tau} large />
                    <span className="lim" style={{ left: `${tauPct}%` }}>
                      Limit {tauPct}%
                    </span>
                  </div>
                  <div style={{ fontSize: 13, color: 'var(--text-2)', lineHeight: '19px' }}>{reason}</div>
                  <div className="mono" style={{ fontSize: 12, color: 'var(--text-3)' }}>
                    Screening score {candidate.risk.toFixed(4)} · Relevance{' '}
                    {candidate.rerank != null ? candidate.rerank.toFixed(2) : '–'} · Retrieval{' '}
                    {candidate.retrieval.toFixed(4)}
                  </div>
                </section>

                <section style={{ display: 'grid', gap: 10 }}>
                  <h3 className="eyebrow" style={{ margin: 0 }}>
                    PubMed Abstract
                  </h3>
                  {candidate.abstract.length === 0 ? (
                    <p style={{ fontSize: 13.5, color: 'var(--text-3)', margin: 0 }}>
                      Full abstract text is available on PubMed via the link below.
                    </p>
                  ) : (
                    <p className="abs">
                      {candidate.abstract.map((sent, i) => {
                        const isFocus = activeAbsIdx === i;
                        const cls = ctIndices.has(i) ? 'ct' : evIndices.has(i) ? 'ev' : '';
                        return (
                          <React.Fragment key={i}>
                            <span
                              data-abs-idx={i}
                              className={`as ${cls}${isFocus ? ' focus' : ''}`}
                              onClick={() => setActiveAbsIdx(i)}
                            >
                              {sent}
                            </span>{' '}
                          </React.Fragment>
                        );
                      })}
                    </p>
                  )}
                </section>
              </>
            )}
          </div>
        </div>

        {!isInterstitial && (
          <footer className="d-foot">
            <button type="button" className="btn" onClick={handleCopyQuote}>
              <Icon name="copy" size={15} />
              Copy quote
            </button>
            {candidate.pubmed_url && (
              <a
                href={candidate.pubmed_url}
                target="_blank"
                rel="noopener noreferrer"
                className="btn primary"
              >
                View on PubMed <Icon name="external-link" size={15} />
              </a>
            )}
          </footer>
        )}
      </aside>
    </div>
  );
}
