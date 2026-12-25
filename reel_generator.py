"""
Instagram Reels uchun HAQIQIY 3D SPATIAL LIQUID GLASS + PREMIUM STUDIO OVOZLI (EN / RU / UZ) video generatori.

3D Vizual Xususiyatlar:
1. 3D Extruded Glass Slabs: Har bir karta pastki 3D qalinlik qirrasi (6px 3D bevel),
   chuqur loyqalangan 3D soya (GaussianBlur) va yuqori spekulyar nur (3D Specular Rim) bilan havoda muallaq turadi.
2. 3D Glossy Spheres & Spatial Grid: Orqa fonda hajmli 3D kristall sharlar va perspektiv nurlar.
3. 3D Cylindrical Progress Tubes: Ichki soyali va ustki yaltiroq nurli 3D silindr shkalalar.
4. Multi-Scene 3D AI Visuals: Har bir voqea uchun 3 ta alohida 3D AI sahna almashinuvi + 0-3s Camera Punch-In Zoom.
5. 3 Tilda To'liq Qo'llab-quvvatlash: Ingliz ('en'), Rus ('ru') va O'zbek ('uz').
"""
from __future__ import annotations

import os
import re
import math
import textwrap
import logging
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from moviepy.editor import VideoClip, VideoFileClip, AudioFileClip, CompositeAudioClip
from moviepy.audio.AudioClip import AudioArrayClip
from moviepy.audio.fx.all import audio_loop, volumex, audio_fadeout

from config import IMAGES_DIR, BASE_DIR, DATA_DIR
from mascot_doppi_bot import render_talking_3d_doppi_bot, extract_audio_envelope

logger = logging.getLogger(__name__)

WIDTH, HEIGHT = 1080, 1920
FPS = 24
DEFAULT_DURATION = 12.0

# 3D Spatial Liquid Glass Palitrasi
BG_LIGHT_TOP = (246, 249, 255)
BG_LIGHT_BOTTOM = (228, 236, 250)
GLASS_FILL = (255, 255, 255)
GLASS_BORDER = (205, 218, 240)
EXTRUDE_3D = (172, 192, 224)        # 3D shisha qalinligi (pastki 3D qirra)
SHADOW_3D = (182, 198, 226)         # 3D chuqur soya
CYAN_ACCENT = (0, 118, 255)         # 3D Electric Blue
PURPLE_ACCENT = (130, 50, 245)      # 3D Neon Violet
GREEN_ACCENT = (0, 172, 95)         # 3D Emerald
GOLD_ACCENT = (230, 135, 0)         # 3D Amber Gold
RED_LIVE = (235, 40, 55)            # 3D Broadcast Red
TEXT_DARK = (12, 20, 38)            # Chuqur obsidian matn
TEXT_BODY = (45, 60, 82)
TEXT_MUTED = (90, 106, 130)

LOGO_PATH = os.path.join(IMAGES_DIR, "brand_logo.jpg")
AUDIO_PATH = os.path.join(BASE_DIR, "data", "tech_beat.mp3")


def _ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - ((1.0 - x) ** 3)


def _ease_in_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 4.0 * x * x * x if x < 0.5 else 1.0 - ((-2.0 * x + 2.0) ** 3) / 2.0


