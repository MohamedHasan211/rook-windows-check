# -*- coding: utf-8 -*-
"""Judging the finished piece: four states, no false pass, and no forecast.

core/piece_judge.py takes what the renderer measured off the file and applies the type's own table.
This holds the promise the screen makes: every layer comes back as measured and holds, measured and
fails, his to settle, or could not judge - a layer that could not be judged is never shown as passed,
a piece is not passed while one layer failed or was not judged, and nothing here forecasts a result.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'core'))
import piece_judge  # noqa: E402
import layers  # noqa: E402

fails = []
def check(ok, msg):
    if not ok:
        fails.append(msg)

STATES = ('measured and holds', 'measured and fails', 'his to settle', 'could not judge')
TYPE = 'Facebook photo post'

# ---- an image with words and a caption, measured by the renderer
good = {'kind': 'image', 'file': {'width': 1080, 'height': 1350, 'name': 'post.png'},
        'frames': [{'clip_pct': 0.4, 'width': 1080, 'height': 1350}],
        'words': {'on_screen': 'Write the aim before you train', 'caption': 'One number and one date.'}}
r = piece_judge.judge(TYPE, 'facebook', good)
check(r.get('ok') is True, 'the judge refused a real type: %r' % (r.get('why'),))
check(len(r['layers']) == len(layers.table_for(TYPE)['layers']),
      'the judge did not return one row per layer')
check(sum(r['counts'].values()) == len(r['layers']), 'the counts do not add up to the layers')
for row in r['layers']:
    if row['state'] not in STATES:
        check(False, '%s came back in a state that is not one of the four: %r' % (row['id'], row['state']))
    if str(row['state']).startswith('measured'):
        check(bool(row.get('measured_on')), '%s was measured and does not say when' % row['id'])
    if row['state'] == 'measured and fails':
        check(bool(row.get('fix')), '%s failed without saying what to change' % row['id'])
        check(bool(row.get('value')) and bool(row.get('rule')),
              '%s failed without the number and the rule behind it' % row['id'])

# ---- the stamp follows the four states: a failure is outside the rules, an unjudged layer is not a pass
check((r['state'] == 'outside the rules') == (r['counts']['measured and fails'] > 0),
      'the stamp does not follow the failures: %r' % (r['state'],))
check(r['passed'] is False or (r['counts']['measured and fails'] == 0
                               and r['counts']['could not judge'] == 0
                               and r['counts']['his to settle'] == 0),
      'a piece was passed while a layer failed, could not be judged, or is still his')

# ---- nothing measured is not a pass: empty facts cannot come back holding anything
empty = piece_judge.judge(TYPE, 'facebook', {})
check(empty.get('ok') is True, 'the judge refused empty facts instead of saying it could not judge')
check(empty['counts']['measured and holds'] == 0,
      'a layer came back measured and holding with nothing measured')
check(empty['passed'] is False, 'a piece with nothing measured was passed')
check(empty['state'] in ('could not judge it all', 'waiting on him'),
      'a piece with nothing measured is stamped %r' % (empty['state'],))
for row in empty['layers']:
    if row['state'] == 'could not judge':
        check(bool(row.get('why')), '%s could not be judged and does not say why' % row['id'])

# ---- a words layer with no words is not judged, rather than passed
nowords = {'kind': 'image', 'file': {'width': 1080, 'height': 1350}, 'frames': [{'clip_pct': 0.0}],
           'words': {}}
nw = piece_judge.judge(TYPE, 'facebook', nowords)
words_layers = [x for x in nw['layers']
                if x['ingredient'] in ('caption', 'hook_text', 'captions', 'cover')]
check(bool(words_layers), 'this type has no layer about the words, so the test proves nothing')
for row in words_layers:
    check(row['state'] != 'measured and holds',
          '%s came back holding with no words given' % row['id'])

# ---- a video over the platform's limit fails, with the limit and the fix
limit = piece_judge._field('facebook', 'video_max_duration')
check(bool(limit), 'the facebook platform file has no duration limit, so this case cannot be built')
if limit:
    secs = piece_judge._seconds(limit['value'])
    long_video = {'kind': 'video', 'file': {'width': 1080, 'height': 1920, 'duration_s': secs * 2,
                                            'fps': 30},
                  'frames': [{'clip_pct': 0.1}], 'audio': {'lufs': -14},
                  'words': {'on_screen': 'A line', 'caption': 'A caption'}}
    lv = piece_judge.judge('Facebook video post', 'facebook', long_video)
    cut = [x for x in lv['layers'] if x['state'] == 'measured and fails'
           and 'Cut it to' in (x.get('fix') or '')]
    check(bool(cut), 'a video twice the platform limit did not fail the length layer')
    if cut:
        check(str(int(secs)) in (cut[0].get('fix') or '') or str(int(secs)) in (cut[0].get('value') or ''),
              'the failure does not name the limit')
        check(bool(cut[0].get('source')), 'the failure does not carry the page the limit came from')

# ---- it says what it refuses to say, and it does not forecast
check(len(r.get('refuses') or []) >= 4, 'the judge does not print what it refuses to judge')
# what it refuses to say is printed as a refusal; the rows themselves carry no forecast
rows_blob = json.dumps(r['layers']).lower()
for word in ('forecast', 'predicted', 'expected reach', 'engagement'):
    check(word not in rows_blob, 'a layer row carries a forecast: %r' % word)
check(any('forecast' in x.lower() for x in r['refuses']),
      'the judge does not say it refuses to forecast')

if fails:
    print('\n'.join(fails[:20]))
    if len(fails) > 20:
        print('... and %d more' % (len(fails) - 20))
    sys.exit(1)
print('the finished piece is judged layer by layer in four states, a measured row says when it was '
      'measured, a failure names the number, the rule and the fix, nothing measured is never a pass, '
      'a video over the limit fails with the limit named, and the answer carries no forecast')
