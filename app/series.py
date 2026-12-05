"""
series.py — recurring, numbered formats ("The Silenor Code No. 12").

A reel joins a series from content.md (`# Series: The Silenor Code`), from the
series picker on New, or from autopilot. Its number is given when it renders
(versions of one script share it), so rejected drafts don't use up numbers.

    GET    /series            list with counts
    POST   /series            create
    PUT    /series/{id}       edit
    DELETE /series/{id}       delete (reels keep their number, lose the link)
"""
import logging
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func

from .auth import require_auth
from .models import Session, Series, ReelJob, JobStatus

log = logging.getLogger("series")
router = APIRouter(dependencies=[Depends(require_auth)])

DEFAULT_FORMAT = "{series} No. {n}: {hook}"

# Suggested to start with (see GROWTH_PLAN.md)
SUGGESTED = [
    {"name": "The Silenor Code", "label": "THE SILENOR CODE",
     "about": "One rule of the Silenor way of living per reel: a short, quotable standard for discipline in "
              "silence (speak less, keep your word, protect your attention). The punch line IS the rule."},
    {"name": "Quiet Rules", "label": "QUIET RULES",
     "about": "Practical rules for a calm, focused day: phone, mornings, work, rest. Concrete actions, "
              "not ideas. The punch line is the rule in five words or fewer."},
    {"name": "Silent Signals", "label": "SILENT SIGNALS",
     "about": "What calm, self-respecting people do differently, the small signals others notice. "
              "Each reel names one signal and why it commands respect without words."},
]


def clean_name(name) -> str:
    return " ".join(str(name or "").split())[:80]


def get_or_create(db, name: str) -> Series | None:
    name = clean_name(name)
    if not name:
        return None
    s = db.query(Series).filter(func.lower(Series.name) == name.lower()).first()
    if s:
        return s
    suggested = next((x for x in SUGGESTED if x["name"].lower() == name.lower()), {})
    s = Series(name=suggested.get("name", name), about=suggested.get("about", ""),
               label=suggested.get("label", name.upper()), title_format=DEFAULT_FORMAT)
    db.add(s)
    db.flush()
    log.info(f"[series] created '{s.name}'")
    return s


def assign_number(db, job: ReelJob) -> int | None:
    """Give a job its number in the series (once). Versions of one script share it."""
    if not job.series_id:
        return None
    if job.series_no:
        return job.series_no
    if job.ab_group:
        sib = (db.query(ReelJob).filter(ReelJob.ab_group == job.ab_group, ReelJob.series_no != None)
               .first())
        if sib:
            job.series_no = sib.series_no
            return job.series_no
    s = db.query(Series).filter(Series.id == job.series_id).first()
    if not s:
        return None
    top = (db.query(func.max(ReelJob.series_no)).filter(ReelJob.series_id == s.id).scalar() or 0)
    job.series_no = max(top + 1, s.start_at or 1)
    return job.series_no


def info(db, job: ReelJob) -> dict | None:
    """{name, n, label, title_format} for titles and the on-screen tag, or None."""
    if not job.series_id:
        return None
    s = db.query(Series).filter(Series.id == job.series_id).first()
    if not s:
        return None
    return {"name": s.name, "n": job.series_no, "label": s.label or "",
            "title_format": s.title_format or DEFAULT_FORMAT}


def format_title(fmt: str, series: str, n: int | None, hook: str) -> str:
    out = (fmt or DEFAULT_FORMAT).replace("{series}", series).replace("{hook}", hook)
    out = out.replace("{n}", str(n) if n else "")
    out = re.sub(r"\s*(No\.|#)\s*(?=:|$)", "", out)   # no number yet: drop the dangling "No."
    return re.sub(r"\s+", " ", out).strip(" :")


def label_text(si: dict | None) -> str:
    if not si or not si.get("label"):
        return ""
    return f"{si['label']} · No. {si['n']}" if si.get("n") else si["label"]


# ── API ───────────────────────────────────────────────────

async def _body(request: Request) -> dict:
    try:
        data = await request.json()
    except ValueError:
        raise HTTPException(400, "Send JSON.")
    if not isinstance(data, dict):
        raise HTTPException(400, "Send a JSON object.")
    return data


