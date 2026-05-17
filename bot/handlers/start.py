import asyncio
import logging
import re
from pathlib import Path

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.filters.command import CommandObject
from aiogram.types import (
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    WebAppInfo,
)

from ..config import settings
from ..jwt_utils import sign_tokens
from ..sessions import complete_bot_login_session, fetch_pending_session
from ..user_service import (
    create_user_from_telegram,
    find_user_by_telegram_id,
    sync_telegram_user_data,
    to_auth_user_dto,
)

logger = logging.getLogger(__name__)
router = Router(name="start")

WELCOME_CAPTION = (
    "👋 Привет! Это бот NEIRON — платформы для генерации AI-медиа.\n\n"
    "Нажмите кнопку ниже, чтобы открыть приложение."
)


def _welcome_markup() -> InlineKeyboardMarkup | None:
    url = settings.web_app_url
    if not url or not url.startswith("https://"):
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(
                text="🚀 Открыть NEIRON",
                web_app=WebAppInfo(url=url),
            )
        ]]
    )


async def _send_welcome(message: Message) -> None:
    """Отправляет приветствие /start: видео-файл → URL → текст."""
    markup = _welcome_markup()

    video_path = settings.bot_start_video_path
    if video_path and Path(video_path).exists():
        try:
            await message.answer_video(
                FSInputFile(video_path, filename="7832875623785623.mp4"),
                caption=WELCOME_CAPTION,
                supports_streaming=True,
                reply_markup=markup,
            )
            return
        except Exception as e:
            logger.warning("sendVideo (file) failed: %s", e)

    video_url = settings.bot_start_video_url
    if video_url:
        try:
            await message.answer_video(
                video_url,
                caption=WELCOME_CAPTION,
                supports_streaming=True,
                reply_markup=markup,
            )
            return
        except Exception as e:
            logger.warning("sendVideo (url) failed: %s", e)

    await message.answer(WELCOME_CAPTION, reply_markup=markup)


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject) -> None:
    args = (command.args or "").strip()
    tg_user = message.from_user

    # ── bot-login flow: /start login_<token> ─────────────────────────────────
    if args.startswith("login_"):
        if not tg_user:
            return

        # Один запрос: проверка существования + получение partner_slug
        session = await fetch_pending_session(args)
        if session is None:
            # Сессия истекла или не существует — показываем приветствие
            await _send_welcome(message)
            return

        try:
            user = await find_user_by_telegram_id(tg_user.id)
            if not user:
                meta = {"partnerSlug": session.partner_slug} if session.partner_slug else {}
                user = await create_user_from_telegram(tg_user, meta)
            else:
                asyncio.create_task(sync_telegram_user_data(user["id"], tg_user))

            tokens = sign_tokens(user["id"])

            # Атомарное завершение: UPDATE ... WHERE status='pending' AND expires_at > now()
            saved = await complete_bot_login_session(
                args,
                jwt_token=tokens["token"],
                refresh_token=tokens["refreshToken"],
                user_json=to_auth_user_dto(user),
            )

            if saved:
                await message.answer(
                    "✅ Авторизация подтверждена!\n\nВернитесь на сайт — вы уже вошли в аккаунт."
                )
            else:
                # Сессия истекла за те ~мс пока мы создавали/находили пользователя
                logger.warning("Bot login session expired mid-flight: %s", args)
                await message.answer(
                    "⏱ Ссылка устарела — она действует только 5 минут.\n\n"
                    "Вернитесь на сайт и запросите новую ссылку для входа."
                )

        except Exception:
            logger.exception("Bot login error for token=%s", args)
            await message.answer("❌ Ошибка авторизации. Попробуйте снова.")
        return

    # ── deep link: 8-символьный partner_code или реферальный код ─────────────
    deep_code = args.upper() if re.fullmatch(r"[A-Z0-9]{8}", args, re.I) else None
    if deep_code and tg_user:
        try:
            user = await find_user_by_telegram_id(tg_user.id)
            if not user:
                await create_user_from_telegram(tg_user, {"telegramStartCode": deep_code})
            else:
                asyncio.create_task(sync_telegram_user_data(user["id"], tg_user))
        except Exception:
            logger.exception("Deep link signup error (code=%s)", deep_code)

    await _send_welcome(message)
