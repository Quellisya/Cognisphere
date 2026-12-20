# #54 — Language and accessible display

With Chrome installed and the frontend dependencies and playwright-core available, run from frontend:
`npm run build`, then `node display.e2e.mjs`. If playwright-core is installed separately, set PLAYWRIGHT_ROOT to the directory containing its node_modules. No external AI service is called.

Real Chrome, 360×740: the bilingual Display button opened a native modal; selecting English updated the welcome screen and document language. Escape returned focus to the opener. Reduced motion showed a text status, survived reload, and stopped decorative star parallax. The dialog had no horizontal overflow. In the five-space navigation, Right, Enter and Escape opened the expected panel and returned focus. The English assistant configuration sent a Chinese reply preference to a local intercepted request, then preserved that choice when switching the interface back to Chinese. This verifies the requested language, not compliance by any particular model.

Scope: common shell, workspace creation, backup and migration, five-space navigation, assistant service selection and reply controls. Detailed editors, verification/planner content, advanced dialogs, domain data, demo content and backend messages are not fully translated. No screen-reader or hardware-device certification is claimed.
