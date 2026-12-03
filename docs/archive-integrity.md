# Published-file integrity checks

The authenticated indexing page offers an explicit full-hash check of published
CLEAN and PROCESSED files. The CLI equivalent is:

```text
uv run python manage.py check_archive_integrity [--folder Selected]
```

An empty folder selects the published archive; a nonempty folder selects exactly
that source folder, not its descendants. Up to 10,000 files are allowed per job.
Duplicate queued/running selections reuse the existing job. The single worker
streams every byte through the existing handle-validated reader, with the PDF
size cap (at most 100 MiB), a per-read deadline and cooperative cancellation.
Neither filename, mtime nor matching size substitutes for a hash comparison.

Results are local, durable per-file revision receipts: verified, missing, changed
bytes, unsafe/unreadable, or stale metadata. Metadata results use the worker lease
fence; interrupted work can resume without repeating completed revision checks.
The authenticated job page summarizes the latest completed check per file,
including partial results after cancellation. Earlier revision receipts remain
in history; they neither inflate file counts nor truncate later failures from
the summary. Results describe the check time, not perpetual availability.

This check is read-only: it does not repair files, rewrite RAW/CLEAN/PROCESSED,
change availability or approval, replace assignments, or delete historical
references. A byte mismatch requires investigation; existing explicit restoration
and review workflows remain separate. This is byte verification, not PDF musical
correctness or the separate relational `check_content_integrity` report.

Synthetic tests exercise real bounded byte reads, same-size corruption, durable
retry, stale metadata, cancellation, authentication/CSRF and read-only status.
Native NAS and Windows writable acceptance remain separately authorized gates.
