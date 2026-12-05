"""
main.py — FastAPI web portal for ReelForge
"""
import re, json, uuid, logging, os, secrets, threading
from datetime import datetime, timedelta
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request, Form, HTTPException, Depends
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
# from fastapi.templating import Jinja2Templates

# ── Rate limiting ─────────────────────────────────────────
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from .models import init_db, Session, ReelJob, ReelDraft, JobStatus
from .scheduler import start_scheduler, stop_scheduler
from .uploader import upload_video, build_yt_title_and_description, extract_tags_from_script, fetch_video_stats
from . import autopilot, webpush, notifier
from .auth import require_auth, check_password, set_session_cookie, clear_session_cookie
from .media import thumbnail_for, remove_media, remove_stages
from . import ab
from . import series as series_mod
from .studio import router as studio_router
from .channel import router as channel_router
from .series import router as series_router
from .digest import router as digest_router
from .audience import router as audience_router

log = logging.getLogger("main")

# ── Auth: see app/auth.py (login form + session cookie; Basic still works for curl) ──

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)

# ── Scan detector ─────────────────────────────────────────
_SCAN_PATHS = {
    "/.env", "/.env.local", "/.env.production", "/.env.development",
    "/.env.backup", "/.env.bak", "/.env.old", "/.env.save",
    "/.git/config", "/.git/logs/head",
    "/wp-config.php", "/wp-config.php.bak",
    "/credentials.json", "/secrets.json", "/secrets.yaml", "/secrets.yml",
    "/.aws/credentials", "/root/.aws/credentials",
    "/docker-compose.yml", "/docker-compose.yaml",
    "/actuator/env", "/actuator/configprops",
    "/proc/self/environ",
    "/solr/admin/info/system",
    "/v2/_catalog",
    "/anthropic/v1/models",
    "/v1/messages",
}

# ── Lifespan ──────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    start_scheduler()
    yield
    stop_scheduler()


# ── App + rate limiter ────────────────────────────────────
limiter = Limiter(key_func=get_remote_address, default_limits=["200/minute"])
app     = FastAPI(title="ReelForge", lifespan=lifespan)
# ── Serve React portal ────────────────────────────────────
import pathlib
import mimetypes
# Don't trust the OS mime table (Windows often maps .js to text/plain, which
# browsers refuse to execute as a module script)
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/manifest+json", ".webmanifest")
_DIST = pathlib.Path(__file__).parent.parent / "portal" / "dist"

if _DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(_DIST / "assets")), name="assets")
else:
    log.warning("portal/dist not found — run `npm run build` inside portal/")
app.state.limiter = limiter
app.include_router(studio_router)
app.include_router(channel_router)
app.include_router(series_router)
app.include_router(digest_router)
app.include_router(audience_router)
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# app.mount("/static", StaticFiles(directory="static"), name="static")
# templates = Jinja2Templates(directory="app/templates")


# ── Scan trap middleware ──────────────────────────────────
@app.middleware("http")
async def scan_trap(request: Request, call_next):
    path = request.url.path.lower()
    if path in _SCAN_PATHS:
        client_ip = request.client.host if request.client else "unknown"
        log.warning(f"[scan_trap] Blocked scan attempt: {client_ip} → {path}")
        return JSONResponse(status_code=404, content={"detail": "Not Found"})
    if "../" in path or "%2f" in path.lower() or "%252f" in path.lower():
        client_ip = request.client.host if request.client else "unknown"
        log.warning(f"[scan_trap] Blocked path traversal: {client_ip} → {path}")
        return JSONResponse(status_code=404, content={"detail": "Not Found"})
    return await call_next(request)


# ── Content-script parser ─────────────────────────────────

