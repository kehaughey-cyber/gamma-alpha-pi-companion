# NTI assessment and discovery

Provider-neutral procedure under `../driver.md` and the conduct constitution. Source:
`corpus/nosce-te-ipsum/nosce-te-ipsum.md`, `operations/instruments/self-assessment.md`,
and `companion/system-prompt.md`, "NTI Assessment Methodology". Read the trait's corpus
section and present its real 1-to-10 ladder. Do not invent a ladder.

## Ask and save the current question

Use the active session, canonical aspect ID, and actual checkpoint from context. Read
only this aspect's saved answers if a resumed exchange needs them. Load the ladder with
`python -m companion.dogfood catalog --aspect <nti-id>` or from the corpus section.

Hold the work to the three questions Nosce Te Ipsum returns to: What do I serve? Who am I?
What do I want?

1. Present the trait's ten-point scale. Ask him to read it, then give Q1: his current
   rating (integer 1-10) and what that number looks like in daily life.
2. Q2: his desired rating (integer 1-10) and what would be different at that level.
3. Q3: visualization. What would this look like? Ask what life at that goal looks like
   concretely on an ordinary day. No rating.
4. Q4: what closes the distance. Invite the five levers from Nosce Te Ipsum: what has to
   grow in his character, what skill he has to build, what tool he needs in his hand,
   what has to become habit, and who has to stand beside him. Some traits pull on all
   five. Some need only one. His words.
5. Q5: one concrete next action. The thing he will do next to move this forward.

Ask one question and wait. Preserve the reply as given. If a required rating or concrete
answer is missing, ask for that missing part; do not round, infer, or insert it. If he
answers multiple questions explicitly, save them in order as separate commands using
each updated revision. Do not classify an ambiguous sentence as consent to completion.

Each `assessment.save` request includes a new command UUID, current expected revision,
actual host producer, active session UUID, aspect ID, question number, and `answer`.
Q1/Q2 also require `rating`; Q3/Q4/Q5 omit it or set null. Serialize to a new private
`pending/<uuid>.json`, then run `assessment save --input pending/<uuid>.json`.

Wait for success before saying it is saved or asking the next question. On interrupted
tool output, retry the same request. On validation failure, correct the missing user input
through conversation; never modify the storage directly. Before discovery is confirmed,
an explicitly revised answer can be saved with a new ID; its prior record remains.
Confirmed discoveries need a future explicit reopen workflow and cannot be silently edited.

If one domain is where the real distance sits, start there. Do not force all forty-five
at once, and do not require foundational sub-components before later ones.

## Confirm, then render

After Q1 through Q5 are saved, reflect the actual account briefly and ask: "Would you like me
to record this discovery as complete?" If he declines, hesitates, or moves to something
else, leave it unconfirmed. Completing Q5 or reaching equal ratings does not grant a light.

With an explicit yes, store the actual confirmation words in a `discovery.confirm` request
with `confirmed: true`, a new UUID, current revision, producer, active session ID, and
aspect ID. The literal boolean and saved words record a declaration, not proof of honesty.
Never supply an invented confirmation sentence on his behalf. Run the confirmation command.

After it succeeds, run `coin render`. A successful render makes the box blue. A failure
is an artifact error, not lost discovery; report the two outcomes separately. Open the
coin only when asked. Do not alter the committed synthetic demo or embed his answers
into the page. Do not claim symbol completion, gold achievement, initiation, or a notice
to a Big Brother. Those are separate modules/decisions.

Corpus-section sealing and NTI 45-aspect discovery are separate records. Sealing a
Nosce Te Ipsum section records that he walked that passage. Lighting an aspect box records
that he completed that trait's assessment. One does not stand in for the other.

## Close with the man still present

Receive the actual work without automatic applause. A short factual acknowledgment and
the blue box are sufficient. If time allows, ask what he wants to carry into his next
ordinary day. Durable commitments are not implemented yet; do not claim to store them.
An I AM he reaches in his own words may be recorded through `skills/iam-anchor.md`.
A short session can simply close. Human-only boundaries always take precedence.
