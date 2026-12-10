# Standard checks and deterministic CI waiting

Parallel synthetic test runs must not share mutable roots or preview locks. Set
`NOTENARCHIV_TEST_RUN_ID` to a unique ASCII alphanumeric/hyphen/underscore identifier
(maximum 80 characters) before invoking pytest. `tests.settings` uses
`.dev/<identifier>` for the synthetic local profile; the default remains
`.dev/pytest`. This test-only selector does not enable managed Windows publication
or change production security settings. PowerShell example:
`$env:NOTENARCHIV_TEST_RUN_ID='wp62-delta'; uv run pytest tests/test_score_review.py`.

Reference for the exact commands, timing defaults, exit codes, and diagnostics
used by the workflow in [PROCESS.md](PROCESS.md). The waiter is
`scripts/wait_for_ci.py`: read-only, deterministic, no LLM dependency, and bound
to an exact commit SHA. It never merges, modifies, reruns, cancels, or otherwise
changes GitHub resources.

## Running the waiter

Run through `uv` so the interpreter is pinned and no system Python is required:

```sh
# Pull request checks, bound to the exact pushed head commit.
uv run python scripts/wait_for_ci.py --mode pr --pr 42 --sha "$(git rev-parse HEAD)"

# A specific Actions run (post-merge main CI, release pipeline), bound to its SHA.
uv run python scripts/wait_for_ci.py --mode run --run-id 123456789 --sha <EXPECTED_SHA>
```

`--repo owner/name` defaults to the `origin` git remote. The waiter writes one
compact JSON line to stdout and a result file under the git-ignored
`.dev/ci-wait/` directory (e.g. `.dev/ci-wait/pr-42.json`), so a backgrounded
invocation can be re-read after it exits without polling. Override with
`--result-file`; suppress the file with `--no-result-file`.

On a failed run, retrieve only the failed job/step (see
[PROCESS.md](PROCESS.md), *Efficient failure diagnostics*); do not download all
logs and do not re-download the same logs.

## Defaults

| Parameter | Flag | Default |
| --- | --- | --- |
| Initial wait after push/trigger | `--initial-delay` | 90 s (30 s is enough to make a run discoverable; the waiter also treats 404 as pending) |
| Normal polling interval | `--interval` | 60 s |
| Long-running polling interval | `--long-interval` | 120 s (used after `--long-after`) |
| Switch to long interval | `--long-after` | 600 s elapsed |
| Maximum wait duration | `--max-duration` | 3600 s (60 min) |
| Transient network failures | `--transient-retries` | 3, exponential backoff from `--interval` |
| Required checks (both modes) | `--required` | `Foundation (ruff + pytest)` and `Container (amd64 + security + synthetic smoke)`; repeatable additions cannot remove these gates |

The waiter handles all delays internally. One waiting period is one invocation;
never split it into repeated short LLM-driven polls.

PR mode permits missing/skipped Container only after independently verifying the
workflow's direct base/head Git diff using locally available exact commit objects,
the existing `ci_changes.docs_only` allowlist, and a successful `changes` job.
Unavailable or invalid classification evidence requires full scope. Run mode
always requires full scope and validates individual jobs, not just the aggregate
conclusion. Incomplete responses (including more than 100 checks/jobs), ambiguous
duplicate names, and invalid SHA evidence fail closed with exit 6; the waiter
does not infer success from truncated pages or fetch missing Git objects.

For shared-runtime and platform changes, add
`--required "Windows (shared runtime)"` to the exact-SHA waiter command so that
the Windows job is explicitly required alongside Foundation and Container.

## Foundation test evidence

CI runs the complete Linux Python collection in three independent jobs. The
browser job runs the ordinary unsharded collection, all real browser cases,
lint, Django checks, migration drift and the locked dependency audit. The
required `Foundation (ruff + pytest)` check validates the full execution against
the ordinary collection. Evidence binds to the checked-out Git tree, source
SHA, workflow run and attempt. The SHA-bound waiter command remains the same.

A failed-jobs-only retry can leave required evidence from the previous attempt.
The aggregate fails closed in that case. Use a full workflow rerun on the same
candidate when a rerun is justified by diagnostics. A waiter timeout alone does
not justify restarting successful or still-running work.

See [CI performance and verification evidence](ci-performance.md) for profiling,
isolation, negative-control results and maintenance considerations.

