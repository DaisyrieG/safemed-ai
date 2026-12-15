import React from 'react';
import { Icon } from './Icons';

interface HowItWorksProps {
  tauSafe: number;
  onBrowseRecords: () => void;
}

export function HowItWorks({ tauSafe, onBrowseRecords }: HowItWorksProps) {
  const tauPct = Math.round(tauSafe * 100);
  const steps = [
    {
      icon: 'search',
      name: 'Search',
      desc: 'Retrieves the 50 closest studies from 211,269 indexed PubMed biomedical abstracts.',
    },
    {
      icon: 'funnel',
      name: 'Safety Screen',
      desc: `Scores each study's risk of misleading the answer. Studies above the ${tauPct}% safety limit are set aside before ranking.`,
    },
    {
      icon: 'list',
      name: 'Rank',
      desc: 'Ranks up to 30 surviving studies by clinical relevance and selects the top 5.',
    },
    {
      icon: 'file-text',
      name: 'Synthesize',
      desc: 'Writes a concise evidence summary strictly grounded in the 5 selected PubMed abstracts with inline citations.',
    },
    {
      icon: 'check-circle',
      name: 'Verify Claims',
      desc: 'Breaks the answer into atomic statements and verifies each claim against source abstracts.',
    },
  ];

  const defs: [string, string][] = [
    [
      'Misleading-risk',
      "The safety filter's estimated probability that a retrieved study is topically similar yet factually misleading for the specific question.",
    ],
    ['Safety limit', `Studies with misleading-risk above ${tauPct}% are filtered out before relevance ranking.`],
    ['Filtered out', 'Removed during pre-reranking screening and kept out of the top-5 context.'],
    ['Put back (Fallback)', 'Lowest-risk filtered studies temporarily reinstated only if fewer than 5 studies pass screening.'],
    [
      'Supported / Unsupported / Contradicted',
      'Whether each atomic statement is backed by the evidence, absent from it, or in direct conflict with it.',
    ],
    ['Compare without filter', 'Side-by-side comparison showing what standard ranking produces when pre-reranking screening is turned off.'],
  ];

  const limits = [
    'Intended for biomedical literature synthesis and clinical education — not a medical device and not a substitute for clinical judgment.',
    'Indexed over PubMed abstracts rather than full-text articles, clinical guidelines, or patient electronic health records.',
    'Pre-reranking screening substantially lowers harmful exposure and hallucinations, but can still miss some misleading studies or over-filter supportive studies.',
    'Automated claim verification assists rapid review and should be confirmed by reading the linked PubMed abstract.',
  ];

  return (
    <article className="about">
      <h1>How SafeMed works</h1>
      <p className="lead">
        Every clinical summary shows the exact PubMed studies used, the studies set aside by safety screening, a direct
        unfiltered comparison, and claim-by-claim verification.
      </p>

      <h2>Five stages, every question</h2>
      <ol className="steps">
        {steps.map((s, i) => (
          <li key={s.name} className={`step s${i + 1}`}>
            <span className="node">
              <Icon name={s.icon} size={20} />
            </span>
            <b>
              <span className="mono" style={{ color: 'var(--text-3)', fontSize: 12 }}>
                {i + 1}
              </span>
              {s.name}
            </b>
            <p>{s.desc}</p>
          </li>
        ))}
      </ol>

      <div
        style={{
          marginTop: 20,
          padding: '12px 16px',
          background: 'var(--surface)',
          border: '1px solid var(--border)',
          borderRadius: 12,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
          flexWrap: 'wrap',
          fontSize: 13.5,
        }}
      >
        <span>Explore all 500 paired benchmark comparisons with and without the safety filter.</span>
        <button type="button" className="linkbtn" onClick={onBrowseRecords}>
          Open Evaluation records →
        </button>
      </div>

      <h2>What it covers</h2>
      <div className="scopes">
        <span className="chip">Biomedical &amp; clinical research questions</span>
        <span className="chip">211,269 PubMed abstracts</span>
        <span className="chip">Clickable PubMed citations</span>
        <span className="chip">Side-by-side safety comparison</span>
      </div>

      <h2>Scope &amp; limitations</h2>
      <ul className="limits">
        {limits.map((l) => (
          <li key={l}>{l}</li>
        ))}
      </ul>

      <h2>Terms used in this interface</h2>
      <dl className="defs">
        {defs.map(([term, desc]) => (
          <React.Fragment key={term}>
            <dt>{term}</dt>
            <dd>{desc}</dd>
          </React.Fragment>
        ))}
      </dl>
    </article>
  );
}
