"""
auth.py — portal login.

Installed PWAs (especially on iPhone) handle the browser's HTTP Basic Auth popup
badly: it re-prompts on every launch, and service workers / push can't use it.
So the portal logs in once with a form and keeps a signed, HttpOnly session cookie
(90 days by default). HTTP Basic is still accepted for scripts/curl, but the
server no longer sends `WWW-Authenticate`, so browsers never show the popup.

The session secret comes from SESSION_SECRET, or is generated once and stored in
data/session_secret (so logins survive container restarts). Changing
PORTAL_PASSWORD invalidates every existing session.
"""
import base64, hashlib, hmac, os, secrets, time

from fastapi import HTTPException, Request

PORTAL_USER     = os.environ.get("PORTAL_USER",     "admin")
PORTAL_PASSWORD = os.environ.get("PORTAL_PASSWORD", "reelforge")
SESSION_DAYS    = int(os.environ.get("SESSION_DAYS", "90"))
COOKIE_NAME     = "rf_session"
# auto: Secure flag when the request came over HTTPS (directly or via a tunnel/proxy)
COOKIE_SECURE   = os.environ.get("COOKIE_SECURE", "auto").lower()

_DATA_DIR = os.path.dirname(os.environ.get("DB_PATH", "data/reelforge.db")) or "."


def _load_secret() -> bytes:
    env = os.environ.get("SESSION_SECRET", "").strip()
    if env:
        return env.encode()
    path = os.path.join(_DATA_DIR, "session_secret")
    try:
        with open(path, "rb") as f:
            val = f.read().strip()
            if val:
                return val
    except FileNotFoundError:
        pass
    val = secrets.token_urlsafe(48).encode()
    os.makedirs(_DATA_DIR, exist_ok=True)
    with open(path, "wb") as f:
        f.write(val)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return val


_SECRET = None


def _key() -> bytes:
    global _SECRET
    if _SECRET is None:
        _SECRET = _load_secret()
    # Bind sessions to the current password: changing it logs everyone out
    return hashlib.sha256(_SECRET + b"|" + PORTAL_PASSWORD.encode()).digest()


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def make_session(user: str) -> str:
    payload = _b64(f"{user}|{int(time.time()) + SESSION_DAYS * 86400}".encode())
    sig = _b64(hmac.new(_key(), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{sig}"


def read_session(token: str | None) -> str | None:
    if not token or "." not in token:
        return None
    payload, sig = token.rsplit(".", 1)
    good = _b64(hmac.new(_key(), payload.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, good):
        return None
    try:
        user, exp = _unb64(payload).decode().rsplit("|", 1)
        if int(exp) < time.time():
            return None
    except (ValueError, UnicodeDecodeError):
        return None
    return user


def check_password(user: str, password: str) -> bool:
    ok_user = secrets.compare_digest(user.encode(), PORTAL_USER.encode())
    ok_pass = secrets.compare_digest(password.encode(), PORTAL_PASSWORD.encode())
    return ok_user and ok_pass


def _basic_user(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("basic "):
        return None
    try:
        user, _, pw = base64.b64decode(header[6:]).decode().partition(":")
    except (ValueError, UnicodeDecodeError):
        return None
    return user if check_password(user, pw) else None


def require_auth(request: Request) -> str:
    user = read_session(request.cookies.get(COOKIE_NAME)) or _basic_user(request)
    if not user:
        # Deliberately no WWW-Authenticate header: the SPA shows its own login screen
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user


def is_https(request: Request) -> bool:
    if COOKIE_SECURE in ("1", "true", "yes"):
        return True
    if COOKIE_SECURE in ("0", "false", "no"):
        return False
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    return proto.split(",")[0].strip() == "https"


def set_session_cookie(response, request: Request, user: str):
    response.set_cookie(
        COOKIE_NAME, make_session(user),
        max_age=SESSION_DAYS * 86400, httponly=True, samesite="lax",
        secure=is_https(request), path="/",
    )


def clear_session_cookie(response):
    response.delete_cookie(COOKIE_NAME, path="/")
