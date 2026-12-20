# -*- coding: utf-8 -*-
"""The way in: he wants to write a post, and the tool asks four plain questions in order.

Not a template with twenty-four steps in it. He posts ten to fifteen times a day with a different aim
each time, so the way in follows the post: where it goes, what kind of post it is, what it should do,
and what it is about. Only then does the tool know which layers this piece needs, and only then is a
prompt written for it.

The questions are the plain ones from plain_words, and the choices are in English. His own topics
keep their ids and their English wording where the record has one; a topic with no English wording
says so rather than showing him Arabic.

Nothing here touches the network. He worked with the internet closed; the only step that needs a
connection is pasting the prompt into a model, and that is his.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layers  # noqa: E402
import piece_state
import chain as _chain_mod  # noqa: E402
import plain_words  # noqa: E402

FIELDS = ('platform', 'type', 'aim', 'topic')
AR = re.compile('[\u0600-\u06ff]')


def _label(english, fallback, kind, ident):
    """The row's own title is the label, and the English rendering is only a fallback.

    It used to be the other way round: the English rendering came first, so the chips on his screens
    read "Write the goal before you train" and he said the titles were written the hard way and he
    could not choose from them. The titles are his own words, and the English rendering is for the
    prompt, which is English. A row with no title at all falls back to its rendering, then to its id.
    """
    title = str(fallback or '').strip()
    if title:
        return title
    got = str(english or '').strip()
    if got and not AR.search(got):
        return got
    return '%s %s' % (kind, ident)


def _english(v):
    """The English wording the record holds for a pillar or a topic, and never the Arabic title."""
    if isinstance(v, dict):
        return str(v.get('title') or v.get('text') or '').strip()
    return str(v or '').strip()


def choices(platforms=None, pillars=None, renderings=None):
    """The picks, in English: where it goes, what kind of post it is, and the subjects and topics."""
    rend = renderings or {}
    plats = [{'id': p.get('id'), 'label': p.get('name') or p.get('id')} for p in (platforms or [])]
    types = []
    for path in layers.table_files():
        t = layers.load_table(path)
        if t and t.get('piece_type'):
            types.append({'id': t['piece_type'], 'label': t['piece_type'],
                          'layers': len(t.get('layers') or [])})
    subjects, topics = [], []
    for p in pillars or []:
        pid = p.get('id')
        subjects.append({'id': pid, 'label': _label(_english((rend.get('pillars') or {}).get(pid)),
                                                    p.get('title'), 'Subject', pid)})
        for t in p.get('topics') or []:
            topics.append({'id': t.get('id'), 'pillar': pid,
                           'label': _label(_english((rend.get('topics') or {}).get(t.get('id'))),
                                           t.get('title'), 'Topic', t.get('id'))})
    return {'platform': plats, 'type': types, 'subject': subjects, 'topic': topics}


def steps(platforms=None, pillars=None, renderings=None, aim_state=None):
    """The four questions, in order, each with the picks it takes and the sentence that explains it."""
    ch = choices(platforms, pillars, renderings)
    out = []
    for q in plain_words.questions():
        step = dict(q)
        step['choices'] = ch.get({'platform': 'platform', 'type': 'type', 'topic': 'topic'}
                                 .get(q['id'], ''), [])
        if q['id'] == 'topic':
            step['subjects'] = ch['subject']
        if q['id'] == 'aim':
            # the aim is picked from a list he can search, not typed from nothing, and the list is
            # carried with the question so the screen paints it without another call
            step['free_text'] = True
            if aim_state is None:
                import aims as aim_list
                aim_state = aim_list.state()
            # no kit, no aims of his own: the working set is generated from the brand, and until a kit
            # is loaded the examples Rook ships with are the list. They are marked as examples on the
            # question itself, so a fresh install has something to pick instead of a closed card.
            step['aims'] = list(aim_state.get('aims') or [])
            step['aim_groups'] = list(aim_state.get('tree') or [])
            step['aim_earlier'] = list(aim_state.get('earlier') or [])
            step['aim_loaded'] = bool(aim_state.get('ready', aim_state.get('loaded')))
            step['aim_example'] = bool(aim_state.get('example'))
            step['aim_note'] = str(aim_state.get('line') or '')
            step['aim_gate'] = '' if step['aim_loaded'] else (aim_state.get('why') or '')
            step['picker'] = {'search': True, 'add': step['aim_loaded'],
                              'loaded': step['aim_loaded']}
        out.append(step)
    return out


def check(answers):
    """What is missing, in the order it is asked, with the plain sentence that asks for it."""
    answers = answers or {}
    for field, ask, _help in plain_words.START:
        got = str(answers.get(field) or '').strip()
        if not got:
            return {'field': field, 'ask': ask}
    return None


def begin(answers, platforms=None, pillars=None, renderings=None, aim_state=None):
    """Open the piece this post needs, and say how many steps it has.

    A piece is not opened on a guess: the answer that is missing comes back with the question that
    asks for it, and nothing is created until all four are there.
    """
    answers = answers or {}
    # no kit and no examples is the only state where there is nothing to pick and no post to open.
    # With the examples on offer there is a list, so a piece opens against it and the screen says
    # what the aims came from.
    if aim_state is not None and not (aim_state.get('ready') or aim_state.get('loaded')):
        return {'ok': False, 'loaded': False,
                'missing': {'field': 'aim', 'ask': 'What should this post do?'},
                'why': aim_state.get('why') or ('No brand kit is loaded, so there are no aims to pick '
                                                'from yet.')}
    missing = check(answers)
    if missing:
        return {'ok': False, 'missing': missing,
                'why': missing['ask']}
    piece_type = str(answers.get('type')).strip()
    table = layers.table_for(piece_type)
    if table is None:
        return {'ok': False, 'missing': {'field': 'type', 'ask': 'What kind of post is it?'},
                'why': 'There is no set of steps for %r yet. Pick another kind of post.' % piece_type}
    ch = choices(platforms, pillars, renderings)
    topic = str(answers.get('topic')).strip()
    pillar = str(answers.get('subject') or '').strip()
    if not pillar:
        pillar = next((t['pillar'] for t in ch['topic'] if t['id'] == topic), '')
    labels = {t['id']: t['label'] for t in ch['topic']}
    subjects = {s['id']: s['label'] for s in ch['subject']}
    aim = str(answers.get('aim')).strip()
    piece = piece_state.new(piece_type, str(answers.get('platform')).strip(), pillar, topic,
                            aim=aim, subject='',
                            aim_id=str(answers.get('aim_id') or '').strip(),
                            aim_parent=str(answers.get('aim_parent') or '').strip(),
                            kit=str(answers.get('kit') or '').strip(),
                            kit_sha=str(answers.get('kit_sha') or '').strip(),
                            derived_from=answers.get('derived_from') or {},
                            pillar_name=subjects.get(pillar, ''),
                            topic_name=labels.get(topic, ''))
    piece_state.save(piece)
    # the number the screen says is the number of steps the chain has, not the number of rows the
    # type's table carries: two numbers for one piece is how he came to read "0 of 43" beside "37"
    return {'ok': True, 'piece': piece, 'type': piece_type, 'layers': len(table['layers']),
            'steps': len(_chain_mod.state(table, piece, None)['steps']),
            'aim': aim,
            'first': (table['layers'][0] or {}).get('id')}
