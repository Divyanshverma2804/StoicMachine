"""
media.py — helpers for rendered reel files.

Each reel `output/<name>.mp4` can have a poster frame `output/<name>.jpg`
(made on demand with ffmpeg) used by the phone review feed so the list loads
instantly instead of fetching every video.
"""
import os, subprocess, logging

log = logging.getLogger("media")

THUMB_AT_SECONDS = float(os.environ.get("THUMB_AT_SECONDS", "1.2"))   # just after the hook appears


def thumb_path(video_path: str) -> str:
    return os.path.splitext(video_path)[0] + ".jpg"


def thumbnail_for(video_path: str) -> str | None:
    """Return the poster JPEG path, creating it if needed. None if ffmpeg fails."""
    out = thumb_path(video_path)
    if os.path.isfile(out) and os.path.getmtime(out) >= os.path.getmtime(video_path):
        return out
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-ss", str(THUMB_AT_SECONDS), "-i", video_path,
             "-frames:v", "1", "-vf", "scale=540:-1", "-q:v", "4", out],
            check=True, capture_output=True, timeout=30,
        )
        return out if os.path.isfile(out) else None
    except (subprocess.SubprocessError, FileNotFoundError) as e:
        log.warning(f"[media] thumbnail failed for {video_path}: {e}")
        return None


def stage_dir(job_id: int) -> str:
    """Per-job folder for saved render stages (voice audio, word timings, images)."""
    return os.path.join(os.environ.get("OUTPUT_FOLDER", "output"), "_stages", f"job_{int(job_id)}")


def remove_stages(job_id: int, files: tuple[str, ...] | None = None) -> None:
    """Delete a job's saved stages: all of them, or only the named files."""
    import shutil
    d = stage_dir(job_id)
    if not os.path.isdir(d):
        return
    if files is None:
        shutil.rmtree(d, ignore_errors=True)
        return
    for name in files:
        try:
            os.remove(os.path.join(d, name))
        except OSError:
            pass


def remove_media(video_path: str | None) -> int:
    """Delete a rendered video and its thumbnail. Returns bytes freed."""
    freed = 0
    if not video_path:
        return 0
    for p in (video_path, thumb_path(video_path)):
        try:
            if os.path.isfile(p):
                freed += os.path.getsize(p)
                os.remove(p)
        except OSError as e:
            log.warning(f"[media] could not delete {p}: {e}")
    return freed
