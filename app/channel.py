"""
channel.py — how every upload presents the brand, edited from the portal.

    GET  /channel/settings        current settings (+ defaults)
    PUT  /channel/settings        save
    GET  /channel/preview         title + description a reel would get
    GET  /channel/pulse           subscribers, views, last 50 uploads with stats
"""
import json
import logging
import os
import re
import statistics
import time
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request

from .auth import require_auth
from .models import Session, AppSetting, ReelJob, Series

log = logging.getLogger("channel")
router = APIRouter(dependencies=[Depends(require_auth)])

KEY = "channel"


def defaults() -> dict:
    footer = os.environ.get(
        "YT_DESCRIPTION_FOOTER", "Silenor. Discipline in silence.\\nhttps://silenor.co"
    ).replace("\\n", "\n").strip()
    return {
        "title_source": "hook",            # hook = the reel's first line; name = the reel name
        "title_hashtags": 2,               # hashtags after the title (0-5)
        "brand_hashtags": ["silenor"],     # always first, in the title and the description
        "extra_hashtags": [],              # always added to the description
        "description_intro": "",           # first lines of the description
        "include_script": True,            # the script text in the description (helps search)
        "cta_line": "",                    # e.g. "Free: The Silenor Code, 30 rules. silenor.co/code"
        "description_footer": footer,
    }


def _tags(value) -> list[str]:
    if isinstance(value, str):
        value = re.split(r"[\s,]+", value)
    out = []
    for t in value or []:
        t = re.sub(r"[^\w]", "", str(t).lstrip("#")).lower()
        if t and t not in out:
            out.append(t)
    return out[:15]


def normalize(data: dict) -> dict:
    d = defaults()
    s = {**d, **{k: v for k, v in (data or {}).items() if k in d}}
    s["title_source"] = s["title_source"] if s["title_source"] in ("hook", "name") else "hook"
    try:
        s["title_hashtags"] = max(0, min(5, int(s["title_hashtags"])))
    except (TypeError, ValueError):
        s["title_hashtags"] = d["title_hashtags"]
    s["brand_hashtags"] = _tags(s["brand_hashtags"])
    s["extra_hashtags"] = _tags(s["extra_hashtags"])
    s["include_script"] = bool(s["include_script"])
    for k in ("description_intro", "cta_line", "description_footer"):
        s[k] = str(s[k] or "").strip()[:1500]
    return s


def get(db=None) -> dict:
    own = db is None
    db = db or Session()
    try:
        row = db.query(AppSetting).filter(AppSetting.key == KEY).first()
        try:
            stored = json.loads(row.value_json) if row else {}
        except ValueError:
            stored = {}
        return normalize(stored)
    finally:
        if own:
            db.close()


# ── title + description ───────────────────────────────────

def _hook_line(sections_json: str | None, script: str) -> str:
    try:
        hook = (json.loads(sections_json or "{}") or {}).get("hook") or ""
    except ValueError:
        hook = ""
    line = (hook or script or "").strip().split("\n")[0].strip()
    return re.sub(r"\.$", "", line)   # titles read better without a final full stop


def build(reel_name: str, script: str, sections_json: str | None, topic_tags: list[str],
          settings: dict | None = None, limit: int = 100, series: dict | None = None) -> tuple[str, str]:
    s = settings or normalize({})
    name = reel_name.replace("_", " ").strip().title()
    base = _hook_line(sections_json, script) if s["title_source"] == "hook" else name
    base = base or name
    if series:
        from .series import format_title
        base = format_title(series.get("title_format"), series["name"], series.get("n"), base)

    all_tags = []
    for t in s["brand_hashtags"] + topic_tags + s["extra_hashtags"]:
        if t not in all_tags:
            all_tags.append(t)

    title_tags = [t for t in s["brand_hashtags"] + topic_tags if t][: s["title_hashtags"]]
    title_tags = list(dict.fromkeys(title_tags))
    suffix = "".join(f" #{t}" for t in title_tags)
    if len(base) + len(suffix) > limit:
        room = max(10, limit - len(suffix) - 1)
        base = base[:room].rsplit(" ", 1)[0] + "…" if len(base) > room else base
    title = (base + suffix)[:limit]

    parts = []
    if s["description_intro"]:
        parts.append(s["description_intro"])
    if s["include_script"]:
        parts.append(script[:500])
    if s["cta_line"]:
        parts.append(s["cta_line"])
    if s["description_footer"]:
        parts.append(s["description_footer"])
    parts.append(" ".join(f"#{t}" for t in all_tags))
    return title, "\n\n".join(p for p in parts if p)


# ── API ───────────────────────────────────────────────────

async def _body(request: Request) -> dict:
    try:
        data = await request.json()
    except ValueError:
        raise HTTPException(400, "Send JSON.")
    if not isinstance(data, dict):
        raise HTTPException(400, "Send a JSON object.")
    return data


@router.get("/channel/settings")
def read_settings():
    return {"settings": get(), "defaults": defaults()}


@router.put("/channel/settings")
async def save_settings(request: Request):
    data = await _body(request)
    s = normalize(data)
    db = Session()
    try:
        row = db.query(AppSetting).filter(AppSetting.key == KEY).first()
        if not row:
            row = AppSetting(key=KEY)
            db.add(row)
        row.value_json = json.dumps(s)
        row.updated_at = datetime.utcnow()
        db.commit()
        return {"settings": s}
    finally:
        db.close()


