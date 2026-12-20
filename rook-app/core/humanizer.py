# -*- coding: utf-8 -*-
"""What the words may not contain: the signs of machine writing, in his language.

The list is not ours. It comes from blader/humanizer (MIT), a skill that strips the marks of AI
writing, whose patterns are drawn from Wikipedia's "Signs of AI writing". The patterns are theirs;
the wording here is Egyptian Arabic, because what the model is asked for and what he reads are
Arabic, and an English list of forbids would be a list he cannot check.

Three jobs:
  * `forbids()` - the list as lines the writing steps carry, so the model is told before it writes;
  * `check(text)` - the same list run over what came back, naming the line that broke it;
  * `judge(text)` - one sentence, in Arabic, naming the first line that broke a rule, or nothing.

The voice sample stays first in the prompt, ahead of this list: his own lines do more than any list
of forbids, and a list of forbids alone returns a text that avoids everything and says nothing.
"""
import re

# Their file is vendored untouched at vendor/humanizer/SKILL.md, with its MIT licence beside it.
# The Arabic in this file is ours: it names the same patterns for a language the source was not
# written for, and it lives here so the two can never drift into one another.
SOURCE = ('blader/humanizer 5.0.2 (MIT, Copyright (c) 2025 Siqi Chen), vendored at '
          'vendor/humanizer/SKILL.md; the pattern list is drawn from Wikipedia\'s "Signs of AI writing"')
VENDORED = 'vendor/humanizer/SKILL.md'

