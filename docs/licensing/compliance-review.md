# Independent cumulative compliance review

Date: 2026-12-11. Reviewer: GPT 6.1 Sol.
Branch: `feat/wp51-offline-licensing`.
Comparison base: `63e33907b21f48e101d9d27d2904d5c4a0825529`.

## Scope and conclusion

Verified the worktree root and branch before review. There are no committed
changes since the comparison base; this review covers the current uncommitted
compliance batch: `research/licensing_compliance/check_distribution.py`, its
tests, baseline and README, `docs/licensing/distribution-compliance.md`,
`docs/licensing/THIRD_PARTY_NOTICES.md`, and the extensions to `docs/LICENSES.md`,
`docs/REMAINING_WORK.md` and `docs/PROGRESS.md`.

**Result: C-01 resolved through focused delta review and executable verification;
no unresolved review blockers. No additional legal-claim or research scope blockers
found.** This is not final WP-51 or distribution acceptance.

The notices are prominently marked DRAFT and expressly do not grant an application
license or replace upstream texts/source duties. The inventory separates metadata
from full-text acceptance, wrapper licenses from native/font terms, optional and
build/research inputs from shipped runtime, and historical image evidence from
future artifacts. BusyBox/source availability, native closure, installer notices,
font exceptions and owner/legal decisions remain explicit release gates. No new
production dependencies, enforcement, release or Main integration are claimed.

## Finding C-01 — baseline depends on checkout line endings (medium)

**Original finding (resolved; references below describe the pre-fix version):**

**Evidence:** `check_distribution.py:116` hashes raw `uv.lock` bytes, and
`:278` hashes raw `pyproject.toml` bytes. `baseline_inventory.json:20,25` contains
hashes of this Windows CRLF checkout. Neither file has a pinned `text`/`eol`
attribute; local `core.autocrlf` is `true`. Git's committed versions contain LF.
The HTMX normalization at `check_distribution.py:215-220` does not cover these
other text inputs.

A read-only executable probe compared each local file with `git show HEAD:<path>`
and fed the corresponding LF hashes into `diff_inventories`. Identical committed
content produces these two drift entries:

- `input_hashes.pyproject.toml`: baseline
  `a71e7834eee7dc51444f259a2f49f3ab1dd1f40d46d21d850b7d3f6bdc796598`, LF
  `c5c4da7f8780bed4e9fb86c8adbc7c9b48483611b0644cecff80fa59d38fb2c6`.
- `lock.sha256`: baseline
  `a98226f234035ab1750b4a131683054c5d50b9bcaa6a938043c9da4fa6ee6fc7`, LF
  `91c7f8e427ca2f597fc56e1e8f4ea2cd1ec74c7a5f3fd0f4dc565a5eaa96ea9e`.

**Impact:** an ordinary LF/Linux checkout fails the real-repository anchor test
and reports inventory drift although the dependency/artifact inputs are unchanged.
Current 20-test Windows success does not establish cross-platform reproducibility.

**Action:** define consistent checkout-independent hashing for these text inputs
(and document that distinction from exact artifact bytes), or explicitly pin LF
checkout semantics and regenerate the baseline from those bytes. Add LF/CRLF
mutation coverage for `uv.lock` and `pyproject.toml`, while preserving detection of
substantive content changes. Recheck the baseline and focused tests after correction.

### Verified resolution (2026-12-11)

Focused inspection confirmed `sha256_repository_text` at
`check_distribution.py:63-65` normalizes only CRLF to LF. The root lock hash at
`:121` and Dockerfile/pyproject input hashes at `:283` now use it; exact artifact
hashing remains separate. The regenerated baseline contains the LF hashes recorded
above. README lines 26-33 explicitly distinguish normalized repository-text hashes
from packaged release-artifact hashes.

The three parametrized regressions at `tests/test_inventory_check.py:131-143`
exercise LF and CRLF for each root text input, require check exit 0 in both forms,
and compare complete inventories and rendered reports. Existing substantive-byte
drift tests still pass. Independently reran the focused suite: **23 passed in
43.07 seconds**, including the checked-in baseline anchor. C-01 is closed; no
duplicate cumulative audit or application tests were performed for this correction.

## Verification and limits

- Executed `$env:UV_LINK_MODE='copy'; uv run --locked pytest -q
  research/licensing_compliance/tests`: **20 passed in 29.98 seconds**.
- Read-only inventory build: **19 packages, 193 vendor files; no internal problems**.
- Read-only LF-checkout probe: reproduced C-01 without modifying any input files.
- Root Ruff/requirement/traceability results and previous prototype review are
  supplied evidence, not independently rerun here. The Dec-09 wheel audit was
  reused, not repeated. No application regression investigation was performed;
  its pending outcome remains separate from this review.
- Only this review file was written. No implementation edits, commits, pushes,
  merge, release, enforcement or production dependency changes were performed.
