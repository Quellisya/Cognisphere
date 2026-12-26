# E5 independent mastery authority focused QA

Base: E4 formal commit `128ffb324695aa9be2aaf819c704c4b5fbb50473`. Candidate production bytes:

- `e5_progress.py`: SHA256 `255633ecda8cea9fa5cd7d0c02859be3b228a349e48405c7e801f8e2ada30611`
- `e5_mastery.py`: SHA256 `17faf052ae6f18bc9763b7ff18b5854e4bee104b55951d092f7bbec9154c016b`
- Windows local Python virtual environment; no actual user model, private data, external paid request or GPU workload. Independent SQL fixture and synthetic subprocess MCP.

Command: `python -B -W ignore -m unittest qa.e5_mastery_authority_unit`

## Initial failure preserved (test harness, not accepted result)

Initial QA SHA256 `ee3e04588077f04ac060e5ff43ae21b5c7f34112e524b1582383430cc50f19b1`. Same production bytes as above. Output:

```
F......
FAIL: test_cli_candidate_plan_is_collected_only_after_actual_c4_confirmation
AssertionError: 0 != 1
Ran 7 tests in 3.060s
FAILED (failures=1)
```

The test had manually constructed an incomplete planned member lacking the real planner's `identityKey`, `nodeVersion` and `nodeDigest`. The production matcher correctly required committed blueprint lineage and exact planned identity. The test was corrected to exercise the actual `Service.stages_preview`, `Service.stages_confirm` and `Service.read` flow instead of constructing an inferred member. No production code was modified for this correction.

## Final run (actual)

QA SHA256: `dc6c9a0ce28e673c51c91877a4f3d5b8294488b5f1d7165750d086cf326664ab`.

```
.......
Ran 7 tests in 3.033s
OK
```

- Fixed canonical arithmetic: five 100-point and five 85-point nodes with respective weights 1 and 2 gives exact weighted 90, versus ordinary 92.5. Adding 90 unverified nodes and repeating canonical projections preserves 90; coverage is 10/100. These are deterministic synthetic arithmetic vectors, not claims of real user grade receipts.
- Measured zero vs unverified/no approved rule, conflicting receipts/weights, cross-node duplicate proof, withdrawal and ordinary risk separation, exact confirmed-set exploration 60/100 to 60/150, unplanned versus zero.
- Actual existing E3 synthetic CLI/MCP two-turn task: receipt accepted through actual E3 CAS; E5 resolver accepts genuine score and rejects altered score/answer/receipt digest/ID/criterion, hinted mode, and legacy row without receipt.
- Actual CLI synthetic MCP publishes shared graph; E5 real planner preview does not create a stage; explicit planner confirmation collects 0/1; C4 proposal preview and activation remain 0/1; actual user C4 confirmation collects exactly 1/1, maps the actual canonical knowledge identity and leaves plot status `pending` (collection is not mastery).

No claim is made that these tests cover the complete E5 browser/actual server API, all E3/E4 proof variants, or real account CLI deployment. Those independent product-level acceptance scenarios are owned by the integration and browser QA tracks. No added resource/reward logic or provider credentials were used.
