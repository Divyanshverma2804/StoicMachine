"""
digest.py — the weekly digest: what worked on the channel this week and what to do next.

Built every week at a set day and time (default Sunday 09:00 in PUBLISH_TZ_OFFSET, i.e. IST),
saved, and pushed to the phone. Opening the notification shows it in the portal.

    GET  /digest/latest        newest digest + list of past ones + settings
    GET  /digest/settings      {enabled, day, time}
    PUT  /digest/settings      save
    POST /digest/run           build one now (?notify=1 also sends the push)
    GET  /digest/{id}          one past digest

Stats come from YouTube (the same read as Channel pulse). If YouTube can't be reached,
the digest uses the view counts already stored on each reel.
"""
import json
import logging
import os
import statistics
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request

from .auth import require_auth
from .models import Session, AppSetting, Digest, ReelJob, ReelTemplate, Series, JobStatus
from . import notifier

log = logging.getLogger("digest")
router = APIRouter(dependencies=[Depends(require_auth)])

KEY = "digest"
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
KEEP = 26                 # digests kept (half a year)
YOUNG_HOURS = 48          # reels younger than this are still collecting views
MIN_COMPARE = 5           # uploads needed before a template / topic comparison counts
LOOKBACK_DAYS = 30        # window for template / topic / series comparisons


# ── Time helpers ──────────────────────────────────────────

def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _tz_offset() -> timedelta:
    raw = os.environ.get("PUBLISH_TZ_OFFSET", "+05:30")
    sign = -1 if raw.startswith("-") else 1
    hh, _, mm = raw.lstrip("+-").partition(":")
    try:
        return sign * timedelta(hours=int(hh or 0), minutes=int(mm or 0))
    except ValueError:
        return timedelta(hours=5, minutes=30)


def _slots() -> list[tuple[int, int]]:
    out = []
    for s in os.environ.get("PUBLISH_SLOTS", "09:00,13:00,18:00,21:00").split(","):
        try:
            hh, mm = (int(x) for x in s.strip().split(":"))
            out.append((hh, mm))
        except ValueError:
            continue
    return sorted(out) or [(18, 0)]


def _et_offset(at_utc: datetime) -> timedelta:
    """US Eastern offset for a UTC moment (handles daylight saving when tzdata exists)."""
    try:
        from zoneinfo import ZoneInfo
        return at_utc.replace(tzinfo=timezone.utc).astimezone(ZoneInfo("America/New_York")).utcoffset()
    except Exception:
        return timedelta(hours=-5)


def _hour_label(hour_utc: int, now: datetime) -> dict:
    base = datetime(now.year, now.month, now.day, hour_utc)
    local = base + _tz_offset()
    et = base + _et_offset(base)
    h12 = et.hour % 12 or 12
    return {"hour_utc": hour_utc, "local": local.strftime("%H:%M"),
            "et": f"{h12}:{et.minute:02d} {'am' if et.hour < 12 else 'pm'}"}


def _parse_iso(s) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(timezone.utc).replace(tzinfo=None)
    except ValueError:
        return None


def _median(xs):
    return int(statistics.median(xs)) if xs else None


def _lp1k(v) -> float | None:
    if v.get("likes") is None or not v.get("views"):
        return None
    return round(1000 * v["likes"] / v["views"], 1)


# ── Settings ──────────────────────────────────────────────

def defaults() -> dict:
    return {"enabled": True, "day": "sun", "time": "09:00"}


def normalize(data: dict) -> dict:
    out = defaults()
    if "enabled" in data:
        out["enabled"] = bool(data["enabled"])
    day = str(data.get("day", out["day"])).lower()[:3]
    out["day"] = day if day in DAYS else "sun"
    t = str(data.get("time", out["time"])).strip()
    try:
        hh, mm = (int(x) for x in t.split(":"))
        if not (0 <= hh < 24 and 0 <= mm < 60):
            raise ValueError
        out["time"] = f"{hh:02d}:{mm:02d}"
    except ValueError:
        raise HTTPException(400, "Time must look like 09:00.")
    return out


def get_settings(db=None) -> dict:
    own = db is None
    db = db or Session()
    try:
        row = db.query(AppSetting).filter(AppSetting.key == KEY).first()
        if not row:
            return defaults()
        try:
            return {**defaults(), **json.loads(row.value_json or "{}")}
        except ValueError:
            return defaults()
    finally:
        if own:
            db.close()


