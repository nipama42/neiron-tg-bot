"""
Хранилище bot-login сессий в PostgreSQL.

neiron-be создаёт строку через GET /auth/telegram/bot-login-url.
Бот заполняет jwt_token / refresh_token / user_json и меняет status → 'ok'.
neiron-be читает результат через GET /auth/telegram/bot-login-poll.
"""

import json
import logging
from dataclasses import dataclass
from typing import Any

from .db import get_pool

logger = logging.getLogger(__name__)


@dataclass
class PendingSession:
    token: str
    partner_slug: str | None


async def fetch_pending_session(token: str) -> PendingSession | None:
    """
    Единый запрос: проверяет существование И возвращает partner_slug.
    Исключает TOCTOU между двумя отдельными проверками.
    """
    pool = await get_pool()
    row = await pool.fetchrow(
        """
        SELECT token, partner_slug
          FROM bot_login_sessions
         WHERE token      = $1
           AND status     = 'pending'
           AND expires_at > now()
        """,
        token,
    )
    if not row:
        return None
    return PendingSession(token=row["token"], partner_slug=row["partner_slug"])


async def complete_bot_login_session(
    token: str,
    jwt_token: str,
    refresh_token: str,
    user_json: dict[str, Any],
) -> bool:
    """
    Атомарно переводит сессию pending → ok и сохраняет токены.
    Возвращает True только если строка была обновлена (т.е. сессия ещё не истекла).
    Гарантия идемпотентности: повторный вызов вернёт False (status уже не 'pending').
    """
    pool = await get_pool()
    result = await pool.execute(
        """
        UPDATE bot_login_sessions
           SET status        = 'ok',
               jwt_token     = $2,
               refresh_token = $3,
               user_json     = $4::jsonb
         WHERE token      = $1
           AND status     = 'pending'
           AND expires_at > now()
        """,
        token,
        jwt_token,
        refresh_token,
        json.dumps(user_json),
    )
    # asyncpg возвращает строку "UPDATE N"
    return result == "UPDATE 1"
