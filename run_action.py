"""
GitHub Actions uchun bir martalik avtomatik post chiqarish skripti.
Har bir cron vaqtida (09:00, 12:30, 15:30, 18:30, 21:00) 1 marta ishga tushadi.
"""
from __future__ import annotations

import os
import sys
import json
import time
import logging
import datetime
import requests

from config import DATA_DIR, IMAGES_DIR, TELEGRAM_BOT_TOKEN
from database import init_db, save_news, get_today_post_count, increment_daily_stats
from news_collector import collect_all_news
from translator import translate_news, generate_reel_caption
from image_generator import get_post_image
from telegram_poster import send_telegram_sync
from buffer_poster import post_carousel_to_buffer, post_reel_to_buffer
from carousel_generator import create_carousel_slides, create_telegram_card
from video_2d_generator import create_2d_explainer_cover, create_2d_explainer_video

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)


def _process_one_news(item: dict) -> bool:
    logger.info(f"📰 Tanlangan yangilik: {item['title'][:70]}...")

    # 2. Tarjima qilish
    translation = translate_news(
        title=item["title"],
        summary_en=item["summary_en"],
        source=item["source"],
    )

    if not translation:
        logger.error("❌ Tarjima muvaffaqiyatsiz bo'ldi!")
        return False

    title_uz = translation["title_uz"]
    summary_uz = translation["summary_uz"]
    category_header = translation.get("category_header", "🤖 #AI_YANGILIKLARI")
    hashtags = translation.get("hashtags", "#AI #SuniyIntellekt #Texnologiya")

    # Bazaga saqlash
    save_news(
        title=item["title"],
        link=item["link"],
        source=item["source"],
        summary_uz=summary_uz,
    )

    # Agar asoschining shaxsiy bizneslariga (O'yinchoq Instagram savdosi / Global eSIM) foydali bo'lsa — shaxsiy xabar + jurnalga yozish
    if translation.get("biznes_foyda") and translation.get("shaxsiy_tavsiya"):
        rec_file = os.path.join(DATA_DIR, "founder_recommendations.json")
        try:
            recs = []
            if os.path.exists(rec_file):
                with open(rec_file, "r", encoding="utf-8") as rf:
                    recs = json.load(rf)
            recs.append(
                {
                    "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "title": title_uz,
                    "advice": translation["shaxsiy_tavsiya"],
                    "link": item["link"],
                    "shown_in_chat": False,
                }
            )
            with open(rec_file, "w", encoding="utf-8") as wf:
                json.dump(recs[-50:], wf, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.warning(f"Founder tavsiyasini saqlashda xatolik: {e}")

        founder_chat_id = os.getenv("FOUNDER_CHAT_ID", "")
        if TELEGRAM_BOT_TOKEN and founder_chat_id:
            try:
                personal_msg = (
                    f"💡 <b>SHAXSIY BIZNES TAVSIYA (AI RADAR)</b>\n\n"
                    f"📌 <b>Yangilik:</b> {title_uz}\n\n"
                    f"🚀 <b>Biznesingiz uchun qanday ishlatamiz:</b>\n{translation['shaxsiy_tavsiya']}\n\n"
                    f"🔗 Manba: {item['link']}"
                )
                requests.post(
                    f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                    data={"chat_id": founder_chat_id, "text": personal_msg, "parse_mode": "HTML"},
                    timeout=20,
                )
                logger.info("💡 Asoschiga shaxsiy biznes tavsiya yuborildi!")
            except Exception as e:
                logger.warning(f"Shaxsiy tavsiya yuborishda xatolik: {e}")

    # 3. Rasm olish (rasmiy surat yoki FLUX.1 AI)
    image_path = get_post_image(
        title=title_uz,
        source=item["source"],
        link=item["link"],
        rss_image_url=item.get("image_url"),
        index=0,
    )

    # 4. Telegram uchun ALOHIDA bitta toza surat (Instagram'ga karusel post chiqarilmaydi — faqat Reels!)
    ts_post = f"gh_{int(time.time())}"
    logger.info("🎨 Telegram uchun alohida muqova surati yaratilmoqda...")
    tg_image_path = create_telegram_card(
        title=title_uz,
        category=category_header,
        source=item["source"],
        official_image_path=image_path,
        post_id=ts_post,
    )

    # 5. Telegram'ga alohida 1 ta surat + pastda to'liq maqola yuborish
    logger.info("📤 Telegram'ga alohida suratli post yuborilmoqda...")
    tg_success = send_telegram_sync(
        title_uz=title_uz,
        summary_uz=summary_uz,
        source=item["source"],
        link=item["link"],
        image_path=tg_image_path,
        category_header=category_header,
        hashtags=hashtags,
        slides_paths=None,
    )
    if tg_success:
        logger.info("✅ Telegram posti muvaffaqiyatli chiqdi!")
    else:
        logger.warning("⚠️ Telegramga yuborishda xatolik yuz berdi")

    # 6. Instagram'ga oddiy rasm/karusel post chiqarilmaydi (faqat Reels chiqadi)
    logger.info("ℹ️ Instagram karusel posti o'chirilgan — Instagramda faqat Reels chiqadi.")

    # 6. Agar TOP / Model relizi yoki Benchmark reytingi bo'lsa — Reels va Story yuborish
    is_top_news = False
    cat_upper = category_header.upper()
    if "RELIZ" in cat_upper or "YANGI_MODEL" in cat_upper or "REYTING" in cat_upper or "TEZLIK" in cat_upper:
        is_top_news = True
    elif any(k in title_uz.lower() for k in ["benchmark", "tezlik", "kuchli", "reyting", "yangi model", "e'lon qildi", "inqilob", "rekord", "sifat"]):
        is_top_news = True

    if is_top_news:
        cover_out = None
        reel_path = None
        try:
            logger.info("🎬 TOP yangilik: 3D Reels, alohida muqova va Story yaratilmoqda...")
            ts_tag = int(time.time())
            cover_path = os.path.join(IMAGES_DIR, f"news_cover_{ts_tag}.jpg")
            # Muqova uchun tugallangan qisqa sarlavha (gap o'rtasidan uzilib qolmasligi uchun!)
            cover_head = (translation.get("cover_text_uz") or "").strip().upper()
            if not cover_head or len(cover_head) > 34:
                words = title_uz.split()
                short_head = ""
                for w in words:
                    if len(short_head) + len(w) + 1 <= 30:
                        short_head = f"{short_head} {w}".strip()
                    else:
                        break
                cover_head = (short_head or title_uz[:30]).upper()
            cover_out = create_2d_explainer_cover(
                cover_text=cover_head,
                cover_sub=f"Manba: {item['source']}",
                lang="uz",
                episode_no=(ts_tag % 4) + 1,
                out_path=cover_path,
                badge_text="TEZKOR AI",
                title_for_mascot=title_uz,
                official_image_path=image_path,
            )
            reel_path = create_2d_explainer_video(
                title=title_uz,
                summary=summary_uz,
                category=category_header,
                source=item["source"],
                reel_id=f"gh_reel_{ts_tag}",
                lang="uz",
                custom_script=translation.get("reel_script_uz"),
                episode_no=(ts_tag % 4) + 1,
                cover_image_path=cover_out,
                official_image_path=image_path,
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
                    cover_path=cover_out,
                    share_to_feed=False,
                    post_story=True,
                )
                if reel_path and os.path.exists(reel_path)
                else False
            )
            if reel_success:
                logger.info("✅ Instagram Reels (faqat Reels bo'limiga) va Story muvaffaqiyatli yuborildi!")
        except Exception as e:
            logger.warning(f"Reels yaratishda xatolik: {e}")
        finally:
            for tmp_f in (cover_out, reel_path):
                if tmp_f and os.path.exists(tmp_f):
                    try:
                        os.remove(tmp_f)
                    except OSError:
                        pass
    else:
        logger.info("ℹ️ Oddiy yangilik — Reels qilinmadi (faqat Telegram va Karusel)")

    if tg_image_path and os.path.exists(tg_image_path):
        try:
            os.remove(tg_image_path)
        except OSError:
            pass

    increment_daily_stats()
    return True


