# Future application licensing integration proposal

Status: DEC-23 model confirmed; implementation specification proposed, not an
approved production work package. Keep proprietary licensing distinct from
WP-51 third-party artifact compliance. Codex owns production integration.

## Customer and installation workflow

Install → generate a small request → contact issuer → receive signed license →
review/import locally → use offline. Windows can offer a native file picker and
request download; server web UI can offer the same local import/download pattern.
No production UI is implemented. Requests identify association, licensed major,
deployment and the random installation ID, not hardware serial numbers.

Persist at least 128 random bits as an opaque ID in secured persistent application
configuration/STATUS, independent of DB/history and RAW/CLEAN/PROCESSED. Back it up
with the license. Windows updates preserve configuration; Compose uses a named
persistent volume. Never derive identity from container ID, hostname, MAC or CPU.
Ordinary recreation/update or restoration of the same authorized installation
does not consume a slot. Restore copies used simultaneously remain cloneable;
signatures do not establish a global offline device count. Moving to different
hardware requires issuer contact even if the ID can technically be restored.

Desktop licenses authorize one to three explicit IDs; server licenses authorize
one server ID, with any number of browser clients. Browser/device sessions are
not installation identities. No musician/participant limits. Minor and patch
updates within the signed major are included. A different major reports a clear
incompatibility, but supported migration, backup, restore and customer-data export
remain available. No claim of backward DB compatibility or automatic rollback.

## Issuer register and transfer procedure

Use a small issuer-only local register (for example SQLite plus a reviewed CLI),
not a hosted service or customer database. Schema proposal:

- association ID and necessary name/contact record; license ID, major and
  desktop/server type;
- authorized installation IDs with active/replaced state;
- immutable issuance events: key ID, payload/file digest, date, operator,
  predecessor/successor relationships and reason;
- replacement/revocation status and signed-update sequence;
- complimentary-transfer usage and bounded relevant notes.

Access control, encrypted backups, audit retention and private-key custody need
an issuer procedure. Do not store signing secrets in the register. Validate slot
limits atomically in one short transaction; allocate a successor issue event and
mark the old ID replaced so it no longer consumes an active allowance. Issue the
new signed file after durable registration; idempotent retry by request/event ID
must not double-count transfer use. Keep failed/prepared events recoverable.

One complimentary hardware transfer is intended. Its scope (per association,
license or authorized installation), eligibility and later-transfer terms require
owner decision; no automatic commercial interpretation is implemented. Customer
reviews the new request, contacts issuer, imports successor and retains backups.

Optional signed replacement/revocation document: version, issuer key ID, monotonic
sequence, license/installation IDs, predecessor and successor references, reason
code and issue date, with strict bounds and domain-separated Ed25519 signature.
Distribute manually with replacement/license or software update. A verifier can
reject a listed predecessor **only after receiving** the authenticated document.
Stale offline hosts and restored old state may still use old licenses. Sequence
storage helps accidental rollback, not privileged rollback. No remote revocation,
hidden communication or centrally enforced offline slot count is claimed.

## Guided support and diagnostic contents

Status panel explains missing license, bad signature, malformed input, wrong ID,
wrong major/deployment, hardware transfer or known replacement. Perpetual licenses
never unexpectedly expire; a different commercial model requires a separate owner
decision. Provide a request form with association name, contact
name/email, optional contact details, reason and optional message. Show all data
and attachment contents before packaging; obtain explicit consent. Unverified
license fields are labelled untrusted, never treated as authenticated identity.

Proposed plaintext schema v1 (strict allowlist, maximum 64 KiB UTF-8): license
number/holder, bounded issued license bytes or license key where applicable,
licensed major, installed version, platform, installation ID, validation code,
timestamp and explicitly selected bounded technical facts; reviewed contact form.
Bound individual strings and license attachment (prototype maximum 16 KiB).
Malformed files too large or binary are excluded with an explanation, not copied
blindly. Never include passwords, API credentials, signing/decryption keys, DB,
music PDFs, OCR, unrelated member data, paths revealing unrelated files or raw
logs. Any diagnostic excerpt must be allowlisted, redacted and size-limited.

## Diagnostic encryption specification (not implemented)

Keep license signing and support encryption keys/purposes entirely separate.
Issuer holds Ed25519 signing private key; application has trusted verification
public keys. Service separately holds diagnostic X25519 decryption private keys;
application has a versioned trusted diagnostic encryption public-key ring. No
production private key ships. Both public-key rings need authenticated updates,
rotation overlap, offline-staleness handling and distinct key identifiers.

