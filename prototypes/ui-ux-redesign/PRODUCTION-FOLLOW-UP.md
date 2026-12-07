# Production follow-up from the UX review

The reproduction steps below refer to the prototype at `61c5af2`, before
the Track A fixes. Each observation is **confirmed in the prototype only**.
Production branches, databases and environments were outside this review.
Owners below are recommendations for verification against integrated Main
and current package contracts. This record changes no production requirement
or workstream assignment.

| Affected package and contract | Prototype reproduction and observed result | Recommended verification owner and dependency |
| --- | --- | --- |
| WP-20a/20b, AR-12/13; WP-62 score path | Open the two-page `IMG_0421.pdf`, apply the suggested Posaune 1 correction, and mark the document inspected on page 1. Confirmation becomes available without opening page 2. | Production review owner for general ingestion. Track B should verify the score-specific path against the same revision and explicit-human-review contract. Track C only needs to check that a changed watched source generates a new pending version and makes no inspection claim (WP-59, AR-24). Page-level confirmations are a prototype UX choice. |
| WP-12 and WP-33b/c, UI-04, CAT-01, AS-03 | Edit synthetic member Marlene Mayer. Select C bass clef, then change between Posaune 1 and Posaune 2. The dialog selected B treble clef while C remained compatible. | Production membership/matrix owner. Verify both direct and batch forms. Keep existing saved project assignments independent of master-data changes (PR-04). |
| WP-62 and WP-37b, PR-05, EX-08/09 | In the conductor project prepare an A4-scaled output, then reopen preparation via the Partituren tab. The draft returns to original format. | Track B for conductor preparation. Coordinate with the shared generation owner on which changes invalidate acknowledgement, while preserving historical snapshots. |
| WP-33a/d and WP-37b/c, AS-02, EX-08 | In Jahreskonzert, choose all participants in preflight, then open correction. The matrix starts at the first person group. Recovering a missing Posaune 2 part for Blaue Stunde · Satz 3 opens the work with Flöte 1 selected. A work row in the open-only matrix can display only green cells when the missing person is in another group. | Production matrix and preflight owners. Agree on stable slot and participant identifiers for correction links. The WP-62 score-return path is an interaction reference. |
| WP-56 and WP-62, AR-19–21/26, SC-05/06, EX-13 | Split synthetic Alpenfanfare into full score and Flöte 1. Saving reviewed regions creates two downloads, while the combined queue entry has no route to publish either result. | Compound-ingestion owner for publication and provenance. Track B for score classification and consumption of confirmed outputs. Track C owns watched-source intake only. Preserve the byte-identical CLEAN base required by AR-26 and coordinate derivative storage and integrity rules before changing shared models or migrations. |
| WP-37c/WP-45 and WP-62, EX-06/10/14 | Open the historic conductor output, select physical duplex sheet 1, then choose the Alpenfanfare work excerpt. The sheet selector resets while the preview still displays a physical sheet number. | Track B for conductor reprints and replacement compatibility, with the shared print/export owner for terminology and mode selection. Verify both sides and unchanged historical snapshots separately from standalone excerpts. |

No finding from this review is confirmed against production. The review did
not identify a WP-58 physical inventory defect or exercise NAS or printer
acceptance. This file is a handoff reference for triage and does not assign
integration or authorize a production change.
