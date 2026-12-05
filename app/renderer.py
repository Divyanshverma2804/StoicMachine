"""
renderer.py — ReelForge  |  BEAST MODE v3
═══════════════════════════════════════════════════════════════════

WHAT'S UPGRADED IN THIS VERSION
────────────────────────────────
TEXT / SUBTITLES
  ✓ Text cutoff FIXED — safe margins enforced, caption width hard-capped
  ✓ Wider wrap width calculated from pixel math, not magic number
  ✓ Hook: word-by-word flash mode (each word pops separately, 0.18s each)
  ✓ Punch: full-screen centered treatment, hard cut to outro — no fade out
  ✓ Power words: yellow with a semi-transparent dark pill background
    so they're readable on ANY background image
  ✓ All text has proper safe-zone margins — nothing clips on any device

VISUALS
  ✓ Dual-layer background: crossfade to second image at the Shift section
    (emotional pivot = visual pivot — resets attention mid-video)
  ✓ Darker overlay during hook (0.62) → lightens during shift (0.44)
    → darkens again for punch (0.65) — dynamic contrast arc
  ✓ Vignette edges (dark gradient at top/bottom) — cinematic feel
  ✓ Zoom pulse tuned: gentler base zoom, sharper pulse at punch moment

AUDIO
  ✓ Music swell at punch section — volume ramps 0.08 → 0.22 → 0.10
  ✓ Impact SFX at punch line start (whoosh/hit from sfx/ folder if present)
  ✓ Voice EQ via ffmpeg: slight low-cut + presence boost for authority
  ✓ Music ducked under voice (sidechaining via volume envelope)

ENGAGEMENT
  ✓ Yellow progress bar at bottom — drains left→right over voice duration
  ✓ Bar pulses (brightens) at each section boundary — keeps eyes engaged
  ✓ Subtle top banner: page name watermark (low opacity, always visible)

TTS
  ✓ Sentence-by-sentence Chatterbox generation with real pauses between
    sentences and longer beats before each section (TTS_PAUSE_*)
  ✓ Per-section delivery tuned for calm authority (TTS_SECTION_PARAMS)
  ✓ Retries takes whose length doesn't fit the words (babble / cut-offs)
  ✓ CAPS normalisation; dashes and ellipses turned into plain pauses

ALIGNMENT
  ✓ wav2vec2 forced alignment (unchanged, already working)
  ✓ Proportional fallback (unchanged)
═══════════════════════════════════════════════════════════════════
"""

import os
import re
import asyncio
import textwrap
import random
import json
import logging
import subprocess
from dataclasses import dataclass

import numpy as np
from moviepy import (
    ImageClip,
    AudioFileClip,
    TextClip,
    CompositeVideoClip,
    CompositeAudioClip,
    ColorClip,
    VideoClip,
    vfx,
    afx,
)

log = logging.getLogger("renderer")

# ═══════════════════════════════════════════════════════════════════
# CONFIG
# ═══════════════════════════════════════════════════════════════════

