import { expect, test } from '@playwright/test'
import { join } from 'node:path'
import type { Analysis, Engine, Packet } from '../src/api'

function baseline(evidence: string[], engine: Engine = 'baseline'): Analysis {
  return { result: { decision: 'eligible', evidence }, requested_engine: engine, engine_used: 'baseline',
    latency_ms: 97.5, schema_validated: true, deterministic_verification: false,
    fallback_reason: engine === 'proof_first' ? 'unsupported_proof' : null, conditions: [], conflicts: [] }
}

test('loads samples through the Vite proxy and fits desktop and mobile', async ({ page }, testInfo) => {
  const dir = process.env.CONTEXT_WAR_SCREENSHOTS
  const screenshot = (name: string) => page.screenshot({ path: dir ? join(dir, name) : testInfo.outputPath(name), fullPage: true })
  await page.setViewportSize({ width: 1440, height: 1000 })
  await page.goto('/')
  await expect(page.getByLabel('Sample case')).toHaveValue('at-inclusive-boundary')
  await expect(page.getByText('30 records in this packet')).toBeVisible()
  await expect(page.getByText('Ready to analyze')).toBeVisible()
  await page.getByLabel('Search documents').fill('Lyra final eligibility')
  await page.getByRole('button', { name: /Lyra final eligibility policy/ }).click()
  await expect(page.locator('.source-paper')).toContainText('CGPA at least 7.0')
  await screenshot('m5-desktop.png')
  await page.getByRole('button', { name: 'Benchmarks' }).click()
  await expect(page.getByRole('heading', { name: 'Paired holdout' })).toBeVisible()
  await expect(page.getByRole('cell', { name: '99.14 / 100' })).toBeVisible()
  await screenshot('m5-benchmarks.png')
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('button', { name: 'Case workspace' }).click()
  await expect(page.getByRole('heading', { name: 'Case workspace' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await screenshot('m5-mobile.png')
})

test('imports and edits records, inspects sources, and keeps simulation changes isolated', async ({ page }, testInfo) => {
  const packets: Packet[] = []
  await page.route('**/api/dashboard/analysis', async route => {
    const body = route.request().postDataJSON() as { case: Packet; engine: Engine }
    packets.push(body.case)
    const analysis = baseline(['P', 'F'], body.engine)
    if (body.case.documents.some(document => document.text.includes('6.8'))) analysis.result.decision = 'ineligible'
    await route.fulfill({ json: analysis })
  })
  await page.goto('/')
  await expect(page.getByLabel('Sample case')).toHaveValue('at-inclusive-boundary')
  await page.getByRole('button', { name: 'Import JSON' }).click()
  await page.getByLabel('Or paste a JSON packet').fill('{"bad":true}')
  await page.getByRole('button', { name: 'Import packet' }).click()
  await expect(page.getByRole('alert')).toContainText('case_id')
  const imported = JSON.stringify({ case_id: 'custom-ui', question: 'Does Mira qualify?', documents: [
    { id: 'P', text: 'Minimum CGPA is 7.0.' }, { id: 'F', text: 'Mira has 7.2 CGPA.' },
  ] })
  await page.getByLabel('Choose a JSON file').setInputFiles({ name: 'packet.json', mimeType: 'application/json', buffer: Buffer.from(imported) })
  await expect(page.getByLabel('Or paste a JSON packet')).toHaveValue(imported)
  await page.getByRole('button', { name: 'Import packet' }).click()
  await expect(page.getByLabel('Case ID', { exact: true })).toHaveValue('custom-ui')
  await page.getByRole('button', { name: 'Add record' }).click()
  await page.getByLabel('Document ID', { exact: true }).fill('F')
  await expect(page.getByRole('alert')).toContainText('repeats a document ID')
  await page.getByRole('button', { name: 'Remove record' }).click()
  await page.getByRole('button', { name: 'Run analysis' }).click()
  await expect(page.getByText('Eligible', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'F', exact: true }).click()
  await expect(page.locator('.source-paper')).toHaveText('Mira has 7.2 CGPA.')
  await page.getByRole('button', { name: 'New simulation' }).click()
  await page.getByRole('button', { name: /Mira has 7.2 CGPA/ }).click()
  await page.getByRole('button', { name: 'Edit selected record' }).click()
  await page.getByLabel('Source text', { exact: true }).fill('Mira has 6.8 CGPA.')
  await page.getByRole('button', { name: 'Done', exact: true }).click()
  await page.getByRole('button', { name: 'Run simulation' }).click()
  const compare = page.getByRole('region', { name: 'Scenario comparison' })
  await expect(compare.getByText('Ineligible', { exact: true })).toBeVisible()
  await expect(compare.getByText('Eligible', { exact: true })).toBeVisible()
  await expect(compare.getByText('Changed', { exact: true })).toBeVisible()
  expect(packets.map(item => item.documents[1].text)).toEqual(['Mira has 7.2 CGPA.', 'Mira has 6.8 CGPA.'])
  await page.setViewportSize({ width: 1440, height: 1000 })
  await compare.locator('summary').click()
  await page.screenshot({ fullPage: true, path: process.env.CONTEXT_WAR_SCREENSHOTS
    ? join(process.env.CONTEXT_WAR_SCREENSHOTS, 'm5-simulator-test.png') : testInfo.outputPath('m5-simulator-test.png') })
  await page.getByRole('button', { name: 'Case workspace' }).click()
  await expect(page.getByRole('button', { name: /Mira has 7.2 CGPA/ })).toBeVisible()
})

test('shows experimental fallback and renders API failures without a verdict', async ({ page }) => {
  let calls = 0
  await page.route('**/api/dashboard/analysis', async route => {
    const body = route.request().postDataJSON() as { engine: Engine }
    expect(body.engine).toBe('proof_first')
    if (++calls === 1) await route.fulfill({ json: baseline(['P', 'G', 'B'], 'proof_first') })
    else await route.fulfill({ status: 503, json: { detail: { code: 'provider_unavailable' } } })
  })
  await page.goto('/')
  await expect(page.getByLabel('Sample case')).toHaveValue('at-inclusive-boundary')
  await page.getByLabel('Analysis engine').selectOption('proof_first')
  await page.getByRole('button', { name: 'Run analysis' }).click()
  await expect(page.getByText('Baseline fallback.', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Run analysis' }).click()
  await expect(page.getByRole('alert')).toContainText('model is unavailable')
  await expect(page.getByText('Insufficient information', { exact: true })).toHaveCount(0)
  await expect(page.getByText('Eligible', { exact: true })).toHaveCount(0)
})
