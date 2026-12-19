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
HTML = open(os.path.join(ROOT, 'ui', 'index.html'), encoding='utf-8').read()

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

# the eye is not "not built" above a card that reads his platforms, and the unattended read says why
CORE = open(os.path.join(ROOT, 'core', 'rooklib.py'), encoding='utf-8').read()
check("('eye', 'Eye', 'half built'," in CORE,
      'the eye is still marked not built, above a card that reads his platforms')
check('reads the platforms: the numbers and the comments' not in CORE,
      'the eye still says the numbers are typed in by hand, while the reader reads them')
check('this build has no signed-in session' not in CORE,
      'the unattended read still says this build has no signed-in session')
check('the reader reads inside the window you open' in CORE,
      'the unattended read does not say that reading happens only in a window he opens')
check('only while that window is open and you are signed in there' in APP,
      'the monitor line does not say the reader window has to be open')
check("' with no body yet \u00b7 '" in APP,
      'the import line does not say how many chapters have no body')

# Setup told him the tool could not read a platform, which is false in this build: the reader reads six
check('this build cannot read a platform yet' not in APP,
      'the platforms card still says this build cannot read a platform')
check('this build cannot do it' not in APP, 'the specs card still says reading an account is impossible')
check('reading happens on the Readings screen' in APP,
      'the platforms card does not say where reading actually happens')
check("'no screen for this platform yet'" in APP,
      'a platform with no screen is not named as having none')
check('These are the specs, not your account' in APP,
      'the specs card does not tell the specs apart from his own account')
check("if (!S.state) {" in APP and "loadingLine('your record', 'setup')" in APP,
      'Setup draws the platforms before the record arrives')

# the week: a number the answer does not carry is not a zero
check('not counted' in APP and 'String(row[1] == null ? 0 : row[1])' not in APP,
      'the week prints a zero for a count its answer did not carry')

# the layer card, closed: it names the step that opens a piece
check('pickers above do not open one' in APP,
      'the layer card does not say that the pickers do not open a piece')

# the platform steps do not deny the session the same row says the reader has
CORE = open(os.path.join(ROOT, 'core', 'rooklib.py'), encoding='utf-8').read()
check('and this build has none' not in CORE,
      'a platform step still says this build has no session, on a row that says Rook reads it')
check('Rook reads this one inside its own window' in CORE,
      'the platform steps do not say where the read actually happens')
# accepting a rule promises alerts with their condition
check('on the posts Rook reads from now on' in APP and 'cannot be checked' in APP,
      'accepting a rule promises alerts without saying they can only come from a post that was read')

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


# the brand police: "nothing broken" names how many rules ran, and how many could not
check("const checkable = (pol.rules || []).filter" in APP and 'notCheckable' in APP,
      'the police card does not count the rules it could check')
check("'Nothing broken by the ' + checkable.length" in APP,
      'a post with nothing broken does not say how many rules were checked')
check('cannot be checked yet, and they are listed below' in APP,
      'a clean post reads as fully checked while some rules cannot be checked')

# the aim card: with no brand kit the first line says the card is closed, and the button says so too
# the card reads the gate from the aim state, and the state has four values: reading, loaded, none,
# failed. One boolean for all four is what printed "no brand inside Rook" during a slow read.
check("const kitIn = A.phase === 'loaded'" in APP, 'the aim card does not read the gate from the aim state')
check('const A = aimStateNow();' in APP and 'function aimStateNow()' in APP,
      'the card does not derive its state from the answer already in hand')
check('Closed: no brand kit is inside Rook' in APP,
      'the aim card promises four questions while no brand kit is loaded')
check('startGo.disabled = !kitIn' in APP, 'the aim card lets him start a post with no aims to pick')
check("n.tagName !== 'H2'" in APP,
      'a closed aim card loses its heading and leaves an unnamed card behind')
check('No owner pillars or topics are loaded. Bring the source chapters before deriving options.' in APP,
      'the piece card does not say that no owner pillar is loaded and what is needed')