def parse_content_md(raw: str) -> list[dict]:
    reels  = []
    blocks = re.split(r"\n---+\n?", raw)
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        name_match = re.search(r"#\s*ReelName\s*:\s*(.+)", block, re.IGNORECASE)
        if not name_match:
            continue
        reel_name = name_match.group(1).strip()

        cat_match = re.search(r"#\s*Category\s*:\s*(.+)", block, re.IGNORECASE)
        category  = cat_match.group(1).strip() if cat_match else "uncategorized"
        series_match = re.search(r"#\s*Series\s*:\s*(.+)", block, re.IGNORECASE)
        series_name  = series_match.group(1).strip() if series_match else None

        hook_m     = re.search(r"##\s*Hook\s*:\s*\n(.+?)(?=##|\Z)",     block, re.IGNORECASE|re.DOTALL)
        conflict_m = re.search(r"##\s*Conflict\s*:\s*\n(.+?)(?=##|\Z)", block, re.IGNORECASE|re.DOTALL)
        shift_m    = re.search(r"##\s*Shift\s*:\s*\n(.+?)(?=##|\Z)",    block, re.IGNORECASE|re.DOTALL)
        punch_m    = re.search(r"##\s*Punch\s*:\s*\n(.+?)(?=##|\Z)",    block, re.IGNORECASE|re.DOTALL)
        engage_m   = re.search(r"##\s*Engage\s*:\s*\n(.+?)(?=##|\Z)",   block, re.IGNORECASE|re.DOTALL)

        if hook_m:
            sections = {
                "hook":     hook_m.group(1).strip()     if hook_m     else "",
                "conflict": conflict_m.group(1).strip() if conflict_m else "",
                "shift":    shift_m.group(1).strip()    if shift_m    else "",
                "punch":    punch_m.group(1).strip()    if punch_m    else "",
                "engage":   engage_m.group(1).strip()   if engage_m   else "",
            }
            script = "\n".join(v for v in sections.values() if v)
        else:
            content_match = re.search(r"##\s*Content\s*:\s*\n([\s\S]+)", block, re.IGNORECASE)
            if not content_match:
                continue
            script   = content_match.group(1).strip()
            sections = None

        reels.append({"name": reel_name, "script": script, "sections": sections, "category": category,
                      "series": series_name})
    return reels


# ── Routes ────────────────────────────────────────────────

# @app.get("/", response_class=HTMLResponse)
# @limiter.limit("60/minute")
# async def index(request: Request, _user: str = Depends(require_auth)):
#     db     = Session()
#     jobs   = db.query(ReelJob).order_by(ReelJob.created_at.desc()).limit(100).all()
#     counts = {s.value: 0 for s in JobStatus}
#     for j in jobs:
#         counts[j.status] = counts.get(j.status, 0) + 1
#     db.close()
#     return templates.TemplateResponse("index.html", {"request": request, "jobs": jobs, "counts": counts})

@app.get("/", response_class=HTMLResponse)
@limiter.limit("120/minute")
async def index(request: Request):
    # No auth here: index.html holds no data. Every API call is authenticated and
    # the app shows a login screen on 401 (works inside an installed PWA).
    from fastapi.responses import FileResponse
    return FileResponse(str(_DIST / "index.html"), headers={"Cache-Control": "no-cache"})


# ── PWA files (manifest, service worker, icons) from portal/dist ─────────
def _dist_file(name: str, media_type: str, extra: dict | None = None):
    from fastapi.responses import FileResponse
    if not (_DIST / name).is_file():
        raise HTTPException(404, "Not Found")
    return FileResponse(str(_DIST / name), media_type=media_type,
                        headers={"Cache-Control": "no-cache", **(extra or {})})


# Explicit routes (a "/{name}" catch-all would shadow /jobs, /voices, ...)
@app.get("/manifest.webmanifest", include_in_schema=False)
async def pwa_manifest():
    return _dist_file("manifest.webmanifest", "application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
async def pwa_service_worker():
    return _dist_file("sw.js", "text/javascript", {"Service-Worker-Allowed": "/"})


@app.get("/icons/{name}", include_in_schema=False)
async def pwa_icon(name: str):
    from fastapi.responses import FileResponse
    path = (_DIST / "icons" / name)
    if "/" in name or "\\" in name or not name.endswith(".png") or not path.is_file():
        raise HTTPException(404, "Not Found")
    return FileResponse(str(path), media_type="image/png",
                        headers={"Cache-Control": "public, max-age=604800"})


# ── Login ─────────────────────────────────────────────────

@app.post("/auth/login", response_class=JSONResponse)
@limiter.limit("10/minute")
async def login(request: Request, username: str = Form(...), password: str = Form(...)):
    if not check_password(username, password):
        log.warning(f"[auth] failed login for {username!r} from {get_remote_address(request)}")
        raise HTTPException(401, "Wrong username or password")
    resp = JSONResponse({"ok": True, "user": username})
    set_session_cookie(resp, request, username)
    return resp


@app.post("/auth/logout", response_class=JSONResponse)
async def logout(request: Request):
    resp = JSONResponse({"ok": True})
    clear_session_cookie(resp)
    return resp


@app.get("/auth/me", response_class=JSONResponse)
async def me(request: Request, user: str = Depends(require_auth)):
    return {"user": user}


# ── Web Push (PWA notifications) ──────────────────────────

@app.get("/push/key", response_class=JSONResponse)
async def push_key(request: Request, _user: str = Depends(require_auth)):
    return {"publicKey": webpush.public_key(), "devices": webpush.count()}


@app.post("/push/subscribe", response_class=JSONResponse)
@limiter.limit("20/minute")
async def push_subscribe(request: Request, _user: str = Depends(require_auth)):
    try:
        info = await request.json()
        devices = webpush.subscribe(info, request.headers.get("user-agent", ""))
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "devices": devices}