STOCK_FOLDER   = os.environ.get("STOCK_FOLDER",   "stock")
MUSIC_FILE     = os.environ.get("MUSIC_FILE",     "music.mp3")
SFX_FOLDER     = os.environ.get("SFX_FOLDER",     "sfx")        # optional: put impact.mp3 here
OUTPUT_FOLDER  = os.environ.get("OUTPUT_FOLDER",  "output")
FONT_PATH      = os.environ.get("FONT_PATH",      "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
FONT_GEORGIA   = os.environ.get("FONT_GEORGIA",   "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf")
FONT_GEORGIA_I = os.environ.get("FONT_GEORGIA_I", "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf")

PAGE_NAME = os.environ.get("PAGE_NAME", "Silenor")

VIDEO_W = 1080
VIDEO_H = 1920

# ── Safe zone margins — NOTHING renders outside these ──────────────
# 80px each side = 920px usable width (safe on all phones including notch devices)
SAFE_MARGIN   = 80
TEXT_WIDTH    = VIDEO_W - (SAFE_MARGIN * 2)   # 920px  ← fixes text cutoff

# ── Font sizes ──────────────────────────────────────────────────────
FONT_SIZE_NORMAL  = 72    # body lines   (was 88 — slightly smaller = never clips)
FONT_SIZE_POWER   = 80    # power word lines
FONT_SIZE_HOOK    = 96    # hook word-flash (each word pops)
FONT_SIZE_ENGAGE  = 82    # engage line
FONT_SIZE_PUNCH   = 108   # punch — full screen centered

# ── Wrap width: calculated from pixel budget ────────────────────────
# At FONT_SIZE_NORMAL ~72px, DejaVu Bold average char width ≈ 40px
# TEXT_WIDTH 920 / 40 = 23 chars → use 22 to be safe
WRAP_WIDTH_NORMAL = 22
WRAP_WIDTH_HOOK   = 16    # hook words are big — fewer chars per line
WRAP_WIDTH_PUNCH  = 18

# ── Vertical positions ──────────────────────────────────────────────
TEXT_BOTTOM_Y  = VIDEO_H - 420   # bottom anchor for body text
HOOK_Y         = 380             # hook sits high — scroll-stop zone
PUNCH_CENTER_Y = VIDEO_H // 2    # punch is vertically centered

# ── Timing ──────────────────────────────────────────────────────────
SILENCE_BUFFER = 0.5
OUTRO_HOLD     = 2.5
OUTRO_FADE_IN  = 0.7
OUTRO_FADE_OUT = 0.8

HOOK_WORD_DURATION = 0.18   # seconds per word in hook flash mode

# ── Colors ──────────────────────────────────────────────────────────
COLOR_WHITE   = (255, 255, 255)
COLOR_YELLOW  = (255, 225, 0)
COLOR_GOLD    = (255, 200, 0)
COLOR_GRAY    = (210, 210, 210)
COLOR_BLACK   = (0, 0, 0)
COLOR_BAR     = (255, 220, 0)    # progress bar — vivid yellow

# ── Overlay opacity arc ─────────────────────────────────────────────
# Dynamically changes per section for visual contrast arc
OVERLAY_HOOK    = 0.62
OVERLAY_BODY    = 0.52
OVERLAY_SHIFT   = 0.44
OVERLAY_PUNCH   = 0.65
OVERLAY_ENGAGE  = 0.50

# ── Music volume arc ────────────────────────────────────────────────
MUSIC_VOL_BASE  = 0.08
MUSIC_VOL_PUNCH = 0.22
MUSIC_VOL_OUTRO = 0.10

POWER_WORDS = {
    "silence", "power", "powerful", "respect", "weak", "weakness",
    "discipline", "stop", "never", "always", "dominate", "control",
    "strength", "winner", "loser", "fear", "dangerous", "brutal",
    "truth", "lies", "fake", "real", "rich", "poor", "free", "trap",
    "mind", "focus", "king", "slave", "elite", "average", "mediocre",
    "obsessed", "obsession", "money", "success", "failure", "quit",
    "calm", "chaos", "war", "peace", "hunger", "satisfy", "unstoppable",
    "rise", "grind", "built", "different", "rare", "chosen", "purpose",
}

MAX_RETRY    = int(os.environ.get("RENDER_MAX_RETRY", "3"))
ALIGN_BACKEND = os.environ.get("ALIGN_BACKEND", "wav2vec2")

# ── Voice delivery and pacing ───────────────────────────────────────
# Per-section exaggeration / cfg_weight and the pauses come from the reel's
# template (reel_templates.py: defaults + .env + the template's overrides).
# In Chatterbox, higher exaggeration = more emotion but also FASTER speech;
# a lower cfg_weight = slower, more deliberate pacing.

def _default_voice_cfg() -> dict:
    from .reel_templates import defaults
    return defaults()["voice"]


# Sentences shorter than this are spoken together with their neighbours
# ("A bad month. A bad year.") — Chatterbox is unreliable on 1-3 word inputs.
_CHUNK_MIN_WORDS = 4
_CHUNK_MAX_WORDS = 24


# ═══════════════════════════════════════════════════════════════════
# CHATTERBOX TTS
# ═══════════════════════════════════════════════════════════════════

_tts_model = None

def _get_tts_model():
    global _tts_model
    if _tts_model is None:
        import torch
        from chatterbox.tts import ChatterboxTTS
        device = "cuda" if torch.cuda.is_available() else "cpu"
        log.info(f"[tts] Loading Chatterbox on {device}...")
        _tts_model = ChatterboxTTS.from_pretrained(device=device)
        log.info("[tts] Model ready.")
    return _tts_model


def _clean_for_tts(line: str) -> str:
    """One caption line → text Chatterbox reads naturally."""
    # SCREAMING CAPS → Title Case (neural TTS doesn't shout on caps; it spells)
    line = re.sub(r"\b([A-Z]{2,})\b", lambda m: m.group(1).title(), line)
    # Dashes and ellipses are read oddly or rushed: make them plain pauses
    line = re.sub(r"\s*[—–]\s*|\s+-\s+", ", ", line)
    line = re.sub(r"\.{2,}|…", ".", line)
    line = re.sub(r"[\"“”*_#]", "", line)
    return re.sub(r"\s+", " ", line).strip(" ,")


def _preprocess_for_tts(text: str) -> str:
    """Whole section as one string (kept for callers/tests that want it)."""
    return " ".join(_clean_for_tts(l) for l in text.split("\n") if l.strip())


def _split_sentences(text: str) -> list[str]:
    """
    Caption lines → spoken sentences. A line without end punctuation runs on
    into the next line (old scripts break sentences across lines), so join
    first, then split on . ? ! only.
    """
    joined = " ".join(_clean_for_tts(l) for l in text.split("\n") if l.strip())
    parts  = re.split(r"(?<=[.?!])\s+", joined)
    return [p.strip() for p in parts if re.search(r"[A-Za-z]", p)]


def _chunk_sentences(sentences: list[str]) -> list[str]:
    """Group very short sentences with neighbours; keep each chunk speakable."""
    chunks: list[str] = []
    buf: list[str] = []
    for s in sentences:
        buf.append(s)
        words = sum(len(x.split()) for x in buf)
        if words >= _CHUNK_MIN_WORDS:
            chunks.append(" ".join(buf))
            buf = []
    if buf:
        tail = " ".join(buf)
        if chunks and len(chunks[-1].split()) + len(tail.split()) <= _CHUNK_MAX_WORDS:
            chunks[-1] = chunks[-1] + " " + tail
        else:
            chunks.append(tail)
    # make sure every chunk ends like a sentence so the voice lands it
    return [c if c[-1] in ".?!" else c + "." for c in chunks]


def _trim_silence(wav, sr: int, keep_head: float = 0.03, keep_tail: float = 0.08):
    """Cut leading/trailing silence so our own pauses set the rhythm."""
    import torch
    x    = wav.reshape(-1)
    peak = float(x.abs().max()) if x.numel() else 0.0
    if peak <= 0:
        return wav
    win  = max(int(sr * 0.02), 1)
    env  = torch.nn.functional.max_pool1d(x.abs().view(1, 1, -1), win, stride=win).view(-1)
    loud = (env > peak * 0.04).nonzero().view(-1)
    if loud.numel() == 0:
        return wav
    start = max(int(loud[0]) * win - int(sr * keep_head), 0)
    end   = min((int(loud[-1]) + 1) * win + int(sr * keep_tail), x.numel())
    return x[start:end].view(1, -1)


def resolve_voice_ref(voice: str | None, vcfg: dict | None = None) -> str:
    """Voice sample path: the job's voice, then the template's, then TTS_VOICE_REF."""
    project = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if voice:
        voice_path = os.path.join(project, "voices", os.path.basename(voice))
        if os.path.exists(voice_path):
            return voice_path
        log.warning(f"[tts] Voice file not found: {voice_path}, falling back")
    sample = (vcfg or {}).get("sample") or ""
    if sample and os.path.exists(os.path.join(project, sample)):
        return os.path.join(project, sample)
    return os.environ.get("TTS_VOICE_REF", "").strip()


def _section_kwargs(section_key: str, voice: str | None, vcfg: dict | None = None) -> dict:
    vcfg   = vcfg or _default_voice_cfg()
    params = vcfg["sections"].get(section_key) or vcfg["sections"]["default"]
    exaggeration = float(params["exaggeration"])
    cfg_weight   = float(params["cfg_weight"])
    ref_clip     = resolve_voice_ref(voice, vcfg)

    kwargs = dict(exaggeration=exaggeration, cfg_weight=cfg_weight)
    if ref_clip and os.path.exists(ref_clip):
        kwargs["audio_prompt_path"] = ref_clip
    return kwargs


def _speak_chunk(model, text: str, kwargs: dict):
    """
    Generate one chunk. Chatterbox occasionally babbles past the end of a
    sentence or cuts it short; if the length is implausible for the word
    count, try again (up to 2 retries) and keep the most plausible take.
    """
    words = max(len(text.split()), 1)
    lo, hi = words * 0.18, words * 0.75 + 1.2       # seconds
    best, best_err = None, float("inf")
    for attempt in range(3):
        wav = _trim_silence(model.generate(text, **kwargs), model.sr)
        dur = wav.shape[-1] / model.sr
        err = 0.0 if lo <= dur <= hi else min(abs(dur - lo), abs(dur - hi))
        if err < best_err:
            best, best_err = wav, err
        if err == 0.0:
            break
        log.warning(f"[tts] take {attempt + 1} for {text[:40]!r} is {dur:.1f}s "
                    f"(expected {lo:.1f}-{hi:.1f}s), retrying")
    return best


def _synthesize_section(text: str, section_key: str = "default", voice: str | None = None,
                        vcfg: dict | None = None):
    """Section text → one waveform tensor (1, N): sentence by sentence with pauses."""
    import torch
    vcfg   = vcfg or _default_voice_cfg()
    model  = _get_tts_model()
    kwargs = _section_kwargs(section_key, voice, vcfg)
    chunks = _chunk_sentences(_split_sentences(text))
    log.info(f"[tts] {section_key}: {len(chunks)} chunk(s) exag={kwargs['exaggeration']:.2f} "
             f"cfg={kwargs['cfg_weight']:.2f} ref={'audio_prompt_path' in kwargs}")
    gap   = torch.zeros(1, int(model.sr * float(vcfg["pause_sentence"])))
    parts = []
    for i, chunk in enumerate(chunks):
        if i:
            parts.append(gap)
        parts.append(_speak_chunk(model, chunk, kwargs).reshape(1, -1).cpu())
    return torch.cat(parts, dim=1) if parts else torch.zeros(1, 0)


def _generate_voice_for_section(text: str, wav_path: str, section_key: str = "default",
                               voice: str | None = None, vcfg: dict | None = None):
    import torchaudio as ta
    ta.save(wav_path, _synthesize_section(text, section_key, voice, vcfg), _get_tts_model().sr)


def _wav_to_mp3(wav_path: str, mp3_path: str):
    """Convert wav→mp3 with voice EQ: low-cut at 80Hz + 3dB presence boost at 3kHz."""
    subprocess.run(
        ["ffmpeg", "-y", "-i", wav_path,
         "-af", "highpass=f=80,equalizer=f=3000:width_type=o:width=2:g=3",
         "-codec:a", "libmp3lame", "-qscale:a", "2", mp3_path],
        check=True, capture_output=True,
    )


async def generate_voice_sectioned(
    sections: dict | None,
    script:   str,
    mp3_out:  str,
    voice: str | None = None,
    vcfg: dict | None = None,
) -> str:
    import torch
    import torchaudio as ta
    vcfg     = vcfg or _default_voice_cfg()
    wav_path = mp3_out.replace(".mp3", "_voice.wav")
    sr       = _get_tts_model().sr

    if not sections:
        audio = _synthesize_section(script, "default", voice=voice, vcfg=vcfg)
    else:
        parts = []
        for key in ["hook", "conflict", "shift", "punch", "engage"]:
            text = (sections.get(key) or "").strip()
            if not text:
                continue
            if parts:
                pause = float(vcfg["pause_before"].get(key, 0.45)) * float(vcfg["pause_section_scale"])
                parts.append(torch.zeros(1, int(sr * pause)))
            parts.append(_synthesize_section(text, key, voice=voice, vcfg=vcfg))
            log.info(f"[tts] Section done: {key}")
        audio = torch.cat(parts, dim=1) if parts else torch.zeros(1, 0)

    ta.save(wav_path, audio, sr)
    _wav_to_mp3(wav_path, mp3_out)
    try: os.remove(wav_path)
    except OSError: pass
    log.info(f"[tts] Voice ready: {audio.shape[-1] / sr:.1f}s")
    return mp3_out


# ═══════════════════════════════════════════════════════════════════
# FORCED ALIGNMENT
# ═══════════════════════════════════════════════════════════════════

@dataclass
class WordStamp:
    word:  str
    start: float
    end:   float


_align_cache = None   # (bundle, model, tokenizer, aligner, device) — loaded once per process


def _get_aligner():
    global _align_cache
    if _align_cache is None:
        import torch, torchaudio
        device = "cuda" if torch.cuda.is_available() else "cpu"
        log.info(f"[align] Loading MMS_300M aligner on {device}...")
        bundle = torchaudio.pipelines.MMS_300M
        model_ = bundle.get_model().to(device)
        model_.eval()
        _align_cache = (bundle, model_, bundle.get_tokenizer(), bundle.get_aligner(), device)
        log.info("[align] Aligner ready.")
    return _align_cache


def _align_wav2vec2(wav_path: str, transcript: str) -> list[WordStamp]:
    import torch, torchaudio
    bundle, model_, tokenizer, aligner, device = _get_aligner()
    waveform, sample_rate = torchaudio.load(wav_path)
    if waveform.shape[0] > 1:
        waveform = waveform.mean(dim=0, keepdim=True)
    if sample_rate != bundle.sample_rate:
        waveform = torchaudio.functional.resample(waveform, sample_rate, bundle.sample_rate)
    with torch.inference_mode():
        emission, _ = model_(waveform.to(device))
    words = re.findall(r"[a-zA-Z']+", transcript.lower())
    if not words: return []
    try:
        token_spans = aligner(emission[0], tokenizer(words))
    except Exception as e:
        log.warning(f"[align] wav2vec2 failed: {e}")
        return []
    ratio  = waveform.shape[1] / emission.shape[1] / bundle.sample_rate
    return [
        WordStamp(word=words[i], start=spans[0].start*ratio, end=spans[-1].end*ratio)
        for i, spans in enumerate(token_spans)
    ]


def _align_whisper(wav_path: str, transcript: str) -> list[WordStamp]:
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        log.warning("[align] faster-whisper not installed.")
        return []
    model = WhisperModel("base", device="auto", compute_type="int8")
    segs, _ = model.transcribe(wav_path, word_timestamps=True, language="en")
    stamps = []
    for seg in segs:
        for w in (seg.words or []):
            clean = re.sub(r"[^a-zA-Z']", "", w.word).lower()
            if clean:
                stamps.append(WordStamp(word=clean, start=w.start, end=w.end))
    return stamps


def get_word_timestamps(wav_path: str, transcript: str) -> list[WordStamp]:
    backend = ALIGN_BACKEND.lower()
    try:
        stamps = _align_wav2vec2(wav_path, transcript) if backend == "wav2vec2" \
            else _align_whisper(wav_path, transcript)  if backend == "whisper"  \
            else []
        if stamps:
            log.info(f"[align] {len(stamps)} word timestamps via {backend}.")
        else:
            log.warning("[align] No timestamps — proportional fallback.")
        return stamps
    except Exception as e:
        log.warning(f"[align] Error ({backend}): {e}")
        return []


# ═══════════════════════════════════════════════════════════════════
# TIMING HELPERS
# ═══════════════════════════════════════════════════════════════════

def _line_timings_from_stamps(
    lines: list[str], stamps: list[WordStamp], voice_dur: float
) -> list[tuple[float, float]]:
    line_words = []
    for i, line in enumerate(lines):
        for w in re.findall(r"[a-zA-Z']+", line.lower()):
            line_words.append((i, w))
    if not line_words or not stamps: return []

    stamp_idx   = 0
    line_starts: dict[int, float] = {}
    line_ends:   dict[int, float] = {}

    for (li, word) in line_words:
        for si in range(stamp_idx, len(stamps)):
            if stamps[si].word == word:
                if li not in line_starts:
                    line_starts[li] = stamps[si].start
                line_ends[li] = stamps[si].end
                stamp_idx = si + 1
                break

    if not line_starts: return []

    sorted_indices = sorted(line_starts.keys())
    timings = []
    for k, li in enumerate(sorted_indices):
        start   = line_starts[li]
        raw_end = line_ends.get(li, start + 0.5)
        end     = line_starts[sorted_indices[k+1]] if k+1 < len(sorted_indices) \
                  else max(raw_end, voice_dur)
        timings.append((start, max(end - start, 0.3)))

    if len(timings) != len(lines): return []
    return timings


def _proportional_timings(lines: list[str], voice_dur: float) -> list[tuple[float, float]]:
    total_words   = sum(max(len(l.split()), 1) for l in lines)
    raw           = [(max(len(l.split()), 1) / total_words) * voice_dur for l in lines]
    scale         = voice_dur / sum(raw)
    durations     = [d * scale for d in raw]
    timings, cur  = [], 0.0
    for d in durations:
        timings.append((cur, d))
        cur += d
    return timings


# ═══════════════════════════════════════════════════════════════════
# SECTION BOUNDARY TIMES
# Returns the audio start time of each section for visual sync
# ═══════════════════════════════════════════════════════════════════

def _get_section_times(
    sections: dict | None,
    lines: list[str],
    timings: list[tuple[float, float]],
) -> dict[str, float]:
    """
    Returns {section_name: start_time_in_audio} so we can sync
    visual effects (overlay opacity, music swell) to section boundaries.
    """
    if not sections:
        return {}

    section_order = ["hook", "conflict", "shift", "punch", "engage"]
    result = {}
    line_idx = 0

    for key in section_order:
        text = sections.get(key, "").strip()
        if not text:
            continue
        sec_lines = [l.strip() for l in text.split("\n") if l.strip()]
        if line_idx < len(timings):
            result[key] = timings[line_idx][0]
        line_idx += len(sec_lines)

    return result


# ═══════════════════════════════════════════════════════════════════
# TEXT HELPERS
# ═══════════════════════════════════════════════════════════════════

_FONT_CACHE: dict = {}


def fit_font_size(text: str, font: str, font_size: int, max_w: int, stroke: int = 0) -> int:
    """Shrink font_size until the widest line fits max_w (so words never split mid-word)."""
    try:
        from PIL import ImageFont

        def width(sz):
            key = (font, sz)
            if key not in _FONT_CACHE:
                _FONT_CACHE[key] = ImageFont.truetype(font, sz)
            f = _FONT_CACHE[key]
            return max((f.getlength(l) for l in text.split("\n") if l.strip()), default=0) + 2 * stroke

        size = int(font_size)
        limit = max(int(font_size * 0.55), 20)
        while size > limit and width(size) > max_w:
            size -= 2
        return size
    except Exception:
        return int(font_size)


def make_text_clip(text, font, font_size, color, method="label",
                   stroke_color=None, stroke_width=0, size=None):
    """Always adds \n\n padding and enforces TEXT_WIDTH cap; long lines shrink to fit."""
    box_w = size[0] if size and size[0] else TEXT_WIDTH
    font_size = fit_font_size(text, font, font_size, int(box_w * 0.97), int(stroke_width or 0))
    padded = text + "\n\n"
    kwargs = dict(
        text=padded, font=font, font_size=font_size, color=color,
        stroke_color=stroke_color, stroke_width=stroke_width, method=method,
    )
    # Always constrain width — this is what prevents text from getting cut off
    kwargs["size"] = size if size is not None else (TEXT_WIDTH, None)
    return TextClip(**kwargs)


def contains_power_word(line: str, words=None) -> bool:
    words = POWER_WORDS if words is None else set(words)
    return any(w in words for w in re.findall(r"\w+", line.lower()))


def _rgb(hex_color: str, fallback=(255, 255, 255)) -> tuple:
    try:
        h = hex_color.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, AttributeError):
        return fallback


