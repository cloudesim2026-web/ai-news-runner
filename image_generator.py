"""
Rasm generatori — har bir yangilik uchun chiroyli post rasmi yaratadi.
Instagram va Telegram uchun 1080x1080 kvadrat rasm.
"""
from __future__ import annotations

import os
import logging
import textwrap
import hashlib
import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageDraw, ImageFont

from config import IMAGES_DIR

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
}

# Ranglar palitralari (har xil post uchun almashinadi)
COLOR_PALETTES = [
    {"bg": "#0F0F23", "accent": "#00D4FF", "text": "#FFFFFF", "subtitle": "#B0B0B0"},
    {"bg": "#1A0A2E", "accent": "#A855F7", "text": "#FFFFFF", "subtitle": "#C0C0C0"},
    {"bg": "#0A1628", "accent": "#3B82F6", "text": "#FFFFFF", "subtitle": "#94A3B8"},
    {"bg": "#14200A", "accent": "#22C55E", "text": "#FFFFFF", "subtitle": "#A3D977"},
    {"bg": "#200A0A", "accent": "#EF4444", "text": "#FFFFFF", "subtitle": "#FCA5A5"},
    {"bg": "#1E1B0F", "accent": "#F59E0B", "text": "#FFFFFF", "subtitle": "#FCD34D"},
]

# AI emoji rasmlari
AI_ICONS = ["🤖", "🧠", "💡", "⚡", "🚀", "🔬", "💻", "🌐"]


def get_font(size: int) -> ImageFont.FreeTypeFont:
    """Shrift oladi — tizim shriftlaridan foydalanadi."""
    font_paths = [
        # macOS
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/SFNSDisplay.ttf",
        "/Library/Fonts/Arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        # Linux
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        # Windows
        "C:/Windows/Fonts/arial.ttf",
    ]

    for path in font_paths:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue

    return ImageFont.load_default()