@app.post("/push/unsubscribe", response_class=JSONResponse)
async def push_unsubscribe(request: Request, _user: str = Depends(require_auth)):
    info = await request.json()
    webpush.unsubscribe(info.get("endpoint", ""))
    return {"ok": True, "devices": webpush.count()}


@app.post("/push/test", response_class=JSONResponse)
@limiter.limit("6/minute")
async def push_test(request: Request, _user: str = Depends(require_auth)):
    n = await _run_sync(webpush.send_all, "ReelForge test", "Notifications are working.",
                        "/?view=settings", "test")
    return {"ok": True, "delivered": n, "devices": webpush.count()}


async def _run_sync(fn, *args):
    import asyncio
    return await asyncio.get_running_loop().run_in_executor(None, fn, *args)


@app.get("/voices", response_class=JSONResponse)
@limiter.limit("120/minute")
async def list_voices(request: Request, _user: str = Depends(require_auth)):
    """List all available voice references from voices/ directory."""
    voices_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "voices")
    voices = []
    
    if os.path.exists(voices_dir) and os.path.isdir(voices_dir):
        for filename in sorted(os.listdir(voices_dir)):
            if filename.lower().endswith(('.wav', '.mp3', '.flac')):
                # Extract friendly name from filename (e.g., voice_ref_cilian_murphy.wav → Cilian Murphy)
                base = os.path.splitext(filename)[0]
                # Remove common prefixes
                name = base.replace("voice_ref_", "").replace("voice_", "").replace("_", " ")
                # Title case
                name = name.title()
                voices.append({
                    "filename": filename,
                    "name": name,
                    "path": f"voices/{filename}",
                })
    
    return voices


@app.post("/submit")
@limiter.limit("20/minute")
async def submit_content(
    request: Request,
    content_md: str  = Form(...),
    upload_time: str = Form(""),
    per_reel_times: str = Form("{}"),
    privacy: str     = Form(""),
    voice: str       = Form(""),
    template_id: str = Form(""),
    template_b_id: str = Form(""),       # set = also render a version B with this template ("default" = default)
    series: str = Form(""),              # series name for reels without their own "# Series:" line
    _user: str = Depends(require_auth),
):
    reels = parse_content_md(content_md)
    tpl_id = int(template_id) if template_id.strip().isdigit() else None
    make_b = bool(template_b_id.strip())
    tpl_b  = int(template_b_id) if template_b_id.strip().isdigit() else None
    if not reels:
        raise HTTPException(400, "No reels found. Check your content.md format.")

    try:
        per_times: dict = json.loads(per_reel_times) if per_reel_times.strip() else {}
    except json.JSONDecodeError:
        per_times = {}

    global_time: Optional[datetime] = None
    if upload_time.strip():
        try:
            global_time = datetime.fromisoformat(upload_time.strip())
        except ValueError:
            pass

    batch_id = str(uuid.uuid4())[:8]
    db = Session()
    created = []
    from . import series as series_mod

    for reel in reels:
        reel_time = per_times.get(reel["name"])
        if reel_time:
            try:
                upload_dt = datetime.fromisoformat(reel_time)
            except ValueError:
                upload_dt = global_time
        else:
            upload_dt = global_time

        job = ReelJob(
            batch_id      = batch_id,
            reel_name     = reel["name"],
            script        = reel["script"],
            sections_json = json.dumps(reel["sections"]) if reel["sections"] else None,
            upload_time   = upload_dt,
            status        = JobStatus.pending,
            category      = reel.get("category", "uncategorized"),
            privacy       = privacy if privacy in {"public", "private", "unlisted"} else None,
            voice         = voice if voice.strip() else None,
            template_id   = tpl_id,
        )
        s = series_mod.get_or_create(db, reel.get("series") or series)
        job.series_id = s.id if s else None
        if make_b:
            job.ab_group, job.variant = ab.new_group(), "A"
        db.add(job)
        if make_b:
            db.add(ab.copy_from(job, template_id=tpl_b, ab_group=job.ab_group, variant="B",
                                upload_time=upload_dt))
        created.append(reel["name"])

    db.commit()
    db.close()

    try:
        from datetime import timezone as _tz
        _now_ist = datetime.now(_tz(timedelta(hours=5, minutes=30)))
        _title   = f"Batch · {len(created)} reel{'s' if len(created) != 1 else ''} · {_now_ist.strftime('%d %b %Y %H:%M IST')}"
        _db2 = Session()
        _db2.add(ReelDraft(
            title   = _title,
            content = content_md,
            source  = "queued",
            tag     = None,
        ))
        _db2.commit()
        _db2.close()
    except Exception as _diary_exc:
        logging.getLogger("diary").warning(f"Auto-save queued batch to diary failed: {_diary_exc}")

    return RedirectResponse(url=f"/?batch={batch_id}", status_code=303)