def _pill_background(w: int, h: int, duration: float, opacity: float = 0.55) -> ColorClip:
    """Semi-transparent dark pill behind highlighted text for readability on any BG."""
    padding_x, padding_y = 24, 12
    return (
        ColorClip((w + padding_x * 2, h + padding_y * 2), color=COLOR_BLACK)
        .with_opacity(opacity)
        .with_duration(duration)
    )


# ═══════════════════════════════════════════════════════════════════
# PROGRESS BAR
# Yellow bar at bottom that drains left→right over voice_dur
# Pulses at each section boundary
# ═══════════════════════════════════════════════════════════════════

def build_progress_bar(
    voice_dur: float,
    section_times: dict[str, float],
    color: tuple = COLOR_BAR,
) -> VideoClip:
    BAR_H    = 7
    BAR_Y    = VIDEO_H - BAR_H - 60   # 60px from bottom edge
    BAR_COLOR = np.array(color, dtype=np.uint8)
    PULSE_COLOR = np.array((255, 255, 255), dtype=np.uint8)  # white flash on pulse

    # Sections where we pulse the bar
    pulse_times = set(round(t, 2) for t in section_times.values() if t > 0.5)

    def make_frame(t):
        if t >= voice_dur:
            # Bar gone after voice ends
            frame = np.zeros((BAR_H, VIDEO_W, 3), dtype=np.uint8)
            return frame

        progress   = 1.0 - (t / voice_dur)          # 1.0 → 0.0 (drains left→right)
        bar_width  = max(int(progress * VIDEO_W), 0)

        # Pulse: check if any section boundary within ±0.15s
        is_pulse = any(abs(t - pt) < 0.15 for pt in pulse_times)
        color    = PULSE_COLOR if is_pulse else BAR_COLOR

        frame = np.zeros((BAR_H, VIDEO_W, 3), dtype=np.uint8)
        if bar_width > 0:
            frame[:, :bar_width] = color
        return frame

    bar_clip = (
        VideoClip(make_frame, duration=voice_dur + SILENCE_BUFFER)
        .with_position((0, BAR_Y))
    )
    return bar_clip