def _make_grain_layer(seed: int = 77, strength: int = 4) -> np.ndarray:
    """Yorug' Liquid Glass uchun nozik deterministik donadorlik qatlami."""
    rng = np.random.default_rng(seed)
    tile = rng.integers(-strength, strength + 1, size=(240, 240, 1), dtype=np.int16)
    return np.tile(tile, ((HEIGHT // 240) + 1, (WIDTH // 240) + 1, 1))[:HEIGHT, :WIDTH, :]


def _get_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Lotin va Kirill (Rus) harflarini 100% tiniq ko'rsatuvchi shriftni oladi."""
    font_candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf" if bold else "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    ]
    for p in font_candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _clean_text(text: str) -> str:
    """Fontlarda □ bo'lib chiqmasligi uchun barcha emojilarni tozalaydi (Lotin va Kirillni saqlaydi)."""
    if not text:
        return ""
    emoji_pattern = re.compile(
        "[\U00010000-\U0010ffff]"
        "|[\u2600-\u27bf]"
        "|[\u2300-\u23ff]"
        "|[\u2b50\u2b55\u2934\u2935]"
        "|[\u25a0-\u25ff]"
        "|[\ufe00-\ufe0f]"
        "|[\u200d]"
        "|[\u2190-\u21ff]"
    )
    cleaned = emoji_pattern.sub("", text).strip()
    return re.sub(r"\s+", " ", cleaned).strip()


def _get_category_color(category: str) -> tuple[int, int, int]:
    cat_upper = category.upper()
    if any(k in cat_upper for k in ("INQIROZ", "DRAMA", "SHOK", "SHOCK", "ШОК")):
        return (235, 40, 55)
    elif any(k in cat_upper for k in ("RELIZ", "MODEL", "SECRET", "SIR", "СЕКРЕТ")):
        return (0, 168, 95)
    elif any(k in cat_upper for k in ("REYTING", "TEZLIK", "BENCHMARK", "РЕЙТИНГ")):
        return (0, 118, 255)
    elif any(k in cat_upper for k in ("MOLIYA", "DAROMAD", "MONEY", "ДОХОД")):
        return (225, 135, 0)
    else:
        return (130, 50, 245)


def _draw_3d_glass_slab(
    draw: ImageDraw.ImageDraw,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    radius: int = 24,
    fill_color: tuple[int, int, int] = (255, 255, 255),
    border_color: tuple[int, int, int] = GLASS_BORDER,
    extrude_color: tuple[int, int, int] = EXTRUDE_3D,
    depth: int = 7,
    border_width: int = 2,
) -> None:
    """
    Haqiqiy 3D hajmli shisha plita (3D Spatial Glass Slab) chizadi:
    1. Pastki chuqur 3D soya
    2. 3D qalinlik qirrasi (Extruded 3D Bevel)
    3. Asosiy shisha yuza
    4. Yuqori spekulyar nur (3D Specular Highlight)
    """
    # 1. Chuqur 3D soya
    draw.rounded_rectangle(
        [(x1 + 5, y1 + depth + 6), (x2 + 5, y2 + depth + 8)],
        radius=radius,
        fill=SHADOW_3D,
    )
    # 2. 3D Extruded pastki devor (shisha qalinligi)
    draw.rounded_rectangle(
        [(x1, y1 + depth), (x2, y2 + depth)],
        radius=radius,
        fill=extrude_color,
        outline=(150, 175, 212),
        width=1,
    )
    # 3. Asosiy shisha yuza
    draw.rounded_rectangle(
        [(x1, y1), (x2, y2)],
        radius=radius,
        fill=fill_color,
        outline=border_color,
        width=border_width,
    )
    # 4. Yuqori 3D spekulyar yaltiroq chiziq
    draw.line(
        [(x1 + radius, y1 + 2), (x2 - radius, y1 + 2)],
        fill=(255, 255, 255),
        width=3,
    )


def _draw_3d_sphere(img: Image.Image, cx: int, cy: int, radius: int, base_rgb: tuple[int, int, int]) -> None:
    """Orqa fonda haqiqiy 3D hajmli yaltiroq kristall shar chizadi."""
    d = radius * 2
    sphere = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(sphere)

    # Tashqi shar
    s_draw.ellipse([(0, 0), (d - 1, d - 1)], fill=(*base_rgb, 55))
    # O'rta yorug'lik
    s_draw.ellipse([(int(d * 0.12), int(d * 0.12)), (int(d * 0.78), int(d * 0.78))], fill=(255, 255, 255, 70))
    # Yuqori chap 3D spekulyar blik
    s_draw.ellipse([(int(d * 0.22), int(d * 0.18)), (int(d * 0.45), int(d * 0.38))], fill=(255, 255, 255, 160))

    sphere = sphere.filter(ImageFilter.GaussianBlur(8))
    img.paste(sphere, (cx - radius, cy - radius), sphere)


def _split_into_subtitle_chunks(script: str, words_per_chunk: int = 5) -> list[str]:
    """Diktor matnini ekranda jonli almashib turuvchi 5 so'zli subtitr bo'laklariga ajratadi."""
    cleaned = _clean_text(script)
    words = cleaned.split()
    if not words:
        return [""]
    chunks = []
    for i in range(0, len(words), words_per_chunk):
        chunks.append(" ".join(words[i : i + words_per_chunk]))
    return chunks


def _build_sfx_clip(duration: float, unlock_times: list[float]) -> AudioArrayClip | None:
    """
    Viral montaj uchun studiya ovoz effektlari (SFX):
    - t=0.05s da Hook Bass/Whoosh
    - Har bir 3D karta qulfdan ochilganda Apple Glass Chime/Pop (880Hz + 1320Hz)
    """
    try:
        sr = 44100
        total_samples = int(duration * sr)
        audio = np.zeros((total_samples, 2), dtype=np.float32)

        hook_len = int(0.45 * sr)
        if hook_len < total_samples:
            t_arr = np.linspace(0, 0.45, hook_len, endpoint=False)
            freq_sweep = np.linspace(260, 65, hook_len)
            env = np.exp(-t_arr * 6.5) * np.sin(np.pi * t_arr / 0.45)
            wave_sig = 0.22 * env * np.sin(2 * np.pi * freq_sweep * t_arr)
            start_idx = int(0.03 * sr)
            end_idx = min(total_samples, start_idx + hook_len)
            seg_len = end_idx - start_idx
            audio[start_idx:end_idx, 0] += wave_sig[:seg_len]
            audio[start_idx:end_idx, 1] += wave_sig[:seg_len]

        chime_len = int(0.22 * sr)
        t_c = np.linspace(0, 0.22, chime_len, endpoint=False)
        env_c = np.exp(-t_c * 16.0)
        chime_sig = 0.16 * env_c * (
            0.6 * np.sin(2 * np.pi * 880 * t_c) + 0.4 * np.sin(2 * np.pi * 1320 * t_c)
        )

        for ut in unlock_times:
            s_idx = int(ut * sr)
            if 0 <= s_idx < total_samples - chime_len:
                audio[s_idx : s_idx + chime_len, 0] += chime_sig
                audio[s_idx : s_idx + chime_len, 1] += chime_sig

        return AudioArrayClip(audio, fps=sr)
    except Exception as e:
        logger.warning(f"SFX yaratishda xatolik: {e}")
        return None


def _generate_uzbek_voiceover(
    title: str,
    summary: str,
    reel_id: str,
    lang: str = "en",
    custom_script: str | None = None,
    voice_style: str = "Charon",
) -> tuple[str | None, str]:
    """
    Premium Studio Narrator TTS (UZ: Gemini 2.5 Charon, EN: AndrewMultilingualNeural)
    orqali 100% bexato insoniy ovoz yaratadi.
    """
    from hf_ai_engine import generate_news_voiceover

    if custom_script:
        script = custom_script
    else:
        clean_t = _clean_text(title)
        clean_s = _clean_text(summary)
        if lang == "ru":
            script = (
                f"{clean_t}. {clean_s[:190]} "
                f"Досмотрите до конца и переходите в наш Телеграм канал за полной версией!"
            )
        elif lang == "en":
            script = (
                f"{clean_t}. {clean_s[:190]} "
                f"Watch till the end and grab the full link on our Telegram channel!"
            )
        else:
            try:
                from translator import generate_viral_reel_script
                script = generate_viral_reel_script(clean_t, clean_s, "AI News")
            except Exception as e:
                logger.warning(f"Ssenariy generator zaxirasiga o'tildi: {e}")
                script = (
                    f"{clean_t}! {clean_s[:180]} "
                    f"To'liq tahlil va bepul havolalar Telegram kanalimizda!"
                )

    voice_path = generate_news_voiceover(
        script=script,
        output_id=reel_id,
        voice_gender="male",
        lang=lang,
        voice_style=voice_style,
    )
    return voice_path, script


def _create_liquid_backdrop() -> Image.Image:
    """Haqiqiy 3D Spatial Liquid Glass orqa fon, 3D perspektiv to'r va 3D kristall sharlarni yaratadi."""
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_LIGHT_TOP)
    draw = ImageDraw.Draw(img)

    for y in range(HEIGHT):
        ratio = y / HEIGHT
        r = int(BG_LIGHT_TOP[0] * (1 - ratio) + BG_LIGHT_BOTTOM[0] * ratio)
        g = int(BG_LIGHT_TOP[1] * (1 - ratio) + BG_LIGHT_BOTTOM[1] * ratio)
        b = int(BG_LIGHT_TOP[2] * (1 - ratio) + BG_LIGHT_BOTTOM[2] * ratio)
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b))

    # 3D Spatial Perspektiv Grid (nozik 3D chuqurlik chiziqlari)
    for gx in range(90, WIDTH, 180):
        draw.line([(gx, 180), (gx, HEIGHT - 180)], fill=(220, 230, 246), width=1)
    for gy in range(220, HEIGHT - 180, 180):
        draw.line([(60, gy), (WIDTH - 60, gy)], fill=(220, 230, 246), width=1)

    # Iridescent 3D nurlar
    glow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glow)
    g_draw.ellipse([(30, 200), (680, 850)], fill=(0, 190, 255, 48))
    g_draw.ellipse([(360, 640), (WIDTH - 20, 1340)], fill=(255, 100, 210, 38))
    g_draw.ellipse([(100, 1050), (880, 1740)], fill=(140, 80, 255, 36))
    glow = glow.filter(ImageFilter.GaussianBlur(95))
    img.paste(glow, (0, 0), glow)

    # 3D Glossy Orbs (Hajmli 3D sharlar)
    _draw_3d_sphere(img, 135, 310, 75, (0, 180, 255))
    _draw_3d_sphere(img, WIDTH - 120, 920, 85, (165, 85, 255))
    _draw_3d_sphere(img, 150, 1365, 65, (0, 210, 170))

    # Nozik chet vinyetkasi (chuqurlik va kontrast uchun)
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    dx = (xx - WIDTH * 0.5) / (WIDTH * 0.5)
    dy = (yy - HEIGHT * 0.5) / (HEIGHT * 0.5)
    edge_a = np.clip((np.sqrt(dx * dx + dy * dy) - 0.65) / 0.75, 0.0, 1.0) ** 1.4 * 46.0
    vig_rgba = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
    vig_rgba[..., :3] = (14, 22, 42)
    vig_rgba[..., 3] = edge_a.astype(np.uint8)
    img = Image.alpha_composite(img.convert("RGBA"), Image.fromarray(vig_rgba, mode="RGBA")).convert("RGB")

    return img


