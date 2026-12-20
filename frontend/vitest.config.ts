import { defineConfig } from 'vitest/config'

// Let jsdom supply localStorage even when Node exposes a disabled host store.
export default defineConfig({
  test: { execArgv: process.allowedNodeEnvironmentFlags.has('--no-experimental-webstorage')
    ? ['--no-experimental-webstorage'] : [] },
})
