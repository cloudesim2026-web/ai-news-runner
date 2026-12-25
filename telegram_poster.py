"""
Telegram poster — kanalga yangilik post qiladi.
"""
from __future__ import annotations

import os
import re
import html
import logging
import asyncio
from telegram import Bot, InputMediaPhoto
from telegram.constants import ParseMode
from telegram.request import HTTPXRequest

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
    clean_words = []
    for w in words:
        cleaned = re.sub(r"[^\w]", "", w.replace("#", "").replace("-", "_"))
        if cleaned:
            clean_words.append(cleaned)
    tag = "_".join(clean_words).upper() or "AI_YANGILIKLARI"
    return f"{emoji}#{tag}"


def _truncate_words_raw(text: str, max_len: int) -> str:
    """Matnni HTML escape'dan oldin so'z chegarasida qisqartiradi."""
    text = (text or "").strip()
    if len(text) <= max_len:
        return text
    cut = text[: max(1, max_len - 3)].rsplit(" ", 1)[0].rstrip(",;:-—")
    if not cut:
        cut = text[: max(1, max_len - 3)]
    return f"{cut}..."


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

    request = HTTPXRequest(
        connect_timeout=15.0,
        read_timeout=30.0,
        write_timeout=45.0,
        media_write_timeout=60.0,
        pool_timeout=15.0,
    )
    bot = Bot(token=TELEGRAM_BOT_TOKEN, request=request)

    # Mavzu oldiga bosiladigan # heshteg qo'yish
    hashtag_category = format_category_hashtag(category_header)

    # Maxsus belgilarni tozalash (HTML xatolarini oldini olish)
    safe_title = html.escape(title_uz)
    safe_source = html.escape(source)
    safe_cat = html.escape(hashtag_category)
    safe_link = html.escape(link, quote=True)

    raw_summary = summary_uz or ""
    safe_summary = html.escape(raw_summary)

    # Post matnini tayyorlash
    message_text = TELEGRAM_POST_TEMPLATE.format(
        category_header=safe_cat,
        title=safe_title,
        summary=safe_summary,
        source=safe_source,
        link=safe_link,
        hashtags=hashtags,
    )

    valid_slides = [p for p in (slides_paths or []) if p and os.path.exists(p)]
    single_image = image_path if (image_path and os.path.exists(image_path)) else (valid_slides[0] if len(valid_slides) == 1 else None)
    has_media = bool(len(valid_slides) >= 2 or single_image)

    # Telegram caption limiti 1024 belgi — HTML entity'larni kesib yubormaslik uchun escape'dan oldin qisqartiramiz
    if has_media and len(message_text) > 1020:
        cur_limit = max(60, len(raw_summary) - (len(message_text) - 1010))
        while cur_limit >= 40:
            candidate_raw = _truncate_words_raw(raw_summary, cur_limit)
            candidate_msg = TELEGRAM_POST_TEMPLATE.format(
                category_header=safe_cat,
                title=safe_title,
                summary=html.escape(candidate_raw),
                source=safe_source,
                link=safe_link,
                hashtags=hashtags,
            )
            message_text = candidate_msg
            if len(message_text) <= 1020:
                break
            cur_limit -= 30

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
                    except OSError:
                        pass
        elif single_image:
            with open(single_image, "rb") as photo:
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
