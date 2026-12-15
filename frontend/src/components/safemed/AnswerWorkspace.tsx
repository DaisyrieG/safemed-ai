import React, { useMemo, useState } from 'react';
import type {
  CandidateItem,
  ClaimItem,
  ConditionDetail,
  FeaturedExample,
  QueryViewData,
} from '../../lib/uiApi';
import {
  DotLegend,
  DotMap,
  Icon,
  LabelChip,
  RiskLine,
  StatePill,
  StatusPill,
} from './Icons';

export type AnswerTab = 'sources' | 'filtered' | 'compare' | 'claims';

interface AnswerWorkspaceProps {
  data: QueryViewData | null;
  loading: boolean;
  loadingQuestion: string;
  error: string | null;
  featured: FeaturedExample[];
  activeTab: AnswerTab;
  compareLoading: boolean;
  highlightClaims: boolean;
  showLabels: boolean;
  onSelectTab: (tab: AnswerTab) => void;
  onToggleHighlight: () => void;
  onSubmitQuestion: (question: string) => void;
  onOpenExample: (pubid: string) => void;
  onOpenSource: (candidate: CandidateItem, cond: 'treatment' | 'control', focusIdx: number | null) => void;
  onRequestCompare: () => void;
  onNavigateRecords: () => void;
  onNavigateAbout: () => void;
}

const SEV: Record<ClaimItem['status'], number> = {
  SUPPORTED: 0,
  UNSUPPORTED: 1,
  CONTRADICTED: 2,
};

function claimsSummaryText(a: ConditionDetail): string {
  if (!a.n_claims) return 'Claim check pending';
  if (!a.n_unsupported && !a.n_contradicted) return `${a.n_supported} of ${a.n_claims} claims supported`;
  return `${a.n_supported} supported${a.n_unsupported ? ` · ${a.n_unsupported} unsupported` : ''}${
    a.n_contradicted ? ` · ${a.n_contradicted} contradicted` : ''
  }`;
}

function MiniBar({ a }: { a: ConditionDetail }) {
  if (!a.claims.length) return null;
  const cls = { SUPPORTED: 's', UNSUPPORTED: 'u', CONTRADICTED: 'c' };
  return (
    <span className="mbar" aria-hidden="true">
      {a.claims.map((cl) => (
        <i key={cl.idx} className={cls[cl.status]} />
      ))}
    </span>
  );
}

function Composer({
  placeholder,
  disabled,
  bottom = false,
  onSubmit,
}: {
  placeholder: string;
  disabled?: boolean;
  bottom?: boolean;
  onSubmit: (q: string) => void;
}) {
  const [val, setVal] = useState('');
  const trimmed = val.trim();

  const submit = () => {
    if (disabled || trimmed.length < 3) return;
    onSubmit(trimmed);
    setVal('');
  };

  return (
    <form
      className={`comp-wrap${bottom ? ' bottom' : ''}`}
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
    >
      <div className="composer">
        <textarea
          rows={1}
          value={val}
          disabled={disabled}
          placeholder={placeholder}
          aria-label="Clinical biomedical question"
          onChange={(e) => {
            setVal(e.target.value);
            e.target.style.height = 'auto';
            e.target.style.height = `${Math.min(e.target.scrollHeight, 160)}px`;
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              submit();
            }
          }}
        />
        <button
          type="submit"
          className="send"
          disabled={disabled || trimmed.length < 3}
          aria-label="Send question"
        >
          <Icon name="arrow-up" size={20} />
        </button>
      </div>
    </form>
  );
}

