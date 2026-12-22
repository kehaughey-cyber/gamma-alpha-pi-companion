# Sessions and NTI commands

Step 2.1 provides deterministic tools for both AI hosts. Guided conversational activation
is implemented in step 2.3; see `driver.md`, `adapters/`, and `ACCEPTANCE.md`. Live provider
acceptance remains pending. The coin renderer is step 2.2. No real personal session was opened
as part of implementation or testing.

## Invocation and private input

Use the working Python interpreter described in README. Select the same absolute private
directory in both hosts using `--state-dir` or `GAP_STATE_DIR`. Initialize it explicitly
when ready using the storage guide. Mutation commands read UTF-8 JSON files beneath that
instance's `pending/` directory:

```powershell
& $gapPython -m companion.dogfood --state-dir $gapAlpha session open --input pending/open.json
& $gapPython -m companion.dogfood --state-dir $gapAlpha session resume --input pending/resume.json
& $gapPython -m companion.dogfood --state-dir $gapAlpha assessment save --input pending/q1.json
& $gapPython -m companion.dogfood --state-dir $gapAlpha discovery confirm --input pending/confirm.json
& $gapPython -m companion.dogfood --state-dir $gapAlpha session close --input pending/close.json
```

The paths above are relative to the selected private instance, not the checkout or current
terminal directory. Inputs outside `pending/`, absolute inputs, non-JSON inputs, duplicate
JSON keys, and mismatched actions are rejected. `schemas/command.schema.json` specifies
all accepted fields. Personal text never goes into shell arguments.

Each new action needs a canonical UUID `command_id` and the current `expected_revision`
from the prior successful response or storage `status`. If a response is interrupted,
retry the exact same JSON file. Changing producer, answer, or any other field under the
same command ID is an error. For a deliberate revised action, create a new command ID
and use the latest revision. Stale requests fail before changing anything.

The examples below contain synthetic text and placeholder IDs; replace placeholders
with actual generated UUIDs and returned revisions/session IDs. They are not valid input
until those fields have been populated.

## Open and resume

`pending/open.json`:

```json
{
  "action": "session.open",
  "command_id": "<new-command-uuid>",
  "expected_revision": 0,
  "producer": "claude-code",
  "time_budget_minutes": 15,
  "focus_aspect_id": "nti-01"
}
```

`producer` is `claude-code`, `codex`, or `manual`. The store records its own observed UTC
timestamp and source versions. The first `session_open` creates a stable session UUID.
An existing session must be resumed or explicitly closed; a new open cannot overwrite it.

`pending/resume.json` for a switch to Codex:

```json
{
  "action": "session.resume",
  "command_id": "<new-command-uuid>",
  "expected_revision": 2,
  "producer": "codex",
  "session_id": "<existing-session-uuid>"
}
```

Resume preserves the logical session ID, opening timestamp, saved answer references,
and question checkpoint. It records `session_resume`, not another `session_open`.
The producer changes as an observed tool origin, not as authentication of the user.

Focus may be omitted/null on open. The first saved aspect then binds the focus. To switch
aspects during the same session, provide `focus_aspect_id` explicitly on resume; null
clears it. Saved work on the previous aspect remains. Step 3.1 adds corpus section commands (`PROGRESSION.md`). Resume without an explicit
aspect change preserves an active corpus section checkpoint; explicit aspect selection
switches the session focus while retaining saved book progression.

## Save Q1 through Q5 independently

For every aspect, the authoritative sequence follows Nosce Te Ipsum: present the 1-to-10
ladder, then current state, desired state, life at the goal, what closes the distance
(the five levers), and one concrete next action. The aspect names come from
`operations/instruments/self-assessment.md`; `catalog` lists their stable IDs.
`catalog --aspect nti-01` returns that trait's ladder.

`pending/q1.json`:

```json
{
  "action": "assessment.save",
  "command_id": "<new-command-uuid>",
  "expected_revision": 1,
  "producer": "claude-code",
  "session_id": "<active-session-uuid>",
  "aspect_id": "nti-01",
  "question": 1,
  "rating": 4,
  "answer": "Synthetic example: what my current state actually looks like."
}
```

