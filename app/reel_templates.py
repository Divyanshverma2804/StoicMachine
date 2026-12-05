"""
reel_templates.py — reel templates: every creative setting the renderer uses.

A template is a named set of settings stored in the database. It stores only
what differs from the defaults below, so anything a template doesn't touch
still follows the code defaults and .env (e.g. TTS_PAUSE_SENTENCE).

    settings = resolve(db, job.template_id)     # full, validated settings
    settings["captions"]["size_body"]           # → 72

The "Default" template starts empty, so it renders exactly like the engine
did before templates existed.
"""
from __future__ import annotations

import copy
import json
import logging
import os
import re
from pathlib import Path

from .models import ReelTemplate

log = logging.getLogger("reel_templates")

PROJECT_DIR = Path(__file__).resolve().parent.parent
PAGE_NAME = os.environ.get("PAGE_NAME", "Silenor")
SECTIONS = ["hook", "conflict", "shift", "punch", "engage"]

_POWER_WORDS = [
    "silence", "power", "powerful", "respect", "weak", "weakness",
    "discipline", "stop", "never", "always", "dominate", "control",
    "strength", "winner", "loser", "fear", "dangerous", "brutal",
    "truth", "lies", "fake", "real", "rich", "poor", "free", "trap",
    "mind", "focus", "king", "slave", "elite", "average", "mediocre",
    "obsessed", "obsession", "money", "success", "failure", "quit",
    "calm", "chaos", "war", "peace", "hunger", "satisfy", "unstoppable",
    "rise", "grind", "built", "different", "rare", "chosen", "purpose",
]

AUDIO_EXT = (".mp3", ".wav", ".m4a", ".ogg")
IMAGE_EXT = (".jpg", ".jpeg", ".png")
FONT_EXT = (".ttf", ".otf")
FONT_DIRS = [Path("/usr/share/fonts"), PROJECT_DIR / "fonts"]


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