def last_due(settings: dict, now: datetime) -> datetime:
    """The most recent scheduled moment (naive UTC) at or before `now`."""
    off = _tz_offset()
    local_now = now + off
    hh, mm = (int(x) for x in settings["time"].split(":"))
    want = DAYS.index(settings["day"])
    back = (local_now.weekday() - want) % 7
    d = (local_now - timedelta(days=back)).date()
    moment = datetime(d.year, d.month, d.day, hh, mm)
    if moment > local_now:
        moment -= timedelta(days=7)
    return moment - off


# ── Gathering ─────────────────────────────────────────────

def _videos(db) -> tuple[list[dict], dict | None, str]:
    """Recent uploads with stats: [{id,title,published,views,likes,comments,job}], channel, source."""
    jobs = {j.yt_video_id: j for j in db.query(ReelJob).filter(ReelJob.yt_video_id != None).all()}
    try:
        from . import channel as channel_mod
        data = channel_mod.pulse(refresh=True)
        vids = []
        for v in data["videos"]:
            vids.append({"id": v["id"], "title": v["title"], "published": _parse_iso(v["published_at"]),
                         "views": v["views"], "likes": v.get("likes"), "comments": v.get("comments"),
                         "job": jobs.get(v["id"])})
        return vids, data.get("channel"), "youtube"
    except Exception as e:
        log.warning(f"[digest] YouTube read failed, using stored stats: {e}")
    vids = []
    for vid, j in jobs.items():
        if j.status != JobStatus.done:
            continue
        vids.append({"id": vid, "title": j.reel_name, "published": j.upload_time or j.updated_at,
                     "views": j.views or 0, "likes": j.likes, "comments": j.comments, "job": j})
    return vids, None, "stored"


def _job_info(db, j: ReelJob | None, templates: dict, series: dict) -> dict:
    if not j:
        return {}
    try:
        meta = json.loads(j.render_meta or "{}")
    except ValueError:
        meta = {}
    tname = meta.get("template_name") or (templates.get(j.template_id) if j.template_id else None)
    s = series.get(j.series_id)
    return {"job_id": j.id, "category": j.category or "uncategorized", "template": tname or "Default",
            "series": f"{s} No. {j.series_no}" if s and j.series_no else s}


def _row(v: dict, info: dict, now: datetime) -> dict:
    age_h = (now - v["published"]).total_seconds() / 3600 if v.get("published") else None
    return {"video_id": v["id"], "title": v["title"], "views": v["views"], "likes": v.get("likes"),
            "comments": v.get("comments"), "likes_per_1k": _lp1k(v),
            "published_at": v["published"].isoformat() + "Z" if v.get("published") else None,
            "young": age_h is not None and age_h < YOUNG_HOURS, **info}


def _group(rows: list[dict], key: str) -> list[dict]:
    groups: dict[str, list] = {}
    for r in rows:
        k = r.get(key)
        if k:
            groups.setdefault(k, []).append(r)
    out = []
    for k, rs in groups.items():
        lp = [r["likes_per_1k"] for r in rs if r.get("likes_per_1k") is not None and r["views"] >= 100]
        out.append({"name": k, "uploads": len(rs), "median_views": _median([r["views"] for r in rs]),
                    "likes_per_1k": round(statistics.median(lp), 1) if lp else None,
                    "enough": len(rs) >= MIN_COMPARE})
    return sorted(out, key=lambda g: (-(g["median_views"] or 0)))


