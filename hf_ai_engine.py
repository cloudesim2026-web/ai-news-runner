"""
Hugging Face, Neural Studio & Gemini 2.5 AI Engine —
Ovoz (Premium Narrator TTS: RU, EN, UZ), Surat (3D FLUX.1) va Video (B-Roll)
uchun barcha bepul modellarni boshqaruvchi modul.

Premium Ovozlar (100% Bexato Studiya Diktorlari):
- RUS TILI (lang='ru'): 'ru-RU-DmitryNeural' (rate='+6%', pitch='-2Hz') — Chuqur kinematografik diktor ovozi (0% xato!)
- INGLIZ TILI (lang='en'): 'en-US-AndrewMultilingualNeural' (rate='+5%', pitch='-2Hz') — Amerika dokumental/tech bloger ovozi (0% xato!)
- O'ZBEK TILI (lang='uz'): Google Gemini 2.5 Studio ('Orus' / 'Charon') + 'uz-UZ-MadinaNeural'
"""
from __future__ import annotations

import os
import wave
import shutil
import asyncio
import hashlib
import logging
import subprocess
import urllib.parse
import requests

from config import DATA_DIR, IMAGES_DIR, GEMINI_API_KEY, HF_TOKEN

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
}


def _save_pcm_to_wav(pcm_bytes: bytes, wav_path: str, sample_rate: int = 24000) -> bool:
    """Gemini TTS qaytargan 24kHz 16-bit mono PCM ma'lumotni toza .wav faylga yozadi."""
    try:
        with wave.open(wav_path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(pcm_bytes)
        return os.path.exists(wav_path) and os.path.getsize(wav_path) > 2000
    except Exception as e:
        logger.warning(f"WAV saqlashda xatolik: {e}")
        return False


def _apply_atempo_125x(file_path: str) -> str:
    """Audio tezligini tabiiy ohangni (pitch) saqlagan holda 1.25x ga tezlashtiradi."""
    if not file_path or not os.path.exists(file_path):
        return file_path
    try:
        try:
            import imageio_ffmpeg
            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            ffmpeg_exe = "ffmpeg"

        base, ext = os.path.splitext(file_path)
        fast_path = f"{base}_125x{ext}"
        cmd = [
            ffmpeg_exe,
            "-y",
            "-i",
            file_path,
            "-filter:a",
            "atempo=1.25",
            fast_path,
        ]
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45)
        if res.returncode == 0 and os.path.exists(fast_path) and os.path.getsize(fast_path) > 2000:
            os.replace(fast_path, file_path)
            logger.info("⚡ Ovoz tezligi 1.25x ga oshirildi.")
        elif os.path.exists(fast_path):
            os.remove(fast_path)
    except Exception as e:
        logger.warning(f"1.25x tezlashtirishda xatolik (asl tezlikda qoladi): {e}")
    return file_path


TTS_MODELS = [
    "gemini-2.5-flash-preview-tts",
    "gemini-3.1-flash-tts-preview",
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
]