SCHEDULE_STATE_FILE = os.path.join(DATA_DIR, "news_schedule_state.json")
MIN_GAP_MINUTES = 60
DAILY_LIMIT = 12


def _load_schedule_state(today_uzt: str) -> dict:
    if os.path.exists(SCHEDULE_STATE_FILE):
        try:
            with open(SCHEDULE_STATE_FILE, "r", encoding="utf-8") as f:
                st = json.load(f)
            if st.get("today_date") != today_uzt:
                st["today_date"] = today_uzt
                st["today_count"] = 0
            return st
        except Exception:
            pass
    return {"today_date": today_uzt, "today_count": 0, "last_post_ts": 0}


def _save_schedule_state(st: dict) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(SCHEDULE_STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=2, ensure_ascii=False)


def run_single_action():
    logger.info("=" * 60)
    logger.info("🚀 GitHub Actions: Yangiliklar jarayoni boshlandi")
    uzt_now = datetime.datetime.utcnow() + datetime.timedelta(hours=5)
    today_uzt = uzt_now.strftime("%Y-%m-%d")
    logger.info(f"📅 Vaqt (UZT): {uzt_now.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)

    init_db()

    # Har safar qat'iy 1 ta post va kamida 95 daqiqa oraliq + kuniga max 8 ta post
    st = _load_schedule_state(today_uzt)
    now_ts = int(time.time())
    elapsed_min = (now_ts - int(st.get("last_post_ts", 0))) / 60.0

    if st.get("today_count", 0) >= DAILY_LIMIT:
        logger.info(f"✅ Bugungi kunlik reja ({DAILY_LIMIT}/{DAILY_LIMIT}) to'liq bajarilgan. O'tkazib yuborildi.")
        return

    if elapsed_min < MIN_GAP_MINUTES:
        logger.info(
            f"⏳ Oxirgi postdan atigi {int(elapsed_min)} daqiqa o'tdi "
            f"(minimal oraliq: {MIN_GAP_MINUTES} daqiqa). Ketma-ket tushmasligi uchun o'tkazib yuborildi."
        )
        return

    # 1. Yangiliklar yig'ish
    news_items = collect_all_news()
    if not news_items:
        logger.info("ℹ️ Yangi yangilik topilmadi, jarayon yakunlandi.")
        return

    logger.info(f"📊 Bugungi post: #{st.get('today_count', 0) + 1}/{DAILY_LIMIT} (qat'iy 1 ta post)")

    posted = False
    for idx, candidate in enumerate(news_items[:5], start=1):
        if _process_one_news(candidate):
            posted = True
            break
        logger.warning(f"⚠️ #{idx}-nomzod o'tmadi, keyingi yuqori sifatli yangilikka o'tilmoqda...")

    if not posted:
        logger.error("❌ Eng yuqori 5 ta yangilik nomzodi ham qayta ishlanmadi!")
        sys.exit(1)

    st["today_date"] = today_uzt
    st["today_count"] = int(st.get("today_count", 0)) + 1
    st["last_post_ts"] = int(time.time())
    st["last_post_uzt"] = uzt_now.strftime("%Y-%m-%d %H:%M:%S")
    _save_schedule_state(st)

    logger.info("=" * 60)
    logger.info(f"🎉 Muvaffaqiyatli yakunlandi! Bugungi hisob: {st['today_count']}/{DAILY_LIMIT}")
    logger.info("=" * 60)


if __name__ == "__main__":
    run_single_action()
