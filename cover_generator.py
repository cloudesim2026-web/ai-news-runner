"""
Har bir Reels uchun studiya darajasidagi, e'tibor tortuvchi alohida muqova (obloshka) yaratadi.
- Agar epizodning AI sahna surati bo'lsa, uni yuqori/markaziy zonada tiniq ko'rsatadi
- Agar surat bo'lmasa, toza 3D gradient + shisha sferali studiya foni yaratadi (hech qachon matn ustiga matn mingashmaydi)
- Instagram profil panjarasi (3:4 markaziy kesim) uchun xavfsiz joylashuv
"""
from __future__ import annotations

import os
import logging

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from mascot_doppi_bot import render_3d_doppi_bot

logger = logging.getLogger(__name__)

W, H = 1080, 1920
SAFE_TOP, SAFE_BOTTOM = 290, 1630

PALETTES = [
    {"accent": (0, 122, 255), "bg1": (235, 244, 255), "bg2": (210, 228, 255), "pill_text": (255, 255, 255)},
    {"accent": (124, 58, 237), "bg1": (244, 238, 255), "bg2": (224, 212, 255), "pill_text": (255, 255, 255)},
    {"accent": (225, 29, 72), "bg1": (255, 240, 244), "bg2": (255, 218, 228), "pill_text": (255, 255, 255)},
    {"accent": (5, 150, 105), "bg1": (236, 253, 245), "bg2": (209, 250, 229), "pill_text": (255, 255, 255)},
    {"accent": (234, 88, 12), "bg1": (255, 247, 237), "bg2": (255, 228, 196), "pill_text": (255, 255, 255)},
    {"accent": (2, 132, 199), "bg1": (240, 249, 255), "bg2": (205, 235, 255), "pill_text": (255, 255, 255)},
]

