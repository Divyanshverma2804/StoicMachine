"""
studio.py — API for reel templates and re-rendering.

    GET    /templates                 list (+ which one is the default)
    GET    /templates/options         files and ranges for the editor
    GET    /templates/{id}            one template with its full settings
    POST   /templates                 create (optionally copying another)
    PUT    /templates/{id}            save name / notes / settings
    POST   /templates/{id}/default    make it the default
    DELETE /templates/{id}            delete (not the default)
    POST   /jobs/{id}/rerender        render again, optionally with another template
"""
import json
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request

from .auth import require_auth
from .models import Session, ReelJob, ReelTemplate, JobStatus
from . import reel_templates as rt
from .media import remove_stages

log = logging.getLogger("studio")
router = APIRouter(dependencies=[Depends(require_auth)])

# Stage files a re-render can throw away
VOICE_STAGE = ("voice.mp3", "voice.json")
VISUAL_STAGE = ("visual.json",)


async def _body(request: Request) -> dict:
    try:
        data = await request.json()
    except ValueError:
        raise HTTPException(400, "Send JSON.")
    if not isinstance(data, dict):
        raise HTTPException(400, "Send a JSON object.")
    return data


def _clean_name(name) -> str:
    name = " ".join(str(name or "").split())[:80]
    if not name:
        raise HTTPException(400, "Give the template a name.")
    return name


def _full(tpl: ReelTemplate) -> dict:
    try:
        overrides = json.loads(tpl.settings_json or "{}")
    except ValueError:
        overrides = {}
    settings, warnings = rt.normalize(overrides)
    return {**tpl.as_dict(), "settings": settings, "warnings": warnings}


def _get(db, template_id: int) -> ReelTemplate:
    tpl = db.query(ReelTemplate).filter(ReelTemplate.id == template_id).first()
    if not tpl:
        raise HTTPException(404, "Template not found.")
    return tpl


def _name_taken(db, name: str, except_id: int | None = None) -> bool:
    q = db.query(ReelTemplate).filter(ReelTemplate.name == name)
    if except_id:
        q = q.filter(ReelTemplate.id != except_id)
    return q.first() is not None


@router.get("/templates")
def list_templates():
    db = Session()
    try:
        default = rt.ensure_default(db)
        rows = db.query(ReelTemplate).order_by(ReelTemplate.is_default.desc(), ReelTemplate.name).all()
        counts = {}
        for (tid,) in db.query(ReelJob.template_id).all():
            key = tid or default.id
            counts[key] = counts.get(key, 0) + 1
        return {
            "default_id": default.id,
            "templates": [{**t.as_dict(), "jobs": counts.get(t.id, 0)} for t in rows],
        }
    finally:
        db.close()


@router.get("/templates/options")
def template_options():
    return rt.options()


@router.get("/templates/audio")
def template_audio(path: str):
    """Play a music / sound / voice file in the editor. Only files the editor offers."""
    from fastapi.responses import FileResponse
    opts = rt.options()
    if path not in opts["audio"] and path not in opts["voices"]:
        raise HTTPException(404, "Not an available audio file.")
    return FileResponse(str(rt.PROJECT_DIR / path))


@router.get("/templates/{template_id}")
def get_template(template_id: int):
    db = Session()
    try:
        return _full(_get(db, template_id))
    finally:
        db.close()


@router.post("/templates")
async def create_template(request: Request):
    data = await _body(request)
    db = Session()
    try:
        name = _clean_name(data.get("name"))
        if _name_taken(db, name):
            raise HTTPException(409, f"A template called '{name}' already exists.")
        overrides = {}
        if data.get("copy_from"):
            src = _get(db, int(data["copy_from"]))
            overrides = json.loads(src.settings_json or "{}")
        if isinstance(data.get("settings"), dict):
            overrides = data["settings"]
        settings, warnings = rt.normalize(overrides)
        tpl = ReelTemplate(name=name, notes=str(data.get("notes") or "")[:2000],
                           settings_json=json.dumps(rt.diff(settings)), is_default=False)
        db.add(tpl)
        db.commit()
        log.info(f"[studio] template created: {name}")
        return {**_full(tpl), "warnings": warnings}
    finally:
        db.close()


@router.put("/templates/{template_id}")
async def update_template(template_id: int, request: Request):
    data = await _body(request)
    db = Session()
    try:
        tpl = _get(db, template_id)
        warnings: list[str] = []
        if "name" in data:
            name = _clean_name(data["name"])
            if _name_taken(db, name, except_id=tpl.id):
                raise HTTPException(409, f"A template called '{name}' already exists.")
            tpl.name = name
        if "notes" in data:
            tpl.notes = str(data["notes"] or "")[:2000]
        if "settings" in data:
            if not isinstance(data["settings"], dict):
                raise HTTPException(400, "settings must be an object.")
            settings, warnings = rt.normalize(data["settings"])
            tpl.settings_json = json.dumps(rt.diff(settings))
        tpl.updated_at = datetime.utcnow()
        db.commit()
        return {**_full(tpl), "warnings": warnings}
    finally:
        db.close()


@router.post("/templates/{template_id}/default")
def make_default(template_id: int):
    db = Session()
    try:
        tpl = _get(db, template_id)
        db.query(ReelTemplate).update({ReelTemplate.is_default: False})
        tpl.is_default = True
        db.commit()
        return {"ok": True, "default_id": tpl.id}
    finally:
        db.close()


@router.delete("/templates/{template_id}")
def delete_template(template_id: int):
    db = Session()
    try:
        tpl = _get(db, template_id)
        if tpl.is_default:
            raise HTTPException(409, "This is the default template. Make another one the default first.")
        moved = (db.query(ReelJob).filter(ReelJob.template_id == tpl.id)
                 .update({ReelJob.template_id: None}))
        db.delete(tpl)
        db.commit()
        return {"ok": True, "jobs_moved_to_default": moved}
    finally:
        db.close()


@router.post("/jobs/{job_id}/rerender")
async def rerender_job(job_id: int, request: Request):
    """
    Render a reel again. Body (all optional):
      template_id:      new template id, or null for the default; omit to keep
      fresh_voice:      true = generate the voice again (otherwise it's reused
                        when the script and voice settings haven't changed)
      fresh_background: true = pick new background images
    """
    data = await _body(request)
    db = Session()
    try:
        job = db.query(ReelJob).filter(ReelJob.id == job_id).first()
        if not job:
            raise HTTPException(404, "Job not found.")
        if job.status in (JobStatus.rendering, JobStatus.uploading):
            raise HTTPException(409, f"It's {job.status.value} right now. Try again when it's finished.")
        if job.status == JobStatus.done:
            raise HTTPException(409, "Already uploaded to YouTube.")
        if "template_id" in data:
            tid = data["template_id"]
            if tid not in (None, ""):
                _get(db, int(tid))
                job.template_id = int(tid)
            else:
                job.template_id = None
        if data.get("fresh_voice"):
            remove_stages(job.id, VOICE_STAGE)
        if data.get("fresh_background"):
            remove_stages(job.id, VISUAL_STAGE)
        job.status = JobStatus.pending
        job.retry_count = 0
        job.error_msg = None
        job.updated_at = datetime.utcnow()
        db.commit()
        log.info(f"[studio] job #{job.id} queued for re-render (template={job.template_id})")
        return {"ok": True, "job": job.as_dict()}
    finally:
        db.close()
