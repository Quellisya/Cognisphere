# E1 evidence projection / #125 protocol component handoff

Base `871ad34` (G3 accepted). Independent component development and lightweight unit tests, not actual API/CLI/browser acceptance.

## E1 read-only evidence

`e1_evidence.assess(db, context, goal)` returns condition status, real observations, three separate metric arrays, and deterministic per-condition and overall evidence fingerprints. `mock_attempt(db,context,examId)` uses exactly the same actual eligibility as assessment. The caller owns transaction, workspace scope, durable historical completion/current pending state and explicit reopening.

- `mock`: explicitly bound actual submitted `模拟卷`; exact objective-key calculation or already persisted complete structured grade, raw score/maxScore, no implicit deadline submission, `papers.attempts`, `echoes.credit`, contribution or resource writes. `78/100` cannot meet `80/100` or substitute official score. Exact integer scale comparison, no rounding. `pass` only when the evidence explicitly records a boolean result.
- `official`: active user-attested record with source and actual proof text; explicit user declaration, not independently verified by institution or network. Never copies mock/knowledge values. Raw proof text excluded from observations.
- `independent`: exact actual frozen task/criterion or stable formal knowledge's active current source and full matching task. Current independent high confidence, sufficient, no critical error, score 3/4 only; archived appeal versions ignored. No score-to-mastery formula. A later model result/revision for an unrelated criterion or arbitrary planner edits does not invalidate unchanged evidence. Whole-task agreements cannot be weakened by a later single-criterion binding. Withdrawn explicit binding cannot silently fall back. Tombstoned/archived task-only bodies are excluded; true standalone task is valid without body ID.
- `personal-artifact`: actual external artifact task + frozen creator declaration + exact independently qualified application/transfer criterion. This is evidence of the specified application or transfer, not proof of personal authorship of a whole team project. No result solely from note existence or plan completion.
- Duplicate bound exam ID or identical official proof counted once per condition; separate metric classes never add together. Old `GoalStage.done` alone is unconfigured, not a result. Condition fingerprints exclude unrelated schedule/time but include relevant frozen rule, active/withdrawn IDs/versions, true current receipt/assessment version and digest. Core retains completed history and must not auto-reopen/reward on stale evidence.

## #125 provider contract (pure admission/validation)

`evaluation_protocol.Request` = exact workspace/profile instance/scope/grant + immutable original grant version/attempt/task/criterion/expected revision/phase/provider + idempotency key + hashed immutable criterion/question/answer/prior receipt and explicitly authorized versioned character spans. Grade/review/appeal bind the actual answer mode (`独立`, `提示后`, `开卷`, `自评`); no model can turn assisted work into an independent pass. A question is a distinct phase. A criterion pointer has exact ID `taskId:criterion:criterionIndex`; grade/review/appeal bind exact question and answer pointers and appeal prior assessment pointer. Each model result has strict output schema with echoed binding, exact used-evidence subset, and either question or grade 0–4/confidence/sufficient/critical error/reason. No model-supplied claim of trusted usage or pass status. Native protocol adapter supplies actual/reserved `Usage` for its runner/mode/model; estimated output tokens labeled as such.

`preflight(request, reservation, live)` checks current authority and budget *before* provider dispatch; caller must reserve shared grant capacity atomically. `grantRevision` is original attempt authorization, not the mutable usage counter, and live grant/scope/evidence must be revalidated after actual work. Explicit direct-paid and subscription-quota flags are separate. Unknown fee with finite money cap rejects. `decide(request,raw,usage,live)` returns an accepted normalized receipt or duplicate of the **same** previous receipt; changed duplicate, canceled/paused/failed/late result, changed revision/grant/workspace, wrong runner, unauthorized version/span, duplicated evidence, invalid schema, budget and fee overruns are rejected. Core must persist exactly once under the real verification transaction; opponent/late execution usage may still be tracked by the trusted adapter, but cannot write a grade. Paused/failed/retry attempts retain history and get a new attempt ID, not an overwrite. #129 real CLI adapter and #125 live online/local integration are separate owners; this component does not call a provider or modify legacy verification/echoes.

## Frozen component tests

Command: `python -B -X utf8 -m unittest qa.e1_evidence_unit qa.evaluation_protocol_unit -q` (isolated local Python environment). 18/18 tests in 0.051s, exit 0. SQLite fixtures are synthetic component tests, not API-generated product evidence. Protocol provider-mode matrix checks only identical strict schema/admission semantics across mode descriptors; **no real online/local/CLI provider invoked or claimed here**.

- `e1_evidence.py` SHA256 `e3272ac1d43c4dc3eb383d008244181964fd9c293ca7e292274d8020b39fb923`
- `qa/e1_evidence_unit.py` SHA256 `5bfdaedf8aaf0d0efa340060af5a48ae51fa88e0ca65715f76168880a3503d1f`
- `evaluation_protocol.py` SHA256 `4b8d2f9d70ceabb5fff5de198ec716d34e3ebda29debe19f0d70be2f0a8bccfa`
- `qa/evaluation_protocol_unit.py` SHA256 `9c68311b031ebab1b2bf13cd6067fca9b7834ca97738c16d459f7b2cb2ca1c47`

Pending: real E1 domain and UI integration, explicit actual API/browser QA, #125 adapter integration and #129 CLI probe/runner with actual authority and receipt, E3/E4/E6 full real verification and durability, G4 creator review.
