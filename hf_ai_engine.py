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
import re
import json
import wave
import shutil
import asyncio
import hashlib
import logging
import subprocess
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


def _get_ffmpeg_exe() -> str:
    """imageio_ffmpeg yoki tizim ffmpeg binarini qaytaradi."""
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def _apply_natural_pacing(file_path: str, tempo: float = 1.20) -> str:
    """
    Audio tezligini tabiiy ohangni (pitch) saqlagan holda 1.20x (tezkor jonli diktor tempi) ga
    moslaydi va 0.14 soniyadan uzun o'lik pauzalarni silliq qisqartiradi.
    """
    if not file_path or not os.path.exists(file_path):
        return file_path
    base, ext = os.path.splitext(file_path)
    fast_path = f"{base}_paced{ext}"
    try:
        ffmpeg_exe = _get_ffmpeg_exe()
        af = (
            f"atempo={tempo:.2f},"
            "silenceremove=stop_periods=-1:stop_duration=0.14:stop_threshold=-38dB"
        )
        cmd = [
            ffmpeg_exe,
            "-y",
            "-i",
            file_path,
            "-filter:a",
            af,
            fast_path,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
        if res.returncode == 0 and os.path.exists(fast_path) and os.path.getsize(fast_path) > 2000:
            os.replace(fast_path, file_path)
            logger.info(f"⚡ Ovoz tempi {tempo:.2f}x va toza pauza kesimi qo'llandi.")
        elif res.returncode != 0:
            # Zaxira: faqat atempo o'zi
            cmd2 = [ffmpeg_exe, "-y", "-i", file_path, "-filter:a", f"atempo={tempo:.2f}", fast_path]
            res2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=45)
            if res2.returncode == 0 and os.path.exists(fast_path) and os.path.getsize(fast_path) > 2000:
                os.replace(fast_path, file_path)
                logger.info(f"⚡ Ovoz tezligi {tempo:.2f}x ga oshirildi.")
    except Exception as e:
        logger.warning(f"Ovoz tempini sozlashda xatolik (asl tezlikda qoladi): {e}")
    finally:
        if os.path.exists(fast_path):
            try:
                os.remove(fast_path)
            except OSError:
                pass
    return file_path


def _normalize_uzbek_orthography(text: str) -> str:
    """
    Gemini 3.1 Flash TTS o'zbek tilini 0% aksent bilan o'qishi uchun
    o'/g' va tutuq belgilarini haqiqiy o'zbek adabiy imlosiga (oʻ, gʻ, ʼ) keltiradi.
    """
    if not text:
        return ""
    s = text.strip()
    s = re.sub(r"([OoGg])['’`‘]", lambda m: m.group(1) + "\u02bb", s)
    s = re.sub(r"(?<=[A-Za-z\u02bb])['’`](?=[A-Za-z])", "\u02bc", s)
    s = s.replace("%", " foiz ").replace("$", " dollar ")
    return re.sub(r"\s+", " ", s).strip()


def normalize_video_audio_loudness(
    video_path: str,
    target_i: float = -14.0,
    target_tp: float = -1.5,
    target_lra: float = 11.0,
) -> bool:
    """
    Reels/Shorts platforma standarti (-14 LUFS, true peak <= -1 dBTP) bo'yicha
    videoning audio trekini ikki bosqichli FFmpeg loudnorm bilan normallashtiradi.
    Videoni qayta kodlamaydi (-c:v copy) va streaming uchun +faststart qo'shadi.
    """
    if not video_path or not os.path.exists(video_path):
        return False

    ffmpeg_exe = _get_ffmpeg_exe()
    base, ext = os.path.splitext(video_path)
    tmp_path = f"{base}_lufs{ext}"

    try:
        # 1-bosqich: Integratsiyalashgan LUFS va True Peak ko'rsatkichlarini o'lchash
        cmd_measure = [
            ffmpeg_exe,
            "-y",
            "-i",
            video_path,
            "-vn",
            "-af",
            f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
            "-f",
            "null",
            "-",
        ]
        res1 = subprocess.run(cmd_measure, capture_output=True, text=True, timeout=60)
        m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res1.stderr or "", re.DOTALL)
        if not m:
            return False

        stats = json.loads(m.group(0))
        input_i_raw = str(stats.get("input_i", ""))
        if not input_i_raw or "inf" in input_i_raw.lower():
            return False

        # 2-bosqich: O'lchangan qiymatlar bilan aniq chiziqli normalizatsiya (-c:v copy)
        af_pass2 = (
            f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:"
            f"measured_I={stats['input_i']}:"
            f"measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:"
            f"measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true"
        )
        cmd_apply = [
            ffmpeg_exe,
            "-y",
            "-i",
            video_path,
            "-c:v",
            "copy",
            "-af",
            af_pass2,
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            tmp_path,
        ]
        res2 = subprocess.run(cmd_apply, capture_output=True, text=True, timeout=90)
        if res2.returncode == 0 and os.path.exists(tmp_path) and os.path.getsize(tmp_path) > 10000:
            os.replace(tmp_path, video_path)
            logger.info(
                f"🔊 Audio -14 LUFS ga normallashtirildi "
                f"(oldin={stats['input_i']} LUFS -> maqsad={target_i} LUFS, TP<={target_tp} dBTP)"
            )
            return True
        logger.warning(f"loudnorm 2-bosqich ogohlantirish: {(res2.stderr or '')[-200:]}")
    except Exception as e:
        logger.warning(f"Audio loudness normalizatsiya ogohlantirish: {e}")
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
    return False


TTS_MODELS = [
    "gemini-3.1-flash-tts-preview",
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
    "gemini-2.5-flash-preview-tts",
]