def build(db, now: datetime | None = None) -> dict:
    now = now or _utcnow()
    start = now - timedelta(days=7)
    templates = {t.id: t.name for t in db.query(ReelTemplate).all()}
    default_t = next((t.name for t in db.query(ReelTemplate).filter(ReelTemplate.is_default == True)), "Default")
    series = {s.id: s.name for s in db.query(Series).all()}
    series_plain = {}
    vids, chan, source = _videos(db)

    rows = []
    for v in vids:
        info = _job_info(db, v["job"], templates, series)
        r = _row(v, info, now)
        if v["job"] and v["job"].series_id in series:
            series_plain[r["video_id"]] = series[v["job"].series_id]
        rows.append(r)
    dated = [r for r in rows if r["published_at"]]

    def published(r):
        return _parse_iso(r["published_at"])

    week = [r for r in dated if published(r) >= start]
    before = [r for r in dated if start - timedelta(days=28) <= published(r) < start]
    recent = [r for r in dated if published(r) >= now - timedelta(days=LOOKBACK_DAYS)]

    ranked = sorted(week, key=lambda r: -r["views"])
    top = ranked[:3]
    grown = [r for r in ranked if not r["young"] and r not in top]
    bottom = sorted(grown, key=lambda r: r["views"])[:3] if len(week) >= 4 else []
    loved = sorted([r for r in week if r.get("likes_per_1k") is not None and r["views"] >= 300],
                   key=lambda r: -r["likes_per_1k"])[:1]

    # Channel totals vs the last digest
    prev = db.query(Digest).order_by(Digest.created_at.desc()).first()
    prev_chan = {}
    if prev:
        try:
            prev_chan = json.loads(prev.data_json).get("channel") or {}
        except ValueError:
            prev_chan = {}
    channel = None
    if chan:
        channel = {**chan,
                   "subs_delta": (chan["subscribers"] - prev_chan["subscribers"])
                   if chan.get("subscribers") is not None and prev_chan.get("subscribers") is not None else None,
                   "views_delta": (chan["views"] - prev_chan["views"]) if prev_chan.get("views") is not None else None}

    # Best upload hours over the recent uploads (2+ uploads at that hour)
    hours: dict[int, list] = {}
    for r in dated:
        if not r["young"]:
            hours.setdefault(published(r).hour, []).append(r["views"])
    best_hours = sorted(({**_hour_label(h, now), "uploads": len(x), "median_views": _median(x)}
                         for h, x in hours.items() if len(x) >= 2), key=lambda h: -h["median_views"])[:3]

    # Comparisons over the last 30 days (our reels only)
    ours = [r for r in recent if r.get("job_id")]
    for r in ours:
        r["series_name"] = series_plain.get(r["video_id"])
    by_template = _group(ours, "template")
    by_topic = _group(ours, "category")
    by_series = _group(ours, "series_name")
    for r in ours:
        r.pop("series_name", None)

    # Queue health for the coming week
    slots_7d = 7 * len(_slots())
    upcoming = db.query(ReelJob).filter(
        ReelJob.upload_time != None, ReelJob.upload_time >= now, ReelJob.upload_time < now + timedelta(days=7),
        ReelJob.status.in_([JobStatus.pending, JobStatus.rendering, JobStatus.rendered, JobStatus.uploading]),
    ).count()
    open_jobs = db.query(ReelJob).filter(ReelJob.status.in_(
        [JobStatus.pending, JobStatus.rendering, JobStatus.rendered])).all()
    groups: dict[str, list] = {}
    for j in open_jobs:
        if j.ab_group:
            groups.setdefault(j.ab_group, []).append(j)
    groups = {g: js for g, js in groups.items() if len(js) > 1}           # still waiting for a winner
    to_pick = sum(1 for js in groups.values() if all(j.status == JobStatus.rendered for j in js))
    solo = [j for j in open_jobs if j.ab_group not in groups]
    to_review = sum(1 for j in solo if j.needs_review)
    unscheduled = sum(1 for j in solo if not j.needs_review and j.upload_time is None) + len(groups)
    failed = db.query(ReelJob).filter(ReelJob.status == JobStatus.failed).count()
    queue = {"scheduled_7d": upcoming, "slots_7d": slots_7d, "to_review": to_review, "to_pick": to_pick,
             "unscheduled": unscheduled, "failed": failed}

    week_median = _median([r["views"] for r in week if not r["young"]] or [r["views"] for r in week])
    prev_median = _median([r["views"] for r in before])
    data = {
        "created_at": now.isoformat() + "Z",
        "period": {"start": start.isoformat() + "Z", "end": now.isoformat() + "Z"},
        "source": source,
        "channel": channel,
        "week": {"uploads": len(week), "median_views": week_median, "prev_median_views": prev_median,
                 "change_pct": round(100 * (week_median - prev_median) / prev_median)
                 if week_median is not None and prev_median else None,
                 "new_views": sum(r["views"] for r in week)},
        "top": top, "bottom": bottom, "loved": loved,
        "templates": by_template, "default_template": default_t,
        "topics": by_topic, "series": by_series,
        "best_hours": best_hours, "slots_local": [f"{h:02d}:{m:02d}" for h, m in _slots()],
        "queue": queue,
        "viewers": _viewers(db, start),
        "autopilot_on": _autopilot_on(),
    }
    data["actions"] = actions(data)
    data["headline"] = headline(data)
    return data


