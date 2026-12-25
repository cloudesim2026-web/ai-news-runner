"""
Hugging Face 30+ Tilli Gapiruvchi Avatar va AI Video Engine (hf_avatar_engine.py).

Imkoniyatlar:
1. 32 ta tilda (O'zbek, Ingliz, Rus, Turk, Arab, Qozoq, Koreys, Nemis, Fransuz, Ispan, Xitoy, Yapon va b.)
   1.25x studiya diktor ovozini bepul yaratish.
2. Hugging Face ZeroGPU API (HF_TOKEN bilan yoki ochiq rejimda) orqali:
   - Audio-sinxron gapiruvchi avatar videolari (MoDA-fast-talking-head, EchoMimic, SadTalker, LivePortrait)
   - Yuqori sifatli AI sahna videolari (Wan 2.2 FP8 ZeroGPU, Lightricks LTX-Video Distilled)
3. Kanalimiz uchun ham, asoschining Global eSIM va O'yinchoq bizneslari uchun ham 30+ tilda tayyor video chiqaradi.
"""
from __future__ import annotations

import os
import shutil
import asyncio
import hashlib
import logging
from typing import Optional

from config import DATA_DIR, IMAGES_DIR, HF_TOKEN

logger = logging.getLogger(__name__)

# 32 ta til uchun 100% bepul Neural Studio ovozlar xaritasi (Global kontent va eSIM / E-commerce uchun)
VOICE_MAP_32_LANGUAGES: dict[str, tuple[str, str]] = {
    "uz": ("uz-UZ-SardorNeural", "uz-UZ-MadinaNeural"),
    "en": ("en-US-AndrewMultilingualNeural", "en-US-AvaMultilingualNeural"),
    "ru": ("ru-RU-DmitryNeural", "ru-RU-SvetlanaNeural"),
    "tr": ("tr-TR-AhmetNeural", "tr-TR-EmelNeural"),
    "ar": ("ar-SA-HamedNeural", "ar-SA-ZariyahNeural"),
    "kk": ("kk-KZ-DauletNeural", "kk-KZ-AigulNeural"),
    "az": ("az-AZ-BabekNeural", "az-AZ-BanuNeural"),
    "fa": ("fa-IR-FaridNeural", "fa-IR-DilaraNeural"),
    "zh": ("zh-CN-YunxiNeural", "zh-CN-XiaoxiaoNeural"),
    "ja": ("ja-JP-KeitaNeural", "ja-JP-NanamiNeural"),
    "ko": ("ko-KR-InJoonNeural", "ko-KR-SunHiNeural"),
    "hi": ("hi-IN-MadhurNeural", "hi-IN-SwaraNeural"),
    "ur": ("ur-PK-AsadNeural", "ur-PK-UzmaNeural"),
    "id": ("id-ID-ArdiNeural", "id-ID-GadisNeural"),
    "ms": ("ms-MY-OsmanNeural", "ms-MY-YasminNeural"),
    "de": ("de-DE-FlorianMultilingualNeural", "de-DE-SeraphinaMultilingualNeural"),
    "fr": ("fr-FR-RemyMultilingualNeural", "fr-FR-VivienneMultilingualNeural"),
    "es": ("es-ES-AlvaroNeural", "es-ES-ElviraNeural"),
    "pt": ("pt-BR-AntonioNeural", "pt-BR-FranciscaNeural"),
    "it": ("it-IT-GiuseppeMultilingualNeural", "it-IT-ElsaNeural"),
    "nl": ("nl-NL-MaartenNeural", "nl-NL-ColetteNeural"),
    "pl": ("pl-PL-MarekNeural", "pl-PL-ZofiaNeural"),
    "uk": ("uk-UA-OstapNeural", "uk-UA-PolinaNeural"),
    "cs": ("cs-CZ-AntoninNeural", "cs-CZ-VlastaNeural"),
    "ro": ("ro-RO-EmilNeural", "ro-RO-AlinaNeural"),
    "sv": ("sv-SE-MattiasNeural", "sv-SE-SofieNeural"),
    "vi": ("vi-VN-NamMinhNeural", "vi-VN-HoaiMyNeural"),
    "th": ("th-TH-NiwatNeural", "th-TH-PremwadeeNeural"),
    "el": ("el-GR-NestorasNeural", "el-GR-AthinaNeural"),
    "he": ("he-IL-AvriNeural", "he-IL-HilaNeural"),
    "hu": ("hu-HU-TamasNeural", "hu-HU-NoemiNeural"),
    "fi": ("fi-FI-HarriNeural", "fi-FI-NooraNeural"),
}

