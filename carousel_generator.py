"""
Instagram uchun Premium 3D White macOS Liquid Glass Karusel generatori.
1080x1350 (4:5 nisbat) — Apple visionOS / macOS Light Mode, Frosted Acrylic,
kamalaksimon nurlar (iridescent prismatic refractions) va qatlamli 3D shisha dizayni.
Hech qanday □ to'rtburchak belgisiz toza va professional tipografiya.
"""
from __future__ import annotations

import os
import re
import textwrap
import logging
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from config import IMAGES_DIR
from image_generator import get_font
from mascot_doppi_bot import render_3d_doppi_bot

logger = logging.getLogger(__name__)

WIDTH, HEIGHT = 1080, 1350

# Premium White Liquid Glass ranglar palitrasi
BG_LIGHT_TOP = (255, 255, 255)
BG_LIGHT_BOTTOM = (242, 246, 252)
GLASS_FILL = (255, 255, 255, 242)        # Shaffof silliq oq shisha
GLASS_BORDER = (220, 230, 246, 255)      # Kristall shisha qirrasi
SHADOW_COLOR = (185, 200, 225, 95)       # 3D mayin tabiiy soya
CYAN_ACCENT = (0, 122, 255)              # Apple Electric Blue
PURPLE_ACCENT = (140, 65, 245)           # Apple Vibrant Purple
EMERALD_ACCENT = (0, 168, 90)            # Zumrad yashil
GOLD_ACCENT = (220, 145, 0)              # Oltin sariq
RED_ACCENT = (235, 50, 60)               # Qizil

TEXT_DARK = (15, 23, 42)                 # Chuqur obsidian qora matn
TEXT_BODY = (51, 65, 85)                 # Slate grey asosiy matn
TEXT_MUTED = (100, 116, 139)             # Mayin kulrang izohlar
TEXT_DIM = (148, 163, 184)

LOGO_PATH = os.path.join(IMAGES_DIR, "brand_logo.jpg")


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    """Matnni piksel kengligi bo'yicha silliq o'raydi (shrift o'lchamidan qat'i nazar toshib ketmaydi)."""
    words = (text or "").split()
    lines: list[str] = []
    cur = ""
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


def _clean_text(text: str) -> str:
    """Fontlarda □ to'rtburchak chiqmasligi uchun barcha emojilarni tozalaydi."""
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
    if "INQIROZ" in cat_upper or "DRAMA" in cat_upper:
        return RED_ACCENT
    elif "RELIZ" in cat_upper or "MODEL" in cat_upper:
        return EMERALD_ACCENT
    elif "REYTING" in cat_upper or "TEZLIK" in cat_upper:
        return CYAN_ACCENT
    elif "MOLIYA" in cat_upper or "BOZOR" in cat_upper:
        return GOLD_ACCENT
    elif "VOSITA" in cat_upper:
        return (0, 150, 255)
    else:
        return PURPLE_ACCENT


def _create_iridescent_backdrop() -> Image.Image:
    """Logodagi kabi 3D kamalaksimon shisha yorug'lik effektlarini yaratadi."""
    img = Image.new("RGBA", (WIDTH, HEIGHT), (255, 255, 255, 255))
    draw = ImageDraw.Draw(img)

    # 1. Vertikal nafis oq-inju gradient
    for y in range(HEIGHT):
        ratio = y / HEIGHT
        r = int(BG_LIGHT_TOP[0] * (1 - ratio) + BG_LIGHT_BOTTOM[0] * ratio)
        g = int(BG_LIGHT_TOP[1] * (1 - ratio) + BG_LIGHT_BOTTOM[1] * ratio)
        b = int(BG_LIGHT_TOP[2] * (1 - ratio) + BG_LIGHT_BOTTOM[2] * ratio)
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b, 255))

    # 2. Iridescent Rainbow Chromatic Flares (Moviy, Pushti, Binafsha, Oltin)
    glow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glow)
    g_draw.ellipse([(40, 100), (620, 680)], fill=(0, 205, 255, 45))
    g_draw.ellipse([(WIDTH - 600, 420), (WIDTH - 20, 1050)], fill=(255, 105, 195, 38))
    g_draw.ellipse([(120, 750), (760, 1340)], fill=(160, 85, 255, 35))
    g_draw.ellipse([(WIDTH - 480, 120), (WIDTH - 40, 480)], fill=(255, 195, 60, 30))
    glow = glow.filter(ImageFilter.GaussianBlur(110))
    img.alpha_composite(glow)

    return img


