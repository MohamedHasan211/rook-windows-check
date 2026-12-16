# Rook

One decision a day, from numbers. It does not make content and does not write it.
It tells you what to make, and why, and leaves the making to you.

**Python 3 and a browser. Nothing to install.** No account. No internet except the one Telegram call, and only if you turn the morning message on.

---

## Start

1. Unzip this folder anywhere.
2. Double-click `Rook.bat`.
3. The browser opens on Rook. The black window shows two addresses: one for this machine, one for your phone on the same Wi-Fi.

On Linux or macOS: `./start.sh` or `python3 rook.py`.

---

## What it does

**Today** — one assignment: which pillar, which topic, which shape, what the piece has to do, and the numbers behind the choice. One item, never a menu.

The decision, in this order:

1. Nothing published → the first piece is the first pillar, as a post.
2. Any pillar with nothing published → that pillar, because an empty pillar is a hole in the frame.
3. Otherwise → the pillar with the fewest pieces, and inside it the topic used least.

The job follows the stage: under 30 pieces is awareness, 30 to 100 is proof, past that it can be sales once reach is known.

**State** — published in total, per pillar, per shape, and when the last one went out. Reach and engagement are not connected yet, so they show as unknown. Unknown is not zero.

**Before you write** — under the day's assignment there is a prompt for the piece: what it has to say, who it is for, the shape and the length, and the rules written as constraints. Read it yourself or take it to any tool you write in. One button copies it as plain text. Rook writes none of it: there is no line in it that you could paste straight onto the post.

**Log a piece** — nothing is connected, so this is how the state learns. One line per published piece, plus the words and the colours that went on it, because that is what the brand gate reads.

**The brand** — Rook carries `brand.json` and the rulebook as data, imported by `tools/seed_brand.py`, never retyped. The ten locked rules, the ten guided ones, the tagline, the mark and the palette are read from those two files, so the tool and the brand cannot drift. If `brand.json` moves and Rook is still carrying the older copy, the screen says so and tells you to reseed.

**The gate** — when you log a piece it is checked against the locked rules, and anything outside is named by rule number in one line, in the same place you logged it. A link on the surface is `L7`. A tagline that is not word for word is `L4`. A banned word is named as the word. A topic on the topics-out list is flagged when it is written, not after it is published.

It does not block you. The piece still counts, because a tool that refuses your own work is a tool you stop opening. A break you meant to make is kept with one line of reason, and it is written into `~/Rook/exceptions-log.md` in the rulebook's own table shape. Three written exceptions on the same rule and the screen says the rule needs fixing, not that the fourth exception is refused.

It does not check what it cannot see. The mark's geometry, the wardrobe, the empty space: those need the file or the photo, so the audit says it could not check them instead of passing them.

**The audit** — the weekly sheet you used to fill in by hand is gone. Rook reads what was published in the last seven days and says what fell outside, or says nothing if nothing did.

**What actually happened** — the shape of the account read, with nothing connected. Instagram, Facebook page and TikTok are listed with a tick, a guided setup and one confirmation step for which account is the right one. Unticking keeps the account and everything already read. The read runs once a day at a random minute inside a window you set, never a fixed time.

Each row says on it that this build cannot read that platform yet, because reading needs a signed-in browser session and Rook has none. Ticking records the setup, not a read. When the read runs it records what it found, and with nothing readable it records that nothing was read rather than a number. It reads two things and nothing else: the counts that move the stage, and whether each published piece got any response at all. It never writes to a platform, and it stops at the first challenge instead of pushing through one.

**Phone** — the same app, the same version, opened from the phone on the same Wi-Fi. Not from outside your network.

**Morning message** — Rook can send the day's decision to your phone on Telegram. You make a bot with @BotFather (free, two minutes), paste its token here, send the bot any message, press Connect, and set a time. The message is the same four lines the screen shows. The token lives in the data folder, is never shown back to you, and goes nowhere except Telegram. If the laptop was asleep at that hour, the message goes out when it next starts and says it is late. With no token, nothing is sent and the app says so in one line.

**Update** — one procedure, three steps.

The record, the settings and the backups are not in the app folder, so replacing the folder cannot touch them.

1. Quit Rook.
2. Unzip the new zip over the Rook folder, and let it replace the files it asks about.
3. Start Rook. The header should show the new version.

From 1.6.0 onward the app does this itself: **Update**, pick the zip. It checks the version, copies one file at a time, verifies the folder against the manifest that travels in the zip, and keeps the previous build in `~/Rook/updates` to put back. If it is stopped halfway, the next start puts the previous build back and says so. If a file in the folder does not match the manifest, the screen says the folder is not one build and offers one button to put the last one back.

---

## The judgment, and the organs

**The judgment** — Burhan's own engine, inside Rook as a module, judges the numbers you read from a platform. One platform at a time, never pooled. Every figure in a sentence is the engine's own calculation, and clicking it opens the arithmetic behind it: the formula, the numbers put into it, and the steps. The engine prints its own verdicts and Rook prints them unchanged, including `impossible with this data` when the count cannot decide anything. It needs a few records before it will call a trend, and it says the count it needs in its own words rather than showing an empty screen.

**Reading a piece** — open the platform's own page for the piece and put in what it shows, with the page and the date. Reach and engagement are the two it always asks for; likes, comments, shares and saves are optional, and an empty one stays empty. Nothing is filled in with a zero. With those four in, the engagement, save and share rates can be computed; without them the rate says plainly that no record carries both parts. Reading the same piece again on the same platform replaces the earlier reading rather than counting it twice.

**The organs** — every section names the organ behind it, in the words you used for them: العين، العقل، الذاكرة، الإيد، الروح، الدماء، الشرايين، القدمان، الجسد. Beside the name is its state, so a section whose organ is not built yet says so instead of filling the space.

---

## Your record, and the copies

The record is one append-only file of events. Nothing is edited in place, every line is written whole, and every count on the screen is derived from it, so there is no second copy of a number to drift.

A backup is written when Rook starts and again every half hour if the record changed: a zip named by the day in `~/Rook-backups`, and a second copy of it in the app folder's `backups`. Both folders are on this machine. To keep a copy somewhere else, set `backup_dir` in `~/Rook/settings.json` to a folder on another drive or a synced folder and the second copy goes there instead. Fourteen days are kept.

To put a backup back by hand: unzip the newest file in `~/Rook-backups` into `~/Rook`. Rook keeps the files it replaces, next to them, with `.before-restore-` and the time in the name.

If the record is missing or a line of it cannot be read, Rook opens and says exactly that, with the path and the newest backup, and offers to put it back. It does not open empty and it does not start fresh quietly.

---

## Folders

| What | Where |
|---|---|
| The app | the folder you unzipped |
| Your data | `~/Rook` — settings, the event log, the exceptions log, the update log |
| Your backups | `~/Rook-backups` and the app folder's `backups` |
| Previous builds | `~/Rook/updates` — kept by the updater, four of them, and the staging copy while one runs |

The updater replaces the app folder only. Your data sits outside it, which is why an update cannot destroy your work.

---

## What it does not do

- It does not write copy, suggest lines, or render images.
- It does not publish anything.
- It does not score you.
- It does not connect to analytics yet, so it never invents reach.
