# -*- coding: utf-8 -*-
"""One piece in progress, so a layer prompt can be written for it and not for the type in general.

A layer prompt used to be the layer's table row printed as a template: the same text for every
Facebook photo post ever made. He rejected that, and he was right: the posts change, and a fixed
prompt cannot carry what the piece already decided.

What a piece knows, and where each part comes from:
  * its type, and the platform and format it goes out on - his pick on the screen;
  * its pillar and topic - from his own pillars file, and the wording he wrote for them;
  * what the earlier layers settled - the answers recorded here, in the table's order.

At layer 1 there is no earlier answer to read: the piece's state is its type, platform, pillar and
topic, and the prompt says so instead of inventing a subject. From layer 2 on, a prompt is only as
good as the answers recorded against the piece, so a layer with no answer is named as unanswered
rather than left out.

The record is one JSON file per piece, in the data folder and not in the app folder. Nothing here
touches the network or the clock in a way the prompt can see: the prompt is built from the answers,
never from when they were given, so the same piece in the same state gives the same prompt.
"""
import hashlib
import json
import os
import re
import time

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
DIR = os.path.join(DATA_DIR, 'pieces')


def _clean(v, n=80):
    return re.sub(r'\s+', ' ', str(v or '')).strip()[:n]


def pid_for(piece_type, platform, pillar, topic, aim=''):
    """A stable id for one piece of one type, on one platform, on one subject, for one aim. The same
    pick twice is the same piece, so an answer recorded once is found again.

    The aim is part of the id because he posts many times a day on the same subject with a different
    aim each time: two aims on one subject are two posts, and opening the second must not write over
    the first one's answers. A piece opened with no aim keeps the id it had before aims were part of
    it."""
    seed = '|'.join([_clean(piece_type).lower(), _clean(platform).lower(),
                     _clean(pillar), _clean(topic)] + ([_clean(aim, 120)] if _clean(aim) else []))
    slug = re.sub(r'[^a-z0-9]+', '-', seed.lower()).strip('-')[:32] or 'piece'
    # the slug keeps the piece readable in the folder; the hash keeps two picks apart when the slug
    # cannot carry them (his pillar and topic ids are Arabic, and they do not survive a slug)
    return 'pc-%s-%s' % (slug, hashlib.sha1(seed.encode('utf-8')).hexdigest()[:8])


def path(pid):
    return os.path.join(DIR, '%s.json' % _clean(pid, 60))


def new(piece_type, platform='', pillar='', topic='', identity='personal', format_id='',
        pid=None, subject='', pillar_name='', topic_name='', aim='', aim_id='', aim_parent='',
        kit='', kit_sha='', derived_from=None):
    """A piece with nothing answered yet. The subject is his topic's wording where the record has it,
    and the aim is the one he picked from the list, kept so the same aim on the same subject is the
    same piece and a different aim is a different post."""
    return {'pid': pid or pid_for(piece_type, platform, pillar, topic, aim),
            'aim': _clean(aim, 120), 'aim_id': _clean(aim_id, 40),
            'aim_parent': _clean(aim_parent, 40), 'kit': _clean(kit, 80),
            'kit_sha': _clean(kit_sha, 40),
            'derived_from': {str(k): int(v) for k, v in (derived_from or {}).items()},
            'piece_type': _clean(piece_type), 'platform': _clean(platform),
            'format': _clean(format_id), 'identity': _clean(identity),
            'pillar': _clean(pillar, 20), 'topic': _clean(topic, 40),
            'pillar_name': _clean(pillar_name, 80), 'topic_name': _clean(topic_name, 200),
            'subject': _clean(subject, 400),
            # the one thing only he has: what actually happened, in his words. The post is built on it,
            # and a post that does not carry it is named by the judge rather than shipped.
            'fact': '',
            'answers': {}, 'created': time.strftime('%Y-%m-%d %H:%M'),
            'updated': time.strftime('%Y-%m-%d %H:%M')}


def load(pid):
    try:
        with open(path(pid), encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return None


def save(piece):
    os.makedirs(DIR, exist_ok=True)
    piece['updated'] = time.strftime('%Y-%m-%d %H:%M')
    tmp = path(piece['pid']) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(piece, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path(piece['pid']))
    return piece


def answer(piece, layer_id, text, by='him'):
    """What a layer settled, kept against the piece. An empty answer clears it, because an answer he
    took back must not stay in the next layer's prompt."""
    piece.setdefault('answers', {})
    text = str(text or '').strip()
    if not text:
        piece['answers'].pop(str(layer_id), None)
    else:
        piece['answers'][str(layer_id)] = {'text': text[:4000], 'by': _clean(by, 20),
                                           'at': time.strftime('%Y-%m-%d %H:%M')}
    return save(piece)


def answered(piece, layer_id):
    got = (piece.get('answers') or {}).get(str(layer_id)) or {}
    return str(got.get('text') or '').strip()


def latin(x):
    """An id in Latin digits: his ids are Arabic numerals, and every screen and prompt prints them
    Latin so a person reads a number and not a script."""
    return str(x).translate({ord(a): str(i) for i, a in enumerate('\u0660\u0661\u0662\u0663\u0664'
                                                                  '\u0665\u0666\u0667\u0668\u0669')})


def subject_line(piece):
    """What the piece is about, in the words the record already has. Empty when it has none: a
    subject this file made up would be worse than saying there is not one yet."""
    bits = []
    if piece.get('pillar_name') or piece.get('pillar'):
        bits.append('subject %s%s' % (latin(piece.get('pillar') or ''),
                                     (' · %s' % piece['pillar_name']) if piece.get('pillar_name') else ''))
    if piece.get('topic_name') or piece.get('topic'):
        bits.append('topic %s%s' % (latin(piece.get('topic') or ''),
                                    (' · %s' % piece['topic_name']) if piece.get('topic_name') else ''))
    if piece.get('subject'):
        bits.append('his words for the subject: %s' % piece['subject'])
    if piece.get('aim'):
        # the aim he typed when he opened the piece is the goal, not what the piece is about: it is
        # named as the aim so a prompt cannot read it as the subject
        bits.append('the aim he started with: %s' % piece['aim'])
    return '; '.join(bits)
