"""
Минимальный сервис пользователей для Telegram-бота.
Только функции, которые непосредственно использует бот.
"""

import json
import logging
import re
import secrets
import uuid
from typing import Any

import asyncpg

from .config import settings
from .db import get_pool

logger = logging.getLogger(__name__)

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.I,
)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _row_to_user(row: asyncpg.Record) -> dict[str, Any]:
    """asyncpg.Record → plain dict (snake_case → camelCase для совместимости с JS-слоем)."""
    if row is None:
        return {}
    d = dict(row)
    return {
        "id": d.get("id"),
        "createdAt": d.get("created_at"),
        "updatedAt": d.get("updated_at"),
        "email": d.get("email"),
        "login": d.get("login"),
        "telegramId": d.get("telegram_id"),
        "telegramUsername": d.get("telegram_username"),
        "telegramFirstName": d.get("telegram_first_name"),
        "passwordHash": d.get("password_hash"),
        "registrationChannel": d.get("registration_channel"),
        "coinsBalance": d.get("coins_balance"),
        "referralCode": d.get("referral_code"),
        "referredByUserId": d.get("referred_by_user_id"),
        "referralSource": d.get("referral_source"),
        "partnerId": d.get("partner_id"),
        "publicTag": d.get("public_tag"),
        "displayName": d.get("display_name"),
        "avatarUrl": d.get("avatar_url"),
        "subscriptionTier": d.get("subscription_tier") or "free",
        "profileLikesCount": d.get("profile_likes_count") or 0,
        "isAdmin": bool(d.get("is_admin")),
        "shareByDefault": d.get("share_by_default"),
        "hasCompletedFirstGeneration": d.get("has_completed_first_generation"),
        "hasCompletedFirstPurchase": d.get("has_completed_first_purchase"),
        "purchasesCount": d.get("purchases_count"),
        "likedPublicGenerations": d.get("liked_public_generations") or [],
        "activeGenerationUntil": d.get("active_generation_until"),
    }


def to_auth_user_dto(user: dict[str, Any]) -> dict[str, Any]:
    tg_num = user.get("telegramId")
    try:
        tg_num = int(tg_num) if tg_num is not None else None
    except (TypeError, ValueError):
        tg_num = None

    created = user.get("createdAt")
    created_iso = created.isoformat() if hasattr(created, "isoformat") else str(created or "")

    liked = user.get("likedPublicGenerations") or []

    return {
        "id": user["id"],
        "telegramId": tg_num,
        "tgUsername": user.get("telegramUsername") or "",
        "tgFirstName": user.get("telegramFirstName") or "",
        "email": user.get("email"),
        "login": user.get("login"),
        "creditsBalance": user.get("coinsBalance"),
        "shareByDefault": user.get("shareByDefault"),
        "referralCode": user.get("referralCode"),
        "createdAt": created_iso,
        "hasCompletedFirstGeneration": user.get("hasCompletedFirstGeneration"),
        "hasCompletedFirstPurchase": user.get("hasCompletedFirstPurchase"),
        "purchasesCount": user.get("purchasesCount"),
        "displayName": user.get("displayName"),
        "avatarUrl": user.get("avatarUrl"),
        "subscriptionTier": user.get("subscriptionTier") or "free",
        "profileLikesCount": user.get("profileLikesCount") or 0,
        "likedPublicGenerationIds": [str(x) for x in liked],
        "isAdmin": bool(user.get("isAdmin")),
    }


async def _allocate_referral_code(conn: asyncpg.Connection) -> str:
    for _ in range(24):
        code = "".join(secrets.choice(ALPHABET) for _ in range(8))
        row = await conn.fetchrow("SELECT 1 FROM users WHERE referral_code = $1", code)
        if not row:
            return code
    raise RuntimeError("Could not allocate referral code after 24 attempts")


async def _find_partner_id_by_code(conn: asyncpg.Connection, raw: str) -> str | None:
    c = raw.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{8}", c):
        return None
    row = await conn.fetchrow(
        "SELECT id FROM partners WHERE UPPER(partner_code) = $1 AND status = 'active' LIMIT 1",
        c,
    )
    return row["id"] if row else None


async def _find_partner_by_slug(conn: asyncpg.Connection, slug: str) -> dict | None:
    row = await conn.fetchrow(
        "SELECT id, slug, name, user_id FROM partners WHERE lower(slug) = lower($1) LIMIT 1",
        slug.strip(),
    )
    return dict(row) if row else None


async def _find_user_by_referral_code(conn: asyncpg.Connection, code: str) -> dict | None:
    c = code.strip().upper()
    row = await conn.fetchrow("SELECT * FROM users WHERE referral_code = $1 LIMIT 1", c)
    return _row_to_user(row) if row else None