@router.post("/channel/preview")
async def preview(request: Request):
    """Title + description for a reel, with the settings sent (unsaved) or the saved ones."""
    from .uploader import extract_tags_from_script
    data = await _body(request)
    s = normalize(data["settings"]) if isinstance(data.get("settings"), dict) else get()
    db = Session()
    from . import series as series_mod
    try:
        q = db.query(ReelJob)
        job = (q.filter(ReelJob.id == int(data["job_id"])).first() if data.get("job_id")
               else q.order_by(ReelJob.id.desc()).first())
        si = series_mod.info(db, job) if job else None
        if si and not si["n"]:
            si["n"] = db.query(Series).filter(Series.id == job.series_id).first().start_at
    finally:
        db.close()
    if not job:
        raise HTTPException(404, "Queue a reel first to see a preview.")
    title, desc = build(job.reel_name, job.script, job.sections_json,
                        extract_tags_from_script(job.script), s, series=si)
    return {"job_id": job.id, "reel_name": job.reel_name, "title": title, "description": desc}


# ── Channel pulse (YouTube Data API, read-only) ──────────

_cache: dict = {"at": 0.0, "data": None}
CACHE_SECONDS = 1800


def _duration_s(iso: str) -> int:
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s


def _fetch_pulse(n: int = 50) -> dict:
    from googleapiclient.discovery import build as yt_build
    from .uploader import _get_credentials
    yt = yt_build("youtube", "v3", credentials=_get_credentials())
    ch = yt.channels().list(part="snippet,statistics,contentDetails", mine=True).execute()
    if not ch.get("items"):
        raise RuntimeError("No channel found for this YouTube login.")
    c = ch["items"][0]
    stats = c.get("statistics", {})
    uploads = c["contentDetails"]["relatedPlaylists"]["uploads"]
    items = yt.playlistItems().list(part="contentDetails", playlistId=uploads,
                                    maxResults=min(n, 50)).execute().get("items", [])
    ids = [i["contentDetails"]["videoId"] for i in items]
    videos = []
    if ids:
        vr = yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids)).execute()
        for v in vr.get("items", []):
            st = v.get("statistics", {})
            videos.append({
                "id": v["id"],
                "title": v["snippet"]["title"],
                "published_at": v["snippet"]["publishedAt"],
                "seconds": _duration_s(v["contentDetails"].get("duration")),
                "views": int(st.get("viewCount", 0)),
                "likes": int(st.get("likeCount", 0)) if "likeCount" in st else None,
                "comments": int(st.get("commentCount", 0)) if "commentCount" in st else None,
            })
    return {
        "channel": {
            "title": c["snippet"]["title"],
            "subscribers": None if stats.get("hiddenSubscriberCount") else int(stats.get("subscriberCount", 0)),
            "views": int(stats.get("viewCount", 0)),
            "videos": int(stats.get("videoCount", 0)),
        },
        "videos": videos,
    }


def summarize(videos: list[dict]) -> dict:
    """Medians and the best publishing hours (UTC) over the recent uploads."""
    if not videos:
        return {"median_views": 0, "median_likes_per_1k": None, "by_hour_utc": []}
    views = [v["views"] for v in videos]
    lp = [1000 * v["likes"] / v["views"] for v in videos if v.get("likes") is not None and v["views"] > 0]
    hours: dict[int, list] = {}
    for v in videos:
        try:
            h = datetime.fromisoformat(v["published_at"].replace("Z", "+00:00")).hour
        except ValueError:
            continue
        hours.setdefault(h, []).append(v["views"])
    by_hour = sorted(({"hour": h, "uploads": len(x), "median_views": int(statistics.median(x))}
                      for h, x in hours.items()), key=lambda r: -r["median_views"])
    return {
        "median_views": int(statistics.median(views)),
        "median_likes_per_1k": round(statistics.median(lp), 1) if lp else None,
        "by_hour_utc": by_hour,
    }


@router.get("/channel/pulse")
def pulse(refresh: bool = False):
    now = time.time()
    if refresh or not _cache["data"] or now - _cache["at"] > CACHE_SECONDS:
        try:
            _cache["data"] = _fetch_pulse()
            _cache["at"] = now
        except Exception as e:
            log.warning(f"[channel] pulse failed: {e}")
            if not _cache["data"]:
                raise HTTPException(502, f"Couldn't read the channel from YouTube: {e}")
    data = _cache["data"]
    db = Session()
    try:
        ours = {}
        for j in db.query(ReelJob).filter(ReelJob.yt_video_id != None).all():
            try:
                meta = json.loads(j.render_meta or "{}")
            except ValueError:
                meta = {}
            ours[j.yt_video_id] = {"job_id": j.id, "category": j.category,
                                   "template": meta.get("template_name")}
    finally:
        db.close()
    videos = [{**v, **({"reelforge": ours[v["id"]]} if v["id"] in ours else {})} for v in data["videos"]]
    return {**data, "videos": videos, "summary": summarize(videos),
            "fetched_at": datetime.utcfromtimestamp(_cache["at"]).isoformat() + "Z"}