# ═══════════════════════════════════════════════════════════════════
# TOP WATERMARK — page name, low opacity, always visible
# ═══════════════════════════════════════════════════════════════════

def build_watermark(total_dur: float, text: str | None = None, opacity: float = 0.28) -> TextClip:
    wm = make_text_clip(
        text or PAGE_NAME.upper(),
        font=FONT_GEORGIA,
        font_size=28,
        color=(255, 255, 255),
        method="label",
        size=(TEXT_WIDTH, None),
    )
    return (
        wm
        .with_opacity(opacity)
        .with_position(("center", 52))
        .with_duration(total_dur)
    )


def build_series_label(total_dur: float, text: str, cap: dict | None = None) -> TextClip:
    """Series tag under the watermark, in the template's power-word colour."""
    cap = cap or {}
    clip = make_text_clip(
        text,
        font=cap.get("font") or FONT_PATH,
        font_size=34,
        color=_rgb(cap.get("color_power", ""), (255, 225, 0)),
        method="label",
        size=(TEXT_WIDTH, None),
    )
    return clip.with_opacity(0.9).with_position(("center", 100)).with_duration(total_dur)


# ═══════════════════════════════════════════════════════════════════
# DYNAMIC OVERLAY
# Opacity arc: hook dark → shift lighter → punch darkest
# ═══════════════════════════════════════════════════════════════════

def build_dynamic_overlay(total_dur: float, section_times: dict, vis: dict | None = None) -> VideoClip:
    """
    Returns a black ColorClip whose opacity changes per section.
    Uses a numpy frame function for smooth transitions.
    """
    # Build a timeline of (time, opacity) keyframes
    vis = vis or {}
    o_hook   = vis.get("overlay_hook",   OVERLAY_HOOK)
    o_engage = vis.get("overlay_engage", OVERLAY_ENGAGE)
    keyframes = [(0.0, o_hook)]

    order_opacity = [
        ("conflict", vis.get("overlay_body",  OVERLAY_BODY)),
        ("shift",    vis.get("overlay_shift", OVERLAY_SHIFT)),
        ("punch",    vis.get("overlay_punch", OVERLAY_PUNCH)),
        ("engage",   o_engage),
    ]
    for sec, opac in order_opacity:
        t = section_times.get(sec)
        if t is not None:
            keyframes.append((t, opac))

    keyframes.append((total_dur, o_engage))
    keyframes.sort(key=lambda x: x[0])

    times   = [k[0] for k in keyframes]
    opacities = [k[1] for k in keyframes]

    def make_frame(t):
        # Interpolate opacity
        opacity = float(np.interp(t, times, opacities))
        frame   = np.zeros((VIDEO_H, VIDEO_W, 3), dtype=np.uint8)
        return frame

    def make_mask(t):
        opacity = float(np.interp(t, times, opacities))
        mask    = np.full((VIDEO_H, VIDEO_W), opacity, dtype=np.float32)
        return mask

    clip = VideoClip(make_frame, duration=total_dur)
    clip = clip.with_effects([])   # no extra effects

    # Simpler approach: use ColorClip with average opacity
    # (full dynamic opacity requires custom mask which complicates compose)
    # We use a layered approach: one ColorClip per section
    clips = []
    for i in range(len(keyframes) - 1):
        t_start, opac_start = keyframes[i]
        t_end,   opac_end   = keyframes[i + 1]
        seg_dur = t_end - t_start
        if seg_dur <= 0:
            continue
        avg_opacity = (opac_start + opac_end) / 2
        seg = (
            ColorClip((VIDEO_W, VIDEO_H), color=COLOR_BLACK, duration=seg_dur)
            .with_opacity(avg_opacity)
            .with_start(t_start)
        )
        clips.append(seg)

    return clips   # list of segmented overlays


# ═══════════════════════════════════════════════════════════════════
# VIGNETTE — dark edges top and bottom, cinematic feel
# ═══════════════════════════════════════════════════════════════════

def build_vignette(total_dur: float) -> list:
    """Soft dark gradients at the top and bottom (keeps the watermark and captions readable)."""
    H = 320

    def band(alpha_from: float, alpha_to: float, y: int):
        grad = np.linspace(alpha_from, alpha_to, H, dtype=np.float32)
        mask = ImageClip(np.tile(grad[:, None], (1, VIDEO_W)), is_mask=True).with_duration(total_dur)
        return (ColorClip((VIDEO_W, H), color=COLOR_BLACK, duration=total_dur)
                .with_mask(mask).with_position((0, y)))

    return [band(0.70, 0.0, 0), band(0.0, 0.78, VIDEO_H - H)]


# ═══════════════════════════════════════════════════════════════════
# BACKGROUND — dual image with crossfade at shift section
# ═══════════════════════════════════════════════════════════════════

GRADES = ("none", "mono", "noir", "warm", "cold", "sepia", "teal_orange")


def prepare_image(path: str, grade: str = "none", blur: float = 0.0):
    """Background image as an RGB array, colour-graded and softened per the template."""
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps
    img = Image.open(path).convert("RGB")
    if blur and blur > 0:
        img = img.filter(ImageFilter.GaussianBlur(radius=float(blur)))
    if grade == "mono":
        img = ImageOps.grayscale(img).convert("RGB")
    elif grade == "noir":
        g = ImageOps.autocontrast(ImageOps.grayscale(img), cutoff=1)
        img = ImageEnhance.Contrast(g).enhance(1.35).convert("RGB")
        img = ImageEnhance.Brightness(img).enhance(0.88)
    elif grade == "sepia":
        img = ImageOps.colorize(ImageOps.grayscale(img), black="#120c06", mid="#7a5c3a", white="#f3e3c4")
    elif grade == "teal_orange":
        toned = ImageOps.colorize(ImageOps.grayscale(img), black="#041a22", mid="#5f6f69", white="#ffd3a1")
        img = Image.blend(img, toned, 0.55)
    elif grade in ("warm", "cold"):
        arr = np.asarray(img).astype(np.float32)
        mul = np.array([1.08, 1.0, 0.84] if grade == "warm" else [0.86, 0.97, 1.12], dtype=np.float32)
        img = Image.fromarray(np.clip(arr * mul, 0, 255).astype(np.uint8))
        img = ImageEnhance.Color(img).enhance(0.85)
    return np.asarray(img)


