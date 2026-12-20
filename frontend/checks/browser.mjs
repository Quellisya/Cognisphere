import { createRequire } from 'node:module'
const require = createRequire(import.meta.url)
const root = process.env.PLAYWRIGHT_ROOT
const modulePath = root ? require.resolve('playwright-core', { paths: [root] }) : require.resolve('playwright-core')
export const { chromium } = require(modulePath)
