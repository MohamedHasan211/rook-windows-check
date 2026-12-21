# Rook Charter

The agreements about this tool, in one file, so nobody has to rebuild them from a conversation.

**Status:** living document. The tick list in §1 is the work queue. Every item is marked with one of four states and nothing else.
**Owner of the agreements:** Mohammed Hassan. Where a decision was mine and he accepted it, §12 says so and gives the reason he accepted.
**Scope of this file:** the tool only. The other work (Ain, the standalone Burhan, Marsad, the Rakza identity) is stood down by his instruction, §9.

## How to read this file

**States.** Four only, no shades between:

| State | Means |
|---|---|
| `WORKS` | Built, and proven by the tree, the release, or a reviewer's proof. Not "someone said so". |
| `UNPROVEN` | Built, but nothing here proves it on his machine. Named with what is missing. |
| `NOT BUILT` | Agreed, not built. §11 gives the steps in order. |
| `DROPPED` | Decided against. §13 gives the reason. |

**Citations.** Every claim ends with where it comes from: his message, a message to him, a reviewer's report, a release, or a tree revision. Times are Cairo (EET).

**Two kinds of citation, kept apart:**
- `his words, 16 Dec 19:30` — his own text, quoted.
- `his message as main read it, 16 Dec 20:28` — his message arrived as an attachment and its text was not preserved in the record; what follows is my parent's contemporaneous reading of it. §14 explains why this matters and how much of the record is like this.

**Rule for whoever edits this:** an item moves out of `NOT BUILT` only with evidence named in the item, and never because a message says it is done.

---

## §0 The tool's responsibilities

This is the wording main gave him at 00:22 on 17 December, and it is the section every later decision is checked against. `main → him, 17 Dec 00:22, verbatim`

### What it is responsible for

1. Deciding the shape of a piece before it is written — the type, the platform, the language, the hook — and stating every decision with its reason.
2. Judging the piece once it is finished: measuring it, and naming what does not hold with its number and the rule behind it.
3. Keeping his record: every piece, its date, its numbers, and the source of every number.
4. Reading his accounts and turning them into indicators and decisions, with the number each decision rests on and how many posts that number covers printed beside it.
5. Reminding him of the work.
6. Guarding the kit: the colours, the fonts, the licences.
7. Saying "I do not know" and recording the gap instead of guessing.
8. Refusing to let a piece go out that breaks one of its own rules.
9. Writing the prompts — on what we agreed: the templates, the rules and the layers — and every prompt it produces carries its source.
10. Developing itself: the tools attached to it collect data and information, and it uses them to improve Rook — its rules, its layers and its prompts.

Items 9 and 10 are his words at 00:28, in the same register as the eight above. `his words, 17 Dec 00:28`

**Item 10 was open from 00:29 on 17 December, and he answered it on 19 December at 18:26:** «ومرصد بيطور الاداة تلقائيا دون اذن» — the Marsad develops the tool automatically, without asking him each time. That supersedes the approval step for *code*, and only for code: a rule proposal drawn from his own readings still goes to him (item 21), because that one changes what the tool says about his brand, not how the tool works. `his words, 19 Dec 18:26; main → the builder, 19 Dec 18:26`

**The condition he was told, in the same breath, and it is part of the agreement:** any change Rook makes to itself passes the same suite that guards a release, and a change that fails is put back to the build it replaced, on its own, without him doing anything. Without that the first bad change kills the tool he works in. `main → him, 19 Dec 18:26, and repeated to the builder`

### What it is not responsible for

1. Whether the piece succeeds. Nobody can promise that.
2. Writing his words for him.
3. Signing in as him, sending, or publishing on his behalf.
4. Inventing a number or a source.
5. Taking any decision he keeps for himself: the price, what is said to a client, and what gets published.

**And it answers to him, not to itself** — which is why every decision it takes is shown with what it was built on.

### The part that does item 4: the reader

Its job is one recorded reading per platform — the account, the pages, the posts and their numbers, the analysis and the analytics — with the page it read and the date. `main → him, 17 Dec 00:15, verbatim`

Its eight responsibilities:

1. It goes to the analytics page or the profile and reads the numbers it can see.
2. It records every number with its source: the page name, the date and the time.
3. If the page changed or it cannot understand it, it says "I do not know this screen" and records it as a gap — it does not guess.
4. If a verification, a captcha or a warning appears, it stops at once, writes what it saw, and does not try again.
5. One reading per platform per hour, at human speed.
6. It may not write, publish, send, change a setting, or press any button other than navigation.
7. It does not sign in with a password of its own — he signs in, and it only reads.
8. It states no expectation and no estimate. What was not read does not exist.

The four that turn it from a reader into the thing that feeds decisions, added the same night:

9. It reads every post that went up — not the account total — and that post's own numbers: reach, engagement, saves, shares, comments, and the time it went out.
10. It computes the indicator from those numbers by a written rule with a source, and says what the rate is a rate of.
11. That reading is what feeds the tool's decisions: which type works, which opening gets engagement, which time is better — and every decision keeps the number it rested on written beside it.
12. If a post has no numbers, it says "there are no numbers for this post" and records it as a gap — it does not use another post's number in its place.

`main → him, 17 Dec 00:20, verbatim`

### Why it may read his accounts and never write to them

He ordered the reading and forbade the writing, and the order came in two steps that must be kept together, because a later reader who finds only the first would build the wrong thing:

1. **First he refused the browser entirely:** the tool would not open a browser or touch any of his accounts, not now and not in a later version, unless he asked for it in his own words. `main → him, 17 Dec 00:09, and repeated as final at 00:09`
2. **Then he asked for it in his own words, and main took it:** the tool opens a browser window inside itself, he signs in himself, and the tool reads the numbers from the analytics page — reading only, and it is forbidden to post, change a setting, send a message, or press any button except navigation. `main → him, 17 Dec 00:11, verbatim`
3. **The risk was named before it was built:** the platforms treat any automated reading as a violation and can stop the account, so the limit is one reading an hour at most, at human speed, and on any check or warning it stops immediately and tells him rather than trying to get past it. `main → him, 17 Dec 00:11`

The reason in one line: **the risk is in writing, not in reading.** Nothing in the tool writes on his behalf, so nothing in it can publish for him, message a client for him, or change an account for him. `main → him, 16 Dec 02:04`

---

## §1 The tick list

One line per item. Tick by changing the state, then fill the evidence in §11.

**The tool itself**
1. `WORKS` — The app installs and runs on Windows from a published release (v2.0.1).
2. `WORKS` — The daily loop: log a piece, read it back, the reading carries its platform and its number.
3. `WORKS` — The gate refuses a hashtag, a piece over its cap, and a piece with no number, on both the logging path and the check path.
4. `WORKS` — The draft check names what to change and says "cannot check" where it cannot.
5. `WORKS` — The chain from year to today, and the month steering the day's topic.
6. `WORKS` — The stamp: date, rulebook version, and who decided what.
7. `WORKS` — The ask/rhetorical question decided by two buttons, recorded with who answered.
8. `UNPROVEN` — The head of the line, 2.6.4, is published and nobody has said it opened on his machine. 2.6.3 is the install he was pointed at (see §16).
9. `UNPROVEN` — Tray quit, and every other Windows-only behaviour.
10. `UNPROVEN` — The platforms' real numbers read against their live pages.
11. `WORKS` — English chrome: every screen label and status line is English, and Arabic appears only inside the content.
11b. `WORKS` — English enforced as a rule: the guard was closed in 2.5.1 (§16).
12. `WORKS` — Three pick lists: content type (87 in 2.1.0), platform, content language.
13. `UNPROVEN` — The tool decides the hook and states it in the prompt, for every type. Ownership is on every layer; the hook's own line is proven on one type.
14. `WORKS` in part — One prompt per layer, per type, plus the assembly prompt, on screen in 2.1.0. `NOT BUILT`: a layer checked before the next opens.
15. `WORKS` — One file per type, no copy-paste: 87 files, 1,762 layers, zero identical prompts or preparations (see 35 and 41). The 70 in this item's old wording is superseded.
16. `UNPROVEN` — The judge names the layer that failed. Built in 2.2.0 and held back tonight: on video it measures one pixel, and it wipes the pasted words.
17. `UNPROVEN` — The intake: image or video in, words pasted. Built in 2.2.0, not shippable tonight.
18. `WORKS` — The sources library: rule, source and the measured date on every row, since 2.5.1 (§16).
19. `UNPROVEN` — The monitor: in the tray, running 24 hours with a self-varying read time (2.5.1 and 2.6.3, §16). Not seen on his machine.
20. `UNPROVEN` — Following his accounts: the reader, a browser window inside Rook he signs into himself (2.5.1, §16). Six platforms in the picker, ten recognised. **It opened white on his machine** — see §15.9: the window was blank by construction, fixed in the tree on 17 Dec, not published, and still not seen working on Windows.
21. `NOT BUILT` — Growth: rule proposals from his own readings, approved before they take effect.
22. `WORKS` — The market words bank inside the tool: 168 phrases with sources, carried in 2.5.1 (§16).
23. `WORKS` — "It remembers" what he typed himself (1.4.2). Reading his platforms to remember what happened is item 19.

**The brand kit**
24. `WORKS` — The mark is in the tree in the kit's inks (sallam, three colours, mono on its own inks).
25. `UNPROVEN` — The screens read the kit's colours; today they show the hexes and do not use them.
26. `NOT BUILT` — Font files ship with the kit.
27. `WORKS` — The type decision: a work family at 400 and 700, plus one calligraphic accent once per piece — Amiri, carried in 2.5.1 and checked at startup since 2.6.3 (§16).
28. `NOT BUILT` — The accent's one-use-per-piece limit enforced by the type layer.

**The rules of the work**
29. `WORKS` — The layer contract is written and is what the layer work is built against (§3).
30. `WORKS` — Provenance: book chapter and section, or a named non-commercial source with URL and date, or a tool rule with its reason (§4).
31. `WORKS` — Judgement never passes by silence (§5).
32. `WORKS` — The scope order: Rook only (§9).
33. `WORKS` — This file exists and is read before Rook work starts.

**Added 19 December, his words at 18:22–18:26** (four things, and he confirmed the count of the first three himself):
34. `UNPROVEN` — The update asks on its own, once at launch, in the background: one line when there is something newer, said once for that version, nothing at all when there is not, and silence when the check cannot answer. Built in 2.6.11; proven in a real window on Linux, not yet on his machine.
35. `UNPROVEN` — The daily run produces something with the window closed: the market read needs no browser, no window and no account. Built in 2.6.11; the reader's own rule is untouched — no window opens on his screen, and a closed window at a platform's slot is still one recorded gap.
36. `UNPROVEN` — Rook's own Marsad: who competes, what his field is discussing, and which numbers make a topic worth a piece, with the outlet, the page and the day it was read beside every judgement, and a judgement with no source refused rather than softened. Built in 2.6.11.
37. `NOT BUILT` in part — Rook changes Rook: the gate (the release suite, the load gate, the python suite), the swap through the updater's own mechanism with the replaced build kept, and the rollback on the next start when the change fails its own check. Built and proven in 2.6.11. **Not built:** the part that writes a proposal from the model, and the mode that applies one — the shipped default is `propose`, which changes nothing. His word is "without permission"; the first build carries the gate and the way back, not the hand that writes the change.

**Added 16 Dec, 21:00 to 23:55. These supersede nothing above; where they change an earlier line, the change is named.**
34. `WORKS` — 2.0.2 published as a normal release, and the update reads his releases by itself, with no folder to pick. `main → him, 16 Dec 21:09`
35. `WORKS` — 2.1.0 published: 87 content types, 1,762 layers, 16 to 37 layers per type, and every layer names who decides it. 1,389 decisions are his, 373 the tool's. `main → him, 16 Dec 22:09 and 22:22` **This supersedes item 15's seventy: the list is 87. §14 carries the discrepancy.**
36. `WORKS` — 2.1.1 published: the blank window fixed, and 2.1.0 left as a prerelease. `main → him, 16 Dec 23:40`
37. `UNPROVEN` — Piece one: the piece judged by measuring, four states, the refusals on screen. Carried in 2.5.1 (§16); the two defects that held it back at 2.2.0 were fixed before that release. Not seen on his machine.
38. `UNPROVEN` — Piece two: the reminder. Carried in 2.5.1 (§16). Not seen on his machine.
39. `UNPROVEN` — Piece three: the material bank, and since 2.6.3 its rule is enforced at the gate: a file without licence, date and origin is refused with the missing fields named (§16). Not seen on his machine.
40. `UNPROVEN` — Piece four: following his accounts, read only: a browser window inside Rook, he signs in himself, it reads (2.5.1, §16). The reader has not been run on a real signed-in page.
41. `WORKS` — The layer tables passed their own check: 87 types, zero identical prompts, zero identical preparations between any two types. `main → him, 16 Dec 22:22`

---

## §2 What the tool is, and what it is not

**It is a brand-management tool.** It designs a piece of content before he writes it, and judges it after. It is the last gate before publishing, and its verdict is what he relies on.

His own framing, in order, as the tool took shape:

- "The tool does not make content. The tool decides what to make, and why." It reads the numbers, and puts out one decision: today do this, from this pillar, in this shape, because we are at this stage. He executes. `main → him, 16 Dec 02:04`
- "Rook doesn't write. But it gives you a prompt ready to copy." Inside it: what the piece must say, to whom, the shape, the length, the hook, and his rules. `main → him, 16 Dec 02:34`
- The one-line function, written at his request and unchanged since: "It tells you every day the one thing that moves the brand, and remembers why." `main → him, 16 Dec 02:28`
- Four layers, and no fifth: the brand and its rules, the chain from year to today, the reality it reads for itself, and the memory. `main → him, 16 Dec 02:31`