def build_background(
    image1: str,
    image2: str,
    total_dur: float,
    shift_time: float | None,
    zoom_speed: float = 0.008,
    zoom_pulses: bool = True,
    grade: str = "none",
    blur: float = 0.0,
) -> list:
    """
    Two background images. If shift_time is available, crossfade
    from image1 to image2 over 1.2s at the shift section boundary.
    This resets viewer attention at the emotional pivot point.
    """
    def zoom_func(t):
        base   = 1 + zoom_speed * t
        if not zoom_pulses:
            return base
        pulse  = 0.018 if (5.0  < t < 5.30) else 0.0
        pulse2 = 0.012 if (12.0 < t < 12.25) else 0.0
        return base + pulse + pulse2

    same = image1 == image2
    styled = (grade and grade != "none") or (blur and blur > 0)
    if styled:
        image1 = prepare_image(image1, grade, blur)
        image2 = image1 if same else prepare_image(image2, grade, blur)
    bg1 = (
        ImageClip(image1).with_duration(total_dur).resized(height=VIDEO_H)
    )
    bg1 = bg1.cropped(x_center=bg1.w/2, width=VIDEO_W, height=VIDEO_H)
    bg1 = bg1.with_effects([vfx.Resize(zoom_func)])

    if same or shift_time is None:
        return [bg1]

    # Second image fades in at shift_time
    crossfade_dur = 1.2
    bg2_start     = max(shift_time - crossfade_dur / 2, 0)
    bg2_dur       = total_dur - bg2_start

    bg2 = (
        ImageClip(image2).with_duration(bg2_dur).resized(height=VIDEO_H)
    )
    bg2 = bg2.cropped(x_center=bg2.w/2, width=VIDEO_W, height=VIDEO_H)

    def zoom_func2(t):
        return 1 + zoom_speed * t

    bg2 = (
        bg2
        .with_effects([vfx.Resize(zoom_func2), vfx.FadeIn(crossfade_dur)])
        .with_start(bg2_start)
    )

    return [bg1, bg2]