def _draw_glass_card(
    base_img: Image.Image,
    bbox: tuple[int, int, int, int],
    radius: int = 24,
    fill_color: tuple[int, int, int, int] = GLASS_FILL,
    border_color: tuple[int, int, int, int] = GLASS_BORDER,
    border_width: int = 2,
    has_specular: bool = True,
    has_shadow: bool = True,
    fill: tuple[int, int, int, int] | None = None,
) -> None:
    """3D yumshoq soya va kristall chegarali shaffof shisha kartochka chizadi."""
    if fill is not None:
        fill_color = fill
    x0, y0, x1, y1 = bbox

    # 1. Mayin 3D soya (Blur)
    if has_shadow:
        shadow_layer = Image.new("RGBA", base_img.size, (0, 0, 0, 0))
        s_draw = ImageDraw.Draw(shadow_layer)
        s_draw.rounded_rectangle(
            [(x0 + 4, y0 + 10), (x1 + 4, y1 + 14)],
            radius=radius,
            fill=SHADOW_COLOR,
        )
        shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(16))
        base_img.alpha_composite(shadow_layer)

    # 2. Shisha korpus va ramka
    card_layer = Image.new("RGBA", base_img.size, (0, 0, 0, 0))
    c_draw = ImageDraw.Draw(card_layer)
    c_draw.rounded_rectangle(
        bbox,
        radius=radius,
        fill=fill_color,
        outline=border_color,
        width=border_width,
    )
    # 3. Yuqori qirradagi yaltiroq nur (Specular Highlight)
    if has_specular:
        c_draw.line(
            [(x0 + radius, y0 + 1), (x1 - radius, y0 + 1)],
            fill=(255, 255, 255, 230),
            width=2,
        )
    base_img.alpha_composite(card_layer)


def _draw_top_nav(
    base_img: Image.Image,
    draw: ImageDraw.ImageDraw,
    slide_num: int,
    total_slides: int,
    category: str,
) -> None:
    """Har bir slaydning yuqori brend va navigatsiya panelini chizadi."""
    cat_color = _get_category_color(category)
    clean_cat = _clean_text(category).lstrip("#").strip()
    if not clean_cat:
        clean_cat = "AI YANGILIKLARI"

    # Chap: Rasmiy brend logotipi kapsulasi
    logo_w = 260
    _draw_glass_card(base_img, (60, 48, 60 + logo_w, 112), radius=16, border_width=1)

    if os.path.exists(LOGO_PATH):
        try:
            with Image.open(LOGO_PATH) as raw_logo:
                logo_img = raw_logo.convert("RGBA").resize((48, 48), Image.Resampling.LANCZOS)
            base_img.paste(logo_img, (72, 56), logo_img)
        except Exception as e:
            logger.debug(f"Logo yuklashda ogohlantirish: {e}")

    font_nick = get_font(26)
    draw.text((130, 68), "@aihabaruz", fill=TEXT_DARK, font=font_nick)

    # O'rta/O'ng: Kategoriya nishoni
    font_badge = get_font(22)
    badge_label = f" {clean_cat} "
    bbox = draw.textbbox((0, 0), badge_label, font=font_badge)
    badge_w = (bbox[2] - bbox[0]) + 40
    badge_x = WIDTH - 60 - 95 - badge_w - 15

    _draw_glass_card(base_img, (badge_x, 48, badge_x + badge_w, 112), radius=16, border_color=cat_color + (200,), border_width=1)
    draw.ellipse([(badge_x + 16, 75), (badge_x + 26, 85)], fill=cat_color)
    draw.text((badge_x + 34, 68), clean_cat, fill=cat_color, font=font_badge)

    # Eng o'ng: Slayd ko'rsatkichi (masalan: 1/4)
    nav_w = 95
    nav_x = WIDTH - 60 - nav_w
    _draw_glass_card(base_img, (nav_x, 48, nav_x + nav_w, 112), radius=16, border_width=1)
    font_nav = get_font(24)
    draw.text((nav_x + 28, 68), f"{slide_num}/{total_slides}", fill=TEXT_MUTED, font=font_nav)

    # Pastki qism: Brend imzosi va o'tish ko'rsatkichi
    draw.line([(60, HEIGHT - 90), (WIDTH - 60, HEIGHT - 90)], fill=(225, 233, 245), width=1)
    font_footer = get_font(24)
    draw.text((60, HEIGHT - 62), "instagram.com/aihabaruz   |   t.me/ainewssuz", fill=TEXT_MUTED, font=font_footer)

    if slide_num < total_slides:
        draw.text((WIDTH - 215, HEIGHT - 62), "Surib o'qing >>", fill=CYAN_ACCENT, font=font_footer)


