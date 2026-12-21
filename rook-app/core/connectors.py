# -*- coding: utf-8 -*-
"""The connectors, and the limits said out loud.

The spec's rule is narrow and this file keeps it: read only, through a documented access method, with
the minimum scope, and never a post, a comment, a like, a follow or a message. Where no permitted
access exists, the connector says so and the tool does not pretend: no browser scraping dressed up as
an API, no login bypass, no paywall or CAPTCHA or DRM crossed.

What exists here: the connector contract, the registry of the connectors this build knows, the state of
each one on this machine (authorised or not, and why), and the monitor that reads what he has published
from his own record rather than from a platform. The platform connectors themselves need OAuth
applications and app review, which are his accounts and his grants, so they report `not authorised`
with the exact reason until one is configured.
"""
import json
import os
import time

DATA_DIR = os.environ.get('ROOK_DATA') or os.path.join(os.path.expanduser('~'), 'Rook')
DIR = os.path.join(DATA_DIR, 'connectors')
STATE = os.path.join(DIR, 'connectors.json')

# the actions this build will never take through a connector, whatever the grant says
NEVER = ('publish', 'post', 'comment', 'like', 'follow', 'message', 'delete', 'share')

KNOWN = [
    {'connector_id': 'facebook_pages', 'platform': 'facebook', 'method': 'Meta Graph API, page access '
     'token, read_insights and pages_read_engagement only', 'scopes': ['pages_read_engagement',
                                                                       'read_insights'],
     'reads': 'his own page posts and their insights', 'needs': 'a Meta app, app review, and his token'},
    {'connector_id': 'instagram_basic', 'platform': 'instagram', 'method': 'Instagram Graph API, '
     'instagram_basic and instagram_manage_insights', 'scopes': ['instagram_basic',
                                                                 'instagram_manage_insights'],
     'reads': 'his own media and its insights', 'needs': 'a Meta app linked to the Instagram account'},
    {'connector_id': 'tiktok_display', 'platform': 'tiktok', 'method': 'TikTok Display API, '
     'user.info.basic and video.list', 'scopes': ['user.info.basic', 'video.list'],
     'reads': 'his own videos and their public metrics', 'needs': 'a TikTok developer app and its review'},
    {'connector_id': 'youtube_data', 'platform': 'youtube', 'method': 'YouTube Data API v3, read only',
     'scopes': ['https://www.googleapis.com/auth/youtube.readonly'],
     'reads': 'his own channel and videos', 'needs': 'a Google Cloud project and his consent'},
]


def _read():
    try:
        with open(STATE, encoding='utf-8') as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


def _write(d):
    os.makedirs(DIR, exist_ok=True)
    with open(STATE, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    return d


def registry():
    """Every connector this build knows, with what it would read and what it needs."""
    state = _read()
    out = []
    for c in KNOWN:
        got = state.get(c['connector_id']) or {}
        out.append(dict(c, authorised=bool(got.get('authorised')),
                        authorised_at=got.get('authorised_at') or '',
                        limitation=('' if got.get('authorised') else
                                    'not authorised on this machine: ' + c['needs'])))
    return out


def authorise(connector_id, token_ref='', scopes=None):
    """Record that he authorised a connector. The token itself never lands here: only a reference to
    where it is kept, so a log or a prompt can never carry it."""
    if not any(c['connector_id'] == connector_id for c in KNOWN):
        return {'ok': False, 'why': 'there is no connector %r in this build' % connector_id}
    d = _read()
    d[connector_id] = {'authorised': True, 'authorised_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
                       'token_ref': str(token_ref or ''), 'scopes': list(scopes or [])}
    _write(d)
    return {'ok': True, 'connector': d[connector_id]}


def revoke(connector_id):
    d = _read()
    if connector_id in d:
        d[connector_id] = {'authorised': False, 'revoked_at': time.strftime('%Y-%m-%dT%H:%M:%S')}
        _write(d)
    return {'ok': True, 'connector_id': connector_id, 'authorised': False}


def refuse(action):
    """Whether this action is one this build will not take through a connector, ever."""
    a = str(action or '').strip().lower()
    if a in NEVER:
        return {'ok': False, 'why': '%s is not something this build does through a connector: it reads, '
                                    'and it never publishes, comments, likes, follows or messages' % a}
    return {'ok': True, 'why': ''}


def monitor(record=None):
    """What he has published, read from his own record: the part of monitoring that needs no platform.

    A missing connector is not a silent gap: the report names each platform that was not read, and why,
    so a content-gap claim is never made from an account that was never opened.
    """
    rows = record if record is not None else []
    by_platform = {}
    for r in rows:
        p = str((r or {}).get('platform') or 'unknown')
        by_platform[p] = by_platform.get(p, 0) + 1
    unread = [c for c in registry() if not c['authorised']]
    return {'ok': True, 'published_read': len(rows), 'by_platform': by_platform,
            'not_read': [{'connector_id': c['connector_id'], 'platform': c['platform'],
                          'why': c['limitation']} for c in unread],
            'note': ('The record is what he published through this tool. The platforms themselves are '
                     'not read on this machine, so no claim about the account beyond this record is made.')}


def state():
    reg = registry()
    return {'ok': True, 'connectors': reg,
            'authorised': [c['connector_id'] for c in reg if c['authorised']],
            'never': list(NEVER),
            'why': '' if any(c['authorised'] for c in reg) else
                   'no platform connector is authorised on this machine, so nothing is read from a '
                   'platform account'}