@app.get("/jobs", response_class=JSONResponse)
@limiter.limit("120/minute")
async def list_jobs(request: Request, batch_id: str = None, _user: str = Depends(require_auth)):
    db = Session()
    q  = db.query(ReelJob)
    if batch_id:
        q = q.filter(ReelJob.batch_id == batch_id)
    jobs = q.order_by(ReelJob.created_at.desc()).all()
    db.close()
    return [j.as_dict() for j in jobs]


# ── BULK SCHEDULE ─────────────────────────────────────────

@app.post("/jobs/bulk_schedule", response_class=JSONResponse)
@limiter.limit("30/minute")
async def bulk_schedule(
    request:  Request,
    job_ids:  str = Form(...),   # comma-separated list of job IDs
    span_hrs: float = Form(...), # total spread in hours e.g. 8.0
    privacy:  str = Form(""),    # optional privacy override for all selected
    _user: str = Depends(require_auth),
):
    """
    Distribute selected rendered jobs evenly across a time span.

    Timing logic:
      - First video starts NOW + 5 minutes (safety margin so the user
        can still be interacting with the UI without risking an immediate upload)
      - Remaining videos spread evenly across [first_time, first_time + span_hrs]
      - Gap = span_hrs / (n - 1) when n > 1, or span_hrs when n == 1
      - All times are UTC naive datetimes stored to the DB

    Only jobs with status == 'rendered' are accepted.
    Job IDs that don't exist or aren't rendered are silently skipped.
    Returns the list of scheduled jobs with their assigned upload times.
    """
    # Parse job ID list
    try:
        ids = [int(x.strip()) for x in job_ids.split(",") if x.strip()]
    except ValueError:
        raise HTTPException(400, "job_ids must be comma-separated integers")

    if not ids:
        raise HTTPException(400, "No job IDs provided")

    if span_hrs <= 0 or span_hrs > 168:   # max 1 week span
        raise HTTPException(400, "span_hrs must be between 0 and 168")

    db = Session()
    try:
        # Fetch only rendered jobs from the provided IDs, preserve user's selection order
        jobs = []
        for jid in ids:
            job = db.query(ReelJob).filter(
                ReelJob.id == jid,
                ReelJob.status == JobStatus.rendered,
            ).first()
            if job:
                jobs.append(job)

        if not jobs:
            raise HTTPException(400, "No rendered jobs found in the provided IDs")

        n = len(jobs)
        now_utc    = datetime.utcnow()
        first_time = now_utc + timedelta(minutes=5)   # 5-min safety margin

        # Gap between uploads
        # If only one reel: upload at first_time (span is irrelevant)
        # If multiple: spread evenly so last one is at first_time + span_hrs
        gap_seconds = (span_hrs * 3600) / (n - 1) if n > 1 else 0

        scheduled = []
        for i, job in enumerate(jobs):
            upload_at = first_time + timedelta(seconds=gap_seconds * i)
            job.upload_time = upload_at
            job.updated_at  = now_utc
            if privacy in {"public", "private", "unlisted"}:
                job.privacy = privacy

            scheduled.append({
                "id":          job.id,
                "reel_name":   job.reel_name,
                "upload_time": upload_at.isoformat(),
                "slot":        i + 1,
            })

        db.commit()
        log.info(
            f"[bulk_schedule] Scheduled {n} reels across {span_hrs}h "
            f"starting {first_time.isoformat()} UTC"
        )
        return {"ok": True, "scheduled": scheduled, "count": n}

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        log.error(f"[bulk_schedule] Error: {e}")
        raise HTTPException(500, f"Bulk schedule failed: {e}")
    finally:
        db.close()