def _viewers(db, since: datetime) -> dict:
    """Viewer questions / struggles / requests that came in this week (audience.py)."""
    try:
        from .audience import open_needs
        rows = open_needs(db, limit=200, since=since)
        return {"new": len(rows), "top": [{"kind": c.kind, "text": c.text[:240], "likes": c.likes,
                                            "video_title": c.video_title} for c in rows[:3]]}
    except Exception:
        return {"new": 0, "top": []}


def _autopilot_on() -> bool:
    try:
        from .autopilot import is_active
        return bool(is_active())
    except Exception:
        return False


# ── What to do next ───────────────────────────────────────

def _fmt(n) -> str:
    if n is None:
        return "-"
    return f"{n / 1000:.1f}k" if n >= 10000 else f"{n:,}"


def actions(d: dict) -> list[dict]:
    """Plain next steps, most useful first. Each: {text, view} (view = portal screen to open)."""
    out = []
    q = d["queue"]
    if q["to_review"]:
        out.append({"text": f"{q['to_review']} reel{'s' if q['to_review'] > 1 else ''} waiting for your review.",
                    "view": "review"})
    v = d.get("viewers") or {}
    if v.get("new"):
        out.append({"text": f"{v['new']} new viewer comment{'s' if v['new'] > 1 else ''} with a question, "
                            f"struggle or request. Turn them into reel ideas on Audience.", "view": "audience"})
    if q.get("to_pick"):
        out.append({"text": f"{q['to_pick']} A/B pair{'s' if q['to_pick'] > 1 else ''} ready: "
                            f"watch both versions and keep the better one.", "view": "review"})
    if q["failed"]:
        out.append({"text": f"{q['failed']} reel{'s' if q['failed'] > 1 else ''} failed. Retry or delete in Queue.",
                    "view": "queue"})
    gap = q["slots_7d"] - q["scheduled_7d"]
    if gap > 0:
        more = max(0, gap - q["unscheduled"] - q["to_review"])
        tail = f" Write {more} more script{'s' if more != 1 else ''}." if more else " Approve what's waiting."
        if gap > 2 and more and not d.get("autopilot_on"):
            tail += " Or turn on autopilot."
        out.append({"text": f"Only {q['scheduled_7d']} of {q['slots_7d']} upload slots this week are filled.{tail}",
                    "view": "new" if more else "queue"})

    if d["top"]:
        t = d["top"][0]
        out.append({"text": f"Best this week: \"{t['title']}\" ({_fmt(t['views'])} views). "
                            f"Write a follow-up with the same hook style.", "view": "new"})

    temps = [t for t in d["templates"] if t["enough"]]
    default = next((t for t in d["templates"] if t["name"] == d["default_template"]), None)
    if temps:
        best = temps[0]
        if default and default["enough"] and best["name"] != default["name"] \
                and best["median_views"] >= 1.2 * (default["median_views"] or 0):
            out.append({"text": f"{best['name']} beats {default['name']}, your default "
                                f"({_fmt(best['median_views'])} vs {_fmt(default['median_views'])} median views). "
                                f"Make it the default on Templates.", "view": "templates"})
    elif len(d["templates"]) > 1:
        out.append({"text": f"Templates need {MIN_COMPARE}+ uploads each before comparing. Keep making A/B versions.",
                    "view": "templates"})

    topics = [t for t in d["topics"] if t["uploads"] >= 3]
    if len(topics) >= 2 and topics[0]["median_views"] and topics[-1]["median_views"] is not None \
            and topics[0]["median_views"] >= 1.5 * max(topics[-1]["median_views"], 1):
        out.append({"text": f"'{topics[0]['name']}' reels do best ({_fmt(topics[0]['median_views'])} median). "
                            f"'{topics[-1]['name']}' is weakest ({_fmt(topics[-1]['median_views'])}). "
                            f"Lean into {topics[0]['name']}.", "view": "new"})

    if d["best_hours"]:
        h = d["best_hours"][0]
        if h["local"] not in d["slots_local"]:
            out.append({"text": f"Your best upload hour is {h['local']} IST ({h['et']} ET, "
                                f"{_fmt(h['median_views'])} median over {h['uploads']}). "
                                f"Consider adding it to PUBLISH_SLOTS.", "view": "channel"})

    if d["loved"]:
        l = d["loved"][0]
        if not d["top"] or l["video_id"] != d["top"][0]["video_id"]:
            out.append({"text": f"\"{l['title']}\" got the most likes per view ({l['likes_per_1k']} per 1k). "
                                f"Viewers connected with it: reuse its idea.", "view": "channel"})
    return out


