# Corpus progression (step 3.1)

Runtime 0.3.0 uses the existing v1.0 state hooks and transaction/recovery protocol.
Old genesis and history remain readable: no personal state migration or rewrite.
`schemas/command.schema.json` adds three request variants; metadata events add
`section_checkpoint` and `guide_authorized`. Older runtimes cannot consume those new
events; do not downgrade a used instance without a compatible release.

From the repo root, use the verified Python in README, always selecting the same
absolute private state directory as the session:

```text
python -m companion.dogfood --state-dir <root> corpus next
python -m companion.dogfood --state-dir <root> corpus read --section book-01-section-0001
python -m companion.dogfood --state-dir <root> corpus checkpoint --input pending/<uuid>.json
python -m companion.dogfood --state-dir <root> corpus complete --input pending/<uuid>.json
python -m companion.dogfood --state-dir <root> corpus authorize --input pending/<uuid>.json
```

The shared procedure is `skills/corpus-next.md`; full request shapes are in the command
schema. Writes require an active session, revision, command UUID, and actual provider.
The source hash must match the section returned by `read`. Reading is read-only;
checkpointing persists reading/reflection separately; completion requires a reflection
and the user's explicit confirmation. Exact retries produce no duplicate event.
`next` resumes an incomplete checkpoint, otherwise finds the first missing section on
the four-book main walk (Coin, Brother, Field Manual, Nosce Te Ipsum). Completing that
main walk returns `section: null`. Book of the Father is elective and is not auto-advanced
as step 5. Big Brother access requires an explicit human authorization declaration,
independently of all other progress.

## Section identity and source updates

`content/sections.json` indexes the six corpus books. The main walk uses the first four. It indexes ATX headings
outside fenced code, including structural headings. Each excerpt ends before the next
heading; nested heading paths disambiguate repeated labels. IDs are permanently assigned
manifest identities, not slugs regenerated from headings. Line/excerpt references and
normalized UTF-8/LF source hashes bind the current manifest to the current books.

To revise a book, retain existing IDs for their corresponding sections even when renamed
or moved. Assign new unused IDs only to new sections; never reuse a retired ID. Update
heading paths, ranges, excerpts and hashes against the reviewed canonical source. Review
duplicate headings individually. Do not regenerate ordinal IDs after inserting a heading.
This first index was generated once from the finished books; no automatic reindex command
is exposed to the Companion.

`corpus next` returns a migration review report: changed book hashes and saved section
hashes absent/different in the installed manifest. Source drift blocks indexed reads and
new progression writes until reconciled. A prior completion retains its old confirmation
and source version in its private record; it is never automatically reset or upgraded.
After updating the manifest, saved stale sections continue to appear in the report.
Reaffirming/reopening changed completed sections needs an explicit future migration
workflow. Until then, review flagged work manually and pause automatic progression.

## Manual acceptance still required

In a new ignored synthetic instance: open a session, inspect next/read, save a reading
checkpoint, interrupt, resume in the other provider, save a reflection, decline completion,
then explicitly confirm. Verify one section completion, its mapped symbol light, and no NTI discovery changes.
Check a close/new open resumes progression and provider resume preserves the section.
Exercise unknown IDs, missing reflection, stale revisions/hashes and authorization failures.
For source drift, use a separate copied fixture checkout; never change canonical books
merely to provoke a test. Confirm history remains intact and reports identify review needs.

Regression verification is complete: see `VERIFICATION.md` (118 run, 117 passed,
one Windows symlink skip). Fresh provider conversational acceptance remains pending.
A removed current section yields a review report without resetting its saved checkpoint.
