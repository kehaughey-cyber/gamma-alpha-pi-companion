# Session handoff: close a stretch and carry the thread to the next session

Load `../driver.md`. A walk runs across many sessions. Durable state (progression,
reflections, I AM) persists; what does not survive is the conversational thread. This
skill writes the private resume digest that carries it, and the next-session launch
prompt. See `../SESSION-HANDOFF.md` for the stretch sizing and the full rationale.

## When to hand off

- At **~50% of the context window**, or at a natural corpus boundary, whichever comes
  first. The back half is headroom; a man in the valley needs many words. Never squeeze
  quality to fit "one more section." Synthesis drifts (hyperbolic, reductionist) as the
  window fills — hand off before that, not after.
- Also hand off whenever he chooses to pause. Pausing is never lesser; do not pressure.

## Close procedure (end of a stretch)

1. Save the current reflection and seal only the sections he explicitly confirmed. Do not
   seal to tidy the close.
2. If a seal occurred, run `coin render`.
3. Write the resume digest. Build a private `pending/<uuid>.json` from **his own words and
   the saved state** — never invented thread content:

   ```json
   {
     "id": "<new-uuid>",
     "provider": "claude-code | codex",
     "stance": "<his journey stance, his language, e.g. author not experiencer>",
     "live_threads": ["<the open thread, his words>", "..."],
     "core_values": ["<his core values, his words>"],
     "next_steps": ["<his stated next step or commitment>"],
     "cautions": ["<a boundary or caution to watch, e.g. a topic he opens or no one does>"],
     "note": "<optional: where he is right now, his language>"
   }
   ```

   Only `stance`, `live_threads`, `next_steps`, or `note` need be present. `operating_rules`
   defaults to the carried set; override only if the walk genuinely established a new one.
   Then run:

   ```text
   python -m companion.dogfood --state-dir <absolute-private-directory> handoff write --input pending/<uuid>.json
   ```

   The command stamps the checkpoint facts (next section, seals, discoveries, anchors,
   stance) from saved state, so resume always relocates him correctly. It writes
   `handoff/latest.md` and a dated copy to the private state dir — never the repo — and
   returns a `launch_prompt`.
4. `session close` with `completed` (he finished the chosen work) or `interrupted` (stopping
   mid-work). The close does not complete an aspect.
5. Give him the returned `launch_prompt` as the next-session opener.

## Resume procedure (start of the next session)

1. Load the adapter and driver as normal.
2. Read `handoff/latest.md` first (the private thread), then `corpus next` and open
   `iam/i-am.md` for the saved checkpoint. `handoff status` returns the checkpoint metadata
   without printing the thread text.
3. Resume at the next section as the **same stance**, one question at a time. Do not re-ask
   saved answers or re-award a discovery. Carry the operating rules and the open cautions
   forward exactly.

## Boundaries

The digest is private and personal; it never enters the repo, events, the coin, or any
committed file. Writing it is not a milestone and moves no rating, completion, or cadence.
Never fabricate a thread, a value, or a stance he did not express; the checkpoint facts
come from saved state, the thread from his words.
