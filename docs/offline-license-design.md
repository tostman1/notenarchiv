# Offline application licensing — owner decision and research design

Status: **research proposal, not approved production licensing** (2026-12-11).
Scope: isolated WP-51 task; AR-27 sheet-music purchase/copyright records excluded.
Baseline: verified Main `63e33907b21f48e101d9d27d2904d5c4a0825529`
(Main CI [48753578975](https://github.com/tostman1/notenarchiv/actions/runs/48753578975), success).
Codex retains production integration authority. No enforcement, middleware,
migration, installer workflow, production dependency or authoritative LICENSE
change is part of this branch. D-10, V-02, V-07 and final WP-51 remain open gates.

## Product Owner comparison — no commercial choice made

| Option | Offline benefit | Cost / decision needed |
| --- | --- | --- |
| Proprietary commercial terms | Can coexist with permissively licensed dependencies if obligations met | Copyright authority, legal terms and complete artifact compatibility require approval; not a technical conclusion |
| Perpetual use | Long-term archive availability; no clock-based interruption | Define version scope, transfer and whether maintenance is separate |
| Annual / term use | Renewal can be a signed file delivered by removable media | Offline clock rollback is bypassable; decide grace and recovery policy |
| Trial | Same verifier with expiry and explicit trial type | Decide duration and limited operations; reinstall/clone resistance is weak |
| Association-specific | Stable synthetic-style opaque customer ID; simple hardware replacement | File can be copied; identity is contractual, not proof of real association membership |
| Installation-specific | Random persisted identity prevents accidental reuse on a differently initialized install | Clones copy identity; reissue needed after loss; never bind to transient container ID |
| Feature entitlements | Small explicit allowlist, no implicit grants | Owner defines tiers; unknown features rejected, not enabled |
| Multiple installations | Issue separate bound files or unbound association license | Offline global seat count cannot be reliably enforced; choose NAS/Windows coexistence and disaster-recovery allowances |
| Maintenance / updates | Separate signed maintenance date; perpetual data use need not expire | Define update eligibility by signed release metadata, not current date alone; no automatic interpretation of commercial terms |

Recommendation for consideration only: simple association-level perpetual use
with separate maintenance entitlement and optional random installation binding,
not hardware surveillance. Compare against annual terms before approval. No
price, copyright holder, EULA or authoritative LICENSE is selected here.

## Trust boundaries and format

1. **Issuer:** separate administrative/offline system, never shipped. Production
   private Ed25519 key retained exclusively by issuer, preferably hardware-backed
   with access controls, encrypted backup, issuance audit and recovery procedure.
   Issuance authorizes claims; verification does not establish legal entitlement.
2. **Application verifier:** embedded versioned trusted public-key map, separate
   from customer-editable storage. License cannot supply its own trust anchor.
   `key_id` is signed. Rotation ships overlap of old/new public keys, then retires
   keys explicitly. Offline revocation requires a verifier/trust update; a stale
   offline application cannot discover compromise or revocation magically.
3. **Claims:** schema version, product, opaque license/customer IDs, type, issue
   date; optional UTC-day validity, maintenance, explicit features, installation
   ID. These are research candidates, not requirements. No member or music data.
4. **Encoding:** JSON envelope exactly `payload` + `signature`; strict UTF-8,
   duplicate detection at every level, allowlisted fields/types, no floats,
   nulls, non-finite values, Unicode identifiers or ambiguous dates. Payload
   serialized ASCII JSON with sorted keys and compact separators, signed over
   `notenarchiv-offline-license-research-v1` plus NUL and canonical bytes.
   Standard padded base64 signature must round-trip exactly and decode to 64 bytes.
   This deliberately restricted subset is not a claim to implement general JCS.
   Future schema requires explicit separate domain/validator; fail closed.
5. **Storage:** future license and random 128-bit-or-greater installation ID in
   persistent STATUS/application configuration, outside RAW/CLEAN/PROCESSED,
   independent of Django DB history. Atomic validated replacement, retain last
   known valid file and backup. Windows ACL and Docker writable-volume paths
   require their own acceptance. Prototype does not write these paths.
6. **Status:** signature validity distinct from policy usability, expiry and
   maintenance. German future UI should explain missing/invalid/expired/not-yet-
   valid/binding mismatch and issuer recovery; do not log customer payloads.

Ed25519 via PyCA `cryptography` is the initial candidate: standardized primitive,
small public keys/signatures, deterministic signing, no shared application secret.
Python standard library has no Ed25519 implementation; this PoC uses an
established library, **not custom cryptography**. Research-only independent lock
pins cryptography 51.0.1. No root runtime dependency or uv lock change.
Sources: [RFC 8032](https://www.rfc-editor.org/rfc/rfc8032),
[PyCA Ed25519](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/).

## Threat model and realistic limits

Assume an attacker can read licenses, install software and control the host,
Python files, Docker image, clock and backups. Cryptographic verification assumes
unmodified verifier and trusted key map. No unbreakable DRM claim.

| Scenario | Protection / residual limit |
| --- | --- |
| Modify entitlements or forge a file | Signature prevents authorization without issuer key; malformed/unknown claims rejected |
| Copy a license | Unbound file remains valid; random binding only blocks a different persisted ID |
| Reuse across installations / clone VM | Cloned ID and license remain valid; no offline global seat counter |
| Patch Python verifier or Docker image | Host owner can bypass decisions or replace trusted keys; signatures cannot force execution of honest code |
| Roll clock back / restore old backup | Expiry, trial and rollback state bypassable; monotonic hints can detect accidents, not privileged attacks |
| Replace hardware / reinstall | Hardware-independent random ID can be restored; otherwise issuer reissues without touching archive |
| Signing-key compromise | Fraudulent licenses possible; issuer containment and key/trust update required; offline revocation delayed |
| Malformed/oversized file | 16 KiB bound, strict schema and explicit error codes; CLI reads at most bound + 1, no payload echoed on error |

Signed files offer low complexity, ordinary copy deterrence and authenticity of
claims. Random IDs offer low privacy impact but weak clone resistance. Hardware
fingerprints are fragile on DS224+/VM/container/reinstallation, increase support
and privacy risks, and are not recommended. Optional online activation could
manage seats/revocation but introduces service, availability, privacy and offline
grace decisions; outside this task. Bytecode packaging is convenience, not
security. Nuitka/equivalent raises reverse-engineering cost but adds compiler,
native distribution/notices and update support; obfuscation also only raises cost.
Neither is proposed as a new dependency here. No anti-debugging, monitoring,
hardware surveillance, hidden telemetry or destructive enforcement.

Artifact signing (Windows Authenticode, signed image/release digests) authenticates
**software distribution**, not customer licenses. It helps recipients detect
tampering when they verify provenance; a privileged host can still run a modified
artifact. Certificate/key management and release-signing costs need separate
approval; no release or external service configured.

## Recovery and safe future policy

Invalid, missing or expired licenses must never delete, encrypt, alter or corrupt
customer data. RAW remains strictly read-only; DB/history and CLEAN/PROCESSED
integrity and pinned exports remain authoritative. Proposed restrictions, if
approved, apply only to explicitly chosen new operations. Keep read-only archive
access, download/export of customer-owned originals and existing outputs, backup,
restore and recovery available. Grace duration, new generation/OCR permissions
and emergency reissue are owner decisions, not implemented behavior.

| Recovery event | Proposed non-destructive path |
| --- | --- |
| NAS replacement | Restore persistent ID/license and archive/DB backups; or offline issuer reissue |
| Windows reinstallation | Same restore/reissue, no mandatory hardware fingerprint |
| Container recreation | Persist config in mounted STATUS volume, not ephemeral image/container identity |
| Database restoration | License independent of DB; restore history without silently rewriting past exports |
| License-file loss | Restore separate backup or issuer copy; recovery functions remain available |
| Clock change | Explain date mismatch; correct clock or reissue; never treat expiry as reason to destroy data |

Reissue can preserve license identity or record a successor; issuer-side audit
tracks replacements. Offline customer copies cannot be guaranteed revoked.
Maintenance lapse must not be conflated with data ownership or perpetual use.

## Platform feasibility, complexity and future integration

Research lock contains PyCA cryptography, CFFI and pycparser; Windows amd64 and
musllinux x86_64 wheel selection must be checked for the actual Python 3.12
artifact. PyCA documents Windows statically linked OpenSSL wheels and musllinux
wheels ([installation](https://cryptography.io/en/latest/installation/)). Runtime
Rust toolchain is not required for binary wheels; source fallback would add
Rust/C/OpenSSL build and compliance burden and must not be silently accepted.
PyCA license is Apache-2.0 OR BSD-3-Clause; the installed CFFI 2.1.1 text is
MIT No Attribution (not ordinary MIT), and pycparser is BSD-3-Clause. Wheel-bundled
OpenSSL/native license closure must be collected from exact selected artifacts
before production distribution. This is additional research dependency inventory,
not a repeat of Dec-09 application Python audit. Inspect research `uv.lock` hashes
and [installed-wheel evidence](../research/offline_licensing/DEPENDENCY-EVIDENCE.md).

Current evidence: PoC tests on local Windows x64 Python 3.12.13; no DS224+ test,
Alpine execution, production CPython 3.12.16 bundle test or installer acceptance
is implied. Future Docker test uses pinned amd64 image/non-root and no network at
verification time; Windows tests use actual standalone bundle and offline wheel
staging. No application packaging workflow modified by this task.

Indicative engineering effort (not quote, excludes owner/legal lead time):
simple verifier/service/status integration 3–5 days; issuer key procedure and
renewal/reissue tooling 3–5; both-platform packaging/notices/recovery tests 4–8;
security review and remediation 2–4. Maintenance roughly 1–3 days per release
for dependency/artifact review plus customer reissues; online activation or
compilation adds substantial separate scope. Estimate assumes no hard offline
seat/expiry guarantee and owner decisions already settled.

Future integration sequence, **requires separate authorization**:
approved terms/data-access policy → finalized schema and issuer key operations →
isolated shared verifier API returning status (no DB mutations) → persistent
configuration/import/status UI → approved operation-level checks → Windows and
Docker packaging/notice closure → recovery/abuse tests and independent review →
exact-head PR/Main CI under Codex integration authority → separately authorized
NAS/installer/release acceptance. Never gate startup/DB recovery behind a license.

Owner decisions required: copyright authority and D-10 LICENSE/terms; commercial
model and version/maintenance scope; trial and grace; association vs optional
installation binding; number of simultaneous NAS/Windows/DR installs; features
and restricted operations; migration/reissue policy; key custody/rotation and
compromise response; any online service/privacy/costs; artifact signing; final
artifact compliance/legal review. WP-51 final acceptance remains incomplete
until actual shipped artifact closure and these approvals exist.
