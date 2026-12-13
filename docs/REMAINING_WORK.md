# Remaining work and acceptance

This is the current delivery register. [Requirements](../REQUIREMENTS.md) and
[package definitions](../IMPLEMENTATION_PLAN.md) govern scope and dependencies.
The [progress record](PROGRESS.md) keeps historical evidence, the
[traceability matrix](../tests/TRACEABILITY.md) records software scenarios, and
the [manual checklist](MANUAL_ACCEPTANCE_TESTS.md) defines acceptance procedures.

The 2026-12-09 owner decision ends parallel development. Codex owns consolidation.
The old track windows and handoff records remain historical. The initial verified
Main for the consolidation is `ca7ba814144277512d8e843855105106839cc728`, with
Foundation, Container and Windows successful in
[Main CI 48343492784](https://github.com/tostman1/notenarchiv/actions/runs/48343492784).
The consolidated software and CI foundation are now verified on Main
`4fe804583e6d3cd0c0abe4807ca2e5f525074304` in
[exact Main CI 48494151124](https://github.com/tostman1/notenarchiv/actions/runs/48494151124).

Release and forScore software was integrated through
[PR #144](https://github.com/tostman1/notenarchiv/pull/144) at exact head
`f05d531a9a62445b9da879793e38129bc6dcf2f3` with
[CI 48558562274](https://github.com/tostman1/notenarchiv/actions/runs/48558562274).
Main `63e33907b21f48e101d9d27d2904d5c4a0825529` has the same source tree
and passed [exact Main CI 48753578975](https://github.com/tostman1/notenarchiv/actions/runs/48753578975).

### Windows application candidate

[PR #146](https://github.com/tostman1/notenarchiv/pull/146) remains open at
`4934424f67b43e20deb5fbe7e4b677895805de05`.
[Hosted diagnostic 49120606452](https://github.com/tostman1/notenarchiv/actions/runs/49120606452)
reproduced one staging and one recovery failure on `windows-latest`. Both
synthetic roots inherited the elevated token's default owner
(`BUILTIN\Administrators`), which differed from its process user. Both had
fixed NTFS, case sensitivity disabled, a single link, and no root reparse
point. The staging adapter correctly rejected the managed root. The recovery
child exited before its publication milestone, and its root independently
failed the same owner predicate. Its exact exception was unavailable.
Both matching tests passed locally under a non-elevated token with the
process user as default owner.

Resume PR #146 in an approved isolated hosted test context with a normal
operator identity and user-owned synthetic roots. Reverify native behavior
and the exact PR head before the application installer workflow. Independent
RAW enforcement and native managed-write acceptance remain RW-11.

## Verified inherited software

- WP-01–05c, WP-06/07/08/09/10, WP-11–23b, WP-29–39 and WP-47a have implemented,
  verified software slices. The early preview and later worker/container evidence
  are recorded in [progress](PROGRESS.md) and [release evidence](RELEASES.md).
  The corresponding private installation, power-loss and physical acceptance
  gates remain in the register below.
- WP-24/25/26/27 and the applicable WP-56 software scope passed exact Main CI
  `47344606477`. The [software closure](ocr-software-closure.md) lists implemented
  evidence and known quality limits. WP-28 measurement remains open.
- WP-40a–d/41, WP-42/57, WP-54/55 and the mixed-role WP-62 software scope have
  integrated evidence for scan processing, source/content identities, templates,
  exports and pinned reprints. See [scan acceptance](wp40d-acceptance.md),
  [content acceptance](wp54-55-acceptance.md) and [mixed roles](wp62-acceptance.md).
- WP-58/59 production software entered through PR #137. WP-60a and WP-60c have
  accepted software slices. WP-60b templates, comparison and scoped groups
  passed exact Main CI `48343492784`. See [physical archive](PHYSICAL_ARCHIVE.md),
  [watched inbox](WATCHED_INBOX.md) and [productivity](PROJECT_PRODUCTIVITY.md).

## Current register

| ID · related scope | Priority and status | Evidence, dependency and remaining acceptance | Owner authorization |
| --- | --- | --- | --- |
| RW-01 · WP-40a–d/41/56 · SC-01/02/05/06, AR-19–23 | Editor software verified, private acceptance open | PR #141 passed exact-head run `48410200500` and merged into Main at `03b094c4`. Local candidate `0aac3773` passed 2,789 Ubuntu Python tests with 33 platform skips and 38 Linux browser cases, including real worker geometry, named and pinned output, immutable source/CLEAN bytes and project PDF download. Exact post-merge Main run `48469759178` passed Foundation, Container and Windows. | Routine integration authorized. Private scan review requires separate approval. |
| RW-02 · WP-43 · SC-04 | Optional software integrated and verified, private acceptance open | The five implementation commits at `7bfe90c6` are authoritative. `3b6a218` supplies WP-60b acceptance documentation only. Verified browser conflicts, both populated schema upgrades and a valid pre-merge receipt replay after restart. Exact PR #142 run `48476196485` and exact Main run `48483311706` passed. Local 10,000-entry capture improved from 90,101 SQL calls in 21.63 s to 101 in 4.52 s. Representative NAS capture and rendering remain open. | Private import requires separate approval. |
| RW-03 · WP-47b · OP-05/08 | Required, partially implemented | [Bundle commands](BACKUP.md) capture whole SQLite, validated referenced archive bytes and optional exact exports. A local Linux restore verified actual historical PDFs, processed bindings, score preferences, named regions, watched inbox, stock, templates, revision checkpoints and numbered-import receipts. Review protected destinations, retention and restore with independent RAW, secret, configuration and image evidence. | Synthetic verification authorized. Owners approve real backup destination, retention and NAS rehearsal. |
| RW-04 · WP-48/49 · OP-05/06/08 | Required, partially implemented | [German installation](INSTALL.de.md) and [update/rollback](UPDATE.md) cover published and worker-enabled paths. Verify coherent current operator runbooks, exact-image update and isolated rollback using the pre-update complete state. | Synthetic verification authorized. Production changes require approval. |
| RW-05 · WP-51 · OP-06 | Required, partially implemented | [Inventory](LICENSES.md) records the exact direct and transitive Python wheel licenses, local asset notices and image SBOM mechanism. Reconcile all bundled/transitive packages and assets with exact release artifacts and approve project licensing and notices. | Owner approves project licensing and final release. |
| RW-06 · WP-22/28/40f · OP-02/05, SC-01/02/05/06 | Required acceptance outstanding | Synthetic production workflows and separate private criteria exist. Demonstrate RAW denial, recovery, representative OCR/scan quality and physical results on the approved DS224+ test setup. Record actual resource measurements and decisions. | Separate NAS, private material and physical acceptance approval. |
| RW-07 · WP-44a/b/45/46 · PT-01–10, EX-08/13/14 | Direct printer integration deferred by DEC-22 | Reading and print layouts, manifests and replay remain available. WP-44a capability evidence and successful physical printing need approved hardware. | Separate device operation and implementation approval. |
| RW-08 · DEC-18/23 · UI-01–05, UX-101–112 | Local review candidate; owner feedback outstanding | The shared shell, archive inspector, document review, scoped project corrections and output history run in Django. The [synthetic preview](ux-review-preview.md) covers the selected workflows. Record Product Owner feedback and the outstanding assistive-technology and browser zoom evidence. | Functional fixes and transfer authorized. Owner preview before WP-63. |
| RW-09 · WP-63 · UI-01–05 | Required for v1.0, subsequent milestone | Use the Product Owner preview feedback and evidence for all three experiences after functional transfer. Evaluate Impeccable and unslop during WP-63. | Separate final polish and owner approval. |
| RW-10 · WP-50/52/53 · GR-01, GR-13/14, OP-02–08 | Required final system validation pending | Reuse exact-CI software and container tests, perform RAW/ACL, authorization, security and resource audit, then run end-to-end software and private acceptance on the polished release candidate. | Owner approves private acceptance, release and deployment. |
| RW-11 · WP-06p · DEC-14/15/22, GR-01–06, OP-05 | Shared runtime verified, native writable prerequisites active | Existing [Windows evidence](windows-verification.md) covers native read-only and shared-runtime contracts. Outstanding independent RAW enforcement and managed publication/recovery evidence remain gates. | Software authorized. Privileged synthetic identity and ACL provisioning require separate approval. |
| RW-12 · WP-61d · EX-15 | Software integrated and verified, device acceptance open | PR #144 merged with exact Main CI success. Participant and conductor ZIPs, immutable manifests, native-size standalone PDFs, placeholders, [Open Setlist format](wp61d-forscore-feasibility.md), historical comparison and byte-exact synthetic backup restoration are software evidence. Verify device import/reimport and annotation retention per MA-065. | Software authorized under DEC-22. Owner performs offline iPad acceptance. |
| RW-13 · WP-61a–c/e–h · AR-27–30, CAT-09, SC-07, UI-06 | Deferred by approved decision | Preserve [individual package scopes](../IMPLEMENTATION_PLAN.md#wp-61aceh--deferred-independently-prioritized-backlog). Each remains subject to its own licensing, identity, platform or privacy acceptance. | Separate prioritization and implementation approval. |
| RW-14 · DEC-17 · OP-06 | CI optimization integrated and verified | [Measured evidence](ci-performance.md) records independent review, coverage reconciliation and negative controls. Exact PR #143 run `48490476134` and exact Main run `48494151124` each verified 3,033 Python case IDs and 39 browser cases. Main's job window went from 49:33 to 18:51 and total runner time from 59:28 to 66:22. | Bounded evaluation complete. Further fixture changes have their own acceptance. |
| RW-15 · WP-60b · PR-08/09 | Optional tracking deferred | Group preparation, estimates, scoped actions and revision comparison are verified. Manual print-progress tracking is optional. Submission and physical output status require independent evidence. | Reprioritization only if the owner elects to add it. |
| RW-16 · WP-06q/r · OP-10 | Unsigned technical setup built and locally verified | [Windows evidence](windows-offline-installer.md) records the exact source, setup digest, fresh install, private Python/Waitress test, uninstall and reinstall with a retained synthetic marker. The dedicated workflow awaits hosted verification. Complete the desktop launcher, OCR, update/rollback, release notices and clean-machine offline acceptance. | Synthetic verification authorized. Formal release and privileged setup remain gated. |

## Production disposition of prototype feedback

The [archived prototype](https://github.com/tostman1/notenarchiv/tree/57d1f3bd5f5371ad135e038fa816efb2a7657a03/prototypes/ui-ux-redesign)
retains its complete TODO, handoff, feedback ledger, production notes, design and
screenshots. Each prototype finding has a linked production disposition below.

- UX-101: production scan comparison, editable per-page preparation, and durable derivative processing have synthetic worker and browser coverage. Representative source quality and geometry remain manual acceptance under RW-01/06.
- UX-102: production OCR evidence stays distinct from named musical regions. The browser exercises source paging and processed-sequence inspection. Accuracy on private corpora remains manual acceptance under RW-01/06.
- UX-103: production shows source-page byte evidence and explicit classifications. Named regions and confirmed results use version-bound approval. The editor correction separates queue pages from original PDF pages and retains unfinished drafts on the source page. Physical and private operator review remains under RW-01/06.
- UX-104: partially resolved. Batch submissions return to their filtered queue page. The archive inspector reports unavailable stored selections. Document assessment and region tools now retain independent source-page and queue context. Verify recovered-file entry points and naming with the synthetic preview under RW-08.
- UX-105: persistent presentation preference verified in the production shell. Javascript switching retains current URL, query, focus and unsaved content. Ordinary navigation loads the saved preference. Workflow state remains authoritative and prototype checklist state remains deferred.
- UX-106: direct feedback delivery requires separate recipient, consent, privacy and retention decisions under RW-08.
- UX-107: partially resolved. WP-60b scoped correction is software-verified. Browser tests cover a 100-position matrix, keyboard focus after filters, and a return from one matrix cell to the original recipients, positions and forScore variant for fresh inspection. Representative NAS workloads remain RW-10.
- UX-108: partially resolved. The canonical catalog, exact part and notation controls, saved defaults, configurable archive columns and existing facets are in production. Verify association-specific role and alternate-voice conventions under RW-08/10.
- UX-109: partially resolved. Pinned replacement and historical variants have software evidence. Conductor preflight and outputs show their actual scope and status. Group history retains recipients when changing variants. Conductor retry restores the exact record and output type, and the reading filter includes legacy records without an explicit variant. Physical duplex reprints and annotation retention remain manual acceptance.
- UX-110: Chrome workflow checks cover keyboard operation, local PDF rendering, desktop sizes and a narrow zoom-equivalent viewport. Shared text contrast was measured. Full zoom and assistive-technology acceptance across supported browsers remains RW-08/09.
- UX-111: mixed-role software acceptance exists. Print, NAS and private source validation remain RW-06/07/10.
- UX-112: DEC-23 authorizes production transfer and all three presentation modes. Product Owner preview and feedback precede WP-63 under RW-08/09.

### Prototype feedback and production evidence

The [archived feedback ledger](https://github.com/tostman1/notenarchiv/blob/57d1f3bd5f5371ad135e038fa816efb2a7657a03/prototypes/ui-ux-redesign/FEEDBACK.md)
retains FB-01 through FB-29. The production dispositions follow the selected
scope and preserve the original feedback.

| Feedback | Disposition in production |
| --- | --- |
| FB-01 | Verified on the representative desktop widths with the shared German rail. |
| FB-02, FB-08 | Partially resolved. Server filters, sort, the selection inspector and saved optional columns work in the production browser. Resizable panes, column reordering and two-axis virtualization are future improvements. |
| FB-03 | Existing shared-list and numbered-import workflows preserve canonical numbering and keyboard controls. Drag-and-drop remains a future interaction improvement. |
| FB-04, FB-12, FB-20, FB-25, FB-27 | Production scan editor supports manual frame confirmation, local settings, page navigation and before/after comparison. Named results and derivative publication have synthetic workflow evidence. Real originals, clipped-edge reproduction and fidelity measurements remain RW-01/06. |
| FB-05, FB-14, FB-24, FB-26 | Production separates geometric regions, musical ordering, score movement metadata, and OCR evidence. Drafts remain on their source page. Richer grouping and assistive-technology review remain RW-08/09. |
| FB-06, FB-13, FB-28 | Separate part and score models, score roles, scoped preflight, actual synthetic scores, and historical replay have software evidence. Orchestra repertoire and physical print checks remain manual acceptance. |
| FB-07, FB-22 | Existing participant, ensemble and preflight correction workflows use the same matrix. Browser paging and filter focus are verified. Association mapping conventions and realistic NAS workloads remain RW-08/10. |
| FB-09 | The three modes and contextual guidance share live production state. An independently maintained workflow checklist is deferred. |
| FB-10 | Feedback destination, consent and retention require an owner decision. No submission mechanism is deployed. |
| FB-11, FB-17 | Existing print-layout controls, preview, pinned output versions and contents exports are software-verified. Hardware output remains RW-07. |
| FB-15, FB-16, FB-19 | Production queue statuses and evidence are separate from approval. Exact duplicates and page classifications have software evidence. Private title and OCR accuracy remain RW-06. |
| FB-18 | Active and archived projects are filterable. Nested project groups remain a future improvement. |
| FB-21, FB-23 | Production revision-bound approvals and separate output histories are verified. Source-page recovery, selected recipient filters and variant labels have focused regression coverage. Conductor draft restoration and cross-mode historical reprint review remain RW-08/09. |
| FB-29 | DEC-23 authorizes functional transfer and a Product Owner review in the real application. WP-63 follows owner feedback. |

The [prototype follow-up](https://github.com/tostman1/notenarchiv/blob/57d1f3bd5f5371ad135e038fa816efb2a7657a03/prototypes/ui-ux-redesign/PRODUCTION-FOLLOW-UP.md)
also records explicit inspection presentation, compatible notation selection,
conductor output draft restoration and historical duplex/excerpt mode switching.
Keep these as production reproduction targets where they are relevant to the
approved UX scope. Existing revision-bound confirmation, saved project defaults,
scoped preflight links and immutable outputs govern production behavior.

## Checkpoint disposition

- Editor PR #141 starts from `b5d0f8e8d0e126531637961be93849b162252c43`.
  Main acquired WP-60b after that checkpoint. The archive and project migrations
  are independent. The refreshed editor PR and its post-merge Main commit both
  passed exact CI.
- WP-43 primary `7bfe90c6a63dc004fc123893c40b7743391b4696` has the five import
  commits. Secondary `3b6a218b1711a51a865058fc320e2399066d1027` adds WP-60b
  documentation to Main. Preserve that evidence and adopt the single import path.
- Preserve UX prototype `57d1f3bd5f5371ad135e038fa816efb2a7657a03`
  with its valid transfer marker. Keep it as a production reference.
- Recover forScore study `3790a330ed4268a3a0e6fc4035beefda3e716e65` and the
  WP-63 planning patch `00189f0170ae1546f7cc49b8191d93308fc36976`.
  Preserve subsequent implementation-plan changes. These, the editor and WP-43
  heads are explicitly authorized checkpoints without normal transfer markers.
- Local `c74093d86b62532c6ac4bd5b9cc8ac3e03b1eb91` is ahead of its original
  processed-content upstream, but its source implementation and 500-occurrence
  behavior already entered Stage 4 and Main through PR #140. Keep the branch
  as recovery evidence. The registered Codex worktrees were clean at inventory.
  The separately recorded OpenCode clone was unavailable on the consolidation host.
