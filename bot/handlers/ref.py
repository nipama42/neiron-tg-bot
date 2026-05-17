import asyncio
import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from ..user_service import (
    create_user_from_telegram,
    find_user_by_telegram_id,
    sync_telegram_user_data,
)

logger = logging.getLogger(__name__)
router = Router(name="ref")

_bot_username: str = ""


def set_bot_username(username: str) -> None:
    global _bot_username
    _bot_username = username


def get_bot_username() -> str:
    return _bot_username


@router.message(Command("ref"))
async def cmd_ref(message: Message) -> None:
    tg_user = message.from_user
    if not tg_user:
        return

    try:
        user = await find_user_by_telegram_id(tg_user.id)
        if not user:
            user = await create_user_from_telegram(tg_user, {})
        else:
            asyncio.create_task(sync_telegram_user_data(user["id"], tg_user))

        uname = get_bot_username()
        if not uname:
            await message.answer("Ссылка временно недоступна. Попробуйте позже.")
            return

        link = f"https://t.me/{uname}?start={user['referralCode']}"
        await message.answer(
            "+10 кредитов за каждого приглашённого друга. "
            "Начислим автоматически после того, как он впервые успешно сделает генерацию.\n\n"
            "Отправьте другу эту ссылку — пусть откроет бота и нажмёт Start:\n\n"
            f"{link}"
        )
    except Exception:
        logger.exception("/ref error for user_id=%s", tg_user.id)
        await message.answer("Не удалось получить ссылку. Попробуйте позже.")
