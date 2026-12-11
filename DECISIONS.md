# Decisions and validation register

## Application licensing — isolated owner checkpoint, 2026-12-11

**DEC-23 — Approved by the owner.** Use perpetual association-held licenses
for one software major version, including all its minor and patch updates.
A new major version requires a new license; no subscription or periodic renewal.
Support alternative desktop (up to three authorized devices) and server (one
authorized server/container installation) licenses. Server browser clients do not
consume installations. No participant/musician limits or additional commercial
restrictions are authorized. Fully offline operation requires no activation
service, periodic validation or telemetry. Manual issuer communication is allowed.

Hardware changes require issuer contact. Design one complimentary transfer;
whether its allowance applies per association, license or installation remains
undecided. Stable identities survive ordinary container recreation, updates and
same-installation restoration. Replaced identities stop consuming issuer-register
allowances, but already issued offline licenses cannot be remotely revoked without
a communication channel. Supported major upgrades preserve transfer of customer
DB/archive/metadata/history/artifacts; existing migration/rollback contracts apply.
Licensing must never prevent supported recovery, backup or data export.

Design reviewed, consent-based encrypted support packages and a prepared email
with manual attachment fallback. No automatic sending/upload, private keys,
credentials, database, music/OCR or unrelated member data. The recipient is an
unresolved configuration placeholder. Privacy/legal policy, invalid-license
operation policy, transfer scope and final legal terms remain owner gates.

This approves model documentation and small isolated prototype alignment only,
not production enforcement, activation UI, issuer service, Main integration or
release. Codex retains integration authority. WP-51 distribution compliance is
separate; D-10 copyright/project LICENSE approval remains outstanding. See
[the reconciled design](docs/offline-license-design.md) and
[future production proposal](docs/licensing/production-integration.md).

## Unified release scope — 2026-12-10

**DEC-22 — Approved by the owner.** Continue under the single production
integration authority established by DEC-21. Select Standard as the initial
production experience and defer Einfach and Experte. Preserve the three-mode
prototype at `57d1f3bd5f5371ad135e038fa816efb2a7657a03` and its feedback.
Keep existing capabilities and permissions. Prepare the selected functional
and interaction transfer. The broader design transfer, WP-63 polish and
final owner approval remain a subsequent milestone. This refines the
sequence in DEC-18. Direct physical printer integration remains deferred.

Select WP-61d (EX-15), native Windows standalone operation (WP-06p and
WP-06q), and an automated Windows x64 offline installer (WP-06r, OP-10).
Synology remains supported. Both deployments share the domain implementation,
schema, authorization, frontend and recovery semantics. Use platform
adapters for OS-specific behavior. Preserve the Linux container delivery.
Complete applicable software-side operations work in WP-47b/48/49/51.
The approved optical, catalog and project contracts remain binding.

Private data, manual device and hardware acceptance, privileged setup,
Windows managed-write enablement, production deployment and official release
retain their respective gates. A limited installer candidate may be verified
before native managed writes pass those gates. No other deferred feature is
selected by this decision.

## Immutable processed musical content — 2026-12-08

**DEC-20 — Approved by the owner.** Reviewed content may pin an immutable
PROCESSED page and selection as an alternative to the established CLEAN
coordinate space. The processed binding retains the original page, exact
enhancement result, applied publication and derivative hash. Ordered
manifests and export inputs with a processed selection declare version 2.
Existing CLEAN manifests and
historical export pins keep their original interpretation. A new mapped
selection requires visual inspection and confirmation on the derivative.
Use existing verified publication and DEC-15 recovery. No visually similar
substitution is authorized. Track B retains the mixed-role preflight fix and
the current Main integration window.

## Conductor material and parallel production development — 2026-12-07

