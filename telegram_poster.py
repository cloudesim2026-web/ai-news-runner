"""
Telegram poster — kanalga yangilik post qiladi.
"""
from __future__ import annotations

import os
import logging
import asyncio
from telegram import Bot, InputMediaPhoto
from telegram.constants import ParseMode

from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHANNEL_ID, TELEGRAM_POST_TEMPLATE
from database import mark_as_posted

logger = logging.getLogger(__name__)


def format_category_hashtag(header: str) -> str:
    """Kategoriya mavzusini Telegramda bosiladigan # heshteg formatiga aylantiradi."""
    if not header:
        return "#AI_YANGILIKLARI"
    parts = header.strip().split()
    if not parts:
        return "#AI_YANGILIKLARI"
    emoji = ""
    if parts[0] and not parts[0].isalnum() and not parts[0].startswith("#"):
        emoji = parts[0] + " "
        words = parts[1:]
    else:
        words = parts
    clean_words = [w.replace("#", "").replace("-", "_").strip() for w in words if w.strip()]
    tag = "_".join(clean_words).upper()
    return f"{emoji}#{tag}"


async def send_to_telegram(
    title_uz: str,
    summary_uz: str,
    source: str,
    link: str,
    image_path: str | None = None,
    category_header: str = "🤖 AI YANGILIKLARI",
    hashtags: str = "#AI #SuniyIntellekt #Texnologiya",
    slides_paths: list[str] | None = None,
) -> bool:
    """
    Telegram kanalga yangilik yuboradi.
    """
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHANNEL_ID:
        logger.error("❌ Telegram sozlamalari to'ldirilmagan!")
        return False

    bot = Bot(token=TELEGRAM_BOT_TOKEN)

    import html

    # Mavzu oldiga bosiladigan # heshteg qo'yish
    hashtag_category = format_category_hashtag(category_header)

    # Maxsus belgilarni tozalash (HTML xatolarini oldini olish)
    safe_title = html.escape(title_uz)
    safe_summary = html.escape(summary_uz)
    safe_source = html.escape(source)
    safe_cat = html.escape(hashtag_category)

    # Post matnini tayyorlash
    message_text = TELEGRAM_POST_TEMPLATE.format(
        category_header=safe_cat,
        title=safe_title,
        summary=safe_summary,
        source=safe_source,
        link=link,
        hashtags=hashtags,
    )

    valid_slides = [p for p in (slides_paths or []) if p and os.path.exists(p)]
    has_media = bool(valid_slides or (image_path and os.path.exists(image_path)))

    # Telegram caption limiti 1024 belgi
    if has_media and len(message_text) > 1020:
        max_summary_len = max(50, 1020 - len(message_text) + len(safe_summary) - 3)
        safe_summary = safe_summary[:max_summary_len] + "..."
        message_text = TELEGRAM_POST_TEMPLATE.format(
            category_header=safe_cat,
            title=safe_title,
            summary=safe_summary,
            source=safe_source,
            link=link,
            hashtags=hashtags,
        )

    try:
        if len(valid_slides) >= 2:
            # 4 ta slaydli o'ngga surib ko'riladigan Telegram Albomi (Karusel!)
            opened_files = []
            try:
                media_group = []
                for idx, sp in enumerate(valid_slides[:10]):
                    fh = open(sp, "rb")
                    opened_files.append(fh)
                    if idx == 0:
                        media_group.append(
                            InputMediaPhoto(media=fh, caption=message_text, parse_mode=ParseMode.HTML)
                        )
                    else:
                        media_group.append(InputMediaPhoto(media=fh))
                await bot.send_media_group(chat_id=TELEGRAM_CHANNEL_ID, media=media_group)
            finally:
                for fh in opened_files:
                    try:
                        fh.close()
                    except Exception:
                        pass
        elif image_path and os.path.exists(image_path):
            with open(image_path, "rb") as photo:
                await bot.send_photo(
                    chat_id=TELEGRAM_CHANNEL_ID,
                    photo=photo,
                    caption=message_text,
                    parse_mode=ParseMode.HTML,
                )
        else:
            await bot.send_message(
                chat_id=TELEGRAM_CHANNEL_ID,
                text=message_text,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=False,
            )

        mark_as_posted(link, "telegram")
        logger.info(f"✅ Telegram'ga yuborildi: {title_uz[:50]}...")
        return True

    except Exception as e:
        logger.error(f"❌ Telegram xatolik: {e}")
        return False


def send_telegram_sync(
    title_uz: str,
    summary_uz: str,
    source: str,
    link: str,
    image_path: str | None = None,
    category_header: str = "🤖 AI YANGILIKLARI",
    hashtags: str = "#AI #SuniyIntellekt #Texnologiya",
    slides_paths: list[str] | None = None,
) -> bool:
    """Sinxron wrapper — asyncio.run() bilan chaqiradi."""
    return asyncio.run(
        send_to_telegram(
            title_uz,
            summary_uz,
            source,
            link,
            image_path,
            category_header,
            hashtags,
            slides_paths=slides_paths,
        )
    )
