# Silenor revival plan (December 2026)

## Where we stand

Pulled from the channel on 6 Dec 2026:

| | |
|---|---|
| Uploads | 196 (Feb 9 · Mar 56 · Apr 34 · May 77 · Jun 20), then nothing for ~6 months |
| Subscribers | 332 |
| Total views | 94k (median 447 per reel, best 1,480) |
| Likes | 2.9% of views (median) |
| Comments | 126 across all 196 reels, about 0.6 per reel |

### What the data says

**Length decides everything.**

| Length | Reels | Median views |
|---|---|---|
| ≤ 25 s | 28 | 549 |
| **26–30 s** | **57** | **745** |
| 31–35 s | 60 | 486 |
| 36–45 s | 39 | 151 |
| > 45 s | 12 | 176 |

Every story reel (Three Stonecutters, Croesus, Bamboo Secret, Cathedral Builder) ran
over a minute and flopped (3–11 views). **Target 26–30 seconds, about 55–70 spoken words.**

**What won:** blunt second-person truths about **silent power and respect** (Stop
chasing, Silence isn't weakness, Respect Is Quiet, Stop Explaining Yourself),
**discipline over excuses** (You Are Not Busy, Most People Won't, Full Send), and
**the hidden version of you** (The Version They Haven't Met, They Want You Tired,
Dead Men Talk).

**What didn't work:** stories and history lessons, anything over 35 seconds, and the
"Type WORD" comment call to action (almost no one types it).

## The plan

### Content pillars (target mix)

| Pillar | Share | Why |
|---|---|---|
| Silent power and respect | 30% | Our proven winner |
| Discipline over excuses | 30% | Proven winner; it's the brand's core word |
| Focus and attention | 20% | **New.** Phone, notifications, mornings. Real pain for real people, and the bridge to Nudge and Silenor products |
| People and boundaries | 10% | Loyalty and outgrowing people did well |
| Comeback and identity | 10% | Fits our own return, and December's "lost year" mood |

### Writing rules (for every script, ours and the autopilot's)

1. **55–70 words.** Hook ≤ 9 words, 3 lines of conflict, 3 lines of shift, 1 punch, 1 engage.
2. **Every line is one complete sentence ending in `.` or `?`.** The voice engine joins a
   section's lines into one take, and the full stop is what makes it pause like a real
   speaker. Lines without punctuation run together.
3. **No em dashes, ellipses or line breaks mid-sentence.** The voice either reads them
   oddly or rushes through them, and the captions split in strange places.
4. **Short words, spoken rhythm.** Read it out loud. If you stumble, the voice will too.
5. **The punch is the screenshot line**, 3–7 words.
6. **Call to action: vary it.** Mix three kinds and keep the one that wins:
   - a real question: *Comment the first thing you do after waking up.*
   - a save: *Save this for the next time you open your phone without thinking.*
   - the classic: *Type BACK if today is your day one.*

### Cadence

- **Weeks 1–4: 2 reels a day**, every day, at fixed slots (13:00 and 21:00 IST).
  Consistency beats volume. 2 a day for 30 days is 60 reels.
- Write in batches of about 20 (10 days). Batch 01 is in
  [script-examples/revival-batch-01.md](script-examples/revival-batch-01.md).
- Autopilot fills gaps, but nothing goes out unreviewed.

### Phases

**Phase 1: Return (weeks 1–2).** Batch 01. Open with the timely ones (`year_not_over`,
`comeback_rule`), then put `silenor_code` out early: it states what the brand stands for,
and every later product reel leans on it.

**Phase 2: Build the habit of watching (weeks 3–4).** Double down on whichever pillar wins
in Phase 1. Start a recurring series, e.g. **The Silenor Code #1, #2, …**, one rule per reel.
Series make people follow to see the next one.

**Phase 3: Introduce the products (week 5 on).** Use a ratio of **4 value reels to 1
product reel**. A product reel still has to be a value reel on its own: it teaches the idea
(e.g. *why your phone owns your mornings*) and only at the end names the tool
(*That is why we built Nudge.*).

Shorts don't allow clickable links in descriptions or comments, so traffic to
**silenor.co** comes from the channel banner links, the About page, saying
*silenor dot co* in a reel, and the "Related video" link on each Short.

Suggested product ladder:

1. **Free:** *The Silenor Code*, a one-page discipline system at silenor.co, collecting emails.
2. **Nudge:** focus and phone-discipline app. Waitlist on silenor.co first, launch later.
3. **Paid digital products** once the email list exists, e.g. a 30-day discipline program
   or a planner.

### Measure (weekly, YouTube Studio → each Short)

| Metric | Healthy | If not |
|---|---|---|
| **Viewed vs swiped away** | ≥ 65% viewed | The hook is weak: rewrite hooks first |
| **Average % viewed** | ≥ 80% | Too long or a slow middle: cut words |
| Subscribers per reel | rising week to week | Punch and CTA don't land, or the topic is off-brand |
| Comments per reel | > 2 | Keep whichever CTA type got them |

Every two weeks: rank pillars by median views and shift the next batch toward the winners.

## Engine fixes before the big push

The two autopilot reels were dropped because the delivery sounded unnatural. Likely causes
found in the code:

1. **The voice settings rush it.** Hook and punch use `exaggeration` 0.75–0.82 with
   `cfg_weight` 0.55–0.62. In Chatterbox, high exaggeration speeds speech up, and a higher
   cfg_weight doesn't slow it back down. Natural, deliberate pacing needs a lower
   cfg_weight (about 0.3–0.4) and moderate exaggeration (about 0.5–0.65).
2. **No pauses.** Each section is generated as one run-on take, and sections are glued
   together with zero silence. A real speaker breathes between thoughts.
3. **The autopilot prompt** doesn't enforce the writing rules above (one sentence per line,
   no dashes, 55–70 words) and doesn't know the new pillars.

Proposed changes:

- generate the voice one sentence at a time, with short pauses between sentences
  (~0.2 s) and longer ones between sections (~0.4 s);
- retune the per-section settings for calm authority instead of hype;
- teach autopilot the rules and pillars, with batch 01 as its style examples;
- give titles a clean look (hook phrase + at most 3 hashtags, not 8), and put a fixed
  footer in every description: *Silenor. Discipline in silence. silenor.co*.

Test by rendering 3 reels from batch 01 before and after, and compare them side by side.