**What it is not:**
- It does not write his copy. He rejected that reading flatly: the tool will not be able to write his content, so its job is to design the piece and judge it. `his message as main read it, 16 Dec 20:12`
- It does not run the tests that need other people's eyes. The squint test and the five-second test with five people are prompts it writes for tools he uses elsewhere. `his message as main read it, 16 Dec 20:28`
- It is not a dashboard, not a scheduler, not a CRM, not a chat. `main → him, 16 Dec 02:28`
- It does not judge with taste from one example. His warning: if the tool becomes an expert on the one design he sent, it will be caught out on the other types. `his message as main read it, 16 Dec 20:43`

**But it does judge.** This is the correction that mattered most, and I had it wrong first. I told him the judgement moved to another tool. He corrected it: the tool is the judge — it does not write and does not test, but it is the last door before publishing. `his message as main read it, 16 Dec 20:30; main → him, 16 Dec 20:31`

I accepted it with a reason I still hold: without the judgement the tool is a prompt machine, and nothing stops the model from failing one of the layers and the piece going out anyway. `main → him, 16 Dec 20:31`

**Consequence that follows from this, and is not optional:** the verdict must name the layer that failed, not "not suitable for the brand". A verdict that does not name the layer makes him redo all of them. `main → him, 16 Dec 20:31`

---

## §3 The layer contract

### 3.1 What a layer is

He asked the question directly: fourteen was an example, not the answer — what matters is what makes a thing worth being a layer at all, and what guarantees a layer hits its goal. `his message as main read it, 16 Dec 20:43`

The answer, which is the contract the whole layer body is built against:

> A layer has three conditions. Anything without all three is not a layer, it is a step.
> 1. One decision is taken in it, and not in any other.
> 2. A rule with a source — his book, or a named source. With no source, it is a tool rule with its reason written down.
> 3. An output that can be judged — I can say passed or failed, not "it looks nice".
>
> With those conditions the count falls out by itself: a type may come to 11, or 17, or 6. It is not a fixed number I impose.
> `main → him, 16 Dec 20:43, verbatim`

He accepted this by using it: the next instruction was to take another type and work it to the end, not to argue about the count. `his message as main read it, 16 Dec 20:48`

**Why it is not a style preference.** Steps that fail the three conditions are listed separately, so the count stays honest. On the design post this immediately did real work: "the goal" held two decisions (the action and the reader) and split; "language and direction" held four and kept one; "typeface" and "space" had no decision left once the kit fixed them, so they merged into "formatting"; "brand marks" became a check, not a layer. `main → him, 16 Dec 20:46`

### 3.2 The six parts of a layer prompt

Every layer's prompt has one short opening block, then what this piece is, then six parts, and nothing else. The six parts are `main → him, 16 Dec 20:43, verbatim`; the block is `main → builder, 17 Dec 14:21`; the piece section is `main → builder, 17 Dec 14:47`.

**The rule and the wording are two different things, and he was the one who said so.** He rejected the fixed prompt at 14:47: «يبقى من الأول التقصير منها في أداء دورها، لأنها يجب أن تكتب لي البرومبت الصحيح. البوستات متغيرة وقد تزداد يوميًا وبالتالي برومبت ثابت لا ينفع أبدًا». `his words, 17 Dec 14:47`

So the prompt is written when it is asked for, from two things that are kept apart. The **rule** is the table's: the layer's question and what makes an answer acceptable, printed unchanged, and the prompt says in one line that they are not the model's to rewrite - that is what keeps a standard to judge by. The **wording** is the piece's: its type, the platform and format it goes out on, the subject he picked from his own pillars and topics, and the answers the layers above it already settled. `main → builder, 17 Dec 14:47`

**Testable consequences, and these are tests, not claims.** `tests/py/test_layer_compose.py`: the table's rule and the layer's question appear in every one of the 1,762 prompts byte for byte, once, under their own parts; two pieces of the same type never share a piece section; the same piece in the same state gives the same prompt, whatever the clock says; an answer recorded on an earlier layer is in the prompt of the layer that reads it and changes it; and an earlier layer with no answer is named as a gap rather than left out. `built and run, 17 Dec`

**On the screen.** The layer cards now carry the piece: pick a pillar and a topic, open the piece, and every card shows the prompt written for it, with an answer box under each layer. Saving an answer puts it in the prompts of the layers that read it, and the cards say how many of the layers are answered. With no piece open the cards say so and show the layer's rule alone. Nothing on that screen spends anything: the behavioral run is behind the window's own handler, not a button. `main → builder, 17 Dec 14:49`

**What this does not have yet, said plainly.** At layer 1 there is nothing above the piece to read: its state is its type, platform, pillar and topic, and the prompt says that rather than inventing a subject. From layer 2 the prompt is only as good as the answers recorded against the piece. A later layer is still written while an earlier answer is missing - the prompt names the gap and does not refuse - because whether it should refuse is his to decide, and he has been asked. `main → builder, 17 Dec 14:49`

1. **Role** — what it produces, in what form, and nothing else.
2. **Input** — what it may read: only the layers already decided, and it may not read the ones after it.
3. **Rule** — the text of the rule and its source.
4. **Output** — the required shape: how many candidates, the maximum words, and the angle written beside each candidate.
5. **Check** — how its output is judged before it is accepted.
6. **Reject** — what sends it back to be redone.

**What actually guarantees a layer hits its goal** — two things, not rhetoric: `main → him, 16 Dec 20:43`

- Every layer has a measured target: "stops the scroll", "carries the claim", "fits the space". Not "is nice".
- The prompt asks for the candidate **with its reason**, so the check judges the reason and not the taste. A prompt that asks for the result without the reason has nothing guaranteeing it is right.

**The opening block, and why it is there.** The prompt used to open straight into the six parts. On 17 December he took the prompt for layer 1 of 24 of a Facebook photo post — the pillar layer — into a model, and the model did not act as the layer: it asked what he wanted done with the specification, offering to review it, turn it into an implementation, or use it to check a pillar selection. A second model described what the layer checks. The specification was complete and said nothing about being a job, so it read as a document to discuss. `main → builder, 17 Dec 14:21, from his first use of the prompt`

The block is four lines, between the two identifying lines the screen reads and part 1: that the prompt is this layer of one piece; the one thing to do in this turn, named from the layer's own decider — his answer, the layer's output, or a proposal he confirms; the layer's own question, quoted, as the only question put to him; and the refusal — do not describe the specification back, do not ask what he wants done with it, do not offer him options about it. The six parts behind it are unchanged. `main → builder, 17 Dec 14:21`

**Testable consequence, and this is a test, not a claim:** `tests/py/test_layer_role.py` reads the prompt Rook generates for every one of the 1,762 layers, and fails unless it carries the opening, names the one action, puts the layer's own question as the only question in the block, and forbids the offer to review the specification. The same prompt with the block cut out must fail the same checks, or the test proves nothing: that is the control, and it runs every time. `built and run, 17 Dec`

**The behavioral half is dropped as a gate.** It was built: a runner that put the generated prompt to a model and judged the reply, with a key from the Windows vault, a named model, a cap and an explicit yes. He rejected both ways of checking a prompt against a live model at 15:22 - no pasting a reply for Rook to judge, and no API key, no spending: «الاتنين لا». So the runner is not wired to anything: no route, no command, no window handler, no vault key. It stays in the tree as a local tool that only runs from a shell with a key in the environment, it is never the thing anyone waits on, and nothing in the app can reach it. `his words, 17 Dec 15:22`

What stands in its place: the structural check on all 1,762 prompts (the rule and the question byte for byte, the opening block, the composed piece), the guards on what the module writes (the cause guard), and him. The real judge of whether a prompt produced a good piece is his use of it and what he says about the output. `main → builder, 17 Dec 15:22`

### 3.3 The preparation line

The same ingredient is prepared differently per dish, and the difference in preparation is what makes a different dish. `his message as main read it, 16 Dec 20:53`

Operationally, every layer in a type's table carries one extra line: **how this type prepares it**. It is not the same as the layer's function. The function is what the layer does; the preparation is how this type does it. `main → him, 16 Dec 20:56`

Worked example of the same ingredient: the proof number is spoken in a reel, boxed in a design, and built toward on the last slide of a carousel. `main → him, 16 Dec 20:50`

**Testable consequence, and this is a test, not a claim:** two types sharing an ingredient must not produce the same layer prompt. If the same input through two types yields the same prompt, the difference does not exist. `main → him, 16 Dec 20:53`

### 3.4 Function, and the order by goal

A line is not a line, it is a function: the line that pulls, the line that is built on it, the line that makes you read what is under it. **The goal decides which function comes first.** `main → him, 16 Dec 20:53, verbatim`

**Order of the layers inside a type:** dependency order first — a layer comes after everything it reads and before everything that reads it. Where two layers do not depend on each other, the research's own order stands. `main → builder, 16 Dec 20:44`

### 3.5 Every type gets its own file

His instruction, after I proposed grouping them: seventy files, one per type, each with its own ids, and no copy-paste — even where two come out identical. The reason he gave: an error in one must not travel to the rest, and each one must be able to go deeper later on its own. `his message as main read it, 16 Dec 21:02; main → him, 16 Dec 21:02`

I had proposed about 22 real recipes with platform variants. He overruled the work unit, not the finding: the files stay seventy; the ~22 is only how the app presents the choice (platform + recipe). `main → him, 16 Dec 21:02`

### 3.6 Why one prompt per piece is dropped

One prompt for a whole piece is "all the ingredients in one pot". The recipe is not a list of ingredients: it says what is fried first, what after, and what does not go in this dish at all. `his message as main read it, 16 Dec 20:50; main → him, 16 Dec 20:50`

Therefore: a piece is not one prompt. It is one prompt per layer, plus an assembly prompt that says what gets collected and how. `main → him, 16 Dec 20:28`

### 3.7 The way in, the brand, and the plain words

Six things he said on 17 December at 15:04, in his own words where the record has them:

1. **Not a template.** «انا عايز اكتب بوست فبدخل، تطلع لي ٢٤ لاير، بس دي مش ثابتة، فيها اختيارات كثيرة ومتجددة». He posts ten to fifteen times a day with a different aim each time, so the way in follows the post.
2. **The entry is his sentence.** He wants to write a post; then the tool asks, plainly, what this post is for: platform, type, aim, topic, then the steps that piece needs.
3. **Topics when he has none**, and it must work with the network off - he closed it and worked with the tool alone.
4. **The brand is the first rule.** «الاداة بتتبع فيها البراند بتاعك ودي اهم قاعده في الاداة كلها». One folder is one brand, so a second brand or a second laptop is one step.
5. **English only, everywhere.** «مش عايز كلمة واحدة عربي في روك».
6. **The vocabulary is why he said «مش فاهم»**: pillar, goal, where you stand. «لو واحد جاهل في البراندينج يقدر يتعامل مع الاداة ويبني البراند بتاعه».

**Built.** `/api/start` and `core/start_flow.py`: the four questions in order, every pick in English (his own Arabic titles are never shown - a topic with no English wording says so), a missing answer coming back as the plain question that asks for it, and a piece opened only when all four are there. `core/plain_words.py`: one entry per trade word, the plain word and the plain question; it rewrites what the screen shows and never the layer's rule or question in the prompt, because those are the standard. `core/topics.py`: ideas composed offline from the month's theme and his own topics, the same list twice. `core/brand_kit.py`: a folder with a `brand.json` is one brand; `brand()` reads that folder once it is loaded, and every prompt written for a piece carries one line: `Brand: <name>`. `main → builder, 17 Dec 15:04`

**Proven.** `tests/py/test_start_flow.py`: the four questions in order and in plain words; every pick in English across all 87 types and all his topics; a missing answer refused with its own question and nothing opened; the four answers opening a piece whose prompt carries his aim; ideas that are offline (no network import in the module), identical twice, and different under a different theme; a kit folder loaded, a folder without a `brand.json` refused with the reason, and two kits changing the brand line in the prompt; and all 1,762 layer names and questions losing the trade words when the screen prints them. `built and run, 17 Dec`

**Not built, said plainly.** The rest of the screen still carries trade words in places - the published-piece card still says "Pillar" and the month card has its own wording - so point 6 is done for the way in and the layer cards, not for every screen. The month's theme has no screen of its own: the ideas read it from the config, and nothing sets it there yet. The platform is asked twice: once for the piece and once on the way in. `main → builder, 17 Dec 15:04`

### 3.8 What he published, and what came back

Rook made a piece and forgot it: the record held the piece's stamp and the numbers he typed against it, and nothing joined them or looked back at them when the next piece was written. `core/piece_memory.py` joins them on the piece's id - what it was, where and when it went out, his words, and the numbers with the page they were read from, the date, and who read them - and the prompt written for the next piece carries two things from it: the earlier lines, so a new post does not repeat what he already said, and the piece that did better and the one that did weakest, by engagement over reach. `main → builder, 17 Dec 15:18`

**What it may not say.** A handful of posts on one account, with no control and no split, is association. Every line carries the count it rests on, the prompt says "association and not cause" in those words, and the module's own test refuses any sentence that claims cause. A piece with a reach and no engagement is left out of the comparison rather than scored zero, and with no numbers at all the prompt says there is nothing to compare. `built and run, 17 Dec`

### 3.9 The material, and the cause guard's edge

**The material.** `core/sources.py` is the store the charter's provenance rule needs: a page or a file goes in with the hash of what was read, the date it was read, and who wrote it; a passage with no page, no author and no title is refused, which is the rule itself. `passage_for(rule)` returns the passage that answers a layer's rule, or nothing when the store has no answer, and the prompt prints it with its source beside it and one line saying it is quoted, not written there. Fetching is the only part that reaches the network: it reads the site's `robots.txt` first and refuses when it says no, and every passage carries the page it came from and the date. `main → builder, 17 Dec 15:18`

**The cause guard's edge.** The pusher found that `safe()` refused "because" and accepted "It performed better, so the audience liked the music". The guard now also refuses *therefore*, *resulted in*, *thanks to*, *proves*, *means that*, and a bare *so* that is not *so far* or *so that* - each checked on a real sentence. And the guard is the module's, never his: it holds the note and the comparison lines the tool writes, while his own sentences are quoted in the prompt exactly as he wrote them, cause words and all. A guard on his sentences would either refuse the way he talks or make the memory lie about what he said. `main → builder, 17 Dec 15:20`