# Hozirda faol (RUNNING) Hugging Face ZeroGPU Talking Avatar & I2V Spaces ro'yxati
HF_TALKING_AVATAR_SPACES = [
    "multimodalart/MoDA-fast-talking-head",
    "fffiloni/EchoMimic",
    "kevinwang676/SadTalker",
]

HF_VIDEO_SPACES = [
    "Lightricks/ltx-video-distilled",
    "zerogpu-aoti/wan2-2-fp8da-aoti-faster",
    "r3gm/wan2-2-fp8da-aoti-preview",
]


def synthesize_30lang_voice(
    text: str,
    lang: str = "uz",
    gender: str = "male",
    output_id: str = "ml30",
) -> Optional[str]:
    """32 ta tildan istalgan birida 1.25x tezlikdagi toza diktor ovozini yaratadi."""
    from hf_ai_engine import generate_news_voiceover

    lang_code = (lang or "uz").lower()[:2]
    if lang_code in ("uz", "en", "ru"):
        return generate_news_voiceover(script=text, output_id=output_id, voice_gender=gender, lang=lang_code)

    pair = VOICE_MAP_32_LANGUAGES.get(lang_code, VOICE_MAP_32_LANGUAGES["en"])
    voice_name = pair[0] if gender == "male" else pair[1]
    out_mp3 = os.path.join(DATA_DIR, f"voice_{output_id}_{lang_code}.mp3")

    try:
        import edge_tts

        async def _run():
            comm = edge_tts.Communicate(text, voice_name, rate="+25%", pitch="-2Hz" if gender == "male" else "+0Hz")
            await comm.save(out_mp3)

        asyncio.run(_run())
        if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1500:
            logger.info(f"🌍 30+ Til Studio TTS ({lang_code.upper()} -> {voice_name}) tayyor: {out_mp3}")
            return out_mp3
        if os.path.exists(out_mp3):
            os.remove(out_mp3)
    except Exception as e:
        logger.warning(f"30+ til TTS xatolik ({lang_code}): {e}")
        if os.path.exists(out_mp3):
            try:
                os.remove(out_mp3)
            except OSError:
                pass
    return None


def _extract_video_result(res) -> Optional[str]:
    if isinstance(res, (list, tuple)):
        for item in res:
            p = _extract_video_result(item)
            if p:
                return p
        return None
    if isinstance(res, dict):
        cand = res.get("video") or res.get("path") or res.get("value")
        cand_s = str(cand) if cand else ""
        if cand_s and os.path.exists(cand_s) and os.path.getsize(cand_s) > 10000:
            return cand_s
        return None
    if (
        isinstance(res, str)
        and os.path.exists(res)
        and os.path.getsize(res) > 10000
        and res.lower().endswith((".mp4", ".webm", ".mov"))
    ):
        return res
    return None


