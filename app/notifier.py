"""
notifier.py — one notify() call, delivered to every channel that's set up:

  1. Web Push → the installed portal PWA on your phone (primary; see webpush.py).
     Devices subscribe from the portal's Settings screen. Needs HTTPS.
  2. ntfy     → optional backup channel (https://ntfy.sh app), if NTFY_TOPIC is set.
     Handy before HTTPS is set up, since it doesn't need the portal to be reachable.

`path` is an in-app link like "/?view=review&job=12". The PWA opens it directly;
ntfy turns it into PORTAL_PUBLIC_URL + path when PORTAL_PUBLIC_URL is set.

Never raises: a failed notification must not break rendering or uploading.
Sending runs in a background thread so a slow push service can't stall a tick.
"""
import os, logging, threading
import requests

from . import webpush

log = logging.getLogger("notifier")

NTFY_SERVER       = os.environ.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
NTFY_TOPIC        = os.environ.get("NTFY_TOPIC", "").strip()
NTFY_TOKEN        = os.environ.get("NTFY_TOKEN", "").strip()
PORTAL_PUBLIC_URL = os.environ.get("PORTAL_PUBLIC_URL", "").strip().rstrip("/")

REVIEW_PATH = "/?view=review"


def review_url(job_id: int | None = None) -> str:
    """In-app path to the review feed (optionally scrolled to one reel)."""
    return f"{REVIEW_PATH}&job={job_id}" if job_id else REVIEW_PATH


def channels() -> dict:
    return {"webpush_devices": webpush.count(), "ntfy": bool(NTFY_TOPIC)}


def enabled() -> bool:
    c = channels()
    return bool(c["webpush_devices"] or c["ntfy"])


def notify(title: str, message: str, *, tags: str = "", priority: int = 3,
           click: str | None = None, tag: str | None = None, wait: bool = False) -> None:
    t = threading.Thread(target=_send, args=(title, message, tags, priority, click, tag), daemon=True)
    t.start()
    if wait:
        t.join(timeout=30)


def _send(title, message, tags, priority, click, tag):
    try:
        webpush.send_all(title, message, url=click or "/", tag=tag)
    except Exception as e:
        log.warning(f"[notify] web push failed: {e}")
    if NTFY_TOPIC:
        _ntfy(title, message, tags, priority, click)


def _ntfy(title, message, tags, priority, click):
    headers = {"Title": _header_safe(title), "Priority": str(priority)}
    if tags:
        headers["Tags"] = tags
    if click and PORTAL_PUBLIC_URL:
        headers["Click"] = PORTAL_PUBLIC_URL + click if click.startswith("/") else click
    if NTFY_TOKEN:
        headers["Authorization"] = f"Bearer {NTFY_TOKEN}"
    try:
        r = requests.post(f"{NTFY_SERVER}/{NTFY_TOPIC}",
                          data=message.encode("utf-8"), headers=headers, timeout=10)
        r.raise_for_status()
    except Exception as e:
        log.warning(f"[notify] ntfy failed: {e}")


def _header_safe(s: str) -> str:
    try:
        s.encode("latin-1")
        return s
    except UnicodeEncodeError:
        import base64
        return "=?UTF-8?B?" + base64.b64encode(s.encode("utf-8")).decode() + "?="
