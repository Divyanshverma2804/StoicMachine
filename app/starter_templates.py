"""
starter_templates.py — ready-made looks for Silenor, loadable from the Templates page.

Each starter is stored like any template: only what differs from the defaults.
Loading one never overwrites a template you already have with the same name.
"""

LATO_BLACK = "/usr/share/fonts/truetype/lato/Lato-Black.ttf"   # fonts-lato (Dockerfile)
LATO_BOLD = "/usr/share/fonts/truetype/lato/Lato-Bold.ttf"
SERIF_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"   # fonts-liberation
MUSIC_COURTYARD = "sound/Timeless Courtyard.mp3"
MUSIC_IRON = "sound/Iron Pulse Underscore.mp3"
MUSIC_BANNER = "sound/Silent Banner Raised.mp3"
MUSIC_FROZEN = "sound/Frozen Pressure.mp3"
GOLD = "#D4AF37"
SOFT_GOLD = "#E8C66A"

STARTERS = [
    {
        "name": "Silenor Signature",
        "about": "The brand look. Calm, deliberate voice, gold accents on a dark grade, "
                 "slow zoom, SILENOR watermark and a silenor.co end card. Make this the default.",
        "settings": {
            "voice": {
                "pause_sentence": 0.32,
                "pause_before": {"conflict": 0.5, "shift": 0.6, "punch": 0.8, "engage": 0.55},
                "sections": {
                    "hook":     {"exaggeration": 0.55, "cfg_weight": 0.40},
                    "conflict": {"exaggeration": 0.50, "cfg_weight": 0.38},
                    "shift":    {"exaggeration": 0.42, "cfg_weight": 0.33},
                    "punch":    {"exaggeration": 0.60, "cfg_weight": 0.33},
                    "engage":   {"exaggeration": 0.42, "cfg_weight": 0.38},
                },
            },
            "music": {"volume_base": 0.07, "volume_punch": 0.20, "volume_outro": 0.10},
            "captions": {
                "font": LATO_BLACK,
                "color_power": GOLD, "color_punch": SOFT_GOLD, "color_engage": GOLD,
                "hook_word_duration": 0.20,
            },
            "visuals": {
                "zoom_speed": 0.006,
                "overlay_hook": 0.66, "overlay_body": 0.56, "overlay_shift": 0.48,
                "overlay_punch": 0.70, "overlay_engage": 0.55,
                "color_bar": GOLD,
                "watermark_text": "SILENOR", "watermark_opacity": 0.22,
            },
            "outro": {"hold": 2.8, "title": "SILENOR", "tagline": "discipline in silence · silenor.co"},
        },
    },
    {
        "name": "Quiet Night",
        "about": "Slow and intimate for reflective scripts (solitude, quiet ambition). "
                 "Longer pauses, whole-line hook, no zoom pulses, soft ivory and muted gold, "
                 "music low with no swell.",
        "settings": {
            "voice": {
                "pause_sentence": 0.40,
                "pause_section_scale": 1.25,
                "sections": {
                    "hook":     {"exaggeration": 0.48, "cfg_weight": 0.32},
                    "conflict": {"exaggeration": 0.45, "cfg_weight": 0.30},
                    "shift":    {"exaggeration": 0.40, "cfg_weight": 0.28},
                    "punch":    {"exaggeration": 0.52, "cfg_weight": 0.28},
                    "engage":   {"exaggeration": 0.40, "cfg_weight": 0.30},
                },
            },
            "music": {"volume_base": 0.06, "volume_punch": 0.12, "volume_outro": 0.09, "punch_swell": False},
            "captions": {
                "font": LATO_BLACK,
                "hook_style": "line",
                "color_text": "#F2EDE4", "color_hook": "#F2EDE4",
                "color_power": "#C9B27C", "color_punch": "#C9B27C", "color_engage": "#C9B27C",
                "power_pill": False,
            },
            "visuals": {
                "zoom_speed": 0.004, "zoom_pulses": False,
                "overlay_hook": 0.72, "overlay_body": 0.62, "overlay_shift": 0.55,
                "overlay_punch": 0.74, "overlay_engage": 0.60,
                "color_bar": "#C9B27C",
                "watermark_text": "SILENOR", "watermark_opacity": 0.18,
            },
            "outro": {"hold": 3.0, "title": "SILENOR", "tagline": "silenor.co"},
        },
    },
    {
        "name": "Iron Punch",
        "about": "Energetic for discipline and 'no excuses' scripts. Faster delivery, "
                 "tighter pauses, bigger punch line, stronger zoom and music swell.",
        "settings": {
            "voice": {
                "pause_sentence": 0.24,
                "pause_section_scale": 0.85,
                "sections": {
                    "hook":     {"exaggeration": 0.65, "cfg_weight": 0.42},
                    "conflict": {"exaggeration": 0.60, "cfg_weight": 0.42},
                    "shift":    {"exaggeration": 0.50, "cfg_weight": 0.38},
                    "punch":    {"exaggeration": 0.72, "cfg_weight": 0.38},
                    "engage":   {"exaggeration": 0.50, "cfg_weight": 0.40},
                },
            },
            "music": {"volume_base": 0.10, "volume_punch": 0.26},
            "captions": {
                "font": LATO_BLACK,
                "size_punch": 120, "size_hook": 100,
                "color_power": "#FFD400", "color_punch": "#FFD400",
                "hook_word_duration": 0.16,
            },
            "visuals": {
                "zoom_speed": 0.010,
                "overlay_hook": 0.60, "overlay_body": 0.50, "overlay_punch": 0.62,
                "watermark_text": "SILENOR",
            },
            "outro": {"hold": 2.2, "title": "SILENOR", "tagline": "silenor.co"},
        },
    },
    {
        "name": "Clean Loop",
        "about": "Built for rewatches: no end card, no progress bar, no watermark, so the "
                 "reel loops straight back into the hook. A/B it against Signature.",
        "settings": {
            "captions": {"font": LATO_BLACK, "color_power": GOLD, "color_punch": GOLD, "color_engage": GOLD},
            "visuals": {"progress_bar": False, "watermark": False, "zoom_speed": 0.006},
            "outro": {"enabled": False},
            "music": {"volume_outro": 0.08},
        },
    },
    {
        "name": "Stoic Marble",
        "about": "Classical stoic: black-and-white statues, busts and ruins, serif captions in capitals, "
                 "gold power words, light film grain. For rules, quotes and 'The Silenor Code'.",
        "settings": {
            "voice": {
                "pause_sentence": 0.34,
                "sections": {
                    "hook":     {"exaggeration": 0.52, "cfg_weight": 0.38},
                    "conflict": {"exaggeration": 0.48, "cfg_weight": 0.36},
                    "shift":    {"exaggeration": 0.42, "cfg_weight": 0.32},
                    "punch":    {"exaggeration": 0.58, "cfg_weight": 0.32},
                    "engage":   {"exaggeration": 0.42, "cfg_weight": 0.36},
                },
            },
            "music": {"track": MUSIC_COURTYARD, "volume_base": 0.07, "volume_punch": 0.18},
            "captions": {
                "font": SERIF_BOLD, "uppercase": True, "hook_style": "line", "outline": False,
                "size_body": 66, "size_power": 72, "size_hook": 88, "size_punch": 100, "wrap_body": 24,
                "color_power": GOLD, "color_punch": GOLD, "color_engage": GOLD,
                "power_pill": False,
            },
            "visuals": {
                "stock_match": "marble, bust, statue, roman, helmet, colosseum, pillar, temple, arch, "
                               "amphitheater, forum, shield, ruins",
                "grade": "noir", "grain": 0.07, "zoom_speed": 0.005, "zoom_pulses": False,
                "overlay_hook": 0.66, "overlay_body": 0.62, "overlay_shift": 0.55, "overlay_punch": 0.72,
                "overlay_engage": 0.62,
                "color_bar": GOLD, "watermark_text": "SILENOR", "watermark_opacity": 0.22,
            },
            "outro": {"hold": 2.8, "title": "SILENOR", "tagline": "discipline in silence · silenor.co"},
        },
    },
    {
        "name": "Candle Journal",
        "about": "Like reading a private journal by candlelight: warm, softly blurred candles, books and ink, "
                 "words building up line by line in soft boxes. For personal, reflective scripts.",
        "settings": {
            "voice": {
                "pause_sentence": 0.42,
                "pause_section_scale": 1.3,
                "sections": {
                    "hook":     {"exaggeration": 0.45, "cfg_weight": 0.30},
                    "conflict": {"exaggeration": 0.42, "cfg_weight": 0.28},
                    "shift":    {"exaggeration": 0.40, "cfg_weight": 0.27},
                    "punch":    {"exaggeration": 0.50, "cfg_weight": 0.27},
                    "engage":   {"exaggeration": 0.40, "cfg_weight": 0.28},
                },
            },
            "music": {"track": MUSIC_COURTYARD, "volume_base": 0.06, "volume_punch": 0.11,
                      "volume_outro": 0.08, "punch_swell": False},
            "captions": {
                "font": LATO_BOLD, "hook_style": "build", "hook_word_duration": 0.24,
                "outline": False, "box": True, "box_opacity": 0.50,
                "size_body": 64, "size_power": 68, "size_hook": 84, "size_punch": 92, "size_engage": 66,
                "wrap_body": 26,
                "color_text": "#F5EBDD", "color_hook": "#F5EBDD",
                "color_power": "#E8B04A", "color_punch": "#F2C46D", "color_engage": "#E8B04A",
            },
            "visuals": {
                "stock_match": "candle, scroll, ink, book, pages, parchment, study, flame, torch, quiet, feather, coins",
                "grade": "warm", "blur": 2.5, "grain": 0.05, "zoom_speed": 0.003, "zoom_pulses": False,
                "overlay_hook": 0.45, "overlay_body": 0.40, "overlay_shift": 0.35, "overlay_punch": 0.50,
                "overlay_engage": 0.42,
                "progress_bar": False, "watermark": False,
            },
            "outro": {"hold": 3.0, "title": "SILENOR", "tagline": "silenor.co"},
        },
    },
    {
        "name": "Cold Steel",
        "about": "Hard discipline: icy blue grade on storms, frozen peaks and swords, capitals, fast word "
                 "flashes, and a punch line that slams in with a flash. For 'no excuses' scripts.",
        "settings": {
            "voice": {
                "pause_sentence": 0.22,
                "pause_section_scale": 0.8,
                "sections": {
                    "hook":     {"exaggeration": 0.68, "cfg_weight": 0.42},
                    "conflict": {"exaggeration": 0.62, "cfg_weight": 0.42},
                    "shift":    {"exaggeration": 0.52, "cfg_weight": 0.38},
                    "punch":    {"exaggeration": 0.75, "cfg_weight": 0.38},
                    "engage":   {"exaggeration": 0.52, "cfg_weight": 0.40},
                },
            },
            "music": {"track": MUSIC_IRON, "volume_base": 0.10, "volume_punch": 0.28},
            "captions": {
                "font": LATO_BLACK, "uppercase": True, "hook_word_duration": 0.14, "punch_style": "slam",
                "size_punch": 108, "size_hook": 100,
                "color_power": "#8FD3FF", "color_punch": "#FFFFFF", "color_engage": "#8FD3FF",
            },
            "visuals": {
                "stock_match": "storm, frozen, lightning, waves, alpine, sword, warrior, wolf, eclipse, "
                               "lighthouse, crashing",
                "grade": "cold", "zoom_speed": 0.011, "flash_at_punch": True,
                "overlay_hook": 0.58, "overlay_body": 0.50, "overlay_punch": 0.64,
                "color_bar": "#8FD3FF", "watermark_text": "SILENOR",
            },
            "outro": {"hold": 2.2, "title": "SILENOR", "tagline": "silenor.co"},
        },
    },
    {
        "name": "Cinema Scope",
        "about": "Feels like a film trailer: wide black bars, teal-and-orange grade, film grain, smaller "
                 "captions and whole-line hook. For story-like scripts and turning points.",
        "settings": {
            "voice": {"pause_sentence": 0.34, "pause_before": {"conflict": 0.5, "shift": 0.7, "punch": 0.9, "engage": 0.55}},
            "music": {"track": MUSIC_BANNER, "volume_base": 0.08, "volume_punch": 0.24},
            "captions": {
                "font": LATO_BLACK, "hook_style": "line",
                "size_body": 60, "size_power": 64, "size_hook": 80, "size_punch": 96, "size_engage": 62,
                "wrap_body": 24, "wrap_punch": 18, "body_bottom_y": 1560,
                "color_power": "#FFB86B", "color_punch": "#FFFFFF", "color_engage": "#FFB86B",
                "power_pill": False,
            },
            "visuals": {
                "grade": "teal_orange", "grain": 0.10, "letterbox": 230,
                "zoom_speed": 0.005, "zoom_pulses": False, "vignette": False,
                "overlay_hook": 0.48, "overlay_body": 0.42, "overlay_shift": 0.36, "overlay_punch": 0.55,
                "overlay_engage": 0.45,
                "color_bar": "#FFB86B", "watermark_text": "SILENOR", "watermark_opacity": 0.30,
            },
            "outro": {"hold": 3.0, "title": "SILENOR", "tagline": "silenor.co"},
        },
    },
    {
        "name": "Ember Forge",
        "about": "Fire and iron: forges, anvils and flames in a warm grade, capitals, ember-orange power "
                 "words and a slamming punch. For grind, pressure and 'built in the dark' scripts.",
        "settings": {
            "voice": {
                "pause_sentence": 0.25,
                "sections": {
                    "hook":     {"exaggeration": 0.64, "cfg_weight": 0.42},
                    "conflict": {"exaggeration": 0.58, "cfg_weight": 0.40},
                    "shift":    {"exaggeration": 0.50, "cfg_weight": 0.36},
                    "punch":    {"exaggeration": 0.72, "cfg_weight": 0.36},
                    "engage":   {"exaggeration": 0.50, "cfg_weight": 0.40},
                },
            },
            "music": {"track": MUSIC_IRON, "volume_base": 0.09, "volume_punch": 0.26},
            "captions": {
                "font": LATO_BLACK, "uppercase": True, "punch_style": "slam",
                "color_power": "#FF7A3D", "color_punch": "#FFB347", "color_engage": "#FF7A3D",
            },
            "visuals": {
                "stock_match": "forge, fire, iron, anvil, flame, eruption, torch, blacksmith, fiery, sunset, glowing",
                "grade": "warm", "grain": 0.06, "zoom_speed": 0.009,
                "overlay_hook": 0.58, "overlay_body": 0.52, "overlay_punch": 0.62,
                "color_bar": "#FF7A3D", "watermark_text": "SILENOR",
            },
            "outro": {"hold": 2.4, "title": "SILENOR", "tagline": "silenor.co"},
        },
    },
    {
        "name": "Silent Minimal",
        "about": "Calm and clean: a blurred black-and-white background that barely moves, plain white "
                 "words in soft boxes, nothing else on screen. Lets the words do all the work.",
        "settings": {
            "voice": {"pause_sentence": 0.38, "pause_section_scale": 1.15},
            "music": {"track": MUSIC_FROZEN, "volume_base": 0.06, "volume_punch": 0.12, "punch_swell": False},
            "captions": {
                "font": LATO_BOLD, "hook_style": "line", "outline": False, "box": True, "box_opacity": 0.35,
                "size_body": 62, "size_power": 62, "size_hook": 82, "size_punch": 90, "size_engage": 62,
                "wrap_body": 26,
                "color_hook": "#FFFFFF", "color_power": "#FFFFFF", "color_punch": "#FFFFFF",
                "color_engage": "#D4AF37",
            },
            "visuals": {
                "grade": "mono", "blur": 9.0, "zoom_speed": 0.0, "zoom_pulses": False, "vignette": False,
                "switch_bg_at_shift": False,
                "overlay_hook": 0.45, "overlay_body": 0.45, "overlay_shift": 0.45, "overlay_punch": 0.52,
                "overlay_engage": 0.45,
                "progress_bar": False, "watermark": False, "series_label": True,
            },
            "outro": {"hold": 1.8, "title": "SILENOR", "tagline": "silenor.co"},
        },
    },
    {
        "name": "Dawn Rise",
        "about": "Hope after the struggle: golden sunrises, light and paths leading upward, the hook "
                 "building word by word. For comeback, patience and quiet-ambition scripts.",
        "settings": {
            "voice": {
                "pause_sentence": 0.32,
                "sections": {
                    "hook":     {"exaggeration": 0.55, "cfg_weight": 0.38},
                    "shift":    {"exaggeration": 0.48, "cfg_weight": 0.34},
                    "punch":    {"exaggeration": 0.62, "cfg_weight": 0.34},
                },
            },
            "music": {"track": MUSIC_BANNER, "volume_base": 0.08, "volume_punch": 0.24},
            "captions": {
                "font": LATO_BLACK, "hook_style": "build", "hook_word_duration": 0.2,
                "color_power": "#FFD27A", "color_punch": "#FFD27A", "color_engage": "#FFD27A",
            },
            "visuals": {
                "stock_match": "dawn, sunrise, golden, rays, staircase, steps, path, climbing, peak",
                "grade": "none", "zoom_speed": 0.007,
                "overlay_hook": 0.55, "overlay_body": 0.48, "overlay_shift": 0.40, "overlay_punch": 0.58,
                "color_bar": "#FFD27A", "watermark_text": "SILENOR",
            },
            "outro": {"hold": 2.6, "title": "SILENOR", "tagline": "silenor.co"},
        },
    },
]


def by_name(name: str) -> dict | None:
    return next((s for s in STARTERS if s["name"] == name), None)
