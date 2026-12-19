import { expect, test } from '@playwright/test'
import { join } from 'node:path'
import type { Analysis, Packet } from '../src/api'

for (const [size, width, height] of [['desktop', 1440, 1000], ['mobile', 390, 844]] as const) {
  test(`renders all workstation views in both themes on ${size}`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height })
    await page.emulateMedia({ colorScheme: 'light', reducedMotion: 'reduce' })
    await page.route('**/api/dashboard/analysis', async route => {
      const { case: packet } = route.request().postDataJSON() as { case: Packet }
      const lowerGrade = packet.documents.some(record => record.id === 'G' && record.text.includes('6.8'))
      const fixture: Analysis = {
        result: { decision: lowerGrade ? 'ineligible' : 'eligible', evidence: lowerGrade ? ['P', 'G'] : ['P', 'G', 'B'] },
        requested_engine: 'baseline', engine_used: 'baseline', latency_ms: 84.2, schema_validated: true,
        deterministic_verification: false, fallback_reason: null, conditions: [], conflicts: [],
      }
      await route.fulfill({ json: fixture })
    })

    async function capture(view: string, theme: string) {
      await expect(page.locator('html')).toHaveAttribute('data-theme', theme)
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      const name = `m5-1-${view}-${size}-${theme}.png`
      const directory = process.env.CONTEXT_WAR_REFINEMENT_SCREENSHOTS
      if (directory) await page.screenshot({ path: join(directory, name), fullPage: true })
      else await page.screenshot({ path: testInfo.outputPath(name), fullPage: true })
    }

    await page.goto('/')
    await expect(page.getByLabel('Sample case')).toHaveValue('at-inclusive-boundary')
    await page.getByRole('button', { name: 'Run analysis' }).click()
    await expect(page.getByText('Eligible', { exact: true })).toBeVisible()
    await page.getByRole('button', { name: /^P$/ }).click()
    await expect(page.locator('.source-paper')).toContainText('Lyra final eligibility policy')
    const sourceRow = page.getByRole('button', { name: /Lyra final eligibility policy/ })
    await expect(sourceRow).toHaveAttribute('aria-current', 'true')
    await expect.poll(() => sourceRow.evaluate(row => {
      const list = row.parentElement!.getBoundingClientRect()
      const item = row.getBoundingClientRect()
      return item.top >= list.top && item.bottom <= list.bottom
    })).toBe(true)
    await capture('case', 'light')
    await page.getByRole('button', { name: 'Switch to dark theme' }).click()
    await capture('case', 'dark')

    await page.getByRole('button', { name: 'New simulation' }).click()
    await page.getByRole('button', { name: /Isha has a CGPA of 7.0/ }).click()
    await page.getByRole('button', { name: 'Edit selected record' }).click()
    await page.getByLabel('Source text').fill('Official registrar record: Isha has a CGPA of 6.8.')
    await page.getByRole('button', { name: 'Done', exact: true }).click()
    await page.getByRole('button', { name: 'Run simulation' }).click()
    const comparison = page.getByRole('region', { name: 'Scenario comparison' })
    await expect(comparison.getByText('Ineligible', { exact: true })).toBeVisible()
    await expect(comparison.getByText('Eligible', { exact: true })).toBeVisible()
    await comparison.locator('summary').click()
    await capture('simulator', 'dark')
    await page.getByRole('button', { name: 'Switch to light theme' }).click()
    await capture('simulator', 'light')

    await page.getByRole('button', { name: 'Benchmarks' }).click()
    await expect(page.getByRole('cell', { name: '99.14 / 100' })).toBeVisible()
    await capture('benchmarks', 'light')
    await page.getByRole('button', { name: 'Switch to dark theme' }).click()
    await capture('benchmarks', 'dark')
    await page.reload()
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  })
}
