# E3 #105 — managed exam component evidence

## Scope

Production modules: `papers.py`, `e3_exam_service.py`, `e3_exam_policy.py` and the narrow managed mock score receipt reader in `e1_evidence.py`. Router `/api/v2/exams` uses the active workspace, authenticated same-origin read/mutation, explicit native task scope/one-call CLI grant, current provider profile and source-revision fencing. This is assessment, not teaching content or mastery. Existing legacy paper read/explicit write routes remain separate; managed exam changes cannot bypass the scoped boundary via legacy writes.

- Generation: native structured response with exact `examId`, phase and request binding; objective choices A–D and keys validated, frozen in local paper; keys unavailable before submission. Canonical authorized resource materials and actual objective mappings only. No fabricated formal result.
- Draft: durable revision, exact idempotency key for save/submit, immutable deadline behavior. GET is read-only even after time expires; explicit submission reconciles the last saved answers. Objective score uses frozen keys, not AI. Score cannot silently credit independent verification, resources or mastery.
- PDF: bounded explicit attachment (4 MiB / 20 pages), local PDF parser, no script execution. Actual extracted text can be used only after explicit authorized grade request; empty/scanned PDFs remain needs-text rather than being credited from a filename.
- Subjective assessment: typed per-item result must echo frozen sources and exact rubric points; low confidence/insufficient evidence remains pending. Real public receipts include transport/model/usage; later grant revocation, edited source or workspace/profile instance changes reject even a late structured result.
- Appeal: per-item true prior grade and current source digest; structured candidate only. Explicit human confirmation is required to supersede a grade while preserving historical versions. Objective model appeal is disallowed.
- Diagnosis: actual wrong items/real bound criteria only; emits an E1 planning action with actual target IDs, does not create a hidden goal or plan.
- E1 mock aggregate: each managed subjective grade must have accepted actual grade/appeal receipt and matching actual answer, PDF bytes and grade evidence. Mock score stays independent of formal scores or mastery.

## CLI #125 actual exam route

`POST /api/v2/exams/cli/authorize` issues a one-task `learning-eval` grant bound to an actual managed submitted exam, phase (grade/appeal), revision, selected item, objection, request key, current source fingerprint, approved galaxy/note boundaries, trusted installed provider/model and unknown external subscription usage. Requires explicit `allowPaid=true` and `allowSubscriptionQuota=true`, bounded local input/output, expiry. It cannot reuse native or cognitive-task grants. No browser-supplied executable, file path, endpoint, secret, or arbitrary tool command.

Existing `/assess` and `/appeal/preview` resolve the trusted grant. `StructuredCli` hosts only `learning.evaluation.read` / `submit`; its actual child receives exact frozen question, answer, rubric and evidence digest. The candidate is checked by the existing exam-specific points validator, not converted to a cognitive 0–4 scale. Guard rechecks source, grant, scope and time during actual subprocess read/submit/poll/finalization; one durable receipt and exact exam CAS. CLI grade/appeal is supported where securely configured. Options expose `canStart` only for a trusted isolated CLI whose version/login/stream/MCP-flags probe passes; actual MCP is not represented as proven by a capability probe. Paper generation still uses native provider; no CLI generation claim. Unknown actual subscription/fee remains unknown, not zero. No true user CLI account or paid upstream contacted by these tests.

## Executed tests (synthetic, isolated, Windows)

`python qa/e3_exam_unit.py`: **8/8 PASS** (actual isolated loopback native HTTP + actual synthetic subprocess MCP; no real model).

1. Objective resume and exact frozen scoring; expired GET performs no write; explicit submit freezes previously saved A/C answers and scores 10/0; model override denied.
2. PDF text extracted and actual native two-item grade, score 16; appeal preview leaves 8 unchanged, human confirm corrects 8→6 while preserving full history, score 14; corrupted PDF bytes invalidate E1 aggregate; no hidden goal or echo credit.
3. Unreadable PDF needs-text and malformed/overscored native responses preserve pending state; legitimate partial result remains partial, not a fabricated full mock score.
4. Revoke actual slow native call; late response rejected (409), no result/revision write.
5. Unauthorized material selection not sent to provider.
6. Same-origin GET with X-Session, bad Origin rejected, legacy null profile instance recognized; stale same-workspace manifest instance mutation rejected.
7. Actual synthetic subprocess only two MCP tools, no native provider profile/key (native default skip), 15-point questions grade 11/11; unknown subscription accounting fee=null and observed 17 output tokens; wrong selected item/objection reject before subprocess launch; retry replay returns same receipt; actual CLI appeal 11→7 only after human confirm with history and E1 22→18.
8. Actual CLI 16/15 overscore rejected, real subprocess revoked during pending call and result cannot change attempt revision.

`python qa/e1_evidence_unit.py`: **11/11 PASS** existing goal outcome/condition evidence regression.

The subprocess fixture is `qa/e3_exam_cli_child.py`; it runs an isolated synthetic child over real authenticated loopback MCP, not actual Codex/Claude subscription or user provider. Production actual CLI availability requires trusted existing isolation and configured model. This evidence is component-level only; cross-component independent E3 acceptance and the user's product acceptance remain separate.
