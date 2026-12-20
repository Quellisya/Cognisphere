import { chromium } from './checks/browser.mjs'
import assert from 'node:assert/strict'
import { preview } from 'vite'
const server = await preview({ preview: { host: '127.0.0.1', port: 5399 } })
const browser = await chromium.launch({ channel: 'chrome' })
try {
  const page = await browser.newPage()
  page.setDefaultTimeout(4000)
  await page.goto(server.resolvedUrls.local[0])
  const button = name => page.getByRole('button', { name })
  await button('体验演示宇宙').click()
  await button('宇宙管理系统').click()
  await button('查看三棱镜的联系').click()
  await button('确认选择').click()
  const details = page.getByRole('complementary')
  const chat = page.getByRole('region', { name: '模拟对话' })
  const left = await details.boundingBox()
  const right = await chat.boundingBox()
  assert(left.x + left.width < right.x)
  assert.match(await chat.innerText(), /光的折射、可见光谱/)
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('tab', {name:'详情'}).click()
  assert(await details.isVisible() && !await chat.isVisible())
  await page.getByRole('tab', {name:'助手'}).click()
  assert(!await details.isVisible() && await chat.isVisible())
} finally {
  await browser.close()
  await server.close()
}