def headline(d: dict) -> str:
    w = d["week"]
    if not w["uploads"]:
        return "No uploads this week"
    parts = [f"{w['uploads']} upload{'s' if w['uploads'] != 1 else ''}",
             f"median {_fmt(w['median_views'])} views"]
    if w["change_pct"] is not None:
        parts.append(f"{'+' if w['change_pct'] >= 0 else ''}{w['change_pct']}% vs before")
    return " · ".join(parts)


def push_text(d: dict) -> tuple[str, str]:
    title = f"Weekly digest: {d['headline']}"
    lines = []
    c = d.get("channel") or {}
    if c.get("subs_delta") is not None:
        lines.append(f"{'+' if c['subs_delta'] >= 0 else ''}{c['subs_delta']} subscribers")
    if d["top"]:
        lines.append(f"Top: {d['top'][0]['title']} ({_fmt(d['top'][0]['views'])})")
    if d["actions"]:
        lines.append(f"Next: {d['actions'][0]['text']}")
    return title, "\n".join(lines) or "Tap to see what worked."


# ── Saving + the scheduled tick ───────────────────────────

def make(db, notify: bool, now: datetime | None = None) -> Digest:
    data = build(db, now)
    row = Digest(created_at=now or _utcnow(), data_json=json.dumps(data))
    db.add(row)
    db.commit()
    old = db.query(Digest).order_by(Digest.created_at.desc()).offset(KEEP).all()
    for o in old:
        db.delete(o)
    db.commit()
    if notify:
        title, body = push_text(data)
        notifier.notify(title, body, tags="bar_chart", priority=3,
                        click=f"/?view=digest&id={row.id}", tag="weekly-digest")
    log.info(f"[digest] #{row.id}: {data['headline']}")
    return row


def digest_tick():
    """Runs every 15 min; builds the week's digest once its time has come."""
    db = Session()
    try:
        s = get_settings(db)
        if not s.get("enabled"):
            return
        now = _utcnow()
        due = last_due(s, now)
        if now - due > timedelta(days=2):     # server was down for a long time: wait for next week
            return
        last = db.query(Digest).order_by(Digest.created_at.desc()).first()
        if last and last.created_at >= due:
            return
        make(db, notify=True, now=now)
    except Exception as e:
        log.error(f"[digest] tick failed: {e}")
    finally:
        db.close()


# ── API ───────────────────────────────────────────────────

def _out(row: Digest) -> dict:
    try:
        data = json.loads(row.data_json or "{}")
    except ValueError:
        data = {}
    return {"id": row.id, **data}


@router.get("/digest/latest")
def latest():
    db = Session()
    try:
        rows = db.query(Digest).order_by(Digest.created_at.desc()).all()
        s = get_settings(db)
        nxt = last_due(s, _utcnow()) + timedelta(days=7)
        history = []
        for r in rows:
            try:
                h = json.loads(r.data_json).get("headline", "")
            except ValueError:
                h = ""
            history.append({"id": r.id, "created_at": r.created_at.isoformat() + "Z", "headline": h})
        return {"digest": _out(rows[0]) if rows else None, "history": history,
                "settings": s, "next_at": nxt.isoformat() + "Z" if s.get("enabled") else None}
    finally:
        db.close()


@router.get("/digest/settings")
def read_settings():
    return {"settings": get_settings(), "defaults": defaults(), "days": DAYS}


@router.put("/digest/settings")
async def save_settings(request: Request):
    try:
        data = await request.json()
    except ValueError:
        raise HTTPException(400, "Send JSON.")
    if not isinstance(data, dict):
        raise HTTPException(400, "Send a JSON object.")
    clean = normalize({**get_settings(), **data})
    db = Session()
    try:
        row = db.query(AppSetting).filter(AppSetting.key == KEY).first()
        if not row:
            row = AppSetting(key=KEY)
            db.add(row)
        row.value_json = json.dumps(clean)
        db.commit()
        return {"settings": clean}
    finally:
        db.close()


@router.post("/digest/run")
def run_now(notify: bool = False):
    db = Session()
    try:
        return _out(make(db, notify=notify))
    finally:
        db.close()


@router.get("/digest/{digest_id}")
def one(digest_id: int):
    db = Session()
    try:
        row = db.query(Digest).filter(Digest.id == digest_id).first()
        if not row:
            raise HTTPException(404, "Digest not found.")
        return _out(row)
    finally:
        db.close()
