import { chromium } from './checks/browser.mjs'
import assert from 'node:assert/strict'
import { preview } from 'vite'

const server = await preview({ preview: { host: '127.0.0.1', port: 5390 } })
const browser = await chromium.launch({ channel: 'chrome' })
const dir = 'dist/acceptance'
try {
  for (const [width, height] of [[1920,1080],[1366,768],[2560,1440],[3840,2160]]) {
    const viewport = { width, height }
    const page = await browser.newPage({ viewport,
      recordVideo: process.env.COGNISPHERE_QA_VIDEO === "1" && width === 1920 ? {dir, size: viewport} : undefined })
    page.setDefaultTimeout(10000)
    const button = name => page.getByRole('button', { name, exact: true })
    async function capture(state) {
      await page.mouse.move(4,4)
      await page.waitForTimeout(900)
      await page.screenshot({ path: dir + '/' + width + '-' + state + '.jpg', quality: 90 })
      if (state !== 'module') {
        for (const label of ['光的折射','三棱镜','可见光谱']) {
          await button(label).click({trial:true})
        }
      }
    }
    await page.goto(server.resolvedUrls.local[0])
    await button('体验演示宇宙').click()
    await capture('map')
    await button('光的折射').dblclick()
    await button('返回全景').waitFor()
    await capture('module')
    await button('返回全景').click()
    await page.waitForTimeout(700)
    await button('宇宙管理系统').click()
    await capture('panels')
    await button('纯净模式').click()
    await button('退出纯净模式').click()
    await button('关闭助手').click()
    await button('低性能模式').click()
    assert.equal(await page.locator('canvas').count(), 0)
    await button('三棱镜').click()
    await page.getByRole('heading',{name:'三棱镜'}).waitFor()
    await capture('low')
    await page.close()
    console.log(width, 'passed')
  }
} finally {
  await browser.close()
  await server.close()
}
