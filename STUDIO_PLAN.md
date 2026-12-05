# ReelForge Studio: plan

**Goal:** control how every reel is made from the website, with no code changes:
voices, music, sound effects, caption style, pacing and effects; reusable **templates**;
**script cues** that trigger music or effects at an exact word; and **A/B versions**
of a reel to compare before publishing.

Everything runs on the VM. The PC only needs a browser.

---

## How the engine works today

One function (`render_reel` in `app/renderer.py`) does everything in a single pass,
and almost every creative choice is a constant in code:

| Stage | What it does | Hard-coded today |
|---|---|---|
| 1. Script | parse Hook / Conflict / Shift / Punch / Engage | section names |
| 2. Voice | Chatterbox TTS per section, sentence by sentence | voice file, pacing, emotion (now in `.env`) |
| 3. Timing | forced alignment: start and end time of every word | none |
| 4. Visuals | background image + zoom, dark overlay arc, vignette, captions, power words, hook word-flash, punch screen, progress bar, watermark, outro | fonts, sizes, colours, positions, overlay values, word list |
| 5. Audio mix | one music file under the voice, swell at the punch, optional hit sound | `music.mp3`, volumes, swell timing |
| 6. Export | 1080×1920 MP4 + thumbnail | none |

## The idea: a template drives every stage

A **template** is a named set of settings, edited on the website and stored in the
database. Each job records which template made it. The default template reproduces
today's look exactly, so nothing changes until you decide it should.

```jsonc
{
  "name": "Silent Authority v1",
  "voice": {
    "sample": "cilian.wav",
    "pause_sentence": 0.28,
    "pause_before": { "conflict": 0.45, "shift": 0.55, "punch": 0.70, "engage": 0.50 },
    "sections": {
      "hook":  { "exaggeration": 0.60, "cfg_weight": 0.40 },
      "punch": { "exaggeration": 0.65, "cfg_weight": 0.35 }
    }
  },
  "music": {
    "track": "frozen-pressure.mp3",
    "start_offset": 12.0,
    "volume": { "base": 0.08, "punch": 0.22, "outro": 0.10 },
    "fade_in": 1.0
  },
  "captions": {
    "font": "DejaVu Sans Bold",
    "size": { "body": 72, "hook": 96, "punch": 108 },
    "colors": { "text": "#FFFFFF", "power": "#FFE100" },
    "hook_style": "word_flash",
    "power_words": ["silence", "discipline", "focus"]
  },
  "visuals": {
    "background": { "source": "stock", "tags": ["dark", "stone"], "switch_at": "shift" },
    "overlay": { "hook": 0.62, "body": 0.52, "shift": 0.44, "punch": 0.65 },
    "zoom": "slow_push",
    "progress_bar": true,
    "watermark": "Silenor"
  },
  "outro": { "hold": 2.5 },
  "cues": {
    "love_me": [
      { "do": "music", "track": "love-me.mp3", "start_offset": 31.5, "fade_in": 0.4 },
      { "do": "duck_music", "level": 0.0 },
      { "do": "background", "image": "lone-figure.png", "transition": "flash" },
      { "do": "zoom_punch" }
    ]
  }
}
```

On the website, a template is a form with sections (Voice, Music, Captions, Visuals,
Cues). An **advanced** toggle shows the raw JSON for anything the form doesn't cover yet.
You can **duplicate** a template to try a variation.

## Script cues: control exactly where things happen

Put a marker in the script **before the word** where something should happen:

```
## Shift:
Let them talk.
[[love_me]] The quiet months are where the real work hides.
```

- The marker is removed from what the voice says and from the captions.
- After voice alignment, the engine knows the exact time of the next word
  ("The" in the example) and runs that cue's actions at that moment.
- Cues live in the template, so `[[love_me]]` can mean something different in another
  template. A few built-ins work everywhere: `[[pause 1.0]]` (an extra silence),
  `[[hit]]` (impact sound), `[[flash]]`, `[[zoom]]`, `[[music track-name]]`.

Possible actions: start, stop or switch music (from any point in the song, with a fade),
lower the music, play a sound effect, switch the background image, white flash, zoom
punch, change the caption style from that point (e.g. gold, slower), or slow-motion the
background.

> **Music rights:** a commercial song like *Love Me* triggers Content ID. Any revenue
> goes to the label, and the Short can be muted or blocked in some countries. Use tracks
> from the YouTube Audio Library or with a licence that allows Shorts. The library can
> record each track's licence so this is visible.

## Libraries: upload from the website

A new **Library** page with four shelves:

| Shelf | Upload | Extras |
|---|---|---|
| **Voices** | WAV/MP3 sample, 10–30 s of one clean speaker | trim, loudness check, **"preview"** speaks one test sentence (about 30 s on the VM), name and notes |
| **Music** | MP3/WAV | waveform with a **"start here"** marker, loudness normalised on upload, mood tags, licence field |
| **Sound effects** | short MP3/WAV | categories: hit, whoosh, riser, ambience |
| **Backgrounds** | images and short video clips | mood tags that templates pick from; preview grid |

Files are stored on the 100 GB disk (`/data/reelforge/library/…`), so they survive
rebuilds and never touch git. The two current voices and music files are imported
automatically.

## A/B versions

When queuing a script, choose **"Make 2 versions"** and pick template A and template B
(or one template plus a few changed settings).

- Both versions render, and **Review** shows them side by side (or swipe between them
  on the phone) with what differs between them listed.
- **Pick the winner** to approve it as usual; the other one is deleted.
- Every upload records its template, so **Analytics** can compare templates over many
  reels (median views, likes per view). That's the real test of what works on the channel.

YouTube doesn't offer A/B tests for Shorts, and uploading both versions would count as
duplicate content, so the choice happens in review and the analytics settle it over time.

## Faster renders with saved stages

Each stage saves its output (voice audio, word timings, background choice). A version
that only changes visuals or music **reuses the voice** and skips the slow Chatterbox
step, so the B version takes about 2 minutes instead of 10–15. The same applies to a
**"re-render"** button after tweaking a template.

Also: a **quick preview** renders 540p in about a minute, for checking captions and cues
before the full render.

## Delivery phases

Each phase ships on its own and is usable straight away.

| Phase | What you get | Size |
|---|---|---|
| **1. Templates** (done) | Template table + editor (Voice, Music, Captions, Visuals). The renderer reads the template instead of constants. Choose a template when queuing. A "Default" template that looks exactly like today. Saved stages + re-render. | Large |
| **2. Library** | Upload and preview voices, music, sound effects and backgrounds. Templates pick from the library. | Medium |
| **3. A/B** (done) | "Make 2 versions", side-by-side review, pick the winner, analytics by template. | Medium |
| **4. Cues** | `[[markers]]` in scripts, cue actions in templates, built-in cues, music from a chosen point in the song. | Medium |
| **5. Polish** | 540p quick preview, more caption styles (karaoke word highlight, boxed captions), video-clip backgrounds, transitions. | Ongoing |

Phase 1 is the foundation: once the engine reads templates, every later feature is
"add a setting and a control" instead of a code change.

## Before starting

- **Test the pacing change first** on the VM (render 2–3 reels from revival batch 01).
  The voice settings in phase 1's template editor start from whatever sounds right there.
- Decide the publishing rhythm: `PUBLISH_SLOTS=13:00,21:00` in `.env` for 2 per day.