### 3.10 Executing the kit: its decisions, checked

His words at 15:19: «روك هتبقى أداة براند. أي حد معاه براند كيت يقدر ينفذ البراند كيت دي على أرض الواقع عن طريق روك». A kit that only rides in the prompt as a name is a description, not an execution. `core/brand_exec.py` reads the kit's own decisions and checks them: the words it bans, the promise that never goes out without its condition, the tagline that is not a title, the colour ceiling and the forbidden pairs. They are checked on the answer a layer settled and on the finished piece's own words through one function, so the layer check and the piece judge cannot drift apart. A piece that breaks one is stamped `outside the brand`, and the stamp names the decision it broke. `main → builder, 17 Dec 15:21`

**What is checked, and what is only printed.** The words, the promise's condition, and the colours the renderer measured. The kit's twelve layout decisions and its no-gradient rule are printed in the prompt and **not** checked: a picture cannot be measured for a gradient or a stock photo by this build, so they are named as unchecked rather than passed. `built and run, 17 Dec`

### 3.11 The whole paste at once: which prompt produced the error

His idea at 15:27: «يقولي البرومبت رقم ٥ هو الضعيف/الخطأ». `core/paste_check.py` takes every answer he got back in one paste, places each part on its layer - by the layer's id if he wrote one, otherwise by order when the parts and the layers line up one for one - and checks each part against that layer's rule and the kit's decisions. It names the layer that fails first, the rule it broke and the line in his paste that broke it. A part it cannot place is reported unplaced, not assigned to the nearest layer; a layer with no part is named missing; a part that came back empty is named empty; and a paste it cannot place at all says so. `main → builder, 17 Dec 15:27`

**And it writes the correction.** After naming the layer that failed first, Rook writes the prompt that corrects it: written for that one layer, self-contained so he pastes it alone without the original, carrying the rule in the table's words with its source, the layer's question, the part he pasted quoted, the decision it broke, and the output shape to produce instead. One correction only, and the prompt says why: the layers depend on each other, so a later one corrected on top of a broken earlier one is wasted work. With nothing placed, or nothing failing, there is nothing to correct and the answer says that instead of writing about a layer nobody identified. `his words, 17 Dec 15:29`

**The architecture he restated, and what the code does.** «البرومبت ميكونش مكتوب جاهز، اللي يكون جاهز هم المراحل لكل نوع، أما داخلها فلها قواعد». The fixed thing is the stages and their rules: one file per type in `seed/layers/`, each layer carrying its question, its rule with its source, what it may read, its output shape and how it is judged. The prompt is composed at the time it is asked for, from the stage's row plus the piece's state (`core/piece_state.py`), the kit's decisions, the material's passage and the memory of what he published. Nothing stores a prompt. `built and run, 17 Dec`

---

## §4 Provenance: where a rule comes from

His instruction, verbatim: the content-making, design and brand rules "must be embedded properly inside the tool (you have the book + non-commercial external sources), use them to strengthen the tool's bones." `his words, 16 Dec 19:30`

The rule as it is applied to every rule in the tool:

1. **His book** — chapter and section number.
2. **A named non-commercial source** — with URL and the date it was read.
3. **A rule of the tool** — with its written reason, marked as a tool rule wherever it appears.

**Nothing is a preference without an owner.** A rule with no source and no stated reason is not a rule; it is taste, and taste is dropped.

**How it was proved on the reel's 37 layers** — the split, given to him when he asked whether the layers were sourced or invented: `main → him, 16 Dec 20:56`

- Every layer carries a chapter and section from his book.
- Four things are not from the book, and each is marked as a tool rule: the candidate ceiling (three per layer — the book gives no number); the mix threshold (the book says "clearly higher" and gives no number, so he sets it); how often the platform's specification is re-read; and the hook shape applied to a reel, which is my extension and is marked as such.
- The rest of the external backing is W3C: captions, contrast, text direction.

**On a rule with no source, the type does not open.** Every type opens when its layer table has a source — from his book or a named outside source — and has been tried on a real piece. A type with no source is not built, and he is told it has no source instead of being given an invention. `main → him, 16 Dec 20:43`

**No invented number, anywhere.** Every number in the tool has a source and a date; where there is no number the tool says there is none. `main → him, 16 Dec 19:54, item 10; carried into the prompt work at 16 Dec 19:04`

---

## §5 Judgement, and the stamp

### 5.1 Where it cannot tell, it asks

The ask-against-rhetorical-question rule is the case that forced this. A closing question is either the ask the specification demands or a banned rhetorical question, and no word list tells them apart reliably: on r20 the rule still let 44% of rhetorical closers through as asks. `reviewer report, 16 Dec 20:44`

The answer is not a better word list. **The tool asks him, once, with two buttons, and records who decided.** `main → builder, 16 Dec 20:43`

- Two buttons, one tap, no typing. This is the "lazy" test applied: he said effort must be small, even the thinking. `his message as main read it, 16 Dec 20:09`
- The answer is stored with the line, so the same question is not asked twice about the same piece.
- The stamp records that he confirmed it, not that the tool decided.

### 5.2 Silence is never a pass

A piece cannot be stamped as passed while a question is open. The stamp has a third state for exactly this, and r20 was held back for stamping `passed: true` while a question was open. `main → builder, 16 Dec 20:44; r21 closed it (reviewer, 16 Dec 20:53)`

The same rule covers what the tool cannot see. A layer it cannot judge says **"cannot judge"** and does not quietly pass: for example whether the hook pulls, and whether the last sentence is really an ask. `main → him, 16 Dec 20:31`

### 5.3 The stamp

Every piece that passes carries a stamp: the date, the version of the rulebook it was judged under, and who decided what. When the rulebook changes, old pieces are marked as judged under an old rulebook. Without it, a month later nobody knows what a piece was cleared against. `main → him, 16 Dec 20:31, verbatim`

The stamp is mine, not his: he did not ask for it. He accepted it in the flow of the same message and the builder implemented it. §12 records this properly.

---

## §6 The surface rules

**English only, including the prompt.** His words: "the tool has Arabic in it. The tool has to be English, even the prompt has to be English." `his words, 16 Dec 19:30`

**Arabic lives in one place only: inside the copy.** And it is never typed into the tool by hand — it is picked from a list. `his words, 16 Dec 19:30 (lists, not free text); applied by main → him, 16 Dec 19:54, item 1`

**The three pick lists.** To write, he needs a list of content types, a list of platform names (so he picks which platform the post goes on), and the content language as a list too. `his words, 16 Dec 19:30`

**The phase, which is not a content type.** Before the announcement, during it, after it, or for no reason at all. It changes the layers themselves, so it is a pick of its own. `his message as main read it, 16 Dec 20:28; main → him, 16 Dec 20:28`

**No hard terminology.** "Make it easy to use and clear. Don't make the terms hard." `his message as main read it, 16 Dec 21:02`

**Why the lists and not free text:** a free-text field is a decision he has to make from nothing every time, and it is the same decision twice made differently. A list is one tap and the same answer. `main → him, 16 Dec 19:54` (my reasoning, not his; he has not disputed it)

---

## §7 The type list: seventy files

### 7.1 Where the number came from

He worked from "48 content types" and asked where I had written that. I searched the app code, his book, his Drive and his files: **there is no 48 anywhere.** What exists is 85 platform-native entries across 10 platforms, under the platforms' own names, which dedupe to **70 unique types**. `main → him, 16 Dec 20:53; the 85-entry list came from the platform research`

His answer was to raise it, not lower it: "so more than 70 — better and better, do the 70." `his message as main read it, 16 Dec 20:58; main → him, 16 Dec 20:58`

**The 70, by platform** (platform names as the platforms use them):

- **Facebook (11):** text post (status update), photo post, video post, reel, story, live video, link post, poll, photo album, event, fundraiser.
- **Instagram (7):** photo, video, carousel, live, guide, note, broadcast channel.
- **TikTok (3):** text post, LIVE, TikTok Series.
- **YouTube (4):** Shorts, live stream, post, podcast.
- **LinkedIn (3):** post (text, photo, video, document, poll), article, newsletter.
- **Pinterest (6):** image pin, video pin, carousel pin, collection pin, pin with multiple pages (Idea Pin successor), story pin.
- **Snapchat (8):** snap (photo or video), story (My Story), spotlight, shared story, saved story, single image or video ad, story ad, commercial.
- **X (4):** longer post, reply, quote post, repost.
- **WhatsApp Business (14):** text message, image message, video message, document message, audio message, sticker message, location message, contacts message, template message, interactive message, media carousel message, product/multi-product/catalog messages, status, channel update.
- **Telegram (10):** document, album (media group), voice message, video note, animation (GIF), sticker, poll/quiz, location, contact, channel post.

`source: the 70-name list produced from the 85 platform entries, 16 Dec 20:56, carried into the app's type list by his instruction`

**48 of the 70 are pieces he authors.** The rest are message formats — location, contact, sticker, template, reply buttons — which a person sends rather than designs. This distinction was given to him and not disputed. `main → him, 16 Dec 20:56`

### 7.2 How the app presents the choice

Two picks, not seventy paths: **the platform, then the recipe.** About 22 recipes underlie the 70, because a Facebook reel, an Instagram reel, a TikTok video, a YouTube Short and a Snapchat spotlight are one recipe with five platform rows. The platform changes the format, not the recipe. `main → him, 16 Dec 20:59`

The files stay seventy regardless. Grouping is presentation; isolation is the build. `his message as main read it, 16 Dec 21:02`

### 7.3 Status of the type work

- The design post table exists: 14 layers first, then 21 after the three conditions were applied. `main → him, 16 Dec 20:21; builder report, 16 Dec 20:57`
- The reel table exists: 36–37 layers — 9 strategy, 11 script, 5 pre-production, 5 production, 6 publish; 8 judgement, 16 mixed, 12 pure check, 1 conditional. `main → him, 16 Dec 20:53; builder report, 16 Dec 20:57`
- By 22:22 the count had moved again: **87 types, 1,762 layers, all passing their own check** — zero identical prompts and zero identical preparations between any two types. The first pass found nine identical pairs between Facebook and Instagram, and each was rewritten on its own. `main → him, 16 Dec 22:22`
- The record does not explain the step from 70 to 87. Until it does, treat 87 as the count in the product and 70 as the count the source list supports. §14 carries this.
- The engine that runs them inside the app: `NOT BUILT`. Nothing in the app today reads a layer table.

---

## §8 The brand kit

### 8.1 The mark

**Sallam (السلم), the ladder of rectangles, is the brand mark.** He chose it on 15 December from four directions, and it went into the tree at r19 after a colour correction. `his choice, 15 Dec 22:06 package; main → him, 16 Dec 20:31`

**The kit's inks win.** The mark files carried #0C0A10 and #F5F0EC while the kit names #24211D and #F2E6CF. The decision: the coloured mark takes the kit's inks; the mono version keeps its own black and white, which is correct for a mono. `main's decision, 16 Dec 20:40; verified off the rendered pixels by the reviewer, 16 Dec 20:41`

Verified state: mark #F2E6CF ground, #24211D shape, #D85D00 accent; mono #000000/#FFFFFF; both lockups cream and char plus the orange. Geometry unmoved. `reviewer report, 16 Dec 20:41`

### 8.2 The type decision, as it now stands

**A work family at 400 and 700, plus one Arabic calligraphic accent used once per piece.**

The history matters because the first answer was wrong and he caught it:

1. First decision: one family only, Cairo, three weights (400 body, 500 supporting, 700 headline), fixed scale computed from the slot width. Reason given: variety comes from weight, size and colour role, not from a second family; two families on day one double the failure modes. `main → him, 16 Dec 20:38`
2. He sent the design he liked and asked how many faces were in it. Three, visibly: a heavy display for the headline lines, a light modern sans for the body, and a calligraphic Arabic face for the closing line — plus the logo, which does not count. `his message as main read it, 16 Dec 20:39`
3. Revised decision, and it is the current one: a work family at 400 and 700, plus **one** Arabic calligraphic accent for the closing line or a quotation, once per piece. Candidates: Aref Ruqaa or Amiri — whichever renders more clearly at phone size. `main → him, 16 Dec 20:39; main → builder, 16 Dec 20:39`

**Why the accent is not decoration.** What made that design read Egyptian was not the headlines — they are ordinary geometric work. It was the calligraphic line underneath. Take it out and the piece is any design. `main → him, 16 Dec 20:39`

**The limit is enforced by the type layer, not by taste.** The accent is a role in brand.json with a limit of one use per piece. `main → builder, 16 Dec 20:39` — enforcement itself is `NOT BUILT`.

**Fallbacks, if Cairo is absent:** IBM Plex Sans Arabic first (has 600, holds up small), Tajawal second (closest geometry, no 600). Jomhuria is the most Egyptian at headline size but needs 90px and up, so display only. `main → him, 16 Dec 20:38`

**The review point for a second family:** twenty logged pieces, and then only for headlines. `main → him, 16 Dec 20:38`

### 8.3 The honest gaps

- **No font files in the kit.** The kit names Cairo; no font file ships with it. Any face he picks is a brand.json change plus a font file inside the app. `main → him, 16 Dec 20:36`
- **No palette keys the screens read — and the app says so itself.** brand.json holds the colour rules under the keys `colors` and `color_rules`, and the screens do not read them. The hexes on the brand card are the ones the file names; nothing on screen is painted from them. The brand card carries the sentence on screen, so the gap is named in the product rather than hidden: "The colour rules in brand.json sit under the keys "colors" and "color_rules", which these screens do not read yet. The hexes above are the ones the file names." `builder's on-screen disclosure, r15b, 16 Dec 20:00`
- **No logo file next to brand.json** — that was true until the sallam mark went in at r19; the file now exists in the tree. `builder report, 16 Dec 20:00; r19, 16 Dec 20:40`
- **Nothing was built to check a piece against the kit's colours.** The gate checks words, caps and numbers, not colour. `reviewer reports, 16 Dec 19:20 to 20:53`

