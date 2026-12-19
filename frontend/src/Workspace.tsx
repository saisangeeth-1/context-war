import { ArrowUpRight, BookOpen, Check, ChevronRight, CircleHelp, ClipboardCheck, Clock3, FileText,
  FlaskConical, Import, ListFilter, Pencil, Plus, ScanText, Search, ShieldCheck, Trash2, X } from 'lucide-react'
import { useLayoutEffect, useRef, useState } from 'react'
import { engineLabels, importPacket, verdictLabels, type Analysis, type Condition, type Engine,
  type Packet, type Sample, type Verdict } from './api'

export function VerdictPill({ verdict }: { verdict: Verdict }) {
  return <span className={`verdict ${verdict}`}><span className="status-dot" />{verdictLabels[verdict]}</span>
}

export function EvidenceIds({ ids, inspect }: { ids: string[]; inspect?: (id: string) => void }) {
  if (!ids.length) return <span className="subtle small">None</span>
  return <span className="evidence-list">{ids.map(id => inspect
    ? <button className="id-chip clickable" key={id} type="button" onClick={() => inspect(id)}>{id}<ArrowUpRight size={12} /></button>
    : <span className="id-chip" key={id}>{id}</span>)}</span>
}

const fallbackLabels = {
  invalid_extraction: 'The extracted output failed validation.',
  invalid_references: 'The extracted source references failed validation.',
  unsupported_proof: 'The verifier could not establish a supported proof.',
}

function AnalysisPanel({ engine, onEngine, result, pending, error, notice, inspect }: {
  engine: Engine; onEngine: (engine: Engine) => void; result: Analysis | null; pending: boolean;
  error: string; notice: string; inspect: (id: string) => void
}) {
  return <section className="card decision-panel" aria-labelledby="decision-heading" aria-busy={pending}>
    <header className="card-header"><span className="section-icon"><ClipboardCheck size={17} /></span>
      <div><h2 id="decision-heading">Decision analysis</h2></div>
    </header>
    <div className="decision-body">
      <label className="field-label" htmlFor="engine">Analysis engine</label>
      <select className="control engine-select" id="engine" value={engine} onChange={event => onEngine(event.target.value as Engine)}>
        <option value="baseline">Baseline · production</option>
        <option value="proof_first">Proof-first · experimental</option>
      </select>
      <p className="engine-description">{engine === 'baseline'
        ? 'Model judgement with response and evidence ID validation.'
        : 'Checks extracted facts against supported rules. May fall back to baseline.'}</p>
      {error && <div className="message error" role="alert"><CircleHelp size={17} />{error}</div>}
      {notice && <div className="message neutral" role="status">{notice}</div>}
      {pending ? <div className="decision-empty" role="status"><span className="spinner" /><strong>Analyzing the packet</strong><span>The selected engine is reviewing the supplied records.</span></div>
        : result ? <div className="decision-result" aria-live="polite">
          <VerdictPill verdict={result.result.decision} />
          <div className="decision-metadata"><span><Clock3 size={14} />{result.latency_ms.toLocaleString(undefined, { maximumFractionDigits: 1 })} ms</span>
            <span>{engineLabels[result.engine_used]} used</span></div>
          {result.fallback_reason && <p className="message neutral"><FlaskConical size={16} /><span><strong>Baseline fallback.</strong> {fallbackLabels[result.fallback_reason]}</span></p>}
          <div className="check-list">
            <div><Check size={15} /><span>Schema and evidence IDs validated</span></div>
            <div><ShieldCheck size={15} /><span>{result.deterministic_verification ? 'Deterministic checks on extracted claims' : 'Model judgement'}</span></div>
          </div>
          <h3>Selected evidence</h3><EvidenceIds ids={result.result.evidence} inspect={inspect} />
        </div> : <div className="decision-empty"><span className="empty-icon"><ScanText size={25} /></span>
          <strong>{error ? 'No decision returned' : 'Ready to analyze'}</strong><span>{error
            ? 'Resolve the error and run the case again.' : 'Run the case to see the verdict and its source records.'}</span></div>}
    </div>
  </section>
}

