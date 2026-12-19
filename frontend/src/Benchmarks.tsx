import { BarChart3, FlaskConical } from 'lucide-react'

const cohorts = [
  {
    title: 'Original benchmark', count: '24 cases', context: 'Separate runs · M3.1 baseline and M4 repaired proof-first',
    baseline: [94.10, '23/24', '55.76 / 60', '0/24', '950.4 ms', '21,996', '0/24'],
    proof: [83.33, '20/24', '50.00 / 60', '4/24', '2,162.8 ms', '37,635', '2/24'],
    footnote: 'All four proof-first failures were upstream HTTP 503s during extraction. The two runs occurred separately, so the results do not isolate relative provider availability.',
  },
  {
    title: 'Paired holdout', count: '10 cases', context: 'M4 · Both modes on the same frozen packets',
    baseline: [99.14, '10/10', '59.14 / 60', '0/10', '902.0 ms', '9,831', '0/10'],
    proof: [98.80, '10/10', '58.80 / 60', '0/10', '2,646.5 ms', '23,075', '3/10'],
    footnote: 'Both modes returned valid decisions on all ten holdouts. Seven proof-first results were deterministically checked and three used baseline fallback.',
  },
] as const

const metrics = ['Mean competition score', 'Correct decisions', 'Mean evidence score', 'Invalid or absent responses', 'Mean engine latency', 'Reported tokens', 'Fallbacks']

export function Benchmarks() {
  return <>
    <div className="page-heading"><div><p className="page-kicker">Recorded evaluation · M4</p><h1>Engine benchmarks</h1><p>Accuracy, evidence quality, and runtime across two distinct cohorts.</p></div></div>
    <div className="benchmark-grid">{cohorts.map(cohort => <section className="card benchmark-card" key={cohort.title}>
      <header className="card-header"><span className="section-icon"><BarChart3 size={18} /></span><div><h2>{cohort.title}</h2><p>{cohort.context}</p></div><span className="neutral-badge ml-auto">{cohort.count}</span></header>
      <div className="benchmark-content"><div className="benchmark-bars" aria-label="Mean competition scores"><h3>Mean competition score <span>/ 100</span></h3>
        {(['baseline', 'proof'] as const).map(mode => <div className="benchmark-bar-row" key={mode}>
          <span>{mode === 'baseline' ? 'Baseline' : 'Proof-first'}</span><strong>{cohort[mode][0].toFixed(2)}</strong><div className="benchmark-track"><div className={mode} style={{ width: `${cohort[mode][0]}%` }} /></div>
        </div>)}
        <p className="benchmark-note">{cohort.footnote}</p>
      </div>
      <div className="benchmark-table-wrap"><table><thead><tr><th scope="col">Metric</th><th scope="col">Baseline</th><th scope="col">Proof-first</th></tr></thead>
        <tbody>{metrics.map((metric, index) => <tr key={metric}><th scope="row">{metric}</th><td>{index === 0 ? `${cohort.baseline[0].toFixed(2)} / 100` : cohort.baseline[index]}</td>
          <td>{index === 0 ? `${cohort.proof[0].toFixed(2)} / 100` : cohort.proof[index]}</td></tr>)}</tbody></table></div>
      </div>
    </section>)}</div>
    <div className="benchmark-disclosure"><FlaskConical size={20} /><div><strong>Evaluation scope</strong><p>These are synthetic placement packets with one attempt per mode. Production judging performance remains unmeasured. Baseline is the production default.</p></div></div>
  </>
}
