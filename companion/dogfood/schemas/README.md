# Alpha data contracts v1.0

Step 1.2 defines contracts and in-memory validation. Step 1.3 implements storage, locking,
durable writes, and recovery; see `../STORAGE.md`. Imports create no personal files.

## Catalog authority

`../content/aspects.json` contains exactly the 45 numbered labels, subjects, and tenets
from `operations/instruments/self-assessment.md`, which follows the Nosce Te Ipsum corpus
headings. Permanent IDs `nti-01` through `nti-45` follow the original numbering. Older
instrument labels remain as aliases. The 1-to-10 ladders live in `../content/ladders.json`
and are checked against `corpus/nosce-te-ipsum/nosce-te-ipsum.md`.
The source SHA-256 hashes UTF-8 text with BOM removed and CRLF/CR normalized to LF, so
Git checkout line endings cannot create a false content change. Actual content changes
require review of the catalog and source hash together. Never renumber IDs after an edit.

## Contract files

- `state.schema.json`: private snapshot, active-session checkpoints, 45 segment records,
  user-declared journey context, section/symbol completions, goals, commitments, and
  relative Markdown record descriptors. All text answers live in private record files.
- `transaction.schema.json`: durable-envelope contract, with command UUID, expected
  revision, sequence, producer/session provenance, events, new private Markdown content,
  and the complete state after the operation. The full snapshot is intentional for
  straightforward deterministic recovery at alpha scale; transactions are private.
- `projection.schema.json`: strict variants for metadata events, a minimal coin view,
  and inbox notices. No journal text or arbitrary payload fields are permitted. These
  remain private operational projections, not anonymous contribution exports.
- `command.schema.json`: strict action-specific private requests for session lifecycle,
  assessment saves, and explicit discovery confirmation. See `../SESSIONS.md` for use.

`models.py` validates the checked-in schemas with a limited standard-library walker.
Only the keywords used by these contracts are supported; unknown keywords fail closed.
It also enforces cross-field invariants that JSON Schema alone cannot express here:
canonical aspect IDs, record reference integrity, ratings with answer references,
completion requirements, transaction revisions, provenance, and duplicate identifiers.

## Meaning and privacy

Ratings are null or integers 1–10; booleans and floating-point ratings are rejected.
Q1 through Q5 references can be saved incrementally. Completed discovery requires all five
answers and a confirmation record. Legacy discoveries confirmed with only Q1/Q2/Q3 remain
readable. Achievement requires its own separate confirmation;
equal current/desired ratings never confer it. Validation checks records and workflow,
not whether the user's answer is true. The command/driver layers must obtain the actual
user confirmation; the model validator cannot authenticate a conversation.

Record descriptors use relative `records/*.md` or `journal/*.md` paths. Storage must
add resolved-path/symlink containment and Windows path checks before writing. Structural
validation cannot prove a referenced file already exists or prevent concurrent writes.
Metadata strings/IDs are not an anonymization guarantee. Shareable exports are a later
allowlist/review step. Neither catalog listing nor `new_state()` writes personal data.

Timestamps use UTC `Z` strings with second or microsecond precision. Profiles retain a
display timezone; converting that timezone and verifying host timezone data belongs to
the runtime. UUIDs must use their canonical lowercase hyphenated representation.

## Evolution

Readers accept exact version `1.0`; both unknown major and minor versions fail clearly.
The initial schemas reserve the implemented alpha concepts without arbitrary extension
bags. Later modules needing additional fields must explicitly revise the contract and
provide backed-up, repeatable migration and rollback behavior before touching real state.
Migrations never change aspect IDs or silently reinterpret old answers. No migrations
are implemented in this step. Provider changes do not require state conversion.

Run contract acceptance from the repository root:

```powershell
python -m unittest companion.dogfood.tests.test_catalog -v
python -m companion.dogfood catalog
```

If the Windows `python` alias is unavailable, use the verified interpreter path recorded
in the parent README. All acceptance inputs are synthetic and remain in memory.
