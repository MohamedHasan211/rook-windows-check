'use strict';
/* The wording rule as a shape, not a list of phrases: the tool named within a few words of a verb
   that says it writes. A list of seven literal phrases in ui/app.js missed
   "Rook writes your copy in one click" and never looked at main.js or the core's messages at all.
   The verbs are every way of saying it writes (write, draft, generate, build, prepare, give,
   turn, produce, make, compose), in either order, and a negation anywhere in the window makes the
   sentence honest instead of a claim: "Rook does not write the copy", "Rook writes nothing of it",
   "the copy is not written by Rook". */

const WRITE = /^(writes?|writing|wrote|written|write|drafts?|drafting|drafted|generates?|generating|generated|builds?|building|built|prepares?|preparing|prepared|gives?|giving|gave|given|turns?|turning|turned|produces?|producing|produced|makes?|making|made|composes?|composing|composed|crafts?|crafting)$/i;
const NEG = /^(not|never|nothing|none|no|cannot|without|nor|neither|doesn\u2019t|doesn't|don\u2019t|don't|won\u2019t|won't|isn\u2019t|isn't|wasn\u2019t|wasn't|aren\u2019t|aren't)$/i;
/* what the tool does write, and may say it writes: the prompt, the specification, the brief. The
   rule is about his copy, and a screen saying Rook writes the prompt is telling the truth. */
const Writes = /^(prompts?|specification|spec|brief)$/i;
const ARTICLES = /^(the|a|an|your|its)$/i;
const AHEAD = 5;       // words from the name to the verb
const BEHIND = 6;      // words from the verb, through "by", to the name
const TRAIL = 2;       // words after the verb that can carry the negation ("writes nothing of it")

/* Comments are prose about the code, not the screen: an honest sentence in a comment ("the tool
   writes the prompts") must not fail the build, or the next person weakens the guard instead of
   fixing the copy. Line comments, block comments and the body of a <style> block are dropped
   before anything is read. */
function stripComments(text) {
  return String(text || '')
    .replace(/\/\*[\s\S]*?\*\//g, ' ')        // block comments
    .replace(/<!--[\s\S]*?-->/g, ' ')          // html comments
    .replace(/(^|[^:])\/\/[^\n]*/g, '$1 ')     // line comments, but not a url's //
    .replace(/<style[\s\S]*?<\/style>/gi, ' ');
}

function tokens(text) {
  return stripComments(text).split(/[^A-Za-z0-9\u2019']+/).filter(function (x) { return x; });
}

function hasNegation(t, from, to) {
  for (let k = Math.max(0, from); k < Math.min(t.length, to); k++) {
    if (NEG.test(t[k])) return true;
  }
  return false;
}

function findClaims(text) {
  const t = tokens(text);
  const out = [];
  const isName = function (i) {
    if (/^rook$/i.test(t[i] || '')) return true;
    return /^tool$/i.test(t[i] || '') && /^the$/i.test(t[i - 1] || '');
  };
  for (let i = 0; i < t.length; i++) {
    if (!isName(i)) continue;
    /* the tool, then the verb: "Rook writes your copy" */
    for (let j = i + 1; j < Math.min(t.length, i + AHEAD + 1); j++) {
      if (!WRITE.test(t[j])) continue;
      let obj = '';
      for (let k = j + 1; k < Math.min(t.length, j + 4); k++) {
        if (ARTICLES.test(t[k])) continue;
        obj = t[k];
        break;
      }
      if (Writes.test(obj)) break;            // the tool writes the prompt, which is the truth
      if (!hasNegation(t, i, j + 1 + TRAIL)) out.push({ at: i, text: t.slice(i, j + 1).join(' ') });
      break;
    }
    /* the passive, which only counts with "by" in front of the name: "the copy is written for
       you by Rook". Without the "by" the tool is the object of someone else's verb ("he wrote
       Rook a note"), which is not a claim about what the tool does. */
    if (/^by$/i.test(t[i - 1] || '')) {
      for (let k = i - 2; k >= Math.max(0, i - BEHIND); k--) {
        if (!WRITE.test(t[k])) continue;
        if (!hasNegation(t, k - TRAIL, i + 1)) out.push({ at: k, text: t.slice(k, i + 1).join(' ') });
        break;
      }
    }
  }
  return out;
}

module.exports = { findClaims: findClaims, tokens: tokens, stripComments: stripComments };
