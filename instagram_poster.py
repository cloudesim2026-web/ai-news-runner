"""
Instagram poster — Instagram'ga Karusel (Carousel) yoki rasm bilan post joylaydi.
instagrapi kutubxonasidan foydalanadi.
"""
from __future__ import annotations

import logging
import time
import os
from pathlib import Path
from instagrapi import Client as InstaClient
from instagrapi.exceptions import (
    LoginRequired,
    ChallengeRequired,
    TwoFactorRequired,
)

from config import INSTAGRAM_USERNAME, INSTAGRAM_PASSWORD, DATA_DIR
from database import mark_as_posted

logger = logging.getLogger(__name__)

INSTAGRAM_SESSIONID = os.getenv("INSTAGRAM_SESSIONID", "")
_insta_client: InstaClient | None = None
_session_file = os.path.join(DATA_DIR, "insta_session.json")


def _get_client() -> InstaClient | None:
    """Instagram clientni oladi yoki yangi login qiladi."""
    global _insta_client

    if _insta_client is not None:
        return _insta_client

    cl = InstaClient()
    cl.delay_range = [2, 5]
    cl.request_timeout = 30
    os.makedirs(DATA_DIR, exist_ok=True)

    # 1-usul: Tayyor sessionid orqali (eng xavfsiz va 2FA talab qilmaydigan usul)
    if INSTAGRAM_SESSIONID:
        try:
            cl.login_by_sessionid(INSTAGRAM_SESSIONID)
            cl.dump_settings(_session_file)
            _insta_client = cl
            logger.info("✅ Instagram: sessionid orqali muvaffaqiyatli ulandi!")
            return _insta_client
        except Exception as e:
            logger.warning(f"⚠️ sessionid orqali ulanishda xatolik: {e}")

    # 2-usul: Avval saqlangan sessiyani yuklash
    if os.path.exists(_session_file):
        try:
            cl.load_settings(_session_file)
            if INSTAGRAM_USERNAME and INSTAGRAM_PASSWORD:
                cl.login(INSTAGRAM_USERNAME, INSTAGRAM_PASSWORD)
            cl.get_timeline_feed()
            _insta_client = cl
            logger.info("✅ Instagram: saqlangan sessiya bilan ulandi")
            return _insta_client
        except Exception as e:
            logger.info(f"ℹ️ Saqlangan sessiya yangilanishi kerak: {e}")

    # 3-usul: Oddiy login va parol orqali
    if not INSTAGRAM_USERNAME or not INSTAGRAM_PASSWORD:
        logger.warning("⚠️ Instagram ma'lumotlari to'ldirilmagan, o'tkazib yuborilmoqda")
        return None

    try:
        # Patch encryption public keys if needed
        def patched_password_publickeys(self):
            resp = self.private.post("https://i.instagram.com/api/v1/launcher/sync/", timeout=30)
            raw_key_id = resp.headers.get("ig-set-password-encryption-key-id")
            publickey = resp.headers.get("ig-set-password-encryption-pub-key")
            if not raw_key_id or not publickey:
                raise RuntimeError("Instagram encryption public keys topilmadi")
            return int(raw_key_id), publickey

        InstaClient.password_publickeys = patched_password_publickeys

        cl = InstaClient()
        cl.delay_range = [2, 5]
        cl.request_timeout = 30
        cl.login(INSTAGRAM_USERNAME, INSTAGRAM_PASSWORD)
        cl.dump_settings(_session_file)
        _insta_client = cl
        logger.info("✅ Instagram: login muvaffaqiyatli")
        return _insta_client

    except TwoFactorRequired:
        logger.warning("⚠️ Instagram: 2FA (ikki bosqichli tekshiruv) talab qilinmoqda.")
        return None
    except ChallengeRequired:
        logger.warning("⚠️ Instagram: tasdiqlash kodi talab qilinmoqda.")
        return None
    except Exception as e:
        logger.error(f"❌ Instagram login xatolik: {e}")
        return None


def post_carousel_to_instagram(
    slides_paths: list[str],
    caption: str,
    link: str,
) -> bool:
    """
    Instagram'ga 4 slaydli Karusel post joylaydi.
    """
    global _insta_client
    cl = _get_client()
    if cl is None:
        return False

    try:
        paths = [Path(p) for p in slides_paths if p and os.path.exists(p)]
        if not paths:
            logger.error("❌ Karusel slayd fayllari topilmadi")
            return False

        logger.info(f"📤 Instagram'ga {len(paths)} ta slayddan iborat karusel yuklanmoqda...")
        media = cl.album_upload(paths, caption=caption)

        if media:
            mark_as_posted(link, "instagram")
            logger.info(f"✅ Instagram'ga karusel joylandi! ID: {getattr(media, 'id', '')}")
            time.sleep(30)
            return True
        return False

    except LoginRequired as e:
        logger.warning(f"⚠️ Instagram sessiyasi tugagan, qayta login kerak: {e}")
        _insta_client = None
        return False
    except Exception as e:
        logger.error(f"❌ Instagram karusel yuklashda xatolik: {e}")
        return False


def post_to_instagram(
    image_path: str,
    caption: str,
    link: str,
) -> bool:
    """Yagona rasm joylash (oddiy holatda)."""
    global _insta_client
    if not image_path or not os.path.exists(image_path):
        logger.error(f"❌ Instagram rasm fayli topilmadi: {image_path}")
        return False

    cl = _get_client()
    if cl is None:
        return False

    try:
        media = cl.photo_upload(image_path, caption)
        if media:
            mark_as_posted(link, "instagram")
            logger.info(f"✅ Instagram'ga post joylandi: {caption[:50]}...")
            time.sleep(30)
            return True
        return False
    except LoginRequired as e:
        logger.warning(f"⚠️ Instagram sessiyasi tugagan, qayta login kerak: {e}")
        _insta_client = None
        return False
    except Exception as e:
        logger.error(f"❌ Instagram rasm yuklashda xatolik: {e}")
        return False
