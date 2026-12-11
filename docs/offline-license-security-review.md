# Independent offline-license security review

Date: 2026-12-11. Reviewer: independent GPT 6.1 Sol security-review agent.
Disposition: **research review complete; no confirmed security defect found in
the reviewed prototype. Not approval for production reuse or release.**

## Scope and repository evidence

Verified Git root is the assigned `wp51-offline-licensing` worktree and branch is
`feat/wp51-offline-licensing`. Comparison base supplied by coordinator:
`63e33907b21f48e101d9d27d2904d5c4a0825529`. The reviewed research directory and
design document were untracked working-tree additions, not a frozen commit.
Existing changes in progress/vendor files were preserved and not reviewed.

Reviewed `research/offline_licensing/license_format.py`, `cli.py`, both test files,
`README.md`, `DEPENDENCY-EVIDENCE.md`, `pyproject.toml`, the complete `uv.lock`, and
`docs/offline-license-design.md`. Focus: cryptography, schema/canonical meaning,
trust anchors, malformed-input bounds, dates, binding, key rotation, recovery and
platform claims. No duplicate application dependency inventory or legal audit.
Only this review document was intentionally written by the reviewer; tests may
update ignored research-environment/cache files. No implementation edits,
commits, pushes, migration, enforcement or deployment performed.

## Findings and confirmed controls

**Confirmed unresolved defects: none.** No high-, medium- or low-severity defect
was established in this research scope. This is not proof of absence of defects.

- `license_format.py:109-125,148-155`: standard PyCA Ed25519 signs/verifies the
  domain-separated canonical payload. The envelope cannot introduce a public
  key. The signed `key_id` selects only the caller-supplied trust map. Mutation,
  wrong-key and key-retirement tests reject unauthorized files. No custom
  cryptographic primitive or shipped production private key identified.
- `license_format.py:13-18,38-106,135-147`: 16 KiB raw bound, duplicate-key
  detection, explicit field/type allowlists, integer-not-boolean schema version,
  bounded ASCII identifiers, date validation and canonical 64-byte padded base64
  signature prevent ambiguous accepted claims. Equivalent JSON spelling is
  intentionally authenticated by canonical meaning, not raw-file bytes.
- `license_format.py:156-165`: signature authentication precedes usability;
  expiry is inclusive, future issuance/start and missing/mismatched required
  installation identity reject use. Rejected results contain no entitlements.
  Maintenance lapse does not disable perpetual use. Schema-invalid claims are
  rejected before cryptographic verification, so `signature_valid=false` there
  means not authenticated by this verifier, not proof of a mathematically invalid
  signature over some other schema.
- `cli.py:23-49` and `README.md:18-34`: demo key is fresh and in memory, public
  key only is printed; verification reads at most bound + 1 bytes. CLI trust key
  and date are explicitly test inputs, not secure production policy sources.
  `tests/test_license_format.py:13-18,53-60` contains the public RFC 8032 test seed
  and vector, not a production secret.
- Design `:32-59,69-124,126-169` accurately separates issuer custody from verifier
  trust, explains offline revocation/clock/clone limits, preserves recovery and
  data access, and does not claim NAS, Alpine or installer acceptance. Research
  manifest/lock are isolated; reviewed code has no application imports,
  persistence or network path. No production dependency/migration integration
  is included in the reviewed files.

## Executed verification

From the assigned repository root, with `UV_LINK_MODE=copy`:

```text
uv run --project research/offline_licensing --offline pytest -c research/offline_licensing/pyproject.toml research/offline_licensing/tests
45 passed in 2.10s; Windows, Python 3.12.13, pytest 8.4.1
```

Additional in-memory adversarial probe through the same offline environment:
185 structured field mutations/size/depth inputs rejected without uncaught
exceptions or entitlement grants (0.014s observed). Included null/bool/float,
container values, escaped surrogate, excessive identifier, invalid dates,
10,000-digit integer, overflowing exponent, 700/1,200-level nesting and exact
16 KiB whitespace. Four signed term/binding assertions passed: inclusive expiry,
next-day expiry, wrong ID and absent ID. These observations are not fuzzing
completeness, a hard latency guarantee or a platform benchmark.

## Residual limitations and approval boundaries

- Offline privileged hosts can patch code/trust, roll clocks back or clone the
  persisted identity. Unbound licenses are copyable. These acknowledged limits
  are not signature bypass defects; no global seat/revocation guarantee exists.
- Byte bounds limit parsing, not time waiting on a special/blocking filesystem
  source (`cli.py:45-46`). Future import UI/service must use approved local-file
  handling and execution bounds. Prototype is a user-invoked CLI, not a server.
- Issuer custody, audited issuance, rotation overlap/retirement, compromise
  response, atomic replacement, backup and restore are design proposals, not
  exercised operational controls. The caller must provide trusted keys/time/ID.
- Lock hashes and declared wheel candidates do not prove actual musllinux or
  standalone Windows acceptance. Native artifact notice closure, dependency
  vulnerability assessment and reproducible release provenance remain separate
  gates; installed-wheel evidence was read, not independently regenerated here.
- This review covers the observed working-tree snapshot, not exact-head CI or
  cumulative branch integration. Material later changes require delta review.

Coordinator may retain this as independent research evidence. Production reuse
requires finalized owner-approved commercial/data-access policy and schema,
issuer/key procedures, authenticated configuration, import/recovery and abuse
tests, both-platform artifact/security/compliance acceptance, independent review
and required exact-head PR/Main CI. D-10, V-02, V-07 and final WP-51 acceptance
remain open. No authority to change LICENSE, enforce restrictions, merge,
release, deploy to NAS or approve a Windows installer is conferred by this review.