### 8.4 What the kit holds besides the mark and the type

From the kit's own construction, 15–16 December: positioning, the promise and its proof, the difference, the personality, the name, the service, the mark, the colours (navy, cream, orange), the type, the app shell, the report, the posts, the video, and the mood board — with a locked-rule layer that only changes by his written approval. `main → him, 15 Dec 23:57 to 16 Dec 02:30`

Two facts that constrain everything the tool writes:

- **There are no customer results.** The kit says so plainly, so the proof is the method, and the only human in the brand is him. `main → him, 16 Dec 01:21`
- **The brand is measured by decisions, not by pages.** A single post carries about twelve decisions; without a guide, each is answered alone and the result drifts. `main → him, 16 Dec 01:30`

---

## §9 The scope order

**Rook only.** In his words, at 20:33: work on Rook only; Ain, the standalone Burhan, Marsad and the Rakza identity work are stood down, no new builds until he says otherwise. `his words as main recorded them, 16 Dec 20:33; main → him, 16 Dec 20:34, verbatim`

His reason, which is the part worth keeping: tools and files have been crossing into each other, and the end of that is a tool designed wrong. `main → him, 16 Dec 20:34`

What "stood down" meant in practice, so it is not re-litigated: each stood-down agent was told to stop, leave its tree as it is, and reply with what is finished, what is half-built, and what a person would notice is broken. `main → Ain, Burhan, Marsad agents, 16 Dec 20:34`

Burhan's engine remains ready to be consumed by Rook; that is not a build instruction, it is a fact about the state he will inherit when he lifts the order. `Burhan agent report, 16 Dec 20:34`

---

## §10 How he wants to be spoken to

Four rules, all from him, and they are not style preferences:

1. **No flattery.** He said plainly that he knows when he is being flattered, and that "you're right, I understand" is not an answer. `his message as main read it, 16 Dec 20:48`
2. **Do not restate his words.** He rejected a reply for repeating his own list back to him. `his message as main read it, 16 Dec 20:30`
3. **Add something, or say nothing.** Every reply either adds to what he said, argues with it, or stays quiet.
4. **Say what would be better, in every step.** "It would be better if…" is expected in each answer, not only when asked. `his message as main read it, 16 Dec 20:30`

Two more, from the same hours, that belong here because they shape what gets built:

- **Few words.** "Stop writing me a lot of words to please me." `his message as main read it, 16 Dec 20:48`
- **Do not treat a sample as a specification.** One design is evidence that the mechanism runs, not the rulebook for the type. `his message as main read it, 16 Dec 20:43`

---

## §11 Status, item by item, with its evidence

The state written in each item's title is the state. The grouping below is the order the items were first written in, not a verdict.

### Built and proven

**1. The app installs and runs on Windows from a published release.**
Release `v2.0.1`, tag → commit `e4e7967ee2d50c7cef62b3db57e8d652aead02a5`. Workflow run 49847785921, `pass: success`, `publish: success`. Assets: `Rook-App-2.0.1.zip` 11,396,056 bytes, sha256 `3b3d2a92…8b937`; `Rook-Setup-2.0.1.zip` 169,760,729 bytes, sha256 `80ba3466…8c2283`. Installed-build smoke: exit 0, self-check 7 of 7, interpreter python.exe 3.12.8, engine 1.1.1 with 13 tests run, 1 skipped, 0 failed, 86 files matching the manifest, no leftover process. Login item proven on and off via the Run key. `main → him, 16 Dec 18:49`

**2. The daily loop: log a piece, read it, the reading carries its platform and its number.**
Proven through the UI, not the library: a piece logged through the screen carried `"platform": "instagram"`, the form said "Filed under: instagram", and the reading landed with reach 1500. A second piece read on TikTok filed under tiktok with reach 2222. A piece logged before the fix fell back to the picker's value and said so on screen before the button. `reviewer report, 16 Dec 18:34`

**3. The gate refuses a hashtag, an over-cap piece, and a piece with no number, on both paths.**
One cap now, taken from the piece's own shape through `FORMAT_CAPS`: 60 for a spoken reel, 120 for a photo caption, 200 for a carousel, 40 for a story frame. A 93-word reel fails with "the cap for a spoken reel is 60". A piece written exactly as the specification says passes with no breaks. `builder r15, 16 Dec 19:59; reviewer cleared r21, 16 Dec 20:53`

**4. The draft check names what to change, and says "cannot check".**
On a weak draft: four rows naming the hook, the hashtag, the banned word and the missing number, plus two "cannot check" rows. On a good draft: zero failed, one cannot. It does not score writing. `reviewer report, 16 Dec 19:20; main → him, 16 Dec 19:14`

**5. The chain from year to today, and the month steering the day.**
With two topics in the month, the day took the least-used one and said so: "This topic came from the month you set: «…», the least used of the month's topics." `reviewer report, 16 Dec 19:20`

**6. The stamp: date, rulebook version, and who decided what.**
Built through r19–r21, including the third state for an open question; r20 was held back for stamping `passed: true` while a question was open and r21 closed it. `main → builder, 16 Dec 20:44; reviewer, 16 Dec 20:53`

**7. The ask/rhetorical question decided by two buttons.**
r20 stopped the rule from pretending to know intent: where it cannot tell an ask from a rhetorical question it asks him once with two buttons, records the answer with the line, and the stamp records that he confirmed it. `main → him, 16 Dec 20:43; reviewer verified r20 and r21, 16 Dec 20:44 and 20:53`

**24–27. The kit's state.**
The mark is in the tree in the kit's inks (verified off the pixels, §8.1). The type decision stands as §8.2. What is not true yet is in §8.3 and stays there until the tree says otherwise.

**29–33. The rules of the work.**
The layer contract, the provenance rule, the judgement rule, the scope order and this file: written, and cited throughout.

### Built, not proven

**8. 2.0.2 shipped; 2.1.1 has not yet been seen open on his machine.**
2.0.2: the tree r21 was verified by the reviewer (sha256 `2fbb95fb…`, 340,146 bytes, 104 entries, builds as 2.0.2, "this one clears"), published as a normal release, and installed by him by hand because 2.0.1 has no updater. He then updated from it, which is the proof it ran. `reviewer, 16 Dec 20:53; main → him, 16 Dec 21:09, 21:17, 23:53`
2.1.0: published, and on his machine it opened to a blank window (§15.2). Left as a prerelease. `main → him, 16 Dec 23:08`
2.1.1: published at 23:40 with the fix. **Nothing in the record yet shows it open on his machine.** That is the one unproven thing on the current line, and it is the same class of failure as 2.1.0 — a screen that reports itself and draws nothing. `main → him, 16 Dec 23:40`
**What would make it proven:** his own screenshot of 2.1.1's screen with elements on it, or his word that it opened.

**9. Tray quit and every other Windows-only behaviour.**
The runner has no real desktop session: "quitting from the tray could NOT be shown — the process (pid 4216) is still running after the attempt." Also unproven on this machine: the Windows swap helper, login item behaviour in a real session, Windows notifications, the embedded python.exe (a python3 stand-in behind the same path), Program Files writes. `main → him, 16 Dec 18:49; reviewer reports, 16 Dec 18:34 to 20:53`

**10. The platforms' numbers against their live pages.**
Nothing here has read a real platform page. The figures used in examples are his own typed numbers. `reviewer reports, 16 Dec 18:34 and 20:53`