def create_carousel_slides(
    title: str,
    summary: str,
    category: str,
    source: str,
    official_image_path: str | None = None,
    post_id: str = "post",
) -> list[str]:
    """Yangilikdan 4 ta Ultra-Premium White macOS Liquid Glass slaydlarini yaratadi."""
    slides_paths = []

    clean_title = _clean_text(title)
    clean_cat = _clean_text(category) or "AI YANGILIKLARI"
    clean_src = _clean_text(source) or "Rasmiy manba"
    clean_sum = _clean_text(summary)

    cat_color = _get_category_color(category)

    # ═════════════════════════════════════════════════════════════
    # ─── 1-SLAYD: MUQOVA (HERO COVER) ────────────────────────────
    # ═════════════════════════════════════════════════════════════
    img1 = _create_iridescent_backdrop()
    draw1 = ImageDraw.Draw(img1)
    _draw_top_nav(img1, draw1, 1, 4, clean_cat)

    target_w, target_h = 960, 520
    card_x = 60
    card_y = 145

    # 1. Asosiy surat (HECH QANDAY pastki ma'lumot kesilib qolmasligi uchun to'liq sig'diriladi + orqasi blur fon!)
    if official_image_path and os.path.exists(official_image_path):
        try:
            with Image.open(official_image_path) as raw_art:
                art_img = raw_art.convert("RGB")
            src_w, src_h = art_img.size

            # Orqa to'ldiruvchi yumshoq blur fon
            bg_scale = max(target_w / src_w, target_h / src_h)
            bg_im = art_img.resize((int(src_w * bg_scale) + 2, int(src_h * bg_scale) + 2), Image.Resampling.LANCZOS)
            bl = (bg_im.width - target_w) // 2
            bt = (bg_im.height - target_h) // 2
            framed = bg_im.crop((bl, bt, bl + target_w, bt + target_h)).filter(ImageFilter.GaussianBlur(18))

            # Asl suratni 100% kesmasdan markazga joylashtirish
            fit_scale = min(target_w / src_w, target_h / src_h)
            fw, fh = max(1, int(src_w * fit_scale)), max(1, int(src_h * fit_scale))
            fitted = art_img.resize((fw, fh), Image.Resampling.LANCZOS)
            framed.paste(fitted, ((target_w - fw) // 2, (target_h - fh) // 2))

            mask_art = Image.new("L", (target_w, target_h), 0)
            ImageDraw.Draw(mask_art).rounded_rectangle([(0, 0), (target_w, target_h)], radius=28, fill=255)

            _draw_glass_card(img1, (card_x, card_y, card_x + target_w, card_y + target_h), radius=28, border_width=2)
            img1.paste(framed, (card_x, card_y), mask_art)
            d_over = ImageDraw.Draw(img1)
            d_over.rounded_rectangle([(card_x, card_y), (card_x + target_w, card_y + target_h)], radius=28, outline=GLASS_BORDER, width=2)
            d_over.line([(card_x + 20, card_y + 1), (card_x + target_w - 20, card_y + 1)], fill=(255, 255, 255), width=2)
        except Exception as e:
            logger.warning(f"Muqova suratida xatolik: {e}")

    # 2. Sarlavha shisha kartasi
    text_card_y = card_y + target_h + 30
    text_card_h = 500
    _draw_glass_card(img1, (card_x, text_card_y, card_x + target_w, text_card_y + text_card_h), radius=28, border_width=2)

    # Chap vertikal moviy neon chiziq
    draw1.rounded_rectangle(
        [(card_x + 36, text_card_y + 40), (card_x + 44, text_card_y + 240)],
        radius=4,
        fill=cat_color,
    )

    # Sarlavha matni (piksel bo'yicha o'raladi — o'ng tarafdagi 3D Do'ppi-Bot bilan hech qachon to'qnashmaydi!)
    font_title = get_font(42)
    title_lines = _wrap_text(draw1, clean_title, font_title, max_w=640)[:4]
    for i, line in enumerate(title_lines):
        draw1.text((card_x + 70, text_card_y + 42 + (i * 62)), line, fill=TEXT_DARK, font=font_title)

    # Pastki metadata kapsulalari (matn uzunligiga qarab avtomatik kengayadi — hech qachon katakdan chiqmaydi!)
    meta_y = text_card_y + text_card_h - 85
    src_text = f"MANBA: {clean_src.upper()[:24]}"
    tag_text = "EKSKLYUZIV TAHLIL"
    max_row_w = target_w - 110
    f_size = 23
    while f_size > 16:
        font_src = get_font(f_size)
        w1 = int(draw1.textlength(src_text, font=font_src)) + 44
        w2 = int(draw1.textlength(tag_text, font=font_src)) + 44
        if w1 + 18 + w2 <= max_row_w:
            break
        f_size -= 1

    bx1 = card_x + 70
    draw1.rounded_rectangle([(bx1, meta_y), (bx1 + w1, meta_y + 52)], radius=14, fill=(240, 246, 255), outline=CYAN_ACCENT, width=2)
    draw1.text((bx1 + 22, meta_y + (52 - f_size) // 2 - 2), src_text, fill=CYAN_ACCENT, font=font_src)

    bx2 = bx1 + w1 + 18
    draw1.rounded_rectangle([(bx2, meta_y), (bx2 + w2, meta_y + 52)], radius=14, fill=(250, 245, 255), outline=PURPLE_ACCENT, width=2)
    draw1.text((bx2 + 22, meta_y + (52 - f_size) // 2 - 2), tag_text, fill=PURPLE_ACCENT, font=font_src)

    # 3D Silliq Milliy Do'ppi-Bot (Telegram asosiy surati va 1-slaydda sarlavhani ko'rsatib turadi!)
    render_3d_doppi_bot(
        img1,
        cx=898,
        cy=text_card_y + 92,
        t=0.25,
        scale=0.76,
        pose="point_left",
        tilt_deg=-5.0,
        draw_shadow=True,
    )

    path1 = os.path.join(IMAGES_DIR, f"{post_id}_slide_1.jpg")
    img1.convert("RGB").save(path1, "JPEG", quality=95)
    slides_paths.append(path1)

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean_sum) if s.strip()]
    if not sentences and clean_sum:
        sentences = [clean_sum]

    # ═════════════════════════════════════════════════════════════
    # ─── 2-SLAYD: ASOSIY VOQEA VA MOHIYAT ─────────────────────────
    # ═════════════════════════════════════════════════════════════
    img2 = _create_iridescent_backdrop()
    draw2 = ImageDraw.Draw(img2)
    _draw_top_nav(img2, draw2, 2, 4, clean_cat)

    # Sarlavha nishoni
    draw2.rounded_rectangle([(60, 145), (380, 205)], radius=14, fill=GLASS_FILL, outline=CYAN_ACCENT, width=1)
    draw2.ellipse([(85, 170), (95, 180)], fill=CYAN_ACCENT)
    draw2.text((110, 160), "ASOSIY VOQEA", fill=CYAN_ACCENT, font=get_font(28))

    # 1. Asosiy mazmun kartasi (Voqea tafsiloti)
    c1_y = 225
    c1_h = 560
    _draw_glass_card(img2, (60, c1_y, WIDTH - 60, c1_y + c1_h), radius=28, border_width=2)

    font_body = get_font(34)
    part1 = sentences[0] if sentences else clean_sum[:220]
    if len(sentences) >= 3:
        part1 = f"{sentences[0]} {sentences[1]}"

    p1_lines = _wrap_text(draw2, part1, font_body, WIDTH - 220)[:8]
    draw2.multiline_text((110, c1_y + 60), "\n".join(p1_lines), fill=TEXT_DARK, font=font_body, spacing=24)

    # 2. Pastki "Asosiy jihat" kartasi (umumiy AI shablon matn o'rniga haqiqiy fakt!)
    c2_y = c1_y + c1_h + 30
    c2_h = 360
    _draw_glass_card(img2, (60, c2_y, WIDTH - 60, c2_y + c2_h), radius=26, fill=(245, 249, 255, 245), border_color=CYAN_ACCENT + (200,), border_width=1)

    draw2.text((110, c2_y + 40), "MUHIM FAKT", fill=CYAN_ACCENT, font=get_font(30))
    if len(sentences) >= 2:
        p1_sub = sentences[1] if len(sentences) == 2 else sentences[2]
    else:
        p1_sub = f"{clean_src} ma'lumotiga ko'ra: {clean_title}"
    p1_sub_lines = _wrap_text(draw2, p1_sub, get_font(28), WIDTH - 220)[:4]
    draw2.multiline_text((110, c2_y + 100), "\n".join(p1_sub_lines), fill=TEXT_BODY, font=get_font(28), spacing=18)

    render_3d_doppi_bot(img2, cx=915, cy=186, t=0.4, scale=0.52, pose="point_left", tilt_deg=-4.0)

    path2 = os.path.join(IMAGES_DIR, f"{post_id}_slide_2.jpg")
    img2.convert("RGB").save(path2, "JPEG", quality=95)
    slides_paths.append(path2)

    # ═════════════════════════════════════════════════════════════
    # ─── 3-SLAYD: TAHLIL, KUCH VA REYTING ─────────────────────────
    # ═════════════════════════════════════════════════════════════
    img3 = _create_iridescent_backdrop()
    draw3 = ImageDraw.Draw(img3)
    _draw_top_nav(img3, draw3, 3, 4, clean_cat)

    draw3.rounded_rectangle([(60, 145), (420, 205)], radius=14, fill=GLASS_FILL, outline=PURPLE_ACCENT, width=1)
    draw3.ellipse([(85, 170), (95, 180)], fill=PURPLE_ACCENT)
    draw3.text((110, 160), "TAHLIL VA NATIJA", fill=PURPLE_ACCENT, font=get_font(28))

    # 1. Tahlil kartasi
    c3_h = 440
    _draw_glass_card(img3, (60, c1_y, WIDTH - 60, c1_y + c3_h), radius=28, border_width=2)

    draw3.text((110, c1_y + 40), "AMALIY TAFSILOTLAR", fill=PURPLE_ACCENT, font=get_font(28))

    if len(sentences) >= 4:
        part2 = " ".join(sentences[2:])
    elif len(sentences) >= 2:
        part2 = sentences[-1]
    else:
        part2 = clean_sum

    p2_lines = _wrap_text(draw3, part2, font_body, WIDTH - 220)[:4]
    draw3.multiline_text((110, c1_y + 92), "\n".join(p2_lines), fill=TEXT_DARK, font=font_body, spacing=18)

    # Qo'shimcha xususiyat kapsulalari
    chip_y = c1_y + 350
    draw3.rounded_rectangle([(110, chip_y), (480, chip_y + 48)], radius=12, fill=(245, 240, 255), outline=PURPLE_ACCENT, width=1)
    draw3.text((130, chip_y + 12), f"• MANBA: {clean_src.upper()[:16]}", fill=PURPLE_ACCENT, font=get_font(22))

    draw3.rounded_rectangle([(510, chip_y), (950, chip_y + 48)], radius=12, fill=(240, 248, 255), outline=CYAN_ACCENT, width=1)
    draw3.text((530, chip_y + 12), "• AMALIY QO'LLANISH", fill=CYAN_ACCENT, font=get_font(22))

    # 2. Qisqa xulosa kartasi (hech qanday shablon "resurslarni tejash" jumlasiz)
    quote_y = c1_y + c3_h + 30
    quote_h = 480
    _draw_glass_card(img3, (60, quote_y, WIDTH - 60, quote_y + quote_h), radius=26, fill=(250, 245, 255, 245), border_color=PURPLE_ACCENT + (200,), border_width=1)

    draw3.rounded_rectangle([(90, quote_y + 45), (96, quote_y + quote_h - 45)], radius=3, fill=PURPLE_ACCENT)
    draw3.text((125, quote_y + 45), "NIMA UCHUN MUHIM?", fill=PURPLE_ACCENT, font=get_font(28))

    quote_body = (
        sentences[-1]
        if len(sentences) >= 2 and sentences[-1] != part1
        else f"{clean_title}. To'liq havola va sinov natijalari keyingi slaydda."
    )
    q_lines = _wrap_text(draw3, quote_body, get_font(30), WIDTH - 260)[:5]
    draw3.multiline_text((125, quote_y + 110), "\n".join(q_lines), fill=TEXT_DARK, font=get_font(30), spacing=18)

    render_3d_doppi_bot(img3, cx=915, cy=188, t=0.6, scale=0.52, pose="brain", tilt_deg=3.0)

    path3 = os.path.join(IMAGES_DIR, f"{post_id}_slide_3.jpg")
    img3.convert("RGB").save(path3, "JPEG", quality=95)
    slides_paths.append(path3)

    # ═════════════════════════════════════════════════════════════
    # ─── 4-SLAYD: YAKUNIY XULOSA VA TELEGRAM KANALI ───────────────
    # ═════════════════════════════════════════════════════════════
    img4 = _create_iridescent_backdrop()
    draw4 = ImageDraw.Draw(img4)
    _draw_top_nav(img4, draw4, 4, 4, clean_cat)

    draw4.rounded_rectangle([(60, 145), (410, 205)], radius=14, fill=GLASS_FILL, outline=CYAN_ACCENT, width=1)
    draw4.ellipse([(85, 170), (95, 180)], fill=CYAN_ACCENT)
    draw4.text((110, 160), "YAKUNIY XULOSA", fill=CYAN_ACCENT, font=get_font(28))

    # 1. Qisqa aniq eslatma
    s4_y = 225
    s4_h = 360
    _draw_glass_card(img4, (60, s4_y, WIDTH - 60, s4_y + s4_h), radius=28, border_width=2)

    c4_text = f"{clean_title}\n\nAsl manba: {clean_src}. Sinovdan o'tgan AI vositalari va to'liq sharh Telegram kanalimizda."
    c4_lines = _wrap_text(draw4, c4_text, font_body, WIDTH - 220)[:5]
    draw4.multiline_text((110, s4_y + 56), "\n".join(c4_lines), fill=TEXT_DARK, font=font_body, spacing=20)

    # 2. VIP Telegram Kanal Kartasi (Apple Style Action Card)
    vip_y = s4_y + s4_h + 35
    vip_h = 560
    _draw_glass_card(img4, (60, vip_y, WIDTH - 60, vip_y + vip_h), radius=32, fill=(245, 249, 255, 250), border_color=CYAN_ACCENT + (220,), border_width=2)

    draw4.text((110, vip_y + 60), "TELEGRAM KANALIMIZ", fill=CYAN_ACCENT, font=get_font(44))

    desc_vip = "Har kuni yangi AI relizlar, ochiq kodli modellar va bepul havolalar birinchi bo'lib shu yerda chiqadi."
    vip_lines = _wrap_text(draw4, desc_vip, get_font(27), WIDTH - 360)[:4]
    draw4.multiline_text((110, vip_y + 140), "\n".join(vip_lines), fill=TEXT_BODY, font=get_font(27), spacing=14)

    render_3d_doppi_bot(img4, cx=896, cy=vip_y + 195, t=0.2, scale=0.66, pose="wave", draw_shadow=True)

    # Katta 3D Bosiladigan Tugma (matn markazlangan)
    btn_y = vip_y + 360
    btn_h = 110
    draw4.rounded_rectangle(
        [(110, btn_y + 6), (WIDTH - 110, btn_y + btn_h + 6)],
        radius=22,
        fill=(180, 210, 245),
    )
    draw4.rounded_rectangle(
        [(110, btn_y), (WIDTH - 110, btn_y + btn_h)],
        radius=22,
        fill=CYAN_ACCENT,
    )
    font_btn = get_font(40)
    btn_label = "Obuna bo'ling:  t.me/ainewssuz"
    btn_w = int(draw4.textlength(btn_label, font=font_btn))
    draw4.text(((WIDTH - btn_w) // 2, btn_y + 32), btn_label, fill=(255, 255, 255), font=font_btn)

    path4 = os.path.join(IMAGES_DIR, f"{post_id}_slide_4.jpg")
    img4.convert("RGB").save(path4, "JPEG", quality=95)
    slides_paths.append(path4)

    logger.info(f"🎨 Premium 3D White macOS Liquid Glass Karusel tayyor: {post_id}")
    return slides_paths


def create_telegram_card(
    title: str,
    category: str,
    source: str,
    official_image_path: str | None = None,
    post_id: str = "tg_post",
) -> str:
    """
    Telegram kanali (@ainewssuz) uchun ALOHIDA 1 ta toza, ma'noni ochib beruvchi
    muqova surati yaratadi (slayd raqami 1/4 va 'Surib o'qing' yozuvlarisiz!).
    """
    clean_title = _clean_text(title)
    clean_cat = _clean_text(category).lstrip("#").strip() or "AI YANGILIKLARI"
    clean_src = _clean_text(source) or "Rasmiy manba"
    cat_color = _get_category_color(category)

    img = _create_iridescent_backdrop()
    draw = ImageDraw.Draw(img)

    # 1. Yuqori navigatsiya paneli (Telegram uchun: @ainewssuz + kategoriya, 1/4 siz)
    logo_w = 270
    _draw_glass_card(img, (60, 48, 60 + logo_w, 112), radius=16, border_width=1)
    if os.path.exists(LOGO_PATH):
        try:
            with Image.open(LOGO_PATH) as raw_logo:
                logo_img = raw_logo.convert("RGBA").resize((48, 48), Image.Resampling.LANCZOS)
            img.paste(logo_img, (72, 56), logo_img)
        except Exception as e:
            logger.debug(f"Telegram card logo yuklashda ogohlantirish: {e}")
    draw.text((130, 68), "@ainewssuz", fill=TEXT_DARK, font=get_font(26))

    font_badge = get_font(22)
    badge_label = f" {clean_cat} "
    bbox = draw.textbbox((0, 0), badge_label, font=font_badge)
    badge_w = (bbox[2] - bbox[0]) + 40
    badge_x = WIDTH - 60 - badge_w
    _draw_glass_card(img, (badge_x, 48, badge_x + badge_w, 112), radius=16, border_color=cat_color + (200,), border_width=1)
    draw.ellipse([(badge_x + 16, 75), (badge_x + 26, 85)], fill=cat_color)
    draw.text((badge_x + 34, 68), clean_cat, fill=cat_color, font=font_badge)

    # 2. Asosiy surat (kesilmasdan 100% to'liq sig'diriladi + yumshoq blur fon)
    target_w, target_h = 960, 520
    card_x = 60
    card_y = 145
    if official_image_path and os.path.exists(official_image_path):
        try:
            with Image.open(official_image_path) as raw_art:
                art_img = raw_art.convert("RGB")
            src_w, src_h = art_img.size

            bg_scale = max(target_w / src_w, target_h / src_h)
            bg_im = art_img.resize((int(src_w * bg_scale) + 2, int(src_h * bg_scale) + 2), Image.Resampling.LANCZOS)
            bl = (bg_im.width - target_w) // 2
            bt = (bg_im.height - target_h) // 2
            framed = bg_im.crop((bl, bt, bl + target_w, bt + target_h)).filter(ImageFilter.GaussianBlur(18))

            fit_scale = min(target_w / src_w, target_h / src_h)
            fw, fh = max(1, int(src_w * fit_scale)), max(1, int(src_h * fit_scale))
            fitted = art_img.resize((fw, fh), Image.Resampling.LANCZOS)
            framed.paste(fitted, ((target_w - fw) // 2, (target_h - fh) // 2))

            mask_art = Image.new("L", (target_w, target_h), 0)
            ImageDraw.Draw(mask_art).rounded_rectangle([(0, 0), (target_w, target_h)], radius=28, fill=255)

            _draw_glass_card(img, (card_x, card_y, card_x + target_w, card_y + target_h), radius=28, border_width=2)
            img.paste(framed, (card_x, card_y), mask_art)
            d_over = ImageDraw.Draw(img)
            d_over.rounded_rectangle([(card_x, card_y), (card_x + target_w, card_y + target_h)], radius=28, outline=GLASS_BORDER, width=2)
            d_over.line([(card_x + 20, card_y + 1), (card_x + target_w - 20, card_y + 1)], fill=(255, 255, 255), width=2)
        except Exception as e:
            logger.warning(f"Telegram muqova suratida xatolik: {e}")

    # 3. Sarlavha shisha kartasi
    text_card_y = card_y + target_h + 30
    text_card_h = 500
    _draw_glass_card(img, (card_x, text_card_y, card_x + target_w, text_card_y + text_card_h), radius=28, border_width=2)

    draw.rounded_rectangle(
        [(card_x + 36, text_card_y + 40), (card_x + 44, text_card_y + 240)],
        radius=4,
        fill=cat_color,
    )

    font_title = get_font(42)
    title_lines = _wrap_text(draw, clean_title, font_title, max_w=640)[:4]
    for i, line in enumerate(title_lines):
        draw.text((card_x + 70, text_card_y + 42 + (i * 62)), line, fill=TEXT_DARK, font=font_title)

    # Pastki metadata kapsulalari (avtomatik o'lcham — katakdan chiqmaydi)
    meta_y = text_card_y + text_card_h - 85
    src_text = f"MANBA: {clean_src.upper()[:24]}"
    tag_text = "TO'LIQ MAQOLA PASTDA"
    max_row_w = target_w - 110
    f_size = 23
    while f_size > 16:
        font_src = get_font(f_size)
        w1 = int(draw.textlength(src_text, font=font_src)) + 44
        w2 = int(draw.textlength(tag_text, font=font_src)) + 44
        if w1 + 18 + w2 <= max_row_w:
            break
        f_size -= 1

    bx1 = card_x + 70
    draw.rounded_rectangle([(bx1, meta_y), (bx1 + w1, meta_y + 52)], radius=14, fill=(240, 246, 255), outline=CYAN_ACCENT, width=2)
    draw.text((bx1 + 22, meta_y + (52 - f_size) // 2 - 2), src_text, fill=CYAN_ACCENT, font=font_src)

    bx2 = bx1 + w1 + 18
    draw.rounded_rectangle([(bx2, meta_y), (bx2 + w2, meta_y + 52)], radius=14, fill=(250, 245, 255), outline=PURPLE_ACCENT, width=2)
    draw.text((bx2 + 22, meta_y + (52 - f_size) // 2 - 2), tag_text, fill=PURPLE_ACCENT, font=font_src)

    render_3d_doppi_bot(
        img,
        cx=898,
        cy=text_card_y + 92,
        t=0.25,
        scale=0.76,
        pose="point_left",
        tilt_deg=-5.0,
        draw_shadow=True,
    )

    # 4. Pastki panel ("Surib o'qing >>" o'rniga "Batafsil pastda o'qing")
    draw.line([(60, HEIGHT - 90), (WIDTH - 60, HEIGHT - 90)], fill=(225, 233, 245), width=1)
    font_footer = get_font(24)
    draw.text((60, HEIGHT - 62), "t.me/ainewssuz   |   instagram.com/aihabaruz", fill=TEXT_MUTED, font=font_footer)
    cta_right = "Batafsil pastda o'qing"
    cta_w = int(draw.textlength(cta_right, font=font_footer))
    draw.text((WIDTH - 60 - cta_w, HEIGHT - 62), cta_right, fill=CYAN_ACCENT, font=font_footer)

    out_path = os.path.join(IMAGES_DIR, f"{post_id}_telegram.jpg")
    img.convert("RGB").save(out_path, "JPEG", quality=95)
    logger.info(f"🎨 Telegram uchun alohida muqova surati tayyor: {out_path}")
    return out_path