# Each pattern: the number it carries in the source, the Arabic forbid the prompt prints, and what
# the checker looks for. `weak` marks the ones that are a fault only in company, as the source does:
# one dash, one hedge, one passive sentence proves nothing.
PATTERNS = [
    {'n': 1, 'weak': False,
     'ar': 'متقولش «مش مجرد كذا، ده كذا» ولا «مش بس… لكن»: قول الحاجة مرة واحدة، بالاسم.',
     're': r'مش\s+(بس|مجرد)|أكتر\s+من\s+مجرد|مش\s+كذا\s*[،,]?\s*لكن|لا\s+يقتصر\s+على'},
    {'n': 2, 'weak': False, 'last_only': True,
     'ar': 'متقفلش بسطر حكمة بيعيد اللي قلته: مفيش «وده اللي يهم» ولا «دي الحقيقة» ولا «باختصار».',
     're': r'(وده|وده\s+اللي|دي)\s+(اللي\s+)?(يهم|الحقيقة|القصة)|باختصار|في\s+الآخر|خلي\s+بالك\s+من\s+دي'},
    {'n': 3, 'weak': False,
     'ar': 'مفيش كلام بيبان عميق: «في جوهره»، «اللي يهم فعلاً»، «العملة الحقيقية»، «الحكاية أعمق».',
     're': r'في\s+جوهره|اللي\s+يهم\s+فعلا|العملة\s+(الحقيقية|اللي)|الحكاية\s+أعمق|المعادلة\s+الحقيقية'},
    {'n': 4, 'weak': False,
     'ar': 'مفيش تمهيد قبل الكلام: «تعالى أقولك»، «خليني أقولك حاجة»، «هنا تبدأ الحكاية»، «استعد».',
     're': r'تعالى\s+(أقولك|نتكلم)|خليني\s+أقولك|هنا\s+تبدأ|استعد|قبل\s+ما\s+نبدأ|هنا\s+بقى'},
    {'n': 5, 'weak': False,
     'ar': 'متردش على اعتراض محدش قاله: مفيش «مش بقول إن»، «متقولش إني»، «بعض الناس هيقول».',
     're': r'مش\s+بقول|متقولش\s+إني|بعض\s+الناس\s+هيقول|مش\s+عايز\s+أقول|حد\s+هيقول'},
    {'n': 6, 'weak': True,
     'ar': 'متجمعش تلاتة لمجرد التلاتة: لو العنصر مش بيضيف حاجة، شيله.',
     'triad': True},
    {'n': 7, 'weak': True, 'repeat_open': True,
     'ar': 'متكررش نفس بداية الجملة في سطرين ورا بعض.',
     're': None},
    {'n': 8, 'weak': True,
     'ar': 'مفيش شرطة طويلة (—) بين الجمل: استخدم كلمة بتقول العلاقة.',
     're': r'—|–|--'},
    {'n': 9, 'weak': True,
     'ar': 'متراكبش التحفظات: «قد ربما»، «من المحتمل جدًا أن»، «يمكن القول بأن».',
     're': r'قد\s+ربما|من\s+المحتمل\s+جدا|يمكن\s+القول\s+بأن|قد\s+يمكن|ربما\s+قد'},
    {'n': 11, 'weak': True,
     'ar': 'سمّي اللي عمل الحاجة بدل المبني للمجهول اللي بيخفي الفاعل.',
     're': None},
    {'n': 12, 'weak': False,
     'ar': 'مفيش كلمات فاضية من نوع «جدير بالذكر»، «علاوة على ذلك»، «في عالم اليوم»، «بشكل كبير».',
     're': r'جدير\s+بالذكر|من\s+الجدير|علاوة\s+على\s+ذلك|في\s+عالم\s+اليوم|بشكل\s+كبير|لا\s+يخفى\s+على\s+أحد|تجدر\s+الإشارة'},
    {'n': 13, 'weak': False,
     'ar': 'متعظّمش الحاجة: مفيش «علامة فارقة»، «نقلة نوعية»، «يفتح آفاق»، «بيغيّر قواعد اللعبة».',
     're': r'علامة\s+فارقة|نقلة\s+نوعية|يفتح\s+آفاق|بيغير\s+قواعد|يغير\s+قواعد|إنجاز\s+تاريخي'},
    {'n': 14, 'weak': True,
     'ar': 'قول العلاقة بالاسم، مش «مرتبط بـ» و«يرتبط ارتباطًا وثيقًا».',
     're': r'مرتبط\s+ب|يرتبط\s+ارتباط|على\s+صلة\s+ب'},
    {'n': 15, 'weak': False,
     'ar': 'مفيش «مما يعكس» و«مما يؤكد» و«مما يبرز»: دي تفسير ملزوق على الحقيقة.',
     're': r'مما\s+(يعكس|يؤكد|يبرز|يدل\s+على|يظهر|يشير\s+إلى)|في\s+إشارة\s+إلى'},
    {'n': 16, 'weak': False,
     'ar': 'مفيش لغة إعلانات: «لا يفوتك»، «الأفضل على الإطلاق»، «تجربة لا تُنسى»، «في قلب».',
     're': r'لا\s+يفوتك|الأفضل\s+على\s+الإطلاق|لا\s+تنسى|تجربة\s+فريدة|في\s+قلب\s+ال|مذهل'},
    {'n': 17, 'weak': False,
     'ar': 'متنسبش كلام لجهة مجهولة: مفيش «يقول الخبراء»، «يرى المتخصصون»، «أثبتت الدراسات» من غير مصدر.',
     're': r'يقول\s+الخبراء|يرى\s+المتخصصون|أثبتت\s+الدراسات|يشير\s+الخبراء|حسب\s+الخبراء'},
    {'n': 18, 'weak': True,
     'ar': 'قول «هو» و«عنده» بدل «يمثل» و«يعد بمثابة».',
     're': r'يعد\s+بمثابة|يمثل\s+بمثابة|يأتي\s+بمثابة'},
    {'n': 19, 'weak': True,
     'ar': 'مفيش نجوم ولا عريض حوالين الكلام.',
     're': r'\*\*|__'},
    {'n': 21, 'weak': True,
     'ar': 'مفيش علامات تنصيص مزخرفة: استخدم " العادية.',
     're': r'[“”‘’]'},
    {'n': 22, 'weak': False,
     'ar': 'مفيش أثر للمساعد: «بصفتي نموذج»، «كمساعد»، «أتمنى أن يكون ده مفيد»، «هل تحب أن».',
     're': r'بصفتي\s+(نموذج|مساعد)|كمساعد|أتمنى\s+أن\s+يكون|هل\s+تحب\s+أن|هل\s+تريد\s+أن|لو\s+عايز\s+أقدر\s+أساعد'},
    {'n': 23, 'weak': False,
     'ar': 'مفيش اعتذار عن معرفة: «حتى تاريخ»، «لا أملك معلومات»، «في بياناتي».',
     're': r'حتى\s+تاريخ|لا\s+أملك\s+معلومات|في\s+بياناتي|لا\s+أستطيع\s+الوصول\s+إلى'},
    {'n': 25, 'weak': False,
     'ar': 'متكتبش عن الكتابة نفسها: «في السطور الجاية»، «ده النص»، «زي ما قلنا فوق».',
     're': r'في\s+السطور\s+(الجاية|القادمة)|ده\s+النص|زي\s+ما\s+قلنا|كما\s+ذكرنا|في\s+الفقرات\s+القادمة'},
    {'n': 26, 'weak': True,
     'ar': 'متعيدش تشرح حاجة القارئ عارفها: «كما تعلم»، «من المعروف أن».',
     're': r'كما\s+تعلم|من\s+المعروف\s+أن|كما\s+هو\s+معروف'},
]

