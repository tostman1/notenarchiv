# Private WP-28 measurement record template

Status: empty template; no acceptance run has been performed by creating this file.
Complete a private copy on the authorized acceptance system. Do not commit actual
music, OCR text, personal data, filenames or document-level private results.
See `wp28-ocr-acceptance.md` for authorization and separate evidence lanes.

## Configuration and authorization

- Operator/date and owner authorization reference:
- Application commit / exact image digest:
- Host model, CPU/RAM, filesystem and concurrent workload:
- Runtime fingerprint / Tesseract and language package versions:
- OCR profile, languages, DPI, thread/worker limits:
- Private fixture/result location (retain privately, not in Git):
- Evidence lane: synthetic native / authorized private NAS / native Windows:

## Aggregate resource results

| Run | Pages / bytes / render pixels | Cold or exact warm cache | Total / per-page time | Peak worker / native RSS | Peak scratch | Queue / web latency |
| --- | --- | --- | --- | --- | --- | --- |
| Not executed | — | — | — | — | — | — |

Record measurement method, sampling interval and measurement overhead. A sampled
peak is not a proven hard maximum. Keep unsupported or unmeasured values explicit;
configured ceilings are not observed consumption.

## Reviewed quality counts

| Document class | Reviewed count | Correct suggestions | Wrong suggestions | Missing suggestions | Manual corrections |
| --- | --- | --- | --- | --- | --- |
| Titles / aliases / equal-title identities | — | — | — | — | — |
| Instruments / Roman and combined parts / notation | — | — | — | — | — |
| Cover context / metadata / unknown printed titles | — | — | — | — | — |
| Multi-work boundaries / small titles / continuations | — | — | — | — | — |
| Faint music / blanks / repeated scans | — | — | — | — | — |

Define each count and denominator. Separate abstention from wrong suggestions.
OCR confidence is not musical correctness. Retain individual examples privately.

## Recovery and integrity

| Case | Observed result | Evidence location (private) | Pass / fail / not executed |
| --- | --- | --- | --- |
| Cancel / page timeout / native failure | — | — | Not executed |
| Restart and exact-cache reuse / ownership uncertainty | — | — | Not executed |
| RAW hashes and unchanged CLEAN/history | — | — | Not executed |
| Confirmed reanalysis without assignment/approval mutation | — | — | Not executed |
| Published-byte hash mismatch / missing / unsafe file | — | — | Not executed |
| Interrupted integrity job / latest-per-file summary | — | — | Not executed |

## Acceptance disposition

- Owner-approved throughput/quality criteria and decision reference:
- Actual result against each criterion:
- Known failures and corrective work:
- Separate unresolved NAS, real-quality, Windows writable and physical gates:
- Operator review / owner disposition:

Do not infer acceptance from a successful synthetic smoke or one document class.
Leave criteria awaiting owner review open; this template supplies no new numerical
threshold, deployment authorization or claim of completed WP-28.