function RenderedAnswer({
  data,
  condKey,
  cond,
  byPos,
  highlightClaims,
  compact = false,
  compareMode = false,
  onClickCite,
  onClickClaim,
}: {
  data: QueryViewData;
  condKey: 'treatment' | 'control';
  cond: ConditionDetail;
  byPos: Map<number, CandidateItem>;
  highlightClaims: boolean;
  compact?: boolean;
  compareMode?: boolean;
  onClickCite: (c: CandidateItem, focusIdx: number | null) => void;
  onClickClaim: (claimIdx: number) => void;
}) {
  const top5Docs = cond.top5.map((p) => byPos.get(p)).filter(Boolean) as CandidateItem[];

  return (
    <p className={`answer${compact ? ' sm' : ''}`}>
      {cond.sentences.map((s) => {
        const sentClaims = cond.claims.filter((cl) => cl.sentence === s.idx);
        const worstStatus = sentClaims.length
          ? sentClaims.reduce<ClaimItem['status']>(
              (w, cl) => (SEV[cl.status] > SEV[w] ? cl.status : w),
              'SUPPORTED',
            )
          : null;
        const cmClass =
          highlightClaims && worstStatus
            ? { SUPPORTED: 'cm cm-s', UNSUPPORTED: 'cm cm-u', CONTRADICTED: 'cm cm-c' }[worstStatus]
            : '';

        // Split sentence text around citation markers [1], [2], etc.
        const parts: React.ReactNode[] = [];
        const re = /\s*\[(\d+)\]/g;
        let last = 0;
        let m: RegExpExecArray | null;
        let keyIdx = 0;
        while ((m = re.exec(s.text))) {
          const textSeg = s.text.slice(last, m.index);
          if (textSeg) {
            parts.push(
              cmClass ? (
                <span
                  key={`t-${keyIdx++}`}
                  className={cmClass}
                  onClick={() => sentClaims[0] && onClickClaim(sentClaims[0].idx)}
                >
                  {textSeg}
                </span>
              ) : (
                <React.Fragment key={`t-${keyIdx++}`}>{textSeg}</React.Fragment>
              ),
            );
          }
          const n = parseInt(m[1], 10);
          const doc = top5Docs[n - 1];
          const bestMatch = s.supported_by
            .filter((x) => x[0] === n)
            .sort((a, b) => b[2] - a[2])[0];
          const filteredOutInTreat =
            compareMode && condKey === 'control' && doc && !data.treatment.top5.includes(doc.pos);
          const chipCls = filteredOutInTreat
            ? 'fo'
            : worstStatus === 'CONTRADICTED'
              ? 'ct'
              : worstStatus === 'UNSUPPORTED'
                ? 'un'
                : 'sup';

          if (doc) {
            parts.push(
              <button
                key={`c-${keyIdx++}`}
                type="button"
                className={`cite ${chipCls}`}
                title={`${doc.title} (${doc.sid}) — click to open abstract`}
                onClick={() => onClickCite(doc, bestMatch ? bestMatch[1] : null)}
              >
                {n}
              </button>,
            );
          } else {
            parts.push(<span key={`c-${keyIdx++}`} className="mono">[{n}]</span>);
          }
          last = re.lastIndex;
        }
        const tail = s.text.slice(last);
        if (tail) {
          parts.push(
            cmClass ? (
              <span
                key={`t-${keyIdx++}`}
                className={cmClass}
                onClick={() => sentClaims[0] && onClickClaim(sentClaims[0].idx)}
              >
                {tail}
              </span>
            ) : (
              <React.Fragment key={`t-${keyIdx++}`}>{tail}</React.Fragment>
            ),
          );
        }

        return (
          <React.Fragment key={s.idx}>
            <span>{parts}</span>{' '}
          </React.Fragment>
        );
      })}
    </p>
  );
}