async def _resolve_referral_on_signup(
    conn: asyncpg.Connection,
    ref_code: str | None = None,
    partner_slug: str | None = None,
    partner_code: str | None = None,
    telegram_start_code: str | None = None,
) -> tuple[str | None, str | None, str]:
    """Returns (referred_by_user_id, partner_id, referral_source)."""
    referred_by_user_id = None
    partner_id = None
    referral_source = "ORGANIC"

    resolved_partner_id = None
    if partner_code:
        resolved_partner_id = await _find_partner_id_by_code(conn, partner_code)
    if not resolved_partner_id and partner_slug:
        resolved_partner_id = await _find_partner_id_by_code(conn, partner_slug)
        if not resolved_partner_id:
            p = await _find_partner_by_slug(conn, partner_slug)
            if p:
                resolved_partner_id = p["id"]
    if not resolved_partner_id and telegram_start_code:
        resolved_partner_id = await _find_partner_id_by_code(conn, telegram_start_code)

    if ref_code:
        inviter = await _find_user_by_referral_code(conn, ref_code)
        if inviter:
            referred_by_user_id = inviter["id"]
            referral_source = "REF_CODE"

    if not referred_by_user_id and telegram_start_code:
        partner_hit = await _find_partner_id_by_code(conn, telegram_start_code)
        if not partner_hit:
            inviter = await _find_user_by_referral_code(conn, telegram_start_code)
            if inviter:
                referred_by_user_id = inviter["id"]
                referral_source = "REF_CODE"

    if resolved_partner_id:
        partner_id = resolved_partner_id
        if referral_source == "ORGANIC":
            referral_source = "PARTNER"

    return referred_by_user_id, partner_id, referral_source


# ── Public API ────────────────────────────────────────────────────────────────

async def find_user_by_telegram_id(telegram_id: int | str) -> dict[str, Any] | None:
    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT * FROM users WHERE telegram_id = $1 LIMIT 1",
        str(telegram_id),
    )
    return _row_to_user(row) if row else None


async def sync_telegram_user_data(user_id: str, tg_user) -> None:
    """Обновляет username/first_name если изменились."""
    pool = await get_pool()
    username = getattr(tg_user, "username", None)
    first_name = getattr(tg_user, "first_name", None)
    await pool.execute(
        """
        UPDATE users
           SET telegram_username   = COALESCE($1, telegram_username),
               telegram_first_name = COALESCE($2, telegram_first_name),
               updated_at          = now()
         WHERE id = $3
           AND (
               telegram_username IS DISTINCT FROM COALESCE($1, telegram_username)
               OR telegram_first_name IS DISTINCT FROM COALESCE($2, telegram_first_name)
           )
        """,
        username,
        first_name,
        user_id,
    )


async def _log_site_event(kind: str, user_id: str, label: str, meta: dict) -> None:
    try:
        pool = await get_pool()
        await pool.execute(
            "INSERT INTO site_events (kind, user_id, label, meta) VALUES ($1, $2, $3, $4::jsonb)",
            kind,
            user_id,
            label,
            json.dumps(meta),
        )
    except Exception as e:
        logger.warning("log_site_event failed: %s", e)


async def create_user_from_telegram(tg_user, signup_meta: dict | None = None) -> dict[str, Any]:
    """Создаёт нового пользователя из Telegram или возвращает существующего."""
    meta = signup_meta or {}
    telegram_id = str(tg_user.id)

    existing = await find_user_by_telegram_id(telegram_id)
    if existing:
        return existing

    pool = await get_pool()

    async with pool.acquire() as conn:
        async with conn.transaction():
            referred_by, partner_id, referral_source = await _resolve_referral_on_signup(
                conn,
                ref_code=meta.get("refCode"),
                partner_slug=meta.get("partnerSlug"),
                partner_code=meta.get("partnerCode"),
                telegram_start_code=meta.get("telegramStartCode"),
            )

            # Запрет самореферала
            if referred_by:
                inv_row = await conn.fetchrow(
                    "SELECT telegram_id FROM users WHERE id = $1 LIMIT 1", referred_by
                )
                if inv_row and str(inv_row["telegram_id"]) == telegram_id:
                    referred_by = None
                    referral_source = "PARTNER" if partner_id else "ORGANIC"

            referral_code = await _allocate_referral_code(conn)
            new_id = str(uuid.uuid4())

            await conn.execute(
                """
                INSERT INTO users (
                    id, telegram_id, telegram_username, telegram_first_name,
                    registration_channel, coins_balance, referral_code,
                    referred_by_user_id, referral_source, partner_id,
                    ledger, public_portfolio, used_promo_codes
                ) VALUES (
                    $1, $2, $3, $4, 'TELEGRAM',
                    $5, $6, $7, $8, $9,
                    '[]'::jsonb, '[]'::jsonb, '[]'::jsonb
                )
                """,
                new_id,
                telegram_id,
                getattr(tg_user, "username", None),
                getattr(tg_user, "first_name", None),
                settings.initial_coins,
                referral_code,
                referred_by,
                referral_source,
                partner_id,
            )

            row = await conn.fetchrow("SELECT * FROM users WHERE id = $1", new_id)
            user = _row_to_user(row)

    username_str = getattr(tg_user, "username", None) or telegram_id
    await _log_site_event(
        "registration", user["id"], f"Telegram: {username_str}", {"channel": "TELEGRAM"}
    )

    return user
