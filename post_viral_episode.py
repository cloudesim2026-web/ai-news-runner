"""
Bitta viral epizodni 2D animatsion formatda tanlangan tillarda yaratib, Instagram (@aihabaruz) ga joylash.
Foydalanish: python post_viral_episode.py 19 uz en
"""
from __future__ import annotations

import os
import sys
import time
import shutil
import logging

from config import IMAGES_DIR
from viral_30_campaign import VIRAL_30_EPISODES
from viral_uz_extra import VIRAL_UZ_EPISODES, VIRAL_EN_COVERS
from video_2d_generator import create_2d_explainer_cover, create_2d_explainer_video
from buffer_poster import post_reel_to_buffer

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

SOURCE_PREFIX = {"en": "2D VIRAL SERIES", "uz": "2D VIRAL SERIYA"}


def main(ep_id: int, langs: list[str], preview_dir: str | None = None) -> int:
    ep = dict(next(e for e in VIRAL_30_EPISODES if e["id"] == ep_id))
    if ep_id in VIRAL_UZ_EPISODES:
        ep["uz"] = VIRAL_UZ_EPISODES[ep_id]

    ok_count = 0
    # QAT'IY QOIDA: Inglizcha Reels mutlaqo to'xtatilgan — faqat 'uz'!
    langs = ["uz"]
    for idx, lang in enumerate(langs):
        d = ep.get(lang)
        if not d:
            logger.error(f"❌ Epizod #{ep_id} uchun '{lang}' matni yo'q")
            continue

        cover_meta = (
            {"cover_text": d.get("cover_text", d["title"][:35]), "cover_sub": d.get("cover_sub", "")}
            if lang == "uz"
            else VIRAL_EN_COVERS.get(ep_id, {"cover_text": d["title"][:35], "cover_sub": ""})
        )
        cover_path = os.path.join(IMAGES_DIR, f"cover2d_ep{ep_id}_{lang}_{int(time.time())}.jpg")
        cover_out = create_2d_explainer_cover(
            cover_text=cover_meta["cover_text"],
            cover_sub=cover_meta.get("cover_sub", ""),
            lang=lang,
            episode_no=ep_id + idx,
            out_path=cover_path,
            badge_text=f"PART {ep_id}/30" if lang == "en" else f"{ep_id}-QISM / 30",
            title_for_mascot=d["title"],
        )

        video = create_2d_explainer_video(
            title=d["title"],
            summary="\n".join(d.get("summary_bullets", [])),
            category=d["category"],
            source=f"{SOURCE_PREFIX.get(lang, '2D VIRAL')} #{ep_id}/30",
            reel_id=f"viral2d_ep{ep_id}_{lang}_{int(time.time())}",
            lang=lang,
            custom_script=d["script"],
            cards=d["cards"],
            voice_style="Charon" if lang == "uz" else "Andrew",
            episode_no=ep_id + idx,
            cover_image_path=cover_out,
        )
        if not video or not os.path.exists(video):
            logger.error(f"❌ [{lang}] 2D video yaratilmadi")
            continue

        if preview_dir:
            try:
                os.makedirs(preview_dir, exist_ok=True)
                if cover_out and os.path.exists(cover_out):
                    shutil.copy(cover_out, os.path.join(preview_dir, f"2d_cover_ep{ep_id}_{lang}.jpg"))
                from moviepy.editor import VideoFileClip
                from PIL import Image
                with VideoFileClip(video) as vc:
                    for s_i, ratio in enumerate((0.12, 0.34, 0.68, 0.93), start=1):
                        ts = min(vc.duration - 0.2, vc.duration * ratio)
                        Image.fromarray(vc.get_frame(ts)).save(
                            os.path.join(preview_dir, f"2d_scene{s_i}_ep{ep_id}_{lang}.jpg"), quality=92
                        )
            except Exception as e:
                logger.warning(f"2D Preview saqlash xatoligi: {e}")

        if post_reel_to_buffer(
            video_path=video,
            caption=d["caption"],
            cover_path=cover_out,
            share_to_feed=False,
            post_story=True,
        ):
            logger.info(f"✅ [{lang.upper()}] 2D Reels faqat Reels bo'limiga joylandi")
            ok_count += 1

        for fp in (video, cover_out):
            try:
                if fp and os.path.exists(fp):
                    os.remove(fp)
            except Exception:
                pass
        time.sleep(3)

    return 0 if ok_count == len(langs) else 1


if __name__ == "__main__":
    ep_arg = int(sys.argv[1]) if len(sys.argv) > 1 else 19
    langs_arg = sys.argv[2:] or ["uz", "en"]
    sys.exit(main(ep_arg, langs_arg, os.environ.get("PREVIEW_DIR")))