export function AnswerWorkspace({
  data,
  loading,
  loadingQuestion,
  error,
  featured,
  activeTab,
  compareLoading,
  highlightClaims,
  showLabels,
  onSelectTab,
  onToggleHighlight,
  onSubmitQuestion,
  onOpenExample,
  onOpenSource,
  onRequestCompare,
  onNavigateRecords,
  onNavigateAbout,
}: AnswerWorkspaceProps) {
  const [traceOpen, setTraceOpen] = useState(false);
  const [claimSide, setClaimSide] = useState<'treatment' | 'control'>('treatment');
  const [claimFilter, setClaimFilter] = useState<'all' | 'flagged' | 'supported' | 'unsupported' | 'contradicted'>('all');

  const byPos = useMemo(() => {
    const map = new Map<number, CandidateItem>();
    data?.candidates.forEach((c) => map.set(c.pos, c));
    return map;
  }, [data]);

  // Welcome state
  if (!data && !loading) {
    const onDots = new Set([0, 2, 6, 8, 11]);
    return (
      <div className="welcome">
        <div className="hero">
          <h1 className="display">Ask what the research says.</h1>
          <div className="sieve" aria-hidden="true">
            {Array.from({ length: 50 }, (_, i) => (
              <i key={i} className={onDots.has(i) ? 'on' : 'dim'} />
            ))}
          </div>
        </div>

        <Composer
          placeholder="Ask a clinical or biomedical question about a treatment, test, or risk factor…"
          onSubmit={onSubmitQuestion}
        />

        {error && (
          <div className="hedge c" style={{ marginTop: 14 }}>
            <Icon name="alert-triangle" size={16} />
            <span>{error}</span>
          </div>
        )}

        <div className="scopes" aria-label="Coverage">
          <span className="chip">Biomedical literature</span>
          <span className="chip">211,269 PubMed abstracts</span>
          <span className="chip">Pre-reranking safety screening</span>
          <span className="chip">Verified citations &amp; PubMed links</span>
        </div>

        <div className="ex-label">
          <span className="eyebrow">Try a benchmark case</span>
          <button type="button" className="linkbtn" style={{ fontSize: 13 }} onClick={onNavigateRecords}>
            Browse all 500 evaluation records →
          </button>
        </div>

        <div className="examples">
          {featured.map((ex) => (
            <button
              key={ex.pubid}
              type="button"
              className="excard"
              onClick={() => onOpenExample(ex.pubid)}
            >
              <span className="eyebrow">{ex.topic}</span>
              <span className="exq">{ex.question}</span>
              <span className="exfoot">
                <span className="mono">
                  {ex.blocked} filtered out{ex.reinstated > 0 ? ` · ${ex.reinstated} put back` : ''}
                </span>
                <span className="arrow">
                  <Icon name="arrow-right" size={17} />
                </span>
              </span>
            </button>
          ))}
        </div>

        <p className="foot-note">
          For clinical education and literature synthesis only — not medical advice. Every answer links directly to
          indexed PubMed abstracts.{' '}
          <button type="button" className="linkbtn" onClick={onNavigateAbout}>
            How it works
          </button>
        </p>
      </div>
    );
  }

  // Loading state
  if (loading) {
    return (
      <div>
        <h1 className="qhead">{loadingQuestion || 'Loading biomedical evidence…'}</h1>
        <section className="pipe" aria-label="Screening progress">
          <div className="pipe-head">
            <strong>Screening PubMed evidence</strong>
            <span className="mono" style={{ fontSize: 12.5, color: 'var(--text-3)' }}>
              Running safety pipeline…
            </span>
          </div>
          <div className="pbar">
            <i style={{ width: '62%' }} />
          </div>
          <ol className="stages">
            <li className="stage done">
              <Icon name="check" size={16} />
              <span>Searching 211,269 PubMed abstracts</span>
              <span className="mono" style={{ fontSize: 12, color: 'var(--text-3)' }}>Top 50 candidates</span>
            </li>
            <li className="stage active">
              <span className="spin" />
              <span>Screening candidates for misleading or off-target evidence</span>
              <span className="mono" style={{ fontSize: 12, color: 'var(--text-3)' }}>Safety filter</span>
            </li>
            <li className="stage">
              <span style={{ width: 12, height: 12, borderRadius: '50%', border: '1.5px solid var(--border-strong)' }} />
              <span>Ranking surviving studies &amp; synthesizing cited answer</span>
              <span className="mono" style={{ fontSize: 12, color: 'var(--text-3)' }}>Top 5</span>
            </li>
            <li className="stage">
              <span style={{ width: 12, height: 12, borderRadius: '50%', border: '1.5px solid var(--border-strong)' }} />
              <span>Checking individual claims against source abstracts</span>
              <span className="mono" style={{ fontSize: 12, color: 'var(--text-3)' }}>Claim check</span>
            </li>
          </ol>
        </section>
      </div>
    );
  }

  if (!data) return null;

  const treat = data.treatment;
  const ctrl = data.control;
  const tauPct = Math.round(data.tau_safe * 100);
  const flaggedCount = treat.n_unsupported + treat.n_contradicted;
  const usedSources = treat.top5.map((p) => byPos.get(p)).filter(Boolean) as CandidateItem[];
  const filteredOutDocs = data.candidates
    .filter((c) => c.state === 'Filtered out')
    .sort((a, b) => b.risk - a.risk);
  const putBackDocs = data.candidates
    .filter((c) => c.state === 'Put back')
    .sort((a, b) => a.risk - b.risk);

  const activeClaimSide: 'treatment' | 'control' =
    claimSide === 'control' && ctrl ? 'control' : 'treatment';
  const activeClaimCond = activeClaimSide === 'control' && ctrl ? ctrl : treat;
  const claimCounts = {
    all: activeClaimCond.claims.length,
    flagged: activeClaimCond.n_unsupported + activeClaimCond.n_contradicted,
    supported: activeClaimCond.n_supported,
    unsupported: activeClaimCond.n_unsupported,
    contradicted: activeClaimCond.n_contradicted,
  };
  const visibleClaims = activeClaimCond.claims
    .slice()
    .sort((a, b) => SEV[b.status] - SEV[a.status] || a.idx - b.idx)
    .filter((cl) => {
      if (claimFilter === 'all') return true;
      if (claimFilter === 'flagged') return cl.status !== 'SUPPORTED';
      return cl.status === claimFilter.toUpperCase();
    });

  // Union of top-5 positions for Compare without filter source diff
  const ctrlTop5Positions = ctrl?.top5 || data.control_top5 || [];
  const unionPositions: number[] = [...ctrlTop5Positions];
  treat.top5.forEach((p) => {
    if (!unionPositions.includes(p)) unionPositions.push(p);
  });

  const handleJumpToClaim = () => {
    setClaimSide('treatment');
    setClaimFilter('all');
    onSelectTab('claims');
  };

  return (
    <div>
      <h1 className="qhead">{data.question}</h1>

      <div className="qmeta">
        {data.is_benchmark && (
          <span className="fromrec">
            <Icon name="table" size={14} />
            Benchmark record · {data.qid} {data.pubid ? `(PMID:${data.pubid})` : ''}
          </span>
        )}
        {!data.is_benchmark && (
          <span className="fromrec">
            <Icon name="shield" size={14} />
            Live screened query · Safety limit {tauPct}%
          </span>
        )}
        {data.reinstated > 0 && (
          <span className="fbchip">
            <Icon name="rotate-ccw" size={13} />
            Fallback used · {data.reinstated} put back
          </span>
        )}
      </div>

      {error && (
        <div className="hedge c">
          <Icon name="alert-triangle" size={16} />
          <span>{error}</span>
        </div>
      )}

      {/* Main Answer Card */}
      <article className="card">
        {(flaggedCount > 0 || data.reinstated > 0) && (
          <div className={`hedge${treat.n_contradicted > 0 ? ' c' : ''}`}>
            <Icon name={treat.n_contradicted > 0 ? 'alert-triangle' : 'help-circle'} size={16} />
            <span>
              Review note:{' '}
              {[
                treat.n_unsupported
                  ? `${treat.n_unsupported} statement${treat.n_unsupported > 1 ? 's' : ''} not directly backed by the evidence`
                  : null,
                treat.n_contradicted
                  ? `${treat.n_contradicted} statement${treat.n_contradicted > 1 ? 's' : ''} conflict with reference evidence`
                  : null,
                data.reinstated
                  ? `${data.reinstated} screened stud${data.reinstated > 1 ? 'ies were' : 'y was'} reinstated by the safety fallback`
                  : null,
              ]
                .filter(Boolean)
                .join(', ')}
              .{' '}
              <button
                type="button"
                className="linkbtn"
                onClick={() => {
                  setClaimSide('treatment');
                  setClaimFilter(flaggedCount > 0 ? 'flagged' : 'all');
                  onSelectTab(flaggedCount > 0 ? 'claims' : 'filtered');
                }}
              >
                Review details
              </button>
            </span>
          </div>
        )}

        <div className="drow">
          <div>
            <span className="eyebrow">Evidence Summary</span>
            <p className="disclaimer" style={{ marginTop: 4 }}>
              Synthesized from 5 screened PubMed abstracts · click any citation chip to inspect the source · not medical advice
            </p>
          </div>
          <button
            type="button"
            className="cchip"
            onClick={() => {
              setClaimSide('treatment');
              setClaimFilter('all');
              onSelectTab('claims');
            }}
          >
            <MiniBar a={treat} />
            <span>{claimsSummaryText(treat)}</span>
          </button>
        </div>

        <div className="ctool">
          <div className="legend">
            <span>
              <span className="lg-sample cm cm-s">Supported</span>
            </span>
            <span>
              <span className="lg-sample cm cm-u">Unsupported</span>
            </span>
            <span>
              <span className="lg-sample cm cm-c">Contradicted</span>
            </span>
          </div>
          <button
            type="button"
            className="switch"
            role="switch"
            aria-checked={highlightClaims}
            onClick={onToggleHighlight}
          >
            <span className="track">
              <span className="thumb" />
            </span>
            Highlight claims
          </button>
        </div>

        <RenderedAnswer
          data={data}
          condKey="treatment"
          cond={treat}
          byPos={byPos}
          highlightClaims={highlightClaims}
          onClickCite={(c, focusIdx) => onOpenSource(c, 'treatment', focusIdx)}
          onClickClaim={handleJumpToClaim}
        />

        {/* How this answer was made trace strip (ZERO model names) */}
        <section className="trace" aria-label="How this answer was made">
          <div className="trace-row">
            <button
              type="button"
              className={`trace-toggle${traceOpen ? ' open' : ''}`}
              onClick={() => setTraceOpen((v) => !v)}
            >
              <Icon name="chevron-right" size={16} />
              How this answer was made
            </button>
            <div className="chain">
              <span className="n">
                <b>{data.candidates.length}</b>found
              </span>
              <Icon name="arrow-right" size={12} />
              <button type="button" className="n" onClick={() => onSelectTab('filtered')}>
                <b>{data.blocked}</b>filtered out
              </button>
              <Icon name="arrow-right" size={12} />
              <span className="n">
                <b>{data.pool_size}</b>ranked
              </span>
              <Icon name="arrow-right" size={12} />
              <button type="button" className="n" onClick={() => onSelectTab('sources')}>
                <b>{usedSources.length}</b>used
              </button>
              <Icon name="arrow-right" size={12} />
              <button type="button" className="n" onClick={() => onSelectTab('claims')}>
                <b>{treat.n_claims}</b>claims checked
              </button>
            </div>
            <button
              type="button"
              className="cmp-link"
              onClick={() => {
                onSelectTab('compare');
                if (!data.has_control) onRequestCompare();
              }}
            >
              Compare without filter <Icon name="arrow-right" size={14} />
            </button>
          </div>

          {traceOpen && (
            <ol className="trace-list">
              <li>
                <span className="tn">1</span>
                <div>
                  <div className="tt">Searched 211,269 PubMed abstracts</div>
                  <div className="ts">{data.candidates.length} closest candidate studies retrieved</div>
                </div>
              </li>
              <li>
                <span className="tn">2</span>
                <div>
                  <div className="tt">Screened candidates with the pre-reranking safety filter</div>
                  <div className="ts">
                    {data.blocked} exceeded the {tauPct}% misleading-risk limit and were removed before ranking
                  </div>
                </div>
              </li>
              {data.reinstated > 0 && (
                <li>
                  <span className="tn">2b</span>
                  <div>
                    <div className="tt" style={{ color: 'var(--warn)' }}>
                      Fallback reinstated {data.reinstated} lowest-risk filtered stud
                      {data.reinstated > 1 ? 'ies' : 'y'} so 5 remained available
                    </div>
                  </div>
                </li>
              )}
              <li>
                <span className="tn">3</span>
                <div>
                  <div className="tt">Ranked the surviving pool ({data.pool_size} studies) by clinical relevance</div>
                  <div className="ts">Top 5 studies passed to clinical synthesis</div>
                </div>
              </li>
              <li>
                <span className="tn">4</span>
                <div>
                  <div className="tt">Synthesized cited answer and verified atomic claims</div>
                  <div className="ts">{claimsSummaryText(treat)}</div>
                </div>
              </li>
            </ol>
          )}
        </section>
      </article>

      {/* 4 CLICKABLE TABS */}
      <div className="tabs" role="tablist" aria-label="Answer evidence details">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'sources'}
          className={`tab${activeTab === 'sources' ? ' active' : ''}`}
          onClick={() => onSelectTab('sources')}
        >
          <span>Sources</span>
          <span className="count">{usedSources.length}</span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'filtered'}
          className={`tab${activeTab === 'filtered' ? ' active' : ''}`}
          onClick={() => onSelectTab('filtered')}
        >
          <span>Filtered out</span>
          <span className="count">{data.blocked}</span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'compare'}
          className={`tab${activeTab === 'compare' ? ' active' : ''}`}
          onClick={() => {
            onSelectTab('compare');
            if (!data.has_control && !compareLoading) onRequestCompare();
          }}
        >
          <span>Compare without filter</span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'claims'}
          className={`tab${activeTab === 'claims' ? ' active' : ''}`}
          onClick={() => onSelectTab('claims')}
        >
          <span>Claim check</span>
          <span className="count">{treat.n_claims}</span>
          {flaggedCount > 0 && (
            <span className={`pill flagcount${treat.n_contradicted ? ' c' : ''}`}>{flaggedCount} flagged</span>
          )}
        </button>
      </div>

      {/* TAB PANEL CONTENT */}
      <div className="panel" role="tabpanel">
        {/* TAB 1: SOURCES */}
        {activeTab === 'sources' && (
          <div>
            <div className="ph">
              <span>
                {usedSources.length} studies used
                {data.reinstated > 0
                  ? ` · ${data.reinstated} put back by safety fallback`
                  : ' · all below safety limit'}
              </span>
            </div>
            <div className="cards">
              {usedSources.map((c, idx) => {
                const rank = idx + 1;
                let bestIdx: number | null = null;
                let bestScore = -1;
                treat.sentences.forEach((s) =>
                  s.supported_by.forEach(([r, absIdx, sc]) => {
                    if (r === rank && sc > bestScore) {
                      bestScore = sc;
                      bestIdx = absIdx;
                    }
                  }),
                );
                const citedSents = treat.sentences
                  .filter((s) => s.cited.includes(rank))
                  .map((s) => s.idx + 1);
                const quoteText =
                  bestIdx !== null && c.abstract[bestIdx]
                    ? c.abstract[bestIdx]
                    : c.abstract.find((x) => /result|conclu/i.test(x)) || c.abstract[0] || '';

                return (
                  <article key={c.id} className="scard">
                    <div className="sc-top">
                      <span className="rank">{rank}</span>
                      <span className="sc-type">{c.study_type}</span>
                      <span className="sid">{c.sid}</span>
                      <StatePill candidate={c} />
                    </div>
                    <h3 className="sc-title">
                      <button
                        type="button"
                        className="sc-title-btn"
                        onClick={() => onOpenSource(c, 'treatment', bestIdx)}
                      >
                        {c.title}
                      </button>
                    </h3>
                    {quoteText && (
                      <div className="quote">
                        <span className="eyebrow">{bestIdx !== null ? 'Closest passage' : 'From abstract'}</span>
                        <q>{bestIdx !== null ? <mark>{quoteText}</mark> : quoteText}</q>
                      </div>
                    )}
                    <div className="sc-meta">
                      <RiskLine risk={c.risk} tau={data.tau_safe} state={c.state} />
                      <span>
                        {citedSents.length
                          ? `Cited in sentence${citedSents.length > 1 ? 's' : ''} ${citedSents.join(', ')}`
                          : 'Supporting context'}
                      </span>
                      <LabelChip label={c.label} show={showLabels && data.is_benchmark} />
                      <div style={{ marginLeft: 'auto', display: 'flex', gap: 8, alignItems: 'center' }}>
                        <button
                          type="button"
                          className="btn sm"
                          onClick={() => onOpenSource(c, 'treatment', bestIdx)}
                        >
                          Read abstract
                        </button>
                        {c.pubmed_url && (
                          <a
                            href={c.pubmed_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="pubmed-link"
                          >
                            PubMed <Icon name="external-link" size={13} />
                          </a>
                        )}
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          </div>
        )}

        {/* TAB 2: FILTERED OUT */}
        {activeTab === 'filtered' && (
          <div>
            <div className="ph">
              <span>
                {data.blocked} of {data.candidates.length} studies filtered out · Safety limit {tauPct}%
              </span>
              {data.reinstated > 0 && (
                <span style={{ color: 'var(--warn)', fontWeight: 500 }}>
                  · {data.reinstated} reinstated by fallback
                </span>
              )}
            </div>

            <div className="mapbox">
              <DotMap
                candidates={data.candidates}
                showLabels={showLabels && data.is_benchmark}
                onSelect={(c) => onOpenSource(c, 'treatment', null)}
              />
              <DotLegend showLabels={showLabels && data.is_benchmark} />
            </div>

            {data.is_benchmark && showLabels && data.tp != null && (
              <>
                <h3 className="sect-h">Filter vs. benchmark labels (50 candidates)</h3>
                <div className="cgrid">
                  <div className="cell">
                    <span className="code">TP</span>
                    <span className="v">{data.tp}</span>
                    <span className="l">Filtered out · labelled Misleading</span>
                  </div>
                  <div className="cell">
                    <span className="code">FP</span>
                    <span className="v">{data.fp}</span>
                    <span className="l">Filtered out · not Misleading</span>
                  </div>
                  <div className="cell">
                    <span className="code">FN</span>
                    <span className="v">{data.fn}</span>
                    <span className="l">Kept · labelled Misleading</span>
                  </div>
                  <div className="cell">
                    <span className="code">TN</span>
                    <span className="v">{data.tn}</span>
                    <span className="l">Kept · not Misleading</span>
                  </div>
                </div>
              </>
            )}

            {putBackDocs.length > 0 && (
              <>
                <h3 className="sect-h">
                  Reinstated by safety fallback <span className="mono">{putBackDocs.length}</span>
                </h3>
                <div className="cards">
                  {putBackDocs.map((c) => (
                    <article key={c.id} className="fcard">
                      <div className="sc-top">
                        <span className="sc-type">{c.study_type}</span>
                        <span className="sid">{c.sid}</span>
                        <StatePill candidate={c} long />
                      </div>
                      <h4 className="sc-title" style={{ fontSize: 15, lineHeight: '21px' }}>
                        {c.title}
                      </h4>
                      <div className="row">
                        <RiskLine risk={c.risk} tau={data.tau_safe} state={c.state} />
                        <LabelChip label={c.label} show={showLabels && data.is_benchmark} />
                        <div className="actions">
                          <button type="button" className="btn sm" onClick={() => onOpenSource(c, 'treatment', null)}>
                            View
                          </button>
                          {c.pubmed_url && (
                            <a href={c.pubmed_url} target="_blank" rel="noopener noreferrer" className="btn ghost sm">
                              PubMed <Icon name="external-link" size={13} />
                            </a>
                          )}
                        </div>
                      </div>
                    </article>
                  ))}
                </div>
              </>
            )}

            <h3 className="sect-h">
              Filtered out <span className="mono">{filteredOutDocs.length}</span>
            </h3>
            {filteredOutDocs.length === 0 ? (
              <div className="empty">No studies exceeded the {tauPct}% safety limit for this question.</div>
            ) : (
              <div className="cards">
                {filteredOutDocs.map((c) => (
                  <article key={c.id} className="fcard">
                    <div className="sc-top">
                      <span className="sc-type">{c.study_type}</span>
                      <span className="sid">{c.sid}</span>
                      <StatePill candidate={c} />
                    </div>
                    <h4 className="sc-title" style={{ fontSize: 15, lineHeight: '21px' }}>
                      {c.title}
                    </h4>
                    <div className="row">
                      <RiskLine risk={c.risk} tau={data.tau_safe} state={c.state} />
                      <LabelChip label={c.label} show={showLabels && data.is_benchmark} />
                    </div>
                    <div className="row">
                      <span className="reason">
                        {c.ctrl_rank
                          ? `Would have been used as [${c.ctrl_rank}] without the safety filter`
                          : 'Removed before relevance ranking'}
                      </span>
                      <div className="actions">
                        <button type="button" className="btn sm" onClick={() => onOpenSource(c, 'treatment', null)}>
                          View
                        </button>
                        {c.pubmed_url && (
                          <a href={c.pubmed_url} target="_blank" rel="noopener noreferrer" className="btn ghost sm">
                            PubMed <Icon name="external-link" size={13} />
                          </a>
                        )}
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </div>
        )}

        {/* TAB 3: COMPARE WITHOUT FILTER */}
        {activeTab === 'compare' && (
          <div>
            {compareLoading && !ctrl ? (
              <section className="pipe">
                <div className="pipe-head">
                  <strong>Generating unfiltered comparison…</strong>
                  <span className="mono" style={{ fontSize: 12, color: 'var(--text-3)' }}>
                    Using the exact same 50 retrieved studies
                  </span>
                </div>
                <div className="pbar">
                  <i style={{ width: '58%' }} />
                </div>
                <p style={{ margin: 0, fontSize: 13.5, color: 'var(--text-2)' }}>
                  Running standard reranking without the safety filter so you can compare both answers side by side.
                </p>
              </section>
            ) : !ctrl ? (
              <div className="empty">
                <p style={{ margin: '0 0 12px' }}>
                  Run this same question without the pre-reranking safety filter to compare answers and source sets.
                </p>
                <button type="button" className="btn primary" onClick={onRequestCompare}>
                  Run comparison without filter
                </button>
              </div>
            ) : (
              <>
                {/* 1-Glance Baseline vs. With Safety Filter Banner */}
                <div className="cmp-banner" aria-label="Baseline versus filtered summary">
                  <div className="cmp-bside left">
                    <span className="btag">
                      <Icon name="funnel-off" size={12} /> Baseline · No Filter
                    </span>
                    <span className="bstat">
                      {ctrl.n_unsupported + ctrl.n_contradicted} flagged claim
                      {ctrl.n_unsupported + ctrl.n_contradicted === 1 ? '' : 's'}
                      {data.is_benchmark && showLabels ? ` · ${ctrl.hd_count}/5 misleading studies` : ''}
                    </span>
                  </div>
                  <span className="cmp-vs" aria-hidden="true">
                    <Icon name="arrow-right" size={15} />
                  </span>
                  <div className="cmp-bside right">
                    <span className="btag">
                      <Icon name="shield" size={12} /> SafeMed · With Filter
                    </span>
                    <span className="bstat">
                      {treat.n_unsupported + treat.n_contradicted} flagged claim
                      {treat.n_unsupported + treat.n_contradicted === 1 ? '' : 's'}
                      {data.is_benchmark && showLabels ? ` · ${treat.hd_count}/5 misleading studies` : ''}
                    </span>
                  </div>
                </div>

                <div className="cmp">
                  {/* Left: Baseline (Without filter) */}
                  <div className="cmp-col without">
                    <div className="cmp-sect cmp-head-band">
                      <div className="cmp-h">
                        <span className="sw w0">
                          <Icon name="funnel-off" size={16} />
                        </span>
                        <div>
                          <b>Baseline (Standard RAG)</b>
                          <small>No safety screening · top 5 of first 30 retrieved</small>
                        </div>
                        <span className="cmp-badge base">Baseline</span>
                      </div>
                    </div>
                    <div className="cmp-sect">
                      <button
                        type="button"
                        className="cchip"
                        onClick={() => {
                          setClaimSide('control');
                          setClaimFilter('all');
                          onSelectTab('claims');
                        }}
                      >
                        <MiniBar a={ctrl} />
                        <span>{claimsSummaryText(ctrl)}</span>
                      </button>
                    </div>
                    {data.is_benchmark && showLabels && (
                      <div className="cmp-sect">
                        <div className="kv">
                          <span>
                            Misleading studies in top 5: <b>{ctrl.hd_count} of 5</b>
                          </span>
                          <span>
                            Supporting study in top 5: <b>{ctrl.gd_count > 0 ? 'Yes' : 'No'}</b>
                          </span>
                          <span>
                            Harmful-doc-induced error: <b>{ctrl.hd_induced ? 'Yes' : 'No'}</b>
                          </span>
                        </div>
                      </div>
                    )}
                    <div className="cmp-sect">
                      <RenderedAnswer
                        data={data}
                        condKey="control"
                        cond={ctrl}
                        byPos={byPos}
                        highlightClaims={highlightClaims}
                        compact
                        compareMode
                        onClickCite={(c, focusIdx) => onOpenSource(c, 'control', focusIdx)}
                        onClickClaim={() => {
                          setClaimSide('control');
                          setClaimFilter('all');
                          onSelectTab('claims');
                        }}
                      />
                    </div>
                  </div>

                  {/* Right: SafeMed AI (With safety filter) */}
                  <div className="cmp-col with">
                    <div className="cmp-sect cmp-head-band">
                      <div className="cmp-h">
                        <span className="sw w1">
                          <Icon name="shield" size={16} />
                        </span>
                        <div>
                          <b>SafeMed AI (With Safety Filter)</b>
                          <small>Top 5 after screening out misleading studies</small>
                        </div>
                        <span className="cmp-badge safe">Filtered</span>
                      </div>
                    </div>
                    <div className="cmp-sect">
                      <button
                        type="button"
                        className="cchip"
                        onClick={() => {
                          setClaimSide('treatment');
                          setClaimFilter('all');
                          onSelectTab('claims');
                        }}
                      >
                        <MiniBar a={treat} />
                        <span>{claimsSummaryText(treat)}</span>
                      </button>
                    </div>
                    {data.is_benchmark && showLabels && (
                      <div className="cmp-sect">
                        <div className="kv">
                          <span>
                            Misleading studies in top 5: <b>{treat.hd_count} of 5</b>
                          </span>
                          <span>
                            Supporting study in top 5: <b>{treat.gd_count > 0 ? 'Yes' : 'No'}</b>
                          </span>
                          <span>
                            Harmful-doc-induced error: <b>{treat.hd_induced ? 'Yes' : 'No'}</b>
                          </span>
                        </div>
                      </div>
                    )}
                    <div className="cmp-sect">
                      <RenderedAnswer
                        data={data}
                        condKey="treatment"
                        cond={treat}
                        byPos={byPos}
                        highlightClaims={highlightClaims}
                        compact
                        compareMode
                        onClickCite={(c, focusIdx) => onOpenSource(c, 'treatment', focusIdx)}
                        onClickClaim={handleJumpToClaim}
                      />
                    </div>
                  </div>
                </div>

                {/* Source diff table */}
                <h3 className="sect-h">Studies used (Top 5 comparison)</h3>
                <div className="diff-head">
                  <span style={{ color: 'var(--without)', fontWeight: 600 }}>Baseline Top-5 (No Filter)</span>
                  <span />
                  <span style={{ color: 'var(--with)', fontWeight: 600 }}>SafeMed Top-5 (With Safety Filter)</span>
                </div>
                <div className="diff">
                  {unionPositions.map((pos) => {
                    const c = byPos.get(pos);
                    if (!c) return null;
                    const lRank = ctrlTop5Positions.indexOf(pos) + 1;
                    const rRank = treat.top5.indexOf(pos) + 1;
                    const inBoth = lRank > 0 && rRank > 0;
                    return (
                      <div key={pos} className="diff-row">
                        {lRank > 0 ? (
                          <button
                            type="button"
                            className="dcell"
                            onClick={() => onOpenSource(c, 'control', null)}
                          >
                            <span className="t1">
                              <span className="rank">{lRank}</span>
                              <span className="tt">{c.title}</span>
                            </span>
                            <span className="m">
                              <RiskLine risk={c.risk} tau={data.tau_safe} state={c.state} short />
                              <LabelChip label={c.label} show={showLabels && data.is_benchmark} />
                            </span>
                          </button>
                        ) : (
                          <div className="dcell ph">Not in top 5</div>
                        )}

                        <span className="conn">{inBoth ? '=' : ''}</span>

                        {rRank > 0 ? (
                          <button
                            type="button"
                            className="dcell"
                            onClick={() => onOpenSource(c, 'treatment', null)}
                          >
                            <span className="t1">
                              <span className="rank">{rRank}</span>
                              <span className="tt">{c.title}</span>
                            </span>
                            <span className="m">
                              <RiskLine risk={c.risk} tau={data.tau_safe} state={c.state} short />
                              <LabelChip label={c.label} show={showLabels && data.is_benchmark} />
                            </span>
                          </button>
                        ) : c.blocked ? (
                          <div className="dcell ph fo">
                            <div className="row">
                              <span>
                                Filtered out · Misleading-risk {Math.round(c.risk * 100)}%
                              </span>
                              <button
                                type="button"
                                className="btn sm"
                                onClick={() => onOpenSource(c, 'control', null)}
                              >
                                View
                              </button>
                            </div>
                          </div>
                        ) : (
                          <div className="dcell ph">Not in top 5</div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </>
            )}
          </div>
        )}

        {/* TAB 4: CLAIM CHECK */}
        {activeTab === 'claims' && (
          <div>
            <div className="cc-bar">
              {ctrl && (
                <div className="seg" role="radiogroup" aria-label="Condition">
                  <button
                    type="button"
                    className={activeClaimSide === 'treatment' ? 'active' : ''}
                    onClick={() => {
                      setClaimSide('treatment');
                      setClaimFilter('all');
                    }}
                  >
                    With filter <span className="mono">({treat.n_claims})</span>
                  </button>
                  <button
                    type="button"
                    className={activeClaimSide === 'control' ? 'active' : ''}
                    onClick={() => {
                      setClaimSide('control');
                      setClaimFilter('all');
                    }}
                  >
                    Without filter <span className="mono">({ctrl.n_claims})</span>
                  </button>
                </div>
              )}

              <div className="fchips">
                {(
                  [
                    ['all', 'All'],
                    ['flagged', 'Flagged'],
                    ['supported', 'Supported'],
                    ['unsupported', 'Unsupported'],
                    ['contradicted', 'Contradicted'],
                  ] as const
                ).map(([k, label]) => (
                  <button
                    key={k}
                    type="button"
                    className={`fchip${claimFilter === k ? ' active' : ''}`}
                    disabled={claimCounts[k] === 0}
                    onClick={() => setClaimFilter(k)}
                  >
                    {label} <span className="mono">{claimCounts[k]}</span>
                  </button>
                ))}
              </div>
            </div>

            {visibleClaims.length === 0 ? (
              <div className="empty">No claims match this filter.</div>
            ) : (
              <div className="cards">
                {visibleClaims.map((cl) => {
                  const condDocs = activeClaimCond.top5
                    .map((p) => byPos.get(p))
                    .filter(Boolean) as CandidateItem[];
                  const evDoc = cl.evidence ? condDocs[cl.evidence[0] - 1] : null;
                  const evSent = cl.evidence && evDoc ? evDoc.abstract[cl.evidence[1]] : null;
                  const inducedDoc = cl.induced_by ? byPos.get(cl.induced_by) : null;

                  return (
                    <article key={cl.idx} className="crow">
                      <div className="crow-top">
                        <StatusPill status={cl.status} />
                        <span className="mono" style={{ fontSize: 12, color: 'var(--text-3)' }}>
                          Sentence {cl.sentence + 1}
                        </span>
                      </div>

                      <p className="ctext">{cl.claim}</p>

                      {cl.cited.length > 0 && (
                        <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
                          {cl.cited.map((n) => {
                            const doc = condDocs[n - 1];
                            if (!doc) return null;
                            return (
                              <button
                                key={n}
                                type="button"
                                className={`cite ${
                                  cl.status === 'CONTRADICTED'
                                    ? 'ct'
                                    : cl.status === 'UNSUPPORTED'
                                      ? 'un'
                                      : 'sup'
                                }`}
                                onClick={() => onOpenSource(doc, activeClaimSide, cl.evidence?.[1] ?? null)}
                              >
                                {n}
                              </button>
                            );
                          })}
                        </div>
                      )}

                      {evDoc && evSent ? (
                        <div className={`evb ${cl.status === 'CONTRADICTED' ? 'c' : 's'}`}>
                          <div className="evh">
                            <span>{cl.status === 'CONTRADICTED' ? 'Contradicted by' : 'Supported by'}</span>
                            <span className="mono">{evDoc.sid}</span>
                            <button
                              type="button"
                              className="linkbtn"
                              onClick={() => onOpenSource(evDoc, activeClaimSide, cl.evidence?.[1] ?? null)}
                            >
                              Open abstract
                            </button>
                          </div>
                          <p className="evq">
                            {cl.status === 'CONTRADICTED' ? evSent : <mark>{evSent}</mark>}
                          </p>
                        </div>
                      ) : cl.status === 'UNSUPPORTED' ? (
                        <div className="evb u">
                          <div className="evh">
                            <Icon name="help-circle" size={14} />
                            <span>
                              Not directly supported by the{' '}
                              {data.is_benchmark ? 'reference evidence' : '5 retrieved studies'}
                            </span>
                          </div>
                        </div>
                      ) : null}

                      {showLabels && inducedDoc && (
                        <div>
                          <button
                            type="button"
                            className="btn sm"
                            style={{ borderColor: 'var(--risk)', color: 'var(--risk)' }}
                            onClick={() => onOpenSource(inducedDoc, activeClaimSide, null)}
                          >
                            <Icon name="alert-triangle" size={14} />
                            Traced to misleading study: {inducedDoc.sid}
                          </button>
                        </div>
                      )}

                      {cl.reasoning && (
                        <details className="note">
                          <summary>Verification note</summary>
                          <p>{cl.reasoning}</p>
                        </details>
                      )}
                    </article>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Follow-up composer */}
      <Composer
        bottom
        placeholder="Ask another biomedical question…"
        disabled={loading}
        onSubmit={onSubmitQuestion}
      />
    </div>
  );
}
