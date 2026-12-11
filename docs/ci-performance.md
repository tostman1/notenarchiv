# CI performance and verification evidence

## Consolidated baseline

The [consolidation candidate](https://github.com/tostman1/notenarchiv/actions/runs/48476196485)
at `9473e2aa4755d89e627002a09534271b35d5724d` provides the comparison baseline.
Its standard Linux job ran 2,978 passing Python cases and skipped 33 platform
cases. The separate invocation in that job ran all 39 browser cases on Linux.
The resulting Main `d5e231db8b4fad91057e32d54c51cad50dd21d51` has the same
Git tree and passed [its exact post-merge run](https://github.com/tostman1/notenarchiv/actions/runs/48483311706).
An ordinary local collection produced 3,011 unique case IDs in 235 modules.
The previous candidate collected 3,010. The extra case protects the query
budget for numbered-import evidence capture. Two collection-time UUID parameter
IDs were normalized for the comparison. Their input values and assertions remain.

| Completed CI evidence | Foundation job | Python step | Browser step |
| --- | ---: | ---: | ---: |
| Main `48343492784` | 34:14 | 30:55 | historical range below |
| Prior `48332206877` | about 52.1 min | 48:05 | historical range below |
| Prior `48328252815` | about 49.8 min | 45:16 | historical range below |
| Prior `48299192768` | 52:38 | 48:52 | historical range below |
| Editor PR `48410200500` | 39:57 | 35:56 | 3:34 |
| Consolidation PR `48476196485` | 54:56 | 50:23 | 4:22 |
| Consolidated Main `48483311706` | 49:33 | 45:23 | 3:59 |

The four initial browser steps took 3:09–4:11. On the consolidated run,
Windows took 1:41, Container 10:37, and change classification 0:04. Their run
overlaps the Foundation path. Summing actual job runtimes gives 67:18 of
runner time based on job timestamps, before GitHub billing rounding.
The second baseline, the exact Main run, used 59:28 of runner time.
Lock verification, locked sync and dependency audit each took about one second
on the observed run. Ruff and the Django checks made up only a few seconds.

For module attribution, correlate timestamped pytest progress from that run
with the unsharded local collection. Count each displayed pass/skip marker and
aggregate repeated module lines. The counts matched every one of the 3,011
IDs by module. The 3,016.2 seconds attributed to Python include pytest fixture
work. Terminal line buffering, especially module transitions, makes this a
module estimate with no claim to per-operation elapsed time.

| Slow Python modules | Seconds attributed |
| --- | ---: |
| Backup | 330.3 |
| Generation publication | 306.3 |
| Print publication | 221.5 |
| Indexing | 217.2 |
| Archive publication | 189.8 |
| Excerpt publication | 154.7 |
| CLEAN restoration | 95.9 |

The slowest browser modules by the same progress method were review (44.4 s),
enhancement (42.8 s), and batch review (25.0 s). Setup, browser initialization,
worker, render, SQLite and filesystem activity are included where they are
exercised. A single combined timing cannot attribute separate costs to these
operations. Local pytest duration samples include separate setup and call
phases. Shared WSL CPU and I/O make their absolute timings unsuitable as a
GitHub-runner speed comparison.

A bounded Linux profile used existing real backup, generation publication
and PDF geometry cases in a separate synthetic installation. All three passed
in 44.78 s. Backup and generation setup took 18.69 s and 19.30 s respectively.
Two real SQLite migrations through the Django command took 26.25 s combined,
including interpreter startup and database creation. Six one-shot worker
lifecycles took 9.86 s combined, including startup, work and shutdown. Eight
other application command subprocesses took 6.94 s. Three isolated PDF
parser/render operations took 0.96 s and their scratch reads and writes took
about 0.001 s. Parent process creation totaled 0.011 s across 19 launches.
For the small backup, profiled filesystem copying took 0.189 s and SQLite
backup itself took 0.065 s. These nested timings show setup dominates this
sample. The measured synthetic files do not establish costs on the NAS or on
large real scores.

## Alternatives and test integrity

Greedy assignment by the measured full module times predicts slowest Python
shards of 25:08 with two runners, 16:45 with three and 12:34 with four, before
setup and scheduling. A 20-entry timing table and a fallback proportional to
the number of cases in each unmeasured module predict roughly 17:15 for three.
Every new module participates automatically, with repeatable name-based ties.
The model uses whole modules and existing fixture and test order within each
runner. Three runners limit additional checkouts and dependencies while leaving
the measured Container job below the predicted Python critical path. Additional
browser parallelism removes up to the observed 4:22 from a serial path. Runner
times and queueing are measured separately in delivery.

The suite uses transactional SQLite, actual migrations and immutable-history
guards, process-published files, synthetic archive roots, and job locks. The
evaluation keeps these fixtures and behaviors. Independent GitHub Linux jobs
provide separate machines, checkouts, databases and scratch directories. Local
pilot processes use distinct Linux checkouts, test profiles and base temp paths.
The lockfile contains no pytest-xdist. The evaluation does not introduce it,
modify production application code, or remove or weaken product assertions.

## Local isolation and failure detection

The three-process Ubuntu 24.04 pilot assigned the 235 modules using the full
measured timing table. Its three independent collections reconciled exactly to
the 3,011 ordinary case IDs, including case-sensitive comparisons and the two
normalized UUID IDs. Results totaled 2,978 passed and 33 platform skips.

| Pilot shard | Passed | Platform skips | pytest time |
| --- | ---: | ---: | ---: |
| 1 | 1,013 | 6 | 27:36.60 |
| 2 | 978 | 24 | 27:41.81 |
| 3 | 987 | 3 | 27:58.18 |

Pilot wall time was 28:07, measured from the parallel collection/test launch.
Fixture setup for several archive, backup, print and excerpt cases reached
roughly 22–25 s in the pilot. The 125-edition test took 110.8 s in its call.
The reviewed fallback timing table keeps the assignment logic compact. A
separate dry run of the actual selection hook accepts only the union of the
ordinary collection. Case order is retained within each selected module.

The reviewed candidate adds 22 CI-contract cases. Ordinary collection and the
real selection hook agree on 3,033 unique IDs (1,067, 936 and 1,030) with the
two pre-existing randomized parameter labels stabilized. Linux focused CI,
waiter, release, and traceability verification passed 134 cases. Ruff and
actionlint passed. The execution proof wrapper recorded all 39 actual Linux
browser cases in 8:37.76 in the shared local environment. The browser review
case took 193.62 s in this local run; earlier GitHub module timing was 44.4 s.
That difference is recorded as environment-sensitive timing. The pilot and
local contract tests observed zero product failures. Earlier documented
Windows symlink privilege and local SQLite environment limitations still apply.

Positive and negative controls used separate synthetic roots. A true assertion
failure, setup-only execution in either Python or browser pytest, a missing
artifact, a removed test ID, a stale attempt and non-success upstream job states
all blocked aggregation. The original reviewer found stale attempt reuse and
the missing test-body check in the draft. The independent re-review cleared both
after the attempt binding, ordinary manifest and execution phase checks were added.

The aggregate keeps the required name `Foundation (ruff + pytest)`. It accepts
only a successful independent browser/checks job and successful matrix, plus
all of their artifacts for the same checkout, source SHA, run and attempt.
PR sandboxes verify that the tested GitHub merge commit contains the exact
approved PR head as its second parent. Release and Main use their checked-out
SHA. Existing Windows, Container, release, and docs-only conditions still apply.
Use a full rerun if a partial job retry cannot supply all fresh evidence.

## Hosted comparison and integration

[PR #143](https://github.com/tostman1/notenarchiv/pull/143) passed the independent
source review and all exact-head checks in
[run 48490476134](https://github.com/tostman1/notenarchiv/actions/runs/48490476134)
at `f963bf39ee6cea148028250d488e4f1c4c70cea9`. The aggregate confirmed 3,033 Python
IDs and 39 browser cases on its exact source. The Python split passed 1,063,
928 and 1,009 cases, with 4, 8 and 21 platform skips respectively. The 22 new
cases cover the CI contract. No product case was removed. The browser job also
passed all 39 cases. The final focused branch selection passed 149 tests on
both Windows and Linux. Actionlint validated CI and release YAML.

| Hosted workflow | First job start to last finish | Total job time |
| --- | ---: | ---: |
| Consolidation PR baseline | 54:56 | 67:18 |
| Consolidated Main baseline | 49:33 | 59:28 |
| Optimized PR exact head | 18:57 | 71:05 |
| Optimized Main exact commit | 18:51 | 66:22 |

The optimized PR took 19:00 from workflow creation to the final job completion.
Its Python steps took 17:05, 16:09 and 18:37, with a 2:28 spread. The browser
step took 3:20 and ordinary collection 0:04. The aggregate job took 0:08.
Container took 12:53 versus 10:37 on the consolidation PR and 8:27 on the
consolidated Main. That independent job contributed to the runner-time
difference. Total job time is summed from runner timestamps. Repo-wide parallel
capacity, runner queues and billed usage can vary. The critical-path improvement
supports the measured increase of 3:47 for the PR comparison and 6:54 for the
Main comparison. Both comparisons preserve the prior product coverage.

The reviewed PR merged as `4fe804583e6d3cd0c0abe4807ca2e5f525074304` with an
identical Git tree. Its [exact Main run 48494151124](https://github.com/tostman1/notenarchiv/actions/runs/48494151124)
passed every required check and independently confirmed the full 3,033-case
Python collection plus 39 browser cases. From workflow creation to the final job
completion it took 18:54. The 18:51 comparable job window is 62% below the
49:33 baseline Main window. The 18:57 PR window is 66% below the 54:56 baseline PR window.

Use the existing `--durations` output to refresh weights if recurring CI results
show material imbalance. Keep setup and real publication evidence in the suite.
The sample indicates substantial migration and process setup cost but supplies
no evidence that sharing mutable fixtures would preserve isolation. Further
fixture reuse, xdist and redundancy removal were deferred in this milestone.
