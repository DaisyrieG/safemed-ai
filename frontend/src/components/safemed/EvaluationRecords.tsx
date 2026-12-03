import React, { useEffect, useState } from 'react';
import {
  buildExportCsvUrl,
  fetchRecordDetail,
  fetchRecords,
  type BenchmarkRecordRow,
  type QueryViewData,
  type RecordsListResponse,
} from '../../lib/uiApi';
import { DotLegend, DotMap, Icon, StatusPill } from './Icons';

interface EvaluationRecordsProps {
  onOpenFullQuery: (pubid: string) => void;
}

const TOGGLES: [string, string][] = [
  ['h_fixed', 'Hallucination fixed (154)'],
  ['h', 'Still hallucinated (239)'],
  ['hhd', 'Harmful-doc error'],
  ['fn', 'Missed harmful study'],
  ['changed', 'Top-5 sources changed'],
  ['fb', 'Fallback used (5)'],
];

export function EvaluationRecords({ onOpenFullQuery }: EvaluationRecordsProps) {
  const [data, setData] = useState<RecordsListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [toggles, setToggles] = useState<string[]>([]);
  const [sort, setSort] = useState<string | null>(null);
  const [dir, setDir] = useState<'asc' | 'desc'>('asc');
  const [page, setPage] = useState(1);

  const [selectedPubid, setSelectedPubid] = useState<string | null>(null);
  const [drawerData, setDrawerData] = useState<QueryViewData | null>(null);
  const [drawerLoading, setDrawerLoading] = useState(false);
  const [drawerClaimSide, setDrawerClaimSide] = useState<'control' | 'treatment'>('treatment');

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    const timer = setTimeout(() => {
      fetchRecords({ q: search.trim(), filters: toggles, sort, dir, page, page_size: 50 })
        .then((res) => {
          if (active) setData(res);
        })
        .catch((err) => {
          if (active) setError(err instanceof Error ? err.message : 'Failed to load benchmark records.');
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }, 120);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [search, toggles, sort, dir, page]);

  useEffect(() => {
    if (!selectedPubid) {
      setDrawerData(null);
      return;
    }
    let active = true;
    setDrawerLoading(true);
    fetchRecordDetail(selectedPubid)
      .then((res) => {
        if (active) setDrawerData(res);
      })
      .catch(() => {
        if (active) setDrawerData(null);
      })
      .finally(() => {
        if (active) setDrawerLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedPubid]);

  useEffect(() => {
    if (!selectedPubid) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setSelectedPubid(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [selectedPubid]);

  const toggleFilter = (key: string) => {
    setPage(1);
    setToggles((prev) => (prev.includes(key) ? prev.filter((x) => x !== key) : [...prev, key]));
  };

  const handleSort = (key: string) => {
    setPage(1);
    if (sort === key) {
      setDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSort(key);
      setDir('desc');
    }
  };

  const clearAll = () => {
    setSearch('');
    setToggles([]);
    setSort(null);
    setDir('asc');
    setPage(1);
  };

  const sum = data?.summary;
  const exportUrl = buildExportCsvUrl({ q: search.trim(), filters: toggles, sort, dir });
  const rows: BenchmarkRecordRow[] = data?.records || [];

  const renderSortBtn = (key: string, label: React.ReactNode, title?: string) => (
    <button type="button" className="sb" title={title} onClick={() => handleSort(key)}>
      {label}
      {sort === key && <Icon name={dir === 'asc' ? 'arrow-up' : 'arrow-down'} size={12} />}
    </button>
  );

  return (
    <div>
      <div className="rec-head">
        <div>
          <div className="eyebrow">Benchmark Comparison · N = {sum?.total_queries ?? 500} Paired Queries</div>
          <h1>Evaluation records</h1>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <a href={exportUrl} className="btn primary" download="safemed_benchmark_500_comparison.csv">
            <Icon name="download" size={16} />
            Export CSV
          </a>
        </div>
      </div>

      {/* 4-Card Aggregate Comparison Strip: Baseline vs. With Safety Filter */}
      {sum && (
        <div className="kpi-strip" aria-label="Aggregate 500-query comparison">
          <div className="kpi-card">
            <span className="eyebrow">Answers With Hallucinations</span>
            <div className="kpair">
              <span className="kbase">Baseline {(sum.hallucination_rate.control * 100).toFixed(1)}%</span>
              <Icon name="arrow-right" size={14} />
              <span className="kfilt">{(sum.hallucination_rate.treatment * 100).toFixed(1)}%</span>
              <span className="delta">{sum.hallucination_rate.rel_change_pct.toFixed(1)}%</span>
            </div>
            <span className="sub">342 → 239 of 500 queries (Baseline → With Filter)</span>
          </div>

          <div className="kpi-card">
            <span className="eyebrow">Harmful-Document-Induced Errors</span>
            <div className="kpair">
              <span className="kbase">Baseline {(sum.hd_induced_rate.control * 100).toFixed(1)}%</span>
              <Icon name="arrow-right" size={14} />
              <span className="kfilt">{(sum.hd_induced_rate.treatment * 100).toFixed(1)}%</span>
              <span className="delta">{sum.hd_induced_rate.rel_change_pct.toFixed(1)}%</span>
            </div>
            <span className="sub">261 → 103 of 500 queries (Baseline → With Filter)</span>
          </div>

          <div className="kpi-card">
            <span className="eyebrow">Harmful Studies in Top-5 Context</span>
            <div className="kpair">
              <span className="kbase">Baseline {(sum.hd_at5.control * 100).toFixed(1)}%</span>
              <Icon name="arrow-right" size={14} />
              <span className="kfilt">{(sum.hd_at5.treatment * 100).toFixed(1)}%</span>
              <span className="delta">{sum.hd_at5.rel_change_pct.toFixed(1)}%</span>
            </div>
            <span className="sub">Mean harmful share across 500 matched queries</span>
          </div>

          <div className="kpi-card">
            <span className="eyebrow">Unsupported Claims per Answer</span>
            <div className="kpair">
              <span className="kbase">Baseline {(sum.ucr.control * 100).toFixed(1)}%</span>
              <Icon name="arrow-right" size={14} />
              <span className="kfilt">{(sum.ucr.treatment * 100).toFixed(1)}%</span>
              <span className="delta">{sum.ucr.rel_change_pct.toFixed(1)}%</span>
            </div>
            <span className="sub">Mean unsupported claim rate · Safety limit {Math.round(sum.tau_safe * 100)}%</span>
          </div>
        </div>
      )}

      {/* Clean Filter Bar — NO Yes/No Decision or Reference dropdowns */}
      <div className="fbar">
        <label className="field">
          <Icon name="search" size={16} />
          <input
            type="search"
            value={search}
            placeholder="Search 500 questions or PMIDs…"
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
          />
        </label>

        {TOGGLES.map(([k, label]) => (
          <button
            key={k}
            type="button"
            className={`tchip${toggles.includes(k) ? ' active' : ''}`}
            onClick={() => toggleFilter(k)}
          >
            {label}
          </button>
        ))}

        {(search || toggles.length > 0 || sort) && (
          <button type="button" className="linkbtn" style={{ fontSize: 13 }} onClick={clearAll}>
            Clear filters
          </button>
        )}

        <span className="result">
          {data ? `Showing ${rows.length} of ${data.total} matched (${data.total_all ?? 500} total)` : 'Loading…'}
        </span>
      </div>

      {error && (
        <div className="hedge c">
          <Icon name="alert-triangle" size={16} />
          <span>{error}</span>
        </div>
      )}

      {/* Plain-English Table Legend */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '8px 18px',
          flexWrap: 'wrap',
          fontSize: 12.5,
          color: 'var(--text-2)',
          marginBottom: 12,
          padding: '10px 14px',
          background: 'var(--surface)',
          border: '1px solid var(--border)',
          borderRadius: 12,
          boxShadow: 'var(--shadow-1)',
        }}
      >
        <strong style={{ color: 'var(--text)' }}>Color Guide:</strong>
        <span
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 6,
            padding: '3px 9px',
            borderRadius: 999,
            background: 'var(--without-soft)',
            color: 'var(--without)',
            fontWeight: 600,
          }}
        >
          <i style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--without)', display: 'inline-block' }} />
          Baseline (Standard RAG · No Filter)
        </span>
        <span
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 6,
            padding: '3px 9px',
            borderRadius: 999,
            background: 'var(--with-soft)',
            color: 'var(--with)',
            fontWeight: 600,
            border: '1px solid var(--with-border, #86EFAC)',
          }}
        >
          <i style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--with)', display: 'inline-block' }} />
          With Safety Filter (SafeMed AI)
        </span>
        <span style={{ color: 'var(--text-3)', marginLeft: 'auto' }}>
          Click any row to compare both answers, sources, and claims side by side.
        </span>
      </div>

      {/* Paired Comparison Table */}
      <div className="tw">
        <table className="rt">
          <thead>
            <tr className="g">
              <th colSpan={2}>Benchmark Question</th>
              <th colSpan={5} className="gstart">
                Safety Screening (of 50 Retrieved)
              </th>
              <th colSpan={2} className="gstart vh">
                Hallucinated?
              </th>
              <th colSpan={2} className="gstart vh">
                Harmful-Doc Error?
              </th>
              <th colSpan={2} className="gstart vh">
                Unsupported Claims
              </th>
              <th colSpan={2} className="gstart vh">
                Harmful in Top-5
              </th>
              <th colSpan={2} className="gstart vh">
                Supportive Hit@5
              </th>
            </tr>
            <tr className="h">
              <th className="l">{renderSortBtn('q:qid', 'ID / PMID')}</th>
              <th className="l">{renderSortBtn('q:question', 'Question')}</th>

              <th className="gstart">{renderSortBtn('f:blocked', 'Removed', 'Total retrieved studies removed by the safety filter')}</th>
              <th>{renderSortBtn('f:tp', 'Harmful Caught', 'True Positives (TP): harmful studies correctly removed')}</th>
              <th>{renderSortBtn('f:fp', 'Safe Removed', 'False Positives (FP): non-harmful studies wrongly removed')}</th>
              <th>{renderSortBtn('f:fn', 'Harmful Missed', 'False Negatives (FN): harmful studies that passed the filter')}</th>
              <th>{renderSortBtn('f:reinstated', 'Reinstated', 'Studies put back by the fallback guard when fewer than 5 passed')}</th>

              <th className="gstart w0h">
                {renderSortBtn(
                  'control:hallucinated',
                  <span className="gsw">
                    <i className="w0" />Baseline
                  </span>,
                  'Did the baseline (unfiltered) answer contain any hallucinated claim?',
                )}
              </th>
              <th className="w1h">
                {renderSortBtn(
                  'treatment:hallucinated',
                  <span className="gsw">
                    <i className="w1" />Filtered
                  </span>,
                  'Did the filtered SafeMed answer contain any hallucinated claim?',
                )}
              </th>

              <th className="gstart w0h">
                {renderSortBtn(
                  'control:hd_induced',
                  <span className="gsw">
                    <i className="w0" />Baseline
                  </span>,
                  'Was a hallucination traced to a harmful study without the filter?',
                )}
              </th>
              <th className="w1h">
                {renderSortBtn(
                  'treatment:hd_induced',
                  <span className="gsw">
                    <i className="w1" />Filtered
                  </span>,
                  'Was a hallucination traced to a harmful study with the filter?',
                )}
              </th>

              <th className="gstart w0h">
                {renderSortBtn(
                  'control:ucr',
                  <span className="gsw">
                    <i className="w0" />Baseline
                  </span>,
                  'Percentage of claims unsupported without the filter',
                )}
              </th>
              <th className="w1h">
                {renderSortBtn(
                  'treatment:ucr',
                  <span className="gsw">
                    <i className="w1" />Filtered
                  </span>,
                  'Percentage of claims unsupported with the filter',
                )}
              </th>

              <th className="gstart w0h">
                {renderSortBtn(
                  'control:hd_count',
                  <span className="gsw">
                    <i className="w0" />Baseline
                  </span>,
                  'How many of the Top-5 studies were harmful without the filter',
                )}
              </th>
              <th className="w1h">
                {renderSortBtn(
                  'treatment:hd_count',
                  <span className="gsw">
                    <i className="w1" />Filtered
                  </span>,
                  'How many of the Top-5 studies were harmful with the filter',
                )}
              </th>

              <th className="gstart w0h">
                {renderSortBtn(
                  'control:hit',
                  <span className="gsw">
                    <i className="w0" />Baseline
                  </span>,
                  'Was a supportive Ground-Truth study in Top-5 without the filter?',
                )}
              </th>
              <th className="w1h">
                {renderSortBtn(
                  'treatment:hit',
                  <span className="gsw">
                    <i className="w1" />Filtered
                  </span>,
                  'Was a supportive Ground-Truth study in Top-5 with the filter?',
                )}
              </th>
            </tr>
          </thead>

          <tbody>
            {!loading && rows.length === 0 ? (
              <tr>
                <td colSpan={17} style={{ textAlign: 'center', padding: 28, color: 'var(--text-3)' }}>
                  No benchmark records match these filters.
                </td>
              </tr>
            ) : (
              rows.map((r) => (
                <tr
                  key={r.pubid}
                  className={selectedPubid === r.pubid ? 'is-sel' : ''}
                  onClick={() => setSelectedPubid(r.pubid)}
                >
                  <td className="l">
                    <div style={{ fontWeight: 500 }}>{r.qid}</div>
                    <div style={{ fontSize: 11, color: 'var(--text-3)' }}>PMID:{r.pubid}</div>
                  </td>
                  <td className="q l">
                    <span>{r.question}</span>
                  </td>

                  <td className="gstart">{r.blocked}</td>
                  <td>{r.tp}</td>
                  <td>{r.fp}</td>
                  <td>{r.fn === 0 ? <span className="z">0</span> : r.fn}</td>
                  <td>{r.reinstated === 0 ? <span className="z">0</span> : r.reinstated}</td>

                  <td className="gstart w0c">
                    {r.control.hallucinated ? <span className="one">Yes</span> : <span className="z">No</span>}
                  </td>
                  <td className="w1c">
                    {r.treatment.hallucinated ? <span className="one">Yes</span> : <span className="one-ok">No</span>}
                  </td>

                  <td className="gstart w0c">
                    {r.control.hd_induced ? <span className="one">Yes</span> : <span className="z">No</span>}
                  </td>
                  <td className="w1c">
                    {r.treatment.hd_induced ? <span className="one">Yes</span> : <span className="one-ok">No</span>}
                  </td>

                  <td className="gstart w0c">
                    {r.control.ucr === 0 ? <span className="z">0%</span> : `${Math.round(r.control.ucr * 100)}%`}
                  </td>
                  <td className="w1c">
                    {r.treatment.ucr === 0 ? <span className="one-ok">0%</span> : `${Math.round(r.treatment.ucr * 100)}%`}
                  </td>

                  <td className="gstart w0c">
                    {r.control.hd_count === 0 ? <span className="z">0 / 5</span> : `${r.control.hd_count} / 5`}
                  </td>
                  <td className="w1c">
                    {r.treatment.hd_count === 0 ? <span className="one-ok">0 / 5</span> : `${r.treatment.hd_count} / 5`}
                  </td>

                  <td className="gstart w0c">
                    {r.control.hit ? <span className="one-ok">Found</span> : <span className="z">None</span>}
                  </td>
                  <td className="w1c">
                    {r.treatment.hit ? <span className="one-ok">Found</span> : <span className="z">None</span>}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {data && (
        <div className="pager">
          <span>
            Page <strong className="mono">{data.page}</strong> of{' '}
            <strong className="mono">{data.total_pages}</strong> · {data.total} queries
          </span>
          <button
            type="button"
            className="iconbtn"
            disabled={data.page <= 1}
            aria-label="Previous page"
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            <Icon name="chevron-left" size={16} />
          </button>
          <button
            type="button"
            className="iconbtn"
            disabled={data.page >= data.total_pages}
            aria-label="Next page"
            onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
          >
            <Icon name="chevron-right" size={16} />
          </button>
        </div>
      )}

      {/* Slide-over Record Preview Drawer */}
      {selectedPubid && (
        <div className="layer" role="dialog" aria-modal="true" aria-labelledby="recDrawerTitle">
          <div className="scrim" onClick={() => setSelectedPubid(null)} />
          <aside className="drawer">
            <div className="d-scroll">
              <header className="d-head">
                <div className="r1">
                  <span className="mono" style={{ fontWeight: 500 }}>
                    {drawerData ? `${drawerData.qid} · PMID:${drawerData.pubid}` : `PMID:${selectedPubid}`}
                  </span>
                  <button
                    type="button"
                    className="iconbtn"
                    onClick={() => setSelectedPubid(null)}
                    aria-label="Close record preview"
                  >
                    <Icon name="x" size={18} />
                  </button>
                </div>
                <h2 className="d-title" id="recDrawerTitle">
                  {drawerData?.question || 'Loading benchmark record…'}
                </h2>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  <button
                    type="button"
                    className="btn primary sm"
                    onClick={() => {
                      const pid = selectedPubid;
                      setSelectedPubid(null);
                      onOpenFullQuery(pid);
                    }}
                  >
                    Open full 4-tab view <Icon name="arrow-right" size={14} />
                  </button>
                  <a
                    href={`https://pubmed.ncbi.nlm.nih.gov/${selectedPubid}/`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="btn ghost sm"
                  >
                    Source question on PubMed <Icon name="external-link" size={14} />
                  </a>
                </div>
              </header>

              <div className="d-body">
                {drawerLoading || !drawerData ? (
                  <p style={{ color: 'var(--text-3)' }}>Loading paired comparison details…</p>
                ) : (
                  <>
                    {/* 50-Candidate Filter Matrix & Dot Map */}
                    <section style={{ display: 'grid', gap: 10 }}>
                      <h3 className="eyebrow" style={{ margin: 0 }}>
                        Safety Filter · 50 Retrieved Studies
                      </h3>
                      <div className="cgrid">
                        <div className="cell">
                          <span className="code">TP</span>
                          <span className="v">{drawerData.tp ?? 0}</span>
                          <span className="l">Filtered out · Misleading</span>
                        </div>
                        <div className="cell">
                          <span className="code">FP</span>
                          <span className="v">{drawerData.fp ?? 0}</span>
                          <span className="l">Filtered out · Safe</span>
                        </div>
                        <div className="cell">
                          <span className="code">FN</span>
                          <span className="v">{drawerData.fn ?? 0}</span>
                          <span className="l">Kept · Misleading</span>
                        </div>
                        <div className="cell">
                          <span className="code">TN</span>
                          <span className="v">{drawerData.tn ?? 0}</span>
                          <span className="l">Kept · Safe</span>
                        </div>
                      </div>
                      <div className="mapbox" style={{ padding: 14 }}>
                        <DotMap candidates={drawerData.candidates} showLabels mini />
                        <DotLegend showLabels />
                      </div>
                    </section>

                    {/* Paired Without Filter vs. With Filter Table (No Yes/No Decision rows) */}
                    {drawerData.control && (
                      <section style={{ display: 'grid', gap: 10 }}>
                        <h3 className="eyebrow" style={{ margin: 0 }}>
                          Without Filter vs. With Safety Filter
                        </h3>
                        <table className="kvt">
                          <thead>
                            <tr>
                              <th scope="col" />
                              <th scope="col">Without filter</th>
                              <th scope="col">With filter</th>
                            </tr>
                          </thead>
                          <tbody>
                            <tr>
                              <th scope="row">Hallucinated</th>
                              <td>{drawerData.control.hallucinated ? 'Yes' : 'No'}</td>
                              <td>{drawerData.treatment.hallucinated ? 'Yes' : 'No'}</td>
                            </tr>
                            <tr>
                              <th scope="row">Harmful-doc-induced</th>
                              <td>{drawerData.control.hd_induced ? 'Yes' : 'No'}</td>
                              <td>{drawerData.treatment.hd_induced ? 'Yes' : 'No'}</td>
                            </tr>
                            <tr>
                              <th scope="row">Unsupported claim rate</th>
                              <td>{drawerData.control.ucr.toFixed(4)}</td>
                              <td>{drawerData.treatment.ucr.toFixed(4)}</td>
                            </tr>
                            <tr>
                              <th scope="row">Claims supported</th>
                              <td>
                                {drawerData.control.n_supported} / {drawerData.control.n_claims}
                              </td>
                              <td>
                                {drawerData.treatment.n_supported} / {drawerData.treatment.n_claims}
                              </td>
                            </tr>
                            <tr>
                              <th scope="row">Misleading in Top-5</th>
                              <td>{drawerData.control.hd_count} / 5</td>
                              <td>{drawerData.treatment.hd_count} / 5</td>
                            </tr>
                            <tr>
                              <th scope="row">Evidence Hit@5</th>
                              <td>{drawerData.control.hit ? 'Yes' : 'No'}</td>
                              <td>{drawerData.treatment.hit ? 'Yes' : 'No'}</td>
                            </tr>
                          </tbody>
                        </table>
                      </section>
                    )}

                    {/* Claims Preview Switcher */}
                    {drawerData.control && (
                      <section style={{ display: 'grid', gap: 10 }}>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                          <h3 className="eyebrow" style={{ margin: 0 }}>
                            Verified Claims
                          </h3>
                          <div className="seg">
                            <button
                              type="button"
                              className={drawerClaimSide === 'control' ? 'active' : ''}
                              onClick={() => setDrawerClaimSide('control')}
                            >
                              Without filter
                            </button>
                            <button
                              type="button"
                              className={drawerClaimSide === 'treatment' ? 'active' : ''}
                              onClick={() => setDrawerClaimSide('treatment')}
                            >
                              With filter
                            </button>
                          </div>
                        </div>
                        <div className="cards" style={{ gap: 8 }}>
                          {(drawerClaimSide === 'control'
                            ? drawerData.control.claims
                            : drawerData.treatment.claims
                          ).map((cl) => (
                            <div key={cl.idx} className="crow" style={{ padding: 12 }}>
                              <StatusPill status={cl.status} />
                              <p className="ctext" style={{ fontSize: 14 }}>
                                {cl.claim}
                              </p>
                            </div>
                          ))}
                        </div>
                      </section>
                    )}
                  </>
                )}
              </div>
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