def generate_hf_talking_avatar_video(
    portrait_image_path: str,
    audio_path: str,
    out_video_path: Optional[str] = None,
) -> Optional[str]:
    """
    Hugging Face API (MoDA / EchoMimic / SadTalker) orqali bitta rasm + ovozdan
    lab harakati va mimikasi 100% mos gapiruvchi video yaratadi.
    """
    if not os.path.exists(portrait_image_path) or not os.path.exists(audio_path):
        return None

    token = HF_TOKEN or os.getenv("HF_TOKEN") or None
    if out_video_path is None:
        h = hashlib.md5(f"{portrait_image_path}_{audio_path}".encode()).hexdigest()[:10]
        out_video_path = os.path.join(DATA_DIR, f"hf_talking_{h}.mp4")

    try:
        from gradio_client import Client, handle_file
    except Exception as e:
        logger.warning(f"gradio_client topilmadi: {e}")
        return None

    for space_id in HF_TALKING_AVATAR_SPACES:
        try:
            logger.info(f"🤗 Hugging Face Talking Avatar Space ulanmoqda: {space_id}...")
            client = Client(space_id, hf_token=token)
            res = client.predict(
                handle_file(portrait_image_path),
                handle_file(audio_path),
            )
            vid = _extract_video_result(res)
            if vid:
                os.makedirs(os.path.dirname(out_video_path) or ".", exist_ok=True)
                shutil.copy(vid, out_video_path)
                logger.info(f"✅ Hugging Face Talking Avatar video tayyor ({space_id}): {out_video_path}")
                return out_video_path
        except Exception as e:
            logger.info(f"ℹ️ {space_id} band yoki navbatda ({str(e)[:110]}), keyingi modelga o'tilmoqda...")
            continue

    return None


def generate_hf_i2v_scene(
    prompt: str,
    image_path: Optional[str] = None,
    out_video_path: Optional[str] = None,
) -> Optional[str]:
    """
    Hugging Face ZeroGPU (LTX-Video Distilled / Wan 2.2 FP8) orqali
    mavzuga mos kinematografik AI sahna videosini yaratadi.
    """
    token = HF_TOKEN or os.getenv("HF_TOKEN") or None
    if out_video_path is None:
        h = hashlib.md5(prompt.encode()).hexdigest()[:10]
        out_video_path = os.path.join(DATA_DIR, f"hf_scene_{h}.mp4")

    if os.path.exists(out_video_path) and os.path.getsize(out_video_path) > 25000:
        return out_video_path

    try:
        from gradio_client import Client, handle_file
    except Exception as e:
        logger.warning(f"gradio_client topilmadi (I2V): {e}")
        return None

    for space_id in HF_VIDEO_SPACES:
        try:
            client = Client(space_id, hf_token=token)
            if image_path and os.path.exists(image_path):
                res = client.predict(handle_file(image_path), prompt)
            else:
                res = client.predict(prompt)
            vid = _extract_video_result(res)
            if vid:
                os.makedirs(os.path.dirname(out_video_path) or ".", exist_ok=True)
                shutil.copy(vid, out_video_path)
                logger.info(f"🎬 Hugging Face AI Video ({space_id}) tayyor: {out_video_path}")
                return out_video_path
        except Exception as e:
            logger.info(f"ℹ️ {space_id} video yaratishda band ({str(e)[:110]}), keyingi modelga o'tilmoqda...")
            continue

    return None


def generate_hf_scene_video(prompt: str, output_id: str = "scene") -> Optional[str]:
    """video_2d_generator.py uchun qulay wrapper: jonli AI video-kadr yaratadi."""
    out_path = os.path.join(DATA_DIR, f"{output_id}.mp4")
    return generate_hf_i2v_scene(prompt=prompt, image_path=None, out_video_path=out_path)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="32 tilda Do'ppi-Bot / Hugging Face video generatori")
    parser.add_argument("--lang", default="uz", help="Til kodi (uz, en, ru, tr, ar, de, fr, es, ko, zh...)")
    parser.add_argument("--title", default="AI YANGILIGI", help="Video sarlavhasi")
    parser.add_argument("--text", required=True, help="Boshlovchi gapiradigan matn")
    args = parser.parse_args()

    from video_2d_generator import create_2d_explainer_video

    v_out = create_2d_explainer_video(
        title=args.title,
        summary=args.text,
        category=f"#{args.lang.upper()}_AI",
        source="AI STUDIO",
        reel_id=f"custom_{args.lang}",
        lang=args.lang,
        custom_script=args.text,
    )
    print("Tayyor video:", v_out)
