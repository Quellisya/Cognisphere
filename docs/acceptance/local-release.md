# #55 Local delivery acceptance

- Windows clean checkout: installed 151 frontend packages with npm ci; created an isolated Python 3.14 venv and installed all runtime dependencies plus Playwright. Production TypeScript and Vite build succeeded.
- Local source smoke: Chrome displayed 创建工作区 with an empty temporary settings directory; loopback API, JS and CSS returned 200. External browser requests were blocked; none attempted on the initial screen. This is not a claim about optional external references or online models.
- docker compose config verified a single publication (127.0.0.1:8765 -> 8765/tcp). A local engine was available, but starting/building the fixture image was not permitted in this environment. Container boot and CI execution are **not verified**. Do not close the container acceptance gate without running it.
- Official Apache-2.0 text SHA-256: cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30. The offline notice generator inventoried 40 installed production packages on Windows. @react-three/fiber and react-compiler-runtime did not contain top-level notice files; resolve their upstream copyright notices and verify font/base-image notices before distributing any binary image.
- Reproduction and limitations: [English / 中文](../development/local-release.md). Only synthetic sessions were used; no personal workspace entered the build or test.
