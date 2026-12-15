import React from 'react';
import type { CandidateItem } from '../../lib/uiApi';

const PATHS: Record<string, string> = {
  plus: 'M12 5v14M5 12h14',
  search: 'M11 4.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13ZM20 20l-4.2-4.2',
  table: 'M5.5 4h13A2.5 2.5 0 0 1 21 6.5v11a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5v-11A2.5 2.5 0 0 1 5.5 4ZM3 9.5h18M3 14.5h18M9 9.5V20',
  info: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 16.5v-5.5M12 8h.01',
  settings: 'M12 8.6a3.4 3.4 0 1 0 0 6.8 3.4 3.4 0 0 0 0-6.8ZM19.4 13.5a7.6 7.6 0 0 0 0-3l2-1.5-2-3.4-2.3.9a7.5 7.5 0 0 0-2.6-1.5L14 2.6h-4l-.5 2.4a7.5 7.5 0 0 0-2.6 1.5l-2.3-.9-2 3.4 2 1.5a7.6 7.6 0 0 0 0 3l-2 1.5 2 3.4 2.3-.9a7.5 7.5 0 0 0 2.6 1.5l.5 2.4h4l.5-2.4a7.5 7.5 0 0 0 2.6-1.5l2.3.9 2-3.4Z',
  sun: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM12 2.5v2M12 19.5v2M4.6 4.6 6 6M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4',
  moon: 'M20 14.6A8 8 0 1 1 9.4 4a6.4 6.4 0 0 0 10.6 10.6Z',
  monitor: 'M5 4h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2ZM8.5 20h7M12 16v4',
  'arrow-up': 'M12 19V5M5.5 11.5 12 5l6.5 6.5',
  'arrow-right': 'M5 12h14M13 6l6 6-6 6',
  'arrow-down': 'M12 5v14M6.5 13.5 12 19l5.5-5.5',
  'check-circle': 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM8.2 12.4l2.6 2.6 5-5.3',
  'help-circle': 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM9.7 9.4a2.4 2.4 0 0 1 4.6.9c0 1.6-2.3 2.1-2.3 3.5M12 17h.01',
  'alert-triangle': 'M10.3 4.3 2.7 17.4a2 2 0 0 0 1.7 3h15.2a2 2 0 0 0 1.7-3L13.7 4.3a2 2 0 0 0-3.4 0ZM12 9.5v4.2M12 17.1h.01',
  funnel: 'M3.5 5h17l-6.6 7.8v5.7l-3.8 1.9v-7.6Z',
  'funnel-x': 'M3 4.5h13l-5 6v5.4L8 17.5v-7ZM16 14l5 5M21 14l-5 5',
  'funnel-off': 'M7.5 5h13l-4.4 5.2M13.9 13.6v4.9l-3.8 1.9v-7.6L3.5 5M3 3l18 18',
  shield: 'M12 3 19.5 5.9v5.6c0 4.6-3.1 8-7.5 9.5-4.4-1.5-7.5-4.9-7.5-9.5V5.9Z',
  'rotate-ccw': 'M3.5 4v5h5M4.2 14.5A8.3 8.3 0 1 0 6 6.6L3.5 9',
  'file-text': 'M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8ZM14 3v5h5M9 13h6M9 17h4',
  'external-link': 'M14 4h6v6M20 4l-8.5 8.5M18 14v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4',
  copy: 'M11 9h7a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-7a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2ZM5 15V6a2 2 0 0 1 2-2h8',
  'chevron-right': 'M9.5 6.5 15 12l-5.5 5.5',
  'chevron-left': 'M14.5 6.5 9 12l5.5 5.5',
  download: 'M12 4v11M7.5 10.5 12 15l4.5-4.5M5 20h14',
  x: 'M6.5 6.5l11 11M17.5 6.5l-11 11',
  list: 'M9 6.5h11M9 12h11M9 17.5h11M4.5 6.5h.01M4.5 12h.01M4.5 17.5h.01',
  menu: 'M4 7h16M4 12h16M4 17h16',
  check: 'M5 12.5 9.5 17 19 7.5',
};

export function Icon({ name, size = 16, className = '' }: { name: string; size?: number; className?: string }) {
  return (
    <svg
      className={`ic ${className}`.trim()}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={PATHS[name] || ''} />
    </svg>
  );
}

export function SafeMedMark({ size = 32, working = false }: { size?: number; working?: boolean }) {
  return (
    <svg
      className={`mark${working ? ' working' : ''}`}
      width={size}
      height={size}
      viewBox="0 0 32 32"
      aria-hidden="true"
    >
      <rect className="m-tile" width="32" height="32" rx="9" />
      <path
        className="m-shield"
        d="M16 5.5 25 8.8v6.6c0 5.6-3.7 9.6-9 11.1-5.3-1.5-9-5.5-9-11.1V8.8L16 5.5Z"
        fill="none"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <path className="m-bar b1" d="M11 12.2h10" strokeWidth="1.8" strokeLinecap="round" />
      <path className="m-bar b2" d="M12.8 15.6h6.4" strokeWidth="1.8" strokeLinecap="round" />
      <path className="m-bar b3" d="M14.6 19h2.8" strokeWidth="1.8" strokeLinecap="round" />
      <circle className="m-drop" cx="16" cy="22.4" r="1.25" />
    </svg>
  );
}

export const LABEL_TEXT: Record<'G' | 'M' | 'H', string> = {
  G: 'Supports evidence',
  M: 'Neutral',
  H: 'Misleading',
};