**25. The screens reading the kit's colours.** See §8.3. `builder's own disclosure, r15b`

### Not built, and what each one needs

**11. English chrome.** `WORKS` in the sense that can be seen: the screens carry English labels — Today, Readings, Piece, Judgment, Plan, Gate, Record, Review, Setup — and English status strings, for example "Filed under: instagram.", "Check the draft", "Record the reading", "First: the two numbers". `reviewer reports, 16 Dec 18:34 to 20:53`

**11b. English enforced as a rule.** A test now holds it: the seven chrome files must hold no Arabic, and one that gains any fails with its file and line. `reviewer report, 16 Dec 21:24, item 5` **Superseded by §16:** the release line settled this one after this block was written; the state in §1 is the current one.
**The hole, in one line:** the inventory is per file, and `core/rooklib.py` is labelled "content" while it produces on-screen text — 6,348 Arabic characters that no guard covers. A chrome string added there passes. The fix is per-string classification of that one file, not a new rule.

**12. Three pick lists.** `WORKS`. The content type is a pick over all 87 in 2.1.0; the platform and the content language are picked and stored, and the first-run path already walks "the platform and the language". `reviewer report, 16 Dec 21:24, item 1; main → him, 16 Dec 19:14`

**13. The tool decides the hook and states it in the prompt, for every type.** `UNPROVEN`.
What is proven: on the design post the hook layer says in its own words "The tool decides and states it with its reason. He can overrule", and ownership (`who_decides`) is now on every layer of all 87 files — 1,389 his, 176 the tool's, 197 both. `reviewer report, 16 Dec 21:24, item 2; builder report, 16 Dec 21:27`
What is not: at r24 the hook's own line was stated on one type out of 23, and the validator did not require it. Ownership was added; whether every type's hook layer now says the hook and its reason in the prompt has not been read back. That is the one check that settles it.

**14. The layer engine.** `WORKS` for the prompts. On the Piece screen in 2.1.0: a type pick over all types, one collapsible card per layer in the table's order with the prompt and a copy button, and the assembly prompt last. The walk is proven in the app — design post 21 layers, reel 37, copy, paste, check, log, and the Gate shows the stamp with date, rulebook version and who decided. `reviewer report, 16 Dec 21:24, item 1`
`NOT BUILT`: a layer checked before the next opens. The tool judges the finished piece (item 37), not each layer's output as it is produced, so §3.2's fifth part — how the output is judged before it is accepted — is not in the runner yet.

**15. One file per type, no copy-paste.** `WORKS` for the tables: 87 types, 1,762 layers, 16 to 37 per type, and the check found zero identical prompts and zero identical preparations between any two of them. The first pass found nine identical pairs between Facebook and Instagram and each was rewritten separately. `main → him, 16 Dec 22:22`
Still open: the 70-to-87 reconciliation (§14, item 8), and whether the isolation he asked for holds as code — each file its own ids — or only as content.

**16. The judge names the layer that failed, and the assembly gate.** `UNPROVEN`, built and held back.
The verdict walks the type's own layers and gives four states per layer — measured and holds, measured and fails, his to settle, could not judge — with the value, the rule and the source, and it refuses to stamp a piece with any unjudged layer. `builder report, 16 Dec 23:54; reviewer report, 17 Dec 00:04, item A`
Two defects stop it tonight, both proved on r29:
- **On any video it measures one pixel.** `measureFrame` sizes its canvas from `video.width`, which is 0 on an unattached video element, so the canvas clamps to 1×1. A frame with the top 5% pure white fails as a PNG and passes as an MP4; the colour layer can never be judged on video. `reviewer report, 17 Dec 00:04, item E`
- **The pasted words are wiped** on the redraw after judging, so a second click judges with nothing and rows flip to "could not judge" without him changing anything. `reviewer report, 17 Dec 00:04, item F`

**17. The intake: how a finished piece comes back in.** `UNPROVEN`, built in 2.2.0.
What goes in: one file (an image or a video), the type and the platform as picks, and the words declared but optional — the on-screen text, the caption, the script. Without the words, the layers that need them say so rather than guessing. `builder report, 16 Dec 23:54`
What it measures: pixel size, aspect, duration, frame rate, an audio track; sampled frames for exposure, clipping, colours against the kit's inks, whether the mark is present, where text blocks sit, sharpness; audio peak, loudness and clipped samples. What it refuses: whether it pulls, whether the promise pays off, the tone, the look, whether a claim is true beyond a number in his record, and how it will perform. `builder report, 16 Dec 23:54`
Held back with item 16's two defects, plus: an undecodable file leaves the previous piece's verdict on screen under the error, so a stale verdict reads as the new file's. `reviewer report, 17 Dec 00:04, item D`

**18. The sources library.** `UNPROVEN`. Every measured row carries its value, its rule and its source; platform rows carry the URL and "read 2026-12-16". Rows measured on the file carry no date — "measured on the file by this tool" and nothing else. That is the missing half: a date on every measured row, and a place that answers "where did this rule come from" without walking the verdict. `reviewer report, 17 Dec 00:04, item B` **Superseded by §16:** the release line settled this one after this block was written; the state in §1 is the current one.

**19. The monitor that runs with the window closed.** **Superseded by §16:** the release line settled this one after this block was written; the state in §1 is the current one.
His requirement: it works in the background even when the program is closed, searches, grows, collects, and the tool grows with it. `his words, 16 Dec 19:30`
Agreed design: a scheduled service that wakes on a varying hour inside a window so it is not a pattern, reads once a day, read-only, from the browser he is already signed into, never publishes and never clicks. `main → him, 16 Dec 02:19 and 02:20`
Steps: the scheduled task outside the app window; the read-only reader per platform; the write into the record; the "it ran" proof on his machine. Why outside the window: a monitor that needs the window open is not the thing he asked for.

**20. Account and page discovery without asking him.** **Superseded by §16:** the release line settled this one after this block was written; the state in §1 is the current one.
His words: it follows the private accounts and pages, and if it finds them itself, without asking him. `his words, 16 Dec 19:30`
Agreed shape: personal and page accounts are identified once, both are read, unknown platforms are added by him, and a new platform walks him through confirmation step by step rather than asking him to configure it. `main → him, 16 Dec 02:19 and 02:22`

**21. Growth: rule proposals from his own readings, approved before they take effect.**
A rule that repeats in his record becomes a proposal; the proposal does not take effect until he approves it; the rulebook version moves with a date and a source. `main → him, 16 Dec 19:54, item 13`

**22. The market words bank inside the tool.** `NOT BUILT` in the app. The bank exists as files: 168 entries after the second pass, every one sourced and dated, 118 of 120 machine-checked word for word against the source file, tagged by pillar and use, with 14 entries flagged for his eye before publishing. `words bank report, 16 Dec 20:48 and 20:51` **Superseded by §16:** the release line settled this one after this block was written; the state in §1 is the current one.
The open half is the wiring: nothing in the app reads it, so the line layer still writes from the model rather than from his market's words.

**23. "It remembers" beyond what he typed.** `WORKS` for what he typed: since 1.4.2 the tool reports what he avoided, what he left standing, the objection he keeps hearing, and what he said he would do and did not, each with its basis and a count, and says "the record is thin" when it is. `main → him, 16 Dec 02:28 and 02:29`
What is missing is what the platforms did, and that is item 19.

**37. Piece one: the finished piece judged by measuring.** `UNPROVEN`, built in 2.2.0. The mechanic is one page: one file in, the type and platform as picks, the words optional and pasted; frames sampled for exposure, clipping, the kit's inks, the mark, text blocks and sharpness; audio for peak, loudness and clipping; the type's own layers split by what a machine reads and what he reads. `builder report, 16 Dec 23:54` **Superseded by §16:** the release line settled this one after this block was written; the state in §1 is the current one.
Held back: item 16's two defects, plus a stale verdict left on screen after a file that could not be opened. `reviewer report, 17 Dec 00:04`
One decision inside it is already taken and is his: the words are pasted, never read by OCR, because Egyptian Arabic reads wrong and a wrong reading is worse than a question.

**38. Piece two: the reminder.** `UNPROVEN`, built in 2.2.1. It never claims a fire the system did not confirm — the toast, the card and the log all say the system refused it — and the time and next fire survive a restart. `reviewer report, 17 Dec 00:04, reminder item 1` **Superseded by §16:** the release line settled this one after this block was written; the state in §1 is the current one.
Held back, three defects:
- His line is filled as a placeholder, not a value, so the field comes back empty after a restart and one Save erases it. `item 2`
- Times are raw UTC on a screen for a man at UTC+2, with nothing saying so. `item 2`
- The old "one notification" card is still on Setup with time chips that save on click, so two controls write one setting. `item 2`
And its test never ran: it requires an absolute path that does not exist, so the reminder ships with no executed test. `item 5`

**39. Piece three: the material bank.** `NOT BUILT`. The decision is taken, by main at 23:55 and told to him: the bank is **fonts, marks, photos, clips, music and templates** — each with a licence, the date it entered, and where it came from — starting from the kit folder and whatever he drops in. `main → him, 16 Dec 23:55` **Superseded by §16:** the release line settled this one after this block was written; the state in §1 is the current one.
The build shape follows from it: a local library, one row per item, nothing in it that cannot show its licence.

**40. Piece four: following his accounts.** `NOT BUILT`, and the weakest of the four. No platform hands reach-per-post to a desktop app, so it means driving a browser session he signs into himself, which the platforms fight. The order he set at 00:11: a browser window inside Rook, he signs in, it reads — read only, one read per platform per hour, a full stop on any challenge. §0 carries the twelve responsibilities; §15.8 carries the superseded smaller version. `main → him, 17 Dec 00:11 and 00:13` **Superseded by §16:** the release line settled this one after this block was written; the state in §1 is the current one.

### Quality bar: what has to be true before an item is called done

- **Any screen item (11, 12, 13):** a test that fails on the previous tree and passes on the new one, and a screenshot of the screen in the state that matters. No item closes on a description.
- **The layer engine (14, 15, 16):** the same input through two different types produces two different prompts; every layer's output carries its reason; every rule row resolves to a source id; a failed layer is named in the verdict.
- **The intake (17):** a real piece he made, taken in, judged part by part, with the "cannot judge" rows shown rather than hidden.
- **The monitor (19, 20):** it ran while the window was closed, on his machine, and the record shows what it read and when. A run on a runner is not proof.
- **Growth (21):** a proposal exists, it is not in force, and approving it moves the rulebook version.
- **Every item:** nothing is marked `WORKS` on a message. The evidence is the tree, the release, or a reviewer's proof.

---

## §12 Decisions that were mine, and why he accepted them

He asked me to decide as the brand designer, and this section keeps those decisions separate from his.

**The layer definition (§3.1).** His question was what makes something a layer. The three conditions are mine. He accepted by acting on them — the next instruction was to take another type and work it to the end, which is only possible if the definition holds. `his message as main read it, 16 Dec 20:48`

**The six parts of the layer prompt (§3.2).** Mine, in answer to his question about what guarantees a layer hits its goal. Accepted in the same way: the builder implemented it and he did not correct it.

**The stamp (§5.3).** Mine. He had not asked for it. He accepted it inside the same message where he corrected me about judgement, and it was built. The reason it is worth keeping: without it, a month from now nobody knows which rulebook a piece was cleared against.

**The two buttons (§5.1).** Mine, and it is the one I would defend hardest. He wanted the tool to judge; the tool cannot tell an ask from a rhetorical question; asking him one tap is the only honest way to keep the ban without refusing his real asks. He accepted it as the mechanism and it is in r21.

**The type decision (§8.2).** His instruction was that I am the brand designer, so the decision is mine. `his message as main read it, 16 Dec 20:38` I took one family, then corrected it to two roles when he sent the design he liked. The correction is the record; the first answer was wrong.

**The numbers that are not from the book (§4).** The 120/60/200/40 word caps, the three-candidate ceiling, the mix threshold. Each is marked as a tool rule in the prompt and in the table, and each is his to change by saying a different number.

**The lists rather than free text (§6).** His own instruction was lists for content type, platform and language. Extending that to "Arabic is never typed into the tool, only picked" is mine, and he has not disputed it.

---

## §13 Dropped, with the reason

| Dropped | Reason | Where |
|---|---|---|
| The tool writes the copy | He rejected it outright: the tool will not be able to write his content. | his message as main read it, 16 Dec 20:12 |
| The tool runs the squint and five-second tests | Those need other people's eyes; the tool writes the test prompt, he runs it elsewhere. | his message as main read it, 16 Dec 20:28 |
| A series of numbered parts (1…12) | My misreading of "parts". He meant layers of one piece, not a sequence of pieces. | his message as main read it, 16 Dec 20:15 |
| "Stages" as a time pipeline | Also a misreading. Production stages exist, but the piece is decomposed into layers, not into a schedule. | his message as main read it, 16 Dec 20:18 |
| One prompt per piece | All the ingredients in one pot; superseded by one prompt per layer plus an assembly prompt. | 16 Dec 20:28 |
| 48 content types | No such list exists in the app, the book, or his files. Replaced by the 70 real types. | 16 Dec 20:53 |
| One typeface only | Superseded the moment he sent the design he liked: the calligraphic closing line is what makes it Egyptian. | 16 Dec 20:39 |
| About 22 recipes as the work unit | Kept only as the app's presentation. The files are seventy. | his message as main read it, 16 Dec 21:02 |
| The design post's 14 layers as the template for all types | He warned against becoming an expert on one example; the reel came out at 36. | his message as main read it, 16 Dec 20:43 |
| Judging from a single sample | Same warning. What entered the rules from his design: one focal point, and the accent reserved for one element — both book rules, not taste. | 16 Dec 20:43 |

---

## §14 Gaps in the record itself

Whoever reads this next should know where it is thinner than it looks.

1. **His messages from about 20:07 onward survive as attachment markers.** The observation record for those messages holds "[Received 1 Telegram attachment(s)]" and no text. Everything attributed above as "his message as main read it" is my parent's contemporaneous reading, not his text. The reasoning, the quotes and the sequence are consistent across the parent's turns, but a later agent cannot re-derive them from the archive. **The fix is not in this document: it is to stop losing his words, and it is the strongest argument for the charter existing at all.**
2. **His voice notes and their transcripts are the only large body of his real speech** — about 1,500 transcripts — and they are not in the observation database either. They were mined for the market words bank (§11, item 22).
3. **2.1.1 is published and unconfirmed.** 2.0.2 shipped and he installed it; 2.1.0 shipped and failed on his machine with a blank window; 2.1.1 is the fix and nobody has yet recorded it opening on his machine. Do not mark the screen line done until he says it opened.
4. **The layer tables are in the product but the layer verdict is not.** 2.1.0 ships 87 types and 1,762 layers, and you copy each layer's prompt and execute it; what does not exist is a verdict per layer (pass, fail, cannot) and the assembly gate. So the tables are used, and their correctness is still only checked against each other, not against a real piece.
5. **The book is in English.** It cannot supply Egyptian market language; that has to come from him and from his own speech. This was found at 20:48 and it changes what the words bank can be built from.
6. **The ask rule still does not decide.** With the two buttons it no longer passes silently, but a piece he confirms as an ask is still a piece the rule could not read. Do not describe the gate as enforcing the rhetorical-question ban.
7. **This file was written under a task-agent ceiling.** Twenty-five agents were live at 21:02 and the charter's own creation was refused once for it. If the document reads as if it were assembled in a hurry, that is why.
8. **The type count is 87 in the product and 70 in the source list.** The step from 70 to 87 is not explained anywhere in the record: the platform research produced 85 entries and 70 unique names, and 2.1.0 ships 87 types with 1,762 layers. Either two types were added by hand or the dedupe changed. Until that is reconciled, the layer tables are authoritative for what exists and the source list is authoritative for what the platforms actually have — and nobody should quote either number as settled.
9. **A guard that closes what it waits for.** 2.1.0's blank window is recorded in §15.2 as a lesson, not as a bug that was fixed. Any later watchdog on this tool inherits the question: what does it do when the thing it is waiting for is slow rather than dead?

---

## §15 The last four hours: 2.1.0, 2.1.1, and the four pieces

Everything below was decided between 21:00 and 23:55 on 16 December, after this file was first written. Each entry is a decision, its reason, and its state.

### 15.1 2.0.2 shipped, and the update path became real

2.0.2 went out as a normal release with five fixes, and the update now reads his releases by itself instead of asking him for a folder. `main → him, 16 Dec 21:09 and 21:16`

The five: a question at the end of a piece gets two buttons instead of a refusal; the word cap follows the type (60 for a reel, 120 for a picture); the reason line on Today is correct; the check shows every defect rather than five; and the update reads his releases with no folder. `main → him, 16 Dec 21:16`

One fact that cost him time and must not be repeated: **2.0.1 cannot update itself.** It has no updater, so 2.0.2 had to be installed by hand once. Every version after that arrives on its own. `main → him, 16 Dec 21:17 and 22:18`

### 15.2 2.1.0: the tool he described, and it opened to a blank window

2.1.0 was not a fix. It was the tool we had been describing: 87 content types, each with its own layers, the type picked and each layer's prompt copied and executed, and the tool judging what came back. 1,389 of the decisions belong to him, 373 to the tool. `main → him, 16 Dec 22:09 and 21:36`

On his Windows machine it opened to a blank window. The cause, found and named rather than guessed: **nine engine calls were chained before the single draw, and a six-second guard closed the page that was about to appear.** His machine took more than six seconds on the first read, so the program killed its own screen. `main → him, 16 Dec 23:13`

This is worth keeping as a rule, not an incident: a guard that closes what it is waiting for is worse than no guard, because it reports success while the screen is empty. The tool did catch itself — it said the screen had not worked — and that is the only reason the cause was found in one pass. `main → him, 16 Dec 23:08`

### 15.3 2.1.1: the fix, published

The fix: the screen draws at once, a static start panel, every step named as it runs, a 20-second watchdog, and no close before 30 seconds. Published as a normal release at 23:40, with 2.1.0 left as a prerelease. `main → him, 16 Dec 23:13 and 23:40`

### 15.4 The four pieces he ordered, in this order

At 23:54 he ordered all four, inside Rook, English chrome, each its own version he can test, and said not to wait for the morning: start now, work without stopping. `his message as main read it, 16 Dec 23:54; main → him, 16 Dec 23:55`

1. **The tool receives the whole piece as an image or a video and judges it.** First, because it is the one that makes the tool the judge rather than a checker of text. `main → him, 16 Dec 23:53`
2. **The reminder.**
3. **His material bank.**
4. **Following his accounts in the background.** The only one that needs him to sign in once.

### 15.5 What the piece verdict does, and what it refuses to do

**It measures.** Size, frame, contrast, the kit's colours, duration, audio — and it says what is wrong with its number and the rule behind it. `main → him, 16 Dec 23:55`

**It refuses to say:** whether the piece is good, whether it will perform, whether the tone or the look works, or whether a claim is true beyond a number tracing back to his record. The reason, in main's words to him: nobody can tell, and the tool will not pretend to. `main → him, 16 Dec 23:55`

This is the same rule as §4 and §5, applied to the whole piece: a judgement the tool cannot ground is not a judgement, it is a guess with a stamp on it.

### 15.6 The words are pasted, not read

He pastes the copy into a field. No OCR, no speech-to-text. The reason: Egyptian Arabic comes out of a reader as wrong words, and a wrong reading is worse than a question. `main → him, 16 Dec 23:55; main's decision, recorded in the todo at 23:55`

### 15.7 The material bank is his assets, not his words

Fonts, marks, photos, clips, music and templates — each with its licence and the date it entered, starting from the kit folder. `main → him, 16 Dec 23:55; main's decision, recorded in the todo at 23:55`

Note the collision with item 22 in §1, the market words bank. They are two different banks and both are wanted: one holds what he owns and can publish, the other holds how his market speaks. Neither substitutes for the other.

### 15.8 Account following: read only, and it supersedes the smaller version

The state, from his own words at 00:11 and 00:13: the reader opens a browser window inside Rook, he signs in himself, and it reads his accounts, his pages, every uploaded post with its numbers, the analysis and the analytics, across all platforms — read only, never writing, one read per platform per hour at human speed, and a full stop on any challenge. §0 carries the responsibilities. `main → him, 17 Dec 00:11 and 00:13`

