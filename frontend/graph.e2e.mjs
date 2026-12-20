import { chromium } from './checks/browser.mjs'
import assert from 'node:assert/strict'
import { preview } from 'vite'
const server = await preview({ preview: { host: '127.0.0.1', port: 5388 } })
const browser = await chromium.launch({ channel: 'chrome' })
try {
  const page = await browser.newPage()
  page.setDefaultTimeout(4000)
  await page.goto(server.resolvedUrls.local[0])
  const button = name => page.getByRole('button', { name })
  await button('体验演示宇宙').click()
  const planet = page.getByLabel('光的折射', {exact:true})
  await planet.hover()
  await page.mouse.wheel(0, -120)
  await planet.click()
  await button('进入光学星系').click()
  const graph = page.getByRole('dialog')
  await graph.waitFor()
  const original = await planet.boundingBox()
  await graph.getByRole('button', {name:'三棱镜'}).click()
  await button('语义网络').click()
  await graph.getByText('已选 · 三棱镜').waitFor()
  await graph.getByRole('combobox').selectOption('展示')
  await graph.getByText('三棱镜 → 展示 → 可见光谱').waitFor()
  assert.equal(await graph.getByText(/先修 →/).count(), 0)
  await page.keyboard.press('Escape')
  await graph.waitFor({state:'detached'})
  assert.deepEqual(await planet.boundingBox(), original)
  await page.getByRole('heading', {name:'三棱镜'}).waitFor()
} finally {
  await browser.close()
  await server.close()
}
