"""
audience.py — what viewers say: comments from our best videos, sorted into questions,
struggles and requests, then turned into reel ideas.

Comments are read with the same read-only YouTube access as Channel pulse
(commentThreads.list, 1 quota unit per video). Only the comment text and its
numbers are stored, never who wrote it.

    GET  /audience                 comments (filter ?kind= &status=), counts, ideas
    POST /audience/fetch           read new comments now
    POST /audience/ideas           group the open comments into reel ideas (needs GROQ_API_KEY)
    PUT  /audience/comments/{id}   {"status": "new" | "used" | "hidden"}
    POST /audience/write           autopilot writes one reel for an idea (needs autopilot)
    POST /audience/draft           save an idea to the Diary
"""
import json
import logging
import re
import threading
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request

from .auth import require_auth
from .models import Session, AppSetting, ReelJob, ReelDraft, ViewerComment

log = logging.getLogger("audience")
router = APIRouter(dependencies=[Depends(require_auth)])

IDEAS_KEY = "audience_ideas"
STATE_KEY = "audience_state"
MAX_VIDEOS = 15          # videos read per fetch (most-commented first)
PER_VIDEO = 50           # top-level comments per video (by relevance)
USEFUL = ("question", "struggle", "request")
KINDS = ["question", "struggle", "request", "resonance", "other", "spam"]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ── Sorting comments ──────────────────────────────────────

_SPAM = re.compile(r"https?://|www\.|\bsub(scribe)? (to|2) (me|my)\b|\bcheck (out )?my (channel|page)\b|"
                   r"\bwhats?app\b|\btelegram\b|\bcrypto\b|\bpromo\b", re.I)
_REQUEST = re.compile(r"\b(make|do|post|upload|need) (a|another|more|one|the next)? ?(video|reel|short|part)s?\b|"
                      r"\bpart ?(2|two|ii)\b|\bmore (of )?(this|these|videos|content)\b|\bplease (make|do|talk)\b|"
                      r"\bcan you (make|do|talk|explain|cover)\b|\btalk about\b|\bnext video\b", re.I)
_STRUGGLE = re.compile(r"\bi (can'?t|cannot|struggle|keep|always|never|feel|get|am|'m) |\bi'?m (so |always )?"
                       r"(stuck|lost|lazy|tired|addicted|anxious|scared|broke|alone|lonely|overthinking)\b|"
                       r"\b(procrastinat|overthink|addict|distract|lazy|no motivation|burn(ed|t)? out|"
                       r"hard for me|help me|my problem|depress|anxiety|lonely)", re.I)
_QUESTION_START = re.compile(r"^\s*(how|what|why|when|where|which|who|can|could|should|would|is|are|do|does|did|"
                             r"any (tips|advice)|anyone)\b", re.I)
_RESONANCE = re.compile(r"\b(needed (this|to hear)|so true|facts|exactly|this hit|hits? (hard|different)|"
                        r"thank(s| you)|underrated|saved|real(ly)? (talk|true)|truth|powerful|respect|"
                        r"words to live by|love this|best (channel|video))\b|🔥|💯|🙏|💪", re.I)


def classify(text: str) -> str:
    t = (text or "").strip()
    if not t:
        return "other"
    if _SPAM.search(t):
        return "spam"
    if _REQUEST.search(t):
        return "request"
    if _STRUGGLE.search(t):
        return "struggle"
    if "?" in t or _QUESTION_START.search(t):
        return "question"
    if _RESONANCE.search(t):
        return "resonance"
    return "other"


# ── Reading from YouTube ──────────────────────────────────

def _parse(ts) -> datetime | None:
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone(timezone.utc).replace(tzinfo=None)
    except (TypeError, ValueError):
        return None


def _youtube():
    from googleapiclient.discovery import build as yt_build
    from .uploader import _get_credentials
    return yt_build("youtube", "v3", credentials=_get_credentials())


