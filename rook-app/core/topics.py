# -*- coding: utf-8 -*-
"""Ideas for a post when he has none, made offline from the month's theme and his own topics.

He often does not know what to talk about, and he works with the internet closed. So the ideas are
composed here, from two things he already has: the theme he set for the month, and the subjects and
topics in his own record. Nothing is invented about his business, nothing is fetched, and the same
theme and the same topics give the same ideas every time, so he can come back to the list.

An idea is a starting point for the aim, not a post: it names the subject and the topic it belongs to,
and picking one opens the piece on that topic.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

AR = re.compile('[\u0600-\u06ff]')

# The shapes an idea takes. Each is a plain English sentence with the topic and the theme in it, and
# none of them is a claim about his work: they say what the post would be about, not what it says.
SHAPES = (
    'One thing from this week that shows {topic}.',
    'The question people ask you most about {topic}.',
    'One number that shows {topic} this week.',
    'What changed about {topic} since last month.',
    'A mistake you see people make about {topic}.',
    'What {topic} looks like when it goes right.',
)


def _english(v):
    if isinstance(v, dict):
        return str(v.get('title') or v.get('text') or '').strip()
    return str(v or '').strip()


def suggest(theme='', pillars=None, renderings=None, limit=8):
    """Ideas, in English, from his theme and his topics. No network, no clock, no randomness."""
    rend = renderings or {}
    theme = str(theme or '').strip()
    ideas = []
    for p in pillars or []:
        for t in p.get('topics') or []:
            label = _english((rend.get('topics') or {}).get(t.get('id'))) or t.get('title') or ''
            if not label or AR.search(label):
                continue
            for i, shape in enumerate(SHAPES):
                text = shape.format(topic=label)
                if theme and i == 0:
                    text = '%s (%s)' % (text, theme)
                ideas.append({'topic': t.get('id'), 'subject': p.get('id'), 'text': text,
                              'from': 'theme' if theme else 'topic'})
                break
    # one idea per topic first, then a second round, so a list of eight is eight topics and not two
    out, seen = [], set()
    for want in range(3):
        for idea in ideas:
            key = (idea['topic'], want)
            if key in seen:
                continue
            if sum(1 for x in out if x['topic'] == idea['topic']) > want:
                continue
            seen.add(key)
            out.append(dict(idea, text=_round(idea['text'], want, theme)))
            if len(out) >= limit:
                return out
    return out[:limit]


def _round(text, n, theme):
    """The second and third idea for a topic are a different shape, not the same sentence again."""
    if n == 0:
        return text
    base = text.split(' (')[0].rstrip('.')
    return {1: 'One person who got %s wrong, and what you told them.' % base.lower(),
            2: 'What you would say about %s to someone who just asked.' % base.lower()}.get(n, text)


def from_month(month, pillars=None, renderings=None, limit=8):
    """The month's own theme, when he has set one, is the first thing an idea leans on."""
    theme = ''
    if isinstance(month, dict):
        theme = str(month.get('theme') or month.get('title') or '').strip()
    return suggest(theme, pillars, renderings, limit)
