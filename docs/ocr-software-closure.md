# OCR and compound-ingestion software closure

## Decision boundary

The applicable implementation scope of WP-24, WP-25, WP-26, WP-27 and WP-56 is
implemented, independently reviewed and verified through exact integration CI.
Main run `47344606477` passed all required checks for
`e49338bcefa6ebe5323e7dbb87dfc75b953a924d`.
This is a software-only assessment, not a release, deployment or private-data
acceptance authorization. Binding requirements are unchanged.

The final read-only acceptance review found no concrete remaining required
software functionality in these packages. It reused implementation reviews,
tests and requirement mappings rather than repeating historical audits.

| Package | Implemented capability and evidence | Acceptance boundary |
| --- | --- | --- |
| WP-24 | Owned local Tesseract runner; whole-source and selected-page/rectangle analysis; bounded processing, immutable provenance, exact-context cache and native synthetic smoke. See `OCR.md`, `test_ocr.py`, `test_ocr_services.py`, `scripts/ocr_smoke.py`. | Native synthetic execution is not representative musical accuracy. The owned runner replaces the planned wrapper, not the local OCR technology. |
| WP-25 | Independent selected-file, exact-folder and bounded archive launch; explicit index scheduling, versioned rules, recovery/cancellation and unchanged-confirmed reanalysis. See `test_ocr_batch_services.py`, `test_index_ocr.py`, `test_ocr_comparison.py`. | Archives over 100 available versions reject before enqueue; folder/selection alternatives remain available. No silent truncation or approval. |
| WP-26 | Authenticated actual-source/evidence review, corrections, revisioned region/sequence preview and separate inspection/confirmation with stale rejection. See `test_review_ui.py`, `test_batch_review.py`, `test_page_classification.py`, `test_region_proposal_services.py`. | Previewing, confidence and applying proposals are not inspection or approval. |
| WP-27 | Incremental reindexing and historical version retention; durable read-only published-byte integrity with latest-per-file summaries; existing relational/history and recovery checks. See `archive-integrity.md`, `test_integrity_services.py`, `test_indexing.py`. | Hash checking does not repair sources or alter approval/availability. NAS throughput and physical recovery remain separate. |
| WP-56 | Canonical continuation groups, intact A3, multi-work/booklet identities, conservative full-cover partition proposals, explicit unconfirmed application, manual classifications, explicit exclusion/restoration and exact-set dismissal. See `compound-software-acceptance.md` and its REF-01–08/11–16 mapping. | General segmentation accuracy and exhaustive browser/physical scenarios are not inferred from synthetic service oracles. |
| WP-28 preparation | Separate synthetic/native/private/Windows lanes, bounded resource and recovery checklist, empty measurement record and owner-reviewed quality criteria. See `wp28-ocr-acceptance.md`, `wp28-measurement-record.md`. | Preparation is complete; measured WP-28 acceptance and default tuning are not. |

## Deterministic duplicate scope

`exact-source-observations.md` describes byte-identical complete sources and
matching physical indices within those sources. No independent PDF page-stream
fingerprint, different-index comparison or cross-edition equivalence is claimed.
Equal rendered-raster dimensions/digests remain a distinct warning. Neither
observation deletes, merges, approves or omits content automatically.

## Verification record

- Final corrected local baseline: **2212 passed, 163 platform skips, 2 failures**
  in 2244.21 seconds. Both failures are unchanged Windows directory-symlink
  fixture creation errors (`WinError 1314`) before source-reader assertions.
  This is not a full local pass; security tests were not weakened.
- Full Ruff lint/format, Django system/migration consistency and structural
  requirements checks passed. Independent implementation correction reviews are
  clear. A historical intermittent review-preparation failure did not recur;
  its underlying metadata cause is not claimed fixed.
- PR #120 exact candidate `f6e8faf6aee43adb60f85420ac01c70d14ba00c3` passed
  Foundation, Container/security/native synthetic OCR and Windows shared-runtime
  checks. Exact post-merge Main run `47344606477` passed those same required
  checks on `e49338bcefa6ebe5323e7dbb87dfc75b953a924d`.
- Local Node, Docker and native Tesseract execution were unavailable; successful
  CI evidence is kept distinct from local execution.

## Still open, separately authorized acceptance

Representative private musical OCR/segmentation quality; measured DS224+ CPU,
memory, scratch, responsiveness and recovery; NAS mounts and physical RAW
isolation; scanner/printing/duplex acceptance; native Windows writable paths,
ACL/security, OCR runtime and packaging. No real association data has been sent
to agents, Git or CI. No production deployment or release is performed here.

Provider-wide token, request and model-cost counters are not exposed by the
available tooling; no usage totals are inferred from test counts or agent runs.