def _pick_videos() -> list[dict]:
    """Most-commented recent uploads (from Channel pulse)."""
    from . import channel as channel_mod
    data = channel_mod.pulse(refresh=False)
    vids = [v for v in data["videos"] if (v.get("comments") or 0) > 0]
    vids.sort(key=lambda v: -(v.get("comments") or 0))
    return vids[:MAX_VIDEOS]


def _read_comments(yt, video_id: str, own_channel: str | None) -> list[dict]:
    try:
        res = yt.commentThreads().list(part="snippet", videoId=video_id, maxResults=PER_VIDEO,
                                       order="relevance", textFormat="plainText").execute()
    except Exception as e:
        if "commentsDisabled" in str(e) or "disabled comments" in str(e):
            return []
        raise
    out = []
    for item in res.get("items", []):
        sn = item["snippet"]
        top = sn["topLevelComment"]["snippet"]
        author = (top.get("authorChannelId") or {}).get("value")
        if own_channel and author == own_channel:
            continue                                       # our own pinned / replies
        out.append({"id": item["id"], "text": (top.get("textDisplay") or top.get("textOriginal") or "")[:2000],
                    "likes": int(top.get("likeCount") or 0), "replies": int(sn.get("totalReplyCount") or 0),
                    "published_at": _parse(top.get("publishedAt"))})
    return out


def fetch(db) -> dict:
    """Read comments from the most-commented recent videos and store new ones."""
    yt = _youtube()
    try:
        me = yt.channels().list(part="id", mine=True).execute().get("items", [])
        own = me[0]["id"] if me else None
    except Exception:
        own = None
    jobs = {j.yt_video_id: j.id for j in db.query(ReelJob).filter(ReelJob.yt_video_id != None).all()}  # noqa: E711
    added = updated = scanned = 0
    errors = []
    for v in _pick_videos():
        try:
            items = _read_comments(yt, v["id"], own)
        except Exception as e:
            errors.append(f"{v['title'][:40]}: {str(e)[:120]}")
            continue
        scanned += 1
        for c in items:
            row = db.query(ViewerComment).filter(ViewerComment.id == c["id"]).first()
            if row:
                row.likes, row.replies = c["likes"], c["replies"]
                updated += 1
                continue
            db.add(ViewerComment(id=c["id"], video_id=v["id"], video_title=v["title"][:256],
                                 job_id=jobs.get(v["id"]), text=c["text"], likes=c["likes"],
                                 replies=c["replies"], published_at=c["published_at"],
                                 kind=classify(c["text"]), status="new"))
            added += 1
        db.commit()
    state = {"fetched_at": _utcnow().isoformat() + "Z", "videos": scanned, "added": added,
             "errors": errors[:5]}
    _save(db, STATE_KEY, state)
    log.info(f"[audience] {scanned} videos, {added} new comments, {updated} updated")
    return state


def comments_tick():
    """Every 12 h: read new comments (quietly does nothing without YouTube)."""
    db = Session()
    try:
        fetch(db)
    except Exception as e:
        log.warning(f"[audience] fetch failed: {e}")
    finally:
        db.close()


# ── Small store helpers ───────────────────────────────────

def _load(db, key: str, default):
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    if not row:
        return default
    try:
        return json.loads(row.value_json or "null") or default
    except ValueError:
        return default


def _save(db, key: str, value) -> None:
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    if not row:
        row = AppSetting(key=key)
        db.add(row)
    row.value_json = json.dumps(value)
    db.commit()


def open_needs(db, limit: int = 6, since: datetime | None = None) -> list[ViewerComment]:
    """Unused questions / struggles / requests, most-liked first (for autopilot and the digest)."""
    q = db.query(ViewerComment).filter(ViewerComment.status == "new", ViewerComment.kind.in_(USEFUL))
    if since:
        q = q.filter(ViewerComment.fetched_at >= since)
    return q.order_by(ViewerComment.likes.desc(), ViewerComment.published_at.desc()).limit(limit).all()