@app.get("/calendar/events", response_class=JSONResponse)
@limiter.limit("60/minute")
async def calendar_events(request: Request, _user: str = Depends(require_auth)):
    db   = Session()
    jobs = db.query(ReelJob).order_by(ReelJob.created_at.desc()).limit(200).all()
    db.close()

    STATUS_COLORS = {
        "pending":   "#d29922",
        "rendering": "#bc8cff",
        "rendered":  "#3fb950",
        "uploading": "#58a6ff",
        "done":      "#39d353",
        "failed":    "#f85149",
    }

    events = []
    for j in jobs:
        if j.upload_time:
            events.append({
                "id":              str(j.id),
                "title":           j.reel_name.replace("_", " "),
                "start":           j.upload_time.isoformat() + "Z",
                "backgroundColor": STATUS_COLORS.get(j.status, "#58a6ff"),
                "borderColor":     STATUS_COLORS.get(j.status, "#58a6ff"),
                "textColor":       "#0d1117",
                "extendedProps": {
                    "status":      j.status,
                    "batch_id":    j.batch_id,
                    "yt_video_id": j.yt_video_id,
                    "job_id":      j.id,
                },
            })
    return events


@app.post("/jobs/{job_id}/reschedule", response_class=JSONResponse)
@limiter.limit("30/minute")
async def reschedule_job(
    request: Request,
    job_id: int,
    new_time: str = Form(...),
    _user: str = Depends(require_auth),
):
    db  = Session()
    job = db.query(ReelJob).filter(ReelJob.id == job_id).first()
    if not job:
        db.close()
        raise HTTPException(404, "Job not found")
    try:
        job.upload_time = datetime.fromisoformat(new_time.replace("Z", ""))
    except ValueError:
        raise HTTPException(400, "Invalid datetime format")
    job.updated_at = datetime.utcnow()
    db.commit()
    db.close()
    return {"ok": True}


@app.post("/jobs/{job_id}/retry")
@limiter.limit("20/minute")
async def retry_job(request: Request, job_id: int, _user: str = Depends(require_auth)):
    db  = Session()
    job = db.query(ReelJob).filter(ReelJob.id == job_id).first()
    if not job:
        db.close()
        raise HTTPException(404, "Job not found")
    job.status      = JobStatus.pending
    job.retry_count = 0
    job.error_msg   = None
    job.updated_at  = datetime.utcnow()
    db.commit()
    db.close()
    return {"ok": True, "job_id": job_id}


def _do_upload_now(job_id: int):
    from datetime import timezone
    def _utcnow():
        return datetime.now(timezone.utc).replace(tzinfo=None)

    db  = Session()
    job = db.query(ReelJob).filter(ReelJob.id == job_id).first()
    if not job or not job.output_path:
        db.close()
        logging.getLogger("upload_now").error(f"Job #{job_id} not found or no output_path")
        return

    _log = logging.getLogger("upload_now")
    job.status     = JobStatus.uploading
    job.updated_at = _utcnow()
    db.commit()

    try:
        title, description = build_yt_title_and_description(
            reel_name         = job.reel_name,
            script            = job.script,
            extra_description = job.script[:500],
            sections_json     = job.sections_json,
            series            = series_mod.info(db, job),
        )
        tags     = extract_tags_from_script(job.script)
        privacy  = job.privacy
        video_id = upload_video(
            video_path       = job.output_path,
            title            = title,
            description      = description,
            tags             = tags,
            privacy_override = privacy,
        )
        job.yt_video_id = video_id
        job.status      = JobStatus.done
        job.error_msg   = None
        _log.info(f"[upload_now] job #{job_id} uploaded → {video_id}")
        db.commit()
        remove_stages(job_id)
        _auto_save_diary(job_id)
    except Exception as e:
        _log.error(f"[upload_now] FAILED job #{job_id}: {e}")
        job.retry_count += 1
        job.status    = JobStatus.failed if job.retry_count >= 3 else JobStatus.rendered
        job.error_msg = str(e)
    finally:
        job.updated_at = _utcnow()
        db.commit()
        db.close()


@app.post("/jobs/{job_id}/upload_now")
@limiter.limit("10/minute")
async def upload_now(
    request: Request,
    job_id: int,
    _user: str = Depends(require_auth),
):
    db  = Session()
    job = db.query(ReelJob).filter(ReelJob.id == job_id).first()
    if not job:
        db.close()
        raise HTTPException(404, "Job not found")
    if job.status not in (JobStatus.rendered, JobStatus.failed):
        db.close()
        raise HTTPException(400, f"Job is {job.status!r} — can only upload from 'rendered' or 'failed' state")
    if not job.output_path:
        db.close()
        raise HTTPException(400, "No output file found for this job yet")
    if ab.undecided(db, job):
        db.close()
        raise HTTPException(409, "This reel has other versions. Compare them and keep one first.")
    db.close()

    t = threading.Thread(target=_do_upload_now, args=(job_id,), daemon=True)
    t.start()
    return {"ok": True, "job_id": job_id, "message": "Upload started — check status in a few seconds"}


