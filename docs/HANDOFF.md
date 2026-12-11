# Development handoff — isolated licensing checkpoint

## Transfer snapshot — 2026-12-11

- Branch/upstream: `feat/wp51-offline-licensing` /
  `origin/feat/wp51-offline-licensing`.
- Comparison base: `63e33907b21f48e101d9d27d2904d5c4a0825529`, verified Main
  [run 48753578975](https://github.com/tostman1/notenarchiv/actions/runs/48753578975).
  Review **all commits and full diff from this base**, not only the marker.
- Previous remote checkpoint: `4db9c8af1d53bdcc727be1a86194cf57c4961bff`.
  The preceding unified-production snapshot remains in Git at the comparison
  base's `docs/HANDOFF.md`; production history remains in `docs/PROGRESS.md`.
- Obtain the final SHA from remote Git. The latest remote HEAD must have exact
  subject `chore(handoff): prepare agent transfer` and trailer
  `Handoff-Ready: yes`. No older marker substitutes for the latest HEAD.
- This is an isolated research/documentation checkpoint, **not merge-ready** or
  production enforcement. Codex retains production/Main integration authority.
  No Main merge, release, deployment, production UI/middleware, issuer service,
  runtime dependency or authoritative project LICENSE is authorized here.

## Implemented and documented scope

- DEC-23 in `DECISIONS.md`: perpetual association license for one major including
  minor/patch updates; desktop up to three devices or server one installation
  with unlimited browser clients; fully offline, no subscription/telemetry or
  musician limit. Supported customer-data migration/export/recovery is protected.
- [Third-party inventory](licensing/distribution-compliance.md),
  [draft notices](licensing/THIRD_PARTY_NOTICES.md), existing `LICENSES.md` and
  `research/licensing_compliance/` preserve Dec-09 evidence and reproducible drift
  detection. Draft notices are not a complete distributable upstream-text bundle.
- [Architecture](offline-license-design.md),
  [production proposal](licensing/production-integration.md) and
  `research/offline_licensing/` distinguish proposed production design from the
  working isolated verifier and its separate lock. No private production keys,
  customer credentials or real licenses are part of this checkpoint.
- Stable IDs/transfer/register and independent support-encryption keys, HPKE
  library-selection gate, bounded consent-based diagnostics and email fallback
  are **specifications**, not implemented issuer/support systems.

## Evidence and limitations

Use [verification record](offline-licensing-verification.md) for actual focused
results and [security review](offline-license-security-review.md) /
[compliance review](licensing/compliance-review.md) for historical independent
evidence. Unchanged v1 evidence remains valid; changed-scope evidence is recorded
separately before the marker. No full sequential application suite is repeated.

Final focused checks: 102 isolated verifier/CLI tests passed; 28 inventory plus
traceability tests passed; inventory check OK; requirements checker zero errors;
root Ruff and format checks passed (609 files). Schema v2 adds exact major,
desktop/server and authorized-ID checks without expiry or production enforcement.
[Independent final alignment review](licensing/final-alignment-review.md) closed
both minor findings and confirmed 102 tests; no changed-scope blockers remain.
Issuer validation now precedes domain selection; support scope excludes
unapproved time-limited entitlements. Eight-document link check has zero errors.

The previous full Windows run had 2852 passed, 184 skipped and 10 failed; bounded
read-only diagnosis is preserved, with no unsupported claim of root cause or fix.
Main CI is unchanged-functionality baseline evidence, not this feature's CI.
No feature PR CI, actual Alpine/standalone Windows bundle, NAS or installer
acceptance is claimed. Research uses local Windows Python 3.12.13.

## Precise next action and remaining scope

After the mandatory latest-remote-marker readiness gate, inspect DEC-23 and the
entire base-to-HEAD diff, then reconcile with Codex's current production branch
without overwriting it. Obtain separate authorization for APP-LIC-01. First settle
complimentary-transfer accounting scope, invalid-license operation/grace policy,
support recipient, privacy/retention, key custody/rotation and legal/copyright
terms. The support email remains an unset configuration placeholder.

APP-LIC-01 then finalizes production schema and issuer register/transfer tools,
shared status/identity/import adapters, German activation/support UI, maintained
HPKE library and package format, approved operation policy, major-upgrade/recovery
tests and actual platform/native notices. No startup/recovery/data export may be
blocked or customer data destroyed. Offline replacement records cannot revoke a
stale disconnected license remotely. Ordinary container recreation/update or
same-installation restore must not consume a new allowance.

Run focused tests and existing mandatory integration gates, changed-scope security
review, sharded exact-head PR CI and exact post-merge Main CI only at an authorized
integration boundary. Keep actual artifact WP-51 acceptance, D-10 project LICENSE,
private hardware/NAS/installer acceptance and release/deployment approval separate.
Do not infer production completion from this handoff marker.