# ── Ideas (LLM groups comments into reel ideas) ───────────

_IDEAS_SYSTEM = """You help the YouTube Shorts channel Silenor ("discipline in silence") turn real viewer
comments into reel ideas. The pillars are Silence, Discipline, Self-respect, Focus and Quiet ambition.
Group the comments by the need underneath them (what the viewer is struggling with or wants to know).
Return JSON only: {"ideas": [{"title": short name of the idea, "need": one sentence on what viewers
struggle with, "hook": a first line for the reel (max 12 words, no question marks, no emojis),
"pillar": one of the pillars, "comment_ids": ids of the comments behind it}]}.
Give 3 to 6 ideas, strongest need first. Never quote or name a viewer."""


def build_ideas(db) -> dict:
    from . import autopilot
    if not autopilot.GROQ_API_KEY:
        raise HTTPException(400, "Ideas need GROQ_API_KEY in the server's .env.")
    rows = open_needs(db, limit=40)
    if len(rows) < 3:
        raise HTTPException(400, "Not enough open questions or struggles yet (need 3+). Fetch comments first.")
    listing = "\n".join(f"[{r.id}] ({r.kind}, {r.likes} likes) {r.text[:300]}" for r in rows)
    content, model = autopilot._groq_chat([
        {"role": "system", "content": _IDEAS_SYSTEM},
        {"role": "user", "content": f"Viewer comments:\n{listing}"},
    ])
    try:
        data = autopilot._extract_json(content)
    except ValueError:
        raise HTTPException(502, "The model's reply wasn't usable. Try again.")
    valid = {r.id for r in rows}
    ideas = []
    for it in (data.get("ideas") if isinstance(data, dict) else data) or []:
        if not isinstance(it, dict) or not str(it.get("title", "")).strip():
            continue
        ids = [i for i in (it.get("comment_ids") or []) if i in valid]
        ideas.append({"title": str(it["title"]).strip()[:80], "need": str(it.get("need", "")).strip()[:300],
                      "hook": str(it.get("hook", "")).strip()[:120], "pillar": str(it.get("pillar", "")).strip()[:30],
                      "comment_ids": ids[:12]})
    if not ideas:
        raise HTTPException(502, "The model returned no ideas. Try again.")
    out = {"built_at": _utcnow().isoformat() + "Z", "model": model, "ideas": ideas[:6]}
    _save(db, IDEAS_KEY, out)
    return out


def brief_for(idea: dict, comments: list[ViewerComment]) -> str:
    lines = [f"Write this reel for a real viewer need: {idea.get('title', '')}."]
    if idea.get("need"):
        lines.append(f"The need: {idea['need']}")
    if idea.get("hook"):
        lines.append(f"A possible first line (improve it if you can): {idea['hook']}")
    if comments:
        lines.append("What viewers wrote (answer the feeling, never quote them):\n"
                     + "\n".join(f"- {c.text[:200]}" for c in comments[:5]))
    return "\n".join(lines)


def _mark_used(db, ids: list[str]) -> None:
    if ids:
        db.query(ViewerComment).filter(ViewerComment.id.in_(ids)).update(
            {ViewerComment.status: "used"}, synchronize_session=False)
        db.commit()


# ── API ───────────────────────────────────────────────────

async def _body(request: Request) -> dict:
    try:
        data = await request.json()
    except ValueError:
        raise HTTPException(400, "Send JSON.")
    if not isinstance(data, dict):
        raise HTTPException(400, "Send a JSON object.")
    return data


def _idea_from(data: dict) -> dict:
    idea = data.get("idea")
    if not isinstance(idea, dict) or not str(idea.get("title", "")).strip():
        raise HTTPException(400, "Send the idea (title, need, hook, comment_ids).")
    return idea


