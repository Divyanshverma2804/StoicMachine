"""
webpush.py — native push notifications to the installed portal PWA.

Uses the standard Web Push protocol: the browser vendor's push service (Google FCM
for Chrome/Android, Apple for iPhone, Mozilla for Firefox) delivers it, so it's free
and works with the app closed. Requirements:
  • the portal must be served over HTTPS (Cloudflare Tunnel / Tailscale, see docs)
  • iPhone: iOS 16.4+ and the portal must be added to the Home Screen first

VAPID keys (identify this server to the push services) are generated on first use
and stored in data/vapid_private.pem. Set VAPID_SUBJECT to "mailto:you@example.com"
(Apple rejects pushes whose subject isn't a real mailto: or https: URL).
"""
import os, json, logging, base64, threading

from .models import Session, PushSubscription

log = logging.getLogger("webpush")

_DATA_DIR     = os.path.dirname(os.environ.get("DB_PATH", "data/reelforge.db")) or "."
_KEY_PATH     = os.path.join(_DATA_DIR, "vapid_private.pem")
VAPID_SUBJECT = os.environ.get("VAPID_SUBJECT", "").strip() or "mailto:admin@example.com"

_lock = threading.Lock()
_public_key_b64: str | None = None


def _ensure_keys() -> str:
    """Returns the applicationServerKey (base64url, uncompressed P-256 point)."""
    global _public_key_b64
    with _lock:
        if _public_key_b64:
            return _public_key_b64
        from py_vapid import Vapid
        from cryptography.hazmat.primitives import serialization
        if os.path.exists(_KEY_PATH):
            v = Vapid.from_file(_KEY_PATH)
        else:
            os.makedirs(_DATA_DIR, exist_ok=True)
            v = Vapid()
            v.generate_keys()
            v.save_key(_KEY_PATH)
            try:
                os.chmod(_KEY_PATH, 0o600)
            except OSError:
                pass
            log.info(f"[webpush] generated VAPID keys at {_KEY_PATH}")
        raw = v.public_key.public_bytes(serialization.Encoding.X962,
                                        serialization.PublicFormat.UncompressedPoint)
        _public_key_b64 = base64.urlsafe_b64encode(raw).decode().rstrip("=")
        return _public_key_b64


def public_key() -> str:
    return _ensure_keys()


def subscribe(info: dict, user_agent: str = "") -> int:
    endpoint = info.get("endpoint", "")
    keys = info.get("keys") or {}
    if not endpoint.startswith("https://") or not keys.get("p256dh") or not keys.get("auth"):
        raise ValueError("invalid push subscription")
    db = Session()
    try:
        row = db.query(PushSubscription).filter_by(endpoint=endpoint).first()
        if row is None:
            row = PushSubscription(endpoint=endpoint)
            db.add(row)
        row.p256dh, row.auth, row.user_agent = keys["p256dh"], keys["auth"], user_agent[:250]
        db.commit()
        return db.query(PushSubscription).count()
    finally:
        db.close()


def unsubscribe(endpoint: str):
    db = Session()
    try:
        db.query(PushSubscription).filter_by(endpoint=endpoint).delete()
        db.commit()
    finally:
        db.close()


def count() -> int:
    db = Session()
    try:
        return db.query(PushSubscription).count()
    finally:
        db.close()


def send_all(title: str, body: str, url: str = "/", tag: str | None = None) -> int:
    """Push to every subscribed device. Dead subscriptions (404/410) are removed.
    Returns how many devices accepted it. Never raises."""
    try:
        from pywebpush import webpush, WebPushException
        _ensure_keys()
    except Exception as e:
        log.warning(f"[webpush] unavailable: {e}")
        return 0

    payload = json.dumps({"title": title, "body": body, "url": url, "tag": tag})
    db = Session()
    sent = 0
    try:
        for sub in db.query(PushSubscription).all():
            try:
                webpush(
                    subscription_info=sub.info(),
                    data=payload,
                    vapid_private_key=_KEY_PATH,
                    vapid_claims={"sub": VAPID_SUBJECT},
                    ttl=24 * 3600,
                    timeout=10,
                )
                sent += 1
            except WebPushException as e:
                status = getattr(e.response, "status_code", None)
                if status in (404, 410):
                    log.info(f"[webpush] removing expired subscription #{sub.id}")
                    db.delete(sub)
                else:
                    log.warning(f"[webpush] push to #{sub.id} failed ({status}): {e}")
            except Exception as e:
                log.warning(f"[webpush] push to #{sub.id} failed: {e}")
        db.commit()
    finally:
        db.close()
    return sent
