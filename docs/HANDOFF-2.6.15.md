# Handoff: what is left after 2.6.14, and the principle that governs it

Written 20 December, on his words as main passed them on. Read this before touching any screen.

## The principle, and it comes before any item below

**Any screen that asks him to make a decision he does not know how to make is broken.**

He opened Plan and found the year not set, the month theme not set, the topics unpicked and the week
unset, and said he does not understand a thing: he can fill it in mechanically, but he does not know
how to decide what goes in it. He said the same about the rest: Record, Judgment and Readings should
update themselves from his browser and his accounts instead of asking him to type numbers; Market
should be daily and need nothing from him; Strategy is once.

So the shape of every screen is:

- **Rook decides**, and states in one line what it decided and why.
- **He approves or changes it.** He is never handed an empty field and asked to invent the value.
- Where the tool cannot know, it says what it would need and offers the one step that gets it, rather
  than a blank box with a label on it.

## The next body of work: Plan

Not started. Plan currently asks for the year, the month theme, the topics and the week as four
separate empty decisions. Under the principle above, Plan proposes all four from what it already
holds - the pillars and topics from his kit, the month topic from the brief, the week from the stage
and the numbers - prints one line of reasoning per proposal with its source, and gives him approve and
change on each. Nothing is empty on arrival, and nothing is decided without him.

## What 2.6.15 carries (commit 00a726e, WIP on 2b4c054)

- Item 5, paste markers: `MARK_ID` reads every id shape the tables write. Proven in
  `tests/py/test_paste_check.py`.
- Item 7, second person: `role_block()`/`piece_block()` address the model as "you" and name the
  person the work is for. Proven across 87 tables in `tests/py/test_layer_role.py`.
- Item 4, the no-number notice: `NO_NUMBER_LINE`, `absence_notice()`, printed by `content_spec()` and
  read by `brand_check()`, which still refuses an unexplained omission. Proven in
  `tests/py/test_gate_copy_pass.py`.
- Item 6, the copy path can reach a pass: `gate_report()` takes colours, the report page and his
  confirmations; the picture rules are not applicable to a copy-only piece. Proven in
  `tests/py/test_gate_copy_pass.py` and `tests/py/test_gate_inputs.py`.
- The core half of item 2: `/api/piece` accepts a piece logged against the labelled examples and
  records which list the pillar came from.

**Red, and known:** `test_ask_decision`, `test_english`, `test_gate_and_backup`, `test_layer_prompts`,
`test_layer_states`, `test_piece_memory` still assert the third-person wording this build changed, and
`tools/english-inventory.json` needs the new Arabic strings labelled.

## Still to do, one line each

- **Item 1, empty install to an opened piece:** the shipped examples as a pickable working set -
  example rows and a ready flag in `core/aims.py`, `core/start_flow.py` `steps()`/`begin()`, the
  passthrough in `/api/start`, and the notice plus an enabled Start button in `ui/app.js`. Proof: a
  `fixture-empty` UI test that opens a piece and writes a post.
- **Item 2, Log it refuses without an owner pillar:** `screenPiece()`'s `ownerPillars` and the second
  `piecePillars` gate must offer the labelled examples. Proof: log one sample piece from empty and read
  it in Gate, Record, Judgment and Review.
- **Item 3, Today stale after saving numbers:** `await loadBriefSet()` in the `screenReadings()` save
  handler and in `answerDecision()`. Proof: a UI test where a new brief appears immediately.
- **Item 8, plain Egyptian titles:** `seed/pillar_titles.json` keyed by the existing ids, applied on
  read in `core/pillars.py` so an already-loaded kit shows the new wording, and the label order in
  `start_flow._label` so the chips show the Arabic. Proof: a py test over every id plus a UI check.
- **Item 9, one way in:** a single New piece action on Today and in the top bar, with the Piece screen
  showing only the four questions then the layers until the piece is open. Proof: a UI test that the
  other cards stay hidden until then.
- **The nav bar:** `html,body{height:100%}` to `min-height:100%` in `ui/app.css`, plus an Electron
  scroll test that the header stays at the top.
- **Housekeeping:** `VERSION` and `package.json` to 2.6.15, the charter entry for the five decisions
  changed here, and the six red tests above.
