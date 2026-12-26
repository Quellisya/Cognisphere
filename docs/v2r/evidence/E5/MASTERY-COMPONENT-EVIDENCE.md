# E5 #107 — exact mastery aggregation and exploration component

Formal E4 base `128ffb324695aa9be2aaf819c704c4b5fbb50473`. Component code `e5_mastery.py`, deterministic tests `qa/e5_mastery_unit.py`. The E5 domain owns actual validated E3/E4 receipts, confirmed immutable rule versions and stage membership; this pure module does not call models, write grades, modify a knowledge map or issue resources.

## R9–R11 contract

- R9: no default internal weighting is invented. A concrete approved rule has stable criterion IDs, positive relative weights, rationale, version and digest. Its applicable terms all need authoritative current measured independent observations; otherwise no formal percentage. Real measured 0 is not pending and is not sufficient for construction. Conflicting current receipts, repeated cross-criterion receipt/fingerprint, missing or withdrawn evidence fail closed. Exact identical replay does not inflate. Historical score and construction pass are separate domain responsibilities.
- R10: aggregate actual formal members by canonical knowledge ID, allowing identical projected repeats to collapse but not conflicting copies. Only nodes with complete current formal values contribute. Weight version and explicit rationales are recorded; missing verified-member weights produce null weighted score instead of silently substituting equal weights. Verified coverage, pending count, total and ordinary diagnostic remain separate. Duplicate receipt/fingerprint across different canonical knowledge IDs is flagged, not counted twice. A planet/galaxy scope aggregates its members, not an average of already rounded planet scores.
- All calculations use exact `Fraction`; the numeric value is a display projection with a separate numerator/denominator. Weight and rubric digests are tied to normalized exact weights, stable identifiers, versions and explanations.
- R11: exploration is the intersection of current *confirmed stage* planned member IDs and actual formal collected identities. A candidate, unconfirmed preview or different stage does not enter this set. An explicitly confirmed append changes only the designated stage membership. No confirmed planned members = unplanned/null, not 0%.

## Executed evidence

`python qa/e5_mastery_unit.py`: **6/6 PASS**.

1. No confirmed/complete rubric → pending/null; partial evidence remains visible; a genuine score of 0/4 is numeric0 and not a pass.
2. Explicit fixture node rule 3:2 applied to actual fixture observations 3/4 and 4/4 calculates 85 exactly. Five 100 nodes at importance1 plus five 85 nodes at importance2 give weighted 90 and unweighted diagnostic 92.5 (185/2). Adding 90 unverified members keeps mastery90 and sets coverage10/100; duplicate projected members do not inflate.
3. Fractional criterion weights yield exact 275/3; actual aggregate 850/9 demonstrates no intermediate rounding. Same score under a distinct confirmed rule version has a different rule digest.
4. Unapproved, absent or conflicting positive-weight records leave weighted value null; invalid zero/bool/negative/out-of-bound weights and duplicate criteria reject. Verified count does not disappear because importance is unconfigured.
5. Same receipt replay collapses; different conflicting current observations, explicitly revoked receipt, malformed fingerprint, duplicated evidence across criteria and across canonical nodes cannot increase scores.
6. Empty scope no percentage. Actual 60/100 confirmed scope unchanged by generated candidates and a distinct new stage. Only the confirmed current append of 50 planned members changes the metric to 60/150=40%; duplicated members and collected identities outside the planned scope do not inflate.

Independent authority fixture `python -m unittest -v qa.e5_mastery_authority_unit` re-ran against the same module after the final input guards: **6/6 PASS**, including actual synthetic E3 receipt authority rather than browser-supplied score. This is supplementary; full API/browser/gate acceptance remains with the integration and independent QA owners.

No real user evidence, paid model, network request, or production workspace used by these deterministic calculations.
