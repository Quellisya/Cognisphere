import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
const { chromium } = createRequire(import.meta.url)('playwright-core')
import { preview } from 'vite'
const browser = await chromium.launch({ channel: 'chrome' })
const server = await preview({ preview: { host: '127.0.0.1', port: 5314 } })
try {
  const page = await browser.newPage({ reducedMotion: 'no-preference' })
  await page.route('**/*', route => new URL(route.request().url()).hostname === '127.0.0.1' ? route.continue() : route.abort())
  await page.goto(server.resolvedUrls.local[0])
  const layers = page.locator('.space canvas')
  await layers.first().waitFor()
  await page.waitForFunction(() => [...document.querySelectorAll('.space canvas')].every(c =>
    c.getContext('2d').getImageData(0, 0, c.width, c.height).data.some(v => v > 0)))
  const shifts = () => layers.evaluateAll(nodes => nodes.map(node =>
    new DOMMatrix(getComputedStyle(node).transform).m41))
  await page.mouse.move(30, 40)
  await page.waitForTimeout(600)
  const [far, near] = await shifts()
  assert(near > far && far > 0)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.mouse.move(900, 400)
  await page.waitForTimeout(600)
  assert.deepEqual(await shifts(), [0, 0])
} finally {
  await browser.close()
  await server.close()
}

