# E4 #106: local artifact and conclusion provenance component

Base: formal E3 `e2b93fb2f2ebec060a78033ab6da3e45a5a30fe0`. Scope: `e4_provenance.py`, `qa/e4_provenance_unit.py`. Project routes, E3 scoring, user acceptance and independent integration tests are separate.

## Actual boundaries

- Explicit local bytes or typed text; maximum 4 MiB and bounded decoded text/ranges. Stable artifact identity and append-only immutable versions. Exact raw SHA256 and actual acquired range digests. Repeated identical append returns the already-stored version, not an additional contribution. Stale predecessor, other project, invalid range and modified raw bytes reject. Metadata response contains ranges, not the full original body.
- Real UTF-8/code acquisition, PDF page extraction through pypdf, bounded passive DOCX paragraph extraction. No code execution, external relationship resolution, archive extraction, macros or scripts. Scanned/encrypted/malformed/over-limit material stays unreadable. PNG bounded byte and image-data validation / JPEG container checks are not a semantic image reader; valid image bytes remain `needs-vision` because there is no approved vision-assessment capability. No inferred image scores.
- External URLs/repository references are inert; no unsolicited network fetch or clone. An explicitly user-provided repository file snapshot is readable if bounded and selected, but its declared remote revision is not authenticated. Unsafe paths and URL credentials/query/fragment rejected. Certificate/background/material roles cannot declare independent roots. An actual submitted managed E3 quiz can be attached with its exact revision and locally acquired item data as background, not a second score. Stale quiz revision invalidates the live read.
- A claim is an owner declaration scoped to one concrete conclusion key, normalized conditions and exact normalized statement. Direct declarations require actual readable evidence and explicit spans; derivative declarations reference same-conclusion origin claims; context/unknown records cannot count. Repeated same bytes, source locator, artifact or normalized excerpt merge into one stable canonical root. Independent sources for different conditions stay separate. Source withdrawal invalidates dependent copies/derivatives; genuinely independent roots remain. Last root withdrawal leaves pending. Restoration of the same root does not mint a new identity or award. Conflicting independent evidence is reported explicitly.
- `source_binding` provides only actual explicitly selected current exact fragments. `explicitRootIds` are explicitly selected valid structural originals; a derivative may expose its lineage IDs but cannot automatically expose its original's raw content. Structural root validity is never itself mastery, formal relation approval, score, or resource credit. E3 actual independent assessment and project policy must decide those separately.

## Executed local synthetic tests

`python qa/e4_provenance_unit.py`: **6/6 PASS**.

1. Real code, actual generated two-page PDF (one text-bearing), actual bounded DOCX paragraphs, text spans and SHA256; blank PDF and traversal-shaped archive stay unreadable; out-of-bound span rejects.
2. Immutable revision identity and replay, preserved old exact text, stale append/cross-project read rejected; tampered stored raw bytes invalidate source.
3. Explicit reference and uploaded repository snapshot, actual tiny PNG plus corrupt PNG, certificate/context and unknown-origin constraints, unsafe repository path and credential URL; socket connection and subprocess launch patched to fail, all acquisition still succeeds without a network or process call.
4. Actual original + renamed identical source + derivative + independent original: dedup two roots, separate condition, withdrawal A invalidates its copy/derivative while retaining B; last root pending; same-root restoration does not create new claim/history.
5. Selecting only derivative yields only its exact text and no explicit root. Selecting actual root explicitly adds only its exact text. Independent contradiction reported, unrelated condition rejected. Artifact/claim work creates no scoring or contribution table.
6. Same conclusion/key/conditions with unrelated statement rejects. Actual managed submitted quiz's 5-point item is retained as background only; unsubmitted quiz and direct proof claim rejected, stale quiz revision invalidates source read.

No actual user evidence, paid model, remote repository, CLI account, network fetch, or user workspace used. These tests confirm local component behavior only, not the complete E4 milestone.
