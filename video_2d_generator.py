"""
Kino-Darajadagi "Ko'z Oldiga Keltiruvchi" (Show-Don't-Tell) 6-Kadrli Viral Reels Montaj Dvigateli.

Nega odam videoni oxirigacha uzilmasdan ko'radi:
1. 0.0s – 2.5s (KADR 1 — PORTLOVCHI SPLIT-HOOK): Ekran ikkiga bo'linib 'OLDIN ❌' va 'YANGI AI ⚡️'
   kontrastini darhol ko'rsatadi + kamera Punch-In Zoom + Flash chaqnashi + Sub-Bass zarbasi!
2. 2.5s – 5.4s (KADR 2 — 1-QADAM: NIMANI KIRITASIZ?): FLUX.1 9:16 'BEFORE' sahnasi ustida jonli
   harfma-harf yozilayotgan AI Buyruq (Prompt) oynasi + klaviatura tovushi!
3. 5.4s – 8.4s (KADR 3 — 2-QADAM: AI ISHLAMOQDA!): FLUX.1 9:16 'ACTION' sahnasi ustida moviy
   gologramma lazer skaneri (0% -> 100%)!
4. 8.4s – 11.8s (KADR 4 — KO'Z OLDINGIZDA NATIJA! BEFORE -> AFTER SLAYDER PARDASI): Oq-moviy
   taqqoslash chizig'i ekranni chapdan o'ngga supurib o'tib, xom holatni haqiqiy 'AFTER' AI natijasiga aylantiradi!
5. 11.8s – 14.2s (KADR 5 — ASOSIY FOYDA + SAQLAB QO'YISH TRIGERI): Shaffof qora shisha (Dark Frosted Glass)
   kartalar + sariq 'VIDEONI SAQLAB QO'YING!' algoritm signali!
6. 14.2s – Oxiri (KADR 6 — MARKAZDA 3D DO'PPI-BOT + OBUNA KONFETTI): Bepul havola Telegramda + Follow klik!
- Barcha kadrlar davomida chap-pastki xavfsiz zonada (Instagram tugmalari yopmaydigan joyda!)
  3D Do'ppi-Bot jonli og'zini va ikkala 3D qo'lini qimirlatib boshlovchilik qiladi!
"""
from __future__ import annotations

import os
import re
import math
import logging
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from moviepy.editor import VideoClip, AudioFileClip, CompositeAudioClip
from moviepy.audio.AudioClip import AudioArrayClip
from moviepy.audio.fx.all import volumex, audio_loop, audio_fadeout

from config import IMAGES_DIR, DATA_DIR
from mascot_doppi_bot import (
    render_talking_3d_doppi_bot,
    extract_audio_envelope,
)
from visual_storyboard_engine import generate_storyboard_frames, generate_flux_vertical_image

logger = logging.getLogger(__name__)

W, H = 1080, 1920
FPS = 30
AUDIO_BG_PATH = os.path.join(DATA_DIR, "tech_beat.mp3")