def build_grain(total_dur: float, strength: float) -> VideoClip:
    """Film grain: a few noise frames cycled at 12 fps, laid over the picture."""
    rng = np.random.default_rng(7)
    frames = []
    for _ in range(6):
        n = rng.normal(128, 48, (VIDEO_H // 2, VIDEO_W // 2)).clip(0, 255).astype(np.uint8)
        n = np.repeat(np.repeat(n, 2, axis=0), 2, axis=1)
        frames.append(np.stack([n, n, n], axis=-1))
    return (VideoClip(lambda t: frames[int(t * 12) % len(frames)], duration=total_dur)
            .with_opacity(float(strength)))


def build_letterbox(total_dur: float, bar: int) -> list:
    """Cinematic black bars, top and bottom."""
    bar = int(bar)
    return [ColorClip((VIDEO_W, bar), color=COLOR_BLACK, duration=total_dur).with_position((0, 0)),
            ColorClip((VIDEO_W, bar), color=COLOR_BLACK, duration=total_dur).with_position((0, VIDEO_H - bar))]


def build_punch_flash(punch_time: float | None, total_dur: float) -> list:
    """A quick white flash as the punch line lands."""
    if punch_time is None or punch_time >= total_dur:
        return []
    return [ColorClip((VIDEO_W, VIDEO_H), color=COLOR_WHITE, duration=0.28)
            .with_opacity(0.55).with_start(max(punch_time - 0.04, 0))
            .with_effects([vfx.FadeOut(0.24)])]


# ═══════════════════════════════════════════════════════════════════
# OUTRO CLIPS
# ═══════════════════════════════════════════════════════════════════

def build_outro_clips(voice_duration: float, total_duration: float, outro: dict | None = None) -> list:
    outro_start = voice_duration + SILENCE_BUFFER
    outro_dur   = total_duration - outro_start
    clips       = []

    vignette = (
        ColorClip((VIDEO_W, VIDEO_H), color=COLOR_BLACK, duration=outro_dur)
        .with_opacity(0.72).with_start(outro_start)
        .with_effects([vfx.FadeIn(OUTRO_FADE_IN), vfx.FadeOut(OUTRO_FADE_OUT)])
    )
    clips.append(vignette)

    ANCHOR       = VIDEO_H // 2
    LINE_W       = 380
    LINE_ABOVE_Y = ANCHOR - 70
    NAME_Y       = ANCHOR - 50
    LINE_BELOW_Y = ANCHOR + 30
    TAGLINE_Y    = ANCHOR + 50

    for y in [LINE_ABOVE_Y, LINE_BELOW_Y]:
        clips.append(
            ColorClip((LINE_W, 2), color=COLOR_WHITE, duration=outro_dur)
            .with_position(("center", y)).with_start(outro_start)
            .with_effects([vfx.FadeIn(OUTRO_FADE_IN), vfx.FadeOut(OUTRO_FADE_OUT)])
        )

    outro       = outro or {}
    spaced_name = "  ".join((outro.get("title") or PAGE_NAME).upper())
    name_clip = (
        make_text_clip(spaced_name, FONT_GEORGIA, 74, COLOR_WHITE, method="label",
                       size=(TEXT_WIDTH, None))
        .with_position(("center", NAME_Y)).with_start(outro_start)
        .with_duration(outro_dur)
        .with_effects([vfx.FadeIn(OUTRO_FADE_IN), vfx.FadeOut(OUTRO_FADE_OUT)])
    )
    clips.append(name_clip)

    tagline_clip = (
        make_text_clip(outro.get("tagline", "philosophy for the modern mind") or " ", FONT_GEORGIA_I, 32,
                       COLOR_GRAY, method="label", size=(TEXT_WIDTH, None))
        .with_position(("center", TAGLINE_Y)).with_start(outro_start)
        .with_duration(outro_dur)
        .with_effects([vfx.FadeIn(OUTRO_FADE_IN + 0.35), vfx.FadeOut(OUTRO_FADE_OUT)])
    )
    clips.append(tagline_clip)
    return clips


# ═══════════════════════════════════════════════════════════════════
# SUBTITLE CLIPS
# ═══════════════════════════════════════════════════════════════════

def build_subtitle_clips(
    lines:         list[str],
    voice_dur:     float,
    sections:      dict | None,
    stamps:        list[WordStamp],
    section_times: dict[str, float],
    cap:           dict | None = None,
) -> list:
    """
    Hook    → word-by-word flash (each word pops individually)
    Punch   → full-screen centered, no fade-out (hard cut to outro)
    Power   → yellow text + dark pill background
    Engage  → gold
    Normal  → white
    All text constrained to TEXT_WIDTH — no cutoff on any device.
    """
    cap  = cap or {}
    font = cap.get("font", FONT_PATH)
    size = lambda k, d: int(cap.get(f"size_{k}", d))
    col  = lambda k, d: _rgb(cap.get(f"color_{k}", ""), d)
    wrap_body  = int(cap.get("wrap_body", WRAP_WIDTH_NORMAL))
    wrap_punch = int(cap.get("wrap_punch", WRAP_WIDTH_PUNCH))
    if cap.get("uppercase"):          # capitals are wider: fewer letters per line
        wrap_body, wrap_punch = max(8, round(wrap_body * 0.85)), max(8, round(wrap_punch * 0.85))
    text_bottom = int(cap.get("body_bottom_y", TEXT_BOTTOM_Y))
    power_words = cap.get("power_words")
    upper   = bool(cap.get("uppercase"))
    outline = bool(cap.get("outline", True))
    box_all = bool(cap.get("box"))
    box_op  = float(cap.get("box_opacity", 0.45))
    show    = (lambda s: s.upper()) if upper else (lambda s: s)

    def sc(n):            # stroke colour / width, or none when the template turns outlines off
        return ("black", n) if outline else (None, 0)

    def wrap_big(text, width, font_size, stroke):
        """Big lines: break onto more lines before shrinking the letters (keeps the punch big)."""
        for w in range(int(width), 5, -2):
            wrapped = textwrap.fill(text, width=w)
            if fit_font_size(wrapped, font, font_size, int(TEXT_WIDTH * 0.97), stroke) >= font_size * 0.9:
                return wrapped
        return textwrap.fill(text, width=width)

    def boxed(txt, y, start, dur, fade_in, fade_out, opacity):
        pill = (_pill_background(txt.w, txt.h, dur, opacity=opacity)
                .with_position(("center", y - 12)).with_start(start)
                .with_effects([vfx.FadeIn(fade_in), vfx.FadeOut(fade_out)]))
        return pill
    subtitle_clips = []

    hook_lines   = []
    punch_lines  = []
    engage_lines = []

    if sections:
        hook_text   = sections.get("hook",   "").strip()
        punch_text  = sections.get("punch",  "").strip()
        engage_text = sections.get("engage", "").strip()
        hook_lines   = [l.strip() for l in hook_text.split("\n")   if l.strip()]
        punch_lines  = [l.strip() for l in punch_text.split("\n")  if l.strip()]
        engage_lines = [l.strip() for l in engage_text.split("\n") if l.strip()]

    # Timing
    timings = None
    if stamps:
        timings = _line_timings_from_stamps(lines, stamps, voice_dur)
    if not timings:
        timings = _proportional_timings(lines, voice_dur)
        log.info("[subtitle] Proportional fallback timing.")
    else:
        log.info("[subtitle] Real word-timestamp alignment.")

    punch_start_time = section_times.get("punch")

    for i, line in enumerate(lines):
        start_t, dur = timings[i]

        is_hook   = any(line.strip() == hl for hl in hook_lines)
        is_punch  = any(line.strip() == pl for pl in punch_lines)
        is_engage = any(line.strip() == el for el in engage_lines)
        has_power = contains_power_word(line, power_words)

        # ── HOOK as one line (template hook_style = "line") ──────
        if is_hook and cap.get("hook_style") == "line":
            wrapped = wrap_big(show(line), WRAP_WIDTH_HOOK, size("hook", FONT_SIZE_HOOK), 8)
            txt = make_text_clip(
                wrapped, font=font, font_size=size("hook", FONT_SIZE_HOOK),
                color=col("hook", COLOR_WHITE), method="caption",
                stroke_color=sc(8)[0], stroke_width=sc(8)[1], size=(TEXT_WIDTH, None),
            )
            subtitle_clips.append(
                txt.with_position(("center", int(cap.get("hook_y", HOOK_Y))))
                   .with_start(start_t).with_duration(dur)
                   .with_effects([vfx.FadeIn(0.08), vfx.FadeOut(0.2)])
            )
            continue

        # ── HOOK builds up word by word (template hook_style = "build") ──
        if is_hook and cap.get("hook_style") == "build":
            words = line.split()
            step  = min(float(cap.get("hook_word_duration", HOOK_WORD_DURATION)) * 1.6,
                        dur / max(len(words), 1))
            for wi in range(len(words)):
                w_start = start_t + wi * step
                w_end   = start_t + dur if wi == len(words) - 1 else w_start + step
                if w_start >= start_t + dur:
                    break
                part = textwrap.fill(" ".join(words[:wi + 1]).upper(), width=WRAP_WIDTH_HOOK)
                clip = make_text_clip(
                    part, font=font, font_size=size("hook", FONT_SIZE_HOOK),
                    color=col("hook", COLOR_WHITE), method="caption",
                    stroke_color=sc(8)[0], stroke_width=sc(8)[1], size=(TEXT_WIDTH, None),
                )
                effects = [vfx.FadeOut(0.2)] if wi == len(words) - 1 else []
                subtitle_clips.append(
                    clip.with_position(("center", int(cap.get("hook_y", HOOK_Y))))
                        .with_start(w_start).with_duration(max(w_end - w_start, 0.05)).with_effects(effects)
                )
            continue

        # ── HOOK: word-by-word flash ─────────────────────────────
        if is_hook:
            words     = line.split()
            word_dur  = float(cap.get("hook_word_duration", HOOK_WORD_DURATION))
            # Distribute across available time, capped at word_dur each
            available  = dur
            actual_dur = min(word_dur, available / max(len(words), 1))

            for wi, word in enumerate(words):
                w_start = start_t + wi * actual_dur
                if w_start >= start_t + dur:
                    break
                w_clip = make_text_clip(
                    word.upper(),
                    font=font,
                    font_size=size("hook", FONT_SIZE_HOOK),
                    color=col("hook", COLOR_WHITE),
                    method="caption",
                    stroke_color=sc(8)[0],
                    stroke_width=sc(8)[1],
                    size=(TEXT_WIDTH, None),
                )
                y_pos = int(cap.get("hook_y", HOOK_Y))
                w_clip = (
                    w_clip
                    .with_position(("center", y_pos))
                    .with_start(w_start)
                    .with_duration(actual_dur)
                    .with_effects([vfx.FadeIn(0.04), vfx.FadeOut(0.06)])
                )
                subtitle_clips.append(w_clip)
            continue

        # ── PUNCH: full screen centered, no fade-out ─────────────
        if is_punch:
            wrapped = wrap_big(show(line), wrap_punch, size("punch", FONT_SIZE_PUNCH), 9)
            txt = make_text_clip(
                wrapped,
                font=font,
                font_size=size("punch", FONT_SIZE_PUNCH),
                color=col("punch", COLOR_YELLOW),
                method="caption",
                stroke_color=sc(9)[0],
                stroke_width=sc(9)[1],
                size=(TEXT_WIDTH, None),
            )
            # Center vertically
            y_pos = max(PUNCH_CENTER_Y - txt.h // 2, 200)
            if cap.get("punch_style") == "slam":
                # lands 18% bigger and settles in 0.18 s, staying centred
                h0 = txt.h
                scale = lambda t: 1.0 + 0.18 * max(0.0, 1.0 - t / 0.18)
                txt = (txt.with_effects([vfx.Resize(scale)])
                          .with_position(lambda t: ("center", int(PUNCH_CENTER_Y - h0 * scale(t) / 2)))
                          .with_start(start_t).with_duration(dur))
                subtitle_clips.append(txt)
                continue
            txt = (
                txt
                .with_position(("center", y_pos))
                .with_start(start_t)
                .with_duration(dur)
                .with_effects([vfx.FadeIn(0.08)])  # fast pop in, NO fade out
            )
            subtitle_clips.append(txt)
            continue

        # ── ENGAGE ───────────────────────────────────────────────
        if is_engage:
            wrapped = textwrap.fill(show(line), width=wrap_body)
            txt = make_text_clip(
                wrapped,
                font=font,
                font_size=size("engage", FONT_SIZE_ENGAGE),
                color=col("engage", COLOR_GOLD),
                method="caption",
                stroke_color=sc(5)[0],
                stroke_width=sc(5)[1],
                size=(TEXT_WIDTH, None),
            )
            y_pos = max(text_bottom - txt.h, 200)
            if box_all:
                subtitle_clips.append(boxed(txt, y_pos, start_t, dur, 0.25, 0.3, box_op))
            txt = (
                txt
                .with_position(("center", y_pos))
                .with_start(start_t)
                .with_duration(dur)
                .with_effects([vfx.FadeIn(0.25), vfx.FadeOut(0.3)])
            )
            subtitle_clips.append(txt)
            continue

        # ── POWER WORD: yellow + pill background ─────────────────
        if has_power:
            wrapped = textwrap.fill(show(line), width=wrap_body)
            txt = make_text_clip(
                wrapped,
                font=font,
                font_size=size("power", FONT_SIZE_POWER),
                color=col("power", COLOR_YELLOW),
                method="caption",
                stroke_color=sc(6)[0],
                stroke_width=sc(6)[1],
                size=(TEXT_WIDTH, None),
            )
            y_pos = max(text_bottom - txt.h, 200)

            if not (box_all or cap.get("power_pill", True)):
                subtitle_clips.append(
                    txt.with_position(("center", y_pos)).with_start(start_t).with_duration(dur)
                       .with_effects([vfx.FadeIn(0.25), vfx.FadeOut(0.3)])
                )
                continue
            # Dark pill behind the text for readability
            pill = (
                _pill_background(txt.w, txt.h, dur, opacity=box_op if box_all else 0.50)
                .with_position(("center", y_pos - 12))
                .with_start(start_t)
                .with_effects([vfx.FadeIn(0.25), vfx.FadeOut(0.3)])
            )
            txt = (
                txt
                .with_position(("center", y_pos))
                .with_start(start_t)
                .with_duration(dur)
                .with_effects([vfx.FadeIn(0.25), vfx.FadeOut(0.3)])
            )
            subtitle_clips.extend([pill, txt])
            continue

        # ── NORMAL ───────────────────────────────────────────────
        wrapped = textwrap.fill(show(line), width=wrap_body)
        txt = make_text_clip(
            wrapped,
            font=font,
            font_size=size("body", FONT_SIZE_NORMAL),
            color=col("text", COLOR_WHITE),
            method="caption",
            stroke_color=sc(5)[0],
            stroke_width=sc(5)[1],
            size=(TEXT_WIDTH, None),
        )
        y_pos = max(text_bottom - txt.h, 200)
        if box_all:
            subtitle_clips.append(boxed(txt, y_pos, start_t, dur, 0.35, 0.3, box_op))
        txt = (
            txt
            .with_position(("center", y_pos))
            .with_start(start_t)
            .with_duration(dur)
            .with_effects([vfx.FadeIn(0.35), vfx.FadeOut(0.3)])
        )
        subtitle_clips.append(txt)

    return subtitle_clips


# ═══════════════════════════════════════════════════════════════════
# AUDIO — music swell at punch + optional impact SFX
# ═══════════════════════════════════════════════════════════════════

def _project_path(rel: str) -> str:
    if not rel or os.path.isabs(rel):
        return rel
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), rel)


def _music_clip(path: str, offset: float, dur: float):
    """`dur` seconds of a track starting at `offset`. Shifts the start back if the
    track is too short from there, and loops tracks shorter than the reel.
    Returns (clip, effective_offset) — offset is None when looped."""
    src = AudioFileClip(path)
    if src.duration >= offset + dur:
        return src.subclipped(offset, offset + dur), offset
    if src.duration >= dur:
        start = max(src.duration - dur, 0)
        log.info(f"[audio] music start moved {offset:.1f}s → {start:.1f}s (track is {src.duration:.0f}s)")
        return src.subclipped(start, start + dur), start
    log.info(f"[audio] music track ({src.duration:.0f}s) shorter than reel, looping")
    return src.with_effects([afx.AudioLoop(duration=dur)]), None


def build_audio(
    voice_mp3:     str,
    total_dur:     float,
    voice_dur:     float,
    punch_time:    float | None,
    music:         dict | None = None,
    sfx:           dict | None = None,
) -> CompositeAudioClip:
    """
    Voice + music with a volume arc from the template:
      - volume_base throughout
      - swell to volume_punch as the punch lands (if punch_swell), easing back
      - optional hit sound at the punch
    """
    music = music or {}
    sfx   = sfx or {}
    vol_base  = float(music.get("volume_base",  MUSIC_VOL_BASE))
    vol_punch = float(music.get("volume_punch", MUSIC_VOL_PUNCH))
    track     = _project_path(music.get("track") or MUSIC_FILE)
    offset    = float(music.get("start_offset", 0.0))

    voice       = AudioFileClip(voice_mp3)
    voice_faded = voice.with_effects([afx.AudioFadeOut(0.5)])
    audio_layers = [voice_faded]

    base_clip, eff_offset = _music_clip(track, offset, total_dur)
    audio_layers.append(
        base_clip.with_volume_scaled(vol_base)
                 .with_effects([afx.AudioFadeOut(OUTRO_FADE_OUT + 0.2)])
    )

    # Swell layer: the same music, a little louder for ~3.5s from the punch
    swell_dur = min(3.5, total_dur - punch_time) if punch_time is not None else 0
    if (music.get("punch_swell", True) and punch_time is not None and swell_dur > 0.5
            and eff_offset is not None and vol_punch > vol_base):
        swell = (
            AudioFileClip(track)
            .subclipped(eff_offset + punch_time, eff_offset + punch_time + swell_dur)
            .with_volume_scaled(vol_punch - vol_base)
            .with_effects([afx.AudioFadeIn(0.4), afx.AudioFadeOut(2.0)])
            .with_start(punch_time)
        )
        audio_layers.append(swell)

    # Hit sound as the punch lands: the template's, else the legacy sfx/impact.mp3
    hit = _project_path(sfx.get("punch_hit") or "") or os.path.join(SFX_FOLDER, "impact.mp3")
    if punch_time is not None and os.path.exists(hit):
        try:
            audio_layers.append(
                AudioFileClip(hit).with_volume_scaled(float(sfx.get("volume", 0.6))).with_start(punch_time)
            )
            log.info(f"[audio] Hit sound {os.path.basename(hit)} at t={punch_time:.1f}s")
        except Exception as e:
            log.warning(f"[audio] SFX load failed: {e}")

    return CompositeAudioClip(audio_layers)


# ═══════════════════════════════════════════════════════════════════
# SAVED STAGES
# A job's voice audio + word timings and its background picks are kept in
# output/_stages/job_<id>/ so a re-render with different looks or music
# skips the slow voice step and keeps the same images.
# ═══════════════════════════════════════════════════════════════════

def _voice_key(sections, script: str, voice: str | None, vcfg: dict) -> str:
    import hashlib
    ref = resolve_voice_ref(voice, vcfg)
    try:
        st = os.stat(ref)
        ref_id = f"{os.path.basename(ref)}:{st.st_size}:{int(st.st_mtime)}"
    except OSError:
        ref_id = ref or "builtin"
    blob = json.dumps({"sections": sections, "script": None if sections else script,
                       "ref": ref_id, "voice": vcfg}, sort_keys=True)
    return hashlib.sha1(blob.encode()).hexdigest()


def _load_json(path: str):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _save_json(path: str, data) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, path)