**DEC-19 — Approved by the owner.** Conductor score management is core WP-62.
Explicit score roles remain distinct from playable parts, with independent optional
completeness, usage, pitch and geometry metadata. Reuse source/content/publication,
review, resolver, viewer, template and historical-sheet mechanisms. Do not silently
reinterpret legacy Direktion records. Separate multiple conductor assignments use
the common project list independently of musician completeness. Conservative score
outputs preserve content and dimensions unless explicitly transformed. Acceptance
obligations are in `docs/SCORE_MANAGEMENT.md`. Production functional development is
separate from the independent UX prototype: no broad redesign or prototype merge.
Continue dependency-ready approved packages after the score milestone. DEC-15,
DEC-17 and DEC-18 physical-printing deferral remain. Private/NAS/physical acceptance,
deployment and system installations retain their separate authorization gates.

## Archivist workspace priority — 2026-12-06

DEC-22 updates the sequence below and selects Standard for initial production.
The original design and physical-printing deferral remain recorded here.

**DEC-18 — Approved by the owner.** The next major milestone is the
application-wide German GUI and workflow redesign. Prioritize task-based
navigation, real working queues, project context, document inspection and
consistent feedback. Verify substantial changes in the running browser using
synthetic data and preserve DEC-17 integration gates. Direct physical printer
integration (WP-44b/45/46) is temporarily deferred. Preserve available reading
and print PDFs, templates, previews, historical reprints and downloads.
Physical acceptance, deployment and native Windows managed writes remain
separately gated. This decision sequences UI-02/03/05, PT-03–10 and EX-01–14.

## Batched integration refinement — 2026-11-28

**DEC-17 — Approved by the owner.** Focused development commits and WPs are not
automatically delivery boundaries. Accumulate typically three to six related
increments on a shared feature/integration branch; size follows risk and
reviewability, not a quota. Use targeted checks, incremental review and durable
checkpoints between boundaries. At a meaningful boundary perform combined local
verification and independent cumulative review, one full exact-head integration
PR CI, then exact post-merge Main CI. All security, migration, review, protection,
integrity and deployment gates remain. Continue safe independent work while the
deterministic waiter runs; freeze the candidate. Existing Main verification is
not cancelled. Current feature-branch pushes without an open PR are CI-free remote
checkpoints, not green integration evidence. Canonical details are in
`docs/PROCESS.md` and `docs/standard-checks.md`; no new reduced integration gate.

## Product priority and core-scope amendment — 2026-11-27

**DEC-16 — Approved by the owner.** Continue from verified Main `b536d8d` and
completed WP-54/55 software scope. Requirements/manual scenarios and bounded
Actions runtime upgrades precede WP-24/25/26/27 with WP-56; preserve DEC-15.
No preliminary NAS deployment blocks OCR. Segmentation is optional: intact booklets
and individual content coexist. Parent/movement approvals remain independent.
Promote CAT-08 classifications/optional duration and AR-15 faceted search with
per-user visibility and predictable state to core WP-60a. Follow with universal
printing, marchbooks/reprints, enhancement and usability acceptance. Custom fields,
saved searches and external integration remain secondary/deferred; forScore, QR
and licensing are not cancelled. Reviewed green increments continue autonomously.
Production/real archive access, physical acceptance and Windows writes retain
separate gates. German manual evidence is `docs/MANUAL_ACCEPTANCE_TESTS.md`;
synthetic CI never establishes a manual pass.

**Revision:** 3.0 — 2026-11-25

This register distinguishes binding product decisions from recommended implementation defaults and facts that require actual verification. It is not a new round of general planning. WP-01 can begin after the owner accepts the baseline and authorizes implementation; later questions block only the relevant feature. Record new decisions with a date, rationale, scope and affected requirement IDs. Do not silently promote an assumption to a product rule.

## Confirmed product decisions

The owner authorized a second, single-workstation Windows distribution on
2026-11-25. Use the shared application and the sequencing recorded in AGENTS.md.
The desktop packaging recommendation and outstanding acceptance evidence are
tracked in [desktop portability](docs/PORTABILITY.md).