def _apply(s: Series, data: dict, db):
    if "name" in data:
        name = clean_name(data["name"])
        if not name:
            raise HTTPException(400, "Give the series a name.")
        clash = db.query(Series).filter(func.lower(Series.name) == name.lower(), Series.id != (s.id or 0)).first()
        if clash:
            raise HTTPException(409, f"A series called '{name}' already exists.")
        s.name = name
    if "about" in data:
        s.about = str(data["about"] or "")[:1000]
    if "label" in data:
        s.label = str(data["label"] or "").strip()[:60]
    if "title_format" in data:
        fmt = str(data["title_format"] or "").strip()[:120] or DEFAULT_FORMAT
        if "{hook}" not in fmt and "{series}" not in fmt:
            raise HTTPException(400, "The title format needs {series} or {hook}.")
        s.title_format = fmt
    if "start_at" in data:
        try:
            s.start_at = max(1, min(100000, int(data["start_at"])))
        except (TypeError, ValueError):
            raise HTTPException(400, "start_at must be a number.")
    for k in ("autopilot", "active"):
        if k in data:
            setattr(s, k, bool(data[k]))


@router.get("/series")
def list_series():
    db = Session()
    try:
        counts = dict(db.query(ReelJob.series_id, func.count(ReelJob.id))
                      .filter(ReelJob.series_id != None).group_by(ReelJob.series_id).all())
        done = dict(db.query(ReelJob.series_id, func.count(ReelJob.id))
                    .filter(ReelJob.series_id != None, ReelJob.status == JobStatus.done)
                    .group_by(ReelJob.series_id).all())
        top = dict(db.query(ReelJob.series_id, func.max(ReelJob.series_no))
                   .filter(ReelJob.series_id != None).group_by(ReelJob.series_id).all())
        views = {}
        for sid, v in db.query(ReelJob.series_id, ReelJob.views).filter(
                ReelJob.series_id != None, ReelJob.status == JobStatus.done).all():
            views.setdefault(sid, []).append(v or 0)
        rows = db.query(Series).order_by(Series.active.desc(), Series.name).all()
        have = {s.name.lower() for s in rows}
        return {
            "series": [{**s.as_dict(), "reels": counts.get(s.id, 0), "uploaded": done.get(s.id, 0),
                        "next_no": max((top.get(s.id) or 0) + 1, s.start_at or 1),
                        "median_views": sorted(views[s.id])[len(views[s.id]) // 2] if views.get(s.id) else None}
                       for s in rows],
            "suggested": [x for x in SUGGESTED if x["name"].lower() not in have],
        }
    finally:
        db.close()


@router.post("/series")
async def create_series(request: Request):
    data = await _body(request)
    db = Session()
    try:
        s = Series(title_format=DEFAULT_FORMAT, start_at=1, autopilot=True, active=True)
        sug = next((x for x in SUGGESTED if x["name"].lower() == clean_name(data.get("name")).lower()), None)
        if sug:
            data = {**sug, **{k: v for k, v in data.items() if v not in (None, "")}}
        if "label" not in data:
            data["label"] = clean_name(data.get("name")).upper()
        _apply(s, {"name": data.get("name"), **data}, db)
        db.add(s)
        db.commit()
        return s.as_dict()
    finally:
        db.close()


@router.put("/series/{series_id}")
async def update_series(series_id: int, request: Request):
    data = await _body(request)
    db = Session()
    try:
        s = db.query(Series).filter(Series.id == series_id).first()
        if not s:
            raise HTTPException(404, "Series not found.")
        _apply(s, data, db)
        db.commit()
        return s.as_dict()
    finally:
        db.close()


@router.delete("/series/{series_id}")
def delete_series(series_id: int):
    db = Session()
    try:
        s = db.query(Series).filter(Series.id == series_id).first()
        if not s:
            raise HTTPException(404, "Series not found.")
        moved = db.query(ReelJob).filter(ReelJob.series_id == s.id).update({ReelJob.series_id: None})
        db.delete(s)
        db.commit()
        return {"ok": True, "reels_unlinked": moved}
    finally:
        db.close()