def _prepare_base_frame(
    title: str,
    summary: str,
    category: str,
    source: str,
    lang: str = "en",
) -> tuple[Image.Image, int, int, int, int]:
    """Instagram Safe Area (y: 250 - 1385) ichida Haqiqiy 3D Spatial Liquid Glass TV interfeysini chizadi."""
    clean_title = _clean_text(title)
    default_cat = "AI НОВОСТИ" if lang == "ru" else ("AI NEWS" if lang == "en" else "AI YANGILIKLARI")
    clean_cat = _clean_text(category) or default_cat
    default_src = "Официальный источник" if lang == "ru" else ("Official Source" if lang == "en" else "Rasmiy manba")
    clean_src = _clean_text(source) or default_src

    img = _create_liquid_backdrop()
    draw = ImageDraw.Draw(img)

    cat_color = _get_category_color(category)

    # ─── 1. TEPADAGI 3D BREND VA KATEGORIYA PANELI (y: 252 - 322) ────
    bar_y = 252
    bar_w = 900
    bar_x = (WIDTH - bar_w) // 2

    # Chap: 3D Brend kapsulasi
    brand_w = 285
    _draw_3d_glass_slab(
        draw,
        bar_x,
        bar_y,
        bar_x + brand_w,
        bar_y + 66,
        radius=20,
        fill_color=(255, 255, 255),
        border_color=GLASS_BORDER,
        extrude_color=EXTRUDE_3D,
        depth=6,
    )

    if os.path.exists(LOGO_PATH):
        try:
            logo_img = Image.open(LOGO_PATH).convert("RGB")
            logo_img = logo_img.resize((50, 50), Image.Resampling.LANCZOS)
            img.paste(logo_img, (bar_x + 12, bar_y + 8))
        except Exception:
            pass

    font_nick = _get_font(26, bold=True)
    draw.text((bar_x + 72, bar_y + 18), "@aihabaruz", fill=TEXT_DARK, font=font_nick)

    # O'ng: 3D Kategoriya kapsulasi
    font_badge = _get_font(22, bold=True)
    badge_label = f"• {clean_cat.lstrip('#').strip()}"
    bbox = draw.textbbox((0, 0), badge_label, font=font_badge)
    badge_box_w = (bbox[2] - bbox[0]) + 40
    badge_x = bar_x + bar_w - badge_box_w

    _draw_3d_glass_slab(
        draw,
        badge_x,
        bar_y,
        badge_x + badge_box_w,
        bar_y + 66,
        radius=20,
        fill_color=(255, 255, 255),
        border_color=cat_color,
        extrude_color=EXTRUDE_3D,
        depth=6,
    )
    draw.text((badge_x + 20, bar_y + 20), badge_label, fill=cat_color, font=font_badge)

    # ─── 2. ASOSIY 3D EKRAN PORTALI O'LCHAMI (y: 338 - 928, bo'yi 590) ───
    card_x = bar_x
    card_y = 338
    card_w = bar_w
    card_h = 590

    # 3D Portal ostidagi chuqur soya va 3D qalinlik qirrasi
    draw.rounded_rectangle(
        [(card_x + 6, card_y + 12), (card_x + card_w + 6, card_y + card_h + 16)],
        radius=28,
        fill=SHADOW_3D,
    )
    draw.rounded_rectangle(
        [(card_x - 3, card_y + 8), (card_x + card_w + 3, card_y + card_h + 10)],
        radius=28,
        fill=EXTRUDE_3D,
    )

    # ─── 3. PASTKI 3D SPATIAL GLASS MATN PLITASI (y: 950 - 1375) ──
    text_y = card_y + card_h + 22
    text_h = 425

    _draw_3d_glass_slab(
        draw,
        card_x,
        text_y,
        card_x + card_w,
        text_y + text_h,
        radius=28,
        fill_color=(255, 255, 255),
        border_color=GLASS_BORDER,
        extrude_color=EXTRUDE_3D,
        depth=9,
        border_width=2,
    )

    # Chap 3D neon ustun
    draw.rounded_rectangle([(card_x + 26, text_y + 24), (card_x + 34, text_y + 198)], radius=4, fill=CYAN_ACCENT)

    # Sarlavha (2 qator, qalin 3D kontrast)
    font_title = _get_font(33, bold=True)
    wrapped_title = textwrap.fill(clean_title, width=35)
    title_lines = wrapped_title.split("\n")[:2]
    for i, line in enumerate(title_lines):
        draw.text((card_x + 50, text_y + 20 + (i * 41)), line, fill=TEXT_DARK, font=font_title)

    title_end_y = text_y + 20 + (len(title_lines) * 41)

    # Qisqacha punktlar (3 qator)
    font_sum = _get_font(21, bold=False)
    if "\n" in summary:
        raw_lines = [_clean_text(ln) for ln in summary.split("\n") if _clean_text(ln)]
        sum_lines = raw_lines[:3]
    else:
        clean_sum = _clean_text(summary)
        first_sentence = clean_sum.split(".")[0].strip() + "." if "." in clean_sum else clean_sum[:120]
        wrapped_sum = textwrap.fill(first_sentence, width=48)
        sum_lines = wrapped_sum.split("\n")[:2]

    draw.multiline_text((card_x + 50, title_end_y + 8), "\n".join(sum_lines), fill=TEXT_BODY, font=font_sum, spacing=6)

    # Manba
    font_src = _get_font(20, bold=True)
    src_prefix = "ИСТОЧНИК" if lang == "ru" else ("SOURCE" if lang == "en" else "MANBA")
    draw.text((card_x + 50, text_y + text_h - 92), f"{src_prefix}: {clean_src.upper()}", fill=CYAN_ACCENT, font=font_src)

    # 3D Telegram & Follow tugmasi
    _draw_3d_glass_slab(
        draw,
        card_x + 24,
        text_y + text_h - 60,
        card_x + card_w - 24,
        text_y + text_h - 16,
        radius=14,
        fill_color=(240, 247, 255),
        border_color=CYAN_ACCENT,
        extrude_color=(160, 195, 240),
        depth=4,
        border_width=1,
    )
    font_tg = _get_font(23, bold=True)
    if lang == "ru":
        tg_label = "Все секреты и ссылки в Telegram:  t.me/ainewssuz"
    elif lang == "en":
        tg_label = "All Secret Links on Telegram:  t.me/ainewssuz"
    else:
        tg_label = "Bepul havola Telegramda:  t.me/ainewssuz"
    draw.text((card_x + 48, text_y + text_h - 51), tg_label, fill=TEXT_DARK, font=font_tg)

    return img, card_x, card_y, card_w, card_h


