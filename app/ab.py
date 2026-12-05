"""
ab.py — A/B versions: the same script rendered with different templates.

Versions share an `ab_group`; each has a `variant` letter (A, B, …). While more
than one version is left, none of them can be uploaded: you pick a winner in
review and the others are deleted. YouTube has no A/B test for Shorts and two
uploads of one script would be duplicate content, so the choice happens here
and analytics compare templates over time.
"""
import logging
import os
import shutil
import uuid

from .models import ReelJob, JobStatus
from .media import stage_dir

log = logging.getLogger("ab")

LETTERS = "ABCD"
VOICE_FILES = ("voice.mp3", "voice.json")


def new_group() -> str:
    return uuid.uuid4().hex[:12]


def members(db, group: str) -> list[ReelJob]:
    if not group:
        return []
    return db.query(ReelJob).filter(ReelJob.ab_group == group).order_by(ReelJob.variant, ReelJob.id).all()


def undecided(db, job: ReelJob) -> bool:
    """True while this job has sibling versions and no winner was picked."""
    if not job.ab_group:
        return False
    return db.query(ReelJob).filter(ReelJob.ab_group == job.ab_group, ReelJob.id != job.id).count() > 0


def next_letter(db, group: str) -> str | None:
    used = {j.variant for j in members(db, group)}
    return next((c for c in LETTERS if c not in used), None)


def copy_from(original: ReelJob, **changes) -> ReelJob:
    """A new pending job with the same script and settings as `original`."""
    fields = dict(
        batch_id=original.batch_id, reel_name=original.reel_name, script=original.script,
        sections_json=original.sections_json, category=original.category, privacy=original.privacy,
        voice=original.voice, source=original.source, template_id=original.template_id,
        series_id=original.series_id,
        status=JobStatus.pending, upload_time=None,
    )
    fields.update(changes)
    return ReelJob(**fields)


def tidy(db, group: str | None) -> None:
    """A group with one version left is just a normal reel again."""
    if not group:
        return
    left = members(db, group)
    if len(left) == 1:
        left[0].ab_group = None
        left[0].variant = None


def share_voice(db, job: ReelJob) -> bool:
    """
    Before rendering a version, borrow a sibling's saved voice take. The renderer
    only uses it if the script and voice settings match (its key checks that), so
    a B version that changes only the look skips the slow Chatterbox step.
    """
    if not job.ab_group:
        return False
    dest = stage_dir(job.id)
    if all(os.path.isfile(os.path.join(dest, f)) for f in VOICE_FILES):
        return False
    for sib in members(db, job.ab_group):
        if sib.id == job.id:
            continue
        src = stage_dir(sib.id)
        if all(os.path.isfile(os.path.join(src, f)) for f in VOICE_FILES):
            os.makedirs(dest, exist_ok=True)
            for f in VOICE_FILES:
                shutil.copy2(os.path.join(src, f), os.path.join(dest, f))
            log.info(f"[ab] job #{job.id} borrows the voice take of #{sib.id}")
            return True
    return False


def _flat(d: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(_flat(v, key + "."))
        else:
            out[key] = v
    return out


def differences(settings: list[dict]) -> list[dict]:
    """Settings that differ between versions: [{key, values: [v_A, v_B, …]}]."""
    flats = [_flat(s) for s in settings]
    keys = sorted(set().union(*flats)) if flats else []
    out = []
    for k in keys:
        vals = [f.get(k) for f in flats]
        if any(v != vals[0] for v in vals[1:]):
            out.append({"key": k, "values": vals})
    return out