def generate_news_voiceover(
    script: str,
    output_id: str = "news",
    voice_gender: str = "male",
    lang: str = "en",
    voice_style: str = "Charon",
    reference_audio: str | None = None,
) -> str | None:
    """
    Viral Reels ssenariysini 100% bexato, 1.25x tezlikdagi studiya diktori ovoziga aylantiradi:
    - lang='uz': Google Gemini 3.8/2.5 Studio ('Charon' — Hujjatli diktor, emotsiyali) -> uz-UZ-SardorNeural
    - lang='en': en-US-AndrewMultilingualNeural (rate='+25%', pitch='-2Hz')
    - lang='ru': ru-RU-DmitryNeural (rate='+25%', pitch='-2Hz')
    """
    wav_path = os.path.join(DATA_DIR, f"voice_{output_id}.wav")
    mp3_path = os.path.join(DATA_DIR, f"voice_{output_id}.mp3")

    # Xavfsizlik tekshiruvi: hech qachon tashqi API xato matnini ovozga aylantirma!
    low_sc = (script or "").lower()
    if not script or any(bad in low_sc for bad in ("api key", "reached its budget", "pollinations", "topping up the wallet")):
        logger.error("❌ Noto'g'ri (xato) ssenariy matni aniqlandi — ovoz generatsiya qilinmadi!")
        return None

    # 0-BOSQICH: 30+ xorijiy tillar (tr, ar, kk, ko, de, fr, es, zh, ja va b.) uchun 1.25x Neural Studio ovozi
    if lang not in ("uz", "en", "ru"):
        try:
            from hf_avatar_engine import VOICE_MAP_32_LANGUAGES
            import edge_tts

            pair = VOICE_MAP_32_LANGUAGES.get(lang.lower()[:2], VOICE_MAP_32_LANGUAGES["en"])
            v_name = pair[0] if voice_gender == "male" else pair[1]

            async def _run_multi30():
                comm = edge_tts.Communicate(script, v_name, rate="+25%", pitch="-2Hz" if voice_gender == "male" else "+0Hz")
                await comm.save(mp3_path)

            asyncio.run(_run_multi30())
            if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 1500:
                logger.info(f"🌍 30+ Til Studio Neural ({v_name}, {lang}, 1.25x) ovozi tayyor: {mp3_path}")
                return mp3_path
        except Exception as e:
            logger.warning(f"30+ til Neural ({lang}) xatolik: {e}")

    # 1-BOSQICH: INGLIZ VA RUS TILLARI UCHUN NATIVE STUDIO NEURAL VOICE (1.25x = +25%)
    if lang in ("ru", "en"):
        try:
            import edge_tts

            if lang == "ru":
                voice_name = "ru-RU-DmitryNeural" if voice_gender == "male" else "ru-RU-SvetlanaNeural"
                rate_str = "+25%"
                pitch_str = "-2Hz"
            else:
                voice_name = "en-US-AndrewMultilingualNeural" if voice_gender == "male" else "en-US-AvaMultilingualNeural"
                rate_str = "+25%"
                pitch_str = "-2Hz"

            async def _run_studio_neural():
                comm = edge_tts.Communicate(script, voice_name, rate=rate_str, pitch=pitch_str)
                await comm.save(mp3_path)

            asyncio.run(_run_studio_neural())
            if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 2000:
                logger.info(f"🎙 Premium Studio Neural ({voice_name}, {lang}, 1.25x) ovozi tayyor: {mp3_path}")
                return mp3_path
        except Exception as e:
            logger.warning(f"Studio Neural ({lang}) xatolik, Gemini TTS ga o'tilmoqda: {e}")

    # 2-BOSQICH: O'ZBEK TILI UCHUN ASOSIY — Google Gemini 3.8/2.5 Studio TTS ('Charon' emotsiyali diktor)
    if GEMINI_API_KEY:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=GEMINI_API_KEY)
            chosen_voice = voice_style if voice_style in ("Charon", "Orus", "Fenrir", "Puck", "Aoede") else "Charon"

            def _synthesize_chunk(chunk_text: str) -> bytes:
                # MUHIM: Gemini TTS modellari contents ichidagi barcha so'zlarni to'g'ridan-to'g'ri o'qiydi!
                # Shu sababli rejissyor ko'rsatmasi QO'SHILMAYDI — faqat ssenariy matnining o'zi yuboriladi!
                clean_chunk = chunk_text.strip()
                last_tts_err = None
                for tts_model in TTS_MODELS:
                    try:
                        resp = client.models.generate_content(
                            model=tts_model,
                            contents=clean_chunk,
                            config=types.GenerateContentConfig(
                                response_modalities=["AUDIO"],
                                speech_config=types.SpeechConfig(
                                    voice_config=types.VoiceConfig(
                                        prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                            voice_name=chosen_voice
                                        )
                                    )
                                ),
                            ),
                        )
                        data = resp.candidates[0].content.parts[0].inline_data.data or b""
                        if data:
                            logger.info(f"🔊 Studio TTS model ishlatildi: {tts_model}")
                            return data
                    except Exception as tts_err:
                        last_tts_err = tts_err
                        logger.warning(f"⚠️ TTS model {tts_model} xatolik berdi: {tts_err}, zaxira TTS ga o'tilmoqda...")
                if last_tts_err:
                    raise last_tts_err
                return b""

            sentences = [s.strip() for s in script.replace("!", "!|").replace("?", "?|").replace(".", ".|").split("|") if s.strip()]
            if len(script.split()) > 60 and len(sentences) >= 4:
                mid = len(sentences) // 2
                part1 = " ".join(sentences[:mid])
                part2 = " ".join(sentences[mid:])
                pcm_data = _synthesize_chunk(part1) + _synthesize_chunk(part2)
            else:
                pcm_data = _synthesize_chunk(script)

            if pcm_data and _save_pcm_to_wav(pcm_data, wav_path, sample_rate=24000):
                _apply_atempo_125x(wav_path)
                logger.info(f"🎙 Gemini Studio TTS ({chosen_voice}, {lang}, 1.25x) ovozi tayyor: {wav_path}")
                return wav_path
        except Exception as e:
            logger.warning(f"Gemini Studio TTS xatolik: {e}")

    # 3-BOSQICH: Zaxira Edge-TTS (1.25x tezlikda)
    try:
        import edge_tts

        voice_name = "uz-UZ-SardorNeural" if lang == "uz" else ("ru-RU-DmitryNeural" if lang == "ru" else "en-US-AndrewMultilingualNeural")

        async def _run_fallback():
            comm = edge_tts.Communicate(script, voice_name, rate="+25%")
            await comm.save(mp3_path)

        asyncio.run(_run_fallback())
        if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 1000:
            return mp3_path
    except Exception as e:
        logger.warning(f"Fallback TTS xatolik: {e}")

    return None


