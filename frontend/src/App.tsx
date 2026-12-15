import React, { useCallback, useEffect, useState } from 'react';
import {
  fetchHealth,
  fetchRecordDetail,
  fetchRecords,
  runLiveQuery,
  runOnDemandCompare,
  type CandidateItem,
  type FeaturedExample,
  type HealthInfo,
  type QueryViewData,
} from './lib/uiApi';
import { AnswerWorkspace, type AnswerTab } from './components/safemed/AnswerWorkspace';
import { EvaluationRecords } from './components/safemed/EvaluationRecords';
import { HowItWorks } from './components/safemed/HowItWorks';
import { Icon, SafeMedMark } from './components/safemed/Icons';
import { SourceDrawer } from './components/safemed/SourceDrawer';

type ViewMode = 'ask' | 'records' | 'about';
type ThemeMode = 'system' | 'light' | 'dark';

interface RecentItem {
  id: string;
  question: string;
  pubid?: string;
  cached?: QueryViewData;
}

export default function App() {
  const [view, setView] = useState<ViewMode>('ask');
  const [theme, setTheme] = useState<ThemeMode>(() => {
    try {
      const saved = localStorage.getItem('safemed:theme:v2');
      if (saved === 'light' || saved === 'dark' || saved === 'system') return saved;
    } catch {
      // ignore storage failure
    }
    return 'light';
  });
  const [highlightClaims, setHighlightClaims] = useState(true);
  const [showLabels, setShowLabels] = useState(true);
  const [sideOpen, setSideOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);

  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [featured, setFeatured] = useState<FeaturedExample[]>([]);
  const [recent, setRecent] = useState<RecentItem[]>([]);

  const [activeData, setActiveData] = useState<QueryViewData | null>(null);
  const [activeTab, setActiveTab] = useState<AnswerTab>('sources');
  const [queryLoading, setQueryLoading] = useState(false);
  const [loadingQuestion, setLoadingQuestion] = useState('');
  const [queryError, setQueryError] = useState<string | null>(null);
  const [compareLoading, setCompareLoading] = useState(false);

  const [drawerState, setDrawerState] = useState<{
    candidate: CandidateItem;
    cond: 'treatment' | 'control';
    focusIdx: number | null;
  } | null>(null);

  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const showToast = useCallback((msg: string) => {
    setToastMsg(msg);
  }, []);

  useEffect(() => {
    if (!toastMsg) return;
    const t = setTimeout(() => setToastMsg(null), 2800);
    return () => clearTimeout(t);
  }, [toastMsg]);

  useEffect(() => {
    const root = document.documentElement;
    root.setAttribute('data-theme', theme);
    try {
      localStorage.setItem('safemed:theme:v2', theme);
    } catch {
      // ignore
    }
  }, [theme]);

  // Initial load: health + 4 featured benchmark cases
  useEffect(() => {
    fetchHealth()
      .then((h) => setHealth(h))
      .catch(() => setHealth(null));

    fetchRecords({ page: 1, page_size: 10 })
      .then((res) => {
        if (res.featured && res.featured.length) {
          setFeatured(res.featured);
          setRecent((prev) => {
            if (prev.length > 0) return prev;
            return res.featured.map((f) => ({
              id: f.pubid,
              pubid: f.pubid,
              question: f.question,
            }));
          });
        }
      })
      .catch(() => {
        // records endpoint optional
      });
  }, []);

  const handleOpenBenchmark = useCallback(async (pubid: string) => {
    setView('ask');
    setSideOpen(false);
    setDrawerState(null);
    setQueryError(null);
    setActiveTab('sources');
    setQueryLoading(true);
    setLoadingQuestion('Loading benchmark case…');
    try {
      const detail = await fetchRecordDetail(pubid);
      setActiveData(detail);
      setRecent((prev) => {
        const filtered = prev.filter((r) => r.id !== pubid);
        return [{ id: pubid, pubid, question: detail.question }, ...filtered].slice(0, 8);
      });
    } catch (err) {
      setQueryError(err instanceof Error ? err.message : 'Could not load benchmark case.');
    } finally {
      setQueryLoading(false);
    }
  }, []);

  const handleSubmitLiveQuestion = useCallback(async (question: string) => {
    setView('ask');
    setSideOpen(false);
    setDrawerState(null);
    setQueryError(null);
    setActiveTab('sources');
    setQueryLoading(true);
    setLoadingQuestion(question);
    try {
      const detail = await runLiveQuery(question, false);
      setActiveData(detail);
      const id = detail.run_id || detail.qid;
      setRecent((prev) => {
        const filtered = prev.filter((r) => r.id !== id);
        return [{ id, question: detail.question, cached: detail }, ...filtered].slice(0, 8);
      });
    } catch (err) {
      setQueryError(err instanceof Error ? err.message : 'Could not process this clinical question.');
    } finally {
      setQueryLoading(false);
    }
  }, []);

  const handleRequestCompare = useCallback(async () => {
    if (!activeData || activeData.has_control || !activeData.run_id || compareLoading) return;
    setCompareLoading(true);
    setQueryError(null);
    try {
      const res = await runOnDemandCompare(activeData.run_id);
      setActiveData((prev) => {
        if (!prev || prev.run_id !== res.run_id) return prev;
        const updated = { ...prev, has_control: true, control: res.control };
        setRecent((recs) =>
          recs.map((r) => (r.id === res.run_id ? { ...r, cached: updated } : r)),
        );
        return updated;
      });
    } catch (err) {
      setQueryError(err instanceof Error ? err.message : 'Could not generate unfiltered comparison.');
    } finally {
      setCompareLoading(false);
    }
  }, [activeData, compareLoading]);

  const handleCopyAnswer = async () => {
    if (!activeData) return;
    const byPos = new Map(activeData.candidates.map((c) => [c.pos, c]));
    const srcs = activeData.treatment.top5
      .map((pos, i) => {
        const c = byPos.get(pos);
        return c ? `[${i + 1}] ${c.title} (${c.sid}${c.pubmed_url ? ` · ${c.pubmed_url}` : ''})` : '';
      })
      .filter(Boolean)
      .join('\n');
    const txt = `${activeData.question}\n\n${activeData.treatment.answer}\n\nSources:\n${srcs}\n\nGenerated from 5 screened PubMed abstracts. Not medical advice.`;
    try {
      await navigator.clipboard.writeText(txt);
      showToast('Answer copied to clipboard');
    } catch {
      showToast('Copy unavailable');
    }
  };

  const handleNewQuestion = () => {
    setView('ask');
    setActiveData(null);
    setQueryError(null);
    setDrawerState(null);
    setSideOpen(false);
  };

  const isConnected = health?.status === 'ok' || health?.status === 'healthy' || !!health;
  const corpusLabel = (health?.corpus_size ?? 211269).toLocaleString();
  const tauSafe = activeData?.tau_safe ?? health?.tau_safe ?? 0.32;

  return (
    <div className={`app${sideOpen ? ' side-open' : ''}`}>
      {/* Sidebar */}
      <nav className="sidebar" aria-label="SafeMed navigation">
        <div className="side-head">
          <button type="button" className="brand" onClick={handleNewQuestion} aria-label="SafeMed AI home">
            <SafeMedMark size={32} working={queryLoading || compareLoading} />
            <span className="wordmark">
              <span className="wm">SafeMed</span>
              <span className="ai">AI</span>
            </span>
          </button>
          <button
            type="button"
            className="side-close"
            onClick={() => setSideOpen(false)}
            aria-label="Close navigation"
          >
            <Icon name="x" size={18} />
          </button>
        </div>

        <button type="button" className="btn-new" onClick={handleNewQuestion}>
          <Icon name="plus" size={18} />
          <span>New question</span>
        </button>

        <button
          type="button"
          className={`nav-item${view === 'ask' ? ' active' : ''}`}
          onClick={() => {
            setView('ask');
            setSideOpen(false);
          }}
        >
          <Icon name="search" size={18} />
          <span>Ask</span>
        </button>

        <div className="nav-group">Research</div>
        <button
          type="button"
          className={`nav-item${view === 'records' ? ' active' : ''}`}
          onClick={() => {
            setView('records');
            setSideOpen(false);
          }}
        >
          <Icon name="table" size={18} />
          <span>Evaluation records</span>
        </button>

        {recent.length > 0 && (
          <div className="recent">
            <div className="nav-group">Recent</div>
            <ul>
              {recent.map((item) => {
                const isCurrent =
                  view === 'ask' &&
                  activeData &&
                  ((item.pubid && activeData.pubid === item.pubid) || activeData.run_id === item.id);
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      className={isCurrent ? 'active' : ''}
                      title={item.question}
                      onClick={() => {
                        if (item.pubid) {
                          handleOpenBenchmark(item.pubid);
                        } else if (item.cached) {
                          setView('ask');
                          setActiveData(item.cached);
                          setActiveTab('sources');
                          setSideOpen(false);
                        }
                      }}
                    >
                      {item.question}
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        )}

        <div className="side-spacer" />

        <button
          type="button"
          className={`nav-item${view === 'about' ? ' active' : ''}`}
          onClick={() => {
            setView('about');
            setSideOpen(false);
          }}
        >
          <Icon name="info" size={18} />
          <span>How it works</span>
        </button>

        <button
          type="button"
          className="nav-item"
          onClick={() => setSettingsOpen((v) => !v)}
          aria-expanded={settingsOpen}
        >
          <Icon name="settings" size={18} />
          <span>Settings</span>
        </button>

        <div className={`status-pill${isConnected ? '' : ' offline'}`}>
          <span className="dot" />
          <span>{isConnected ? `Live · ${corpusLabel} abstracts` : 'Connecting…'}</span>
        </div>
      </nav>

      <div className="side-scrim" onClick={() => setSideOpen(false)} />

      {/* Main Content */}
      <div className="main">
        <header className="topbar">
          <div className="tb-mobile">
            <button
              type="button"
              className="menu-btn"
              onClick={() => setSideOpen(true)}
              aria-label="Open menu"
            >
              <Icon name="menu" size={20} />
            </button>
            <button type="button" className="brand" onClick={handleNewQuestion}>
              <SafeMedMark size={26} working={queryLoading || compareLoading} />
              <span className="wordmark">
                <span className="wm">SafeMed</span>
                <span className="ai">AI</span>
              </span>
            </button>
          </div>

          <nav className="crumbs" aria-label="Breadcrumb">
            {view === 'ask' && (
              <>
                <button type="button" onClick={handleNewQuestion}>
                  Ask
                </button>
                {activeData && (
                  <>
                    <Icon name="chevron-right" size={14} />
                    <span className="cur">{activeData.question}</span>
                  </>
                )}
              </>
            )}
            {view === 'records' && (
              <>
                <span>Research</span>
                <Icon name="chevron-right" size={14} />
                <span className="cur">Evaluation records (500 benchmark queries)</span>
              </>
            )}
            {view === 'about' && <span className="cur">How it works</span>}
          </nav>

          <div className="tb-right">
            {view === 'ask' && activeData && (
              <>
                {activeData.is_benchmark && (
                  <button
                    type="button"
                    className="switch"
                    role="switch"
                    aria-checked={showLabels}
                    onClick={() => setShowLabels((v) => !v)}
                    title="Show benchmark annotations for retrieved studies"
                  >
                    <span className="track">
                      <span className="thumb" />
                    </span>
                    Benchmark labels
                  </button>
                )}
                <button
                  type="button"
                  className="iconbtn"
                  onClick={handleCopyAnswer}
                  aria-label="Copy answer"
                  title="Copy answer"
                >
                  <Icon name="copy" size={18} />
                </button>
              </>
            )}
          </div>
        </header>

        <main className={`content${view === 'records' ? ' wide' : ''}`}>
          <div className="col">
            {view === 'ask' && (
              <AnswerWorkspace
                data={activeData}
                loading={queryLoading}
                loadingQuestion={loadingQuestion}
                error={queryError}
                featured={featured}
                activeTab={activeTab}
                compareLoading={compareLoading}
                highlightClaims={highlightClaims}
                showLabels={showLabels}
                onSelectTab={setActiveTab}
                onToggleHighlight={() => setHighlightClaims((v) => !v)}
                onSubmitQuestion={handleSubmitLiveQuestion}
                onOpenExample={handleOpenBenchmark}
                onOpenSource={(candidate, cond, focusIdx) =>
                  setDrawerState({ candidate, cond, focusIdx })
                }
                onRequestCompare={handleRequestCompare}
                onNavigateRecords={() => setView('records')}
                onNavigateAbout={() => setView('about')}
              />
            )}

            {view === 'records' && (
              <EvaluationRecords onOpenFullQuery={handleOpenBenchmark} />
            )}

            {view === 'about' && (
              <HowItWorks tauSafe={tauSafe} onBrowseRecords={() => setView('records')} />
            )}
          </div>
        </main>
      </div>

      {/* Settings Popover */}
      {settingsOpen && (
        <>
          <div
            style={{ position: 'fixed', inset: 0, zIndex: 75 }}
            onClick={() => setSettingsOpen(false)}
          />
          <div className="pop" style={{ left: 266, bottom: 56 }} role="dialog" aria-label="Settings">
            <h4>Settings</h4>
            <div className="prow">
              <span style={{ fontSize: 12.5, color: 'var(--text-2)', fontWeight: 500 }}>Theme</span>
              <div className="seg" role="radiogroup" aria-label="Theme">
                {(
                  [
                    ['system', 'monitor', 'System'],
                    ['light', 'sun', 'Light'],
                    ['dark', 'moon', 'Dark'],
                  ] as const
                ).map(([val, iconName, label]) => (
                  <button
                    key={val}
                    type="button"
                    className={theme === val ? 'active' : ''}
                    onClick={() => setTheme(val)}
                  >
                    <Icon name={iconName} size={14} />
                    {label}
                  </button>
                ))}
              </div>
            </div>
            <div className="prow">
              <div className="sw-row">
                <span style={{ fontSize: 12.5, color: 'var(--text-2)', fontWeight: 500 }}>
                  Highlight verified claims
                </span>
                <button
                  type="button"
                  className="switch"
                  role="switch"
                  aria-checked={highlightClaims}
                  onClick={() => setHighlightClaims((v) => !v)}
                >
                  <span className="track">
                    <span className="thumb" />
                  </span>
                </button>
              </div>
            </div>
          </div>
        </>
      )}

      {/* Slide-over Source Viewer Drawer */}
      <SourceDrawer
        candidate={drawerState?.candidate ?? null}
        tau={tauSafe}
        poolSize={activeData?.pool_size ?? 30}
        condition={
          drawerState
            ? drawerState.cond === 'control'
              ? activeData?.control ?? null
              : activeData?.treatment ?? null
            : null
        }
        focusSentenceIdx={drawerState?.focusIdx ?? null}
        showLabels={showLabels && !!activeData?.is_benchmark}
        onClose={() => setDrawerState(null)}
        onToast={showToast}
      />

      {toastMsg && (
        <div className="toast" role="status" aria-live="polite">
          <Icon name="check" size={16} />
          <span>{toastMsg}</span>
        </div>
      )}
    </div>
  );
}