UZ_NARRATOR_STYLE = (
    "Native Uzbek narrator from Tashkent speaking pure literary Uzbek (O\u02bbzbek adabiy tili) "
    "with zero foreign accent. Crisp, lively, expressive tech explainer and documentary voice "
    "with an intriguing opening hook, clear articulation of o\u02bb, g\u02bb, q, x, h, natural pauses, "
    "and warm confident energy."
)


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

    # 2-BOSQICH: O'ZBEK TILI UCHUN ASOSIY — Google Gemini 3.1 Flash TTS ('Charon' aksentsiz Toshkent adabiy diktori)
    if GEMINI_API_KEY:
        try:
            import time as _time
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(timeout=75000))
            chosen_voice = voice_style if voice_style in ("Charon", "Orus", "Fenrir", "Puck", "Aoede") else "Charon"

            def _synthesize_chunk(chunk_text: str) -> bytes:
                # Gemini 3.1 Flash TTS uchun o'zbek imlosi (oʻ/gʻ) + qo'shtirnoqli Toshkent diktor rejissyor ko'rsatmasi
                # (nega_tv_studio da 100% aksentsiz sinalgan format!)
                clean_chunk = _normalize_uzbek_orthography(chunk_text) if lang == "uz" else chunk_text.strip()
                payload_text = f'{UZ_NARRATOR_STYLE}\n\n"{clean_chunk}"' if lang == "uz" else clean_chunk
                last_tts_err = None
                for tts_model in TTS_MODELS:
                    for attempt in range(2):
                        try:
                            resp = client.models.generate_content(
                                model=tts_model,
                                contents=payload_text,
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
                            cands = getattr(resp, "candidates", None) or []
                            parts = getattr(cands[0].content, "parts", None) or [] if cands and cands[0].content else []
                            data = b""
                            for part in parts:
                                inline = getattr(part, "inline_data", None)
                                if inline and getattr(inline, "data", None):
                                    data = inline.data
                                    break
                            if data:
                                logger.info(f"🔊 Sof O'zbek Studio TTS ishlatildi: {tts_model} ({chosen_voice})")
                                return data
                        except Exception as tts_err:
                            last_tts_err = tts_err
                            err_s = str(tts_err)
                            if ("429" in err_s or "503" in err_s) and attempt == 0:
                                logger.warning(f"⏳ TTS {tts_model} vaqtincha band, 12s kutib qayta urinilmoqda...")
                                _time.sleep(12)
                                continue
                            logger.warning(f"⚠️ TTS model {tts_model} xatolik berdi: {tts_err}, zaxira TTS ga o'tilmoqda...")
                            break
                if last_tts_err:
                    raise last_tts_err
                return b""

            sentences = [s.strip() for s in script.replace("!", "!|").replace("?", "?|").replace(".", ".|").split("|") if s.strip()]
            if len(script.split()) > 85 and len(sentences) >= 4:
                mid = len(sentences) // 2
                part1 = " ".join(sentences[:mid])
                part2 = " ".join(sentences[mid:])
                pcm_data = _synthesize_chunk(part1) + _synthesize_chunk(part2)
            else:
                pcm_data = _synthesize_chunk(script)

            if pcm_data and _save_pcm_to_wav(pcm_data, wav_path, sample_rate=24000):
                _apply_natural_pacing(wav_path, tempo=1.20)
                logger.info(f"🎙 Gemini 3.1 Studio TTS ({chosen_voice}, {lang}, 1.20x) ovozi tayyor: {wav_path}")
                return wav_path
        except Exception as e:
            logger.error(f"❌ Gemini Studio TTS muvaffaqiyatsiz: {e}")

    # O'ZBEK TILI UCHUN QAT'IY SIFAT QOIDASI: robotik/aksentli Edge-TTS (SardorNeural) bilan xunuk video CHIQARILMASIN!
    if lang == "uz":
        logger.error("🛑 Sifat himoyasi: Gemini 3.1/3.8 O'zbek TTS ishlamagani uchun robotik Edge-TTS rad etildi!")
        return None

    # 3-BOSQICH: Faqat boshqa tillar uchun zaxira Edge-TTS
    try:
        import edge_tts

        voice_name = "ru-RU-DmitryNeural" if lang == "ru" else "en-US-AndrewMultilingualNeural"

        async def _run_fallback():
            comm = edge_tts.Communicate(script, voice_name, rate="+18%")
            await comm.save(mp3_path)

        asyncio.run(_run_fallback())
        if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 1000:
            return mp3_path
        if os.path.exists(mp3_path):
            os.remove(mp3_path)
    except Exception as e:
        logger.warning(f"Fallback TTS xatolik: {e}")
        if os.path.exists(mp3_path):
            try:
                os.remove(mp3_path)
            except OSError:
                pass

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

            client = genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(timeout=60000))
            for img_model in ("gemini-3.1-flash-lite-image", "gemini-2.5-flash-image"):
                try:
                    resp = client.models.generate_content(
                        model=img_model,
                        contents=prompt,
                        config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
                    )
                    cands = getattr(resp, "candidates", None) or []
                    parts = getattr(cands[0].content, "parts", None) or [] if cands and cands[0].content else []
                    for part in parts:
                        inline = getattr(part, "inline_data", None)
                        if inline and getattr(inline, "data", None):
                            with Image.open(io.BytesIO(inline.data)) as raw_im:
                                im = raw_im.convert("RGB")
                            im.save(out_path, "JPEG", quality=94)
                            logger.info(f"🎨 {img_model} orqali AI sahna surati yaratildi: {out_path}")
                            return out_path
                except Exception as img_err:
                    logger.warning(f"Gemini Image ({img_model}) ogohlantirish: {img_err}")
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
        except Exception as e:
            logger.warning(f"HF B-roll ({space_id}) ogohlantirish: {e}")

    return None
