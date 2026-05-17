import re
from datetime import datetime, timedelta, timezone

import jwt

from .config import settings

_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.I,
)


def _normalize_uuid(raw: str) -> str | None:
    s = str(raw).strip().lower()
    if _UUID_RE.match(s):
        return s
    compact = s.replace("-", "")
    if len(compact) == 32 and re.fullmatch(r"[0-9a-f]{32}", compact):
        return f"{compact[:8]}-{compact[8:12]}-{compact[12:16]}-{compact[16:20]}-{compact[20:]}"
    return None


def sign_tokens(user_id: str) -> dict:
    sub = _normalize_uuid(str(user_id))
    if not sub:
        raise ValueError(f"Invalid user_id for JWT: {user_id!r}")

    now = datetime.now(tz=timezone.utc)
    secret = settings.jwt_secret

    token = jwt.encode(
        {"sub": sub, "iat": now, "exp": now + timedelta(days=7)},
        secret,
        algorithm="HS256",
    )
    refresh_token = jwt.encode(
        {"sub": sub, "type": "refresh", "iat": now, "exp": now + timedelta(days=30)},
        secret,
        algorithm="HS256",
    )
    return {"token": token, "refreshToken": refresh_token}