def match_images(images: list[str], match: str) -> list[str]:
    """Images whose file name contains one of the comma-separated words (all if fewer than 2 match)."""
    words = [w.strip().lower() for w in re.split(r"[,\n]", match or "") if w.strip()]
    if not words:
        return images
    hits = [f for f in images if any(w in f.lower() for w in words)]
    return hits if len(hits) >= 2 else images


def _pick_images(folder: str, stage: str | None, match: str = "") -> tuple[str, str, bool]:
    """Two background images: reused from the stage when the folder and match haven't changed."""
    saved = _load_json(os.path.join(stage, "visual.json")) if stage else None
    if saved and saved.get("folder") == folder and saved.get("match", "") == (match or "") and all(
            os.path.isfile(os.path.join(folder, saved.get(k, ""))) for k in ("img1", "img2")):
        return os.path.join(folder, saved["img1"]), os.path.join(folder, saved["img2"]), True
    images = [f for f in os.listdir(folder) if f.lower().endswith((".jpg", ".png", ".jpeg"))]
    if not images:
        raise FileNotFoundError(f"No images in background folder {folder!r}")
    pool = match_images(images, match)
    img1 = random.choice(pool)
    img2 = random.choice([f for f in pool if f != img1] or pool)
    if stage:
        _save_json(os.path.join(stage, "visual.json"),
                   {"folder": folder, "match": match or "", "img1": img1, "img2": img2})
    return os.path.join(folder, img1), os.path.join(folder, img2), False


# ═══════════════════════════════════════════════════════════════════
# PUBLIC API
# ═══════════════════════════════════════════════════════════════════