function ConditionList({ conditions, conflicts, inspect }: { conditions: Condition[]; conflicts: Condition[]; inspect: (id: string) => void }) {
  const heading = { pass: 'Satisfied', fail: 'Failed', unknown: 'Unresolved' }
  return <section className="verification-details">
    <h3>Deterministic results</h3>
    {conditions.map((condition, index) => <details className="condition" key={`${condition.field}-${index}`}>
      <summary><span>{condition.field}</span><span className={`outcome ${condition.outcome}`}>{heading[condition.outcome]}</span></summary>
      <div className="condition-content"><EvidenceIds ids={condition.evidence} inspect={inspect} />
        {condition.source && <blockquote>“{condition.source.quote}” <button type="button" className="text-button" onClick={() => inspect(condition.source!.document_id)}>{condition.source.document_id}</button></blockquote>}</div>
    </details>)}
    {!!conflicts.length && <><h3 className="conflict-heading">Unresolved conflicts</h3>{conflicts.map((conflict, index) =>
      <div className="conflict-row" key={`${conflict.field}-${index}`}><strong>{conflict.field}</strong><EvidenceIds ids={conflict.evidence} inspect={inspect} /></div>)}</>}
  </section>
}

function ImportDialog({ onImport, dialog }: { onImport: (packet: Packet) => void; dialog: React.RefObject<HTMLDialogElement | null> }) {
  const [json, setJson] = useState('')
  const [problem, setProblem] = useState('')
  const [reading, setReading] = useState(false)

  function applyImport() {
    try {
      onImport(importPacket(json))
      dialog.current?.close()
    } catch (error) {
      setProblem(error instanceof SyntaxError ? 'Enter valid JSON.' : (error as Error).message)
    }
  }

  return <dialog ref={dialog} className="import-dialog" onClose={() => { setProblem(''); setJson('') }} aria-labelledby="import-heading">
    <header className="card-header"><span className="section-icon"><Import size={18} /></span><div><h2 id="import-heading">Import JSON packet</h2><p>Replace the original case with a fictional packet.</p></div>
      <button type="button" className="icon-button ml-auto" onClick={() => dialog.current?.close()} aria-label="Close import"><X size={18} /></button></header>
    <div className="dialog-body">
      <label className="field-label" htmlFor="json-file">Choose a JSON file</label>
      <input id="json-file" type="file" accept=".json,application/json" className="file-input" onChange={async event => {
        const input = event.currentTarget
        const file = input.files?.[0]
        if (!file) return
        setReading(true)
        setProblem('')
        try { setJson(await file.text()) } catch { setProblem('Could not read the selected file.') }
        finally { setReading(false); input.value = '' }
      }} />
      <label className="field-label" htmlFor="json-packet">Or paste a JSON packet</label>
      <textarea className="control source-input" id="json-packet" rows={8} value={json} onChange={event => setJson(event.target.value)} placeholder={'{ "case_id": "demo", "question": "…", "documents": […] }'} />
      {problem && <p className="message error" role="alert">{problem}</p>}
      <div className="dialog-actions"><button type="button" className="button secondary" onClick={() => dialog.current?.close()}>Cancel</button><button type="button" className="button primary" onClick={applyImport} disabled={reading}>Import packet</button></div>
    </div>
  </dialog>
}