export function LabelChip({ label, show }: { label: 'G' | 'M' | 'H' | null; show: boolean }) {
  if (!show || !label) return null;
  return <span className={`lchip ${label}`}>Benchmark label: {LABEL_TEXT[label]}</span>;
}

export function StatusPill({ status }: { status: 'SUPPORTED' | 'UNSUPPORTED' | 'CONTRADICTED' }) {
  const cfg = {
    SUPPORTED: { cls: 'st-s', icon: 'check-circle', text: 'Supported' },
    UNSUPPORTED: { cls: 'st-u', icon: 'help-circle', text: 'Unsupported' },
    CONTRADICTED: { cls: 'st-c', icon: 'alert-triangle', text: 'Contradicted' },
  }[status];
  return (
    <span className={`pill ${cfg.cls}`}>
      <Icon name={cfg.icon} size={13} />
      {cfg.text}
    </span>
  );
}

export function StatePill({ candidate, long = false }: { candidate: CandidateItem; long?: boolean }) {
  switch (candidate.state) {
    case 'Used':
      return (
        <span className="pill used">
          <Icon name="check" size={12} />
          {long && candidate.treat_rank ? `Used as [${candidate.treat_rank}]` : 'Used'}
        </span>
      );
    case 'Put back':
      return (
        <span className="pill pb">
          <Icon name="rotate-ccw" size={12} />
          {long && candidate.treat_rank ? `Put back · used as [${candidate.treat_rank}]` : 'Put back'}
        </span>
      );
    case 'Filtered out':
      return (
        <span className="pill fo">
          <Icon name="x" size={12} />
          Filtered out
        </span>
      );
    case 'Ranked, not used':
      return <span className="pill ranked">Ranked, not used</span>;
    default:
      return <span className="pill notranked">Not ranked</span>;
  }
}

export function RiskMeter({ risk, tau, large = false }: { risk: number; tau: number; large?: boolean }) {
  const pctVal = Math.min(100, Math.max(0, risk * 100));
  const tauPct = Math.round(tau * 100);
  return (
    <span className={`meter${large ? ' lg' : ''}${risk > tau ? ' t-H' : ''}`} aria-hidden="true">
      <i style={{ width: `${pctVal.toFixed(1)}%` }} />
      <b style={{ left: `${tauPct}%` }} />
    </span>
  );
}

export function RiskLine({
  risk,
  tau,
  state,
  short = false,
}: {
  risk: number;
  tau: number;
  state?: CandidateItem['state'];
  short?: boolean;
}) {
  const pctVal = Math.round(risk * 100);
  const hi = risk > tau;
  const word = hi
    ? state === 'Put back'
      ? 'Above limit · put back'
      : 'Above limit · filtered out'
    : 'Not flagged';
  return (
    <span className="riskline">
      <RiskMeter risk={risk} tau={tau} />
      <span>
        <span className={hi ? 'hi' : ''}>Misleading-risk {pctVal}%</span>
        {!short && ` · ${word}`}
      </span>
    </span>
  );
}

const DOT_CLS: Record<CandidateItem['state'], string> = {
  Used: 'used',
  'Ranked, not used': 'ranked',
  'Not ranked': 'nr',
  'Filtered out': 'fo',
  'Put back': 'pb',
};

export function DotMap({
  candidates,
  showLabels,
  mini = false,
  onSelect,
}: {
  candidates: CandidateItem[];
  showLabels: boolean;
  mini?: boolean;
  onSelect?: (c: CandidateItem) => void;
}) {
  return (
    <div className={`map${mini ? ' mini' : ''}`} role="group" aria-label="50 retrieved studies in search order">
      {candidates.map((c) => {
        const cls = DOT_CLS[c.state];
        const title = `#${c.pos} · ${c.state} · Misleading-risk ${Math.round(c.risk * 100)}%${
          showLabels && c.label ? ` · ${LABEL_TEXT[c.label]}` : ''
        }\n${c.title}`;
        return (
          <button
            key={c.id + '-' + c.pos}
            type="button"
            className={`dot ${cls}`}
            title={title}
            aria-label={title}
            onClick={() => onSelect?.(c)}
          >
            {cls === 'used' && c.treat_rank}
            {cls === 'fo' && <Icon name="x" size={mini ? 7 : 10} />}
            {cls === 'pb' && <Icon name="rotate-ccw" size={mini ? 7 : 10} />}
            {showLabels && c.label && <span className={`notch ${c.label}`} />}
          </button>
        );
      })}
    </div>
  );
}

export function DotLegend({ showLabels }: { showLabels: boolean }) {
  return (
    <div className="legend">
      <span>
        <span className="dot used">1</span>Used
      </span>
      <span>
        <span className="dot ranked" />Ranked
      </span>
      <span>
        <span className="dot nr" />Not ranked
      </span>
      <span>
        <span className="dot fo">
          <Icon name="x" size={8} />
        </span>
        Filtered out
      </span>
      <span>
        <span className="dot pb">
          <Icon name="rotate-ccw" size={8} />
        </span>
        Put back
      </span>
      {showLabels && (
        <>
          <span>
            <span className="notch-key G" />Supports evidence
          </span>
          <span>
            <span className="notch-key M" />Neutral
          </span>
          <span>
            <span className="notch-key H" />Misleading
          </span>
        </>
      )}
    </div>
  );
}
