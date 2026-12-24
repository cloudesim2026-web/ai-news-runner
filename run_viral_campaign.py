"""
Instagram (@aihabaruz) da Obunachi Yig'ish Uchun Maxsus 30-Qismli 2D Animatsion Viral Reels Kampaniyasi.
Har kuni 2 mahal — ertalab 10:00 va kechqurun 19:00 (O'zbekiston vaqti bilan) ishga tushadi.
Har safar tanlangan qiziqarli epizodni O'ZBEK (UZ) va INGLIZ (EN) tillarida studiya ovozi (1.25x),
4-sahnali jonli 2D vektor animatsiya, karaoke subtitr va alohida 2D muqova bilan faqat Reels bo'limiga chiqaradi.
"""
from __future__ import annotations

import os
import sys
import json
import time
import logging
import datetime

from config import DATA_DIR, IMAGES_DIR
from viral_30_campaign import VIRAL_30_EPISODES
from viral_uz_extra import VIRAL_UZ_EPISODES, VIRAL_EN_COVERS
from video_2d_generator import create_2d_explainer_cover, create_2d_explainer_video
from buffer_poster import post_reel_to_buffer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

STATE_FILE = os.path.join(DATA_DIR, "viral_campaign_state.json")


def _load_state() -> dict:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"State faylni o'qishda xatolik: {e}")
    return {"last_posted_id": 0, "posted_ids": [], "updated_at": ""}