def generate_hf_image(title: str, source: str) -> str | None:
    """
    Hugging Face FLUX.1-schnell (Gradio 5 REST API) va zaxira Gemini Image orqali
    fotorealistik studiya suratini bepul yaratadi.
    """
    prompt = (
        f"dramatic ultra-detailed editorial tech photograph representing: {title[:95]}, "
        f"cinematic Apple keynote and futuristic studio lighting, vivid colors, shallow depth of field, "
        f"strictly NO text, NO letters, NO watermarks"
    )
    hashed = hashlib.md5(f"{title}_{source}".encode()).hexdigest()[:10]
    out_path = os.path.join(IMAGES_DIR, f"official_hf_{hashed}.jpg")

    if os.path.exists(out_path) and os.path.getsize(out_path) > 15000:
        return out_path

    # 1. Asosiy: Bepul va tez Hugging Face FLUX.1-schnell (6 soniyada tayyor!)
    try:
        from visual_storyboard_engine import generate_flux_vertical_image

        flux_res = generate_flux_vertical_image(prompt, out_path, width=1024, height=1024, seed=77)
        if flux_res and os.path.exists(flux_res):
            return flux_res
    except Exception as e:
        logger.warning(f"FLUX.1 rasm generatsiyasida ogohlantirish: {e}")

    # 2. Zaxira: Gemini Image modellari
    if GEMINI_API_KEY:
        try:
            from google import genai
            from google.genai import types
            from PIL import Image
            import io

            client = genai.Client(api_key=GEMINI_API_KEY)
            for img_model in ("gemini-3.1-flash-lite-image", "gemini-2.5-flash-image"):
                try:
                    resp = client.models.generate_content(
                        model=img_model,
                        contents=prompt,
                        config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
                    )
                    for part in resp.candidates[0].content.parts:
                        if part.inline_data and part.inline_data.data:
                            im = Image.open(io.BytesIO(part.inline_data.data)).convert("RGB")
                            im.save(out_path, "JPEG", quality=94)
                            logger.info(f"🎨 {img_model} orqali AI sahna surati yaratildi: {out_path}")
                            return out_path
                except Exception:
                    continue
        except Exception as e:
            logger.warning(f"Gemini Image generatsiyasida xatolik: {e}")

    return None


def generate_hf_broll_video(
    title: str,
    source: str,
    image_path: str | None = None,
) -> str | None:
    """Hugging Face'dagi bepul video generatorlar orqali 5 soniyalik AI video (B-roll) generatsiya qiladi."""
    prompt = (
        f"cinematic smooth 3d camera motion, futuristic apple liquid glass technology laboratory "
        f"representing {source}, glowing iridescent holograms, 4k broadcast news b-roll"
    )
    hashed = hashlib.md5(f"{title}_{source}".encode()).hexdigest()[:10]
    out_video = os.path.join(DATA_DIR, f"broll_{hashed}.mp4")

    if os.path.exists(out_video) and os.path.getsize(out_video) > 20000:
        return out_video

    for space_id in ("Lightricks/ltx-video-distilled", "zerogpu-aoti/wan2-2-fp8da-aoti-faster"):
        try:
            from gradio_client import Client

            client = Client(space_id, hf_token=HF_TOKEN or None)
            res = client.predict(prompt)
            vid_file = res[0] if isinstance(res, (list, tuple)) else res
            if isinstance(vid_file, dict):
                vid_file = vid_file.get("video") or vid_file.get("path")
            if vid_file and os.path.exists(str(vid_file)):
                shutil.copy(str(vid_file), out_video)
                return out_video
        except Exception:
            pass

    return None