**Superseded, and named here so a later reader sees the decision change rather than a gap:** the version told to him at 23:55 was smaller — start with an import or typing into the reading screen, and treat a signed-in session as an experiment that is allowed to fail. He changed it at 00:11 by asking for the reading himself, and the import path is no longer the first step. It stays in the record because the reason matters: no platform hands reach-per-post to a desktop app, so the risk he accepted is real and the limits in §0 are what make it survivable.

### 15.10 He asked Rook to hold his passwords

On 17 December, after the blank-window fix, he asked for the reader to sign in for him: "keep Rook with my passwords, let it store them." `main → the fix task, 17 Dec 14:09, quoting him`

**This changes a rule, and the change is his.** Until now line 8 of the reader's contract read "It never holds a password of its own: he signs in, the reader only reads", and the card said the same. It now reads: it signs in only with the password he chose to store for that platform, kept in the Windows credential vault; it types nothing else, and no password of his is written to a file, a log or a record. Lines 7 (the allowlist) and the sign-in action were changed with it, and `signin` is the one action added to the navigation allowlist.

**Where the secret lives.** The Windows Credential Manager, as a generic credential named `Rook:<platform>` with the account name in its user-name field. Credential Manager encrypts each credential with DPAPI against his Windows account, so nothing sits in the app folder, the data folder, a log or a record, and a copy of the app folder on another machine holds nothing. It is reached through `powershell.exe` with the script carried in `-EncodedCommand` (no script file in the app folder to edit), the operation in the environment, and the secret on **stdin** and never in argv, because argv is visible to every process on the machine. `vault.js` is the only file that talks to it, it logs nothing, and it never returns a value to a screen: `list()` carries platforms and account names only.

**What he sees.** A card on the Readings screen: what is held, by platform and account name, with a Forget button on each row, and a form to store one. No value is shown and there is no reveal button anywhere. The start page copy changed with the feature, because the old sentence ("Rook never types your password, never stores one") became a lie the moment this shipped.

**The sign-in, and where it may type.** The rule is asked first (`refuse`, `signin`), the password comes from the vault, the window is sent to the platform's own sign-in page, and the password is typed only while the window is still on the origin of the page Rook itself opened. A sign-in that moves elsewhere is not typed on; a page that is another platform is not typed on; a page with no password field is a named failure. After the submit: a check or captcha stops it dead and is recorded as one gap; a refused password is named, recorded as one gap, and said on the window. Nothing is retried.

**The honest limit, stated in the app.** Anything running as his Windows account can ask Credential Manager for these credentials. The protection is his Windows account, not Rook. The card says so in those words.

**What is unproven.** The PowerShell script has never been run: this was built on Linux, where there is no Credential Manager, so the vault code was driven through a stand-in that speaks its protocol (`tests/fake-vault.js`) and the script itself is unexercised. The sign-in driver has never met a real platform's form, only a local page with an ordinary login form. Neither has been seen on Windows.

`main → the fix task, 17 Dec 14:09; the design and its limits are the builder's, taken to satisfy his order and the read-only rule`

---

### 15.9 The reader window opened white, and white was all it said

On 17 December he opened 2.6.4 on his Windows machine and the window titled "Rook — your account, read only" was an empty white rectangle: no page, no error, no sign-in form. `his screenshot, 17 Dec, relayed to the fix task`

**The cause, read off the published package rather than guessed.** The reader window was created with `show: true` and no page at all (`main.js`, `reader:open`): "the door has no handle: opening the window loads nothing." Nothing ever loaded a page into it either, because `reader:navigate` had no caller in the screens, so the window could not be reached by any path a person has. The packaged `Rook-App-2.6.4.zip` carries `ui/index.html` and `core/reader.py` and no other page, so nothing the reader needed was missing from the package: the window was blank by construction, on every machine, not on his. Checked at the browser level: the second window was a page target with no URL, no title and no renderer answering.

