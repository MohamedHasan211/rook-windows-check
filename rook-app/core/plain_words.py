# -*- coding: utf-8 -*-
"""The tool's words are not the person's words, and he said so: «مصطلحاتك صعبه».

Pillar, goal, reader, hook, arc, promise, destination, offer, register: these are the words of the
trade, and a person who knows nothing about branding cannot answer a question asked in them. The rule
in a layer is the table's and stays as it is - that is what makes a layer checkable - but everything
the tool asks him, and every choice it shows him, is a plain English question that somebody with no
branding at all can answer.

This file is that translation and nothing else: one entry per trade word, the plain word to use
instead, and the plain question to ask. The test reads the screen's own strings and fails on any of
the trade words left in them.
"""
import re

# The trade word, the plain word, and the question a person who knows nothing about branding can
# answer. The question is the point: the word is only what the tool calls the answer afterwards.
TERMS = {
    'pillar': ('subject', 'What is the big subject of this post?'),
    'topic': ('topic', 'What exactly is this post about?'),
    'goal': ('aim', 'What should this post make someone do?'),
    'reader': ('who it is for', 'Who is this for, and what are they doing when they see it?'),
    'audience': ('who it is for', 'Who is this for, and what are they doing when they see it?'),
    'hook': ('the first line', 'What makes someone stop and read the first line?'),
    'arc': ('the order', 'In what order do the parts come, so it holds to the end?'),
    'promise': ('what it says it will do', 'What does the post say it will do for the person reading it?'),
    'destination': ('where it sends them', 'Where should the person go after reading it?'),
    'offer': ('what you are giving', 'What are you giving, and what does it cost?'),
    'register': ('the voice', 'Should it sound formal or like you talk to a friend?'),
    'cadence': ('how often', 'How often should posts like this go out?'),
    'disclosure': ('what you say openly', 'What do you have to say openly so nobody feels tricked?'),
    'positioning': ('how you are different', 'What makes you different from the other choice?'),
    'identity': ('who you are', 'Who is this from, and what do you want to be known for?'),
    'brand kit': ('your brand', 'Your brand: the name, the words, the colours and the fonts.'),
    'layer': ('step', 'One step of the post.'),
    'brief': ('the plan', 'What the post has to say, before it is written.'),
}

# The four things the tool asks before it writes a single prompt. In this order: where it goes, what
# kind of post it is, what it should do, and what it is about. Nothing here needs a branding word.
START = [
    ('platform', 'Where does this post go?', 'Pick the place it is published: Instagram, Facebook, LinkedIn.'),
    ('type', 'What kind of post is it?', 'Pick the shape: a text post, a photo post, a reel, a story.'),
    ('aim', 'What should this post do?', 'Pick one from the list or search it. If the aim you want is not there, add it: it is kept for next time.'),
    ('topic', 'What is it about?', 'Pick one of your topics, or ask for ideas and pick one of those.'),
]

# The trade words the screen must not show him. A term whose plain word is the same word ("topic")
# is plain already, and "layer" is his own word for a step, so neither is flagged. Matched on whole
# words, so "goals" and "pillars" are caught too.
KEEP = {'layer'}
JARGON = sorted(t for t, (w, _q) in TERMS.items() if w != t and ' ' not in t and t not in KEEP)


def plain(term):
    """The plain word for a trade word, and the question that goes with it."""
    got = TERMS.get(str(term or '').strip().lower())
    if not got:
        return {'word': str(term or ''), 'question': ''}
    return {'word': got[0], 'question': got[1]}


def questions():
    """The questions he is asked, in order, with the plain sentence that says what an answer is."""
    return [{'id': k, 'ask': q, 'help': h} for k, q, h in START]


def plain_text(text):
    """A sentence with the trade words swapped for plain ones, and nothing else touched.

    Used on what the screen shows, never on the layer's rule or question in the prompt: those are the
    table's words and the standard, and rewriting them would take away what makes a layer checkable.
    """
    out = str(text or '')
    for term in JARGON:
        w = TERMS[term][0]
        out = re.sub(r'\b%s\b' % re.escape(term), w, out, flags=re.I)
        out = re.sub(r'\b%s\b' % re.escape(term + 's'), w, out, flags=re.I)
    return out


def jargon_in(text):
    """Every trade word left in a string the screen shows. Empty means the words are plain."""
    words = re.findall(r"[A-Za-z][A-Za-z'\-]+", str(text or ''))
    found = []
    for w in words:
        low = w.lower()
        if low in JARGON and low not in found:
            found.append(low)
        elif low.endswith('s') and low[:-1] in JARGON and low[:-1] not in found:
            found.append(low[:-1])
    return found