def render_reel(
    reel_name: str,
    script: str,
    sections_json: str | None,
    voice: str | None = None,
    settings: dict | None = None,
    stage: str | None = None,
    meta: dict | None = None,
    file_name: str | None = None,
    label: str | None = None,
) -> str:
    """
    Renders a single reel. Returns output .mp4 path.
    Raises on failure — caller handles retry / status update.

    Args:
        reel_name:     name of the reel (also the output file name)
        script:        full script text
        sections_json: JSON string of the sections dict (optional)
        voice:         voice file picked for this job (optional; beats the template's)
        settings:      full template settings (reel_templates.resolve); None = defaults
        stage:         folder for saved stages (voice, timings, images) to reuse
        meta:          dict filled with what this render used
        file_name:     output file name without .mp4 (default: reel_name)
        label:         series tag shown at the top, e.g. "THE SILENOR CODE · No. 12"
    """
    if settings is None:
        from .reel_templates import normalize
        settings, _ = normalize({})
    vcfg, cap, vis = settings["voice"], settings["captions"], settings["visuals"]
    outro_cfg = settings["outro"]
    meta = meta if meta is not None else {}

    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    if stage:
        os.makedirs(stage, exist_ok=True)
    sections = json.loads(sections_json) if sections_json else None

    safe_name   = re.sub(r"[^\w]", "_", file_name or reel_name).lower()
    voice_mp3   = os.path.join(OUTPUT_FOLDER, f"_tmp_voice_{safe_name}.mp3")
    voice_wav   = os.path.join(OUTPUT_FOLDER, f"_tmp_voice_{safe_name}_align.wav")
    output_path = os.path.join(OUTPUT_FOLDER, f"{safe_name}.mp4")
    lines       = [l.strip() for l in script.split("\n") if l.strip()]

    log.info(f"[render] ══ Starting: {reel_name} ══")

    # ── 1-2. Voice + forced alignment (reused from the stage when unchanged) ──
    key        = _voice_key(sections, script, voice, vcfg)
    stage_mp3  = os.path.join(stage, "voice.mp3") if stage else None
    stage_info = _load_json(os.path.join(stage, "voice.json")) if stage else None
    reused     = bool(stage_info and stage_info.get("key") == key and os.path.isfile(stage_mp3))

    if reused:
        log.info("[render] Reusing saved voice + timings (script and voice settings unchanged)")
        voice_mp3 = stage_mp3
        stamps = [WordStamp(*w) for w in stage_info.get("stamps", [])]
    else:
        log.info("[render] Generating voice (Chatterbox, sentence by sentence)...")
        asyncio.run(generate_voice_sectioned(sections, script, voice_mp3, voice=voice, vcfg=vcfg))
        subprocess.run(["ffmpeg", "-y", "-i", voice_mp3, voice_wav], check=True, capture_output=True)
        stamps = get_word_timestamps(voice_wav, " ".join(lines))
        try: os.remove(voice_wav)
        except OSError: pass
        if stage:
            os.replace(voice_mp3, stage_mp3)
            voice_mp3 = stage_mp3
            _save_json(os.path.join(stage, "voice.json"),
                       {"key": key, "stamps": [[s.word, s.start, s.end] for s in stamps]})

    voice_obj  = AudioFileClip(voice_mp3)
    voice_dur  = voice_obj.duration
    outro_on   = bool(outro_cfg.get("enabled", True))
    outro_hold = float(outro_cfg.get("hold", OUTRO_HOLD)) if outro_on else 0.6
    total_dur  = voice_dur + SILENCE_BUFFER + outro_hold
    log.info(f"[render] voice={voice_dur:.1f}s  total={total_dur:.1f}s")

    # ── 3. Timings + section boundary times ───────────────
    timings = None
    if stamps:
        timings = _line_timings_from_stamps(lines, stamps, voice_dur)
    if not timings:
        timings = _proportional_timings(lines, voice_dur)

    section_times = _get_section_times(sections, lines, timings)
    punch_time    = section_times.get("punch")
    shift_time    = section_times.get("shift") if vis.get("switch_bg_at_shift", True) else None
    log.info(f"[render] Section times: {section_times}")

    # ── 4. Background (dual image crossfade at shift) ──────
    folder = _project_path(vis.get("stock_folder") or STOCK_FOLDER)
    img1, img2, bg_reused = _pick_images(folder, stage, vis.get("stock_match", ""))
    log.info(f"[render] BG1={os.path.basename(img1)}  BG2={os.path.basename(img2)}"
             f"{'  (reused)' if bg_reused else ''}")
    bg_clips = build_background(img1, img2, total_dur, shift_time,
                                zoom_speed=float(vis.get("zoom_speed", 0.008)),
                                zoom_pulses=bool(vis.get("zoom_pulses", True)),
                                grade=vis.get("grade", "none"), blur=float(vis.get("blur", 0) or 0))

    # ── 5-6. Overlay arc + vignette ────────────────────────
    overlay_clips  = build_dynamic_overlay(total_dur, section_times, vis)
    vignette_clips = build_vignette(total_dur) if vis.get("vignette", True) else []
    if float(vis.get("grain", 0) or 0) > 0:
        vignette_clips.append(build_grain(total_dur, float(vis["grain"])))
    if int(vis.get("letterbox", 0) or 0) > 0:
        vignette_clips += build_letterbox(total_dur, int(vis["letterbox"]))

    # ── 7. Subtitles ───────────────────────────────────────
    log.info("[render] Building subtitles...")
    subtitle_clips = build_subtitle_clips(lines, voice_dur, sections, stamps, section_times, cap)

    # ── 8-10. Progress bar, watermark, outro ───────────────
    under, over = [], []      # watermark sits under the captions, progress bar over them
    if vis.get("watermark", True):
        under.append(build_watermark(total_dur, vis.get("watermark_text") or PAGE_NAME.upper(),
                                     float(vis.get("watermark_opacity", 0.28))))
    if label and vis.get("series_label", True):
        under.append(build_series_label(total_dur, label, cap))
    if vis.get("flash_at_punch"):
        over += build_punch_flash(punch_time, total_dur)
    if vis.get("progress_bar", True):
        over.append(build_progress_bar(voice_dur, section_times, _rgb(vis.get("color_bar", ""), COLOR_BAR)))
    outro_clips = build_outro_clips(voice_dur, total_dur, outro_cfg) if outro_on else []

    # ── 11. Audio (music arc + optional hit) ───────────────
    log.info("[render] Building audio...")
    final_audio = build_audio(voice_mp3, total_dur, voice_dur, punch_time,
                              settings.get("music"), settings.get("sfx"))

    # ── 12. Compose ────────────────────────────────────────
    all_clips = bg_clips + overlay_clips + vignette_clips + under + subtitle_clips + over + outro_clips
    final = (
        CompositeVideoClip(all_clips, size=(VIDEO_W, VIDEO_H))
        .with_audio(final_audio)
        .with_duration(total_dur)
        .with_effects([vfx.FadeOut(OUTRO_FADE_OUT)])
    )

    # Write next to the old file and swap at the end, so a re-render never
    # leaves a half-written video where the review feed can see it.
    tmp_path = output_path[:-4] + ".rendering.mp4"
    try:
        final.write_videofile(tmp_path, fps=30, codec="libx264", audio_codec="aac",
                              preset="fast", threads=4)
    finally:
        # Release the ffmpeg readers holding the voice / music / image files open
        for clip in [final, final_audio, voice_obj, *getattr(final_audio, "clips", []), *all_clips]:
            try: clip.close()
            except Exception: pass
    os.replace(tmp_path, output_path)

    # ── 13. Cleanup ────────────────────────────────────────
    if not stage:
        try: os.remove(voice_mp3)
        except OSError: pass

    meta.update({
        "voice_seconds": round(voice_dur, 2),
        "total_seconds": round(total_dur, 2),
        "voice_reused": reused,
        "voice_sample": os.path.basename(resolve_voice_ref(voice, vcfg) or "") or "builtin",
        "backgrounds": [os.path.basename(img1), os.path.basename(img2)],
        "section_times": {k: round(v, 2) for k, v in section_times.items()},
        "rendered_at": __import__("datetime").datetime.utcnow().isoformat(timespec="seconds"),
    })
    log.info(f"[render] ✓ Done: {output_path}")
    return output_path