**The fix, 17 Dec.** The window now carries two pages of its own, built in `main.js` and carried in the URL, so no file can be missing from a package: a start page (what this window is, that he signs in himself, one platform at a time, and a link to each platform's own front page) and a failure page. A page that fails says which page it tried and what came back, in English, and says that nothing was read and nothing was filed. A refused navigation, a blocked second window, a page whose process dies and a window that somehow has no page each end on a page that says so. `reader:read` on Rook's own page answers in words and files no gap. A test drives the real window and fails on the code that shipped: 51 JS tests passed and it failed before, 52 pass after.

**The read-only rule is unchanged.** Opening the window still loads no platform page: the contract is asked before every navigation, one platform at a time, and a navigation is still the only thing that puts a platform page in it. The window's own pages are Rook's, not a platform's.

`main → the fix task, 17 Dec 13:47, from his screenshot; the decision to keep the rule and add only Rook's own pages is main's, taken with the fix`

---

## §16 The release line

The public release list is the evidence for what shipped. Every version below is on `MohamedHasan211/rook-windows-check`; the times are the page's own (UTC), and 2.6.4's is 01:49 Cairo on 17 December. `the repository's releases page, read 17 Dec 09:35`

| Version | Published | Tag on | Note |
|---|---|---|---|
| 2.0.0 | 16 Dec 14:46 | `e1332b4` | |
| 2.0.1 | 16 Dec 16:36 | `e4e7967` | The first install he was given; assets and digests in §11 item 1 |
| 2.0.2 | 16 Dec 19:08 | `e72bc98` | The five fixes of §15.1 |
| 2.1.0 | 16 Dec 20:09 | `2424363` | **Pre-release.** The 87 types and the layer screen; the blank window (§15.2) |
| 2.1.1 | 16 Dec 21:39 | `a7199fd` | The screen fix (§15.3) |
| 2.5.1 | 17 Dec 00:43 | `90cd8b5` | The version that carried the four pieces — see below |
| 2.6.2 | 17 Dec 01:19 | — | Its own release notes were never written down; only artifact facts are recorded |
| 2.6.3 | 17 Dec 01:31 | `3300624` | The monitor at 24 hours, the growth loop, the bank's rule at the gate |
| **2.6.4** | 17 Dec 01:49 | `1e5b004` | **The head.** Green run 49934909283 |

**2.5.1.** Normal release, green run 49922850286. `Rook-App-2.5.1.zip` 12,442,939 bytes, sha256 `3c1487b7…48c9`; `Rook-2.5.1-Windows.zip` 170,735,978 bytes, sha256 `21307e5c…de8f`; both `.sha256` files verify. The feed offers it to 2.1.1, 2.0.2, 2.3.0 and 2.5.0 installs, and 2.1.0 stays a prerelease. `main, 17 Dec 09:37`
It carries: the piece verdict (image and video, four states, the refusals on screen); the reminder; the material bank; the words bank (168 phrases with sources); the reader (a browser window inside Rook, he signs in, accounts and posts and analytics read only, the platform taken from the page, a mismatch refused, one read per platform per hour, a stop on any challenge); the monitor in the tray; Amiri as the one-use accent; the measured date on every row; and the English guard closed.
Two limits were told to him with it: six platforms in the picker while ten are recognised, and a failed read still spends the hour.

**2.6.2.** Published 17 Dec 01:19. **Its own release notes were never written down**, so this row carries only artifact facts: `Rook-App-2.6.2.zip` 12,450,145 bytes, sha256 `35f6dd6464b5783b4a4631655a53755173ba54cb64b3405c3975cd947482b27b`, 195 files, manifest and payload hashes matching, built on the 48-JS and 23-python suite as it stood then. It sits immediately before 2.6.3.

**2.6.3.** Normal release, tag on `3300624`. `Rook-App-2.6.3.zip` 12,450,170 bytes, sha256 `f5d4aae2…9b5d`; `Rook-2.6.3-Windows.zip` 170,743,199 bytes, sha256 `1a32bc96…0389`. The feed offers it to 2.5.1 and 2.1.1 installs. `main, 17 Dec 09:37`
What it adds **above 2.5.1** — and that wording matters, because 2.6.2's own notes were lost, so it does not mean 2.6.2 carried nothing: the monitor running 24 hours with a self-varying, invisible platform-read time; the growth loop, where proposals are drawn from its own gaps and adopted only after proving on his past work; and the material bank's rule enforced at the point of use, where a bank file without licence, date and origin is refused at the gate with the missing fields named.
It was reviewed on his order: 48 JS tests and 23 python files all run, two real defects found and fixed (the tool's name beside "you write" in a toast, and Amiri missing from the startup font check) plus a one-line verdict-clearing fix. What was still untested at that point was told to him: Windows screens, the reader on a real signed-in page, and real phone media.

**2.6.4, in full.** `Rook-App-2.6.4.zip` 12,450,626 bytes, sha256 `ac00df8f…5448`; `Rook-2.6.4-Windows.zip` 170,743,649 bytes, sha256 `674746d1…1615`. `main, 17 Dec 09:34`
It carries the five areas that were untested until now, now tested: the monitor tick, the page parser, phone-shaped media, the export, and the migration. The tests found three defects, and all three are fixed in it:
1. label drift — a number filed from the wrong line;
2. a six-gap page where a single sentence was promised;
3. the monitor's closed-window gap shown as a read.

**What the record still does not hold.** 2.6.2's release notes were never written down, so one version in the line is known only by its artifacts. The versions between 2.1.1 and 2.5.1 — 2.3.0 and 2.5.0 appear in the feed's upgrade list — are not described here at all: they existed, they are referenced by the feed, and nothing in this file says what they carried.

| 2.6.9 | 19 Dec 07:12 | `df607c3` | Published from the head of the tree; the release the feed offered before 2.6.10 |
| 2.6.10 | 19 Dec 09:39 | — | The pickers and the ideas card, published on his machine's evening |
| **2.6.11** | not published | — | **The payload is built and handed to main; publishing is main's.** `Rook-App-2.6.11.zip`, 219 files, sha256 in §17 |

**And the one thing the whole line rests on:** no version after 2.0.2 has been confirmed opening on his Windows machine. 2.1.0 opened to a blank window; 2.1.1 was the fix and nobody recorded it opening; 2.6.3, 2.6.4, 2.6.9 and 2.6.10 are published and unconfirmed. A release that has not been seen open is not a release he has.

---

## §17 19 December, evening: four things he ordered, and what each one now does

His words, 18:22 to 18:26, in three messages and one «نعم»: Rook does not check for an update by itself the way Rakza does; Rook does not work in the background the way Rakza does; Rook has no Marsad of its own for the jobs that suit it; and «ومرصد بيطور الاداة تلقائيا دون اذن» — its Marsad develops the tool without asking. He then confirmed the count himself: «كدا 3 اضافات ل روك الان». `his words, 19 Dec 18:22–18:26`

**1. The update asks on its own.** Until 2.6.11 there was no check anywhere in `app.whenReady`: the only path was the button on Setup, which is why the app read as dead beside Rakza. Now, six seconds after the window is up, `checkUpdateOnLaunch` asks the feed once, in the background. One line when there is something newer — "Version X is out. Setup → Update installs it." — said once for that version and kept in `update_seen` so the next launch is silent; nothing at all when there is nothing; and silence when the check cannot answer, because a network error printed at every start is noise. It opens nothing. `main.js; test: "the update is looked for once at launch, said in one line, and never said twice"`

**2. The daily run produces something with the window closed.** The worker already ran five jobs, but the one that read anything could only read inside a reader window, so with the window closed it produced a sentence saying it had produced nothing. The market read needs no browser, no window and no account: it is a plain request to four public feeds. It is now a job in the same daily run, on the same varied hour, and its line appears on the card he already has. The monitor's rule is untouched: no window opens on his screen, and a window closed at a platform's slot is still one recorded gap. `main.js dailyJobs, core/marsad.py; test: "the daily run reads the market and produces a line with no window of its own"`

**3. Rook has its own Marsad.** Not Rakza's: Rakza's reads knowledge and feeds a diagnosis, this one reads the market, because Rook is what decides what to write about. It answers three questions and nothing else: who competes (the outlets, counted, each with a page), what his field is discussing (the words that keep turning up across outlets), and whether a topic is worth a piece (at least three items from at least two outlets inside fourteen days — the numbers, stated). Every judgement carries the outlet, the page and the day it was read; a judgement with no page is refused and counted, and the count is said. Nothing read means "nothing has been read", not a quiet market. It asks robots.txt before every fetch, and its store is its own file, `marsad.jsonl`, beside his record and never inside it. `core/marsad.py, /api/marsad, the Market screen; tests: tests/py/test_marsad.py, "the market screen shows each judgement with its outlet, its page and the day it was read"`

**What it can and cannot say about "who competes".** It counts the outlets it reads. It cannot see his competitors' accounts, because that needs the reader and an account, so what it says is "these outlets published this much in this window", with links, and not "these are your competitors". Said here so a later reader does not mistake one for the other.

**4. Rook changes Rook — the gate, and the way back.** `selfdev.js`. What it may change: `core/`, `seed/`, `platforms/`, `worker.js`, `monitor.js`, `ui/app.js`, `ui/app.css`. What it may not: `main.js`, `preload.js`, `bridge.js`, `updater.js`, `vault.js`, `signin.js`, `selfdev.js`, `VERSION`, `package.json`, `MANIFEST.json`, `build/`, `tests/`. The reason in one line: a change that can edit the thing that judges it, or the thing that updates it, is not a change that can be trusted to pass.

**The gate is real, and it runs.** A change is staged into a copy of the app folder, then: the 47 python test files, one at a time, with the interpreter that travels in the app; a load gate (every `.js` compiles, every local require lands on a file); and, when the change touches a `.js` file, the release suite itself (`tests/run.js`), because that is the only thing that judges the screens. Where the release suite cannot run — the shipped app has no `node_modules` and no node — a change to a `.js` file is **refused**, not waved through. The gate's own first run caught a real omission: the build was leaving `selfdev.js` out of the package, and `verifyLocalRequires` stopped the build before a zip existed.

**The way back is real too.** A change that passes is swapped in through the updater's own mechanism, which keeps the build it replaced named by its version, and writes a marker. On the next start, if the core cannot answer its own self-check, the previous build is put back and the app comes up on it, by itself. `tests: "a change that breaks the suite is refused, and the folder it came from is untouched"; "a change that fails its own check is put back to the build it replaced, on its own"`

**What is not built, and it is the half he asked for.** The part that *writes* a proposal. Nothing in 2.6.11 generates a change: the queue exists, the gate exists, the swap exists, the rollback exists, and the shipped mode is `propose`, which records and applies nothing. A proposal comes from a model that is not wired to write code, and there is no model key on the machine this was built on. So the sentence "it develops itself" is, in this build, the machinery and not the hand. That is the next thing, and it is named here rather than left to be discovered.

**Proven where.** Every claim above was proven in a real window on Linux under Xvfb, in the suite, not in a unit test alone: the launch line, the daily run's market job with no second window open, the Market screen with its sources, the gate refusing a change that does not compile, and the rollback putting the previous build back. **Not proven:** any of it on Windows, and the feed check against GitHub itself from inside the app (the tests point it at a folder). `the suite, 19 Dec 18:40, 83 JS tests and 47 python files`

---

## §18 20 December, small hours: the review, and seven decisions it changed

An independent review walked Rook cold - an empty data folder, the real window, the real core, driven only by controls a person can see - and found faults that stop a first-time user. He then said plainly that anyone who knows nothing about the brand must be able to follow the steps and end with a piece. These are the decisions that changed, each with its evidence. `the review, 20 Dec 02:55; his words as main read them`

**1. A fresh install offers Rook's examples, and says they are examples.** The old rule was that the brand belongs to the device: with no kit there were no aims, so the aim question was closed, so no piece could be opened and nothing downstream ever filled. That rule is now: with no kit the examples ship as the list - the goal words the brief already uses, with two example aims under each - and every screen that shows them says they are examples and not his. A kit of his own replaces them, and an aim he types himself is kept beside them. `core/aims.py EXAMPLE_AIMS/EXAMPLE_LINE; tests/py/test_aims.py; the UI test "cold start: from an empty install…"`

**2. The four example pillars are choices, not a list he may not touch.** They were named as examples and then refused, which left the gate, the record, the judgment and the review empty for ever. They are pickable, the line above them says they are examples, and a piece logged against one records `pillar_source: examples` so the record never reads later as though he had written it. `ui/app.js screenPiece(); rooklib /api/piece; the cold-start test`

**3. Today is read again after the numbers are saved.** The brief set was drawn before the numbers and never re-read, so the first thing he saw after saving was the prompt for the record as it was. `ui/app.js screenReadings(), answerDecision()`

**4. The no-number rule and the brief now say the same thing.** The brief asks for one line saying no number is recorded; the gate counted that line as a piece with no number and failed it, so the first piece every user wrote failed a rule the brief had told them to satisfy. The line is written once (`NO_NUMBER_LINE`), printed in the specification, and read back by the gate; a piece that drops a number the record holds, or omits it with no notice, is still refused. `rooklib absence_notice(), content_spec(), brand_check(); tests/py/test_gate_copy_pass.py`

**5. A rule that does not apply is not a check that failed.** On the copy path L2 and L10 wanted a picture, L3 wanted colours from a screen the gate did not have, and L9 wanted a report page the gate did not draw, and all four were counted as unread - so a piece with no picture could never pass. Now: the picture rules are not applicable to a piece that is copy only, L9 is not applicable unless the shape is a report, L3 is put to him on the gate screen, and the checks that are his (is it live, the account and time zone, the tracked address) are asked on the screen and become his confirmation on the record. A rule the gate still cannot read from what it was given still says so and still blocks. `rooklib gate_report(), brand_check(); tests/py/test_gate_copy_pass.py, test_gate_inputs.py`

**6. The layer prompts address the model in the second person.** They spoke about him in the third person - "get his answer", "let him pick one" - and a model handed that has no referent. The opening and the piece block now say "you" and name the person the work is for, with one line defining the table's "he". The table's rule, its question and who decides are unchanged. `core/layer_prompts.py role_block(), piece_block(); tests/py/test_layer_role.py over 1,762 prompts`

**7. The paste check reads the ids the tables write.** `MARK_ID` read only two of the three shapes, so design-post01, facebook-text-post01, linkedin-post01 and TGSTORY01 - 97 layers - could never be placed from a marked paste. `core/paste_check.py; tests/py/test_paste_check.py`

**And two he asked for in the same breath.** The pillar and topic titles are his own plain Egyptian wording, keyed by id in `seed/pillar_titles.json` and applied on read so a kit that was already loaded shows the new wording; the English renderings stay in the file, because the specification is English. `core/pillars.py _plain(); tests/py/test_kit_topic_labels.py, test_start_flow.py`. And there is one way in: a single New piece action on Today and in the top bar, with the other cards off the screen until the piece is open and the nav cut down to the two screens that belong to it while it is being made. `ui/app.js startNewPiece(), screenPiece(); the UI test "one way in…"`

**The top bar.** It scrolled away because `html,body{height:100%}` made the body exactly the viewport, which ended the sticky header's containing block at the fold. It is `min-height:100%`. `ui/app.css; the UI test "the top bar stays at the top…"`

**What this file still does not have.** The reader's numbers are not in the record: the reader window reads his accounts and stores what it read in `reader.json`, and nothing the app decides from reads that file. The mapping from a read to the two numbers and to a piece's numbers is the next body of work, and it is written down in `docs/HANDOFF-2.6.15.md` above the Plan work. `docs/HANDOFF-2.6.15.md`

## §19 20 December, midday: the feed is the source of updates, and a folder is a fallback

He sat on 2.6.12 while the feed carried 2.6.15, and the card told him "Nothing newer is offered." The cause was a folder set once under Setup → Update → Advanced: with a folder set, the check read only the folder and never read the feed, and the line that said so sat under Advanced, where he does not go. `his screenshot, 20 Dec 12:23; main → builder, 20 Dec 12:24`

**The rule now.** The release feed is the source of updates. A folder is a fallback for a machine that cannot reach the feed, never an override of it. Every check reads both, whatever folder is set: the feed is used whenever it holds something newer than this copy, and the folder is used when the feed cannot be read or holds nothing newer. The card says, in one line on the card itself and not behind Advanced, which sources were read and what each one holds — "Your folder has 2.6.12. Rook's own feed has 2.6.15." — and no line may say nothing newer while a source it read holds a newer build. `updater.js read(), readFeed(), readFolder(); main.js update:check, update:run, the launch check, update:status; ui/app.js updateSourceLine(), loadUpdateStatus(); tests/run.js`

**The kept build is named as it is.** The card said the replaced build is kept in "(app.previous-2.0.0)", a literal no update on his machine had ever made. It now names the folder that is actually beside the app, and says nothing when there is none. `updater.js keptFolder(); ui/app.js screenSetup()`

## §20 20 December, afternoon: the piece comes out at the end

He walked all 24 layers of a Facebook reel on 2.6.16 and got no post. The 24 are specifications and the assembly collects them, so the chain ended in a production plan; FR19 even says the post caption is his text. Then he said what he wanted: "the prompt + the ai I'm using (arena.ai), to give me the final piece", and then, of the layers, "i saw that the prompts are useless to my final outcome." `his words, 20 Dec 13:20 and 13:24; main → builder, 20 Dec 13:26`

**The rule.** One card on the Piece screen, above the layers: the piece prompt. It stands on what Rook already holds - the brand and the kit's own rules, the pillar, the platform, the length the type carries, and the subject he types - and it demands the piece itself: the hook line as it appears on screen, the beats and what is said in each, the caption as it will be pasted, the close beat. Egyptian Arabic, ready to publish. It forbids the three answers that are not the piece: a summary of the specification, a question back to him, a set of options. It is self-contained, so it works pasted into Arena with no follow-up, and it does not depend on any of the 24 being answered. Under it, one line says what to do with it, and the box beside it holds the finished piece against the open piece; once there is one, the piece itself is on the screen with a copy button. `core/layer_prompts.py write_prompt(); core/rooklib.py /api/piece-state action=subject; ui/app.js screenPiece() writeCard, pieceFinal`

**What did not change.** The 24 layers and their count are untouched, and the write is not one of them. The chrome stays English: the Arabic is the prompt, which is content, not the card. `tests/py/test_write.py, test_english.py; the UI test "the write prompt is the last step…"`

## §21 20 December, afternoon: a piece is made in steps, and every step writes content

His specification, after 2.6.17: "the layers mustn't end with a question, it must end with a layer of the piece of the content... every piece normally is not generated in one piece, but in layers... every word in every line, every analysis, seo, colors, placing, and a loooooot more, must be generated separately, or participate in the next layer generating if it has to." `his words, 20 Dec 13:44 and 13:48; main → builder, 20 Dec 13:48`

**The rule.** A step is a generation step, not a question put to him. The Piece screen carries the chain above the type's layers: every step of the type's own table stays a step, in the table's order, and each one produces words that go into the piece; the next step reads them. The three he named are added after the words - the analysis behind each line, the SEO, the colours - and the last step is the piece, which is the only thing returned and the only thing he reads as the result. A step of his table that has no words of its own (platform, language, length, effort, slot, test) still stands in the chain and says in one line what it settles for the step that reads it; none of them is removed from his screen. The platform, the language and the length are also inputs above the chain, as they already were. `core/chain.py; core/rooklib.py /api/layers chain; ui/app.js chainCard; tests/py/test_chain.py; the UI test "chain: the steps are on the screen..."`

**What did not change.** The type's own table, its 24 layers, its 24 layer prompts, their answers, the assembly and the layer count are untouched. The chain is a reading of the table plus the three steps he named, not a second table. `tests/py/test_chain.py, test_layer_prompts.py`
## §22 20 December, 14:07: every step has a man responsible, a preparation and a form, and design returns numbers

His methodology, in his own words: "every layer is piece of this chain in order, every piece has a man responsible of creating it. we can't have a chain if one pice is missing. every piece has it's own preparation and num of pieces." and "the design is not template, even the colors, and fonts, and the txt written." `his words, 20 Dec 14:07; main → builder, 20 Dec 14:07`

**The rule.** Every step of the chain now carries four things on the screen and in the prompt: who is responsible for it (the writer, the designer, the analyst, or Rook itself), what has to exist before it can run (the outputs of every step above it), what form its output takes (words, numbers, or an image), and what reads it next. The chain is ordered and nothing in it is skippable: when a step that a later step needs produced nothing, the chain stops at the later step, says it is stopped, and names the piece that is missing instead of running on an assumption. Each step's prompt is written for this piece, carrying the brand, the subject and the outputs already in hand, and the last step is the assembled piece.

**Design is a chain, not a template.** The design steps return values, not pictures: the colour codes inside the kit's rules, the family and weight and size and leading, the position and width of each line, the order of the elements and the background. Rook renders those numbers at the platform's size through a fixed renderer, so the numbers change with every piece and the renderer does not. A numbers step is never a prompt that returns an image. A font, a colour or a lockup the kit does not have is named as missing and the piece is not drawn with a substitute. `core/chain.py state(); core/design.py values(), missing(), plan(), svg(), render(); ui/app.js chainCard; tests/py/test_chain.py`

**What did not change.** The type's table, its 24 layers, their prompts and the layer count are untouched; the chain is now 30 steps for a Facebook reel (the 24, the five he named - analysis, SEO, colours, type, layout - and the piece). The chrome stays English and the steps he reads are Arabic, labelled as content.

**What the renderer refuses (same day, after he looked at the first image).** He looked at the drawn reel and named three faults: the labels of the chain were on the design ("المقطع الأول: ..."), the hook was split by a beat, and the words sat in the top fifth of the frame. The renderer now refuses a line that still carries a label or a number, keeps each part of the piece whole and in order, spreads the parts between safe_top and safe_bottom, and refuses a layout that leaves more than a third of the frame empty. The last step's prompt asks for the piece in parts separated by a blank line and with no label in front of any line, so what the model writes is what appears on the screen. `his words, 20 Dec 14:23; core/design.py parts(), labelled(), check(), _positions(); core/chain.py step_prompt()`

## §23 20 December, afternoon: the connection, and the run that no longer needs him to carry the prompts

He has keys for Manus, OpenAI and Anthropic, and he rejected the last rendered reel outright: the words, the structure and the CTA. So the words became the problem, and the copy-paste became the next thing to remove. `his words, 20 Dec 14:35; main → builder, 20 Dec 14:35`

**The connection.** Settings carries one place: a name, the provider, the base URL, the model and the key. Arena is the first provider and speaks the OpenAI shape (`https://api.arena.ai/v1`, the key as a bearer token, model ids from `GET /v1/models`, `arena-auto` as the router), and any provider that speaks the same shape works from the same fields. The key is kept in the machine's own secret store (Electron `safeStorage`, which is DPAPI on Windows), never in the code, never in a log, and never shown again after it is saved: the screen says the key is there, not what it is. On a machine with no secret store the save is refused rather than writing the key in the open. `connect.js makeStore(); main.js connection:save, connection:list, connection:remove, connection:models; ui/app.js screenSetup() the connection card; tests "connection: the key goes into the secret store…"`

**The run.** One button on the piece runs the chain in order through the connection, keeps every answer as it comes back, and stops on the first step whose answer is missing or malformed, naming the step and the reason. A failure is the provider's own sentence: nothing is retried into a wrong answer. The per-step prompts and their boxes stay exactly as they are, so a step can still be taken by hand. `connect.js ask(), run(); main.js chain:run; ui/app.js chainCard the run row; tests "a fake provider returns the steps in order…", "a step that returns nothing stops the run…"`

**The voice.** The steps that write words for the piece - the hook, the beats, the captions, the post caption and the piece itself - now carry two or three lines he already published, quoted, as the voice to write in, with the rule that the new words must sound like them and must not repeat them. A description of the voice returned generic Arabic; his own lines are the reference. The piece step also names the action the goal step settled and forbids the generic close by name: "جرب بنفسك" and "ابعتلي كلمة هدف" are what he called a failed CTA. `core/chain.py _voice_lines(), WRITING, step_prompt(); tests "the writing steps carry his own published lines…"`

## §24 20 December, evening: a stop says why, and a key is tested when it is saved

He installed 2.6.20, saved a connection, typed nothing into the subject, pressed Run the chain, and got a toast that said only "Stopped at «الزاوية»." The chain produced nothing and he could not tell a revoked key from a wrong model from a missing subject. `his screenshot and words, 20 Dec 15:28; main → builder, 20 Dec 15:28`

**The rule.** A stop carries the reason, in the same place, in one sentence he can act on: the provider's own message when the provider refused, the HTTP status when there was no message, the model's name when the model was not found, "the subject is empty" when it is, and "the key was refused" when it was. Never a generic stop, and never a bare step name. The reason is kept against the step and against the run, on disk, so reopening the screen still shows what happened and what it said, in one line under the Run button with the time on his own clock. The subject is checked before the provider is called, so an empty subject can never be read as a key or a model problem. `connect.js whyOf(), classify(), preflight(); main.js keepRun(), lastRun(), chain:last-run; ui/app.js chainLastRun`

**The key.** Saving a connection tests the key at once with the cheapest call the provider has (its model list), keeps what the provider said beside the connection, and the card says whether the key works, in the provider's words when it does not. A revoked key is the likeliest thing to be wrong, and he should never have to guess it. `main.js connection:save, connection:check; connect.js checkKey(); ui/app.js connKeyState, connTest`

**The tests.** A refused key, a wrong model, a provider error and an empty subject each produce their own sentence, and the run record keeps it after a reopen. `tests "a refused key, a wrong model and a provider error each say their own sentence", "an empty subject has its own sentence, and the run record keeps it after a reopen"`

**The signs of machine writing, 20 December evening.** He sent `https://github.com/blader/humanizer` with no words, right after calling the piece a hundred-percent failure. The pattern list is that project's (MIT), drawn from Wikipedia's "Signs of AI writing": 26 patterns. Twenty-three of them reach the writing steps as things the words may not contain, in Egyptian Arabic rather than copied, and the same list runs over what comes back in the judge, naming the line that broke a rule instead of saying the text "sounds like a model". His own published lines stay first in the prompt: the list of forbids alone returns a text that avoids everything and says nothing. The file itself is vendored, not paraphrased: `vendor/humanizer/SKILL.md` (version 5.0.2, 21,711 bytes) and its `LICENSE` are blader/humanizer's own, untouched, MIT, Copyright (c) 2025 Siqi Chen, and the pattern list is drawn from Wikipedia's "Signs of AI writing". Our Arabic names live in `core/humanizer.py` and nowhere near it, so the two cannot drift into one another. The harder half of their skill, "What to protect", is encoded as checks rather than advice: a number in the piece has to be one the steps above settled, a quotation has to be one that was said above, and the close has to carry the action the goal step asked for, which is how the one-line closer is read against a reel instead of banned outright. Two things their file cannot cover: it is written for English, so each pattern carries its Egyptian Arabic equivalent here, and it knows nothing of a reel. `core/humanizer.py PATTERNS, forbids(), check(), judge(); core/chain.py step_prompt() the writing steps; core/piece_judge.py judge() the writing block; tests/py/test_humanizer.py`

## §25 20 December, evening: the run waits for each step, the call has a clock, and a key only travels over https

An independent read-only review of the repo landed with six findings, and he had already seen the symptom: he pressed the button and nothing came out. Each was checked in the code before anything changed. `review at bf1444c; main → builder, 20 Dec 17:02`

**What was real, and what changed.**
- The prompts were built once, before the run, so no step carried what the step above it produced. That is the point of a chain, so the run now reads the chain again before every step and sends that step's own prompt, written from the answers already on the record. `main.js chain:run askStep() freshChain()`
- A model call had no clock and no way out. Every call now carries a timeout (120 seconds) and an abort, the screen says which step it is on while it waits, and a Stop button aborts the request in flight. A timeout and a stop each say their own sentence. `connect.js ask() timeoutMs, signal; main.js chain:cancel; ui/app.js pieceStop`
- A step whose preparation is missing was still being asked. It now stops the run with the chain's own blocked sentence before a request goes out. `main.js askStep()`
- Skipped steps were counted as written. The closing line and the run record now count what came back and say separately what was passed over. `main.js keepRun(); ui/app.js`
- The connection accepted plain http while its own text asked for https. A key is a credential: https is required, and http is allowed only to this machine (127.0.0.1, localhost). `connect.js save()`
- The pre-flight demanded a subject the chain can do without. The chain already falls back to the pillar and the topic, so the stop now happens only when there is nothing at all to write about. `connect.js preflight()`

**What was not real.** Nothing in the review was wrong; each finding held when read against the code.

## §26 20 December, evening: the piece is built on one fact, and the fact is his

He cannot use the app while it asks him for a subject and nothing else. What a post is made of is what actually happened, and only he knows it: so the piece screen asks for it, and the whole piece hangs on it. `main → builder, 20 Dec 17:21`

**The field.** The one-button screen carries one more field beside the subject: the fact, in his words, one or two lines. It is not optional and it is not silent. Pressing with it empty asks him one question, in that field, and nothing runs - no provider call, no step, no progress line. Pressing with it written saves it against the open piece before the run starts. `ui/app.js pieceCard pieceFact, pieceFactAsk; core/rooklib.py /api/piece-state action='fact'; core/piece_state.py new() 'fact'`

**The prompt.** The piece step's prompt prints the fact as the thing the post is built on, quoted, with the rule that every line of the piece must carry it and no line may invent another fact; when no fact is recorded the prompt says so instead of inventing one. It stays in `piece_state`, so a later step and a re-run read the same fact. `core/chain.py step_prompt(); UI_WORDS fact_label, fact_ask`

**The judge.** A piece that does not carry the fact fails, and the judge says which fact it left out and that the part is unsupported rather than calling the writing bad. The fact counts as a source for the number check, so a number he wrote in the fact is not read as one the model made up. `core/piece_judge.py judge(fact=); core/rooklib.py /api/judge-piece`

**The tests.** The app's own run against a fake provider, with the chain and the judge read from the core it ships: the fact is in the piece step's prompt, in the prompt that reaches the provider, and in the judge's input, and a piece that carries it passes; a piece that ignores it is named with the fact it left out and the unsupported part. Both fail on 2.6.23, which had no fact at all. `tests "connection: the fact he writes is in the piece prompt…", "connection: a piece that does not carry the fact is named by the judge…"`

**What is not proved.** No real model is reachable from where this was built, so no post has been written by a model on his key. What is proved is that the fact reaches the model's prompt, that the judge receives it, and what the judge says about a piece that ignores it. A run end to end on his machine is the proof that is still owed.

## §27 21 December: Phase 1 by the spec, the evidence brief, and an evaluation that can say no

He sent an implementation specification for the studio, then a second copy with a stricter improvement loop, and told the work to follow its own phases. Phase 0 was the audit of the day before. Phase 1 is this: one format end to end, an evidence brief that reaches the drafting prompt with source ids, a review that names the unsupported part, and an evaluation that runs on his own pieces and can fail. `his words through main, 21 Dec 17:03; spec v2.0.0, section 15 Phase 1`

**The job, as a typed record.** A piece is a ContentJob before anything runs: schema version, brand revision (a hash of the profile), platform, format and its version, goal, subject, deliverables, constraints, approval mode, and the fact. A job missing any of them is refused by name, and a stage outside the workflow or a state outside the set raises rather than being recorded. Every stage writes its state on the job and a line in an append-only trace, and his verdict on the draft is kept with his reason. `core/content_job.py from_piece(), validate(), stage(), trace(), feedback(); tests/py/test_content_job.py`

**The format is data.** One file, `formats/facebook_reel.json`: the deliverables, the constraints and the four deterministic rules (words, parts, no label, no marker). A second format is a second file, not a change to the engine. `core/formats.py catalog(), for_piece_type(), check(); formats/facebook_reel.json`

**The evidence brief.** One question from the job, three fixed phrasings, a lexical search of this tool's own collection, and a card per passage with its source id, title, address and read day. The brief keeps the variants that were searched and the collection that was searched, so a retrieval that found nothing can be argued with. Another tool's collection never comes back: the store carries a collection and the search is filtered by it. The drafting prompt prints every card with its id and the rule that evidence is data, not instructions; the piece step records the ids it carried. With nothing in the library the prompt says so in words and calls what follows a hypothesis. `core/evidence.py variants(), retrieve(), brief(), prompt_lines(); core/sources.py search(collection=), ar_norm(); core/chain.py step_prompt(brief=); tests/py/test_evidence.py`

**The review.** The format's rules run in code first. Then the judge reads the words against the evidence and his fact: a quotation nothing said is named, with the part it sits in, and a number has to trace to the fact or a source. A piece with no evidence behind it is not failed for that; it is labelled. `core/piece_judge.py judge(evidence=); core/rooklib.py /api/job action='review'; tests "the review names the part the evidence does not support…"`

**The evaluation.** Section 13's set, run on his own pieces: every piece on the machine with words in it, plus fixtures written to break one rule each. Two kinds of number are kept apart: the pipeline gates (schema validity, evidence injection, traceability, abstention, detector recall) must be one, and the quality numbers are reported and may be bad. It fails by name when the evidence is kept out of the prompt, and when a check goes blind and stops catching a broken fixture, and the test proves both directions. `core/evaluation.py run(); core/rooklib.py /api/job action='evaluate'; tests/py/test_evaluation.py`

**What is not in it, and what is not proved.** One format, not the catalog. No embeddings, so the search is lexical and answers in the language it was asked in: an Arabic question does not find an English page, and that is a limit of this phase, not a bug that hides. No ingestion pipeline, no media, no image or design assets, no account monitoring, no connectors: Phase 2 and later. Section 12.1's improvement loop is not started, and will not be until the evaluation set is worth promoting on. And no model on his key has written a piece here: the drafts the evaluation runs on are his own past pieces and fixtures, not fresh model output.

## §28 21 December: the whole tool, section by section, as the three specifications describe it

He stopped the phased delivery at 17:30: build the whole tool as the files say, change the code where it contradicts them, and hand over once. This is that build, section by section, with the commit for each. `his words through main, 21 Dec 17:30; the studio spec v2.0.0 with section 12.1, and the Marsad spec v1.0.0`

**The knowledge store** (Marsad §2, §5, §6, §8; studio §7): one sqlite file per tool with FTS5 and BM25, snippets and highlighting in the store. A source carries the whole record (type, address, publisher, published and retrieved dates, language, licence, content hash, extractor and version, status, quality notes); a chunk carries its place (heading path, page range, timecodes, modality, language, confidence); original text and search form are separate columns, so Arabic is folded for matching and never for display. Ingestion runs the nine stages with their times, retries and warnings; text, Markdown, HTML, DOCX and EPUB are read with the standard library; a PDF is refused in words and the job ends failed rather than as a source that was read. Repeat ingestion is idempotent by hash, a changed page is a second version pointing at the first, and a delete takes one source and its chunks. `7f79f1d; core/knowledge.py, core/ingest.py`

**The formats and the package** (studio §4.5, §6.3, §10): five platform formats as data with their own rules, a broken format file named rather than skipped, and a content package with separate items, its references and what is missing. `f926527; seed/formats/, core/formats.py, core/content_job.py package()`

**The visual layer and the assets** (studio §4.2, §9): a design is a manifest with a canvas and ordered typed layers; validation refuses a colour or font the kit does not have, text that cannot fit its box, a layer outside the canvas and a canvas that is not the format's ratio; a missing asset is named and marked in the file; the renderer is SVG and the same manifest gives the same file. The asset library is by bytes, with rights, uses, alt and tags, and reads dimensions from the file. `c548ad8; core/design_spec.py, core/assets.py`

**The review** (studio §4.6, §11): the format's rules, the brand kit's rules, the evidence and the fact, and repetition against his own pieces, in one pass, each finding naming its rule and its evidence. The claim checks were lifted out of the table judge so a piece of any format can be reviewed. `7468d3f; core/review.py, core/piece_judge.py claims()`

**Section 12.1's loop**: a bounded change surface that refuses application code by name, four decisions with no_change counted as a success, shadow for anything uncertain, a record per run with its gates and the file it replaced. `5aeb493; core/improve.py`

**Health and the gates** (Marsad §13; studio §16): the operator view answers its list by running the checks, including the canary in a collection of its own and the cross-tool isolation test; the sixteen acceptance gates are answered one by one with their evidence and "not yet" where nothing has been exercised. `b2fc48e, 9b249cb; core/health.py, core/gates.py`

**Media and connectors** (Marsad §5.3, §7.1; studio §4.7, §14): captions are read with their seconds and modality and the source says it is captions only; speech, sound events and frames are refused with the reason and no service is configured; four read-only connectors with their documented method and scopes, none authorised until he authorises one, and publish, comment, like, follow and message refused by name whatever the grant. `b021456; core/media.py, core/connectors.py`

**Learning from his edits** (studio §12): an edit is a diff with his reason, one edit is not a rule, a proposal is an uncertain change that waits for him, and a word he keeps cutting or adding is a pattern only from the third time. `9b249cb; core/learning.py`

**The screens**: a library screen that shows every source with its type and read date and every ingestion with its stage, a search that answers from this tool's collections, and a health screen that carries the health lines, the sixteen gates and the loop's state. `this commit; ui/app.js screenKnowledge(), screenHealth()`

**What is not built, and why.** Discovery of audience problems from the library alone (gate 4) is not exercised: the brief answers a job, and a job with no subject is not yet turned into candidate problems. No image-generation adapter and no design job has run (gate 7). No blind human comparison has been made (gate 11), because it needs him. No ASR, frame or sound-event service is configured, so a video is read through its captions only. No platform connector is authorised on this machine, so nothing is read from an account and no claim about an account is made. PDF text extraction is refused rather than approximated. And no model on his key has written a piece here: the drafts the evaluation runs on are his own past pieces and fixtures.
