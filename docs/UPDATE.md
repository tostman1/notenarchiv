# Controlled update and rollback

No automatic NAS update is configured. Use only an owner-approved prerelease
and the immutable GHCR digest in its release evidence. Do not use floating
`latest`, an unverified tag or a candidate's local Docker image ID.

## Choose the active configuration

For the simple installation, maintain the actual Container Manager project file
(normally `docker-compose.yml`, originating from `configuration.yaml`). No `.env`
is needed. Change the single shared `image` digest in `x-runtime`. For the advanced
method change APP_IMAGE in `.env` beside `compose.yaml`. Use one method/project,
not both against the same DATA. Run commands from the active project directory;
add `-f FILE` consistently when its name is not a Compose default.

Published `v0.1.0-preview.1` artifacts remain immutable. New simple-install source
files do not update that image or authorize publishing a further release.

## Update the historical web-only preview

1. Read the release notes and actual schema/storage compatibility statement.
   Download the new installation bundle and digest. Keep the old bundle/digest.
2. Stop the preview web and gateway services and finish any one-shot tools.
   Make and verify the preview restore point in [RESTORE.md](RESTORE.md), including
   the secret and configuration. For a worker-enabled archive installation, use
   the procedure in the following section and a complete [backup](BACKUP.md).
3. Change the shared `image` (simple) or APP_IMAGE (advanced) to the new approved digest. Keep host roots and the secret
   deliberate and unchanged unless a reviewed migration explicitly requires it.
4. Run host validation (`preflight-host.sh --simple UID GID ROOT` as the service
   identity for the standard tree, or the advanced `.env` preflight) and Compose validation and `docker compose pull`. With web stopped,
   run `docker compose --profile tools run --rm migrate` once. Do not run
   migrations through a running web container or delete a live maintenance lock.
5. Recreate with `docker compose up -d --force-recreate web gateway`. In Container
   Manager, use the corresponding project update/recreate operation with the
   reviewed files. Merely restarting does not apply changed environment settings.
6. Verify health, HTTPS login/logout, saved accounts, UI availability and the
   effective Debug/Deploy mode. Keep the verified backup until retention is agreed.

## Source-based synthetic installations with a worker

The published web-only preview uses the command names above. For an isolated
worker-enabled stack, use the actual service names from
`docker compose config --services`. The current Synology test distribution
uses `notenarchiv-test-gateway`, `notenarchiv-test-web`,
`notenarchiv-test-worker` and the one-shot tool `initialize`. Follow its
[test installation guide](../deploy/synology-test/README.de.md) for private
HTTPS and service preparation. The published test image is immutable.

1. Stop the gateway, web and worker gracefully and verify that no maintenance
   tools or external managed-tree writers are active. Reconcile any uncertain
   file effects via the documented recovery before taking the restore point.
2. Capture and verify the full [backup bundle](BACKUP.md) and its independent
   RAW copy. Keep the trusted seal and old image digest together in the private
   operator record. Include generated outputs required for exact recovery.
3. Pull the approved exact image, run `initialize` once with the tools profile
   while services remain stopped, then recreate the web, worker and gateway.
4. Verify web and worker health, authentication, representative pinned historical
   downloads, one newly completed synthetic worker job, and the expected
   managed-root layout. Keep the original backup pending rollback acceptance.
5. To rehearse rollback, stop the new services, preserve their changed roots
   and restore the old bundle into separate roots. Start the matching old image
   on the restored roots and repeat health, login and historical download checks.
   Record any post-backup changes that the old installation will not contain.

## Rollback

A previous image alone is not a rollback if migrations or data layout changed.
Stop the failed/new web service. Preserve the changed state privately. Restore
the complete pre-update DB/secret/config snapshot into new isolated destinations
and use its exact old image digest. Verify the restored project before switching
the private reverse proxy. Do not blindly copy over the existing installation.
Changes after the backup are absent from the restored state; assess that loss
explicitly. Reverse migrations only when that exact downgrade path was tested.

This first preview has no prior production image and no file-publication
workflow. CI proves persistence, migration initialization and isolated restoration;
it does not claim the full two-version/archive-layout WP-49 rehearsal. Repeat
the controlled rehearsal when a second release with schema changes exists.

The source rehearsal in [PROGRESS.md](PROGRESS.md) exercised the earlier and
later integrated schema and archive layouts in separate synthetic WSL roots.
The release rehearsal still requires the approved exact images and the actual
isolated container and operator setup.
