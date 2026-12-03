# WP-28 OCR technical acceptance preparation

Status: preparation, not completed resource or musical-quality acceptance.
Current software and exact integration evidence are recorded in `PROGRESS.md`.
This checklist does not authorize a deployment or access to real archive data.

## Separate evidence lanes

1. **Synthetic software contracts:** deterministic PDF geometry, text-layer/OCR
   disagreement, bounded words/output, part-aware continuation, immutable evidence,
   cache invalidation, cancellation, and unchanged confirmed assignments. Run the
   repository standard checks and exact candidate/Main CI gates. Mocked Tesseract
   output verifies orchestration, not recognition accuracy.
2. **Container native runtime:** use synthetic PDFs only. Record exact image digest,
   application SHA, Tesseract/language package versions and runtime fingerprint.
   Verify actual OCR on scans, text-only and mixed text layers, small headings,
   Roman/combined parts and numbered multi-work pages. A successful smoke test is
    not a representative quality study.

   The native synthetic smoke also checks an image-only two-column sheet with
   explicit `Title:` headings and a white gutter: current `page-v5` evidence must
   retain two full-cover uncertain region candidates. This is a narrow generated
   fixture oracle, not general booklet segmentation quality. Measure the additional
   raster occupancy scan and cancellation latency independently on the DS224+.
3. **Authorized private DS224+ acceptance:** retain actual PDFs, OCR text, member
   data and per-document results locally. No upload to agents, Git or CI. Record
   approved build/image and local evidence location without private content.
   Hardware access and deployment require the applicable owner authorization.
4. **Native Windows:** shared-runtime CI is not writable-path/ACL/packaging or
   native OCR-runtime acceptance. Keep that gate independent (DEC-15).

## Measurement record (one run per exact configuration)

Record date/operator, build/image, CPU/RAM, filesystem, concurrent workload,
languages, DPI, profile and native runtime fingerprint. Use 100/200/300 DPI
comparisons only within supported limits. Record source byte/page/pixel counts,
total and per-page elapsed time, peak worker/native RSS, peak owned scratch bytes,
queue latency and web responsiveness. Include cold-cache and exact warm-cache runs.
Current defaults: 200 DPI, `deu+eng`, two OpenMP threads, one heavy worker;
native process ceiling 384 MiB and 60 seconds/page, TSV output ceiling 4 MiB,
2048 words, 500 pages and 30 million render pixels. These are enforced limits,
not measured DS224+ consumption or a guaranteed latency target.

For quality, record reviewed counts and failures separately for title identity,
instrument, part, transposition/notation, printed metadata, boundaries and
continuations. Include ambiguous aliases, equal titles/different editions,
cover-only instruments, four-to-six works/page, faint music, blank backs and
repeated scans. Do not report OCR word confidence as musical correctness or
claim universal accuracy. Record false suggestions and missing suggestions.

## Recovery and safety evidence

Exercise cooperative cancellation, page timeout, native failure and restart with
compatible cached evidence. Uncertain native process ownership must block cleanup
until established. Verify RAW hashes unchanged, byte-identical CLEAN retained,
old evidence/history preserved, no duplicate scheduling after index recovery,
and no assignment or approval mutation from reanalysis. Blank/raster-duplicate
suggestions never omit/delete pages; equal raster hashes do not prove equal PDF
bytes or edition identity. White pixels plus OCR/text disagreement remain uncertain.

For the separate published-file integrity job, measure full-byte read throughput,
worker RSS and cancellation latency over the largest supported synthetic files
and a representative file count. Record queue delay alongside OCR, rather than
assuming concurrent heavy processing. Include a same-size changed-byte fixture,
missing/unsafe files, metadata changes during hashing and restart after partial
results. Verify that the job writes only local result metadata and does not repair
files, change approval/availability or write to RAW. Its 10,000-file selection cap,
100 MiB per-file ceiling and reader deadline are bounds, not NAS performance
measurements; see `archive-integrity.md`. Keep relational/history validation and
RAW reindexing results distinct from published-byte verification.

Use manual cases MA-016/018/021–024/052 in `MANUAL_ACCEPTANCE_TESTS.md`; record each
open software step separately. Final pass/fail criteria for real throughput and
acceptable recognition quality require owner review of the measured results,
not invented numerical thresholds. Pending scope must remain pending.