def defaults() -> dict:
    """Code + .env defaults. Built fresh each time so .env changes apply after a restart."""
    sections = {
        "hook":     {"exaggeration": 0.60, "cfg_weight": 0.40},
        "conflict": {"exaggeration": 0.55, "cfg_weight": 0.40},
        "shift":    {"exaggeration": 0.45, "cfg_weight": 0.35},
        "punch":    {"exaggeration": 0.65, "cfg_weight": 0.35},
        "engage":   {"exaggeration": 0.45, "cfg_weight": 0.40},
        "default":  {"exaggeration": 0.50, "cfg_weight": 0.40},
    }
    # Unsectioned scripts follow TTS_EXAGGERATION / TTS_CFG_WEIGHT;
    # TTS_FORCE_GLOBAL=1 applies them to every section.
    glob = {"exaggeration": _env_float("TTS_EXAGGERATION", 0.50),
            "cfg_weight": _env_float("TTS_CFG_WEIGHT", 0.40)}
    sections["default"] = dict(glob)
    if os.environ.get("TTS_FORCE_GLOBAL") == "1":
        sections = {k: dict(glob) for k in sections}
    try:
        for k, v in json.loads(os.environ.get("TTS_SECTION_PARAMS", "") or "{}").items():
            if k in sections and isinstance(v, dict):
                sections[k].update({p: float(x) for p, x in v.items() if p in sections[k]})
    except (ValueError, TypeError, AttributeError) as e:
        log.warning(f"ignoring invalid TTS_SECTION_PARAMS: {e}")

    return {
        "voice": {
            "sample": "",                     # voices/<file>; empty = TTS_VOICE_REF. A voice picked on the job wins.
            "pause_sentence": _env_float("TTS_PAUSE_SENTENCE", 0.28),
            "pause_section_scale": _env_float("TTS_PAUSE_SECTION_SCALE", 1.0),
            "pause_before": {"conflict": 0.45, "shift": 0.55, "punch": 0.70, "engage": 0.50},
            "sections": sections,
        },
        "music": {
            "track": os.environ.get("MUSIC_FILE", "music.mp3"),
            "start_offset": 0.0,              # seconds into the track where the reel's music starts
            "volume_base": 0.08,
            "volume_punch": 0.22,
            "volume_outro": 0.10,
            "punch_swell": True,
        },
        "sfx": {
            "punch_hit": "",                  # sound played as the punch line lands; empty = none
            "volume": 0.6,
        },
        "captions": {
            "font": os.environ.get("FONT_PATH", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            "size_body": 72,
            "size_power": 80,
            "size_hook": 96,
            "size_engage": 82,
            "size_punch": 108,
            "color_text": "#FFFFFF",
            "color_hook": "#FFFFFF",
            "color_power": "#FFE100",
            "color_engage": "#FFC800",
            "color_punch": "#FFE100",
            "hook_style": "word_flash",       # word_flash | line | build (words add up into the line)
            "hook_word_duration": 0.18,
            "power_words": list(_POWER_WORDS),
            "power_pill": True,
            "wrap_body": 22,
            "wrap_punch": 18,
            "hook_y": 380,
            "body_bottom_y": 1500,
            "uppercase": False,               # every caption in capitals
            "outline": True,                  # black outline around letters
            "box": False,                     # dark box behind every caption line
            "box_opacity": 0.45,
            "punch_style": "center",          # center | slam (lands big, settles)
        },
        "visuals": {
            "stock_folder": os.environ.get("STOCK_FOLDER", "stock"),
            "stock_match": "",                # only images whose file name has one of these words
            "grade": "none",                  # none | mono | noir | warm | cold | sepia | teal_orange
            "blur": 0.0,                      # soften the background (px)
            "grain": 0.0,                     # film grain strength
            "letterbox": 0,                   # cinematic black bars, px top and bottom
            "flash_at_punch": False,          # quick white flash as the punch line lands
            "switch_bg_at_shift": True,
            "zoom_speed": 0.008,
            "zoom_pulses": True,
            "overlay_hook": 0.62,
            "overlay_body": 0.52,
            "overlay_shift": 0.44,
            "overlay_punch": 0.65,
            "overlay_engage": 0.50,
            "vignette": True,
            "progress_bar": True,
            "color_bar": "#FFDC00",
            "watermark": True,
            "watermark_text": PAGE_NAME.upper(),
            "watermark_opacity": 0.28,
            "series_label": True,             # "THE SILENOR CODE · No. 12" at the top of series reels
        },
        "outro": {
            "enabled": True,
            "hold": 2.5,
            "title": PAGE_NAME,
            "tagline": "philosophy for the modern mind",
        },
    }


# ── validation ────────────────────────────────────────────

_RANGES = {
    "exaggeration": (0.0, 2.0), "cfg_weight": (0.0, 1.0),
    "pause_sentence": (0.0, 2.0), "pause_section_scale": (0.0, 4.0),
    "conflict": (0.0, 3.0), "shift": (0.0, 3.0), "punch": (0.0, 3.0), "engage": (0.0, 3.0),
    "start_offset": (0.0, 3600.0),
    "volume_base": (0.0, 1.0), "volume_punch": (0.0, 1.0), "volume_outro": (0.0, 1.0), "volume": (0.0, 2.0),
    "size_body": (24, 200), "size_power": (24, 200), "size_hook": (24, 240),
    "size_engage": (24, 200), "size_punch": (24, 260),
    "hook_word_duration": (0.05, 1.5), "wrap_body": (8, 60), "wrap_punch": (8, 60),
    "hook_y": (0, 1800), "body_bottom_y": (300, 1900),
    "zoom_speed": (0.0, 0.05),
    "overlay_hook": (0.0, 1.0), "overlay_body": (0.0, 1.0), "overlay_shift": (0.0, 1.0),
    "overlay_punch": (0.0, 1.0), "overlay_engage": (0.0, 1.0), "watermark_opacity": (0.0, 1.0),
    "hold": (0.0, 10.0),
    "box_opacity": (0.0, 1.0), "blur": (0.0, 20.0), "grain": (0.0, 0.3), "letterbox": (0, 300),
}
_CHOICES = {
    "hook_style": ("word_flash", "line", "build"),
    "punch_style": ("center", "slam"),
    "grade": ("none", "mono", "noir", "warm", "cold", "sepia", "teal_orange"),
}
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _rel_file(value: str, roots: list[Path], exts: tuple) -> str | None:
    """Accept a project-relative (or font-dir) file path that exists; None otherwise."""
    if not value:
        return ""
    p = Path(value)
    cand = p if p.is_absolute() else PROJECT_DIR / p
    try:
        cand = cand.resolve()
    except OSError:
        return None
    if cand.suffix.lower() not in exts or not cand.is_file():
        return None
    if not any(cand == r or r in cand.parents for r in roots):
        return None
    return value


def _check_path(group: str, key: str, value: str) -> str | None:
    if group == "voice" and key == "sample":
        return _rel_file(value, [PROJECT_DIR / "voices"], AUDIO_EXT)
    if (group, key) in {("music", "track"), ("sfx", "punch_hit")}:
        return _rel_file(value, [PROJECT_DIR], AUDIO_EXT)
    if group == "captions" and key == "font":
        return _rel_file(value, FONT_DIRS, FONT_EXT)
    if group == "visuals" and key == "stock_folder":
        p = (PROJECT_DIR / value).resolve()
        stock = (PROJECT_DIR / "stock").resolve()
        if (p == stock or stock in p.parents) and p.is_dir():
            return value
        return None
    return value


def _coerce(default, value, key: str, path: str, warnings: list[str]):
    """Return value converted to the default's type, or the default (with a warning)."""
    try:
        if isinstance(default, bool):
            if isinstance(value, str):
                return value.strip().lower() in ("1", "true", "yes", "on")
            return bool(value)
        if isinstance(default, (int, float)):
            num = float(value)
            lo, hi = _RANGES.get(key, (float("-inf"), float("inf")))
            if not lo <= num <= hi:
                warnings.append(f"{path}: {value} is outside {lo}–{hi}, clamped")
                num = min(max(num, lo), hi)
            return int(round(num)) if isinstance(default, int) else round(num, 4)
        if isinstance(default, list):
            items = value if isinstance(value, list) else re.split(r"[,\n]", str(value))
            return [str(i).strip().lower() for i in items if str(i).strip()][:300]
        if isinstance(default, str):
            s = str(value).strip()[:300]
            if key in _CHOICES and s not in _CHOICES[key]:
                warnings.append(f"{path}: must be one of {', '.join(_CHOICES[key])}")
                return default
            if key.startswith("color_") and not _HEX.match(s):
                warnings.append(f"{path}: colour must look like #RRGGBB")
                return default
            return s
    except (TypeError, ValueError):
        pass
    warnings.append(f"{path}: invalid value {value!r}, using default")
    return default


def _merge(base: dict, over: dict, path: str, warnings: list[str]) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        p = f"{path}.{k}" if path else k
        if k not in base:
            warnings.append(f"{p}: unknown setting, ignored")
            continue
        if isinstance(base[k], dict):
            if isinstance(v, dict):
                out[k] = _merge(base[k], v, p, warnings)
            else:
                warnings.append(f"{p}: expected a group of settings")
        else:
            out[k] = _coerce(base[k], v, k, p, warnings)
    return out


def normalize(overrides: dict | None) -> tuple[dict, list[str]]:
    """Defaults + overrides → full validated settings, plus human-readable warnings."""
    warnings: list[str] = []
    full = _merge(defaults(), overrides if isinstance(overrides, dict) else {}, "", warnings)
    base = defaults()
    for group, keys in full.items():
        for key, value in keys.items():
            # built-in defaults are trusted; only check values a template changed
            if isinstance(value, str) and value != base[group][key]:
                ok = _check_path(group, key, value)
                if ok is None:
                    warnings.append(f"{group}.{key}: '{value}' not found, using default")
                    keys[key] = base[group][key]
    return full, warnings


def diff(full: dict, base: dict | None = None) -> dict:
    """Only the parts of `full` that differ from the defaults (what gets stored)."""
    base = defaults() if base is None else base
    out = {}
    for k, v in full.items():
        if k not in base:
            continue
        if isinstance(v, dict) and isinstance(base[k], dict):
            d = diff(v, base[k])
            if d:
                out[k] = d
        elif v != base[k]:
            out[k] = v
    return out


# ── database helpers ──────────────────────────────────────

def ensure_default(db) -> ReelTemplate:
    """Make sure exactly one template is the default; create 'Default' on first run."""
    tpl = db.query(ReelTemplate).filter(ReelTemplate.is_default == True).first()  # noqa: E712
    if tpl:
        return tpl
    tpl = db.query(ReelTemplate).order_by(ReelTemplate.id).first()
    if not tpl:
        tpl = ReelTemplate(name="Default", settings_json="{}",
                           notes="The original look. Edit it, or duplicate it to try a variation.")
        db.add(tpl)
    tpl.is_default = True
    db.commit()
    return tpl


def resolve(db, template_id: int | None) -> tuple[ReelTemplate, dict]:
    """The job's template (or the default one) and its full settings."""
    tpl = db.query(ReelTemplate).filter(ReelTemplate.id == template_id).first() if template_id else None
    if tpl is None:
        tpl = ensure_default(db)
    try:
        overrides = json.loads(tpl.settings_json or "{}")
    except ValueError:
        overrides = {}
    settings, warnings = normalize(overrides)
    for w in warnings:
        log.warning(f"[template {tpl.name}] {w}")
    return tpl, settings


# ── choices for the editor ────────────────────────────────

def _files(folder: Path, exts: tuple) -> list[str]:
    if not folder.is_dir():
        return []
    return sorted(
        str(p.relative_to(PROJECT_DIR)).replace(os.sep, "/")
        for p in folder.iterdir() if p.is_file() and p.suffix.lower() in exts
    )


def options() -> dict:
    """Files the editor can offer in its dropdowns."""
    root_audio = [p.name for p in PROJECT_DIR.iterdir()
                  if p.is_file() and p.suffix.lower() in AUDIO_EXT and not p.name.startswith("voice_ref")]
    audio = sorted(root_audio) + _files(PROJECT_DIR / "sound", AUDIO_EXT) \
        + _files(PROJECT_DIR / "music", AUDIO_EXT) + _files(PROJECT_DIR / "sfx", AUDIO_EXT)
    fonts = []
    for d in FONT_DIRS:
        if d.is_dir():
            fonts += sorted(str(p) for p in d.rglob("*") if p.suffix.lower() in FONT_EXT)
    stock = PROJECT_DIR / "stock"
    folders = ["stock"] + sorted(
        f"stock/{p.name}" for p in stock.iterdir()
        if p.is_dir() and any(f.suffix.lower() in IMAGE_EXT for f in p.iterdir())
    ) if stock.is_dir() else []
    return {
        "voices": _files(PROJECT_DIR / "voices", AUDIO_EXT),
        "audio": audio,
        "fonts": fonts[:200],
        "stock_folders": folders,
        "choices": {k: list(v) for k, v in _CHOICES.items()},
        "ranges": {k: list(v) for k, v in _RANGES.items()},
        "defaults": defaults(),
    }
