import os
import re
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")


def _norm(key: str, default: str = "") -> str:
    v = str(os.getenv(key) or "").strip()
    if not v or re.fullmatch(r"(undefined|null)", v, re.I):
        return default
    return v


def _int(key: str, default: int, lo: int, hi: int) -> int:
    try:
        return max(lo, min(hi, int(os.getenv(key) or default)))
    except (TypeError, ValueError):
        return default


BOT_START_VIDEO_FILENAME = "7832875623785623.mp4"


def _resolve_video_path() -> str:
    from_env = _norm("BOT_START_VIDEO_PATH")
    if from_env and Path(from_env).exists():
        return from_env
    base = Path(__file__).parent.parent
    for rel in (f"dist/{BOT_START_VIDEO_FILENAME}", f"public/{BOT_START_VIDEO_FILENAME}"):
        p = base / rel
        if p.exists():
            return str(p)
    return ""


def _jwt_secret() -> str:
    raw = _norm("JWT_SECRET")
    if raw.startswith('"') and raw.endswith('"'):
        raw = raw[1:-1].strip()
    elif raw.startswith("'") and raw.endswith("'"):
        raw = raw[1:-1].strip()
    return raw or "dev-secret-change-in-prod"


class _Config:
    database_url: str = _norm("DATABASE_URL")
    pg_pool_min: int = 1
    pg_pool_max: int = _int("PG_POOL_MAX", 5, 1, 50)

    jwt_secret: str = _jwt_secret()

    bot_token: str = _norm("BOT_TOKEN")
    web_app_url: str = _norm("WEB_APP_URL")

    bot_start_video_path: str = _resolve_video_path()
    bot_start_video_url: str = _norm(
        "BOT_START_VIDEO_URL",
        f"{(_norm('WEB_APP_URL') or 'https://neiron.space').rstrip('/')}/{BOT_START_VIDEO_FILENAME}",
    )

    telegraph_terms_url: str = _norm(
        "TELEGRAPH_TERMS_URL",
        "https://telegra.ph/Polzovatelskoe-soglashenie--NEIRON-05-03",
    )
    telegraph_privacy_url: str = _norm(
        "TELEGRAPH_PRIVACY_URL",
        "https://telegra.ph/Politika-konfidencialnosti--NEIRON-05-03",
    )

    initial_coins: int = _int("INITIAL_COINS", 20, 0, 100_000)


settings = _Config()
