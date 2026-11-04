# Cadence read: watch movement, never judge the man

Load `../driver.md`. This is a read-only report over the event log. It answers one
question the system is allowed to ask: **is he still moving.** It never judges whether
he is honest, set, worthy, or ready — the gates are self-enforcing and no tool adjudicates
a man's soul (see `CLAUDE.md`). The read reports scheduling facts; a human decides what,
if anything, to do with them.

## Run it

```text
python -m companion.dogfood --state-dir <absolute-private-directory> cadence read
```

It returns, from event metadata and anchor/handoff timestamps only (never his words):

- `last_contact` — when he was last present, and days since.
- `appearances` — how often he shows up, and the typical gap between showings.
- `movement` — sections sealed, discoveries, I AM anchors, and when work last landed.
- `current_section` and `days_on_current_section` — where the walk sits now.
- `active_session` — whether a session was left open and has gone stale.
- `flags` — e.g. `no_contact_11d`, `on_section_16d_without_seal`, `session_left_open`.
  Thresholds are tunable heuristics, not limits he has failed.
- `summary` — the same facts in plain language.

## What it is for, and what it is not

- **For:** noticing drift — a long silence, a stall on one section, a session left open —
  so the walk can be gently continued or a human can consider reaching back. Reaching back
  is the human relationship in the Field Manual; this read only informs it.
- **Not for:** scoring him, ranking honesty, deciding readiness, or awarding or withholding
  anything. A gap is a scheduling fact, not a verdict on his character. Do not narrate a
  flag as a failing, a diagnosis, or hidden insight about him.
- The read changes no state: no rating, completion, cadence record, revision, or coin moves.

## Acting on it in a session

If a flag shows drift, you may gently note where the walk left off and offer to continue —
no pressure, pausing is never lesser. On grief or crisis, the care boundary takes precedence
over any cadence nudge. Never use a stall to manufacture urgency or to push a man forward.