| ID | Decision | Requirements |
| --- | --- | --- |
| DEC-01 | Independent local application; RAW is never modified; byte-identical physical CLEAN copies; separate STATUS marking; manual visual review even for clearly named files. | GR-01–06, AR-01–14 |
| DEC-02 | One common list; complete folders only per person; individual excerpts and independent archive-note exports are allowed; no personal additions or omissions; no numbers printed on music. | GR-07–08, GR-12, PR-01–06, EX-01–06 |
| DEC-03 | Automatically renumber upon order changes; explicit empty positions consume numbers and only appear in contents. | PR-03 |
| DEC-04 | Project-specific and per-position personal assignments; direct matrix editing, batch edits, reset; select confirmed notation/key editions; archive preferred version with explicit overrides. | AS-01–08, AR-17 |
| DEC-05 | Small ensembles map musical roles to playable instrument parts; no automatic transposition. | CAT-04, AS-07 |
| DEC-06 | Native A3 stays whole; pair A4 portrait only within a piece; regular reading order; A4 fallback only after approval; marchbook default 170 × 120 mm. | GR-11, PT-01–05, SC-03 |
| DEC-07 | Deploy default; optional `DEBUG_MODE="TRUE"` enables application GUI and file diagnostics, never Django DEBUG. | OP-04 |
| DEC-08 | All development instructions/docs English; GUI and archivist manuals German. Owner update 2026-11-20: routine commits, pushes, PRs and merges within agreed implementation scope proceed without repeated approval after successful relevant checks/CI and diff review, with no unresolved errors, review findings or conflicts. Blocking decisions and actions beyond this scope retain their approval requirements. | UI-02, OP-06, AGENTS.md |
| DEC-09 | Owner priority shift 2026-11-20: first deliver an empty/synthetic-data web-only technical preview on DS224+. Advance deployment-compatible WP-09/06/07/08/10 and preview backup/install/rollback slices of WP-47a/48/49. Worker recovery, OCR, printing and generation do not block this web-only variant; their original requirements and full-scope dependencies remain. Actual GHCR release/tag and NAS deployment retain their applicable approval gates; no real archive attachment or live NAS deployment is authorized. | OP-01–06, UI-01–03, GR-01/13/14; IMPLEMENTATION_PLAN.md preview gate |
| DEC-11 | Development-agent governance: CI verification waits are deterministic, SHA-bound automation (docs/PROCESS.md, docs/standard-checks.md, scripts/wait_for_ci.py); LLM-driven polling, repeated status checks and context reconstruction to wait for GitHub are prohibited. Only exact-commit, non-skipped, non-stale green checks are successful verification; timeout/rate-limit is not success; all existing review, approval, merge, release and deployment gates remain binding. | DEC-08; AGENTS.md; docs/PROCESS.md; docs/standard-checks.md |

## Extended specification disposition — 2026-11-25

**DEC-12 — Confirmed direction and integration authority.** The owner supplied
Notenarchiv_Codex_Requirements_Integration.md including Appendix A and authorized
its complete consolidation. REQUIREMENTS.md revision 3 preserves all source
aliases in docs/REQUIREMENTS_CROSSWALK.md. This is product-direction/planning
approval. The existing autonomous development authority continues for consistent
previous scope, with portability first. Material new content/geometry scope needs
the single consolidated implementation decision below.

GR-01–15, existing confirmed editions/projects, immutable output history,
one resolver, local processing, auth/CSRF and one heavy worker remain binding.
DEC-06's A4 pairing restriction and PT-02's former booklet exclusion now describe
the existing regular mode. The new product direction permits explicit
template-driven n-up/cut/fold plans after the consolidated implementation decision.
Genuine A3 is never split merely by size. Original printed numbers stay intact.

The source's conflicting quality priority is interpreted conservatively.
Basic duplicate/blank handling and no destructive merging are core AR-22.
Advanced scan assessment/perceptual matching is secondary AR-23. REF-09 remains
a required reference test for that capability when delivered. Watched inbox
AR-24 is secondary/should and cannot block manual batch ingestion. These are
documented source reconciliations, not new automatic processing permissions.
Deferred features do not become release gates. Configurable concurrency remains
capped by OP-02 until separately approved resource evidence exists.

