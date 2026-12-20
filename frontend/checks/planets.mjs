import { chromium } from './browser.mjs'
// Run npm run build, install playwright-core and run node checks/planets.mjs.
import assert from 'node:assert/strict'
import { preview } from 'vite'

const server = await preview({ preview: { host: '127.0.0.1' } })
try {
  const browser = await chromium.launch({ channel: 'msedge', args: ['--enable-unsafe-swiftshader'] })
  try {
    const page = await browser.newPage({ viewport: { width: 960, height: 620 }, reducedMotion: 'reduce' })
    const sky = page.locator('.planets')
    async function openDemo(expectCanvas = false) {
      await page.goto(server.resolvedUrls.local[0])
      await page.getByText('体验演示宇宙').click()
      await sky.waitFor()
      if (expectCanvas) await sky.locator('canvas').waitFor()
      else assert.equal(await sky.locator('canvas').count(), 0, 'reduced motion uses the static scene')
      await page.waitForTimeout(1000)
    }
    await openDemo()
    const still = await sky.screenshot()
    await openDemo()
    assert.ok(still.equals(await sky.screenshot()), '重载后固定种子的天体外观相同')
    await page.emulateMedia({ reducedMotion: 'no-preference' })
    await openDemo()
    const labels = page.getByRole('img')
    const centers = () => labels.evaluateAll(items => items.map(el => el.getBoundingClientRect().toJSON()))
    const before = await centers()
    const first = await sky.screenshot()
    await page.waitForTimeout(1200)
    assert.ok(!first.equals(await sky.screenshot()), '星图随自转变化')
    assert.deepEqual(await centers(), before, '天体标注位置固定')
  } finally {
    await browser.close()
  }
} finally {
  await server.close()
}
