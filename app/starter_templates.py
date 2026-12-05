"""
starter_templates.py — ready-made looks for Silenor, loadable from the Templates page.

Each starter is stored like any template: only what differs from the defaults.
Loading one never overwrites a template you already have with the same name.
"""

LATO_BLACK = "/usr/share/fonts/truetype/lato/Lato-Black.ttf"   # fonts-lato (Dockerfile)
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
]


def by_name(name: str) -> dict | None:
    return next((s for s in STARTERS if s["name"] == name), None)