@app.post("/jobs/{job_id}/set_upload_time")
@limiter.limit("30/minute")
async def set_upload_time(request: Request, job_id: int, upload_time: str = Form(...), _user: str = Depends(require_auth)):
    db  = Session()
    job = db.query(ReelJob).filter(ReelJob.id == job_id).first()
    if not job:
        db.close()
        raise HTTPException(404, "Job not found")
    try:
        job.upload_time = datetime.fromisoformat(upload_time)
    except ValueError:
        raise HTTPException(400, "Invalid datetime format (use ISO 8601)")
    job.updated_at = datetime.utcnow()
    db.commit()
    db.close()
    return {"ok": True}


@app.post("/jobs/{job_id}/set_privacy")
@limiter.limit("30/minute")
async def set_privacy(request: Request, job_id: int, privacy: str = Form(...), _user: str = Depends(require_auth)):
    _VALID = {"public", "private", "unlisted"}
    if privacy not in _VALID:
        raise HTTPException(400, f"privacy must be one of {_VALID}")
    db  = Session()
    job = db.query(ReelJob).filter(ReelJob.id == job_id).first()
    if not job:
        db.close()
        raise HTTPException(404, "Job not found")
    job.privacy    = privacy
    job.updated_at = datetime.utcnow()
    db.commit()
    db.close()
    return {"ok": True, "privacy": privacy}


@app.delete("/jobs/{job_id}")
@limiter.limit("20/minute")
async def delete_job(request: Request, job_id: int, _user: str = Depends(require_auth)):
    db  = Session()
    job = db.query(ReelJob).filter(ReelJob.id == job_id).first()
    if not job:
        db.close()
        raise HTTPException(404, "Job not found")
    if job.status in (JobStatus.rendering, JobStatus.uploading):
        db.close()
        raise HTTPException(409, f"Job is {job.status.value} right now; delete it once that finishes")
    # Remove the rendered file (+ thumbnail) too, otherwise rejected reels pile up on disk
    remove_media(job.output_path)
    remove_stages(job.id)
    group = job.ab_group
    db.delete(job)
    db.flush()
    ab.tidy(db, group)   # one version left → it's a normal reel again
    db.commit()
    db.close()
    return {"ok": True}


# ── Video preview (review reels before they go live) ─────

_OUTPUT_ROOT = os.path.realpath(os.environ.get("OUTPUT_FOLDER", "output"))

@app.get("/jobs/{job_id}/video")
@limiter.limit("120/minute")
async def job_video(request: Request, job_id: int, _user: str = Depends(require_auth)):
    from fastapi.responses import FileResponse
    db  = Session()
    job = db.query(ReelJob).filter(ReelJob.id == job_id).first()
    path = job.output_path if job else None
    db.close()
    if not path:
        raise HTTPException(404, "No rendered video for this job")
    real = os.path.realpath(path)
    if not real.startswith(_OUTPUT_ROOT + os.sep) or not os.path.isfile(real):
        raise HTTPException(404, "Video file not found")
    return FileResponse(real, media_type="video/mp4")


@app.get("/jobs/{job_id}/thumb")
@limiter.limit("300/minute")
async def job_thumb(request: Request, job_id: int, _user: str = Depends(require_auth)):
    """Poster frame for the review feed; generated with ffmpeg on first request."""
    from fastapi.responses import FileResponse
    db  = Session()
    job = db.query(ReelJob).filter(ReelJob.id == job_id).first()
    path = job.output_path if job else None
    db.close()
    if not path:
        raise HTTPException(404, "No rendered video for this job")
    real = os.path.realpath(path)
    if not real.startswith(_OUTPUT_ROOT + os.sep) or not os.path.isfile(real):
        raise HTTPException(404, "Video file not found")
    thumb = await _run_sync(thumbnail_for, real)
    if not thumb:
        raise HTTPException(404, "Thumbnail unavailable")
    return FileResponse(thumb, media_type="image/jpeg",
                        headers={"Cache-Control": "private, max-age=86400"})


# ── Approve (one tap from the phone review feed) ─────────

# Publishing slots, in PUBLISH_TZ local time (default IST): "next slot" picks the
# earliest one that's at least 15 min away and not within an hour of another upload.
_PUBLISH_SLOTS = [s.strip() for s in os.environ.get("PUBLISH_SLOTS", "09:00,13:00,18:00,21:00").split(",") if s.strip()]
_PUBLISH_TZ    = os.environ.get("PUBLISH_TZ_OFFSET", "+05:30")


def _tz_offset() -> timedelta:
    sign = -1 if _PUBLISH_TZ.startswith("-") else 1
    hh, _, mm = _PUBLISH_TZ.lstrip("+-").partition(":")
    return sign * timedelta(hours=int(hh or 0), minutes=int(mm or 0))


