import { chromium } from './browser.mjs'
// Run npm run build, install playwright-core and run node checks/planets.mjs.
import assert from 'node:assert/strict'
import { preview } from 'vite'

const server = await preview({ preview: { host: '127.0.0.1', port: 0 } })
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
    async function pixels() {
      const images = sky.locator('li i')
      assert.equal(await images.count(), 3)
      const samples = []
      for (const image of await images.all()) {
        const png = await image.screenshot()
        samples.push(await page.evaluate(async data => {
          const bitmap = await createImageBitmap(new Blob([data], {type:'image/png'}))
          const ctx = new OffscreenCanvas(32, 32).getContext('2d')
          // Sample only the opaque interior, excluding the halo and starfield.
          const {width:w, height:h} = bitmap
          ctx.drawImage(bitmap, w/4, h/4, w/2, h/2, 0, 0, 32, 32)
          return Array.from(ctx.getImageData(0, 0, 32, 32).data)
        }, new Uint8Array(png)))
      }
      return samples
    }
    await openDemo()
    const still = await pixels()
    await openDemo()
    assert.deepEqual(await pixels(), still, '重载后静态天体外观相同')
    await page.emulateMedia({ reducedMotion: 'no-preference' })
    await openDemo(true)
    const labels = page.getByRole('img')
    const centers = () => labels.evaluateAll(items => items.map(el => el.getBoundingClientRect().toJSON()))
    const before = await centers()
    const first = await pixels()
    await page.waitForTimeout(1200)
    assert.notDeepEqual(await pixels(), first, '星图随自转变化')
    assert.deepEqual(await centers(), before, '天体标注位置固定')
  } finally {
    await browser.close()
  }
} finally {
  await server.close()
}
