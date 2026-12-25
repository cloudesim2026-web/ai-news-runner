"""
Asosiy boshqaruvchi — barcha komponentlarni birlashtiradi.
"""
from __future__ import annotations

import os
import time
import logging
import datetime

from database import init_db, save_news, get_today_post_count, increment_daily_stats
from news_collector import collect_all_news
from translator import translate_news, generate_instagram_caption, generate_reel_caption
from image_generator import get_post_image
from telegram_poster import send_telegram_sync
from buffer_poster import post_carousel_to_buffer, post_single_to_buffer, post_reel_to_buffer
from carousel_generator import create_carousel_slides
from reel_generator import create_reel_video
from config import DATA_DIR, MAX_POSTS_PER_DAY

# Logging sozlash
os.makedirs(DATA_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(os.path.join(DATA_DIR, "bot.log"), encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


def process_and_post():
    """
    To'liq jarayon:
    1. Yangiliklar yig'ish
    2. Tarjima qilish
    3. Rasm yaratish
    4. Telegram'ga yuborish
    5. Instagram'ga yuborish
    """
    init_db()
    logger.info("=" * 60)
    logger.info("🚀 Yangiliklar jarayoni boshlandi")
    logger.info(f"📅 Vaqt: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)

    # Kunlik limit tekshirish
    today_count = get_today_post_count()
    if today_count >= MAX_POSTS_PER_DAY:
        logger.info(
            f"⏸️ Bugungi limit ({MAX_POSTS_PER_DAY}) tugadi. "
            f"Ertaga davom etiladi."
        )
        return

    remaining = MAX_POSTS_PER_DAY - today_count
    logger.info(f"📊 Bugun {today_count}/{MAX_POSTS_PER_DAY} post qilingan, {remaining} ta qoldi")

    # 1. Yangiliklar yig'ish
    news_items = collect_all_news()

    if not news_items:
        logger.info("ℹ️ Yangi yangilik topilmadi")
        return

    # Eng yaxshi yangiliklarni tanlash
    selected = news_items[: min(remaining, 3)]  # Har safar max 3 ta
    logger.info(f"📰 {len(selected)} ta yangilik tanlab olindi")

    posted_count = 0

    for i, item in enumerate(selected):
        try:
            logger.info(f"\n{'─' * 40}")
            logger.info(f"📰 [{i + 1}/{len(selected)}] {item['title'][:60]}...")

            # 2. Tarjima qilish
            translation = translate_news(
                title=item["title"],
                summary_en=item["summary_en"],
                source=item["source"],
            )

            if not translation:
                logger.warning("⚠️ Tarjima muvaffaqiyatsiz, keyingisiga o'tilmoqda")
                continue

            title_uz = translation["title_uz"]
            summary_uz = translation["summary_uz"]

            # Bazaga saqlash
            save_news(
                title=item["title"],
                link=item["link"],
                source=item["source"],
                summary_uz=summary_uz,
            )

            # 3. Rasm olish (1-o'rinda rasmiy rasm, bo'lmasa yaratilgan rasm)
            image_path = get_post_image(
                title=title_uz,
                source=item["source"],
                link=item["link"],
                rss_image_url=item.get("image_url"),
                index=i + today_count,
            )

            category_header = translation.get("category_header", "🤖 AI YANGILIKLARI")
            hashtags = translation.get("hashtags", "#AI #SuniyIntellekt #Texnologiya")

            # 4. Telegram'ga yuborish
            tg_success = send_telegram_sync(
                title_uz=title_uz,
                summary_uz=summary_uz,
                source=item["source"],
                link=item["link"],
                image_path=image_path,
                category_header=category_header,
                hashtags=hashtags,
            )

            if tg_success:
                logger.info("✅ Telegram — muvaffaqiyatli")
            else:
                logger.warning("⚠️ Telegram — xatolik")

            # 5. Instagram'ga Karusel post yuborish
            insta_caption = generate_instagram_caption(
                title_uz=title_uz,
                summary_uz=summary_uz,
                source=item["source"],
                hashtags=hashtags,
            )

            slides: list[str] = []
            try:
                # 4 slaydli professional karusel yaratish
                slides = create_carousel_slides(
                    title=title_uz,
                    summary=summary_uz,
                    category=category_header,
                    source=item["source"],
                    official_image_path=image_path,
                    post_id=f"insta_{i}_{today_count}_{int(time.time())}",
                )
                insta_success = post_carousel_to_buffer(
                    slides_paths=slides,
                    caption=insta_caption,
                    link=item["link"],
                )
            except Exception as e:
                logger.warning(f"Karusel yaratishda xatolik: {e}, oddiy rasmga qaytilmoqda")
                insta_success = (
                    post_single_to_buffer(
                        image_path=image_path,
                        caption=insta_caption,
                        link=item["link"],
                    )
                    if image_path and os.path.exists(image_path)
                    else False
                )
            finally:
                for sp in slides:
                    if sp and os.path.exists(sp):
                        try:
                            os.remove(sp)
                        except OSError:
                            pass

            if insta_success:
                logger.info("✅ Instagram Karusel — muvaffaqiyatli")
            else:
                logger.warning("⚠️ Instagram Karusel — xatolik (o'tkazib yuborildi)")

            # 6. Instagram Reels faqat TOP modellar, relizlar va reytinglar uchun
            is_top_news = False
            cat_upper = category_header.upper()
            if "RELIZ" in cat_upper or "YANGI_MODEL" in cat_upper or "REYTING" in cat_upper or "TEZLIK" in cat_upper:
                is_top_news = True
            elif any(k in title_uz.lower() for k in ["benchmark", "tezlik", "kuchli", "reyting", "yangi model", "e'lon qildi", "inqilob", "rekord", "sifat"]):
                is_top_news = True

            if is_top_news:
                reel_path = None
                try:
                    logger.info("🎬 TOP yangilik aniqlandi: macOS Liquid Reels yaratilmoqda...")
                    reel_path = create_reel_video(
                        title=title_uz,
                        summary=summary_uz,
                        category=category_header,
                        source=item["source"],
                        official_image_path=image_path,
                        reel_id=f"reel_{i}_{today_count}_{int(time.time())}",
                        custom_script=translation.get("reel_script_uz"),
                    )
                    reel_caption = generate_reel_caption(
                        title_uz=title_uz,
                        summary_uz=summary_uz,
                        source=item["source"],
                        hashtags=hashtags,
                    )
                    reel_success = (
                        post_reel_to_buffer(
                            video_path=reel_path,
                            caption=reel_caption,
                            link=item["link"],
                        )
                        if reel_path and os.path.exists(reel_path)
                        else False
                    )
                    if reel_success:
                        logger.info("✅ Instagram Reels — muvaffaqiyatli")
                    else:
                        logger.warning("⚠️ Instagram Reels — xatolik")
                except Exception as e:
                    logger.warning(f"Reels yaratishda xatolik: {e}")
                finally:
                    if reel_path and os.path.exists(reel_path):
                        try:
                            os.remove(reel_path)
                        except OSError:
                            pass
            else:
                logger.info("ℹ️ Oddiy yangilik — Reels qilinmadi (faqat Telegram va Instagram Karusel)")

            posted_count += 1
            increment_daily_stats()

            # Platformalar orasida kutish (rate limit)
            if i < len(selected) - 1:
                logger.info("⏳ 60 soniya kutilmoqda...")
                time.sleep(60)

        except Exception as e:
            logger.error(f"❌ Yangilik #{i + 1} da xatolik: {e}")
            continue

    logger.info(f"\n{'=' * 60}")
    logger.info(f"✅ Jarayon tugadi! {posted_count} ta post joylandi.")
    logger.info(f"{'=' * 60}\n")