def next_free_slot(db, now_utc: datetime | None = None) -> datetime:
    """Returns a naive-UTC datetime for the next unclaimed publishing slot."""
    now_utc = now_utc or datetime.utcnow()
    off     = _tz_offset()
    taken   = [t for (t,) in db.query(ReelJob.upload_time).filter(
        ReelJob.upload_time != None,
        ReelJob.status.in_([JobStatus.pending, JobStatus.rendering, JobStatus.rendered, JobStatus.uploading]),
    ).all()]
    slots = []
    for s in _PUBLISH_SLOTS:
        try:
            hh, mm = (int(x) for x in s.split(":"))
            slots.append((hh, mm))
        except ValueError:
            continue
    slots = sorted(slots) or [(18, 0)]
    local_today = (now_utc + off).date()
    for day in range(30):
        d = local_today + timedelta(days=day)
        for hh, mm in slots:
            cand = datetime(d.year, d.month, d.day, hh, mm) - off
            if cand < now_utc + timedelta(minutes=15):
                continue
            if any(abs((cand - t).total_seconds()) < 3600 for t in taken):
                continue
            return cand
    return now_utc + timedelta(hours=1)


@app.post("/jobs/{job_id}/approve", response_class=JSONResponse)
@limiter.limit("30/minute")
async def approve_job(
    request: Request,
    job_id: int,
    mode: str    = Form("next_slot"),   # next_slot | now | at
    at: str      = Form(""),            # ISO datetime in UTC, for mode=at
    privacy: str = Form(""),
    _user: str = Depends(require_auth),
):
    db  = Session()
    try:
        job = db.query(ReelJob).filter(ReelJob.id == job_id).first()
        if not job:
            raise HTTPException(404, "Job not found")
        if job.status != JobStatus.rendered:
            raise HTTPException(400, f"Job is {job.status.value}; only rendered reels can be approved")
        if ab.undecided(db, job):
            raise HTTPException(409, "This reel has other versions. Compare them and keep one first.")
        if privacy in {"public", "private", "unlisted"}:
            job.privacy = privacy
        if mode == "now":
            db.commit()
            threading.Thread(target=_do_upload_now, args=(job_id,), daemon=True).start()
            return {"ok": True, "mode": "now", "message": "Uploading now"}
        if mode == "at":
            try:
                when = datetime.fromisoformat(at.replace("Z", "+00:00"))
            except ValueError:
                raise HTTPException(400, "Invalid 'at' datetime (ISO 8601, UTC)")
            if when.tzinfo:
                from datetime import timezone as _tz
                when = when.astimezone(_tz.utc).replace(tzinfo=None)
        elif mode == "next_slot":
            when = next_free_slot(db)
        else:
            raise HTTPException(400, "mode must be next_slot, now or at")
        job.upload_time = when
        job.updated_at  = datetime.utcnow()
        db.commit()
        return {"ok": True, "mode": mode, "upload_time": when.isoformat()}
    finally:
        db.close()


# ── Autopilot ─────────────────────────────────────────────

@app.get("/autopilot", response_class=JSONResponse)
@limiter.limit("60/minute")
async def autopilot_status(request: Request, _user: str = Depends(require_auth)):
    return autopilot.status()


@app.post("/autopilot/run", response_class=JSONResponse)
@limiter.limit("6/minute")
async def autopilot_run(request: Request, _user: str = Depends(require_auth)):
    """Generate scripts now, even if the queue isn't idle (review cap still applies)."""
    if not autopilot.is_active():
        raise HTTPException(400, "Autopilot is off: set GROQ_API_KEY (and AUTOPILOT_ENABLED=1) in .env")
    threading.Thread(target=autopilot.autopilot_tick, kwargs={"force": True}, daemon=True).start()
    return {"ok": True, "message": "Autopilot started; new reels appear in the queue shortly"}


@app.post("/jobs/{job_id}/refresh_stats")
@limiter.limit("20/minute")
async def refresh_stats(request: Request, job_id: int, _user: str = Depends(require_auth)):
    db  = Session()
    job = db.query(ReelJob).filter(ReelJob.id == job_id).first()
    if not job:
        db.close()
        raise HTTPException(404, "Job not found")
    if not job.yt_video_id:
        db.close()
        raise HTTPException(400, "No YouTube video ID for this job yet")
    yt_id = job.yt_video_id
    db.close()

    stats = fetch_video_stats(yt_id)
    if stats is None:
        raise HTTPException(502, "YouTube didn't return stats for this video. Try again later.")

    db2  = Session()
    job2 = db2.query(ReelJob).filter(ReelJob.id == job_id).first()
    if job2:
        job2.views      = stats["viewCount"]
        job2.likes      = stats["likeCount"]
        job2.comments   = stats["commentCount"]
        job2.updated_at = datetime.utcnow()
        db2.commit()
    db2.close()

    return {
        "ok":           True,
        "job_id":       job_id,
        "yt_video_id":  yt_id,
        "viewCount":    stats["viewCount"],
        "likeCount":    stats["likeCount"],
        "commentCount": stats["commentCount"],
    }


