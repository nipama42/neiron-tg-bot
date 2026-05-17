from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from ..config import settings

router = Router(name="info")


@router.message(Command("info"))
async def cmd_info(message: Message) -> None:
    terms = settings.telegraph_terms_url.replace("&", "&amp;")
    privacy = settings.telegraph_privacy_url.replace("&", "&amp;")

    await message.answer(
        "❓ По любым вопросам — <a href=\"https://t.me/neironsup\">@neironsup</a>\n\n"
        f"📄 <a href=\"{terms}\">Пользовательское соглашение</a> (Telegraph)\n"
        f"📄 <a href=\"{privacy}\">Политика конфиденциальности</a> (Telegraph)",
        parse_mode="HTML",
        disable_web_page_preview=True,
    )
