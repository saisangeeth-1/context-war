export type Engine = 'baseline' | 'proof_first'
export type Verdict = 'eligible' | 'ineligible' | 'insufficient_info'
export type RecordDocument = { id: string; text: string }
export type Packet = { case_id: string; question: string; documents: RecordDocument[] }
export type Sample = { title: string; packet: Packet; expected: Verdict; accepted_evidence: string[][] }
export type Condition = {
  field: string
  outcome: 'pass' | 'fail' | 'unknown'
  evidence: string[]
  source: { document_id: string; quote: string } | null
}
export type Analysis = {
  result: { decision: Verdict; evidence: string[] }
  requested_engine: Engine
  engine_used: Engine
  latency_ms: number
  schema_validated: true
  deterministic_verification: boolean
  fallback_reason: 'invalid_extraction' | 'invalid_references' | 'unsupported_proof' | null
  conditions: Condition[]
  conflicts: Condition[]
}

export const verdictLabels: Record<Verdict, string> = {
  eligible: 'Eligible', ineligible: 'Ineligible', insufficient_info: 'Insufficient information',
}

export const engineLabels: Record<Engine, string> = { baseline: 'Baseline', proof_first: 'Proof-first' }

export function clonePacket(packet: Packet): Packet {
  return { ...packet, documents: packet.documents.map(document => ({ ...document })) }
}

function object(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export function importPacket(json: string): Packet {
  const value: unknown = JSON.parse(json)
  if (!object(value) || Object.keys(value).length !== 3 || typeof value.case_id !== 'string'
      || typeof value.question !== 'string' || !Array.isArray(value.documents)) {
    throw new Error('Use a packet with case_id, question, and documents.')
  }
  const documents = value.documents.map((document: unknown, index: number) => {
    if (!object(document) || Object.keys(document).length !== 2 || typeof document.id !== 'string'
        || typeof document.text !== 'string') {
      throw new Error(`Record ${index + 1} must contain only a text ID and source text.`)
    }
    return { id: document.id, text: document.text }
  })
  const packet = { case_id: value.case_id, question: value.question, documents }
  const problems = validatePacket(packet)
  if (problems.length) throw new Error(problems[0])
  return packet
}

const length = (value: string) => Array.from(value).length

export function validatePacket(packet: Packet): string[] {
  const problems: string[] = []
  if (!packet.case_id.trim() || length(packet.case_id.trim()) > 256) problems.push('Enter a case ID of 1–256 characters.')
  if (!packet.question.trim() || length(packet.question.trim()) > 4000) problems.push('Enter a question of 1–4,000 characters.')
  if (!packet.documents.length || packet.documents.length > 100) problems.push('Include 1–100 source records.')
  const ids = new Set<string>()
  let total = 0
  packet.documents.forEach(({ id, text }, index) => {
    if (!id.trim() || id !== id.trim() || length(id) > 128) problems.push(`Record ${index + 1} needs an ID of 1–128 characters without surrounding spaces.`)
    if (ids.has(id)) problems.push(`Record ${index + 1} repeats a document ID.`)
    ids.add(id)
    const size = length(text.trim())
    if (!size || size > 20000) problems.push(`Record ${index + 1} needs 1–20,000 characters of source text.`)
    total += size
  })
  if (total > 120000) problems.push('The packet exceeds the 120,000-character limit.')
  return problems
}

function isVerdict(value: unknown): value is Verdict {
  return value === 'eligible' || value === 'ineligible' || value === 'insufficient_info'
}

export async function loadSamples(signal: AbortSignal): Promise<Sample[]> {
  const response = await fetch('/api/dashboard/samples', { signal })
  if (!response.ok) throw new Error('Sample cases are temporarily unavailable.')
  return response.json() as Promise<Sample[]>
}

export async function analyzePacket(packet: Packet, engine: Engine, signal: AbortSignal): Promise<Analysis> {
  const response = await fetch('/api/dashboard/analysis', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ case: packet, engine }), signal,
  })
  if (!response.ok) {
    const messages: Record<number, string> = {
      422: 'The packet did not pass validation. Check the question and document IDs.',
      429: 'Gemini quota is exhausted. Wait for quota to reset before trying again.',
      502: 'The provider returned an invalid result. Try again later or select another engine.',
      503: 'The model is unavailable. Check the local provider configuration or try again later.',
    }
    throw new Error(messages[response.status] ?? 'Analysis could not be completed. Try again later.')
  }
  const analysis = await response.json() as Analysis
  const evidence = analysis?.result?.evidence
  if (!isVerdict(analysis?.result?.decision) || analysis.schema_validated !== true || !Array.isArray(evidence)
      || evidence.length < 1 || evidence.length > 5 || new Set(evidence).size !== evidence.length
      || evidence.some(id => !packet.documents.some(document => document.id === id))) {
    throw new Error('The service returned an invalid decision or evidence.')
  }
  return analysis
}

export type RecordChange = { id: string; kind: 'Added' | 'Changed' | 'Removed' }

export function changedRecords(original: Packet, simulated: Packet): RecordChange[] {
  const before = new Map(original.documents.map(record => [record.id, record.text]))
  const after = new Map(simulated.documents.map(record => [record.id, record.text]))
  const changes: RecordChange[] = []
  for (const [id, text] of after) {
    if (!before.has(id)) changes.push({ id, kind: 'Added' })
    else if (before.get(id) !== text) changes.push({ id, kind: 'Changed' })
  }
  for (const id of before.keys()) if (!after.has(id)) changes.push({ id, kind: 'Removed' })
  return changes
}
