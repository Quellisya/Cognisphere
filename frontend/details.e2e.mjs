import { chromium } from './checks/browser.mjs'
import assert from 'node:assert/strict'
import { preview } from 'vite'
const server = await preview({ preview: { host: '127.0.0.1', port: 5377 } })
const browser = await chromium.launch({ channel: 'chrome' })
try {
  const page = await browser.newPage()
  page.setDefaultTimeout(4000)
  await page.goto(server.resolvedUrls.local[0])
  const button = name => page.getByRole('button', { name })
  await button('体验演示宇宙').click()
  await button('光的折射').hover()
  assert.equal(await page.getByRole('img', {name:'光的折射关联三棱镜'}).count(), 1)
  await button('光的折射').click()
  await button('三棱镜').click()
  await page.getByRole('heading', { name: '三棱镜' }).waitFor()
  await button('关闭详情').focus()
  await page.keyboard.press('Escape')
  assert.equal(await page.locator(':focus').getAttribute('aria-label'), '三棱镜')
} finally {
  await browser.close()
  await server.close()
}
