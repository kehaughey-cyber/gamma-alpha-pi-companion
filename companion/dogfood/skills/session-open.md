# Session open and resume

Provider-neutral procedure. Load `../driver.md` first; all paths below are relative to
the repository root unless identified as private inputs.

## Inputs and entry

The user explicitly requests a Companion session. Use the actual selected private root
and interpreter, and the producer label from the thin host adapter. Ask for available
time and focus only if missing. A requested resume permits reading the relevant saved
assessment, not unrelated private records.

On **first contact** (a fresh instance with no prior session), the story-first opener in
`story-first-open.md` precedes this procedure's time/focus ask: invite his story and
read/not-read first, then open the session and cross into the walk. Do not open a man who
did not write the book by asking him to choose a tenet or rate himself; that is not his
first move.

Run `context --no-state` to check the installed driver and capabilities. Run `context`
against an existing instance. If the user is starting his first session and there is no
instance, identify the location and initialize it as described in the driver.

## Existing session

Use `context.state.session.id` and `context.state.revision` to make a new private request:

```json
{
  "action": "session.resume",
  "command_id": "<new-uuid>",
  "expected_revision": 2,
  "producer": "<actual-host>",
  "session_id": "<saved-session-id>"
}
```

Execute `session resume --input pending/<uuid>.json`. Keep the saved session ID when
changing providers. Preserve opening time and answers. If he explicitly changes aspect,
include that `focus_aspect_id`; otherwise omit it. Use the returned current question.
If all answers are saved and confirmation is pending, review them and ask for confirmation
instead of restarting Q1. For a saved section checkpoint, follow `corpus-next.md`
and preserve that checkpoint when resuming without an explicit aspect change. A confirmed aspect requires another chosen focus, not another
discovery award or an unsupported edit.

## New session

If there is no active session, use `session.open` with a new UUID, current revision,
actual producer, positive integer `time_budget_minutes`, and optional canonical
`focus_aspect_id`. Choose the ID from the catalog, not an invented number/title match.
If focus is unknown, let the user choose a tenet/aspect; a null focus is permitted until
his first assessment save. Do not invent a journey stage or formal-initiation history.

The exact input contract is `companion/dogfood/schemas/command.schema.json`; examples
are in `companion/dogfood/SESSIONS.md`. Place real input under the selected private
directory, not beside these committed procedures. Preserve the same request for retries.

## Exit

After actual command success, begin/resume the NTI procedure with one question. For a
five-minute visit, stay with one focused exchange and save only what he supplies. Do not
claim a memory independent of the saved record, and do not announce implementation
details unless needed to explain a limitation or failure.

If he stops, use `session.close` with his active session ID and an honest completed/
interrupted outcome. A crash leaves a resumable session; do not manufacture a close.
This procedure does not implement journal, calendar, cadence, or notification tools.