def create_reel_video(
    title: str,
    summary: str,
    category: str,
    source: str,
    official_image_path: str | None = None,
    reel_id: str = "reel",
    lang: str = "en",
    custom_script: str | None = None,
    benchmark_rows: list[dict] | None = None,
    voice_style: str = "Charon",
    scene_image_paths: list[str] | None = None,
    hook_banner_text: str | None = None,
    cover_image_path: str | None = None,
) -> str:
    """
    1080x1920 vertikal, HAQIQIY 3D SPATIAL LIQUID GLASS dizaynli va
    PREMIUM DIKTOR OVOZLI (EN / RU / UZ) Viral Reels video (.mp4) yaratadi.
    """
    logger.info(f"🎬 3D Spatial Viral Reels ({lang.upper()}) yaratilmoqda: {title[:50]}...")

    output_path = os.path.join(IMAGES_DIR, f"{reel_id}.mp4")

    # 1. Premium Studio Ovoz yaratish
    voice_path, spoken_script = _generate_uzbek_voiceover(
        title=title,
        summary=summary,
        reel_id=reel_id,
        lang=lang,
        custom_script=custom_script,
        voice_style=voice_style,
    )
    voice_clip = None
    duration = DEFAULT_DURATION

    if voice_path and os.path.exists(voice_path):
        try:
            voice_clip = AudioFileClip(voice_path)
            duration = max(7.0, voice_clip.duration + 1.2)
        except Exception as e:
            logger.warning(f"Voice clip o'qishda xatolik: {e}")

    mouth_envelope = extract_audio_envelope(voice_path, duration=duration, fps=FPS, start_offset=0.15)

    subtitle_chunks = _split_into_subtitle_chunks(spoken_script, words_per_chunk=5)

    # 2. Asosiy 3D interfeys
    base_img, card_x, card_y, card_w, card_h = _prepare_base_frame(
        title=title,
        summary=summary,
        category=category,
        source=source,
        lang=lang,
    )

    # 3. 3D AI Sahnalarini tayyorlash
    def _crop_to_card(img_path: str) -> Image.Image | None:
        try:
            raw_img = Image.open(img_path).convert("RGB")
            src_w, src_h = raw_img.size
            scale = max(card_w / src_w, card_h / src_h)
            new_w, new_h = int(src_w * scale), int(src_h * scale)
            resized = raw_img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            left = (new_w - card_w) // 2
            top = (new_h - card_h) // 2
            return resized.crop((left, top, left + card_w, top + card_h))
        except Exception as e:
            logger.warning(f"Reels suratida xatolik ({img_path}): {e}")
            return None

    article_img = None
    scene_imgs: list[Image.Image] = []
    broll_clip = None

    if scene_image_paths:
        for sp in scene_image_paths:
            if sp and os.path.exists(sp):
                c_im = _crop_to_card(sp)
                if c_im is not None:
                    scene_imgs.append(c_im)

    if official_image_path and os.path.exists(official_image_path):
        if official_image_path.lower().endswith(".mp4"):
            try:
                broll_clip = VideoFileClip(official_image_path)
            except Exception as e:
                logger.warning(f"B-roll video o'qishda xatolik: {e}")
        else:
            article_img = _crop_to_card(official_image_path)

    if article_img is None and scene_imgs:
        article_img = scene_imgs[0]

    if article_img is None:
        article_img = Image.new("RGB", (card_w, card_h), (235, 242, 252))
        d = ImageDraw.Draw(article_img)
        d.text((card_w // 4, card_h // 2 - 20), "3D AI STUDIO", fill=CYAN_ACCENT, font=_get_font(40, bold=True))

    font_live = _get_font(18, bold=True)
    font_hook = _get_font(20, bold=True)
    font_sub = _get_font(22, bold=True)

    unlock_ratios = [0.16, 0.36, 0.54, 0.72]
    unlock_times = [duration * r for r in unlock_ratios]

    particles = [
        {
            "x": (i * 57 + 80) % (WIDTH - 160) + 80,
            "base_y": (i * 113) % (HEIGHT - 400) + 200,
            "speed": 35 + (i * 11) % 40,
            "size": 3 + (i % 4),
            "color": (0, 175, 255) if i % 2 == 0 else (165, 85, 255),
        }
        for i in range(28)
    ]

    cover_frame_arr = None
    if cover_image_path and os.path.exists(cover_image_path):
        try:
            with Image.open(cover_image_path) as cov_im:
                cover_frame_arr = np.array(
                    cov_im.convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
                )
        except Exception as e:
            logger.warning(f"Muqova kadrini yuklashda xatolik: {e}")

    grain_layer = _make_grain_layer(seed=77, strength=4)

    def make_frame(t: float) -> np.ndarray:
        # 0-kadr (~0.16s = 4 kadr): Reels muqovasi (Instagram thumbnailOffset=0 uchun)
        if cover_frame_arr is not None and t < 0.16:
            return cover_frame_arr
        frame = base_img.copy()
        draw = ImageDraw.Draw(frame)

        # 4.1. 3D suzuvchi kristall zarrachalar
        for p in particles:
            py = int((p["base_y"] - t * p["speed"]) % (HEIGHT - 500)) + 250
            px = int(p["x"] + 18 * math.sin(t * 1.6 + p["speed"]))
            draw.ellipse([(px, py), (px + p["size"], py + p["size"])], fill=p["color"])

        progress = min(1.0, max(0.0, t / duration))

        # 4.2. Multi-Scene 3D AI Visual + Eased Camera Punch-In Zoom (hech qanday chiziqli harakatsiz!)
        active_scene_img = article_img
        if len(scene_imgs) >= 2:
            s_idx = min(len(scene_imgs) - 1, int(progress * len(scene_imgs)))
            active_scene_img = scene_imgs[s_idx]
            scene_local_t = (progress * len(scene_imgs)) - s_idx
            if scene_local_t < 0.35:
                zoom = 1.14 - 0.09 * _ease_out_cubic(scene_local_t / 0.35)
            else:
                zoom = 1.05 + 0.05 * _ease_in_out_cubic((scene_local_t - 0.35) / 0.65)
        else:
            if t < 1.2:
                zoom = 1.15 - 0.11 * _ease_out_cubic(t / 1.2)
            else:
                zoom = 1.04 + 0.06 * _ease_in_out_cubic((t - 1.2) / max(0.5, duration - 1.2))

        if broll_clip is not None and broll_clip.duration > 0:
            v_frame = broll_clip.get_frame(t % broll_clip.duration)
            v_img = Image.fromarray(v_frame).convert("RGB")
            vw, vh = v_img.size
            scale = max(card_w / vw, card_h / vh) * zoom
            nw, nh = int(vw * scale), int(vh * scale)
            resized_v = v_img.resize((nw, nh), Image.Resampling.BILINEAR)
            ox, oy = (nw - card_w) // 2, (nh - card_h) // 2
            cropped = resized_v.crop((ox, oy, ox + card_w, oy + card_h))
        else:
            zw, zh = int(card_w * zoom), int(card_h * zoom)
            zoomed = active_scene_img.resize((zw, zh), Image.Resampling.BILINEAR)
            offset_x = (zw - card_w) // 2
            offset_y = (zh - card_h) // 2
            cropped = zoomed.crop((offset_x, offset_y, offset_x + card_w, offset_y + card_h))

        frame.paste(cropped, (card_x, card_y))

        # 3D Portal ustidagi qalin spekulyar kristall ramka
        draw.rounded_rectangle(
            [(card_x - 2, card_y - 2), (card_x + card_w + 2, card_y + card_h + 2)],
            radius=26,
            outline=(255, 255, 255),
            width=3,
        )

        # 4.3. Yuqori chap burchakda 3D LIVE nishoni + O'ngda 3D VIRAL HOOK BANNERI
        live_x, live_y = card_x + 22, card_y + 18
        _draw_3d_glass_slab(
            draw,
            live_x,
            live_y,
            live_x + 215,
            live_y + 42,
            radius=12,
            fill_color=(255, 255, 255),
            border_color=GLASS_BORDER,
            extrude_color=EXTRUDE_3D,
            depth=4,
        )
        if int(t * 3.0) % 2 == 0:
            draw.ellipse([(live_x + 14, live_y + 15), (live_x + 26, live_y + 27)], fill=RED_LIVE)
        else:
            draw.ellipse([(live_x + 16, live_y + 17), (live_x + 24, live_y + 25)], fill=(255, 140, 140))

        live_label = "ПРЯМОЙ ЭФИР" if lang == "ru" else ("AI NEWS LIVE" if lang == "en" else "AI NEWS EFIR")
        draw.text((live_x + 34, live_y + 10), live_label, fill=TEXT_DARK, font=font_live)

        if lang == "ru":
            default_hook = "ВНИМАНИЕ! ДОСМОТРИТЕ ДО КОНЦА!"
        elif lang == "en":
            default_hook = "WAIT! WATCH TILL THE END!"
        else:
            default_hook = "DIQQAT! OXIRIGACHA KO'RING!"

        hook_text = _clean_text(hook_banner_text) if hook_banner_text else default_hook
        hb = draw.textbbox((0, 0), hook_text, font=font_hook)
        hw = (hb[2] - hb[0]) + 32
        hx = card_x + card_w - hw - 22
        hy = card_y + 18
        pulse_border = RED_LIVE if int(t * 4) % 2 == 0 else GOLD_ACCENT
        _draw_3d_glass_slab(
            draw,
            hx,
            hy,
            hx + hw,
            hy + 42,
            radius=12,
            fill_color=(255, 248, 238),
            border_color=pulse_border,
            extrude_color=(220, 175, 120),
            depth=4,
            border_width=2,
        )
        draw.text((hx + 16, hy + 10), hook_text, fill=RED_LIVE, font=font_hook)

        # 4.4. 3D STAGGERED UNLOCK KARTALARI (3D Hajmli Plitalar + 3D Silindr Shkalalar!)
        if benchmark_rows:
            font_b_name = _get_font(22, bold=True)
            font_b_tok = _get_font(19, bold=True)
            font_lock = _get_font(20, bold=True)

            for idx, b_row in enumerate(benchmark_rows[:4]):
                unlock_t = unlock_times[idx] if idx < len(unlock_times) else 0.0
                is_unlocked = t >= unlock_t

                rx = card_x + 24
                ry = card_y + 78 + idx * 120
                rw = card_w - 48
                rh = 100

                if not is_unlocked:
                    if idx == 3:
                        rem_sec = max(1, int(math.ceil(unlock_t - t)))
                        _draw_3d_glass_slab(
                            draw,
                            rx,
                            card_y + card_h - 80,
                            rx + rw,
                            card_y + card_h - 18,
                            radius=16,
                            fill_color=(255, 249, 232),
                            border_color=GOLD_ACCENT,
                            extrude_color=(215, 165, 80),
                            depth=5,
                            border_width=2,
                        )
                        if lang == "ru":
                            mystery_txt = f"[СЕКРЕТ #4] Откроется через {rem_sec} сек — Досмотрите!"
                        elif lang == "en":
                            mystery_txt = f"[SECRET #4] Unlocks in {rem_sec}s — Watch till the end!"
                        else:
                            mystery_txt = f"[SIRLI 4-FAKT] {rem_sec} soniyada ochiladi — Oxirigacha ko'ring!"
                        draw.text((rx + 22, card_y + card_h - 61), mystery_txt, fill=GOLD_ACCENT, font=font_lock)
                else:
                    time_since = t - unlock_t
                    ent_card = _ease_out_cubic(min(1.0, time_since / 0.35))
                    ry = ry + int((1.0 - ent_card) * 26)
                    m_color = b_row.get("color", CYAN_ACCENT)
                    card_bg = (255, 252, 240) if idx == 3 else (252, 254, 255)
                    border_col = m_color if time_since < 0.9 or idx == 3 else GLASS_BORDER
                    border_w = 3 if time_since < 0.9 or idx == 3 else 2

                    # Haqiqiy 3D qalinlikka ega shisha karta
                    _draw_3d_glass_slab(
                        draw,
                        rx,
                        ry,
                        rx + rw,
                        ry + rh,
                        radius=18,
                        fill_color=card_bg,
                        border_color=border_col,
                        extrude_color=EXTRUDE_3D,
                        depth=6,
                        border_width=border_w,
                    )

                    # Chap tarafda 3D Glossy Rank Orb (#1..#4)
                    orb_x1, orb_y1 = rx + 16, ry + 12
                    draw.ellipse([(orb_x1 + 2, orb_y1 + 3), (orb_x1 + 38, orb_y1 + 39)], fill=(195, 208, 228))
                    draw.ellipse([(orb_x1, orb_y1), (orb_x1 + 36, orb_y1 + 36)], fill=m_color, outline=(255, 255, 255), width=2)
                    draw.ellipse([(orb_x1 + 5, orb_y1 + 4), (orb_x1 + 14, orb_y1 + 10)], fill=(255, 255, 255))
                    num_str = str(idx + 1)
                    nb = draw.textbbox((0, 0), num_str, font=_get_font(20, bold=True))
                    nw = nb[2] - nb[0]
                    draw.text((orb_x1 + (36 - nw) // 2, orb_y1 + 7), num_str, fill=(255, 255, 255), font=_get_font(20, bold=True))

                    m_name = _clean_text(str(b_row.get("name", "")))
                    m_tokens = _clean_text(str(b_row.get("tokens", "")))
                    m_score = float(b_row.get("score", 90)) / 100.0

                    draw.text((rx + 62, ry + 16), m_name, fill=TEXT_DARK, font=font_b_name)

                    tb = draw.textbbox((0, 0), m_tokens, font=font_b_tok)
                    tw = (tb[2] - tb[0]) + 28
                    tx = rx + rw - tw - 16
                    draw.rounded_rectangle([(tx, ry + 12), (tx + tw, ry + 46)], radius=10, fill=(236, 244, 255), outline=m_color, width=2)
                    draw.text((tx + 14, ry + 17), m_tokens, fill=m_color, font=font_b_tok)

                    # 3D Cylindrical Progress Tube (Ichki soyali va ustki spekulyar blikli 3D trubka!)
                    bar_bg_x1, bar_bg_y1 = rx + 20, ry + 62
                    bar_bg_w = rw - 40
                    draw.rounded_rectangle(
                        [(bar_bg_x1, bar_bg_y1), (bar_bg_x1 + bar_bg_w, bar_bg_y1 + 20)],
                        radius=10,
                        fill=(218, 228, 242),
                        outline=(195, 208, 228),
                        width=1,
                    )

                    anim_factor = max(0.14, _ease_out_cubic(min(1.0, time_since / 1.15)))
                    fill_w = int(bar_bg_w * m_score * anim_factor)
                    if fill_w > 16:
                        draw.rounded_rectangle(
                            [(bar_bg_x1, bar_bg_y1), (bar_bg_x1 + fill_w, bar_bg_y1 + 20)],
                            radius=10,
                            fill=m_color,
                        )
                        # Ustki 3D spekulyar yaltiroq chiziq (3D silindr effekti!)
                        draw.rounded_rectangle(
                            [(bar_bg_x1 + 6, bar_bg_y1 + 3), (bar_bg_x1 + fill_w - 6, bar_bg_y1 + 8)],
                            radius=3,
                            fill=(255, 255, 255),
                        )

        # 4.5. 3D DINAMIK SUBTITR KAPSULASI
        if subtitle_chunks:
            chunk_idx = min(len(subtitle_chunks) - 1, int(progress * len(subtitle_chunks)))
            active_sub = subtitle_chunks[chunk_idx]
            sub_box_y1 = card_y + card_h + 22 + 206
            sub_box_y2 = sub_box_y1 + 64
            _draw_3d_glass_slab(
                draw,
                card_x + 24,
                sub_box_y1,
                card_x + card_w - 24,
                sub_box_y2,
                radius=16,
                fill_color=(236, 245, 255),
                border_color=CYAN_ACCENT,
                extrude_color=(165, 198, 240),
                depth=5,
                border_width=2,
            )
            sb = draw.textbbox((0, 0), active_sub, font=font_sub)
            sw = sb[2] - sb[0]
            sx = card_x + max(36, (card_w - sw) // 2)
            draw.text((sx, sub_box_y1 + 18), active_sub, fill=TEXT_DARK, font=font_sub)

        # 4.5b. Videoning oxirgi 22% qismida: 3D OBUNAGA CHAQIRUV (Follow Conversion Trigger!)
        if progress >= 0.78:
            cta_y1 = card_y + card_h + 22 + 425 - 60
            cta_y2 = card_y + card_h + 22 + 425 - 16
            cta_col = RED_LIVE if int(t * 4) % 2 == 0 else GREEN_ACCENT
            _draw_3d_glass_slab(
                draw,
                card_x + 24,
                cta_y1,
                card_x + card_w - 24,
                cta_y2,
                radius=14,
                fill_color=(255, 244, 246),
                border_color=cta_col,
                extrude_color=(225, 150, 160),
                depth=4,
                border_width=2,
            )
            if lang == "ru":
                cta_txt = "ПОДПИШИСЬ НА @aihabaruz  •  Сохрани видео!"
            elif lang == "en":
                cta_txt = "FOLLOW @aihabaruz  •  Save this video for later!"
            else:
                cta_txt = "OBUNA BO'LING: @aihabaruz  •  Videoni saqlab qo'ying!"
            draw.text((card_x + 48, cta_y1 + 9), cta_txt, fill=RED_LIVE, font=_get_font(23, bold=True))

        # 4.6. 3D Ovoz ekvalayzeri
        eq_base_x = card_x + card_w - 175
        eq_center_y = card_y + card_h + 22 + 425 - 82
        for b_idx in range(12):
            wave_val = abs(math.sin(t * 9.5 + b_idx * 0.7)) * abs(math.cos(t * 5.8 - b_idx * 0.4))
            bar_h = int(6 + 22 * wave_val)
            bx = eq_base_x + b_idx * 11
            draw.rounded_rectangle(
                [(bx, eq_center_y - bar_h // 2), (bx + 6, eq_center_y + bar_h // 2)],
                radius=2,
                fill=CYAN_ACCENT if b_idx % 2 == 0 else PURPLE_ACCENT,
            )

        # 4.7. Pastki 3D progress chizig'i
        p_bar_w = int(progress * card_w)
        draw.rounded_rectangle(
            [(card_x, card_y + card_h + 455), (card_x + p_bar_w, card_y + card_h + 463)],
            radius=4,
            fill=CYAN_ACCENT,
        )

        # 4.8. 3D Boshlovchi Do'ppi-Bot o'z burchagida turib, qo'llarini qimirlatib jonli gapiradi!
        f_idx = min(len(mouth_envelope) - 1, max(0, int(t * FPS)))
        cur_mouth = float(mouth_envelope[f_idx])
        render_talking_3d_doppi_bot(
            frame,
            cx=card_x + card_w - 115,
            cy=card_y + card_h - 68,
            t=t,
            scale=0.82,
            mouth_open=cur_mouth,
            gesture_mode="greet_explain" if t < 2.2 else "present_active",
            point_dir="left",
            show_badge=True,
            badge_label="DO'PPI-BOT",
        )

        return np.clip(np.array(frame, dtype=np.int16) + grain_layer, 0, 255).astype(np.uint8)

    # 5. Video yaratish va Studio Ovoz + SFX + Fon musiqasini ulash
    from hf_ai_engine import normalize_video_audio_loudness

    clip = VideoClip(make_frame, duration=duration)
    bg_music = None
    sfx_clip = None

    audio_tracks = []
    if os.path.exists(AUDIO_PATH):
        try:
            bg_music = AudioFileClip(AUDIO_PATH)
            bg_looped = audio_loop(bg_music, duration=duration).fx(volumex, 0.11 if voice_clip else 0.80)
            bg_looped = bg_looped.fx(audio_fadeout, min(0.8, duration * 0.15))
            audio_tracks.append(bg_looped)
        except Exception as e:
            logger.warning(f"Fon musiqasida xatolik: {e}")

    sfx_clip = _build_sfx_clip(duration, unlock_times if benchmark_rows else [0.2])
    if sfx_clip is not None:
        audio_tracks.append(sfx_clip)

    if voice_clip is not None:
        audio_tracks.append(voice_clip.set_start(0.15))

    if audio_tracks:
        try:
            final_audio = CompositeAudioClip(audio_tracks).set_duration(duration)
            clip = clip.set_audio(final_audio)
        except Exception as e:
            logger.warning(f"Audio mikslashda xatolik: {e}")

    try:
        clip.write_videofile(
            output_path,
            fps=FPS,
            codec="libx264",
            audio_codec="aac" if clip.audio else None,
            preset="veryfast",
            logger=None,
        )
        if clip.audio is not None:
            normalize_video_audio_loudness(output_path)
    finally:
        for res_c in (clip, voice_clip, bg_music, broll_clip, sfx_clip):
            if res_c is not None:
                try:
                    res_c.close()
                except Exception:
                    pass
        if voice_path and os.path.exists(voice_path):
            try:
                os.remove(voice_path)
            except OSError:
                pass

    logger.info(f"✅ 3D Spatial Liquid Glass Reels ({lang.upper()}) tayyor: {output_path}")
    return output_path
