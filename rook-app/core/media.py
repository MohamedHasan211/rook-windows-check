# -*- coding: utf-8 -*-
"""Video and audio: the contract, the modality, and what this build cannot do said plainly.

A transcript is not a film. This module keeps the three modality sources apart, as the spec requires:
speech (a transcript), sound events, and visual captions or frames. A job declares which it uses, and
a piece that was made from a transcript says so; nothing here claims a tool watched anything.

What this build can do with no service configured: nothing that needs a model. There is no ASR, no
frame analysis and no sound-event classifier in this app, so the adapters report `not configured` with
the reason, and an ingestion of a media file ends as failed with that reason rather than as a source
that was read. The contract is here so the day a service is configured the rest of the pipeline already
carries timestamps and modality.
"""
import os
import re

MODALITIES = ('speech_transcript', 'sound_event', 'visual_caption', 'metadata')

ADAPTERS = {
    'asr': {'configured': False, 'needs': 'a transcription service or a local model, and his consent to '
                                          'send the audio to it'},
    'captions': {'configured': True, 'needs': 'a caption file he provides (vtt, srt, or the platform\'s '
                                              'own captions)'},
    'frames': {'configured': False, 'needs': 'a vision adapter, which this build does not configure'},
    'sound_events': {'configured': False, 'needs': 'an audio classifier (YAMNet or equivalent)'},
}

MEDIA_EXT = {'.mp4': 'video', '.mov': 'video', '.mkv': 'video', '.webm': 'video',
             '.mp3': 'audio', '.wav': 'audio', '.m4a': 'audio', '.ogg': 'audio'}


def adapter_state():
    return {'ok': True, 'adapters': ADAPTERS,
            'configured': [k for k, v in ADAPTERS.items() if v['configured']],
            'why': 'no transcription, frame or sound-event service is configured in this build'}


def _ts(text):
    """A timestamp from a caption line, in seconds."""
    m = re.match(r'(\d+):(\d\d):(\d\d)[.,](\d\d\d)', str(text or '').strip())
    if not m:
        m2 = re.match(r'(\d+):(\d\d)[.,](\d\d\d)', str(text or '').strip())
        if not m2:
            return None
        return int(m2.group(1)) * 60 + int(m2.group(2)) + int(m2.group(3)) / 1000.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) + int(m.group(4)) / 1000.0


def parse_captions(text):
    """VTT or SRT into cues with their time ranges. The timestamps survive into the chunk record, so a
    claim can be pointed at the second it was said."""
    cues = []
    for block in re.split(r'\r?\n\s*\r?\n', str(text or '')):
        lines = [l for l in block.split('\n') if l.strip()]
        if not lines:
            continue
        arrow = next((l for l in lines if '-->' in l), None)
        if not arrow:
            continue
        left, right = arrow.split('-->', 1)
        start, end = _ts(left), _ts(right)
        body = ' '.join(l.strip() for l in lines if l is not arrow and '-->' not in l
                        and not re.match(r'^\d+$', l.strip()))
        if body and start is not None:
            cues.append({'text': body, 'time_start_seconds': start,
                         'time_end_seconds': end if end is not None else start})
    return {'ok': bool(cues), 'cues': cues,
            'why': '' if cues else 'no cue with a time range could be read'}


def plan(mode, profile_requires_visual=False, adapters=None):
    """Which modality sources a job uses, and what it cannot get. Never a guess about a film."""
    a = adapters or ADAPTERS
    mode = str(mode or 'AUDIO_ONLY').upper()
    out = {'mode': mode, 'use': [], 'cannot': []}
    if mode in ('AUDIO_ONLY', 'AUDIO_AND_CAPTIONS', 'AUDIO_AND_OPTIONAL_FRAMES'):
        if a.get('asr', {}).get('configured'):
            out['use'].append('speech_transcript')
        else:
            out['cannot'].append({'modality': 'speech_transcript', 'why': a['asr']['needs']})
    if mode in ('CAPTIONS_ONLY', 'AUDIO_AND_CAPTIONS'):
        out['use'].append('speech_transcript (captions)')
    if mode == 'AUDIO_AND_OPTIONAL_FRAMES':
        if not profile_requires_visual:
            out['cannot'].append({'modality': 'visual_caption',
                                  'why': 'the profile is audio only, so frames are not analysed'})
        elif a.get('frames', {}).get('configured'):
            out['use'].append('visual_caption')
        else:
            out['cannot'].append({'modality': 'visual_caption', 'why': a['frames']['needs']})
    out['use'].append('metadata')
    out['ok'] = bool([u for u in out['use'] if u != 'metadata'])
    out['why'] = '' if out['ok'] else 'this build cannot read anything from this media yet: ' + \
        '; '.join(c['why'] for c in out['cannot'])
    return out


def from_captions(path, language='unknown'):
    """A caption file into ingestable blocks, each with its own time range, modality speech_transcript."""
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            text = f.read()
    except OSError as e:
        return {'ok': False, 'why': 'the caption file could not be read: %s' % e}
    got = parse_captions(text)
    if not got['ok']:
        return {'ok': False, 'why': got['why']}
    blocks = [{'text': c['text'], 'heading_path': ['captions'], 'page': None,
               'time_start_seconds': c['time_start_seconds'],
               'time_end_seconds': c['time_end_seconds'], 'modality': 'speech_transcript',
               'language': language} for c in got['cues']]
    return {'ok': True, 'blocks': blocks, 'cues': len(got['cues']),
            'span_seconds': round(max(c['time_end_seconds'] for c in got['cues']), 1),
            'extractor': 'rook-media/1.0+captions'}