HEAVY_FONTS = [
    "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]
BOLD_FONTS = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def _font(size: int, heavy: bool = True) -> ImageFont.FreeTypeFont:
    for p in HEAVY_FONTS if heavy else BOLD_FONTS:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _cover_fit(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    r = max(target_w / img.width, target_h / img.height)
    img = img.resize((int(img.width * r) + 1, int(img.height * r) + 1), Image.Resampling.LANCZOS)
    left = (img.width - target_w) // 2
    top = (img.height - target_h) // 2
    return img.crop((left, top, left + target_w, top + target_h))


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = f"{cur} {w}".strip()
        if draw.textlength(test, font=font) <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _studio_backdrop(pal: dict) -> Image.Image:
    """Toza, yorug' va premium 3D studiya foni (Apple/agency poster uslubi)."""
    bg1, bg2, acc = pal["bg1"], pal["bg2"], pal["accent"]
    base = Image.new("RGB", (W, H), bg1)
    d = ImageDraw.Draw(base)
    for y in range(H):
        t = y / H
        r = int(bg1[0] * (1 - t) + bg2[0] * t)
        g = int(bg1[1] * (1 - t) + bg2[1] * t)
        b = int(bg1[2] * (1 - t) + bg2[2] * t)
        d.line([(0, y), (W, y)], fill=(r, g, b))

    # Yumshoq 3D nurli sharlar (bokeh)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([(640, 180), (1180, 720)], fill=acc + (55,))
    gd.ellipse([(-140, 1180), (420, 1740)], fill=acc + (45,))
    glow = glow.filter(ImageFilter.GaussianBlur(95))
    return Image.alpha_composite(base.convert("RGBA"), glow)


def create_reel_cover(
    bg_image_path: str | None,
    cover_text: str,
    cover_sub: str,
    lang: str,
    episode_no: int,
    out_path: str,
    total: int = 30,
    badge_text: str | None = None,
) -> str | None:
    try:
        pal = PALETTES[(episode_no - 1) % len(PALETTES)]
        accent = pal["accent"]
        has_photo = bool(bg_image_path and os.path.exists(bg_image_path))

        # 1. Studiya foni
        canvas = _studio_backdrop(pal)

        # 2. Markaziy oq 3D Poster kartasi (3:4 profil panjarasiga 100% mos)
        card_x1, card_y1, card_x2, card_y2 = 64, SAFE_TOP, W - 64, SAFE_BOTTOM
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle(
            [(card_x1 + 10, card_y1 + 22), (card_x2 + 10, card_y2 + 22)],
            radius=52,
            fill=(15, 25, 55, 48),
        )
        shadow = shadow.filter(ImageFilter.GaussianBlur(26))
        canvas = Image.alpha_composite(canvas, shadow)

        d = ImageDraw.Draw(canvas)
        d.rounded_rectangle(
            [(card_x1, card_y1), (card_x2, card_y2)],
            radius=52,
            fill=(255, 255, 255, 248),
            outline=(225, 234, 248, 255),
            width=3,
        )

        # 3. Yuqori brend va qism/xabar belgisi
        badge = badge_text or (f"PART {episode_no}/{total}" if lang == "en" else f"{episode_no}-QISM / {total}")
        f_top = _font(32, heavy=False)
        d.text((card_x1 + 42, card_y1 + 38), "@aihabaruz", font=f_top, fill=(30, 41, 59))

        f_badge = _font(30)
        bw = d.textlength(badge, font=f_badge)
        bx1 = card_x2 - bw - 82
        d.rounded_rectangle([(bx1, card_y1 + 26), (card_x2 - 36, card_y1 + 82)], radius=28, fill=accent + (255,))
        d.text((bx1 + 23, card_y1 + 35), badge, font=f_badge, fill=pal["pill_text"])

        # 4. Yuqori-markaziy vizual zona (rasmiy surat yoki 3D AI sahna)
        art_x1, art_y1, art_x2, art_y2 = card_x1 + 36, card_y1 + 108, card_x2 - 36, card_y1 + 590
        art_w, art_h = art_x2 - art_x1, art_y2 - art_y1
        if has_photo:
            photo = _cover_fit(Image.open(bg_image_path).convert("RGB"), art_w, art_h)
            photo = ImageEnhance.Contrast(photo).enhance(1.12)
            photo = ImageEnhance.Color(photo).enhance(1.15)
        else:
            # Toza 3D gradientli vizual blok (matnsiz)
            photo = Image.new("RGB", (art_w, art_h), (18, 28, 62))
            pd = ImageDraw.Draw(photo)
            for y in range(art_h):
                t = y / art_h
                pd.line([(0, y), (art_w, y)], fill=(int(18 + 30 * t), int(32 + 55 * t), int(78 + 90 * t)))
            orb = Image.new("RGBA", (art_w, art_h), (0, 0, 0, 0))
            od = ImageDraw.Draw(orb)
            od.ellipse([(art_w // 2 - 180, 40), (art_w // 2 + 180, 400)], fill=accent + (185,))
            od.ellipse([(art_w // 2 - 110, 90), (art_w // 2 + 60, 260)], fill=(255, 255, 255, 110))
            orb = orb.filter(ImageFilter.GaussianBlur(28))
            photo = Image.alpha_composite(photo.convert("RGBA"), orb).convert("RGB")

        mask = Image.new("L", (art_w, art_h), 0)
        ImageDraw.Draw(mask).rounded_rectangle([(0, 0), (art_w, art_h)], radius=36, fill=255)
        canvas.paste(photo, (art_x1, art_y1), mask)
        render_3d_doppi_bot(canvas, cx=art_x2 - 92, cy=art_y2 - 78, t=0.3, scale=0.76, pose="point_left", tilt_deg=-5.0, draw_shadow=True)
        d = ImageDraw.Draw(canvas)

        # 5. Asosiy studiya sarlavhasi (hech qanday qo'pol qora kontursiz, aniq va toza)
        text = cover_text.strip().upper()
        max_w = (card_x2 - card_x1) - 96
        size = 94
        while size > 48:
            f_head = _font(size)
            lines = _wrap(d, text, f_head, max_w)
            line_h = int(size * 1.24)
            if len(lines) <= 3 and all(d.textlength(l, font=f_head) <= max_w for l in lines):
                break
            size -= 6
        lines = lines[:3]

        y = art_y2 + 44
        for i, line in enumerate(lines):
            lw = d.textlength(line, font=f_head)
            x = (W - lw) / 2
            is_accent = i == len(lines) - 1 and len(lines) > 1
            if is_accent:
                y += 8
                pill_bot = y + int(size * 1.15) + 12
                d.rounded_rectangle([(x - 28, y - 4), (x + lw + 28, pill_bot)], radius=22, fill=accent + (255,))
                d.text((x, y + 2), line, font=f_head, fill=pal["pill_text"])
                y = pill_bot + 16
            else:
                d.text((x, y), line, font=f_head, fill=(15, 23, 42))
                y += line_h

        # 6. Qisqa teaser matn
        sub = cover_sub.strip()
        if sub:
            f_sub = _font(36, heavy=False)
            sub_lines = _wrap(d, sub, f_sub, max_w)[:2]
            y += 10
            for sl in sub_lines:
                sw = d.textlength(sl, font=f_sub)
                d.text(((W - sw) / 2, y), sl, font=f_sub, fill=(71, 85, 105))
                y += 46

        # 7. Pastki CTA kapsulasi
        cta = "WATCH TILL THE END →" if lang == "en" else "OXIRIGACHA KO'RING →"
        f_cta = _font(34)
        cw = d.textlength(cta, font=f_cta)
        cy = card_y2 - 96
        d.rounded_rectangle([((W - cw) / 2 - 36, cy - 12), ((W + cw) / 2 + 36, cy + 56)], radius=34, fill=(15, 23, 42, 255))
        d.text(((W - cw) / 2, cy + 4), cta, font=f_cta, fill=(255, 255, 255))

        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        canvas.convert("RGB").save(out_path, quality=94)
        logger.info(f"🖼 Studiya Reels muqovasi tayyor ({lang.upper()}): {out_path}")
        return out_path
    except Exception as e:
        logger.error(f"Muqova yaratishda xatolik: {e}")
        return None
