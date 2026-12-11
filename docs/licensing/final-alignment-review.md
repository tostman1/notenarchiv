# Independent final licensing alignment review

Date: 2026-12-11. Status: **review complete; F1 and F2 closed by focused correction review**.

## Scope and evidence

Reviewed the working-tree delta on `feat/wp51-offline-licensing` from previous
checkpoint `4db9c8af1d53bdcc727be1a86194cf57c4961bff`: research schema v2,
CLI, added/changed tests and README; DEC-23; reconciled design; new
`production-integration.md`; changed verification/progress/handoff records.
This is an independent changed-scope review, not a repeat of the earlier audit
or an approval of production integration. Earlier reports cover the cumulative
old scope; this report covers the new working-tree delta. Those reports remain
the earlier evidence, not newly repeated verification here.

Actual local checks (Windows, isolated research environment, offline):

- `uv run --project research/offline_licensing --offline pytest research/offline_licensing/tests -q`:
  **101 passed in 1.74 seconds**.
- Research Ruff check: **passed**. Research format check: **five files already formatted**.
- Two synthetic, in-memory controls confirmed the issuer exception below and
  intentional legacy acceptance described below. No private keys persisted.

Focused correction verification, after the parent fixed F1/F2:

- Inspected only issuer validation ordering, its new missing-schema regression,
  and the corrected guided status-panel paragraph.
- Repeated the same isolated research pytest command: **102 passed in 1.96 seconds**,
  including the regression asserting `LicenseError` with `missing_field`.
- Earlier 101-test and Ruff results above are preserved as historical evidence;
  Ruff was not rerun for this correction review.

No full application tests, old failure diagnosis, dependency updates, production
changes, network CI checks, commit, push or merge were performed. Only this report
was written. Results apply to the inspected working-tree candidate, not a future
commit or an exact-head CI run.

## Findings and concrete corrections

### F1 — Low, closed: issuer validation leaked a raw missing-schema exception

`research/offline_licensing/license_format.py:175-181` selects `_domain(payload)`
before `canonical(payload)` validates the payload. Calling `issue()` with an
otherwise valid synthetic payload lacking `schema_version` raises **KeyError**,
not the documented `LicenseError` validation failure. This is a changed issuer
API regression; verification of untrusted input is unaffected because `verify()`
validates first (lines 211-214).

Fix: compute validated canonical bytes before selecting the domain, then sign
those bytes. Add an issuer missing-schema regression asserting `LicenseError`
with `missing_field`. Do not weaken the verifier or add broad exception catches.

Closure: `issue()` now computes `validated_bytes = canonical(payload)` before
`_domain(payload)` and signs those validated bytes. The new
`test_issuer_validates_missing_schema_before_selecting_domain` passes in the
102-test run. The original reproducer/result above records pre-fix behavior.

### F2 — Low, closed: support proposal retained an unapproved time-limited option

`docs/licensing/production-integration.md:67-70` introduces “optional future
time-limited entitlements” in the guided status panel. DEC-23 and this candidate's
v2 schema select perpetual major licensing with no additional commercial
restrictions. Although expressly future and not implemented, this sentence can
be mistaken for authorized APP-LIC-01 scope.

Fix: remove that option from the proposed panel. Keep only perpetual-license
statuses and the explicit owner gate for invalid-license operation/grace policy.
Any different commercial model would require a separate owner decision.

Closure: the inspected paragraph now lists only perpetual-license statuses,
states that perpetual licenses never unexpectedly expire, and requires a separate
owner decision for a different commercial model. The time-limited option is gone.

No high/medium-severity defect or security blocker was established in this delta.

## Security and model conclusions

- V2 has exact required/optional fields and types, bounded positive major,
  desktop 1–3 unique IDs/server exactly one, and rejects legacy expiry,
  maintenance, feature and singular-ID fields. Dates and identifiers use the
  restricted format. Parser/envelope/base64 bounds and duplicate rejection are
  retained. Separate v1/v2 signing domains prevent signature replay; edited
  claims fail authentication. Schema validation precedes authentication, but
  applicability policy follows authentication, as required.
- V2 requires caller major/deployment/local ID and performs exact matching;
  far-future tests retain perpetual usability. It does not count browser clients
  or musicians. No minor/patch restriction is introduced.
- **Legacy boundary, not a current defect:** the research verifier intentionally
  accepts v1 and ignores v2-only context. A freshly signed unbound v1 perpetual
  control returned `usable=true` even with major 999/server/another ID. This is
  not a forged-v2 downgrade and is documented research compatibility. Production
  must not reuse this entry point unrestricted: enforce an explicit approved
  schema allowlist and add a signed-v1 rejection test at that boundary. The
  proposal already requires this at lines 148-151; no production acceptance
  gate exists or is claimed implemented here.
- DEC-23 preserves association ownership, one-major perpetual use, minor/patch
  coverage, fully offline operation, hardware-contact policy and non-destructive
  supported recovery/export. Transfer allowance scope and final legal terms
  remain owner gates. Persistent random identities and atomic issuer accounting
  are proposals; clone and stale-license/offline-revocation limits are explicit.
- HPKE is correctly a proposal, not implemented crypto: RFC 9180 base mode,
  separate X25519 support keys from Ed25519 signing keys, authenticated canonical
  header, fixed context, fresh encapsulation, strict bounded envelopes and a
  maintained-library/test-vector/platform selection gate. No custom primitive
  or claimed sender authentication/recipient-compromise forward secrecy.
- Support specifies reviewed contents and consent, excludes secrets/DB/music/OCR,
  bounds plaintext/license/envelope, and preserves privacy/retention approval.
  Email recipient remains unset; metadata is not encrypted. Download/manual
  attachment fallback avoids a false universal `mailto:` attachment promise;
  no automatic sending or shell-built user-data commands are proposed.

## Handoff accuracy and limitations

The handoff distinguishes Main baseline CI, historical failed Windows results,
research evidence and unimplemented production/support scope. It records the
previous checkpoint and requires a final remote marker rather than claiming one
exists. Inspected local HEAD and cached upstream both remain `4db9c8a…`, whose
subject is not a handoff marker; **remote takeover readiness is not verified**.
No fetch/takeover was requested or performed. These Git observations belong to
the original review and were not refreshed during correction verification.
Both findings are now closed; the parent can record final test/review evidence
before preparing a transfer snapshot. No changed-scope review blocker remains.

HPKE implementation, issuer transaction/recovery behavior, platform identity
persistence, production schema enforcement, consent UI and real artifacts cannot
be executable-verified from specifications. Reuse earlier cumulative review
reports rather than repeating the old audit; exact-head integration CI and
owner/legal/platform/release gates remain separate. No full repeat review or
production tests were run for the F1/F2 correction.
