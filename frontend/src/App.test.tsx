import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { App } from './App'
import { changedRecords, clonePacket, importPacket, type Analysis, type Packet } from './api'

const packet: Packet = { case_id: 'sample', question: 'Is Mira eligible?', documents: [
  { id: 'P', text: 'Policy requires 7.0 CGPA.' }, { id: 'F', text: 'Mira has 7.2 CGPA.' },
] }
const result: Analysis = { result: { decision: 'eligible', evidence: ['P', 'F'] }, requested_engine: 'baseline',
  engine_used: 'baseline', latency_ms: 83.5, schema_validated: true, deterministic_verification: false,
  fallback_reason: null, conditions: [], conflicts: [] }
const json = (value: unknown) => new Response(JSON.stringify(value), { headers: { 'Content-Type': 'application/json' } })

function serve(analysis = (_: RequestInit | undefined): Promise<Response> => Promise.resolve(json(result))) {
  const fetcher = vi.fn((url: string, init?: RequestInit) => url.endsWith('/samples')
    ? Promise.resolve(json([{ title: 'Boundary sample', packet, expected: 'eligible', accepted_evidence: [['P', 'F']] }]))
    : analysis(init))
  vi.stubGlobal('fetch', fetcher)
  return fetcher
}

describe('packet tools', () => {
  it('rejects unsupported JSON shapes, unknown fields and duplicate IDs', () => {
    expect(() => importPacket('{}')).toThrow('case_id')
    expect(() => importPacket(JSON.stringify({ ...packet, secret: 'not part of schema' }))).toThrow('case_id')
    expect(() => importPacket(JSON.stringify({ ...packet, documents: [packet.documents[0], packet.documents[0]] }))).toThrow('repeats')
    expect(importPacket(JSON.stringify(packet))).toEqual(packet)
  })

  it('clones the packet and compares record IDs and text independently', () => {
    const copy = clonePacket(packet)
    copy.documents[0].text = 'Edited rule'
    copy.documents.pop()
    copy.documents.push({ id: 'N', text: 'New record' })
    expect(packet.documents[0].text).toBe('Policy requires 7.0 CGPA.')
    expect(changedRecords(packet, copy)).toEqual([{ id: 'P', kind: 'Changed' }, { id: 'N', kind: 'Added' }, { id: 'F', kind: 'Removed' }])
  })
})

describe('workbench', () => {
  it('loads a sample, runs a single analysis, filters and inspects selected evidence', async () => {
    const user = userEvent.setup()
    const fetcher = serve()
    render(<App />)
    await screen.findByDisplayValue('Is Mira eligible?')
    await user.click(screen.getByRole('button', { name: 'Run analysis' }))
    expect(await screen.findByText('Eligible', { exact: true })).toBeInTheDocument()
    expect(screen.getByText('83.5 ms')).toBeInTheDocument()
    expect(screen.getByText('Model judgement', { exact: true })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /^F$/ }))
    expect(screen.getByText('Mira has 7.2 CGPA.', { selector: '.source-paper' })).toBeInTheDocument()
    await user.selectOptions(screen.getByLabelText('Filter documents'), 'evidence')
    await user.type(screen.getByLabelText('Search documents'), 'Mira')
    expect(screen.queryByRole('button', { name: /Policy requires/ })).not.toBeInTheDocument()
    expect(fetcher.mock.calls.filter(([url]) => url.endsWith('/analysis'))).toHaveLength(1)
  })

  it('sends an experimental engine selection and shows only returned proof details', async () => {
    const user = userEvent.setup()
    serve(async init => {
      expect(JSON.parse(String(init?.body)).engine).toBe('proof_first')
      const condition = { field: 'CGPA', outcome: 'unknown', evidence: ['P', 'F'], source: { document_id: 'P', quote: 'Policy requires 7.0 CGPA.' } }
      return json({ ...result, requested_engine: 'proof_first', engine_used: 'proof_first', deterministic_verification: true,
        result: { decision: 'insufficient_info', evidence: ['P', 'F'] }, conditions: [condition], conflicts: [condition] })
    })
    render(<App />)
    await screen.findByDisplayValue('Is Mira eligible?')
    await user.selectOptions(screen.getByLabelText('Analysis engine'), 'proof_first')
    await user.click(screen.getByRole('button', { name: 'Run analysis' }))
    expect(await screen.findByText('Insufficient information', { exact: true })).toBeInTheDocument()
    expect(screen.getByText('Unresolved conflicts')).toBeInTheDocument()
    expect(screen.getByText('Policy requires 7.0 CGPA.', { selector: 'mark' })).toBeInTheDocument()
  })

  it('keeps quota failures and cancelled requests out of the verdict panel', async () => {
    const user = userEvent.setup()
    let calls = 0
    let aborted: AbortSignal | null | undefined
    let complete!: (response: Response) => void
    serve(init => {
      calls++
      if (calls === 1) return Promise.resolve(new Response(null, { status: 429 }))
      aborted = init?.signal
      return new Promise(resolve => { complete = resolve })
    })
    render(<App />)
    await screen.findByDisplayValue('Is Mira eligible?')
    await user.click(screen.getByRole('button', { name: 'Run analysis' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('quota is exhausted')
    expect(screen.queryByText('Insufficient information', { exact: true })).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Run analysis' }))
    await user.click(await screen.findByRole('button', { name: 'Cancel run' }))
    expect(aborted?.aborted).toBe(true)
    await act(async () => { complete(json(result)) })
    await waitFor(() => expect(screen.getByText('Analysis cancelled.')).toBeInTheDocument())
    expect(screen.queryByText('Eligible', { exact: true })).not.toBeInTheDocument()
  })
})
