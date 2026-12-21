# -*- coding: utf-8 -*-
"""Media and connectors: what can be read, what cannot, and what is never done.

Held here:
  * a caption file keeps its time ranges, and the chunk carries the second it was said at;
  * a source read from captions says so: it is what the captions say, not what the film shows or
    sounds like, and it is marked partial for that reason;
  * the modality plan says which sources a job uses and why the others are not available, and a
    profile that is audio only does not get frames;
  * no connector is authorised until he authorises one, and the report names each platform that was
    therefore not read;
  * publishing, commenting, liking, following and messaging are refused by name, whatever the grant;
  * a page that changed is a second source pointing at the first, and both stay readable.
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['ROOK_DATA'] = tempfile.mkdtemp(prefix='rook-media-')
sys.path.insert(0, os.path.join(ROOT, 'core'))
import connectors  # noqa: E402
import ingest  # noqa: E402
import knowledge as K  # noqa: E402
import media  # noqa: E402

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


VTT = ('WEBVTT\n\n00:00:01.000 --> 00:00:04.000\n'
       'الناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحة\n\n'
       '00:00:05.500 --> 00:00:09.000\nوالأسبوع التاني هو اللي بيكسرهم\n')

path = os.path.join(tempfile.mkdtemp(), 'ep1.vtt')
with open(path, 'w', encoding='utf-8') as f:
    f.write(VTT)

# ---- the captions, with their times
got = media.parse_captions(VTT)
check(got['ok'] and len(got['cues']) == 2, 'the caption file gave %d cues' % len(got.get('cues') or []))
check(got['cues'][1]['time_start_seconds'] == 5.5, 'the second cue starts at %r'
      % got['cues'][1]['time_start_seconds'])
check('الأسبوع' in got['cues'][1]['text'], 'the cue lost its words')

# ---- the modality plan: what a job uses, and what it cannot
plan = media.plan('AUDIO_ONLY')
check(plan['ok'] is False, 'audio only was reported as readable with no transcription service')
check(any('speech_transcript' in c['modality'] for c in plan['cannot']),
      'the plan does not say the speech cannot be read: %r' % plan['cannot'])
check(media.plan('AUDIO_AND_OPTIONAL_FRAMES', profile_requires_visual=False)['use'].count('visual_caption') == 0,
      'a profile that is audio only was given frames')
check(media.plan('CAPTIONS_ONLY')['ok'], 'captions, which this build can read, were reported as unreadable')

# ---- an ingestion from captions keeps the time, the modality and the limitation
ing = ingest.ingest_captions('rook-writing', 'research', path, {'title': 'episode one'}, language='ar')
check(ing['ok'], 'a caption file could not be ingested: %r' % (ing.get('why'),))
check(ing['job']['state'] == 'partial', 'a captions-only source ended %r, not partial' % ing['job']['state'])
check('captions only' in ing['note'], 'the ingestion does not say it was captions only')
src = K.get_source('rook-writing', ing['source_id'])['source']
check(src['source_type'] in ('video', 'audio'), 'the source type is %r' % src['source_type'])
check(any('captions only' in n for n in src['source_quality_notes']),
      'the source does not record that it is captions only')
res = K.search('rook-writing', 'الناس بتوقف عن الكتابة', ['research'])['results']
hit = [r for r in res if r['source_id'] == ing['source_id']]
check(hit and hit[0]['time_start_seconds'] == 1.0 and hit[0]['modality'] == 'speech_transcript',
      'the chunk lost its time range or its modality: %r' % (hit[:1],))

# ---- a media file with no captions is refused in words
bad = ingest.run('rook-writing', 'research', 'ep1.mp4', 'mp4', b'\x00\x00\x00\x18ftypmp42')
check(bad['ok'] is False and bad['job']['state'] == 'failed', 'a bare video file was ingested')
check('mp4' in (bad['job'].get('error') or ''), 'the refusal does not name the type: %r'
      % bad['job'].get('error'))

# ---- connectors: read only, and nothing is authorised by default
reg = connectors.registry()
check(len(reg) == 4, 'the registry holds %d connectors' % len(reg))
check(all(c['method'] and c['scopes'] and c['reads'] for c in reg),
      'a connector does not say how it reads, with which scopes, or what it reads')
check(all(c['authorised'] is False for c in reg), 'a connector is authorised before he authorised it')
st = connectors.state()
check(st['authorised'] == [], 'the state names an authorised connector')
check('no platform connector is authorised' in st['why'], 'the state does not say nothing is read')
for action in ('publish', 'post', 'comment', 'like', 'follow', 'message'):
    check(connectors.refuse(action)['ok'] is False, '%s was not refused' % action)
check(connectors.refuse('read')['ok'] is True, 'reading was refused')
auth = connectors.authorise('youtube_data', 'vault:youtube', ['youtube.readonly'])
check(auth['ok'], 'a connector could not be authorised: %r' % auth)
check(connectors.state()['authorised'] == ['youtube_data'], 'the authorisation was not kept')
check(connectors.refuse('publish')['ok'] is False, 'publishing was allowed once a connector was authorised')
mon = connectors.monitor([{'platform': 'facebook'}, {'platform': 'facebook'}])
check(mon['by_platform'].get('facebook') == 2, 'the monitor did not count what he published')
check(any(x['connector_id'] == 'tiktok_display' for x in mon['not_read']),
      'the monitor does not name a platform it did not read')

# ---- a changed page is a new version beside the old one
url = 'https://x.example/page'
ingest.ingest_url('rook-writing', 'research', url,
                  getter=lambda u: (200, '<p>الناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحة، '
                                         'والأسبوع التاني هو اللي بيكسرهم.</p>'),
                  robots=lambda u, g: {'ok': True})
ingest.ingest_url('rook-writing', 'research', url,
                  getter=lambda u: (200, '<p>الناس بتوقف عن الكتابة لأن مفيش حد بيقرا أول صفحتين، '
                                         'والأسبوع التاني هو اللي بيكسرهم، وده اللي بيفرق.</p>'),
                  robots=lambda u, g: {'ok': True})
rows = [s for s in K.sources('rook-writing', 'research') if (s['canonical_url_or_local_uri'] or '') == url]
check(len(rows) == 2, 'the changed page made %d sources, not two versions' % len(rows))
check(any(r.get('previous_source_id') for r in rows), 'the new version does not point at the old one')
check(all(r['content_sha256'] for r in rows), 'a version has no hash of what it read')

print('\n'.join(fails) if fails else
      'a caption file keeps its seconds and its modality, a captions-only source says so and is '
      'partial, the modality plan names what cannot be read and gives no frames to an audio profile, '
      'no connector is authorised until he authorises one and the never-actions are refused by name, '
      'and a changed page is a second version pointing at the first')
sys.exit(1 if fails else 0)
