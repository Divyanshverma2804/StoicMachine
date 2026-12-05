# Silenor growth plan: identity, funnel, and what to build

Silenor is a discipline brand: **discipline in silence**. In March, viewers started to
recognise Silenor as an identity, not just a channel. This plan turns the reel machine
into the top of a funnel: **Shorts → channel → silenor.co → email → products** (Nudge app,
digital products).

Audience: mostly US, UK, Canada, Australia. English, 18–34, overstimulated, ambitious
but inconsistent, living on their phone. What they need but often don't name: **a quiet
system for staying consistent**, and protection of their attention.

---

## 1. Identity: make every reel unmistakably Silenor

| Lever | What to do | Where it lives |
|---|---|---|
| **One signature look** | Same font, gold accent, dark grade, same end card. Viewers should recognise a Silenor reel before reading a word. | Template **Silenor Signature** (starter pack) as the default |
| **Five pillars** | Silence (speak less, move more) · Discipline (systems over motivation) · Self-respect (standards, boundaries) · Focus (attention is the currency) · Quiet ambition (the hidden work) | Categories + autopilot prompt |
| **Recurring series** | Numbered formats people come back for: **The Silenor Code #N** (one rule per reel), **Quiet Rules**, **Silent Signals** (what calm people do differently). Series build recognition and binge-watching. | Script batches; later a `series` field |
| **A spoken signature** | End lines that become the brand's phrases, e.g. "Move in silence. Let the work speak." Use a few, rotate them, and keep them. | Engage/punch lines |
| **Words we own** | Silence, quiet, standard, signal, noise, code. Avoid hype words and "alpha" content. Calm authority is the moat. | Writing rules |

## 2. Funnel: how a viewer becomes a customer

```
Short (2/day)  ──►  channel page  ──►  silenor.co  ──►  free "Silenor Code" (email)  ──►  products
  hook + look       banner, link,        landing          30 rules PDF / wallpaper        Nudge app (waitlist)
  "silenor.co"      pinned Short,        page             pack, 5-email sequence          30-day Silence Protocol
  on the end card   playlists                                                             Focus wallpapers, Notion system
```

Facts that shape this:
- **Links in Shorts descriptions and comments are not clickable.** The clickable paths
  are the **channel header link**, the **"related video"** link on each Short (set in
  YouTube Studio), and long-form videos. So the URL has to be **seen and remembered**:
  `silenor.co` on the end card of every reel, and spoken now and then.
- Use **one memorable path per offer**, e.g. `silenor.co/code`, so the website's analytics
  show which offer pulls (UTM tags don't help when the link can't be clicked).
- **Loops matter.** An outro card costs a little loop retention; test it with A/B
  (Signature has the end card, Clean Loop doesn't) and let the numbers decide.

What to set up by hand in YouTube Studio (one time):
1. Channel header link → `silenor.co/code`, banner text "Discipline in silence".
2. Playlists per series (The Silenor Code, Quiet Rules, Silent Signals).
3. On the best Shorts, a "related video" link to a long-form video or the series playlist.

Products, cheapest to build first:
1. **The Silenor Code**: free PDF of 30 rules (made from the best scripts) for the email list.
2. **Focus wallpaper pack** (phone lock screens with one rule each), $5–9. Fits the phone/attention theme.
3. **30-day Silence Protocol**: printable or Notion tracker, $15–29.
4. **Nudge app**: waitlist on silenor.co from day one, so the list is warm at launch.

## 3. Measure what grows the channel

| Question | Where to see it |
|---|---|
| Which reels pulled views, likes, comments? | Channel page → **Channel pulse** (last 50 uploads, all time, including pre-ReelForge videos) |
| Which look works better? | Templates → **On YouTube by template** (median views, A/B wins) |
| Which topic works? | Analytics → categories |
| Which offer converts? | silenor.co analytics, per path (`/code`, `/nudge`) |

Rule of thumb: judge a template or topic on **median** views over **5+ uploads**, and on
**likes per 1,000 views** (resonance), not one viral outlier.

## 4. Build order in ReelForge

| # | Feature | Why | Status |
|---|---|---|---|
| 1 | **Starter template pack**: Silenor Signature, Quiet Night, Iron Punch, Clean Loop | A real identity look today, plus contrasts to A/B | Built |
| 2 | **Channel settings**: title from the hook, brand hashtags, description text, CTA line, how many hashtags in the title | Control over how every upload presents the brand, without editing `.env` | Built |
| 3 | **Channel pulse**: subscribers, total views, last 50 uploads ranked with likes and comments | Learn from what resonated in March; see growth | Built |
| 4 | Likes + comments stored per reel; likes per 1k views per template | Resonance, not only reach | Built |
| 5 | **Series field + numbering** ("The Silenor Code #12") in titles and on screen | Recognition and binge-watching | Built |
| 6 | **Autopilot writes to the pillars and series**, learns from the top performers in Channel pulse | Better scripts with less effort | Built |
| 7 | **Compilation builder**: stitch 10–15 approved Shorts into an 8–10 min long-form video with chapters | Clickable links, watch time, a second format from the same work | Later |
| 8 | **Library** (uploads for voices, music, sfx, backgrounds) | More sounds and looks | After HTTPS |
| 9 | **Cues** (`[[music:drop]]` markers) | Precise moments | Later |
| 10 | **silenor.co landing + email capture** | The bottom of the funnel | Separate project |
| 11 | **Weekly digest**: Sunday push with top / weakest reels, template and topic winners, best hours, queue gaps and what to do next | The weekly review done for you | Built |
| 12 | **Audience**: viewer comments sorted into questions, struggles and requests; grouped into reel ideas; autopilot writes from them | Make what viewers need, in their words | Built |

## 5. Weekly rhythm

- **Mon**: write 14 scripts (2/day) across the pillars, at least 4 in a series.
- **Daily**: review on the phone, keep A or B, approve to the next slot. Aim the two
  `PUBLISH_SLOTS` at US viewers (around 8 am and 7 pm US Eastern). Slots are in IST
  (`PUBLISH_TZ_OFFSET=+05:30`), so in winter that's `PUBLISH_SLOTS=05:30,18:30`. Adjust once
  Channel pulse shows which upload times do best.
- **Sun**: Channel pulse → note the top 3 and bottom 3; write next week's scripts in the
  style of the top 3. Check templates with 5+ uploads and retire the loser.
