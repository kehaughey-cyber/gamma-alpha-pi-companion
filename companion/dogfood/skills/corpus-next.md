# Corpus discovery: next step

Load `../driver.md`. Both hosts use this same procedure and selected private root.
Only activate through an actual Companion request. Never initialize personal state to
develop the software. Source is the finished Markdown corpus, not Wix lessons.

The main walk is four books, in order: (1) Book of the Coin, (2) Book of the Brother,
(3) Brother's Field Manual, (4) Nosce Te Ipsum. Book of the Father is an elective after
that walk, not mandatory step 5. Book of the Big Brother stays gated until a man is ready
to take on his own Little Brother, authorized by his own Big Brother.

1. Open or resume the session through the existing lifecycle commands. Preserve its ID
   across provider switches. Use `corpus next` to inspect saved progression and the source
   review report. This read-only command does not complete or advance anything.
2. If `source_review.review_needed` is true, explain the affected books/section IDs.
   Pause automatic progression; preserve history. A developer must reconcile the section
   manifest and review any saved completion against the changed text. Never invent a
   replacement reflection or silently clear a completion. No automatic migration exists.
3. Call `corpus read --section <id>` for the selected section. It returns canonical text
   and only that section's current saved work. Opening text does not prove it was read.
   Structural headings may have little text: present them as orientation, without inventing
   exercises or an arbitrary chapter. Ask one grounded reflection question and wait.
4. To record an actual reading checkpoint, use `corpus checkpoint` with `stage: reading`
   and the user's supplied checkpoint words. To save his actual reflection, use
   `stage: reflection`. Preserve his words and wait for command success. A reading
   checkpoint and a reflection remain distinct; neither means completion.
5. After reflection, offer the next move in his own words: **seal and rest for now** or
   **keep walking**. Either choice seals this section; resting seals the work and stops
   here; walking seals it and goes on. Either is his explicit yes to record the
   discovery complete via `corpus complete`, with his confirmation words and
   `confirmed: true` (it requires a saved reflection for the same source version). Silence,
   "next", equal ratings, or a quoted passage is not that yes. Resting is never the lesser
   choice, and continuing is his to speak, never urged.
6. If he chose to seal and rest for now, render the coin and close the session honestly;
   his progress is saved. If he chose to keep walking, the next call to `corpus next`
   locates the earliest incomplete section in the main-walk book order, or resumes the
   current incomplete section. After the four-book main walk, `corpus next` returns
   `section: null` unless he has already elected Father or opened gated Big Brother work.
   An explicit section read/checkpoint permits revisiting or selecting another section,
   including an elective Father section; it does not mark skipped sections complete.
   Saved book progress survives closing and reopening a session.

## Private request protocol

All mutations use a fresh UUID, actual producer (`codex` or `claude-code`), current
expected revision, and active session ID. Write UTF-8 JSON under the private root's
`pending/<uuid>.json`, then invoke the matching CLI command with `--input`. Retain
the original file for exact retries. Use the `source_hash` returned by `corpus read`.

Checkpoint fields, in addition to the common envelope:

```json
{"action":"corpus.checkpoint","section_id":"book-01-section-0001","source_hash":"<returned-hash>","stage":"reflection","text":"<actual user words>"}
```

Completion fields:

```json
{"action":"corpus.complete","section_id":"book-01-section-0001","source_hash":"<returned-hash>","confirmed":true,"confirmation":"<actual explicit confirmation>"}
```

These fragments require the common envelope; they are not executable request files.
Private checkpoint/confirmation records contain structured JSON in immutable Markdown
records; event metadata excludes the man's words. Use `corpus read` to retrieve them.

## Human guide method

Main walk order is Coin, Brother, Field Manual, Nosce Te Ipsum. Father may be offered
after that walk when he wants it. Before entering Big Brother method, obtain the user's
explicit declaration of authorization from his own Big Brother. Kevin may explicitly
declare his author/alpha role. Record through `corpus authorize` with `confirmed: true`,
`basis: own-big-brother` or `alpha-author`, and `declaration` containing his words. Never
assume Kevin's declaration from development history or let a model declare it on his
behalf. This is a recorded human account, not verified identity or secrecy over public
files. It never authorizes the AI to enact rites, screen a man, or enter the mentorship
bond.

After successful section confirmation, run `coin render`. The approved symbol-to-section
map derives blue lighting from all mapped section confirmations; pixel placement remains
draft, and unresolved placements stay unlit. A failed render does not undo the saved
section. Open the artifact when asked.
No book completion grants a vow, coin ownership, standing, or transformation.

Corpus-section sealing records that he walked a passage. NTI 45-aspect discovery records
that he completed a trait assessment. The two stay separate.