export function SampleBar({ samples, sampleId, loadSample, onImport, sampleError, retry }: {
  samples: Sample[]; sampleId: string; loadSample: (id: string) => void;
  onImport: (packet: Packet) => void; sampleError: string; retry: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  return <>
    <section className="sample-bar" aria-label="Case sources">
      <div className="sample-label"><BookOpen size={16} /><label htmlFor="sample-case">Sample case</label></div>
      <select className="control" id="sample-case" value={sampleId} onChange={event => loadSample(event.target.value)}>
        <option value="">Custom packet</option>{samples.map(sample => <option key={sample.packet.case_id} value={sample.packet.case_id}>{sample.title}</option>)}
      </select>
      <button type="button" className="button secondary" onClick={() => dialog.current?.showModal()}><Import size={16} />Import JSON</button>
      {sampleError && <div className="sample-error" role="status">{sampleError} <button type="button" className="text-button" onClick={retry}>Retry samples</button></div>}
    </section>
    <ImportDialog dialog={dialog} onImport={onImport} />
  </>
}

type WorkspaceProps = {
  packet: Packet; updatePacket: (packet: Packet) => void; engine: Engine; onEngine: (engine: Engine) => void;
  result: Analysis | null; pending: boolean; error: string; notice: string; problems: string[];
}

export function Workspace({ packet, updatePacket, engine, onEngine, result, pending, error, notice, problems }: WorkspaceProps) {
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')
  const [selected, setSelected] = useState(0)
  const [editing, setEditing] = useState(false)
  const inspector = useRef<HTMLHeadingElement>(null)
  const recordTable = useRef<HTMLDivElement>(null)
  const evidence = result?.result.evidence ?? []
  const active = packet.documents[selected]
  const query = search.trim().toLowerCase()
  const records = packet.documents.map((document, index) => ({ document, index })).filter(({ document }) =>
    (filter !== 'evidence' || evidence.includes(document.id))
      && (!query || `${document.id} ${document.text}`.toLowerCase().includes(query)))
  const excerpt = result?.conditions.find(condition => condition.source?.document_id === active?.id)?.source?.quote
  const location = active && excerpt ? active.text.indexOf(excerpt) : -1

  useLayoutEffect(() => {
    const list = recordTable.current
    const row = list?.querySelector<HTMLButtonElement>('[aria-current="true"]')
    if (!list || !row) return
    const top = row.offsetTop
    if (top < list.scrollTop || top + row.offsetHeight > list.scrollTop + list.clientHeight) {
      list.scrollTop = Math.max(0, top - (list.clientHeight - row.offsetHeight) / 2)
    }
  }, [selected, search, filter, packet.documents, result])

  function select(index: number, focus = false) {
    setSelected(index)
    setEditing(false)
    if (focus || (typeof window.matchMedia === 'function' && window.matchMedia('(max-width: 950px)').matches)) {
      inspector.current?.focus()
      inspector.current?.scrollIntoView?.({ block: 'nearest' })
    }
  }

  function inspect(id: string) {
    const index = packet.documents.findIndex(document => document.id === id)
    if (index >= 0) select(index, true)
  }

  function addRecord() {
    let number = packet.documents.length + 1
    while (packet.documents.some(document => document.id === `D${number}`)) number++
    updatePacket({ ...packet, documents: [...packet.documents, { id: `D${number}`, text: '' }] })
    setFilter('all')
    setSearch('')
    select(packet.documents.length, true)
    setEditing(true)
  }

  return <div className="work-grid">
      <section className="card case-brief" aria-labelledby="case-heading">
        <header className="card-header"><span className="section-icon"><FileText size={17} /></span><h2 id="case-heading">Case brief</h2></header>
        <div className="case-fields">
          <div><label className="field-label" htmlFor="case-id">Case ID</label>
            <input className="control case-id" id="case-id" value={packet.case_id} onChange={event => updatePacket({ ...packet, case_id: event.target.value })} /></div>
          <div><label className="field-label" htmlFor="eligibility-question">Eligibility question</label>
            <textarea className="control question" id="eligibility-question" rows={1} value={packet.question} onChange={event => updatePacket({ ...packet, question: event.target.value })} placeholder="Is the student eligible for the placement drive?" /></div>
          {!!problems.length && <div className="message error" role="alert"><CircleHelp size={16} /><ul>{problems.map(problem => <li key={problem}>{problem}</li>)}</ul></div>}
        </div>
      </section>
      <AnalysisPanel engine={engine} onEngine={onEngine} result={result} pending={pending} error={error} notice={notice} inspect={inspect} />
      <section className="card document-index" aria-labelledby="packet-heading">
        <header className="card-header"><span className="section-icon"><ListFilter size={17} /></span><div><h2 id="packet-heading">Document packet</h2><p>{packet.documents.length} {packet.documents.length === 1 ? 'record' : 'records'} in this packet</p></div>
          <button type="button" className="button secondary compact ml-auto" onClick={addRecord} disabled={packet.documents.length >= 100}><Plus size={15} />Add record</button></header>
        <div className="records-toolbar"><label className="search-control"><Search size={16} /><input aria-label="Search documents" placeholder="Search document IDs or text" value={search} onChange={event => setSearch(event.target.value)} /></label>
          <select className="control" aria-label="Filter documents" value={filter} onChange={event => setFilter(event.target.value)}><option value="all">All records</option><option value="evidence">Selected evidence</option></select></div>
        <div className="record-table" aria-label="Source records" ref={recordTable}>{records.length ? records.map(({ document, index }) =>
          <button type="button" key={index} aria-current={selected === index ? 'true' : undefined} onClick={() => select(index)} className={`record-row${selected === index ? ' selected' : ''}`}>
            <span className="record-summary"><span className="record-meta"><strong>{document.id || 'Missing ID'}</strong>{evidence.includes(document.id) && <span className="record-evidence">Evidence</span>}</span><span className="record-preview">{document.text || 'Add source text in the inspector'}</span></span>
            <ChevronRight className="record-chevron" size={15} />
          </button>) : <p className="no-records">{packet.documents.length ? 'No records match this filter.' : 'Add a record or import a packet to get started.'}</p>}</div>
      </section>
      <section className="card inspector" aria-labelledby="inspector-heading">
        <header className="card-header"><span className="section-icon"><ScanText size={17} /></span><div><h2 id="inspector-heading" ref={inspector} tabIndex={-1}>Evidence inspector</h2></div>
          {active && !editing && <button type="button" className="button secondary compact ml-auto" aria-label="Edit selected record" onClick={() => setEditing(true)}><Pencil size={15} />Edit source</button>}</header>
        <div className="inspector-body">
          {active ? editing ? <div className="record-editor">
            <label className="field-label" htmlFor="document-id">Document ID</label>
            <input className="control" id="document-id" value={active.id} onChange={event => updatePacket({ ...packet, documents: packet.documents.map((doc, index) => index === selected ? { ...doc, id: event.target.value } : doc) })} />
            <label className="field-label" htmlFor="source-text">Source text</label>
            <textarea className="control source-input" id="source-text" rows={5} value={active.text} onChange={event => updatePacket({ ...packet, documents: packet.documents.map((doc, index) => index === selected ? { ...doc, text: event.target.value } : doc) })} />
            <div className="editor-actions"><button type="button" className="button danger compact" onClick={() => {
              updatePacket({ ...packet, documents: packet.documents.filter((_, index) => index !== selected) })
              setSelected(Math.max(0, selected - 1)); setEditing(false)
            }}><Trash2 size={15} />Remove record</button><button type="button" className="button secondary compact" onClick={() => setEditing(false)}>Done</button></div>
          </div> : <><div className="source-label"><span className="source-kicker">Source record</span><span className="id-chip">{active.id || 'Missing ID'}</span>{evidence.includes(active.id) && <span className="record-evidence">Selected evidence</span>}</div>
            <div className="source-paper">{excerpt && location >= 0 ? <>{active.text.slice(0, location)}<mark>{excerpt}</mark>{active.text.slice(location + excerpt.length)}</> : active.text || 'This record has no source text.'}</div></>
            : <p className="subtle">Select a record to view its source text.</p>}
          {result?.deterministic_verification && <ConditionList conditions={result.conditions} conflicts={result.conflicts} inspect={inspect} />}
        </div>
      </section>
  </div>
}
