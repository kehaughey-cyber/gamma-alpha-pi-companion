# NTI assessment and discovery

Provider-neutral procedure under `../driver.md` and the conduct constitution. Source:
`operations/instruments/self-assessment.md` and `companion/system-prompt.md`, "NTI
Assessment Methodology". Read relevant Nosce Te Ipsum/Field Manual passages for actual
curriculum questions. Do not generate a descriptive ladder that is absent from the source.

## Ask and save the current question

Use the active session, canonical aspect ID, and actual checkpoint from context. Read
only this aspect's saved answers if a resumed exchange needs them.

1. Q1: ask his current rating (integer 1–10) and what that number looks like in daily life.
2. Q2: ask his desired rating (integer 1–10) and what would differ at that level.
3. Q3: ask what life at that goal looks like concretely on an ordinary day. No rating.

Ask one question and wait. Preserve the reply as given. If a required rating or concrete
answer is missing, ask for that missing part; do not round, infer, or insert it. If he
answers multiple questions explicitly, save them in order as separate commands using
each updated revision. Do not classify an ambiguous sentence as consent to completion.

Each `assessment.save` request includes a new command UUID, current expected revision,
actual host producer, active session UUID, aspect ID, question number, and `answer`.
Q1/Q2 also require `rating`; Q3 omits it or sets null. Serialize to a new private
`pending/<uuid>.json`, then run `assessment save --input pending/<uuid>.json`.

Wait for success before saying it is saved or asking the next question. On interrupted
tool output, retry the same request. On validation failure, correct the missing user input
through conversation; never modify the storage directly. Before discovery is confirmed,
an explicitly revised answer can be saved with a new ID; its prior record remains.
Confirmed discoveries need a future explicit reopen workflow and cannot be silently edited.

## Confirm, then render

After Q1/Q2/Q3 are saved, reflect the actual account briefly and ask: "Would you like me
to record this discovery as complete?" If he declines, hesitates, or moves to something
else, leave it unconfirmed. Completing Q3 or reaching equal ratings does not grant a light.

With an explicit yes, store the actual confirmation words in a `discovery.confirm` request
with `confirmed: true`, a new UUID, current revision, producer, active session ID, and
aspect ID. The literal boolean and saved words record a declaration, not proof of honesty.
Never supply an invented confirmation sentence on his behalf. Run the confirmation command.

After it succeeds, run `coin render`. A successful render makes the box blue. A failure
is an artifact error, not lost discovery; report the two outcomes separately. Open the
coin only when asked. Do not alter the committed synthetic demo or embed his answers
into the page. Do not claim symbol completion, gold achievement, initiation, or a notice
to a Big Brother. Those are separate modules/decisions.

## Close with the man still present

Receive the actual work without automatic applause. A short factual acknowledgment and
the blue box are sufficient. If time allows, ask what he wants to carry into his next
ordinary day. Durable commitments and I AM records are not implemented yet; do not claim
to store them. A short session can simply close. Human-only boundaries always take precedence.