## Consolidated implementation decision — 2026-11-25

**DEC-13 — Approved by the owner.** The owner explicitly approved the proposal
as presented: the additive source/page/region/content-edition model with
revision-bound visual confirmation and protected legacy compatibility in
ARCHITECTURE.md, together with the expanded core template scope including duplex,
cutting and folding and the dependency-ordered roadmap in IMPLEMENTATION_PLAN.md.
Complete the portability foundation first (sequencing amended by DEC-15), then
continue implementation under the standing autonomous authority.

This decision is material because ArchiveFile currently has one arrangement,
approval is file-scoped and snapshots pin file assignments. Partial collection
use needs inspected source-context and region revisions without advertising the
whole source as musically confirmed. The proposal preserves whole-file adapters,
protected historical references and additive backfills, and requires explicit
template modes for newly expanded output behavior. Implementation must not weaken
existing approval constraints or destructively migrate data.

The approved release envelope treats EXT-01–11 as expanded core,
EXT-12–18 as secondary/should, and FUT-01–07 as deferred. Secondary work does not
block the core release. No separate approval is needed for ordinary implementation
choices inside the accepted envelope after DEC-13. This decision does not
authorize production deployment, real-data migration, physical acceptance or
external interoperability services. Unaffected portability work continues.
## Windows storage continuation decision — 2026-11-26

**DEC-14 — Approved by the owner.** Use a dedicated non-administrative Windows
application identity that does not own RAW and receives read-only access as the
target for independent RAW isolation. Actual account/ACL provisioning, production
deployment and physical acceptance retain separate authorization gates.

The coordinator may approve and implement a bounded Windows-compatible persistence
and recovery alternative after reviewing technical evidence. Linux and Windows
need not use identical mechanisms, but externally observable RAW protection,
archive integrity, durability and recovery guarantees must remain equivalent
under the data-class-specific contract amended by DEC-15 below.
Encapsulate platform mechanisms behind the shared backend interface and preserve
existing Linux functionality. Windows writes remain disabled until the required
guarantees are demonstrated and verified. Sol investigates architecture; Qwen
provides suitable independent verification and tests. Escalate any material
reduction of guarantees, major architectural redesign or unresolved technical
limitation. Do not unnecessarily block independent development. This decision
does not certify a namespace barrier or authorize changes to real RAW permissions.

## Pragmatic storage safety and recovery — 2026-11-26

**DEC-15 — Approved by the owner.** Partially supersedes DEC-14's strict
external-file durability equivalence: immediate permanent persistence of every
directory creation, rename or disposable recovery-file deletion is not a product
requirement. Acknowledged external publications may require detectable, safe
reconciliation or reconstruction after abrupt power loss. This is an authorized
product-contract change, not evidence that a namespace barrier was implemented.

RAW remains independently OS-protected and application-immutable. Retain the
dedicated non-admin Windows identity, no RAW ownership/mutation rights, Linux/NAS
read-only mounting, platform encapsulation and all unrelated security gates.
Routine execution is non-admin; real account/ACL provisioning, installations,
archive changes and physical acceptance need separate authorization.

SQLite and confirmed metadata remain authoritative, with transaction integrity,
appropriate durability, consistent backup/restore and preserved history. CLEAN
remains physically independent, SHA-256-identical and independently usable.
Reconstruct missing publications only from the exact verified source version;
never assume historical CLEAN is disposable or delete its last surviving copy.
Regenerate derivatives only while required inputs/settings remain available;
preserve non-reproducible work, approved derivatives and necessary history.