@app.get("/health")
async def health():
    return {"status": "ok", "time": datetime.utcnow().isoformat()}


@app.get("/analytics/categories", response_class=JSONResponse)
@limiter.limit("30/minute")
async def analytics_categories(request: Request, _user: str = Depends(require_auth)):
    db   = Session()
    jobs = db.query(ReelJob).all()
    db.close()

    summary: dict[str, dict] = {}
    for job in jobs:
        cat = job.category or "uncategorized"
        if cat not in summary:
            summary[cat] = {
                "category":    cat,
                "total":       0,
                "done":        0,
                "failed":      0,
                "avg_views":   0,
                "_view_sum":   0,
                "_done_views": 0,
            }
        summary[cat]["total"] += 1
        if job.status == JobStatus.done:
            summary[cat]["done"]        += 1
            summary[cat]["_view_sum"]   += job.views or 0
            summary[cat]["_done_views"] += 1
        elif job.status == JobStatus.failed:
            summary[cat]["failed"] += 1

    result = []
    for rec in summary.values():
        done_with_views = rec.pop("_done_views")
        view_sum        = rec.pop("_view_sum")
        rec["avg_views"] = round(view_sum / done_with_views, 1) if done_with_views > 0 else 0
        result.append(rec)

    return sorted(result, key=lambda x: x["total"], reverse=True)


# ═══════════════════════════════════════════════════════════
# DIARY API
# ═══════════════════════════════════════════════════════════

def _auto_save_diary(job_id: int):
    db  = Session()
    try:
        job = db.query(ReelJob).filter(ReelJob.id == job_id).first()
        if not job:
            return
        exists = db.query(ReelDraft).filter(ReelDraft.reel_job_id == job_id).first()
        if exists:
            return
        entry = ReelDraft(
            title       = job.reel_name,
            content     = job.script or "",
            source      = "posted",
            reel_job_id = job_id,
            tag         = job.category or "uncategorized",
        )
        db.add(entry)
        db.commit()
    except Exception as exc:
        logging.getLogger("diary").warning(f"Auto-save diary failed for job #{job_id}: {exc}")
    finally:
        db.close()


@app.get("/diary", response_class=JSONResponse)
@limiter.limit("60/minute")
async def list_diary(request: Request, _user: str = Depends(require_auth)):
    db      = Session()
    entries = db.query(ReelDraft).order_by(ReelDraft.updated_at.desc()).all()
    db.close()
    return [e.as_dict() for e in entries]


@app.post("/diary", response_class=JSONResponse)
@limiter.limit("20/minute")
async def save_draft(
    request: Request,
    title:   str = Form(...),
    content: str = Form(...),
    tag:     str = Form(""),
    _user: str   = Depends(require_auth),
):
    db    = Session()
    entry = ReelDraft(
        title   = title.strip() or "Untitled",
        content = content,
        source  = "draft",
        tag     = tag.strip() or None,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    result = entry.as_dict()
    db.close()
    return result


@app.patch("/diary/{entry_id}", response_class=JSONResponse)
@limiter.limit("20/minute")
async def update_draft(
    request: Request,
    entry_id: int,
    title:    str = Form(""),
    content:  str = Form(""),
    tag:      str = Form(""),
    _user: str    = Depends(require_auth),
):
    db    = Session()
    entry = db.query(ReelDraft).filter(ReelDraft.id == entry_id).first()
    if not entry:
        db.close()
        raise HTTPException(404, "Diary entry not found")
    if title.strip():
        entry.title   = title.strip()
    if content:
        entry.content = content
    if tag.strip():
        entry.tag = tag.strip()
    entry.updated_at = datetime.utcnow()
    db.commit()
    result = entry.as_dict()
    db.close()
    return result


@app.delete("/diary/{entry_id}", response_class=JSONResponse)
@limiter.limit("20/minute")
async def delete_diary_entry(request: Request, entry_id: int, _user: str = Depends(require_auth)):
    db    = Session()
    entry = db.query(ReelDraft).filter(ReelDraft.id == entry_id).first()
    if not entry:
        db.close()
        raise HTTPException(404, "Diary entry not found")
    db.delete(entry)
    db.commit()
    db.close()
    return {"ok": True}