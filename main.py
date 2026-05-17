import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from bot.config import settings
from bot.db import close_pool, create_pool, ping
from bot.handlers import info, ref, start

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


async def on_startup(bot: Bot) -> None:
    logger.info("Connecting to database...")
    await create_pool()
    await ping()
    logger.info("Database OK")

    me = await bot.get_me()
    ref.set_bot_username(me.username or "")
    logger.info("Bot username: @%s", me.username)

    await bot.set_my_commands([
        BotCommand(command="start", description="Открыть NEIRON"),
        BotCommand(command="ref",   description="Реферальная ссылка"),
        BotCommand(command="info",  description="Информация и документы"),
    ])


async def on_shutdown(bot: Bot) -> None:
    logger.info("Shutting down...")
    await close_pool()


async def main() -> None:
    if not settings.bot_token:
        logger.error("BOT_TOKEN is not set — exiting")
        sys.exit(1)
    if not settings.database_url:
        logger.error("DATABASE_URL is not set — exiting")
        sys.exit(1)
    if not settings.jwt_secret or settings.jwt_secret == "dev-secret-change-in-prod":
        logger.warning("JWT_SECRET is not set or uses default — not safe for production!")

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()

    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    dp.include_router(start.router)
    dp.include_router(ref.router)
    dp.include_router(info.router)

    logger.info("Starting long polling...")
    await dp.start_polling(bot, allowed_updates=["message"])


if __name__ == "__main__":
    asyncio.run(main())