TRIAD = re.compile(r'(\S+(?:\s+\S+){0,2})\s*،\s*(\S+(?:\s+\S+){0,2})\s*،\s*و(\S+(?:\s+\S+){0,2})\s*[.؟!]?$')


# "What to protect" from the source, as checks rather than advice: a quotation has to be one he said,
# a number has to be one the steps above settled, and the close has to carry the action the goal step
# asked for. A pattern list alone would happily cut the number that made the point.
PROTECT_RULES = {
    'number': 'الرقم اللي في القطعة لازم يكون جاي من اللي فوق: مفيش رقم من عندك.',
    'quote': 'الكلام اللي بين علامات تنصيص لازم يكون كلام اتقال فوق، بالحرف.',
    'action': 'القفل لازم يطلب الحاجة اللي في الطلب: مش قفل عام.',
}

_NUM = re.compile(r'[0-9\u0660-\u0669]+(?:[.,][0-9\u0660-\u0669]+)*')
_QUOTED = re.compile(r'[«"]([^»"]{3,120})[»"]')


def _tokens(text):
    return set(m.group(0).replace(',', '.') for m in _NUM.finditer(str(text or '')))


def _line_with(text, token):
    for line in str(text or '').split('\n'):
        if token in line:
            return line.strip()
    return str(text or '').strip()[:120]


def protect(text, sources='', action=''):
    """The checks the source calls the harder half. `sources` is what the steps above settled: a
    number or a quotation that is not in it was invented. `action` is the goal step's own words: a
    close that does not carry them is the generic close, however well it is written."""
    out = []
    body = str(text or '')
    src = str(sources or '')
    known = _tokens(src)
    for num in _tokens(body):
        if num not in known:
            out.append({'line': _line_with(body, num), 'n': 0, 'rule': PROTECT_RULES['number'],
                        'why': 'الرقم %s مش في اللي الخطوات اللي فاتت طلّعته' % num})
    for m in _QUOTED.finditer(body):
        quoted = m.group(1).strip()
        if quoted and quoted not in src:
            out.append({'line': m.group(0), 'n': 0, 'rule': PROTECT_RULES['quote'],
                        'why': 'الجملة دي مش موجودة في اللي فوق'})
    if action:
        rows = [x for x in body.split('\n') if x.strip()]
        last = rows[-1] if rows else ''
        words = [w for w in re.findall(r'\S+', str(action)) if len(w) > 3][:6]
        if last and words and not any(w in last for w in words):
            out.append({'line': last, 'n': 0, 'rule': PROTECT_RULES['action'],
                        'why': 'القفل ما بيطلبش الحاجة اللي في الطلب: «%s»' % str(action)[:80]})
    return out

def forbids():
    """The list as the prompt prints it: one line each, Arabic, in his words."""
    return ['- ' + p['ar'] for p in PATTERNS]


def _lines(text):
    return [x.strip() for x in str(text or '').split('\n')]


def check(text, action=''):
    """Every line that breaks a rule, with the rule: the line itself, so he can see it.

    `action` is the goal step's words. A close that carries the action is a close, not a one-line
    closer: the pattern is read against what the piece was asked to do, never banned on its own.
    """
    out = []
    rows = [x for x in _lines(text) if x]
    last = rows[-1] if rows else ''
    for i, line in enumerate(rows):
        for p in PATTERNS:
            if p.get('last_only'):
                if line != last:
                    continue
                # a reel's close is the beat the goal asked for: if it carries that action, it stands
                if action and any(w in line for w in re.findall(r'\S+', str(action)) if len(w) > 3):
                    continue
            hit = False
            if p.get('re'):
                hit = bool(re.search(p['re'], line))
            elif p.get('triad'):
                hit = bool(TRIAD.search(line))
            elif p.get('repeat_open') and i > 0:
                a = rows[i - 1].split()
                b = line.split()
                hit = bool(a and b and len(a) > 1 and len(b) > 1 and a[:2] == b[:2])
            if hit:
                out.append({'line': line, 'n': p['n'], 'rule': p['ar'], 'weak': bool(p.get('weak'))})
    return out


def judge(text, action='', sources=''):
    """One sentence naming the first line that broke a rule, or nothing when the words are clean.

    A weak pattern alone is not a fault, so it is only named when a strong one sits in the same text.
    """
    hits = check(text, action) + protect(text, sources, action)
    strong = [h for h in hits if not h.get('weak')]
    if not strong:
        return ''
    first = strong[0]
    return ('السطر ده بيشيل علامة من علامات الكتابة الآلية: «%s» — والقاعدة: %s'
            % (first['line'][:120], first['rule'].replace('- ', '')))
