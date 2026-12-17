# -*- coding: utf-8 -*-
"""The screen asks the core for the prompt written for the piece, and takes the answer back.

This is a text-level check of the window's own script, not a run of the window: the JS suite drives a
real Electron window and cannot run where there is no display. What it holds is the wiring that the
catalogue prompt made wrong - the layer cards are loaded for the open piece, a piece is opened and an
answer saved through the routes that already exist, the copy button copies what is on the card, and
nothing on this screen spends his money.
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP = open(os.path.join(ROOT, 'ui', 'app.js'), encoding='utf-8').read()

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

# ---- the layer cards are loaded for the open piece, and the payload carries its id
check("api('layers', { piece_type: S.layerType || 'design post'," in APP,
      'the layer list is not loaded with the type in a form this test can read')
check("pid: (S.layerPiece && S.layerPiece.pid) || ''" in APP,
      'the layer list does not ask for the prompts written for the open piece')
check("if (S.layers && S.layers.piece) S.layerPiece = S.layers.piece;" in APP,
      'the answer does not put the open piece back into the screen\u2019s state')

# ---- the strategy document: eight chapters with their versions, an empty one's question, and what a
# change left needing to be written again
for need in ("screenStrategy", "id: 'strategyCard_'", "id: 'strategyQ_'", "id: 'strategyNeeds'",
             "action: 'add-version'", "action: 'confirm'", "action: 'needs-regenerating'"):
    check(need in APP, 'the strategy screen is missing %s' % need)
check("['strategy', 'Strategy']" in APP, 'the strategy screen is not in the way in')
check('What needs writing again' in APP and 'now need writing again' in APP,
      'the screen does not say what a chapter change left behind')
for need in ("id: 'localCard'", "id: 'localLook'", "action: 'probe'", "id: 'localStore_'"):
    check(need in APP, 'the local store card is missing %s' % need)
for need in ("id: 'strategyImport'", "id: 'importZip'", "id: 'importFolder'", "id: 'importKit'",
             "action: 'import-strategy'", "action: 'load-kit'", "id: 'trackCard_'",
             "id: 'importState'"):
    check(need in APP, 'the import screen is missing %s' % need)
check('pickFolder' in APP and 'pickFile' in APP, 'the import screen cannot choose a folder or a zip')
check('earlier versions kept' in APP and "id: 'strategyOlder_'" in APP,
      'the screen does not show that an earlier version is kept when a chapter has more than one')

# ---- a card's heading and its first line have to be true on their own: the card says what it counts,
# and a limitation is never a correction of the line above it
# the strategy import: "imported" never reads as answered, and "nothing needs writing again" says which
# nothing it is
LOAD = open(os.path.join(ROOT, 'core', 'strategy_load.py'), encoding='utf-8').read()
check('Imported is not answered' in LOAD,
      'the import line reads as done when a chapter has only been imported')
check('could not be read; %d went in' in LOAD,
      'the import line does not lead with the chapter that failed')
check("Nothing yet: nothing has been written from a chapter" in APP and 'needs.written' in APP,
      'the needs card says "nothing" whether nothing exists or everything is current')
check("needs.count + ' of ' + (needs.written" in APP,
      'the needs card does not say how many things were written when some are stale')

# a card that has not been answered yet says so: no count and no "nothing" before the answer arrives
check('function loadingLine(' in APP, 'there is no shared line for a card that is still loading')
for need, label in (("!S.bank", 'the material bank'), ("!S.phrases", 'the words bank'),
                    ("!S.strategy", 'the strategy document'),
                    ("!pol || !seen", 'the brand police'), ("!S.state", 'the record')):
    check(need in APP, '%s can be drawn before its answer arrives' % label)
check("? 'Reading the document" in APP,
      'the import line does not say it is still reading while the document loads')
for gone, label in (("S.bank || { items: [] }", 'the bank prints zero items before the list is in'),

                    ("S.police || { posts: []", 'the police card says no post was read while it loads')):
    check(gone not in APP, label)

# a picker with nothing in it is a control that cannot work
check("id: 'readerNoPlatforms'" in APP and 'if (plats.length) {' in APP,
      'the reader draws an empty platform picker instead of saying none is set up')
check("id: 'planNoTopics'" in APP, 'the month shows an empty topic list with no explanation')
check('topicOpts.slice(0, 24)' not in APP,
      'the month silently offers only the first twenty-four topics')

# the aim count is the number the box draws, and any it does not draw are said in the same line
check('const drawn = (S.aims && S.aims.tree || []).reduce' in APP,
      'the aim count is not counted from the list the box draws')
check('more kept and not shown here' in APP,
      'aims the box does not draw are not said in the count line')

# the aim box shows the aims the count line names
check("aimList.style.maxHeight = '60vh'" in APP,
      'the aim box is shorter than the list it says it holds')

# the manifest: the screen says what shape each chapter has, and names what the manifest does not map
for need in ("id: 'manifestLine'", "id: 'manifestUnmapped_'", "st.manifest.line",
             "shape: ' + shapes[c.id].shape", 'section(s) not mapped'):
    check(need in APP, 'the strategy screen does not show the manifest: missing %s' % need)

# the monitoring card: it opens on what Rook sees, an alert names the rule and the chapter version, and
# the publishing days are a step he can take rather than a limitation
for need in ("id: 'policeSeenLine'", "id: 'policeSeen_'", "id: 'policeCadence'",
             "id: 'policeCadenceSave'", "id: 'policeMissed'", "id: 'policeAlert_'",
             "id: 'policeAlertRule_'", "id: 'policeDeliver'", "What Rook sees about your brand",
             "action: 'seen'", "action: 'monitor'", "action: 'set-cadence'", "action: 'deliver'"):
    check(need in APP, 'the monitoring card is missing %s' % need)
check("r.chapter + ' v' + r.version" in APP,
      'an alert on the card does not name the chapter and version it was checked against')
check('These are the days I publish' in APP,
      'the card does not let him pick the publishing days the missed-day check needs')

# the brand police: "nothing broken" names how many rules ran, and how many could not
check("const checkable = (pol.rules || []).filter" in APP and 'notCheckable' in APP,
      'the police card does not count the rules it could check')
check("'Nothing broken by the ' + checkable.length" in APP,
      'a post with nothing broken does not say how many rules were checked')
check('cannot be checked yet, and they are listed below' in APP,
      'a clean post reads as fully checked while some rules cannot be checked')

# the aim card: with no brand kit the first line says the card is closed, and the button says so too
check("const kitIn = aimsState === 'loaded'" in APP, 'the aim card does not read the gate')
check("aimsState === 'loading'" in APP and "aimsState === 'failed'" in APP and "'no-kit'" in APP,
      'the aim card does not tell loading, failed and no-kit apart')
check("if (!S.aims || (!S.aims.loaded && fromSteps.loaded)) S.aims = fromSteps;" in APP,
      'the aim card keeps a state built before the answer arrived and never rebuilds it')
check('Closed: no brand kit is inside Rook' in APP,
      'the aim card promises four questions while no brand kit is loaded')
check('startGo.disabled = !kitIn' in APP, 'the aim card lets him start a post with no aims to pick')
check("n.tagName !== 'H2'" in APP,
      'a closed aim card loses its heading and leaves an unnamed card behind')
check('Nothing to pick from yet: no pillar is in the record' in APP,
      'the piece card shows an empty pillar picker instead of saying there is nothing to pick from')
check('No pillar is in the record yet, so no piece can be opened here' in APP
      and 'if (piecePillars.length) {' in APP,
      'the layer card offers two empty pickers and an open button with no pillar to open a piece with')
check(APP.count('Four questions, in order.') == 1,
      'the four-question line is repeated outside the branch that checks the kit is in')

# the piece card: no type table, no types - a made-up type with zero layers is not shown
check("(S.layers && S.layers.types) || [];" in APP,
      'the piece card invents a type when no table is loaded')
check("'design post', platform: '', layers: 0" not in APP,
      'the piece card still falls back to a made-up type')
check("id: 'layerNoTable'" in APP and "if (types.length) lc.appendChild(field('The platform'" in APP,
      'the piece card shows platform and type pickers with nothing behind them')

# ---- the aim is a picker he searches, not a sentence he has to invent, and an aim he adds is kept
for need in ("id: 'startAimSearch'", "id: 'startAimList'", "id: 'startAimAdd'", "id: 'startAim'",
             "id: 'startAimId'", "id: 'startAimParent'"):
    check(need in APP, 'the aim picker is missing %s' % need)
check("action: 'add-aim'" in APP, 'the screen has no way to keep an aim that is not in the list')
check("aimStep.aim_groups" in APP, 'the aim picker does not paint the groups the core sent')
check("g.children" in APP, 'the aim picker does not show the sub-aims under their main aim')
check("entry.stale" in APP and "from_older_brand" in APP,
      'the aim picker does not say when an aim belongs to an earlier brand')
check("aimStep.aim_loaded" in APP and "aimStep.aim_gate" in APP,
      'the aim picker does not carry the gate the core sends with the question')
check("id: 'startAimGate'" in APP,
      'the screen does not say why there are no aims when no brand kit is loaded')
check("id: 'startAimEarlier'" in APP and "aim_earlier" in APP,
      'the screen does not show the aims kept apart from another brand')
check("aim: sAim.value" in APP and "aim_id: sAimId.value" in APP and
      "aim_parent: sAimParent.value" in APP,
      'the aim he picked is not what the piece is opened with, with its place in the list')
check("parent: addParent()" in APP, 'an aim he adds is not put under the main aim he is in')

# ---- a piece is opened and an answer saved, through the routes that already exist
check("route('piece-state', { action: 'open'" in APP, 'the screen never opens a piece')
check("route('piece-state', { action: 'answer'" in APP, 'the screen never records an answer')
check("layer: wh.id, text: box.value" in APP,
      'the answer is not saved against the layer whose card it was typed in')

# ---- the answer box is on a layer card, and only when a piece is open
check('if (S.layerPiece && wh.id) {' in APP,
      'the answer box is not tied to an open piece and a layer id')
check("id: 'layerAnswer-' + wh.id" in APP, 'no answer box per layer')
check("id: 'layerSave-' + wh.id" in APP, 'no save button per layer')

# ---- the copy button copies what the card shows, which is the prompt written for the piece
m = re.search(r"navigator\.clipboard\.writeText\((\w+)\)", APP)
check(bool(m) and m.group(1) == 'text',
      'the copy button does not copy the prompt the card shows: %r' % (m.group(1) if m else None,))
check("el('pre', { class: 'layerPrompt', text: text })" in APP,
      'the card does not show the prompt it copies')

# ---- with no piece open the screen says so instead of pretending the prompt is about something
check("id: 'layerPieceClosed'" in APP and 'No piece is open' in APP,
      'the screen does not say when no piece is open')
check("id: 'layerPieceOpen'" in APP, 'the screen does not show which piece is open')
check("Answers recorded: " in APP, 'the screen does not say how much of the piece is answered')

# ---- a piece of another type is dropped rather than kept under the new type
check("if (S.layerPiece && S.layerPiece.piece_type !== S.layerType) S.layerPiece = null;" in APP,
      'changing the type keeps a piece that belongs to another type')

# ---- nothing on this screen spends money: the behavioral run lives behind the window's own handler
check('behavior' not in APP.lower().replace('layerbehavior', ''),
      'the layer screen reaches the behavioral runner, which spends his money')
check('model.run' not in APP and 'model:run' not in APP,
      'the layer screen reaches the model path, which spends his money')
check("window.rook.sources.readPage" in APP and "id: 'lookRead'" in APP,
      'the screen has no way to read a page into the store')
check("api('sources', {})" in APP, 'the screen never reads what is in the source store')


# ---- the way in is on the same screen: four plain questions, an ideas button, and a start that opens
# the piece. Nothing on it spends.
for need in ("api('start', { action: 'steps' })", "api('start', { action: 'begin'",
             "api('start', { action: 'ideas' })", "id: 'startPlatform'", "id: 'startType'",
             "id: 'startAim'", "id: 'startTopic'", "id: 'startIdeas'", "id: 'startGo'"):
    check(need in APP, 'the way in is missing from the screen: %r' % (need,))
check("S.layerPiece = r.piece;" in APP and "S.layerType = r.type;" in APP,
      'starting a post does not open its piece on the screen')

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the layer screen loads the prompts written for the open piece, opens a piece and records an '
      'answer through the routes that exist, copies what it shows, says when no piece is open, carries '
      'the four plain questions that open a post, and spends nothing')
