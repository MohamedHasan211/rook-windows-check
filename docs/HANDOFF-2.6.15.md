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

## The next body of work: the reader's numbers into the record

He is right that the reader exists and reads, and the gap is the mapping. Today the reader window opens
on its own profile, he signs in himself, `readerReadInner()` in `main.js` reads the page and the post
cards, `core/reader.py read_page()` parses the screens it was taught, and `core/reader.py record()`
writes the result to `reader.json` - its own ledger. Nothing the app decides from reads that ledger:
the two numbers are events of kind `reading` written only by `/api/reading` from the two boxes, and the
per-piece numbers are events of kind `piece_reading` written only by `/api/piece-reading` from the
Judgment form. `piece_readings()`, `last_reading()`, the stage in `state_model()` and `_record_number()`
all read those events and never the reader's ledger.

So the work is: from a read in `reader.json` to the events the app decides from - a post's numbers to
the piece that post is, by its link or its platform id, and the analytics screen to the two numbers on
Readings. Until that exists, he types them.

## After that: Plan

Not started. Plan currently asks for the year, the month theme, the topics and the week as four
separate empty decisions. Under the principle above, Plan proposes all four from what it already
holds - the pillars and topics from his kit, the month topic from the brief, the week from the stage
and the numbers - prints one line of reasoning per proposal with its source, and gives him approve and
change on each. Nothing is empty on arrival, and nothing is decided without him.

## What 2.6.15 carries (commit 00a726e and after, WIP on 2b4c054)

- Items 1, 2 and 3, the way in: a fresh install offers the examples Rook ships with as a pickable
  working set (`core/aims.py` example rows and the ready/example flags, `core/start_flow.py`
  `steps()`/`begin()`, the notice and the enabled Start button in `ui/app.js`), a piece logged against
  those labelled examples is accepted and records `pillar_source`, and Today reads the brief set again
  after the numbers are saved. Proven by two UI tests: "cold start: from an empty install, a piece is
  opened, logged, and read in Gate, Record, Judgment and Review" and "Today: a new brief appears as
  soon as the two numbers are saved".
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

- **Item 8, plain Egyptian titles:** `seed/pillar_titles.json` keyed by the existing ids, applied on
  read in `core/pillars.py` so an already-loaded kit shows the new wording, and the label order in
  `start_flow._label` so the chips show the Arabic. Proof: a py test over every id plus a UI check.
- **Item 9, one way in:** a single New piece action on Today and in the top bar, with the Piece screen
  showing only the four questions then the layers until the piece is open. Proof: a UI test that the
  other cards stay hidden until then.
- **The nav bar:** `html,body{height:100%}` to `min-height:100%` in `ui/app.css`, plus an Electron
  scroll test that the header stays at the top.
- **A local model:** he asked for one that fits a 32GB machine, chosen, wired and reported with its
  download size. Not started; nothing in the tree names a model yet, and `generate-aims` says so.
- **Housekeeping:** `VERSION` and `package.json` to 2.6.15, and the charter entry for the decisions
  changed here (the examples as a way in, the no-number notice, the gate's not-applicable rows, the
  second person in the prompts, the paste markers).