def _save_state(state: dict) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def run_next_viral_episode(force_episode_id: int | None = None) -> bool:
    logger.info("=" * 68)
    logger.info("🔥 2D ANIMATED VIRAL 30 CAMPAIGN: UZ + EN Obunachi Yig'uvchi Reels")
    uzt_now = datetime.datetime.utcnow() + datetime.timedelta(hours=5)
    today_uzt = uzt_now.strftime("%Y-%m-%d")
    logger.info(f"📅 Vaqt (UZT): {uzt_now.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 68)

    state = _load_state()
    posted_ids = set(state.get("posted_ids", []))
    posted_lang_keys = set(state.get("posted_lang_keys", []))

    # DIQQAT: cron-job.org ham workflow_dispatch yuboradi, shuning uchun faqat FORCE_VIRAL_RUN=true bo'lgandagina limit chetlab o'tiladi!
    DAILY_EPISODE_LIMIT = 4
    MIN_GAP_HOURS = 2.8
    is_forced = force_episode_id is not None or os.environ.get("FORCE_VIRAL_RUN", "").lower() == "true"
    if not is_forced:
        if state.get("today_date") != today_uzt:
            state["today_date"] = today_uzt
            state["today_count"] = 0
            state["today_en_count"] = 0
        elapsed_hours = (time.time() - float(state.get("last_posted_ts", 0))) / 3600.0
        if int(state.get("today_count", 0)) >= DAILY_EPISODE_LIMIT:
            logger.info(f"✅ Bugungi {DAILY_EPISODE_LIMIT}/{DAILY_EPISODE_LIMIT} viral epizod allaqachon chiqdi. O'tkazib yuborildi.")
            return True
        if elapsed_hours < MIN_GAP_HOURS:
            logger.info(f"⏳ Oxirgi viral epizoddan {elapsed_hours:.1f} soat o'tdi (min {MIN_GAP_HOURS} soat). O'tkazib yuborildi.")
            return True

    target_ep = None
    dynamic_ep = None
    past_titles: list[str] = list(state.get("past_titles", []))

    if force_episode_id is not None:
        for ep in VIRAL_30_EPISODES:
            if ep["id"] == force_episode_id:
                target_ep = ep
                break
    else:
        for ep in VIRAL_30_EPISODES:
            if ep["id"] not in posted_ids:
                target_ep = ep
                break

        # Agar dastlabki 30 ta epizodning barchasi chiqib bo'lgan bo'lsa —
        # ESKI VIDEOLARNI QAYTARMASDAN 31, 32, 33... ∞ yangi avtonom viral epizod yaratamiz!
        if target_ep is None:
            next_dyn_id = max(31, int(state.get("next_dynamic_id", 31)))
            from infinite_viral_engine import generate_infinite_viral_episode

            dynamic_ep = generate_infinite_viral_episode(next_dyn_id, past_titles=past_titles)
            if dynamic_ep:
                ep_id = next_dyn_id
                uz_data = dynamic_ep["uz"]
                en_data = dynamic_ep["en"]
            else:
                logger.warning("⚠️ Dinamik epizod vaqtincha yaratilmadi, zaxira epizod tanlanmoqda...")
                posted_ids.clear()
                target_ep = VIRAL_30_EPISODES[0]

    if dynamic_ep is None:
        ep_id = target_ep["id"]
        uz_data = VIRAL_UZ_EPISODES.get(ep_id)
        en_data = target_ep.get("en")

    total_label = f"#{ep_id}" if ep_id > 30 else f"#{ep_id}/30"
    logger.info(f"🎬 Tanlangan Viral Epizod {total_label}:")
    if uz_data:
        logger.info(f"   🇺🇿 UZ: {uz_data['title']}")
    if en_data:
        logger.info(f"   🇬🇧 EN: {en_data['title']}")

    # Asosiy e'tibor O'ZBEK segmentiga: kuniga 3-4 ta O'zbek Reels,
    # va ularning ichidan faqat ENG QIZIQARLI 1 donasi (3-slot, prime-time) qo'shimcha INGLIZ tilida chiqadi!
    today_cnt = int(state.get("today_count", 0))
    today_en_cnt = int(state.get("today_en_count", 0))
    include_en = (today_en_cnt < 1 and today_cnt >= 2) or (is_forced and today_en_cnt < 1)

    languages = [
        ("uz", "2D VIRAL SERIYA", "Charon", uz_data),
    ]
    if include_en and en_data:
        languages.append(("en", "2D VIRAL SERIES", "Andrew", en_data))
        logger.info("🌍 Bugungi eng qiziqarli 1 ta slot: O'zbekcha + qo'shimcha Inglizcha (global reach) chiqadi!")
    else:
        logger.info("🇺🇿 O'zbek segmentiga fokus: ushbu epizod faqat O'ZBEK tilida chiqadi!")

    any_success = False
    generated_files: list[str] = []

    for lang_idx, (lang_code, source_prefix, voice_style, lang_data) in enumerate(languages):
        lang_key = f"{ep_id}_{lang_code}"
        if lang_key in posted_lang_keys and not is_forced:
            logger.info(f"⏭ [{lang_code.upper()}] Epizod #{ep_id} allaqachon chiqarilgan, takrorlanmaydi!")
            any_success = True
            continue
        if not lang_data:
            logger.warning(f"⚠️ Epizod #{ep_id} uchun '{lang_code}' ma'lumotlari topilmadi!")
            continue

        logger.info("-" * 55)
        logger.info(f"🎨 [{lang_code.upper()}] 2D Animatsion Reels tayyorlanmoqda ({lang_data['title']})...")

        cover_meta = (
            {"cover_text": lang_data.get("cover_text", lang_data["title"][:35]), "cover_sub": lang_data.get("cover_sub", "")}
            if (lang_code == "uz" or "cover_text" in lang_data)
            else VIRAL_EN_COVERS.get(ep_id, {"cover_text": lang_data["title"][:35], "cover_sub": ""})
        )

        # UZ va EN muqovalar rang palitrasi ham bir-biridan farq qilishi uchun lang_idx qo'shamiz
        cover_path = os.path.join(IMAGES_DIR, f"cover2d_ep{ep_id}_{lang_code}_{int(time.time())}.jpg")
        badge_str = (
            (f"EPISODE #{ep_id}" if lang_code == "en" else f"{ep_id}-SON")
            if ep_id > 30
            else (f"PART {ep_id}/30" if lang_code == "en" else f"{ep_id}-QISM / 30")
        )
        cover_out = create_2d_explainer_cover(
            cover_text=cover_meta["cover_text"],
            cover_sub=cover_meta.get("cover_sub", ""),
            lang=lang_code,
            episode_no=ep_id + lang_idx,
            out_path=cover_path,
            badge_text=badge_str,
            title_for_mascot=lang_data["title"],
        )
        if cover_out:
            generated_files.append(cover_out)

        summary_text = "\n".join(lang_data.get("summary_bullets", []))
        reel_id = f"viral2d_ep{ep_id}_{lang_code}_{int(time.time())}"

        video_path = create_2d_explainer_video(
            title=lang_data["title"],
            summary=summary_text,
            category=lang_data["category"],
            source=f"{source_prefix} #{ep_id}/30",
            reel_id=reel_id,
            lang=lang_code,
            custom_script=lang_data["script"],
            cards=lang_data["cards"],
            voice_style=voice_style,
            episode_no=ep_id + lang_idx,
            cover_image_path=cover_out,
        )

        if not video_path or not os.path.exists(video_path):
            logger.error(f"❌ [{lang_code.upper()}] 2D Viral Reels video fayli yaratilmadi!")
            continue

        generated_files.append(video_path)

        logger.info(f"📤 [{lang_code.upper()}] Instagram (@aihabaruz) faqat Reels bo'limiga joylanmoqda...")
        ok = post_reel_to_buffer(
            video_path=video_path,
            caption=lang_data["caption"],
            cover_path=cover_out,
            share_to_feed=False,
            post_story=True,
        )
        if ok:
            logger.info(f"✅ [{lang_code.upper()}] 2D Viral Reels muvaffaqiyatli yuborildi!")
            any_success = True
            if lang_code == "en":
                state["today_en_count"] = int(state.get("today_en_count", 0)) + 1
            posted_lang_keys.add(lang_key)
            state["posted_lang_keys"] = sorted(list(posted_lang_keys))[-120:]
            _save_state(state)
        else:
            logger.error(f"❌ [{lang_code.upper()}] Instagramga yuborishda xatolik!")

        time.sleep(3)

    for fp in generated_files:
        try:
            if fp and os.path.exists(fp):
                os.remove(fp)
        except Exception:
            pass

    if any_success:
        if ep_id <= 30:
            posted_ids.add(ep_id)
        else:
            state["next_dynamic_id"] = ep_id + 1
            if uz_data and uz_data.get("title"):
                past_titles.append(uz_data["title"])
                state["past_titles"] = past_titles[-50:]
        state["last_posted_id"] = ep_id
        state["posted_ids"] = sorted(list(posted_ids))
        state["updated_at"] = uzt_now.strftime("%Y-%m-%d %H:%M:%S")
        state["last_posted_ts"] = int(time.time())
        state["today_date"] = today_uzt
        state["today_count"] = int(state.get("today_count", 0)) + 1
        _save_state(state)
        logger.info(f"🎉 VIRAL EPIZOD #{ep_id} (UZ + EN) MUVAFFAQIYATLI CHIQARILDI!")
        return True
    else:
        logger.error(f"❌ Viral Epizod #{ep_id} Instagramga yuborishda xatolik!")
        return False


if __name__ == "__main__":
    success = run_next_viral_episode()
    if not success:
        sys.exit(1)