check('No owner pillar choices are loaded. The four shipped rows are examples from the book, not choices for your pieces.' in APP
      and 'if (piecePillars.length) {' in APP,
      'the layer card offers example pickers or an open button with no owner pillar')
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
check("el('pre', { class: 'layerPrompt' })" in APP and "promptInto(pre, text)" in APP,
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
for need in ("route('start', { action: 'steps' })", "route('start', { action: 'begin'",
             "route('start', { action: 'ideas' })", "id: 'startPlatform'", "id: 'startType'",
             "id: 'startAim'", "id: 'startTopic'", "id: 'startIdeas'", "id: 'startGo'"):
    check(need in APP, 'the way in is missing from the screen: %r' % (need,))
check("S.layerPiece = r.piece;" in APP and "S.layerType = r.type;" in APP,
      'starting a post does not open its piece on the screen')
# ---- a piece is opened against a type, because its prompts come from that type's table. The window
# run of 17 December opened one with no type: the type list is the table's and was empty at that
# moment, so the record named no type while the cards printed the default table's prompts
check('const typeNow = S.layerType || (sel && sel.value) || (types[0] && types[0].name)' in APP,
      'the piece is opened with whatever type happened to be picked, which can be nothing')
check("action: 'open', piece_type: typeNow" in APP,
      'the open call does not carry the type it resolved')
check('a piece cannot be opened: its prompts come from a type' in APP,
      'a piece can still be opened with no type, and then its prompts name a table its record does not')

# ---- the way to load a brand kit from the window. The aims are generated from the brand, so a window
# that cannot load a folder can answer the four questions and never start a post: the gate refused
# and nothing on any screen wrote the setting the gate reads.
check("route('brand-kit', { action: 'load'" in APP,
      'the window never loads a brand kit folder, so a fresh install cannot start a post')
check("id: 'brandKitPath'" in APP and "id: 'brandKitLoad'" in APP,
      'the kit folder is not something he can point at on a screen')
check("id: 'brandKitPick'" in APP and 'window.rook.pickFolder' in APP,
      'the kit screen has no way to choose a folder')
check("id: 'startAimLoadKit'" in APP,
      'the piece screen says there are no aims and gives him no way to load the brand')
check(APP.count('No brand kit is loaded, so there are no aims yet.') == 1,
      'the reason there are no aims is printed twice on the same screen')
check("S.brandKit === undefined" in APP and 'loadBrandKit' in APP,
      'the record screen never reads which kit is loaded')

# ---- a row of the table is not a place he posts: the value is read as a platform only when it is the
# name of one. The reel table says "any short vertical video row", and that was printed as where his
# post goes, with the table's own research note after it.
check("where = named" in APP and "'This kind of post goes on ' + named" in APP,
      'a stated platform is printed without checking it is the name of a platform')
check('It is used on ' not in APP,
      'the table note about where a format is used is printed on his screen')

# ---- what the last update did is said once on the launch after it ran. It used to live behind a
# button on Setup, and the one place that showed it deleted the file it read: a silent update he
# cannot verify is the same defect as one that fails silently.
check('id="updateReport"' in HTML, 'the window has nowhere to say what the last update did')
check("S.updateReport = (us && us.status) ||" in APP and "us.pending" in APP,
      'the launch does not read the word the swap helper left behind')
check('updateReportLine' in APP and 'Rook is on version ' in APP and 'Rook was still running' in APP,
      'the update line does not say, in plain words, whether it finished or never started')
check("id: 'updateReportDone'" in APP and 'window.rook.update.clearStatus' in APP,
      'the line about the last update cannot be dismissed, so it would sit there for ever')
check('window.rookUpdateReport' in APP, 'the update line cannot be driven by the suite')

if fails:
    print('\n'.join(fails))
    sys.exit(1)
print('the layer screen loads the prompts written for the open piece, opens a piece and records an '
      'answer through the routes that exist, copies what it shows, says when no piece is open, carries '
      'the four plain questions that open a post, and spends nothing')

# ---- the aim card is a table: four states, six events, a sentence for each
_app = open(os.path.join(ROOT, 'ui', 'app.js'), encoding='utf-8').read()
check("const AIM_STATES = ['reading', 'loaded', 'none', 'failed'];" in _app,
      'the aim card has no four states')
check('const AIM_TABLE = {' in _app, 'there is no table of state and event, so an ordering assumption decides the card')
check('function aimNext(state, event)' in _app, 'nothing reads the table')
check("return state === 'failed' ? base + (why" in _app, 'a failed card does not carry its reason')
check('S.aims = null;' in _app, 'the picker is never rebuilt from the answer that arrives, so a mid-load draw settles it')
check('let layersInFlight = null;' in _app and 'if (layersInFlight) return layersInFlight;' in _app,
      'two reads can be started at once, and the last answer to land decides the card')
check('withTimeout(route(\'start\'' in _app, 'the aims read has no deadline of its own')
check('Number(S.aimsTries || 0) < 2' in _app, 'a read that keeps failing can spin instead of sitting in failed')
