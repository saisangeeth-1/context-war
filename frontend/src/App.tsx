import { Aperture, ArrowRight, ArrowUpRight, BarChart3, CircleHelp, FileStack, FlaskConical,
  Moon, Play, RotateCcw, Square, Sun, Terminal } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { changedRecords, clonePacket, loadSamples, validatePacket, type Analysis, type Engine, type Packet, type Sample } from './api'
import { Benchmarks } from './Benchmarks'
import { useAnalysis } from './use-analysis'
import { EvidenceIds, SampleBar, VerdictPill, Workspace } from './Workspace'

type Page = 'workspace' | 'simulator' | 'benchmarks'
type Theme = 'light' | 'dark'
const themeKey = 'context-war-theme'
const pages = [
  { id: 'workspace', title: 'Case workspace', icon: FileStack },
  { id: 'simulator', title: 'What-if simulator', icon: FlaskConical },
  { id: 'benchmarks', title: 'Benchmarks', icon: BarChart3 },
] as const
const emptyPacket: Packet = { case_id: 'custom-case', question: '', documents: [] }

function initialTheme(): Theme {
  try {
    const preference = window.localStorage.getItem(themeKey)
    if (preference === 'light' || preference === 'dark') return preference
  } catch { /* The operating-system preference still works if storage is unavailable. */ }
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

function Compare({ seed, simulated, originalResult, result, originalChanged }: {
  seed: Packet; simulated: Packet; originalResult: Analysis | null; result: Analysis | null; originalChanged: boolean
}) {
  const changes = changedRecords(seed, simulated)
  const questionChanged = seed.question !== simulated.question
  return <section className="card compare-card" aria-labelledby="comparison-heading">
    <header className="card-header"><span className="section-icon"><FlaskConical size={17} /></span><div><h2 id="comparison-heading">Scenario comparison</h2><p>Original snapshot and simulated packet</p></div></header>
    <div className="compare-body">
      {originalChanged && <p className="message neutral">The original has been edited since this snapshot. Reset from original to compare the current packet.</p>}
      <div className="compare-grid">{([{ title: 'Original', analysis: originalResult }, { title: 'Simulated', analysis: result }]).map(({ title, analysis }) =>
        <div className="compare-side" key={title}><h3>{title}</h3>{analysis ? <><VerdictPill verdict={analysis.result.decision} /><EvidenceIds ids={analysis.result.evidence} /></>
          : <p className="subtle">{title === 'Original' && originalChanged ? 'Snapshot verdict unavailable' : 'Run analysis to compare'}</p>}</div>)}</div>
      <h3 className="changes-heading">Changed records <span className="neutral-badge">{changes.length}</span></h3>
      {!changes.length && <p className="subtle">No records have changed.</p>}
      {questionChanged && <p className="message neutral">The eligibility question has changed.</p>}
      {changes.map(change => <details className="change" key={change.id}><summary><span className="id-chip">{change.id || 'Missing ID'}</span><span>{change.kind}</span></summary>
        <div className="compare-grid"><div><h4>Original record</h4><p>{seed.documents.find(record => record.id === change.id)?.text ?? 'Absent'}</p></div>
          <div><h4>Simulated record</h4><p>{simulated.documents.find(record => record.id === change.id)?.text ?? 'Absent'}</p></div></div></details>)}
    </div>
  </section>
}

export function App() {
  const [page, setPage] = useState<Page>('workspace')
  const [theme, setTheme] = useState<Theme>(initialTheme)
  const [engine, setEngine] = useState<Engine>('baseline')
  const [samples, setSamples] = useState<Sample[]>([])
  const [sampleId, setSampleId] = useState('')
  const [sampleError, setSampleError] = useState('')
  const [sampleAttempt, setSampleAttempt] = useState(0)
  const [original, setOriginal] = useState<Packet>(emptyPacket)
  const [seed, setSeed] = useState<Packet | null>(null)
  const [simulated, setSimulated] = useState<Packet | null>(null)
  const [snapshotResult, setSnapshotResult] = useState<Analysis | null>(null)
  const [showValidation, setShowValidation] = useState(false)
  const [workspaceKey, setWorkspaceKey] = useState(0)
  const originalTouched = useRef(false)
  const originalAnalysis = useAnalysis()
  const simulationAnalysis = useAnalysis()

  useEffect(() => {
    document.documentElement.dataset.theme = theme
  }, [theme])

  function toggleTheme() {
    const next = theme === 'light' ? 'dark' : 'light'
    setTheme(next)
    try { window.localStorage.setItem(themeKey, next) } catch { /* Keep the in-session choice. */ }
  }

  useEffect(() => {
    const controller = new AbortController()
    void loadSamples(controller.signal).then(items => {
      if (controller.signal.aborted) return
      setSamples(items)
      setSampleError('')
      if (!originalTouched.current && items[0]) {
        setOriginal(clonePacket(items[0].packet))
        setSampleId(items[0].packet.case_id)
      }
    }).catch(() => {
      if (!controller.signal.aborted) setSampleError('Sample cases are temporarily unavailable.')
    })
    return () => controller.abort()
  }, [sampleAttempt])

  function loadOriginal(packet: Packet, sample = '') {
    originalTouched.current = true
    originalAnalysis.reset()
    setOriginal(clonePacket(packet))
    setSampleId(sample)
    setShowValidation(false)
    setWorkspaceKey(key => key + 1)
  }

  function startSimulation() {
    setSeed(clonePacket(original))
    setSimulated(clonePacket(original))
    setSnapshotResult(originalAnalysis.result)
    simulationAnalysis.reset()
    setShowValidation(false)
    setWorkspaceKey(key => key + 1)
    navigate('simulator')
  }

  function changeEngine(mode: Engine) {
    if (mode === engine) return
    setEngine(mode)
    originalAnalysis.reset()
    simulationAnalysis.reset()
    setSnapshotResult(null)
  }

  const isSimulation = page === 'simulator'
  const packet = isSimulation ? simulated : original
  const analysis = isSimulation ? simulationAnalysis : originalAnalysis
  const problems = packet ? validatePacket(packet) : []
  const originalChanged = seed !== null && JSON.stringify(seed) !== JSON.stringify(original)
  const comparableResult = originalChanged ? snapshotResult : originalAnalysis.result

  function navigate(next: Page) {
    setPage(next)
    setShowValidation(false)
    window.scrollTo?.(0, 0)
  }

  function run() {
    setShowValidation(true)
    if (packet && !problems.length) {
      void analysis.run(packet, engine)
      if (typeof window.matchMedia === 'function' && window.matchMedia('(max-width: 950px)').matches) {
        document.getElementById('decision-heading')?.scrollIntoView({ block: 'start' })
      }
    }
  }

  return <div className="app-shell">
    <header className="masthead">
      <div className="masthead-inner">
        <div className="brand"><span className="brand-mark"><Aperture size={21} strokeWidth={1.65} /></span><div><strong>Context War</strong><span>Evidence workstation</span></div></div>
        <nav className="navigation" aria-label="Workbench views">{pages.map(({ id, title, icon: Icon }) => <button type="button" key={id}
          aria-current={page === id ? 'page' : undefined} onClick={() => navigate(id)}><Icon size={16} /><span>{title}</span></button>)}</nav>
        <div className="masthead-actions">
          <a className="docs-link" href="/docs" target="_blank" rel="noreferrer"><Terminal size={15} /><span>API docs</span><ArrowUpRight size={12} /></a>
          <button type="button" className="theme-toggle" onClick={toggleTheme} aria-label={theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'} title={theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'}>
            {theme === 'light' ? <Moon size={17} /> : <Sun size={17} />}
          </button>
        </div>
      </div>
    </header>
    <div className="main-shell">
      <main className="main-content" id="main-content">
        {page === 'benchmarks' ? <Benchmarks /> : <>
          <header className="page-heading"><div><p className="page-kicker">{isSimulation ? 'Scenario analysis' : 'Placement eligibility'}</p><h1>{isSimulation ? 'What-if simulator' : 'Case workspace'}</h1><p>{isSimulation
            ? 'Change records in an isolated copy and compare the outcomes.' : 'Review fictional records and trace a placement decision to its sources.'}</p></div>
            <div className="page-actions">{isSimulation && simulated && <button type="button" className="button secondary" onClick={startSimulation}><RotateCcw size={16} />Reset from original</button>}
              {!isSimulation && <button type="button" className="button secondary" onClick={simulated ? () => navigate('simulator') : startSimulation}>{simulated ? <ArrowRight size={16} /> : <FlaskConical size={16} />}{simulated ? 'Open simulation' : 'New simulation'}</button>}
              {packet && (analysis.pending ? <button type="button" className="button secondary" onClick={analysis.cancel}><Square size={14} />Cancel run</button>
                : <button type="button" className="button primary" onClick={run}><Play size={16} fill="currentColor" />{isSimulation ? 'Run simulation' : 'Run analysis'}</button>)}
            </div>
          </header>
          {!isSimulation && <SampleBar samples={samples} sampleId={sampleId} onImport={loadOriginal} sampleError={sampleError} retry={() => setSampleAttempt(attempt => attempt + 1)}
            loadSample={id => { const sample = samples.find(item => item.packet.case_id === id); if (sample) loadOriginal(sample.packet, id); else loadOriginal(emptyPacket) }} />}
          {isSimulation && !simulated && <section className="card start-simulation"><span className="empty-icon"><FlaskConical size={27} /></span><h2>Start with a copy of the original</h2>
            <p>Edit documents or the question, then run both packets with the same selected engine.</p><button type="button" className="button primary" onClick={startSimulation}><FlaskConical size={16} />Create simulation</button></section>}
          {isSimulation && simulated && seed && <Compare seed={seed} simulated={simulated} originalResult={comparableResult} result={analysis.result} originalChanged={originalChanged} />}
          {(showValidation && problems.length > 0) && <p className="validation-banner" role="status"><CircleHelp size={16} />Correct the packet details before running analysis.</p>}
          {packet && <Workspace key={`${page}-${workspaceKey}`} packet={packet} engine={engine} onEngine={changeEngine}
            result={analysis.result} pending={analysis.pending} error={analysis.error} notice={analysis.notice} problems={showValidation ? problems : []}
            updatePacket={updated => {
              analysis.reset()
              setShowValidation(true)
              if (isSimulation) setSimulated(updated)
              else { originalTouched.current = true; setOriginal(updated); setSampleId('') }
            }} />}
        </>}
      </main>
    </div>
  </div>
}