Potentially mutable PDF/OCR/tool inputs use a physically independent, hash-verified
working snapshot copied through validated read-only source access with mutation
detection and provenance. Never use RAW hardlinks or writable RAW paths; pure
enumeration/hashing needs no copy. Reuse safe immutable snapshots within a job.
Use bounded, validated, application-owned job scratch; cleanup must protect active
workspaces, uncertain recovery proof and unrelated files. Disposable cleanup failure
normally warns recoverably, rather than invalidating a successful archive operation.

Retain complete verified staging, safe no-clobber publication, operation intent,
transactional result records and reconciliation across file/DB failure windows.
Never serve partial/corrupt/missing references as valid or blindly replay uncertain
mutations. Preserve evidence and expose actionable review when recovery is unsafe.
No second DB, distributed transaction, custom journal or new storage service is
authorized merely for this contract. Existing stronger POSIX mechanisms may remain.

Shared portability interfaces/read-only functionality unblock platform-independent
WP-54/55 when their other dependencies are satisfied. Native Windows writable
acceptance, production security configuration and final packaging are separate;
Windows writes stay disabled until applicable revised safety tests pass. Missing
per-directory flush or permanent temporary deletion guarantees alone no longer
block release. Process-kill tests prove application-crash recovery, not physical
power-loss durability. Preserve valid existing evidence and use proportionate
acceptance against non-recoverable risks. This assignment ends with a documentation
handoff, not implementation, merge, deployment or real-data migration.

## Unified consolidation authority — 2026-12-09

**DEC-21 — Approved by the owner.** End the independent OpenCode and Codex
production tracks and give Codex consolidation and integration ownership.
The earlier exclusive-track merge windows are superseded. Keep review,
security, data integrity, exact PR and Main CI, deployment and acceptance gates.
Adopt explicitly identified checkpoints after independently reviewing the
contents, including checkpoints whose remote heads lack the standard transfer
marker. Preserve historical worktrees, branches and unidentified local work.

The consolidation covers editor and WP-43 integration, operational recovery
evidence, the WP-61d study, WP-63 planning and the remaining-work register.
Production UX transfer, WP-63 execution, forScore implementation, managed
Windows writes, NAS deployment, physical operations and final release require
their respective future approvals. Keep the prototype as a design archive.
After production consolidation, measure CI overhead and adopt only demonstrably
safe changes that preserve complete and exact-candidate verification.

## Recommended defaults for owner acceptance

Owner authorization, 2026-11-24 (DEC-10): deliver a separate current-feature
synthetic Synology test distribution through integrated WP-39, including web,
worker, private gateway, honest availability UI and a new test-only GHCR image.
Full stack/browser/security verification and promotion of the same tested bytes
are mandatory. No stable release, actual NAS deployment, real-data attachment,
OCR/enhancement/marchbook/printer implementation or unrelated package is approved.
This supersedes DEC-09's web-only limitation for this distribution, not for the
immutable historical preview. OP-01–06, UI-01–03 and all integrity invariants apply.


These defaults are used to make the plan concrete. They are reversible design choices, not new confirmed requirements. The owner can adjust them without another full review.