Q2 uses `question: 2`, an integer desired rating, and the user's explanation of the goal.
Q3 uses `question: 3` and the user's concrete life-at-goal text; omit `rating` or set it
to null. Q4 uses `question: 4` and his words on what closes the distance. Q5 uses
`question: 5` and one concrete next action. Ratings for Q1/Q2 must be integers 1-10;
booleans, floats, and blank answers fail. The tool requires preceding questions before a
later answer can be saved.

Each answer is saved independently. Reopening the process and resuming the session reads
the first missing question. Before discovery confirmation, an earlier answer can be revised
with a new command ID; its previous Markdown record is retained. The user can review all
current answers before confirming. Already confirmed aspects reject edits until an explicit
reopen/amendment workflow is designed; the tool does not silently revoke progress.

Default command responses contain IDs, revisions, next question, confirmation state, and
record references. They do not repeat answer text. To intentionally retrieve personal answers:

```powershell
& $gapPython -m companion.dogfood --state-dir $gapAlpha assessment read --aspect nti-01
```

That operation returns the current Q1 through Q5 words and ratings. It is an explicit disclosure
to the calling AI session. CLI JSON escapes Unicode safely; parsing JSON recovers the
original text regardless of Windows console codepage.

## Confirm discovery separately

After all five answers have been saved, discovery is still unconfirmed. A complete
assessment or equal current/desired ratings do not complete discovery or achievement.

`pending/confirm.json`:

```json
{
  "action": "discovery.confirm",
  "command_id": "<new-command-uuid>",
  "expected_revision": 4,
  "producer": "codex",
  "session_id": "<active-session-uuid>",
  "aspect_id": "nti-01",
  "confirmed": true,
  "confirmation": "Synthetic example: I confirm I have completed this discovery work."
}
```

Only the literal boolean true plus nonblank user confirmation text is accepted. The tool
records the declaration; it cannot establish who actually spoke it or judge its honesty.
The shared driver must obtain Kevin's actual confirmation and must never invent words
or submit confirmation merely because the answers look complete.

A successful confirmation creates one `discovery_completed` event and a separate private
confirmation record. It does not set achievement, change the user's journey stage, grant
initiation, or establish coin ownership. Blue rendering consumes that discovery flag in
step 2.2. Milestone inbox delivery arrives in step 5.1.

## Close faithfully

`pending/close.json`:

```json
{
  "action": "session.close",
  "command_id": "<new-command-uuid>",
  "expected_revision": 5,
  "producer": "codex",
  "session_id": "<active-session-uuid>",
  "outcome": "interrupted"
}
```

`outcome` is `completed` or `interrupted`. Both close the session while preserving saved
assessment work. The event's `sanitized_category` records `session_completed` or
`session_interrupted` using the existing v1.0 metadata contract. A crash without close
leaves an active session available to resume; no completion is fabricated from elapsed
time. A later new session on a partially answered aspect finds its first missing question.
Finishing a session does not imply completing discovery.

## Retry and recovery semantics

The storage layer retains a canonical private copy of every mutation request as an
immutable record in the same transaction. New actions are built and committed under
one writer lock. An exact retry compares stored input and returns the original result
without re-running the builder, changing timestamps, or duplicating records/events.
Schema versions remain v1.0; this adds a command-input schema and command implementation,
not a state-format migration.

The response distinguishes `saved_revision` (the original command's result) from
`revision` (current instance state). After a later provider/session action, retrying an
old request shows the current checkpoint rather than presenting an old question as current.
`command_session_id` identifies the session affected by the original action;
`active_session_id` identifies the current session and may differ.

Runtime 0.2.0 stamps new events with fingerprints of the shared driver/behavior/adapter
files and the complete corpus source bundle plus journey/instrument references. The
runtime 0.1.0 content hash covered only the aspect instrument, and its prompt label was
`unimplemented`; old records keep those values. Hashing installed files does not prove
that a provider loaded or followed them. The data schema remains 1.0 with no migration.

If derived files failed after the history committed, retrying the same request repairs
them without another event. Incomplete history tails still need the explicit recovery
procedure in `STORAGE.md`. These operations do not bypass the storage lock or stale-revision
protection. Recorded provider handoff tests use producer IDs and fresh local Store instances;
real conversational testing in both hosts remains a step 2.3 acceptance task.
