# Rook — notes for the next builds

Shipped: 1.3.0 (rook-1.3.0.zip). Not part of the shipped zip; these are the tree's notes.

---

## What Rook is, for the rest of its life

His instruction: do not build an unlimited tool just because the intelligence behind it is unlimited. Build the ultimate one. Constraints are welcome; there is no limitation on agility, decisions or development. So the limits are the design, not the budget.

**What it does not do, by decision**
- It does not make content.
- It does not schedule or publish. The platforms do that better, and it never touches his accounts to write.
- It does not build an analytics dashboard. Meta's own is better and always will be.
- It does not become a CRM, a notes app, a chat, or a second place to keep things.
- It does not show him ten numbers. One opinion at a time.

**What it does, which is the whole product**
Every day it tells him the single next thing that moves the brand, and it remembers why.

**The memory is the moat.** It is the only part no other tool can copy: his record — what he published, what he avoided, which objections he heard, which slot he kept breaking, what he said he would do and did not. After six months it can tell him the thing he keeps avoiding. No off-the-shelf tool can say that, because no off-the-shelf tool has his history.

**The test for every feature:** does it make the daily decision truer, or the memory richer? If neither, it does not go in.

## The principle everything below obeys: it moves with him

His question: how will it learn this, how will it handle the demand. He said plainly that today he is at stage zero, and in a week, in ten days, in three days, he will not be at stage zero. Literally. So the tool must not be built for the stage he is in tonight, and the moving has to be structural, not a settings change.

- The stage is read from his numbers every time, never stored as a setting. If his numbers say growth in a week, it is a growth tool that day, with no update and no switch to flip.
- What changes with the stage: what the day's work is, what the week is for, and what "stuck" means. Each is a function of the stage, never a constant.
- What never changes: it reads his numbers, it says where he is, and it gives him one thing.
- What it learns from is his own record — the objections he wrote down, what he published outside the slot, the gap between planned and actual mix. That is the only learning available to it, and it is enough.
- What it cannot know is anything he never recorded. It says unknown rather than inventing.
- The test to build against: if he doubles his numbers tomorrow, nothing in the app should need reconfiguring for the screen to still be right.

## Build next: the month layer and the pipeline (chapter 238, layers 1 and 2)

His complaint: the book covers planning and preparation for the coming month and he did not understand it. The chain has to be visible on screen, not stored.

**Month layer**
- Annual anchor: one line for the year.
- Month: a theme line, and the topics under it.
- Every topic carries its pillar. That is where the week's planned mix gets its source.
- A week's slot takes a topic, not a bare pillar; the pillar comes with the topic.
- One visible spine, in this order: annual anchor → this month's theme → the month's topics → this week's slots → today. Every row is what the row under it was chosen from.
- Honesty states, never filled in: "Theme set, no topics yet", "No theme for this month", "No anchor for this year".

**Pipeline**
- Ten stages, each with an owner and a time box: idea, brief, capture, edit, caption and language check, review, schedule, publish check, reply.
- A piece carries its current stage and when it entered it. Age against the time box decides stuck.
- Screen shows stage, owner, time in stage, and the box it is over.
- The book's finding, on screen: in small accounts the bottleneck is approval, not filming. A piece sitting in review says it is waiting on a decision, not on work.

**The rhythm is a default, not a rule — his fear, stated**
His words: he does not want the tool planning the brand into random posts, or into "today and this week we had a fixed number of posts and very specific topics". Circumstances are variable, so the brand has to have enough in it to handle that. The distinction he drew himself is the one to build on: a fixed plan that is imposed, versus a rhythm that changes when circumstances change. He wants the second, and he will test for it.

- The cadence number is a floor from his capacity, not a target to hit, and it is labelled that way on screen.
- Any day's slot can be overridden without friction. Posting something that was not in the slot is normal, not a deviation to be corrected.
- An override is recorded and feeds the review, not a score. The tool never makes him feel late.
- The reactive slot stays empty by design, and an empty week is as easy to run as a planned one.
- When the same override repeats, that is a signal the rhythm is wrong, and the tool says so instead of keeping the stale rhythm. A rhythm that never changes is the failure he is describing.
- The month theme is the same shape: a direction, not a cage. Topics under it can be added, dropped or replaced inside the month without reopening the theme.

Do not cut until both are in and the screens have been looked at. One build, not two.

---

## Build after that: Rook sees for itself instead of taking his word

His words: the tool tells him what he published and what he did not, but it is taking his word for it. He could lie, he could be wrong. He wants Rook to go and see.

**What it reads**
- His accounts, to confirm what is actually published rather than trusting the log he types.
- Platforms are a list he ticks, not a list anyone hands him. Today the brand is on TikTok only; tomorrow he opens Facebook and just selects it. Multi-select, and each tick brings that platform in. The config stays data — address, pages, fields — so a tick is a row, not a rebuild; but the entry point is his list and his ticks.
- What happens the moment he ticks one: the tool walks him through adding it step by step rather than expecting him to configure it and come back correct; at the end it confirms it is looking at the right account (the brand page, not a personal profile, or whichever he says); until that confirmation the platform stays marked not yet connected and none of its numbers are used; and un-ticking it never loses what was already read from it. The guided setup is part of the feature, not documentation.
- Two identities: his personal account and the brand page. Both readable, and a piece attributable to the right one.
- Analytics of each, not only the existence of the post.
- Through a browser on his laptop in a profile he is already signed into. He picks the browser; do not assume one.
- Read-only: never posts, never likes, never follows, never clicks through to anything.

**Constraints that shape the design**
Facebook, Instagram and TikTok fight automation and an account can be flagged, so the design is conservative by construction:
- Use his existing signed-in profile. No fresh automated profile, no headless browser, no stored passwords.
- Once a day at most, at a time that moves inside a window he sets. A fixed hour is itself a pattern, so the time is randomised inside the window and never the same minute twice: 22:00 one day, 22:05 the next, 21:45, 21:15, and it may fall early morning or midday. The window is his; the pick is the tool's. Never poll.
- Human-paced: one page at a time, real waits, no parallel requests, no rapid navigation.
- Stop immediately on any challenge, checkpoint or unusual-activity page and tell him. Do not work around it. A blocked read is a report, not a problem to solve.
- Every number carries where it came from and when. A number it could not read stays unknown, never zero.

**Two identities, one piece**
A post on his personal account and a post on the page are different records even when the content is the same. Keep them separate, and let him mark which one a piece went out as.

**When the read and his log disagree — the rule, decided, not to be re-litigated while building**
- The read wins on facts. If the read says the post is not on the page and he logged that it is, the post is not on the page. The platform is the record of what happened; his log is the record of what he meant to do. The observed number is the number, and his entry becomes the claim the read contradicted.
- His log still wins on intent, which the platform cannot see: why he made it, what he was testing, what the objection was.
- Never merge the two silently, and never quietly overwrite his entry with the read. Where they disagree, show both, say which is which, and let him resolve it. A disagreement is information, not an error to clean up.

**Fallback**
For platforms it cannot read, manual entry, and the tool must show clearly which numbers it read itself and which he typed. That distinction is the whole point of the request.