def create_post_image(
    title: str,
    source: str,
    index: int = 0,
    filename: str | None = None,
) -> str:
    """
    Yangilik uchun chiroyli post rasmi yaratadi.

    Args:
        title: Yangilik sarlavhasi (o'zbek tilida)
        source: Manba nomi
        index: Rang palitrasini tanlash uchun indeks
        filename: Fayl nomi (None bo'lsa avtomatik yaratiladi)

    Returns:
        Yaratilgan rasm fayl yo'li
    """
    # Rasm o'lchamlari
    width, height = 1080, 1080
    palette = COLOR_PALETTES[index % len(COLOR_PALETTES)]
    icon = AI_ICONS[index % len(AI_ICONS)]

    # Rasm yaratish
    img = Image.new("RGB", (width, height), palette["bg"])
    draw = ImageDraw.Draw(img)

    # ─── Fon dizayni ─────────────────────────────────────────
    # Gradient effekt (yuqoridan pastga)
    for y in range(height):
        alpha = int(30 * (y / height))
        r, g, b = _hex_to_rgb(palette["accent"])
        overlay_color = (
            min(r, alpha + _hex_to_rgb(palette["bg"])[0]),
            min(g, alpha + _hex_to_rgb(palette["bg"])[1]),
            min(b, alpha + _hex_to_rgb(palette["bg"])[2]),
        )
        draw.line([(0, y), (width, y)], fill=overlay_color)

    # Dekorativ chiziqlar
    accent_color = palette["accent"]
    draw.rectangle([(0, 0), (width, 6)], fill=accent_color)       # Yuqori chiziq
    draw.rectangle([(0, height - 6), (width, height)], fill=accent_color)  # Past chiziq
    draw.rectangle([(0, 0), (6, height)], fill=accent_color)      # Chap chiziq
    draw.rectangle([(width - 6, 0), (width, height)], fill=accent_color)  # O'ng chiziq

    # ─── Yuqori qism: Kanal nomi va icon ─────────────────────
    font_small = get_font(32)
    font_source = get_font(28)

    # AI icon katta
    font_icon = get_font(120)
    draw.text((width // 2 - 60, 80), icon, fill=accent_color, font=font_icon)

    # Kanal nomi
    channel_text = "AI YANGILIKLAR | t.me/ainewssuz"
    bbox = draw.textbbox((0, 0), channel_text, font=font_small)
    text_width = bbox[2] - bbox[0]
    draw.text(
        ((width - text_width) // 2, 230),
        channel_text,
        fill=accent_color,
        font=font_small,
    )

    # Ajratuvchi chiziq
    line_y = 280
    draw.line(
        [(100, line_y), (width - 100, line_y)],
        fill=accent_color,
        width=2,
    )

    # ─── Markaziy qism: Sarlavha ─────────────────────────────
    font_title = get_font(48)

    # Sarlavhani qatorlarga bo'lish
    # Latin harflari uchun wrapping
    wrapped_title = textwrap.fill(title, width=28)
    lines = wrapped_title.split("\n")[:5]  # Max 5 qator

    y_start = 340
    for i, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=font_title)
        text_width = bbox[2] - bbox[0]
        x = (width - text_width) // 2
        draw.text(
            (x, y_start + i * 70),
            line,
            fill=palette["text"],
            font=font_title,
        )

    # ─── Pastki qism: Manba va brending ──────────────────────
    # Manba
    source_text = f"📰 {source}"
    bbox = draw.textbbox((0, 0), source_text, font=font_source)
    text_width = bbox[2] - bbox[0]
    draw.text(
        ((width - text_width) // 2, height - 180),
        source_text,
        fill=palette["subtitle"],
        font=font_source,
    )

    # Ajratuvchi chiziq
    draw.line(
        [(200, height - 120), (width - 200, height - 120)],
        fill=accent_color,
        width=1,
    )

    # Brending
    brand_text = "t.me/ainewssuz"
    bbox = draw.textbbox((0, 0), brand_text, font=font_small)
    text_width = bbox[2] - bbox[0]
    draw.text(
        ((width - text_width) // 2, height - 90),
        brand_text,
        fill=accent_color,
        font=font_small,
    )

    # ─── Saqlash ─────────────────────────────────────────────
    if filename is None:
        safe_title = "".join(c if c.isalnum() else "_" for c in title[:30])
        filename = f"post_{safe_title}.png"

    filepath = os.path.join(IMAGES_DIR, filename)
    img.save(filepath, "PNG", quality=95)

    logger.info(f"🎨 Rasm yaratildi: {filepath}")
    return filepath


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Hex rangni RGB ga o'giradi."""
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))


def fetch_article_official_image(article_url: str, rss_image_url: str | None = None) -> str | None:
    """Maqolaning asl rasmiy suratini yuklab oladi."""
    img_url = rss_image_url

    # Agar RSS'da rasm bo'lmasa, maqola sahifasidagi og:image ni qidiramiz
    if not img_url and article_url:
        try:
            resp = requests.get(article_url, headers=HEADERS, timeout=10)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name": "twitter:image"})
                if og and og.get("content"):
                    img_url = og.get("content").strip()
        except Exception as e:
            logger.warning(f"og:image olishda xatolik: {e}")

    if not img_url or not img_url.startswith("http"):
        return None

    try:
        r = requests.get(img_url, headers=HEADERS, timeout=15)
        if r.status_code == 200 and len(r.content) > 5000:
            ext = ".jpg"
            if ".png" in img_url.lower():
                ext = ".png"
            elif ".webp" in img_url.lower():
                ext = ".webp"

            hashed = hashlib.md5(img_url.encode()).hexdigest()[:12]
            filepath = os.path.join(IMAGES_DIR, f"official_{hashed}{ext}")
            with open(filepath, "wb") as f:
                f.write(r.content)
            logger.info(f"📸 Maqolaning rasmiy surati yuklab olindi: {filepath}")
            return filepath
    except Exception as e:
        logger.warning(f"Rasmiy suratni yuklab olishda xatolik: {e}")

    return None


def generate_ai_flux_image(title: str, source: str) -> str | None:
    """Hugging Face (FLUX.1-schnell, SDXL-Lightning, Playground v2.5) orqali 3D Liquid Glass surat generatsiya qiladi."""
    from hf_ai_engine import generate_hf_image
    return generate_hf_image(title, source)


def get_post_image(
    title: str,
    source: str,
    link: str,
    rss_image_url: str | None = None,
    index: int = 0,
) -> str | None:
    """
    1-o'rinda maqolaning asl rasmiy suratini oladi.
    2-o'rinda FLUX.1 AI modeli orqali 3D Liquid surat generatsiya qiladi.
    Matnli eski kartani qaytarmaydi (shunda muqova ustiga matn mingashib ketmaydi).
    """
    official_img = fetch_article_official_image(link, rss_image_url)
    if official_img and os.path.exists(official_img):
        return official_img

    flux_img = generate_ai_flux_image(title, source)
    if flux_img and os.path.exists(flux_img):
        return flux_img

    return None
