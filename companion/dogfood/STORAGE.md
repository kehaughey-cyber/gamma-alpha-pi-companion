# Local storage and recovery

These commands work from the repository root in either AI environment. Use a working
Python 3.11+ interpreter; the parent README records the verified bundled interpreter.
Storage summaries print IDs, counts, and revisions, not personal answers.

## Select and initialize an instance

Selection order is `--state-dir`, then `GAP_STATE_DIR`, then the ignored default
`companion/dogfood/state/`. Explicit empty or relative configuration fails. An external
path also needs permission from the AI host; selecting a directory grants no access.

The following examples use `$gapPython` as defined in README and a private path chosen
by Kevin. They are instructions, not a record that his instance has been initialized.

```powershell
$gapAlpha = 'C:\Users\Dad\GAP-Private\alpha'
& $gapPython -m companion.dogfood --state-dir $gapAlpha init
& $gapPython -m companion.dogfood --state-dir $gapAlpha status
& $gapPython -m companion.dogfood --state-dir $gapAlpha doctor
```

Initialization creates 45 untouched aspects, an immutable revision-zero `genesis.json`,
an empty transaction history, and rebuildable views. Repeating init retains the same
instance. No journey stage or answer is inferred. `status` repairs lagging views under
the writer lock; `doctor` inspects without repairing. Exit codes: 0 healthy/success,
1 diagnostic attention needed, 2 operation failed. JSON output is suitable for either AI.

## What is authoritative

`genesis.json` and complete newline-terminated transactions in `transactions.jsonl`
define the instance. A transaction includes the resulting state and new Markdown record
content. Its command UUID is the retry key; an exact retry has no duplicate effect.
Reuse of the same command ID for different content is an error. Expected revision checks
reject edits prepared against an older state.

Step 2.1 adds `execute_request`: it retains a canonical private copy of the input in the
same transaction and performs request comparison/build/commit under a single writer lock.
An exact command-file retry returns the original result without re-running the builder.
See `SESSIONS.md` for these commands; raw `Store.commit` remains available to internal
code that already supplies an exact transaction.

The runtime flushes and fsyncs each transaction append before reporting success, then
atomically replaces derived files using temporary files on the same filesystem.
Already identical files are left untouched. During step 2.3 regression, Windows denied
two replacements of unchanged views. The implementation now avoids those unnecessary
rewrites and retries Windows replacement errors 5/32/33 at most four times after the
initial attempt (25/50/100/200ms delays). Persistent or unclassified errors still fail;
no lock is stolen and no history append is repeated by this replacement retry.
`state.json`, `events.jsonl`, and Markdown records can be rebuilt from committed history.
Snapshot lag after a failed replacement is repaired on reopen. A valid snapshot ahead of
the history, a missing established log, or mixed instance IDs stops the operation rather
than silently discarding recorded work. Unknown schema versions require explicit migration
or restore. Filesystem/hardware failures and cloud synchronization still require backups;
fsync/replace does not guarantee a multi-file power-loss transaction on every filesystem.

Markdown record descriptors are immutable. Corrections append new records and preserve
the prior content. The inbox files are empty placeholders in this step; actual milestone
delivery and inbox replay logic arrive in step 5.1. No notice delivery is claimed yet.

## Recover a failed operation

For lagging derived files:

```powershell
& $gapPython -m companion.dogfood --state-dir $gapAlpha recover
```

An incomplete last transaction is never silently truncated. Review the diagnostic, then
explicitly preserve the partial bytes and remove them from the active history:

```powershell
& $gapPython -m companion.dogfood --state-dir $gapAlpha recover --discard-tail
```

The result identifies the preserved private `backups/incomplete-tail-*.bin` file. This
does not discard malformed complete lines, bypass schema errors, or repair a missing
established log. Restore from a verified backup when history itself is lost or corrupted.
An initialization interrupted between genesis creation and the empty initial log can be
finished by `recover` only when no snapshot or Markdown record directory exists.

## Writer locks

`.writer.lock` records local process/host ownership and a token. All runtime reads that
repair views and all mutations use this lock. A second Claude/Codex process fails clearly.
No process automatically steals a stale lock. `doctor` reports whether the owner is still
alive; permission uncertainty is treated conservatively.

After the original local process has ended, use the exact token reported by doctor:

```powershell
& $gapPython -m companion.dogfood --state-dir $gapAlpha recover --release-lock '<token>'
& $gapPython -m companion.dogfood --state-dir $gapAlpha recover
```

An alive, foreign-host, unidentified, or mismatched owner is not released. A lock damaged
before its ownership metadata was fully written needs manual inspection; automatic
release deliberately cannot prove ownership in that case. This lock coordinates processes
on one machine. Do not concurrently run an instance from multiple OneDrive-synced devices;
it is not a distributed/cloud lock or a defense against a malicious same-user process.

## Backup and restore

```powershell
& $gapPython -m companion.dogfood --state-dir $gapAlpha backup
```

The returned relative `backups/backup-*.zip` contains instance files and a SHA-256 manifest.
Backup excludes the active lock, nested backups, and temporary replacement files. It
includes private text and therefore stays private. Checksums detect corruption; they do
not authenticate the source or encrypt the archive. Future reports/feedback under the
root are included. Extra backup copies outside this directory are Kevin's choice.

Prefer restoring into an empty, separate private directory for inspection:

```powershell
& $gapPython -m companion.dogfood restore --from 'C:\Users\Dad\GAP-Private\alpha\backups\backup-<id>.zip' --to 'C:\Users\Dad\GAP-Private\inspection'
& $gapPython -m companion.dogfood --state-dir 'C:\Users\Dad\GAP-Private\inspection' status
```

Restore validates checksums, member paths, schema versions, and the entire committed
history against the backed-up snapshot before writing target data. Relative paths,
traversal, Windows reserved names, duplicate/case-colliding members, and lock/backup
control paths are rejected.

Replacing the selected live instance requires `--replace-live`; it first creates a
private backup of the current valid instance:

```powershell
& $gapPython -m companion.dogfood --state-dir $gapAlpha restore --from 'C:\Users\Dad\GAP-Private\alpha\backups\backup-<id>.zip' --replace-live
```

Restore stages `restore-pending.zip` before replacing files. If interrupted, ordinary
operations stop until explicitly resumed:

```powershell
& $gapPython -m companion.dogfood --state-dir $gapAlpha recover --finish-restore
```

Live restore overlays backed-up files and rebuilds indexed state. It retains extra local
files rather than deleting them, including records created after the selected backup.
Those extra files are not active state. Existing backups remain. If the current instance
is already corrupt and cannot be backed up, restore to a separate empty directory instead.

## Verification evidence

Storage tests use synthetic instances only. They exercise separate-process lock
exclusion, stale revisions, retry idempotency, snapshot replacement failure after commit,
private-record reconstruction, incomplete-tail preservation, malformed committed history,
missing/shortened logs, future versions, invalid configuration, path guards, backup
checksum/semantic validation, live pre-backup, and resumable interrupted restore.

Combined contracts/storage run: 56 tests, 55 passed, one real-symlink test skipped due to
Windows permission. A simulated link-guard test passed. Source paths are contained and
symlinks/junctions rejected; adversarial filesystem races and multi-device synchronization
are outside this local alpha's concurrency guarantee.

## Corpus-dependent mutations

Before building a new command, the locked transaction path repairs derived record views
from authoritative history. Corpus completion can then inspect its saved reflection even
after the Markdown view was lost or modified. Tests verify recovery and rejection of a
forged reflection view. This repair does not replay a transaction or bypass confirmation.
