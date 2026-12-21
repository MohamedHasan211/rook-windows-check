# -*- coding: utf-8 -*-
import re
"""The chain: a piece is made in steps, and every step writes a piece of the content.

His specification, 20 December: "the layers mustn't end with a question, it must end with a layer of
the piece of the content... every word in every line, every analysis, seo, colors, placing, and a
loooooot more, must be generated separately, or participate in the next layer generating if it has
to."

So a step is not a question put to him and not a field of a specification. Each step produces words
that go into the piece, the next step reads them, and the last step is the piece itself. He never
sees the intermediate reasoning: he sees the piece.

The type's own table is not touched. The steps are chosen from it - the ones that produce content -
and the ones that produce no words (platform, language, length, effort, slot, test) stop being steps
and become inputs above the chain, which is what they were.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# The order the piece is made in. Every key is an ingredient of the type's table, except the three
# he named on 20 December (analysis, seo, colours) and the last step, which is the piece.
ORDER = ['pillar', 'goal', 'reader', 'tone', 'promise', 'arc', 'hook_shape', 'beat_plan',
         'analysis', 'seo', 'colours', 'vertical_frame', 'shot_list', 'music', 'captions',
         'cover_frame', 'post_caption', 'result_link', 'disclosure', 'piece']

# What each step produces, in Arabic, and the one line that says what the next step does with it.
# A step that the type has no layer for is not in that type's chain.
STEPS = {
    'pillar': ('الزاوية', 'جملة واحدة تقول القطعة دي بتقول إيه عن الركيزة'),
    'goal': ('الطلب', 'سطر الطلب زي ما هيظهر في القطعة'),
    'reader': ('اللي بتكلمه', 'السطر اللي بيسمي القارئ ويكلمه'),
    'tone': ('الصوت', 'سطر واحد بمثال على النبرة، والسطور اللي بعده بتتكتب بنفس النبرة'),
    'promise': ('الوعد', 'جملة الوعد زي ما هتظهر، ومعاها شرطها'),
    'arc': ('الترتيب', 'ترتيب المقاطع مكتوب، مقطع ورا مقطع'),
    'hook_shape': ('سطر الافتتاح', 'سطر الافتتاح زي ما هيظهر على الشاشة'),
    'beat_plan': ('المقاطع', 'كل مقطع واللي بيتقال فيه بالكلمات'),
    'analysis': ('التحليل', 'لكل سطر: بيقول إيه، وليه هو في المكان ده'),
    'seo': ('السيو', 'الكلمات اللي الناس بتدور بيها، وأول سطرين زي ما يظهروا في البحث'),
    'colours': ('الألوان', 'ألوان القطعة، في حدود قواعد البراند'),
    'vertical_frame': ('المكان', 'سطر مكان لكل مقطع: الكلام بيقف فين على الشاشة'),
    'shot_list': ('اللي على الشاشة', 'كل مقطع وبيظهر فيه إيه بالكلمات، ومين اللي فيه'),
    'music': ('الصوت والموسيقى', 'سطر واحد عن الصوت، لو النوع محتاج صوت'),
    'captions': ('الكابشنز', 'الكابشنز زي ما هتتقرا على الشاشة'),
    'cover_frame': ('الغلاف', 'سطر واحد بيوصف الغلاف'),
    'post_caption': ('الكابشن', 'الكابشن زي ما هيتلزق، جاهز للنشر'),
    'result_link': ('الرابط', 'السطر اللي بيوصّل للنتيجة، لو القطعة فيها رابط'),
    'disclosure': ('الإفصاح', 'سطر الإفصاح زي ما هيظهر، لو فيه سبب يتحط'),
    'platform': ('المنصة', 'المنصة اللي القطعة بتتنشر عليها، والسقف اللي بيحكم على اللي بعدها'),
    'language': ('اللغة', 'اللغة اللي كل السطور بتتكتب بيها'),
    'length': ('الطول', 'عدد الكلمات أو الثواني اللي القطعة لازم تقف عنده'),
    'destination': ('المكان اللي بتوصل له', 'المكان اللي القطعة بتوصل له في الآخر'),
    'people': ('مين اللي بيظهر', 'مين اللي بيظهر، وحالة الموافقة'),
    'effort': ('الجهد', 'الوقت اللي محتاجه، والوقت اللي متاح'),
    'slot': ('الميعاد', 'الميعاد اللي القطعة بتنزل فيه'),
    'test': ('الاختبار', 'المتغير اللي بتقيسه، وعلامة النجاح، والمدة'),
    'type': ('الخط', 'عائلة الخط ووزنه ومقاسه والمسافات بين السطور'),
    'layout': ('الترتيب والخلفية', 'ترتيب العناصر والخلفية'),
    'piece': ('القطعة', 'القطعة الجاهزة للنشر: سطر الافتتاح، المقاطع واللي بيتقال فيها، '
                        'الكابشن، والقفل'),
}

# The ingredients that produce no words. They stay in the app as inputs above the chain and stop
# being steps: the platform and the language constrain every line, the length is arithmetic, and
# the effort, the slot and the test belong to the record, not to the piece.
INPUTS = {'platform': 'المنصة', 'language': 'اللغة', 'length': 'الطول',
          'effort': 'الجهد', 'slot': 'الميعاد', 'test': 'الاختبار'}

LAST = 'piece'

# Who is responsible for each piece of the chain: a writer, a designer, an analyst, or Rook itself.
# His rule: every piece has a man responsible for creating it.
WHO = {
    'analysis': 'analyst', 'seo': 'analyst', 'reader': 'analyst', 'goal': 'analyst',
    'test': 'analyst', 'measurement': 'analyst',
    'colours': 'designer', 'type': 'designer', 'layout': 'designer', 'vertical_frame': 'designer',
    'cover_frame': 'designer', 'cover_image': 'designer', 'image_brief': 'designer',
    'shot_list': 'designer', 'music': 'designer', 'sound': 'designer',
    'platform': 'rook', 'language': 'rook', 'length': 'rook', 'slot': 'rook', 'effort': 'rook',
    'result_link': 'rook', 'disclosure': 'rook', LAST: 'rook',
}
RESPONSIBLE = {'writer': 'كاتب', 'designer': 'مصمم', 'analyst': 'محلل', 'rook': 'روك'}

# The form of what a step returns: words, numbers, or an image. The design steps return numbers and
# Rook draws the image; no step returns a picture from a model.
FORM = {'colours': 'numbers', 'type': 'numbers', 'layout': 'numbers', 'vertical_frame': 'numbers',
        'cover_frame': 'numbers', 'cover_image': 'numbers', 'image_brief': 'numbers',
        'shot_list': 'numbers', 'music': 'numbers', 'sound': 'numbers'}
FORM_WORDS = 'كلام'
FORM_NUMBERS = 'أرقام'
FORM_IMAGE = 'صورة'



def _table_ingredients(table):
    out = []
    for L in table.get('layers') or []:
        ing = str(L.get('ingredient') or '')
        if ing and ing not in out:
            out.append(ing)
    return out


# The three steps he named on 20 December are not in any type's table: they are added to every
# chain, after the layer that writes the words, because they read those words.
NEW_STEPS = ['analysis', 'seo', 'colours', 'type', 'layout']
AFTER = 'beat_plan'


def steps(table):
    """Every step of this type's chain, in the order the piece is made in.

    Nothing is dropped: the 24 of the reel stay steps, and the ones that produce no words say in one
    line what they settle for the step that reads them. The three he named are added after the words,
    and the piece is last.
    """
    out = []
    names = {}
    for L in table.get('layers') or []:
        names[str(L.get('ingredient') or '')] = str(L.get('name') or '')
    have = _table_ingredients(table)
    order = []
    for ing in have:
        order.append(ing)
        if ing == AFTER:
            order.extend(NEW_STEPS)
    if not any(x in order for x in NEW_STEPS):
        order.extend(NEW_STEPS)
    order.append(LAST)
    for key in order:
        if key in STEPS:
            title, produces = STEPS[key]
        else:
            # a layer of a type with no Arabic wording here keeps its own name and says what it
            # settles, so the step is still a step and the next one still reads it
            title = names.get(key) or key
            produces = 'اللي الخطوة دي بتحدده، في سطر واحد، واللي بعدها بيقراه'
        out.append({'key': key, 'id': key, 'title': title, 'produces': produces})
    return out


def _answers(piece):
    return (piece or {}).get('answers') or {}


def answer_for(piece, key):
    got = (_answers(piece).get(str(key)) or {}).get('text') or ''
    if not got and key == LAST:
        # a piece written before the chain existed kept its words under 'write'
        got = (_answers(piece).get('write') or {}).get('text') or ''
    if key == LAST:
        # the words reach the screen as plain lines: a marker that survived is stripped here, not shown
        got = clean_piece(got)
    return str(got).strip()


def _brand_name(brand):
    if not brand:
        return ''
    ident = brand.get('identity') or {}
    return str(ident.get('name_ar') or ident.get('name_latin') or brand.get('name') or '').strip()


def _brand_rules(brand):
    if not brand:
        return []
    try:
        import brand_exec
        return [str(x) for x in brand_exec.prompt_lines(brand) if str(x).strip()]
    except Exception:  # noqa: BLE001
        return []


def _cap(piece):
    try:
        import rooklib
        specs = rooklib.platform_specs()
        spec = next((x for x in specs if x.get('id') == (piece or {}).get('platform')), None)
        fm = None
        if spec:
            fm = next((f for f in (spec.get('formats') or [])
                       if f.get('id') == (piece or {}).get('format')), None)
            if fm is None and spec.get('formats'):
                fm = spec['formats'][0]
        cap, _what = rooklib.cap_for(fm or {})
        return int(cap or 0)
    except Exception:  # noqa: BLE001
        return 0



# The steps that write words for the piece. His own published lines go into these, as the voice to
# write in: a description of the voice returns generic Arabic, his own lines do not.
WRITING = {'hook_shape', 'beat_plan', 'captions', 'post_caption', LAST}


def _voice_lines(piece):
    """Two or three lines he published before, quoted, as the voice the new words must sound like."""
    out = []
    try:
        import piece_memory
        brief = piece_memory.brief((piece or {}).get('pillar') or None,
                                   (piece or {}).get('topic') or None, limit=3)
        said = [str((x or {}).get('words') or '').strip() for x in (brief.get('said') or [])]
        said = [re.sub(r'\s+', ' ', x) for x in said if x]
    except Exception:  # noqa: BLE001
        said = []
    if not said:
        out.append('صوتك: مفيش سطور منشورة على السجل لسه، فاكتب بصوت البراند اللي تحت.')
        return out
    out.append('صوتك: دي سطور انت نشرتها قبل كده، والجديد لازم يطلع بنفس الصوت:')
    for line in said[-3:]:
        out.append('- «%s»' % (line[:220] + ('…' if len(line) > 220 else '')))
    out.append('من غير ما تكرر سطر منهم بالحرف، ومن غير ما تشرح الصوت: اكتب بيه.')
    return out


def step_prompt(table, step, n, of, piece, brand=None, brief=None):
    """One step of the chain: what it produces, what it reads, and what it must not do.

    It carries the answers of the steps before it, so it is pasted into a model on its own with
    nothing to follow it up. It is Arabic end to end; the brand's own rules are quoted as they are,
    because they are the brand's words and not this file's.
    """
    key = step['key']
    title, produces = step['title'], step['produces']
    L = ['الخطوة %d من %d · %s' % (n, of, title)]
    bits = []
    if piece and piece.get('platform'):
        bits.append('بتتنشر على %s' % piece['platform'])
    L.append(' · '.join(bits) if bits else '')
    if not bits:
        L.pop()
    L.append('')
    L.append('البراند: %s' % (_brand_name(brand) or 'البراند اللي القطعة دي بتتكلم بصوته'))
    subj = str((piece or {}).get('subject') or '').strip()
    if not subj and piece:
        parts = [str(piece.get('pillar_name') or piece.get('pillar') or ''),
                 str(piece.get('topic_name') or piece.get('topic') or '')]
        subj = ' — '.join([x for x in parts if x])
    if subj:
        L.append('الموضوع: %s' % subj)
    _aim = str((piece or {}).get('aim') or '').strip()
    if _aim:
        L.append('الهدف اللي انت بدأت بيه: %s' % _aim)
    cap = _cap(piece)
    if cap:
        L.append('الطول: %d كلمة كحد أقصى.' % cap)
    if piece and piece.get('platform'):
        L.append('المنصة: %s' % piece['platform'])
    L.append('')
    # what the steps before this one produced, which is what this step reads
    allsteps = steps(table)
    pos = [x['key'] for x in allsteps].index(key)
    before = allsteps[:pos]
    got = [(s, answer_for(piece, s['id'])) for s in before]
    if got:
        L.append('اللي الخطوات اللي فاتت طلّعته:')
        for s, a in got:
            L.append('- %s: %s' % (s['title'], a if a else 'مش متسجل'))
        L.append('')
    else:
        L.append('دي أول خطوة، فمفيش حاجة قبلها غير اللي فوق.')
        L.append('')
    L.append('اللي انت بتطلعه في الخطوة دي: %s.' % produces)
    if key in WRITING:
        L.extend(_voice_lines(piece))
        # the signs of machine writing, as things the words may not contain: the source list is
        # blader/humanizer's, in Arabic because this is the language the words come back in
        import humanizer
        L.append('والكلام ده ممنوع فيه:')
        L.extend(humanizer.forbids())
    nxt = allsteps[pos + 1] if pos + 1 < len(allsteps) else None
    if nxt:
        L.append('اللي بيقراه بعدك: %s.' % nxt['title'])
    L.append('')
    if key == LAST:
        L.append('المطلوب: القطعة نفسها، جاهزة للنشر، بالترتيب ده:')
        L.append('- سطر الافتتاح زي ما هيظهر على الشاشة.')
        L.append('- المقاطع بالترتيب، وكل مقطع فيه اللي بيتقال فيه بالكلمات.')
        L.append('- الكابشن زي ما هيتلزق.')
        _fact = str((piece or {}).get('fact') or '').strip()
        if _fact:
            L.append('الحقيقة اللي القطعة دي مبنية عليها، بكلامه هو: «%s».' % _fact[:400])
            L.append('القطعة كلها لازم تشيل الحقيقة دي بالمعنى، ومفيش سطر يخترع حقيقة تانية مكانها.')
        else:
            L.append('مفيش حقيقة مسجلة على القطعة دي: لو القطعة اتبنت على حاجة حصلت فعلاً، اكتبها في '
                     'خانة الحقيقة الأول.')
        if brief:
            # what the library says about this job, with an id on every card. It is printed here, in
            # the prompt that reaches the model, which is the only place evidence can change the words
            import evidence as _evidence
            L.append('')
            L.extend(_evidence.prompt_lines(brief))
        _goal = answer_for(piece, 'goal')
        if _goal:
            L.append('- القفل: آخر سطر، وبيطلب الحاجة اللي في الطلب بالحرف: «%s».' % _goal.strip()[:200])
            L.append('  القفل العام ممنوع: مفيش «جرب بنفسك» ولا «ابعتلي كلمة هدف» ولا أي قفل '
                     'ما بيطلبش الحاجة اللي في الطلب.')
        else:
            L.append('- القفل: آخر سطر، واللي عايز القارئ يعمله.')
        L.append('بين كل جزء وجزء سطر فاضي، وأجزاء الجزء الواحد ورا بعضها من غير سطر فاضي بينهم.')
        L.append('مفيش رقم من عندك: أي رقم تكتبه لازم يكون جاي من اللي فوق. ومفيش جملة بين '
                 'علامات تنصيص إلا لو اتقالت فوق بالحرف.')
        L.append('مفيش لافتة ومفيش رقم قبل أي سطر: مفيش «الافتتاحية:» ولا «المقطع الأول:» ولا «1.»، '
                 'لأن اللي بيتكتب هو اللي هيظهر على الشاشة بالحرف.')
        L.append('اللي بيرجع لي هو القطعة بس: مفيش خطوات مكتوبة، ومفيش شرح، ومفيش قايمة.')
    else:
        L.append('المطلوب: %s، في رد واحد.' % produces)
    L.append('')
    L.append('قواعد:')
    L.append('- عربي مصري، بصوت البراند وبنفس قواعده اللي تحت.')
    L.append('- جاهز زي ما هو: مفيش أقواس، مفيش «اكتب هنا»، مفيش بدائل، مفيش شرح.')
    L.append('- ممنوع ترد بملخص للمواصفات، أو بجدول، أو بإعادة التعليمات.')
    L.append('- ممنوع تسأل سؤال، وممنوع تقترح اختيارات. لو ناقصك حاجة، خدها من اللي فوق.')
    rules = _brand_rules(brand)
    if rules:
        L.append('')
        L.append('قواعد البراند زي ما هي، وبتتكلم بصوتها:')
        for r in rules:
            L.append('- %s' % r)
    return '\n'.join(L).strip()



# The words of the one-button screen. They are Arabic because he reads them, and they live here, in
# content, not in the chrome: the screens around them stay English.
# What a piece may not carry: a pipe, a fence, a bold marker, a leftover separator from a prompt
# format. A line with one of these is not a line of the piece, and showing it to him is worse than
# saying the step came back wrong.
PIECE_MARKS = ('|', '```', '**', '<<', '>>', '\t', '[](', '{{', '}}')


def clean_piece(text):
    """The piece as plain lines: markers taken out, empty lines kept as the paragraph breaks they are."""
    out = []
    for line in str(text or '').split('\n'):
        row = line
        for mark in ('```', '**', '<<', '>>', '{{', '}}'):
            row = row.replace(mark, '')
        row = row.replace('|', ' ').replace('\t', ' ')
        row = re.sub(r'[ ]{2,}', ' ', row).strip()
        if row in ('-', '--', '---', '*'):
            row = ''
        out.append(row)
    return '\n'.join(out).strip('\n')


def piece_marks(text):
    """The markers still in the words, named: empty when the piece is plain lines."""
    return [m for m in PIECE_MARKS if m in str(text or '')]


UI_WORDS = {
    'subject_label': 'القطعة دي بتتكلم عن إيه؟',
    'subject_placeholder': 'اكتب الموضوع في كلمة أو سطر',
    'run': 'اكتب القطعة',
    'running': 'بكتب…',
    'steps': 'ورّيني الخطوات',
    'fact_label': 'إيه اللي حصل فعلاً؟ سطر أو اتنين بكلامك',
    'evidence_none': 'مفيش دليل في المكتبة على القطعة دي، فأي حاجة فيها عن القارئ فرض مش حقيقة.',
    'evidence_label': 'الدليل',
    'review_btn': 'راجع القطعة',
    'approve_btn': 'موافق عليها',
    'reject_btn': 'مش نافعة',
    'verdict_why': 'ليه؟ (اختياري)',
    'said_approved': 'اتسجلت: موافق عليها.',
    'said_rejected': 'اتسجلت: مش نافعة، والسبب محفوظ.',
    'fact_ask': 'اكتب الحقيقة الأول: إيه اللي حصل فعلاً؟ القطعة بتتبني على الحاجة دي.',
    'copy': 'انسخ القطعة',
    'empty': 'لسه مفيش قطعة. اكتب الموضوع واضغط الزر اللي فوق.',
}


def ui_words():
    return dict(UI_WORDS)


def state(table, piece=None, brand=None, brief=None):
    """The whole chain for one piece: every step with its four fields, and where it stops.

    His rule: the chain is ordered and nothing may be skipped, and a chain with a piece missing is
    not a chain. So a step that something later needs and produced nothing stops the chain at the
    step that needs it, and the missing piece is named.
    """
    if not piece:
        return {'ok': False, 'why': 'No piece is open, so there is no chain to run.',
                'steps': [], 'of': 0, 'done': 0, 'piece': '', 'stop': None}
    steps_ = steps(table)
    out = []
    done = 0
    stop = None
    for i, s in enumerate(steps_, 1):
        a = answer_for(piece, s['id'])
        if a:
            done += 1
        before = steps_[:i - 1]
        gaps = [x for x in before if not answer_for(piece, x['id'])]
        who = WHO.get(s['key'], 'writer')
        form = FORM.get(s['key'], 'words')
        out.append({'id': s['id'], 'key': s['key'], 'title': s['title'],
                    'produces': s['produces'], 'n': i, 'of': len(steps_),
                    'label': 'الخطوة %d من %d · %s' % (i, len(steps_), s['title']),
                    'who': who, 'who_ar': RESPONSIBLE[who],
                    'form': form,
                    'form_ar': {'words': FORM_WORDS, 'numbers': FORM_NUMBERS,
                                'image': FORM_IMAGE}[form],
                    'prep': [x['title'] for x in before],
                    'reads': ([x['title'] for x in before] if before else ['البراند والموضوع']),
                    'blocked_by': [x['title'] for x in gaps],
                    'blocked_line': (('السلسلة واقفة هنا: ناقص «%s»' % '»، «'.join(x['title'] for x in gaps))
                                     if gaps else ''),
                    'ready': not gaps,
                    'prompt': step_prompt(table, s, i, len(steps_), piece, brand, brief),
                    'answer': a,
                    'evidence_ids': ([str(x) for x in ((brief or {}).get('source_ids') or [])]
                                     if (brief and s['key'] in WRITING) else [])})
        if gaps and stop is None:
            stop = {'at': s['title'], 'id': s['id'], 'missing': [x['title'] for x in gaps],
                    'line': 'السلسلة واقفة عند «%s»: ناقص «%s»'
                            % (s['title'], '»، «'.join(x['title'] for x in gaps))}
    ev = {'status': (brief or {}).get('status') or 'skipped',
          'brief_id': (brief or {}).get('brief_id') or '',
          'source_ids': [str(x) for x in ((brief or {}).get('source_ids') or [])],
          'collection_ids_searched': (brief or {}).get('collection_ids_searched') or []}
    return {'ok': True, 'words': ui_words(), 'steps': out, 'of': len(steps_), 'done': done,
            'evidence': ev,
            'last': LAST, 'piece': answer_for(piece, LAST), 'stop': stop,
            'inputs': [INPUTS[k] for k in ('platform', 'language', 'length')
                       if k in INPUTS]}