@router.get("/audience")
def overview(kind: str = "", status: str = "new", limit: int = 100):
    from sqlalchemy import func
    from . import autopilot
    db = Session()
    try:
        q = db.query(ViewerComment)
        if status in ("new", "used", "hidden"):
            q = q.filter(ViewerComment.status == status)
        if kind in KINDS:
            q = q.filter(ViewerComment.kind == kind)
        elif status == "new":
            q = q.filter(ViewerComment.kind != "spam")
        rows = q.order_by(ViewerComment.likes.desc(), ViewerComment.published_at.desc()).limit(
            max(1, min(limit, 300))).all()
        counts = dict(db.query(ViewerComment.kind, func.count(ViewerComment.id))
                      .filter(ViewerComment.status == "new").group_by(ViewerComment.kind).all())
        return {"comments": [r.as_dict() for r in rows], "counts": {k: counts.get(k, 0) for k in KINDS},
                "total": db.query(ViewerComment).count(),
                "state": _load(db, STATE_KEY, {}), "ideas": _load(db, IDEAS_KEY, {}),
                "groq": bool(autopilot.GROQ_API_KEY), "autopilot": autopilot.is_active()}
    finally:
        db.close()


@router.post("/audience/fetch")
def fetch_now():
    db = Session()
    try:
        return fetch(db)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"Couldn't read comments from YouTube: {str(e)[:200]}")
    finally:
        db.close()


@router.post("/audience/ideas")
def ideas_now():
    db = Session()
    try:
        return build_ideas(db)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"Couldn't build ideas: {str(e)[:200]}")
    finally:
        db.close()


@router.put("/audience/comments/{comment_id}")
async def set_status(comment_id: str, request: Request):
    data = await _body(request)
    st = data.get("status")
    if st not in ("new", "used", "hidden"):
        raise HTTPException(400, "status must be new, used or hidden.")
    db = Session()
    try:
        row = db.query(ViewerComment).filter(ViewerComment.id == comment_id).first()
        if not row:
            raise HTTPException(404, "Comment not found.")
        row.status = st
        db.commit()
        return row.as_dict()
    finally:
        db.close()


@router.post("/audience/write")
async def write_reel(request: Request):
    from . import autopilot
    idea = _idea_from(await _body(request))
    if not autopilot.is_active():
        raise HTTPException(400, "Autopilot is off (needs GROQ_API_KEY). Save the idea to the Diary instead.")
    db = Session()
    try:
        ids = [str(i) for i in idea.get("comment_ids") or []]
        comments = db.query(ViewerComment).filter(ViewerComment.id.in_(ids)).all() if ids else []
        brief = brief_for(idea, comments)
        _mark_used(db, ids)
    finally:
        db.close()
    threading.Thread(target=autopilot.autopilot_tick, kwargs={"force": True, "brief": brief}, daemon=True).start()
    return {"started": True}


@router.post("/audience/draft")
async def save_draft(request: Request):
    idea = _idea_from(await _body(request))
    db = Session()
    try:
        ids = [str(i) for i in idea.get("comment_ids") or []]
        comments = db.query(ViewerComment).filter(ViewerComment.id.in_(ids)).all() if ids else []
        body = [f"# Idea: {idea['title']}"]
        if idea.get("pillar"):
            body.append(f"Pillar: {idea['pillar']}")
        if idea.get("need"):
            body.append(f"Need: {idea['need']}")
        if idea.get("hook"):
            body.append(f"\n## Hook:\n{idea['hook']}")
        if comments:
            body.append("\nWhat viewers wrote:\n" + "\n".join(f"- {c.text[:300]}" for c in comments))
        d = ReelDraft(title=f"Viewer idea · {idea['title']}"[:256], content="\n".join(body), source="draft",
                      tag="viewers")
        db.add(d)
        db.commit()
        _mark_used(db, ids)
        return {"draft_id": d.id}
    finally:
        db.close()
