import { useEffect, useRef, useState } from 'react'
import { analyzePacket, type Analysis, type Engine, type Packet } from './api'

export function useAnalysis() {
  const active = useRef<AbortController | null>(null)
  const [result, setResult] = useState<Analysis | null>(null)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => () => active.current?.abort(), [])

  function reset() {
    active.current?.abort()
    active.current = null
    setPending(false)
    setResult(null)
    setError('')
    setNotice('')
  }

  function cancel() {
    reset()
    setNotice('Analysis cancelled.')
  }

  async function run(packet: Packet, engine: Engine) {
    reset()
    const controller = new AbortController()
    active.current = controller
    setPending(true)
    try {
      const analysis = await analyzePacket(packet, engine, controller.signal)
      if (active.current === controller) setResult(analysis)
    } catch (failure) {
      if (active.current === controller && !controller.signal.aborted) {
        setError(failure instanceof TypeError ? 'Could not reach the local analysis API.'
          : failure instanceof Error ? failure.message : 'Analysis failed.')
      }
    } finally {
      if (active.current === controller) {
        active.current = null
        setPending(false)
      }
    }
  }

  return { result, pending, error, notice, run, reset, cancel }
}
