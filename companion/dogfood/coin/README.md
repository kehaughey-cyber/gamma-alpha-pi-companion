## Verification update, 2026-10-19

Regression passes: 118 run, 117 passed, one Windows real-symlink skip. The scripted
Triangle walkthrough confirms section discovery drives its symbol without lighting NTI.
See `../VERIFICATION.md`. Earlier unverified status notes below are historical.
Kevin approved the symbol-to-section mapping on 2026-10-22. Pixel placement remains draft;
fresh front/back browser visual checks remain pending.

## Current implementation (step 3.2 draft, 2026-10-18)

The renderer now shows both canonical faces with independently addressable simplified
SVG symbol overlays. `../content/symbols.json` is a draft 46-entry source-section map;
`symbols.svg` holds the overlay elements. `symbols-preview.html` shows synthetic Circle,
Triangle and Open Right Hand discovery with one NTI box. No personal progress is shown.

Mapped section confirmations derive symbol status independently of NTI. Source drift
or stale saved section versions suppress symbol lighting. Mapping approval is true as of
2026-10-22; required draft or unresolved placements still block full glow.
Generation succeeded; automated regression and browser/semantic acceptance remain pending.
The following step 2.2 notes describe the earlier front/box slice; their statements that
symbol rendering is absent are superseded by this status. Gold and wallpaper remain deferred.

# Living coin v0: aspect discovery

Step 2.2 renders the canonical coin face in neutral metal and overlays recorded NTI
discovery in GAP blue `#4A73E8`. The base is the existing `brand/assets/coin-front.png`,
embedded in the artifact so it opens offline. The original asset is unchanged. Detailed
symbol illumination is still step 3.2; using the existing face does not create or claim
a new independently addressable symbol renderer.

## Open the synthetic preview

`coin.html` in this directory is a committed synthetic demonstration with one aspect lit.
It contains no person's state. Open it in a browser; the source template is `template.html`.
The 45-aspect list supports keyboard navigation and links back to the corresponding box.

Development zero/one/all-box previews and browser screenshots are generated under the
ignored `../test-output/coin-previews/`. They are synthetic, not user milestones.

## Render and open personal state

After an instance is initialized and discovery actually recorded through the NTI commands:

```powershell
& $gapPython -m companion.dogfood --state-dir $gapAlpha coin render
& $gapPython -m companion.dogfood --state-dir $gapAlpha coin open
```

The variables and interpreter setup are documented in the parent README. Output always
goes to `coin.html` inside the selected private root. The CLI does not accept an arbitrary
public output path. Rendering holds the writer lock across reading, view repair, and
artifact replacement; it does not create a formation event or advance the state revision.
`coin open` opens the last artifact in the default browser and fails clearly if none exists.

This is a static HTML snapshot. Re-render after actual progress, then reload or reopen the
page. The revision and UTC render timestamp identify which state it displays. Installing
OS wallpaper, automatic background refresh, and browser journal writes require later
integration. No model API call or service is required to display the snapshot.

## Geometry and stable mappings

`geometry.json` preserves 50 slots at 7.2 degrees, clockwise from north. Five are obscured,
leaving exactly 45 unique aspect mappings. The v0 positions are calibrated against the
canonical 870×842 front image, centered at `(432, 421)`, with an overlay radius of 296–314.
The source image hash blocks silent use of changed artwork without geometry review.

| Region | Visible slot indices (zero-based) | Aspect IDs |
|---|---|---|
| Love, bottom | 18–32 | nti-01 through nti-15 |
| Strength, left | 34–49, excluding 44 | nti-16 through nti-30 |
| Vision, right | 1–16, excluding 6 | nti-31 through nti-45 |

Obscured indices: 0 (north triangle apex), 6 (sun/compass overlay), 17 (right triangle
corner), 33 (left triangle corner), 44 (stars/compass overlay). Every aspect remains
independently addressable by permanent ID. This is a visually aligned v0 mapping, not a
claim that pixel placement is final. Kevin approved the symbol-to-section mapping on
2026-10-22; placement geometry remains draft. The overlay is circular; detailed artwork production remains separate.

## State meaning and privacy

Blue requires a saved discovery confirmation. Numeric ratings alone never light a box.
All 45 boxes lit means all NTI aspects have recorded discovery, not that all symbolic
discovery or transformation is complete. Full-discovery glow stays absent while required
symbol placements remain draft or unresolved. Gold achievement rendering remains deferred.

`project_state()` uses an explicit allowlist: aspect IDs, discovery/achievement flags,
revision, render timestamp, and symbol mapping status. It excludes names,
ratings, answers, record references, goals, fears, journals, and provider identifiers.
The current renderer ignores achievement flags visually. Personal output stays private
even though the data is minimized.

The HTML uses inline CSS/SVG, a data-URI image, and non-executable escaped JSON. It has
no executable scripts, CDN, network fetch, external font, or `file://` JSON loading.
A restrictive content policy blocks network loads and script execution. User text never
becomes markup; serialization escapes script-closing sequences. Reduced-motion styles,
accessible SVG description, semantic meters, visible focus, and a text status list are
included.

## Verification

Eleven renderer tests cover geometry/IDs, zero/one/all boxes, confirmed versus unconfirmed
answers, privacy exclusion, JSON/label injection, offline markup, timestamps, source-image
change detection, browser-open routing, and an actual synthetic command-to-render sequence.
Full regression: 85 tests ran, 84 passed, one existing Windows symlink test skipped.

Browser review in Edge checked the zero-, one-, and all-box views at desktop size. Each
had 45 list rows/boxes, the expected lit count, no horizontal overflow, and zero HTTP(S)
requests. Keyboard list-to-box navigation and reduced-motion behavior passed. An actual
390×844 mobile viewport measured 390px document width and a 346px coin with no horizontal
overflow; its screenshot was visually inspected. Default-browser launch is routed through
the standard library and mocked in unit tests; the visual review used isolated Edge.

Kevin’s symbol corrections are applied: 10 items excluded from illumination, NTI controls
the box ring, front details and scripture locations mapped. Reading chapters remain intact.
The updated placement preview is synthetic; pixel placement visual approval remains pending.