| ID | Default / rationale | Verify or revisit by |
| --- | --- | --- |
| D-01 | Python 3.12 + Django 5.2 LTS, uv, Django templates/HTMX, SQLite, one durable worker, same image. Lean architecture for DS224+. | WP-01 / WP-02 compatibility checks |
| D-02 | Human-readable piece/arrangement folders; no unconditional UUID suffix; part filename includes relevant key and clef. Prefer separate PROCESSED root to distinguish derivatives. | WP-14 |
| D-03 | Reserves are explicit ordered slots; insertion/drag-and-drop updates numbers of all slots. A reserve can be moved, filled or deleted deliberately. Filling/replacing a slot keeps its position ID; changing order can shift reserve numbers. Show preview, do not lock reserve number labels by default. | WP-30 (confirm interaction with owner) |
| D-04 | Expected-part list per arrangement with reusable templates. No list = unknown completeness. | WP-11 / WP-21 |
| D-05 | Save project default on participant addition; explicit refresh of member default only. Ensemble mapping by position and instrument variant; no number-based fallback. | WP-31 / WP-34 |
| D-06 | Preferred edition precedence: exact personal selection, position preference, project preference, archive preference, sole suitable confirmed version. Ambiguous alternatives require a choice. One-hop substitution, position > project > global. | WP-32 / WP-35 |
| D-07 | Export structure by project/person/run, separate reading and print artifacts; contents-only and archive notes independently; retain old referenced versions and outputs, no automatic destructive cleanup. | WP-39; retention details before production |
| D-08 | Excerpts and direct notes without cover/TOC by default; separate contents-only export; a batch may offer ZIP or explicitly combined archive-note PDF. | WP-23b / WP-37c |
| D-09 | Single-sided regular printing; leave A4 landscape/custom pages safe and whole pending preview and explicit layout decision. Native A3 scaled whole for fallback; A3 made from A4 may unpair to original A4. | WP-38a / WP-46 |
| D-10 | Feature branches from main; CI progressively added; no deletion of existing branches automatically. Private repo and provisional all-rights-reserved license only if owner approves; do not invent copyright owner or assume redistribution rights. | WP-01; owner approves license before adding LICENSE |
| D-11 | Manual indexing by default; optional later schedule. Optional numbered voice-folder adapter after MVP. | WP-43 |
| D-12 | M3 is useful personal-folder MVP, not a claim of full feature completion. Full product release includes OCR, ensemble, marchbook, printing and operations; if hardware blocks printing, release only explicitly limited scope with owner approval. | WP-53 |
| D-13 | Minimal common navigation early; use synthetic UI acceptance fixtures and the German mockup as an interaction reference, not as production code or normative behavior. | WP-03a |
| D-14 | 10 MiB/5 backups per writer, one writer per log file. Deploy preserves existing debug files; no debug GUI. | WP-04a / WP-04b |
| D-15 | CI waiting defaults: 90 s initial, 60 s normal / 120 s long polling, 60 min max duration (owner-authorized on 2026-12-08, replacing the 45 min budget introduced on 2026-12-07; GitHub Actions job timeouts remain unchanged), 3 bounded transient retries with exponential backoff, deterministic Retry-After honoring; result file outside Git. | docs/standard-checks.md |

## Hardware and evidence still outstanding

| ID | Required evidence | Deadline / impact |
| --- | --- | --- |
| V-01 | Actual DSM/Container Manager version, NAS CPU/RAM availability, configured shares, filesystem and service UID/GID/ACL; host bind source and mount verification. | WP-22; blocks real NAS use, not local coding. |
| V-02 | Dependency compatibility, exact locked versions, license notices, supported amd64 native packages. | WP-01 for selected foundation, repeat whenever added; final WP-51. |
| V-03 | Real internal printer endpoint(s), media/tray capabilities, printable margins, mixed-format order, actual-size marchbook support and status behavior. | Early WP-44a; blocks live print, not PDF output. |
| V-04 | OCR and scan enhancement quality on representative real music locally, memory/time measurements. No real scans sent to CI or remote models. | WP-28 / WP-40f; synthetic fixtures alone not sufficient for production quality claims. |
| V-05 | SQLite filesystem/WAL and actual load, job recovery behavior, local permission boundary. | WP-22 and WP-52. |
| V-06 | Owner preference on exact cover/contents design, treatment of unusual formats, retention policy and historical print workflow. | Relevant UI/export/print package; not WP-01 blocker. |
| V-07 | Actual GitHub plan/branch protection and GHCR permissions; registry package name, credentials, desired license/copyright holder. | WP-01/08/10; no unapproved repository administration. |
| V-08 | NAS backup destination, retention and tested restoration, consistent maintenance boundary. | WP-47a before real archive data; WP-47b final test. |

Do not pretend the repository, NAS, printer, dependency environment or runtime has been inspected when only specification files are available. Record actual outcomes in the relevant runbook and update this register when evidence exists.