Use an established HPKE implementation of
[RFC 9180](https://www.rfc-editor.org/rfc/rfc9180.html) base mode with
DHKEM(X25519, HKDF-SHA256), HKDF-SHA256 and ChaCha20Poly1305 (suite IDs 0x0020,
0x0001, 0x0003), subject to dependency and platform review. Do not build HPKE or
custom key-combination primitives from raw operations. Existing PyCA usage in the
license PoC is not evidence of an HPKE implementation. Select a maintained library
with RFC test vectors, strict decoding, suitable license and actual Windows/musl
wheels before implementation; no dependency is added at this checkpoint.

Proposed bounded envelope: exact version/suite/recipient-key-ID, encapsulated
public key and ciphertext fields, canonical encodings and size caps (at most
96 KiB total). Authenticate canonical public header as associated data; use a
fixed support-specific context string. Encryption uses fresh encapsulation per
package from the library. Reject duplicates, unsupported suite/version, excessive
size, unknown key, truncated/tampered ciphertext and wrong recipient uniformly.
Encryption authenticates ciphertext integrity, **not customer identity**: anyone
with the public key can submit a package. Rate/size controls remain issuer-side.
No sender authentication or signing-key reuse. HPKE base-mode recipient compromise
can expose recorded packages for that key; do not claim forward secrecy against
that compromise. Test RFC vectors, round trips, wrong key, header/ciphertext
tampering, bounds, rotation and fully offline execution with synthetic identities.

## Email, local handling and privacy

`LICENSE_SUPPORT_RECIPIENT` is an unset configuration placeholder, not a fabricated
address. Disable addressed-mail preparation with an explanation until configured;
package download remains available. Validate the configured address and encode
subject/body safely. Never silently send email or upload. An encrypted attachment
does not encrypt the email recipient, subject or body: avoid sensitive license
details there; explain this to the customer.

Standard `mailto:` cannot reliably attach files. Always offer encrypted-package
download plus a short prepared mail body and manual attachment instructions.
Windows may optionally use supported native mail APIs (for example Simple MAPI)
with an explicit compose dialog, capability detection and manual fallback; not
all default clients support it. Synology/browser deployments cannot attach a
server file to arbitrary local mail clients. Desktop/mobile Web Share file support
may help but needs capability detection, user action and tested fallback; no
universal preattachment promise. Do not invoke shell-built commands with user data.

Minimize plaintext lifetime in memory, avoid debug/error payload logging, create
encrypted output with safe filenames and restrictive local permissions. Prefer
direct streaming/download without retained server copies; purge temporary files
on success, cancellation and recovery. Explain that customer downloads/mail copies
remain until manually deleted and issuer access/retention requires policy. Explicit
consent, lawful contact handling and retention/deletion policy need owner/legal
approval. Do not promise secure erasure on SSDs or synced folders.

## Concrete future work package proposal: APP-LIC-01

Separate authorization required; this label is a proposal, not a new binding
requirement or completed WP. Dependencies: DEC-23 remaining policy approvals,
shared portability contracts, D-10 legal authority and final artifact closure.

1. Finalize production schema/version mapping and trusted key procedures; build
   issuer register/CLI with durable issue/transfer/recovery and synthetic tests.
   Production accepts only explicitly approved commercial schemas; research v1
   trial/term/feature examples are not an automatic backwards-compatibility grant.
2. Add shared pure verifier/status API, stable configuration identity and atomic
   import/backup adapters for Windows/server. No mutation of historical outputs.
3. Add reviewed German activation/support interfaces and HPKE packaging, subject
   to library, privacy and platform acceptance. No automatic transmission.
4. Implement only separately approved restricted-operation policy. Preserve
   startup, DB recovery, RAW protection, supported data export/backup/restore.
5. Test major upgrades, perpetual long-term use, desktop/server counts, clients,
   same-install restore, hardware transfer, stale revocations, key compromise,
   missing/invalid files, diagnostics and offline recovery with synthetic inputs.
6. Reconcile actual Windows/Alpine crypto/native notices, run focused checks and
   combined mandatory checks, independent changed-scope review, existing sharded
   exact-head PR CI and post-merge Main CI under Codex. NAS/installer/release and
   production deployment remain separately authorized acceptance gates.

Indicative additional effort: issuer/register/transfer 4–7 days; identity/import
and shared status 3–5; two-platform UI/support/HPKE 5–9; recovery/platform/security
verification 4–7, excluding legal/owner decisions and release hardware lead time.
Maintain key procedures, artifact notices and support tooling every release.
Remaining owner decisions: transfer accounting scope, invalid-license function
policy/grace, support recipient, privacy/retention, key operations, legal terms,
prices/copyright and artifact signing. No new commercial restriction is inferred.
