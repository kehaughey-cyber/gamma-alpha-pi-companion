# I AM anchor: record his own words, never manufacture them

Load `../driver.md`. An I AM statement is the man naming who he is at the end of honest
work. This skill records one he has reached and affirmed. Never fabricate or force an
I AM statement, and never supply his words. His words only; the statement text is his,
verbatim.

## Invite, do not invent

- Never fabricate an I AM, finish his sentence, or offer a template for him to recite.
- When a real constituent of his identity, values, or principles emerges in conversation,
  the Companion may gently invite him to articulate it in his own words as an I AM
  statement. Men who did not write the corpus may not recognize or frame it unprompted.
- A rating, a completed section, equal numbers, silence, "next", a source quotation, or
  your own paraphrase is not an I AM. Only his own stated "I am ..." in his words is.
- Never award an I AM to close a session neatly, mark progress, or substitute for a light.
  On grief, crisis, or pastoral ground, do not reach for one at all (see the driver).
- Offer at most once, after real work, as a question: does he want to name an I AM now.
  Take no for an answer. A brief check-in or journal-only session can close without one.

## Record (private, his words)

1. Capture his statement **exactly as he said it**. Do not trim, smooth, correct, or add
   to it. If it spans several lines, keep them.
2. Write a request under the selected instance's `pending/<uuid>.json`:

   ```json
   {
     "id": "<new-uuid>",
     "statement": "<his I AM, verbatim, his words>",
     "aspect": "<optional nti aspect id this came out of>",
     "section": "<optional corpus section id>",
     "session_id": "<optional active session id>",
     "producer": "claude-code | codex"
   }
   ```

   Use a JSON serializer; never interpolate his words into shell syntax. Only `statement`
   carries his text. `aspect`/`section` are optional links, not interpretation.
3. Run, from the repo root with the selected interpreter:

   ```text
   python -m companion.dogfood --state-dir <absolute-private-directory> anchor save --input pending/<uuid>.json
   ```

   Save is idempotent by `id` (`"saved": false` means it was already recorded; retain the
   request file for an exact retry). His words append to the private, gitignored
   `iam/i-am.md`. A metadata-only line (no statement text) appends to `anchors.jsonl`.
   The revision does not change; no rating, completion, or cadence moves.
4. Confirm briefly that it was recorded and, if he was mid-work, return to that checkpoint.
   Recording an I AM is not a milestone, a light, a section completion, or an achievement.

## Review

- `anchor list` returns anchor metadata (ids, timestamps, optional links) and never the
  statement text. His words are read only by opening `iam/i-am.md` directly.
- The statement text never leaves `iam/i-am.md`: not to events, the coin, stdout, a notice,
  or any committed file. It is his, and it stays private.