def _get_font(size: int, heavy: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/System/Library/Fonts/Supplemental/Arial Black.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ]
        if heavy
        else [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
    )
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _clean(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"[\U00010000-\U0010ffff]|[\u2600-\u27bf]|[\u2300-\u23ff]|[\ufe00-\ufe0f]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if draw.textlength(cand, font=font) <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - ((1.0 - x) ** 3)


def _ease_in_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 4.0 * x * x * x if x < 0.5 else 1.0 - ((-2.0 * x + 2.0) ** 3) / 2.0


def _ease_out_back(x: float) -> float:
    x = max(0.0, min(1.0, x))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((x - 1.0) ** 3) + c1 * ((x - 1.0) ** 2)


def _fit_9_16(img_path: str, scale_extra: float = 1.18) -> Image.Image:
    """Tasvirni 1080x1920 dan biroz kattaroq qilib tayyorlaydi (Ken Burns zoom/pan tez ishlashi uchun)."""
    tw, th = int(W * scale_extra), int(H * scale_extra)
    try:
        im = Image.open(img_path).convert("RGB")
        r = max(tw / float(im.width), th / float(im.height))
        nw, nh = int(im.width * r) + 2, int(im.height * r) + 2
        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
        lx, ty = (nw - tw) // 2, (nh - th) // 2
        return im.crop((lx, ty, lx + tw, ty + th))
    except Exception:
        fallback = Image.new("RGB", (tw, th), (14, 22, 46))
        return fallback


def _crop_camera_motion(big_img: Image.Image, zoom_0_1: float, pan_x: float = 0.0, pan_y: float = 0.0) -> Image.Image:
    """Oldindan kattalashtirilgan tasvirdan silliq kamera yaqinlashuvi (Ken Burns / Punch-In) oladi."""
    bw, bh = big_img.size
    # zoom_0_1=0 -> kengroq ko'rinish (W, H), zoom_0_1=1 -> eng yaqin markaziy plan
    max_crop_w = min(bw, int(W * 1.16))
    max_crop_h = min(bh, int(H * 1.16))
    cw = int(max_crop_w - (max_crop_w - W) * max(0.0, min(1.0, zoom_0_1)))
    ch = int(max_crop_h - (max_crop_h - H) * max(0.0, min(1.0, zoom_0_1)))
    slack_x = max(0, bw - cw)
    slack_y = max(0, bh - ch)
    x0 = int(slack_x * (0.5 + 0.45 * max(-1.0, min(1.0, pan_x))))
    y0 = int(slack_y * (0.5 + 0.45 * max(-1.0, min(1.0, pan_y))))
    cropped = big_img.crop((x0, y0, x0 + cw, y0 + ch))
    if cw != W or ch != H:
        return cropped.resize((W, H), Image.Resampling.BILINEAR)
    return cropped


def _make_vignette_mask() -> Image.Image:
    """Yuqori, pastki va yon chetlarda yozuvlar hamda markaziy obyekt ajralib turishi uchun kino-vinyetka."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = (xx - W * 0.5) / (W * 0.5)
    dy = (yy - H * 0.5) / (H * 0.5)
    radial = np.clip((np.sqrt(dx * dx + dy * dy) - 0.52) / 0.88, 0.0, 1.0) ** 1.5
    top_band = np.clip((360.0 - yy) / 360.0, 0.0, 1.0) ** 1.35 * 165.0
    bot_band = np.clip((yy - 1180.0) / 560.0, 0.0, 1.0) ** 1.15 * 215.0
    alpha = np.clip(22.0 + radial * 125.0 + top_band + bot_band, 0, 235).astype(np.uint8)
    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    rgba[..., 0] = 6
    rgba[..., 1] = 10
    rgba[..., 2] = 22
    rgba[..., 3] = alpha
    return Image.fromarray(rgba, mode="RGBA")


def _make_grain_layer(seed: int = 42, strength: int = 6) -> np.ndarray:
    """Deterministik nozik kino donadorligi (film grain) qatlamini bir marta yaratadi."""
    rng = np.random.default_rng(seed)
    tile = rng.integers(-strength, strength + 1, size=(240, 240, 1), dtype=np.int16)
    reps_y = (H // 240) + 1
    reps_x = (W // 240) + 1
    return np.tile(tile, (reps_y, reps_x, 1))[:H, :W, :]


def _draw_frosted_box(
    canvas_rgba: Image.Image,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    radius: int = 28,
    fill: tuple = (10, 16, 32, 218),
    border: tuple = (0, 229, 255, 230),
    border_w: int = 3,
):
    overlay = Image.new("RGBA", canvas_rgba.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rounded_rectangle([(x1 + 6, y1 + 8), (x2 + 6, y2 + 8)], radius=radius, fill=(0, 0, 0, 125))
    od.rounded_rectangle([(x1, y1), (x2, y2)], radius=radius, fill=fill, outline=border, width=border_w)
    canvas_rgba.alpha_composite(overlay)


def _draw_2d_cursor(draw: ImageDraw.ImageDraw, x: int, y: int, scale: float = 1.0):
    pts = [
        (x, y),
        (x, y + int(56 * scale)),
        (x + int(16 * scale), y + int(42 * scale)),
        (x + int(28 * scale), y + int(66 * scale)),
        (x + int(38 * scale), y + int(60 * scale)),
        (x + int(26 * scale), y + int(36 * scale)),
        (x + int(44 * scale), y + int(36 * scale)),
    ]
    pts_sh = [(px + 4, py + 5) for px, py in pts]
    draw.polygon(pts_sh, fill=(0, 0, 0, 220))
    draw.polygon(pts, fill=(255, 255, 255, 255), outline=(10, 14, 24, 255))
    for i in range(len(pts)):
        draw.line([pts[i], pts[(i + 1) % len(pts)]], fill=(10, 14, 24, 255), width=3)


def _build_cinematic_sfx(
    duration: float,
    cut_times: list[float],
    type_start: float,
    type_end: float,
    reveal_t: float,
    click_t: float,
) -> AudioArrayClip | None:
    """
    Hollywood Reels Sound Design:
    - t=0.04s: Chuqur Sub-Bass Hook Impact (tomoshabinni ilk soniyada uyg'otadi!)
    - Kadr almashuvlarida: Tezkor Whoosh
    - Kadr 2 da: Jonli klaviatura yozish tiqillashlari (UI typing ticks)
    - Kadr 4 da: Before -> After ochilganda Yorqin Kristall Chime akkordi!
    - Kadr 6 da: Obuna tugmasi bosilishi klik + ding!
    """
    try:
        sr = 44100
        total = int(duration * sr)
        audio = np.zeros((total, 2), dtype=np.float32)

        # 1. Opening Hook Sub-Bass Drop (0.04s)
        hlen = int(0.48 * sr)
        s0 = int(0.04 * sr)
        if s0 + hlen < total:
            ta = np.linspace(0, 0.48, hlen, endpoint=False)
            f_sw = np.linspace(210, 52, hlen)
            sig = 0.24 * np.sin(2 * np.pi * f_sw * ta) * np.exp(-5.8 * ta)
            audio[s0 : s0 + hlen, 0] += sig
            audio[s0 : s0 + hlen, 1] += sig

        # 2. Cut Whooshes
        for ct in cut_times:
            idx = int(ct * sr)
            plen = int(0.15 * sr)
            if 0 <= idx < total - plen:
                ta = np.linspace(0, 0.15, plen, endpoint=False)
                f_w = np.linspace(280, 760, plen)
                sig = 0.11 * np.sin(2 * np.pi * f_w * ta) * np.exp(-15 * ta)
                audio[idx : idx + plen, 0] += sig
                audio[idx : idx + plen, 1] += sig

        # 3. Subtle UI Typing Ticks in Cut 2
        t_cur = type_start + 0.12
        while t_cur < min(type_end - 0.2, type_start + 1.8):
            idx = int(t_cur * sr)
            klen = int(0.018 * sr)
            if 0 <= idx < total - klen:
                ta = np.linspace(0, 0.018, klen, endpoint=False)
                sig = 0.065 * np.sin(2 * np.pi * 1650 * ta) * np.exp(-140 * ta)
                audio[idx : idx + klen, 0] += sig
                audio[idx : idx + klen, 1] += sig
            t_cur += 0.095

        # 4. Before -> After Reveal Shimmer Chord
        r_idx = int((reveal_t + 0.35) * sr)
        rlen = int(0.42 * sr)
        if 0 <= r_idx < total - rlen:
            ta = np.linspace(0, 0.42, rlen, endpoint=False)
            chord = (
                0.11 * np.sin(2 * np.pi * 659.25 * ta)
                + 0.10 * np.sin(2 * np.pi * 880.0 * ta)
                + 0.09 * np.sin(2 * np.pi * 1318.5 * ta)
            ) * np.exp(-6.5 * ta)
            audio[r_idx : r_idx + rlen, 0] += chord
            audio[r_idx : r_idx + rlen, 1] += chord

        # 5. Follow Click + Chime
        c_idx = int(click_t * sr)
        clen = int(0.32 * sr)
        if 0 <= c_idx < total - clen:
            ta = np.linspace(0, 0.32, clen, endpoint=False)
            sig = (0.16 * np.sin(2 * np.pi * 880 * ta) + 0.12 * np.sin(2 * np.pi * 1320 * ta)) * np.exp(-9 * ta)
            audio[c_idx : c_idx + clen, 0] += sig
            audio[c_idx : c_idx + clen, 1] += sig

        return AudioArrayClip(np.clip(audio, -0.95, 0.95), fps=sr)
    except Exception as e:
        logger.warning(f"Cinematic SFX xatolik: {e}")
        return None


_DANGLING_COVER_WORDS = {
    "QAYSI", "UCHUN", "BILAN", "VA", "YOKI", "HAM", "BU", "SHU",
    "HAQIDA", "ORQALI", "BO'LGAN", "BOʻLGAN", "ENG", "YANA", "LEKIN",
}


def _clean_cover_headline(text: str) -> str:
    """Muqova sarlavhasini 100% katta harfga keltiradi va uzilib qolgan oxirgi so'zlarni tozalaydi."""
    t = _clean(text).upper()
    words = t.split()
    while len(words) > 2 and words[-1].rstrip(":;,-—") in _DANGLING_COVER_WORDS:
        words.pop()
    return " ".join(words).strip(":;,-— ")


def _build_clean_cover_photo_prompt(topic_text: str) -> str:
    """Mavzuni 1 soniyada ko'rsatib beruvchi yorqin, takrorlanmas editorial 3D/studiya surat promptini tuzadi."""
    low = (topic_text or "").lower()
    if any(k in low for k in ("chegirma", "arzon", "obuna", "bepul", "promo", "narx", "pullik")):
        base_fallback = (
            "Vibrant sleek 3D glossy red and gold percentage discount tag floating beside a glowing sapphire AI diamond chip "
            "on a clean bright light studio surface, crisp Apple commercial lighting"
        )
    elif any(k in low for k in ("dollar", "pul", "daromad", "biznes", "do'kon", "lokatsiya", "profil")):
        base_fallback = (
            "Sleek 3D miniature modern business storefront with glowing gold coins, location map pin and floating sapphire AI spark icon "
            "on a crisp bright studio pedestal, rich commercial lighting"
        )
    elif any(k in low for k in ("xavf", "xaker", "parol", "ovoz", "telefon", "sir")):
        base_fallback = (
            "Sleek 3D smartphone protected by a glowing emerald crystal security shield with subtle cyan AI light waves "
            "on a clean bright studio background, sharp commercial product photography"
        )
    else:
        base_fallback = (
            f"Vibrant high-contrast 3D editorial commercial visual clearly illustrating {topic_text}, "
            f"distinctive glossy tech sculpture and glowing sapphire AI emblem on a clean bright studio backdrop"
        )
    try:
        from config import GEMINI_API_KEY
        from translator import MODELS
        from google import genai
        from google.genai import types

        if not GEMINI_API_KEY:
            return base_fallback
        client = genai.Client(api_key=GEMINI_API_KEY)
        ask = (
            f"Write ONE vivid, concrete English visual prompt (max 28 words) for an eye-catching 3D editorial commercial render "
            f"on a clean bright studio background that instantly shows this AI topic at a glance: '{topic_text}'. "
            f"STRICTLY FORBIDDEN: plain empty laptop on a white desk! Instead use expressive iconic props matching the exact topic "
            f"(e.g. glowing gold coins + shop map pin for business income, bold 3D price-tag + AI crystal for discounts, "
            f"holographic ID badge for usernames, sleek AI robot hand + rocket/trophy for new model modules, crystal shield for cyber). "
            f"Rich vibrant sapphire/emerald/gold accents, sharp depth, strictly NO text, NO letters, NO numbers, NO watermarks. Output ONLY the prompt."
        )
        for m in MODELS[:2]:
            try:
                resp = client.models.generate_content(
                    model=m,
                    contents=ask,
                    config=types.GenerateContentConfig(temperature=0.55),
                )
                txt = (resp.text or "").strip().strip('"').strip("'")
                if len(txt) > 18 and "laptop on" not in txt.lower():
                    return txt[:260]
            except Exception:
                continue
    except Exception:
        pass
    return base_fallback


def create_2d_explainer_cover(
    cover_text: str,
    cover_sub: str,
    lang: str,
    episode_no: int,
    out_path: str,
    badge_text: str | None = None,
    title_for_mascot: str = "",
    official_image_path: str | None = None,
) -> str | None:
    """
    Instagram Reels panjarasi (9:16 va 3:4) uchun YIRIK, ko'zga darhol tashlanadigan
    va oson o'qiladigan oq fonli editorial muqova kartasi (1024x1420, y=250..1670).
    - Karta hajmi: ekranning ~74% balandligi va 95% kengligi (chetlarida toza nafis hoshiya qoladi).
    - Yirik 72px sarlavha + 36px izoh + 952x660 yorqin mavzuga mos surat.
    """
    try:
        # 1. Sof yorug' oq-inju gradient fon
        yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
        bg_arr = np.zeros((H, W, 3), dtype=np.uint8)
        bg_arr[..., 0] = np.clip(242 + 8 * np.sin(yy * math.pi), 0, 255).astype(np.uint8)
        bg_arr[..., 1] = np.clip(245 + 6 * np.sin(yy * math.pi), 0, 255).astype(np.uint8)
        bg_arr[..., 2] = np.clip(250 + 5 * np.sin(yy * math.pi), 0, 255).astype(np.uint8)
        base = Image.fromarray(bg_arr, mode="RGB").convert("RGBA")

        # ── YIRIK EDITORIAL KARTA (x=28..1052 [1024px], y=250..1670 [1420px]) ──
        # Reels 9:16 va profil 3:4 (y=240..1680) panjarasida maksimal ko'zga tashlanadi va kesilmaydi!
        sq_x1, sq_y1, sq_x2, sq_y2 = 28, 250, 1052, 1670

        sh_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh_layer)
        sd.rounded_rectangle([(sq_x1 + 4, sq_y1 + 16), (sq_x2 + 4, sq_y2 + 22)], radius=44, fill=(15, 23, 42, 32))
        sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(24))
        base.alpha_composite(sh_layer)

        d = ImageDraw.Draw(base)
        d.rounded_rectangle(
            [(sq_x1, sq_y1), (sq_x2, sq_y2)],
            radius=40,
            fill=(255, 255, 255, 255),
            outline=(214, 224, 238, 255),
            width=3,
        )

        pad_x = sq_x1 + 36   # 64
        inner_w = (sq_x2 - sq_x1) - 72  # 952

        # 2. Yuqori brend va nishon qatori (y = 286..344)
        logo_p = os.path.join(IMAGES_DIR, "brand_logo.jpg")
        brand_tx = pad_x
        if os.path.exists(logo_p):
            try:
                lg = Image.open(logo_p).convert("RGBA").resize((46, 46), Image.Resampling.LANCZOS)
                lg_m = Image.new("L", (46, 46), 0)
                ImageDraw.Draw(lg_m).rounded_rectangle([(0, 0), (46, 46)], radius=12, fill=255)
                base.paste(lg, (pad_x, 290), lg_m)
                brand_tx = pad_x + 60
            except Exception:
                pass
        d = ImageDraw.Draw(base)
        f_brand = _get_font(31, heavy=False)
        d.text((brand_tx, 295), "@aihabaruz", font=f_brand, fill=(15, 23, 42, 255))

        badge = _clean(badge_text or (f"EPISODE #{episode_no}" if lang == "en" else f"{episode_no}-SON")).upper()
        f_badge = _get_font(26)
        bb = d.textbbox((0, 0), badge, font=f_badge)
        bw = (bb[2] - bb[0]) + 42
        bh_t = bb[3] - bb[1]
        bx2 = sq_x2 - 36
        bx1 = bx2 - bw
        by1, by2 = 288, 340
        d.rounded_rectangle(
            [(bx1, by1), (bx2, by2)],
            radius=16,
            fill=(232, 244, 255, 255),
            outline=(147, 197, 253, 255),
            width=2,
        )
        d.text((bx1 + 21 - bb[0], by1 + (by2 - by1 - bh_t) // 2 - bb[1]), badge, font=f_badge, fill=(2, 118, 194, 255))

        # 3. YIRIK ASOSIY SURAT RAMKASI (x=64..1016 [952px], y=372..1112 [740px])
        img_x1, img_y1 = pad_x, 372
        img_w, img_h = inner_w, 740
        img_x2, img_y2 = img_x1 + img_w, img_y1 + img_h

        photo_path = official_image_path if (official_image_path and os.path.exists(official_image_path)) else None
        if not photo_path:
            topic_str = _clean(f"{title_for_mascot or cover_text}. {cover_sub or ''}")
            cov_prompt = _build_clean_cover_photo_prompt(topic_str)
            tmp_cov = os.path.join(IMAGES_DIR, f"cov_white_{episode_no}_{lang}.jpg")
            vivid_suffix = (
                "vibrant high-craft 3D commercial product photography on clean light studio backdrop, "
                "rich sapphire emerald and gold accents, crisp dramatic key light, instantly recognizable subject, "
                "strictly NO text, NO letters, NO numbers, NO watermarks"
            )
            photo_path = generate_flux_vertical_image(
                cov_prompt,
                tmp_cov,
                width=960,
                height=736,
                seed=episode_no * 37 + 13,
                style_suffix=vivid_suffix,
            )

        d.rounded_rectangle(
            [(img_x1, img_y1), (img_x2, img_y2)],
            radius=28,
            fill=(244, 247, 252, 255),
            outline=(214, 224, 238, 255),
            width=2,
        )

        if photo_path and os.path.exists(photo_path):
            try:
                art = Image.open(photo_path).convert("RGB")
                sw, sh = art.size
                is_official = bool(official_image_path and os.path.exists(official_image_path))
                if is_official and abs((sw / max(1, sh)) - (img_w / img_h)) > 0.25:
                    bg_sc = max(img_w / sw, img_h / sh)
                    bg_im = art.resize((int(sw * bg_sc) + 2, int(sh * bg_sc) + 2), Image.Resampling.LANCZOS)
                    bl = (bg_im.width - img_w) // 2
                    bt = (bg_im.height - img_h) // 2
                    framed = bg_im.crop((bl, bt, bl + img_w, bt + img_h)).filter(ImageFilter.GaussianBlur(16)).convert("RGBA")
                    light_veil = Image.new("RGBA", (img_w, img_h), (255, 255, 255, 55))
                    framed.alpha_composite(light_veil)

                    fit_sc = min((img_w - 20) / sw, (img_h - 20) / sh)
                    fw, fh = max(1, int(sw * fit_sc)), max(1, int(sh * fit_sc))
                    fitted = art.resize((fw, fh), Image.Resampling.LANCZOS)
                    f_mask = Image.new("L", (fw, fh), 0)
                    ImageDraw.Draw(f_mask).rounded_rectangle([(0, 0), (fw, fh)], radius=18, fill=255)
                    framed.paste(fitted, ((img_w - fw) // 2, (img_h - fh) // 2), f_mask)
                else:
                    sc = max(img_w / sw, img_h / sh)
                    rs = art.resize((int(sw * sc) + 2, int(sh * sc) + 2), Image.Resampling.LANCZOS)
                    cl = (rs.width - img_w) // 2
                    ct = (rs.height - img_h) // 2
                    framed = rs.crop((cl, ct, cl + img_w, ct + img_h)).convert("RGBA")

                mask = Image.new("L", (img_w, img_h), 0)
                ImageDraw.Draw(mask).rounded_rectangle([(0, 0), (img_w, img_h)], radius=26, fill=255)
                base.paste(framed, (img_x1, img_y1), mask)
                d = ImageDraw.Draw(base)
                d.rounded_rectangle([(img_x1, img_y1), (img_x2, img_y2)], radius=28, outline=(214, 224, 238, 255), width=2)
            except Exception as e:
                logger.warning(f"Cover surat joylash xatosi: {e}")
        else:
            render_talking_3d_doppi_bot(
                base,
                cx=W // 2,
                cy=img_y1 + img_h // 2 + 12,
                t=0.25,
                scale=0.92,
                mouth_open=0.3,
                gesture_mode="static_card",
                point_dir="right",
                draw_shadow=True,
            )

        # 4. YIRIK, OSON O'QILADIGAN SARLAVHA + IZOH (suratlardan pastda vertikal muvozanatda!)
        d = ImageDraw.Draw(base)
        clean_head = _clean_cover_headline(cover_text)
        text_x = pad_x + 30
        max_tw = inner_w - 34  # 918px
        size = 78
        lines = [clean_head]
        while size >= 52:
            f_h = _get_font(size)
            lines = _wrap(d, clean_head, f_h, max_tw)
            has_orphan = len(lines) >= 2 and len(lines[-1].strip()) <= 4
            if len(lines) <= 3 and all(d.textlength(l, font=f_h) <= max_tw for l in lines) and not (has_orphan and size >= 60):
                break
            size -= 4
        lines = lines[:3]

        f_s = _get_font(37, heavy=False)
        sub_lines = _wrap(d, _clean(cover_sub), f_s, max_tw)[:2] if cover_sub else []

        line_step = int(size * 1.22)
        total_th = len(lines) * line_step
        sub_block_h = (22 + len(sub_lines) * 48) if sub_lines else 0
        total_block_h = total_th + sub_block_h

        zone_top = img_y2 + 24
        zone_bot = 1554
        avail_h = max(0, zone_bot - zone_top)
        title_y0 = zone_top + max(10, (avail_h - total_block_h) // 2)

        bar_h = max(96, min(285, total_th - 8))
        d.rounded_rectangle([(pad_x, title_y0 + 6), (pad_x + 10, title_y0 + 6 + bar_h)], radius=5, fill=(2, 132, 199, 255))

        ty = title_y0
        for line in lines:
            d.text((text_x, ty), line, font=f_h, fill=(15, 23, 42, 255))
            ty += line_step

        # 5. Yirik o'qiladigan izoh (1-2 qator)
        if sub_lines:
            sy = ty + 20
            for sl in sub_lines:
                if sy + 44 <= zone_bot:
                    d.text((text_x, sy), sl, font=f_s, fill=(71, 85, 105, 255))
                    sy += 48

        # 6. Pastki toza chiziq va havola (y = 1568..1636)
        d.line([(pad_x, 1568), (sq_x2 - 36, 1568)], fill=(214, 224, 238, 255), width=2)
        f_ft = _get_font(28, heavy=False)
        cta_l = "WATCH REEL" if lang == "en" else "VIDEONI KO'RING"
        d.polygon([(pad_x, 1599), (pad_x, 1619), (pad_x + 17, 1609)], fill=(2, 132, 199, 255))
        d.text((pad_x + 30, 1593), cta_l, font=f_ft, fill=(2, 132, 199, 255))

        tg_txt = "t.me/ainewssuz"
        tg_w = int(d.textlength(tg_txt, font=f_ft))
        d.text((sq_x2 - 36 - tg_w, 1593), tg_txt, font=f_ft, fill=(100, 116, 139, 255))

        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        base.convert("RGB").save(out_path, quality=94)
        return out_path
    except Exception as e:
        logger.error(f"Muqova xatoligi: {e}")
        return None


def create_2d_explainer_video(
    title: str,
    summary: str,
    category: str,
    source: str,
    reel_id: str = "reel2d",
    lang: str = "uz",
    custom_script: str | None = None,
    pregenerated_script: str | None = None,
    cards: list[dict] | None = None,
    voice_style: str = "Charon",
    episode_no: int = 1,
    cover_image_path: str | None = None,
    official_image_path: str | None = None,
    metric_title: str | None = None,
    metric_value: str | None = None,
    metric_sub: str | None = None,
) -> str | None:
    """
    6-Kadrli Tezkor 'Ko'z Oldiga Keltiruvchi' (Before -> Live Prompt -> AI Scan -> Slider Wipe After)
    30fps HD Viral Reels video (.mp4) yaratadi!
    """
    from hf_ai_engine import generate_news_voiceover, normalize_video_audio_loudness
    from translator import generate_viral_reel_script, is_valid_script_text

    clean_title = _clean(title)
    clean_summary = _clean(summary)
    logger.info(f"🎬 Show-Don't-Tell Viral Montage ({lang.upper()}) yaratilmoqda: {clean_title[:55]}...")

    # 1. Kuchli Hook bilan boshlanuvchi ssenariy
    if custom_script and is_valid_script_text(custom_script):
        spoken_script = custom_script.strip()
    elif lang == "en":
        spoken_script = (
            f"Watch what happens when this new AI takes over! {clean_title}. {clean_summary[:200]} "
            f"Save this video right now and grab the free link on our Telegram channel!"
        )
    else:
        spoken_script = generate_viral_reel_script(
            clean_title,
            clean_summary,
            source,
            pregenerated_script=pregenerated_script,
        )

    # 2. Sof O'zbekcha Gemini 3.1 Flash TTS (1.15x tabiiy tempo)
    voice_path = generate_news_voiceover(
        script=spoken_script,
        output_id=reel_id,
        voice_gender="male",
        lang=lang,
        voice_style=voice_style,
    )
    if lang == "uz" and (not voice_path or not os.path.exists(voice_path)):
        logger.error("🛑 O'zbekcha Gemini 3.1 TTS ovozi tayyorlanmadi — sifatsiz/ovozsiz video chiqarilmaydi!")
        return None

    voice_clip = None
    duration = 16.0
    if voice_path and os.path.exists(voice_path):
        try:
            voice_clip = AudioFileClip(voice_path)
            duration = max(10.0, voice_clip.duration + 0.8)
        except Exception as e:
            logger.warning(f"Voice clip o'qishda xatolik: {e}")

    mouth_envelope = extract_audio_envelope(voice_path, duration=duration, fps=FPS, start_offset=0.18)

    # 3. Mavzudagi AI nima qilishini ko'rsatuvchi 3 ta maxsus 9:16 sahna (BEFORE / ACTION / AFTER)!
    demo_plan, shot_paths = generate_storyboard_frames(
        title=clean_title,
        summary=clean_summary,
        lang=lang,
        reel_id=reel_id,
        fallback_photo=official_image_path,
    )

    big_before_raw = _fit_9_16(shot_paths["before"], 1.18)
    # BEFORE kadrini biroz xiraroq/kontrastsiz qilamiz, shunda AFTER ochilganda farqi ko'zni qamashtiradi!
    big_before = ImageEnhance.Color(ImageEnhance.Brightness(big_before_raw).enhance(0.84)).enhance(0.72)
    big_action = _fit_9_16(shot_paths["action"], 1.18)
    big_after = ImageEnhance.Color(ImageEnhance.Contrast(_fit_9_16(shot_paths["after"], 1.18)).enhance(1.10)).enhance(1.14)
    cta_blurred_bg = _crop_camera_motion(big_after, 0.5).filter(ImageFilter.GaussianBlur(22))

    vignette_rgba = _make_vignette_mask()
    grain_layer = _make_grain_layer(seed=42 + episode_no, strength=5)

    # 4. Bo'g'in va tinish belgisiga mos aniq Karaoke taymingi
    raw_tokens = [tok for tok in spoken_script.split() if _clean(tok)]
    words_all = [_clean(tok) for tok in raw_tokens]
    if not words_all:
        words_all = clean_title.split()
        raw_tokens = list(words_all)

    word_weights = []
    for r_tok, c_w in zip(raw_tokens, words_all):
        pause_bonus = 3.6 if r_tok.endswith((".", "!", "?")) else (1.8 if r_tok.endswith((",", ":", ";", "—")) else 0.0)
        word_weights.append(max(2.2, float(len(c_w))) + pause_bonus)
    cum_weights = np.cumsum(word_weights)
    total_weight = float(cum_weights[-1]) if len(cum_weights) else 1.0
    speech_dur = voice_clip.duration if voice_clip is not None else max(1.0, duration - 0.9)

    if not cards:
        sents = [s.strip(" •-") for s in re.split(r"[\n.!?]+", summary) if len(_clean(s)) > 8]
        cards = []
        default_cols = [(0, 210, 255), (46, 230, 166), (185, 115, 255), (255, 208, 0)]
        for idx in range(3):
            cname = _clean(sents[idx])[:78] if idx < len(sents) else clean_title[:78]
            cards.append({"name": cname, "tokens": "AI PRO", "color": default_cols[idx]})

    # 3B. ASOSIY ENGINE: HAQIQIY REMOTION 3D / 2.5D MOTION GRAPHICS STUDIO!
    try:
        from remotion_renderer import render_remotion_3d_reel

        out_path_3d = os.path.join(IMAGES_DIR, f"{reel_id}.mp4")
        remotion_mp4 = render_remotion_3d_reel(
            reel_id=reel_id,
            title=clean_title,
            badge=f"{episode_no}-SON" if episode_no > 4 else "AI 3D",
            category=category or "#BEPUL_AI",
            spoken_script=spoken_script,
            audio_path=voice_path or "",
            duration_sec=speech_dur,
            cover_image_path=cover_image_path,
            shot_paths=shot_paths,
            demo_plan=demo_plan,
            cards=cards,
            metric_title=metric_title or "AI NATIJASI",
            metric_value=metric_value or str(demo_plan.get("result_badge") or "10X TEZ"),
            metric_sub=metric_sub or clean_title,
            out_mp4=out_path_3d,
        )
        if remotion_mp4 and os.path.exists(remotion_mp4):
            if voice_clip is not None:
                try:
                    voice_clip.close()
                except Exception:
                    pass
            return remotion_mp4
    except Exception as rem_err:
        logger.warning(f"⚠️ Remotion 3D engine zaxiraga o'tdi: {rem_err}")

    # 6 ta tezkor dinamik kadr almashuv nuqtalari (har ~2.4 soniyada yangi vizual o'zgarish!)
    t_c1 = duration * 0.16   # Split-Screen Hook tugashi
    t_c2 = duration * 0.35   # Step 1: Input + Live Prompt Typing tugashi
    t_c3 = duration * 0.53   # Step 2: AI Laser Processing tugashi
    t_c4 = duration * 0.75   # Step 3: Live BEFORE -> AFTER Slider Wipe Reveal tugashi
    t_c5 = duration * 0.87   # Step 4: Frosted Proof Cards + Save Trigger tugashi
    click_t = duration * 0.93

    cover_arr = None
    if cover_image_path and os.path.exists(cover_image_path):
        try:
            with Image.open(cover_image_path) as cov_im:
                cover_arr = np.array(
                    cov_im.convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
                )
        except Exception as e:
            logger.warning(f"Muqova kadrini yuklashda ogohlantirish: {e}")

    f_top = _get_font(25, heavy=False)
    f_step = _get_font(26)
    f_hook = _get_font(54)
    f_term_hdr = _get_font(22, heavy=False)
    f_term_txt = _get_font(30, heavy=False)
    f_badge_big = _get_font(34)
    f_card = _get_font(29)
    f_sub = _get_font(37)
    f_sub_pop = _get_font(42)
    f_cta_h = _get_font(42)
    f_cta_s = _get_font(29, heavy=False)

    hook_head = _clean(str(demo_plan.get("hook_headline") or clean_title[:28])).upper()
    before_lbl = _clean(str(demo_plan.get("before_label") or ("OLD WAY" if lang == "en" else "OLDINGI HOLAT"))).upper()
    after_lbl = _clean(str(demo_plan.get("after_label") or ("AI RESULT!" if lang == "en" else "AI NATIJASI!"))).upper()
    live_prompt_str = _clean(str(demo_plan.get("live_prompt") or clean_title[:48]))
    res_badge_str = _clean(str(demo_plan.get("result_badge") or ("READY IN SECONDS!" if lang == "en" else "TAYYOR AI NATIJA!"))).upper()

    # ── IXTIYORIY JONLI AI VIDEO KADR (Cut 1 Hook uchun real harakat!) ──
    hook_video_frames: list[Image.Image] = []
    try:
        from hf_avatar_engine import generate_hf_scene_video
        import imageio.v2 as imageio

        hook_prompt = str(demo_plan.get("after_prompt") or f"cinematic futuristic AI technology demo, {clean_title}")
        vid_clip_path = generate_hf_scene_video(
            prompt=hook_prompt,
            output_id=f"{reel_id}_hookvid",
        )
        if vid_clip_path and os.path.exists(vid_clip_path):
            rdr = imageio.get_reader(vid_clip_path)
            try:
                for idx_f, raw_f in enumerate(rdr):
                    if idx_f >= 75:
                        break
                    im_f = Image.fromarray(raw_f).convert("RGB")
                    # 9:16 (W x H) markazdan to'liq qoplash
                    sc = max(W / im_f.width, H / im_f.height)
                    im_r = im_f.resize((int(im_f.width * sc) + 2, int(im_f.height * sc) + 2), Image.Resampling.BILINEAR)
                    lx = (im_r.width - W) // 2
                    ly = (im_r.height - H) // 2
                    hook_video_frames.append(im_r.crop((lx, ly, lx + W, ly + H)))
            finally:
                try:
                    rdr.close()
                except Exception:
                    pass
                try:
                    os.remove(vid_clip_path)
                except OSError:
                    pass
            if hook_video_frames:
                logger.info(f"🎥 Cut 1 uchun {len(hook_video_frames)} ta jonli AI video-kadr ulandi!")
    except Exception as e:
        logger.info(f"ℹ️ Jonli AI video-kadr o'tkazib yuborildi (FLUX.1 dinamik harakat ishlaydi): {e}")

    def make_frame(t: float) -> np.ndarray:
        if cover_arr is not None and t < 0.14:
            return cover_arr

        f_idx = min(len(mouth_envelope) - 1, max(0, int(t * FPS)))
        cur_mouth = float(mouth_envelope[f_idx])

        # ═══════════════════════════════════════════════════════════════════
        # KADR 1 (0 .. t_c1): PORTLOVCHI HOOK (JONLI AI VIDEO yoki SPLIT-SCREEN + KINETIK SHAKE!)
        # ═══════════════════════════════════════════════════════════════════
        if t < t_c1:
            span = max(0.2, t_c1)
            # Ilk 0.36s da keskin kamera Punch-In yaqinlashuvi + mikro-tebranish (pattern interrupt)
            z = 1.0 - 0.78 * _ease_out_cubic(min(1.0, t / 0.36))
            shake_x = int(math.sin(t * 75.0) * 14 * max(0.0, 1.0 - t / 0.28))
            im_l = _crop_camera_motion(big_before, z, pan_x=-0.2 + shake_x / 400.0)
            if hook_video_frames:
                vf_idx = int((t * 24) % len(hook_video_frames))
                im_r = hook_video_frames[vf_idx]
            else:
                im_r = _crop_camera_motion(big_after, z, pan_x=0.2 - shake_x / 400.0)

            canvas = im_l.copy()
            canvas.paste(im_r.crop((W // 2, 0, W, H)), (W // 2, 0))
            frame_rgba = canvas.convert("RGBA")
            frame_rgba.alpha_composite(vignette_rgba)

            d = ImageDraw.Draw(frame_rgba)
            # Markaziy chaqmoq ajratuvchi chiziq
            d.line([(W // 2, 0), (W // 2, H)], fill=(0, 238, 255, 235), width=7)
            d.line([(W // 2, 0), (W // 2, H)], fill=(255, 255, 255, 255), width=2)

            # Chap 'OLDIN' vs O'ng 'YANGI AI' yorliqlari (9:16 safe-zone ichida)
            f_tag = _get_font(22)
            _draw_frosted_box(frame_rgba, 72, 316, 512, 380, radius=20, fill=(185, 28, 45, 228), border=(255, 160, 170, 240), border_w=2)
            _draw_frosted_box(frame_rgba, 568, 316, W - 72, 380, radius=20, fill=(12, 165, 112, 232), border=(120, 255, 205, 255), border_w=2)
            d = ImageDraw.Draw(frame_rgba)
            d.text((92, 335), before_lbl[:22], font=f_tag, fill=(255, 255, 255, 255))
            d.text((588, 335), after_lbl[:22], font=f_tag, fill=(255, 255, 255, 255))

            # Markaziy kuchli Hook plitasi (ease-out kirish + tez chiqish + nafas olish mikro-harakati)
            ent_h = _ease_out_back(min(1.0, t / 0.35))
            exit_h = _ease_out_cubic(max(0.0, (t - (span - 0.16)) / 0.16))
            breathe_y = int(math.sin(t * 2.6) * 4)
            hook_display = hook_head if len(hook_head) >= 8 else clean_title.upper()
            h_lines = _wrap(d, hook_display, f_hook, W - 220)[:3]
            bh_box = 68 + len(h_lines) * 68
            by1 = 550 + int((1.0 - ent_h) * 90) - int(exit_h * 48) + breathe_y
            _draw_frosted_box(frame_rgba, 78, by1, W - 78, by1 + bh_box, radius=34, fill=(8, 13, 28, 230), border=(0, 229, 255, 245), border_w=4)
            d = ImageDraw.Draw(frame_rgba)
            for li, hl in enumerate(h_lines):
                lw = int(d.textlength(hl, font=f_hook))
                lx = (W - lw) // 2
                ly = by1 + 28 + li * 68
                if li == len(h_lines) - 1:
                    d.rounded_rectangle([(lx - 18, ly - 4), (lx + lw + 18, ly + 62)], radius=16, fill=(255, 212, 0, 255))
                    d.text((lx, ly - 1), hl, font=f_hook, fill=(10, 14, 26, 255))
                else:
                    d.text((lx, ly), hl, font=f_hook, fill=(255, 255, 255, 255))

            # Ilk 0.22s da oq-moviy kamera chaqnashi (pattern interrupt!)
            if t < 0.24:
                fl_a = int(155 * (1.0 - t / 0.24))
                fl = Image.new("RGBA", (W, H), (200, 248, 255, fl_a))
                frame_rgba.alpha_composite(fl)

        # ═══════════════════════════════════════════════════════════════════
        # KADR 2 (t_c1 .. t_c2): 1-QADAM — JONLI BUYRUQ (PROMPT) KIRITILISHI!
        # ═══════════════════════════════════════════════════════════════════
        elif t < t_c2:
            lt = t - t_c1
            span = max(0.3, t_c2 - t_c1)
            p = lt / span
            ep = _ease_in_out_cubic(p)
            bg = _crop_camera_motion(big_before, 0.2 + 0.65 * ep, pan_x=-0.3 + 0.6 * ep)
            frame_rgba = bg.convert("RGBA")
            frame_rgba.alpha_composite(vignette_rgba)

            ent2 = _ease_out_cubic(min(1.0, lt / 0.26))
            exit2 = _ease_out_cubic(max(0.0, (lt - (span - 0.16)) / 0.16))
            y_slide = int((1.0 - ent2) * 38) - int(exit2 * 40)

            step1_txt = "STEP 1 • RAW INPUT" if lang == "en" else "1-QADAM • NIMANI KIRITASIZ?"
            d_tmp1 = ImageDraw.Draw(frame_rgba)
            s1_w = int(d_tmp1.textlength(step1_txt, font=f_step)) + 56
            _draw_frosted_box(frame_rgba, 76, 308 + y_slide, min(W - 76, 76 + s1_w), 374 + y_slide, radius=20, fill=(210, 42, 62, 232), border=(255, 190, 195, 240), border_w=2)
            d = ImageDraw.Draw(frame_rgba)
            d.text((104, 326 + y_slide), step1_txt, font=f_step, fill=(255, 255, 255, 255))

            # Jonli AI Prompt Terminal oynasi (harfma-harf teriladi!)
            _draw_frosted_box(frame_rgba, 76, 400 + y_slide, W - 76, 665 + y_slide, radius=30, fill=(10, 16, 32, 234), border=(0, 229, 255, 235), border_w=3)
            d = ImageDraw.Draw(frame_rgba)
            # macOS 3 ta nuqtacha + oyna sarlavhasi
            for ci, ccol in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
                d.ellipse([(108 + ci * 26, 428 + y_slide), (124 + ci * 26, 444 + y_slide)], fill=ccol)
            d.text((196, 422 + y_slide), "AI STUDIO • LIVE INPUT", font=f_term_hdr, fill=(148, 175, 215, 255))

            type_ratio = _ease_out_cubic(min(1.0, lt / max(0.4, span * 0.68)))
            n_ch = max(1, int(len(live_prompt_str) * type_ratio))
            typed = live_prompt_str[:n_ch] + ("|" if int(t * 6) % 2 == 0 and type_ratio < 0.99 else "")
            p_lines = _wrap(d, typed, f_term_txt, W - 230)[:2]
            for pi, pl in enumerate(p_lines):
                d.text((108, 478 + y_slide + pi * 44), pl, font=f_term_txt, fill=(255, 255, 255, 255))

            btn_active = type_ratio >= 0.85
            btn_col = (16, 205, 136, 255) if btn_active else (45, 65, 105, 235)
            btn_lbl = ("GENERATING..." if lang == "en" else "AI ISHGA TUSHDI!") if btn_active else ("SEND PROMPT" if lang == "en" else "YUBORISH")
            bw_t = int(d.textlength(btn_lbl, font=f_term_hdr)) + 44
            d.rounded_rectangle([(W - 108 - bw_t, 592 + y_slide), (W - 108, 642 + y_slide)], radius=16, fill=btn_col)
            d.text((W - 108 - bw_t + 22, 604 + y_slide), btn_lbl, font=f_term_hdr, fill=(10, 18, 28, 255) if btn_active else (220, 230, 245, 255))

        # ═══════════════════════════════════════════════════════════════════
        # KADR 3 (t_c2 .. t_c3): 2-QADAM — AI KO'Z OLDINGIZDA ISHLAMOQDA!
        # ═══════════════════════════════════════════════════════════════════
        elif t < t_c3:
            lt = t - t_c2
            span = max(0.3, t_c3 - t_c2)
            p = lt / span
            ep = _ease_in_out_cubic(p)
            bg = _crop_camera_motion(big_action, 0.85 - 0.65 * ep, pan_y=-0.25 + 0.5 * ep)
            frame_rgba = bg.convert("RGBA")
            frame_rgba.alpha_composite(vignette_rgba)

            # Yuqoridan pastga silliq harakatlanuvchi Moviy Gologramma AI Skaner Lazeri!
            scan_phase = _ease_in_out_cubic((lt / max(0.3, span * 0.85)) % 1.0)
            scan_y = int(330 + 780 * scan_phase)
            scan_overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            sd = ImageDraw.Draw(scan_overlay)
            sd.rectangle([(0, max(0, scan_y - 55)), (W, scan_y)], fill=(0, 229, 255, 48))
            sd.line([(0, scan_y), (W, scan_y)], fill=(120, 252, 255, 255), width=6)
            frame_rgba.alpha_composite(scan_overlay)

            ent3 = _ease_out_cubic(min(1.0, lt / 0.24))
            y3 = int((1.0 - ent3) * 30)
            pct = min(100, int(25 + 75 * _ease_out_cubic(min(1.0, p * 1.15))))
            step2_txt = f"STEP 2 • AI PROCESSING {pct}%" if lang == "en" else f"2-QADAM • AI YARATMOQDA: {pct}%"
            d_tmp2 = ImageDraw.Draw(frame_rgba)
            s2_w = int(d_tmp2.textlength(step2_txt, font=f_step)) + 56
            _draw_frosted_box(frame_rgba, 76, 308 + y3, min(W - 76, 76 + s2_w), 378 + y3, radius=22, fill=(10, 24, 52, 232), border=(0, 229, 255, 255), border_w=3)
            d = ImageDraw.Draw(frame_rgba)
            d.text((104, 328 + y3), step2_txt, font=f_step, fill=(0, 238, 255, 255))

        # ═══════════════════════════════════════════════════════════════════
        # KADR 4 (t_c3 .. t_c4): KO'Z OLDINGIZDA NATIJA! BEFORE -> AFTER SLIDER WIPE!
        # ═══════════════════════════════════════════════════════════════════
        elif t < t_c4:
            lt = t - t_c3
            span = max(0.3, t_c4 - t_c3)
            p = lt / span
            ep = _ease_in_out_cubic(p)
            im_bef = _crop_camera_motion(big_before, 0.45 + 0.35 * ep)
            im_aft = _crop_camera_motion(big_after, 0.45 + 0.35 * ep)

            # Slayder chapdan o'ngga supurib o'tib, xom BEFORE ni yorqin AFTER natijaga aylantiradi!
            wipe_prog = _ease_out_cubic(min(1.0, p / 0.65))
            split_x = int(90 + (W - 90) * wipe_prog)

            comp = im_bef.copy()
            comp.paste(im_aft.crop((0, 0, split_x, H)), (0, 0))
            frame_rgba = comp.convert("RGBA")
            frame_rgba.alpha_composite(vignette_rgba)

            d = ImageDraw.Draw(frame_rgba)
            if split_x < W - 12:
                d.line([(split_x, 240), (split_x, 1260)], fill=(0, 242, 255, 255), width=8)
                d.line([(split_x, 240), (split_x, 1260)], fill=(255, 255, 255, 255), width=3)
                # Slayder tutqichi (< >)
                hy = 740
                d.ellipse([(split_x - 34, hy - 34), (split_x + 34, hy + 34)], fill=(10, 18, 36, 245), outline=(0, 242, 255, 255), width=4)
                d.text((split_x - 20, hy - 16), "<>", font=f_step, fill=(255, 255, 255, 255))

            # Natija nishoni
            ent4 = _ease_out_back(min(1.0, lt / 0.28))
            y4 = int((1.0 - ent4) * 28)
            bw_r = int(d.textlength(res_badge_str, font=f_badge_big)) + 64
            bx1 = max(72, (W - bw_r) // 2)
            _draw_frosted_box(frame_rgba, bx1, 308 + y4, min(W - 72, bx1 + bw_r), 390 + y4, radius=26, fill=(10, 155, 105, 238), border=(130, 255, 210, 255), border_w=3)
            d = ImageDraw.Draw(frame_rgba)
            d.text((bx1 + 32, 328 + y4), res_badge_str, font=f_badge_big, fill=(255, 255, 255, 255))

        # ═══════════════════════════════════════════════════════════════════
        # KADR 5 (t_c4 .. t_c5): SHAFFOF FAKT KARTALARI + SAQLAB QO'YING TRIGERI!
        # ═══════════════════════════════════════════════════════════════════
        elif t < t_c5:
            lt = t - t_c4
            span = max(0.3, t_c5 - t_c4)
            p = lt / span
            ep = _ease_in_out_cubic(p)
            bg = _crop_camera_motion(big_after, 0.8 - 0.4 * ep, pan_x=0.25 - 0.5 * ep)
            frame_rgba = bg.convert("RGBA")
            frame_rgba.alpha_composite(vignette_rgba)

            exit5 = _ease_out_cubic(max(0.0, (lt - (span - 0.16)) / 0.16))
            y_ex5 = -int(exit5 * 45)

            # Sariq algoritm MUHOKAMA + SAQLASH chaqiruvi
            save_txt = "FREE LINKS IN BIO (@ainewssuz)!" if lang == "en" else "BEPUL HAVOLALAR BIO'DA (@ainewssuz)!"
            d_tmp = ImageDraw.Draw(frame_rgba)
            sw_t = int(d_tmp.textlength(save_txt, font=f_step)) + 56
            _draw_frosted_box(frame_rgba, (W - sw_t) // 2, 308 + y_ex5, (W + sw_t) // 2, 378 + y_ex5, radius=22, fill=(255, 208, 0, 248), border=(10, 16, 28, 255), border_w=3)
            d = ImageDraw.Draw(frame_rgba)
            d.text(((W - sw_t) // 2 + 28, 328 + y_ex5), save_txt, font=f_step, fill=(10, 16, 28, 255))

            for idx, c_item in enumerate(cards[:3]):
                ap = _ease_out_back(min(1.0, max(0.0, (lt - idx * 0.18) / 0.32)))
                if ap <= 0.02:
                    continue
                sx = int((1.0 - ap) * 240)
                idle_y = int(math.sin(t * 2.5 + idx * 1.1) * 4) if ap > 0.96 else 0
                cy1 = 415 + idx * 165 + idle_y + y_ex5
                _draw_frosted_box(
                    frame_rgba,
                    76 + sx,
                    cy1,
                    W - 110 + sx,
                    cy1 + 138,
                    radius=28,
                    fill=(10, 16, 34, 218),
                    border=(*tuple(c_item.get("color", (0, 229, 255)))[:3], 235),
                    border_w=3,
                )
                d = ImageDraw.Draw(frame_rgba)
                ccol = tuple(c_item.get("color", (0, 229, 255)))[:3]
                d.ellipse([(104 + sx, cy1 + 38), (164 + sx, cy1 + 98)], fill=(*ccol, 255))
                d.text((125 + sx, cy1 + 49), str(idx + 1), font=f_card, fill=(10, 16, 28, 255))
                cname = re.sub(r"^[1-4][.)]\s*", "", _clean(str(c_item.get("name", ""))))
                w_lines = _wrap(d, cname, f_card, W - 330)[:2]
                ty_c = cy1 + (48 if len(w_lines) == 1 else 28)
                for wl in w_lines:
                    d.text((186 + sx, ty_c), wl, font=f_card, fill=(255, 255, 255, 255))
                    ty_c += 38

        # ═══════════════════════════════════════════════════════════════════
        # KADR 6 (t_c5 .. duration): MARKAZIY 3D DO'PPI-BOT + OBUNA KONFETTI!
        # ═══════════════════════════════════════════════════════════════════
        else:
            frame_rgba = cta_blurred_bg.convert("RGBA")
            frame_rgba.alpha_composite(vignette_rgba)

            clicked = t >= click_t
            jump_y = int(abs(math.sin((t - click_t) * 8.5)) * 22) if clicked else 0
            render_talking_3d_doppi_bot(
                frame_rgba,
                cx=W // 2,
                cy=515 - jump_y,
                t=t,
                scale=1.18,
                mouth_open=max(cur_mouth, 0.68 if clicked else 0.0),
                gesture_mode="celebrate" if clicked else "present_active",
                point_dir="right",
                show_badge=True,
                badge_label="@aihabaruz",
            )

            _draw_frosted_box(frame_rgba, 72, 765, W - 72, 1235, radius=40, fill=(10, 16, 34, 232), border=(0, 229, 255, 245), border_w=4)
            d = ImageDraw.Draw(frame_rgba)
            cta_h = "TRY IT FREE TODAY!" if lang == "en" else "BEPUL SINAB KO'RING!"
            chw = d.textlength(cta_h, font=f_cta_h)
            d.text(((W - chw) / 2, 810), cta_h, font=f_cta_h, fill=(255, 255, 255, 255))

            cta_s = "Direct link on Telegram: t.me/ainewssuz" if lang == "en" else "Tayyor havola Telegramda: t.me/ainewssuz"
            csw = d.textlength(cta_s, font=f_cta_s)
            d.text(((W - csw) / 2, 882), cta_s, font=f_cta_s, fill=(145, 228, 255, 255))

            squish = 0.92 if (0 <= t - click_t < 0.14) else (1.05 if (0.14 <= t - click_t < 0.32) else 1.0)
            bw_h, bh_h = int(350 * squish), int(62 * squish)
            b_cx, b_cy = W // 2, 1055
            btn_col = (16, 200, 132, 255) if clicked else (255, 58, 92, 255)
            btn_txt = ("FOLLOWING @aihabaruz" if lang == "en" else "OBUNA BO'LINDI!") if clicked else ("FOLLOW @aihabaruz +" if lang == "en" else "OBUNA BO'LING +")

            d.rounded_rectangle([(b_cx - bw_h, b_cy - bh_h), (b_cx + bw_h, b_cy + bh_h)], radius=36, fill=btn_col, outline=(255, 255, 255, 240), width=4)
            btw = d.textlength(btn_txt, font=f_cta_h)
            tx_b = b_cx - btw / 2 - (20 if clicked else 0)
            d.text((tx_b, b_cy - 24), btn_txt, font=f_cta_h, fill=(255, 255, 255, 255))
            if clicked:
                ck_x = int(tx_b + btw + 24)
                d.line([(ck_x - 12, b_cy + 2), (ck_x - 2, b_cy + 13), (ck_x + 16, b_cy - 10)], fill=(255, 255, 255, 255), width=6)
                ct_el = t - click_t
                dist = 85 + 290 * _ease_out_cubic(min(1.0, ct_el / 0.55))
                for ci in range(16):
                    ang = ci * (2 * math.pi / 16)
                    kx = b_cx + int(math.cos(ang) * dist)
                    ky = b_cy + int(math.sin(ang) * dist * 0.7)
                    kcol = (255, 212, 0, 255) if ci % 2 == 0 else (0, 238, 255, 255)
                    d.rectangle([(kx - 9, ky - 9), (kx + 9, ky + 9)], fill=kcol)

            cur_prog = _ease_out_cubic(min(1.0, max(0.0, (t - t_c5) / max(0.22, click_t - t_c5))))
            cur_x = int((W - 140) * (1 - cur_prog) + (b_cx + 120) * cur_prog)
            cur_y = int(1260 * (1 - cur_prog) + (b_cy + 18) * cur_prog)
            _draw_2d_cursor(d, cur_x, cur_y, scale=1.15)

        # ─── YUQORI BREND BAR (har doim 9:16 safe-zone ichida, y: 232..294) ───
        _draw_frosted_box(frame_rgba, 76, 232, 352, 294, radius=20, fill=(8, 14, 28, 195), border=(255, 255, 255, 110), border_w=2)
        d = ImageDraw.Draw(frame_rgba)
        d.ellipse([(96, 251), (120, 275)], fill=(255, 62, 98, 255) if int(t * 3) % 2 == 0 else (0, 229, 255, 255))
        d.text((132, 246), "@aihabaruz", font=f_top, fill=(255, 255, 255, 255))

        # ─── KADR 1..5 DAVOMIDA CHAP-PASTKI XAVFSIZ BURCHAKDA 3D GAPIRUVCHI DO'PPI-BOT! ───
        # (Instagram o'ng tarafdagi Like/Comment tugmalari hech qachon yopmaydi!)
        if t < t_c5:
            render_talking_3d_doppi_bot(
                frame_rgba,
                cx=182,
                cy=1050,
                t=t,
                scale=0.84,
                mouth_open=cur_mouth,
                gesture_mode="greet_explain" if t < 1.35 else "present_active",
                point_dir="right",
                show_badge=True,
                badge_label="DO'PPI-BOT",
            )

        # ─── SEGMENT ZERO USLUBIDAGI TOZA 2-SO'ZLI OUTLINED SUBTITR (9:16 safe-zone y: 1272..1355) ───
        speech_t = min(0.9999, max(0.0, (t - 0.18) / max(0.2, speech_dur)))
        target_w_pos = speech_t * total_weight
        w_idx = min(len(words_all) - 1, int(np.searchsorted(cum_weights, target_w_pos, side="right")))
        group_start = (w_idx // 2) * 2
        group_words = words_all[group_start : group_start + 2]
        active_in_group = w_idx - group_start

        d = ImageDraw.Draw(frame_rgba)

        f_sz_reg, f_sz_pop = _get_font(48), _get_font(56)
        fonts_grp = [f_sz_pop if gi == active_in_group else f_sz_reg for gi in range(len(group_words))]
        spacings = [d.textlength(gw.upper(), font=fg) for gw, fg in zip(group_words, fonts_grp)]
        gap = 26
        total_w = sum(spacings) + gap * max(0, len(group_words) - 1)
        if total_w > W - 260:
            f_sz_reg, f_sz_pop = _get_font(36), _get_font(42)
            fonts_grp = [f_sz_pop if gi == active_in_group else f_sz_reg for gi in range(len(group_words))]
            spacings = [d.textlength(gw.upper(), font=fg) for gw, fg in zip(group_words, fonts_grp)]
            total_w = sum(spacings) + gap * max(0, len(group_words) - 1)

        wx = int((W - total_w) // 2)
        for gi, gw in enumerate(group_words):
            up_w = gw.upper()
            ww = int(spacings[gi])
            fg = fonts_grp[gi]
            wy = 1272 if gi == active_in_group else 1280
            fill_col = (255, 214, 0, 255) if gi == active_in_group else (255, 255, 255, 255)
            # Soft drop shadow + crisp thick black outline (Segment Zero readability on any backdrop)
            d.text((wx, wy + 5), up_w, font=fg, fill=(0, 0, 0, 170))
            d.text(
                (wx, wy),
                up_w,
                font=fg,
                fill=fill_col,
                stroke_width=10,
                stroke_fill=(6, 10, 18, 255),
            )
            wx += ww + gap

        # Pastki yorqin progress chizig'i (markazlangan, safe-zone y <= 1410 ichida)
        bar_x1, bar_x2 = 120, W - 120
        p_w = max(20, int((bar_x2 - bar_x1) * (t / duration)))
        d.rounded_rectangle([(bar_x1, 1392), (bar_x2, 1404)], radius=6, fill=(255, 255, 255, 65))
        d.rounded_rectangle([(bar_x1, 1392), (bar_x1 + p_w, 1404)], radius=6, fill=(0, 238, 255, 255))

        rgb_arr = np.array(frame_rgba.convert("RGB"), dtype=np.int16)
        rgb_arr = np.clip(rgb_arr + grain_layer, 0, 255).astype(np.uint8)
        return rgb_arr

    output_path = os.path.join(IMAGES_DIR, f"{reel_id}.mp4")
    clip = VideoClip(make_frame, duration=duration)
    bg_m = None
    sfx = None

    audio_tracks = []
    if os.path.exists(AUDIO_BG_PATH):
        try:
            bg_m = AudioFileClip(AUDIO_BG_PATH)
            bg_loop = audio_loop(bg_m, duration=duration).fx(volumex, 0.10 if voice_clip else 0.65)
            bg_loop = bg_loop.fx(audio_fadeout, min(0.8, duration * 0.15))
            audio_tracks.append(bg_loop)
        except Exception as e:
            logger.warning(f"Fon musiqasi ogohlantirish: {e}")

    sfx = _build_cinematic_sfx(
        duration=duration,
        cut_times=[t_c1, t_c2, t_c3, t_c4, t_c5],
        type_start=t_c1,
        type_end=t_c2,
        reveal_t=t_c3,
        click_t=click_t,
    )
    if sfx is not None:
        audio_tracks.append(sfx)

    if voice_clip is not None:
        audio_tracks.append(voice_clip.set_start(0.18))

    if audio_tracks:
        try:
            clip = clip.set_audio(CompositeAudioClip(audio_tracks).set_duration(duration))
        except Exception as e:
            logger.warning(f"Audio mikslash xatoligi: {e}")

    try:
        clip.write_videofile(
            output_path,
            fps=FPS,
            codec="libx264",
            audio_codec="aac" if clip.audio else None,
            preset="medium",
            ffmpeg_params=["-crf", "19", "-pix_fmt", "yuv420p"],
            logger=None,
        )
        if clip.audio is not None:
            normalize_video_audio_loudness(output_path)
    finally:
        for res_c in (clip, voice_clip, bg_m, sfx):
            if res_c is not None:
                try:
                    res_c.close()
                except Exception:
                    pass
        for tmp_p in [voice_path, *shot_paths.values()]:
            if tmp_p and tmp_p != official_image_path and os.path.exists(tmp_p):
                try:
                    os.remove(tmp_p)
                except OSError:
                    pass

    logger.info(f"✅ Show-Don't-Tell 6-Cut Viral Video ({lang.upper()}) tayyor: {output_path}")
    return output_path