## Tool timeout and background waiting

The shell tool timeout must exceed the wait. If the available tool cannot
execute a sufficiently long blocking operation, run the waiter as a supported
deterministic background process, which writes its terminal state to the result
file; do not replace the limitation with repeated short LLM polling. Verify the
process finished before reading the result. If no reliable wait mechanism exists
at all, checkpoint and stop instead of polling manually.

## Exit codes

| Code | Result | Meaning |
| --- | --- | --- |
| 0 | `success` | All required checks succeeded on the exact bound SHA |
| 1 | `failed` | A required/observed check failed |
| 2 | `cancelled` | The run/check was cancelled |
| 3 | `timeout` | Max duration reached; not terminal — **not a success** |
| 4 | `rate_limited` | GitHub rate limit prevented completion within the budget — **not a success** |
| 5 | `unavailable` | API/network unavailable after bounded retries — **not a success** |
| 6 | `mismatch` | SHA mismatch or a required check is missing/skipped — insufficient verification |
| 64 | usage | Argument/repo resolution error |

Only `success` on the exact bound SHA is an acceptable verification. Missing,
skipped, incomplete, stale, or foreign-SHA checks are never success.

## Rate-limit handling

GitHub REST rate limits (403/429 with `X-RateLimit-*`/`Retry-After`) are handled
deterministically inside the waiter: honor `Retry-After` (HTTP-date or seconds)
and `X-RateLimit-Reset`, wait until the permitted retry time, stop with a clear
`rate_limited` checkpoint if that exceeds the wait budget, and make no extra
requests to probe whether a limit reset. Do not treat these as interchangeable
with GitHub GraphQL/secondary limits, LLM provider request or token limits, or
tool execution timeouts. For LLM provider rate limits: stop unnecessary model
interaction, do not retry the same request, preserve the checkpoint, resume when
available, and never claim a fixed delay guarantees recovery.

## Local standard checks

The synthetic shared-runtime proof is `uv run pytest tests/test_portable_runtime.py`.
It runs `scripts/portable_runtime_smoke.py` in a fresh interpreter with a 60-second
timeout, from a foreign working directory and with conflicting inherited
application settings. The tool only uses an owned temporary installation and
emits compact JSON. It exercises migrations, single-instance locking, actual
loopback authentication/CSRF, managed worker shutdown and isolated SQLite restore.
It is not a production HTTP server, desktop launcher, archive-backend test or
complete archive backup/restore acceptance. Windows and Linux CI both run it.

For requirements/roadmap changes, run
`uv run python scripts/check_requirements.py` and
`uv run pytest tests/test_requirements_traceability.py`.
The bounded structural checker reports compact JSON for duplicate/missing source
aliases, canonical IDs, WPs, headings and evidence paths. It does not judge
semantic coverage or certify that a planned acceptance test passed. Reuse
unchanged software verification for documentation consolidation; required
exact-SHA CI classification and integration gates still apply.

During a development batch, run targeted tests and relevant lint, formatting,
migration and consistency checks, commit checkpoints and continue. Do not repeat
full regression/Actions for each small commit. At the combined integration
boundary, run required combined local verification once using these commands
(record unavailable local tooling or environment failures honestly):

```sh
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv run python manage.py check --settings tests.settings
uv run python manage.py makemigrations --check --dry-run --settings tests.settings
uv run pytest browser/   # browser acceptance, separate invocation
```

CI then repeats the Foundation checks plus the full container, security, and
synthetic-acceptance scope unless the change is classified docs-only by
`scripts/ci_changes.py` (only `docs/PROGRESS.md` and `tests/TRACEABILITY.md`
qualify). Do not weaken or skip a required check to save time.

Current `.github/workflows/ci.yml` triggers Main pushes, pull-request events and
reusable calls. Feature-branch pushes without an open PR provide remote development
checkpoints without Actions; draft PR updates still trigger CI. Such checkpoints
are explicitly unverified by full CI. Push/open or update one PR when the cohesive
batch is ready; the final candidate requires the full exact-SHA gate and exact
post-merge Main verification. No skip-CI marker is needed or allowed as integration
evidence. See DEC-17 and [PROCESS.md](PROCESS.md).

## Compact success evidence

Report: run id, run URL, verified commit SHA, workflow/check name, final
conclusion, and a relevant test summary only when necessary. Do not reproduce
large unchanged logs or code in reports.
