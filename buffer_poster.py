"""
Buffer API orqali Instagram'ga post joylash.
GraphQL API dan foydalanadi.
Rasmlar: freeimage.host (iili.io) orqali hosting qilinadi (bepul, Telegram kanalga tegilmaydi).
Videolar: Telegram orqali shaxsiy xavfsiz chatda yuklanadi (kanalga xalaqit bermaydi).
"""
from __future__ import annotations

import os
import re
import json
import time
import base64
import shutil
import subprocess
import logging
import requests
from typing import Optional

from config import (
    BUFFER_API_TOKEN,
    BUFFER_CHANNEL_ID,
    TELEGRAM_BOT_TOKEN,
    DATA_DIR,
)
from database import mark_as_posted

logger = logging.getLogger(__name__)

BUFFER_GRAPHQL_URL = "https://api.buffer.com/graphql"
BUFFER_ORG_ID_DEFAULT = os.getenv("BUFFER_ORG_ID", "")
FREEIMAGE_API_KEY = os.getenv("FREEIMAGE_API_KEY", "6d207e02198a847aa98d0a2a901485a5")
USER_CHAT_ID = os.getenv("FOUNDER_CHAT_ID", "")  # Adminning shaxsiy chat ID'si (GitHub Secret'dan)
RECENT_BUFFER_FILE = os.path.join(DATA_DIR, "buffer_recent_posts.json")
DISCONNECT_ALERT_FILE = os.path.join(DATA_DIR, "buffer_disconnect_alert.json")
_CACHED_ORG_ID: Optional[str] = None


def _safe_json(resp: requests.Response) -> dict:
    """HTTP javobidan JSON ni xavfsiz o'qiydi (HTML/502 xatolarda yiqilmaydi)."""
    try:
        data = resp.json()
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def _check_channel_connected() -> bool:
    """
    Buffer kanalida Instagram ulanishi (OAuth) uzilib qolmaganini tekshiradi.
    Agar isDisconnected=True bo'lsa, asoschining shaxsiy Telegram'iga (12 soatda 1 marta)
    ogohlantirish yuboradi va yolg'on 'success' qaytarmaslik uchun False qaytaradi!
    """
    try:
        q = """
        query CheckChannel($cid: ChannelId!) {
          channel(input: {id: $cid}) {
            id
            name
            isDisconnected
          }
        }
        """
        resp = requests.post(
            BUFFER_GRAPHQL_URL,
            headers={
                "Authorization": f"Bearer {BUFFER_API_TOKEN}",
                "Content-Type": "application/json",
            },
            json={"query": q, "variables": {"cid": BUFFER_CHANNEL_ID}},
            timeout=15,
        )
        if resp.status_code == 200:
            ch = _safe_json(resp).get("data", {}).get("channel") or {}
            if ch.get("isDisconnected") is True:
                logger.error(
                    "❌ BUFFER KANAL UZILGAN (isDisconnected=True)! "
                    "publish.buffer.com/channels ga kirib @aihabaruz ni Refresh qiling!"
                )
                now_ts = int(time.time())
                last_alert = 0
                try:
                    if os.path.exists(DISCONNECT_ALERT_FILE):
                        with open(DISCONNECT_ALERT_FILE, "r", encoding="utf-8") as rf:
                            last_alert = int(json.load(rf).get("last_alert_ts", 0))
                except Exception as alert_read_err:
                    logger.debug(f"Disconnect alert faylini o'qishda ogohlantirish: {alert_read_err}")
                if TELEGRAM_BOT_TOKEN and USER_CHAT_ID and (now_ts - last_alert) > 43200:
                    try:
                        alert_txt = (
                            "⚠️ <b>DIQQAT: Instagram (@aihabaruz) avtorizatsiyasi Buffer'da yangilanishi kerak!</b>\n\n"
                            "Meta/Instagram xavfsizlik tokeni muddati tugagani sababli Buffer postlarni chiqara olmayapti.\n\n"
                            "👉 <b>10 soniyalik yechim:</b>\n"
                            "1. https://publish.buffer.com/channels sahifasini oching\n"
                            "2. <b>@aihabaruz</b> yonidagi <b>Refresh / Reconnect</b> tugmasini bosing!\n"
                            "3. Xohlasangiz Queue -> Sent/Failed ichidagi tayyor videolarda <b>Retry</b> bossangiz hammasi darhol chiqadi."
                        )
                        requests.post(
                            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                            data={"chat_id": USER_CHAT_ID, "text": alert_txt, "parse_mode": "HTML"},
                            timeout=15,
                        )
                        os.makedirs(DATA_DIR, exist_ok=True)
                        with open(DISCONNECT_ALERT_FILE, "w", encoding="utf-8") as wf:
                            json.dump({"last_alert_ts": now_ts}, wf)
                    except Exception as alert_send_err:
                        logger.warning(f"Disconnect Telegram xabari yuborilmadi: {alert_send_err}")
                return False
    except Exception as e:
        logger.warning(f"Buffer kanal holatini tekshirishda ogohlantirish: {e}")
    return True


def _caption_fingerprint(caption: str) -> str:
    """Captionning birinchi ma'noli satridan harf-raqamli unikal barmoq izi yasaydi."""
    if not caption:
        return ""
    for line in caption.strip().splitlines():
        cleaned = re.sub(r"[^\w]", "", line.lower(), flags=re.UNICODE)
        if len(cleaned) >= 8:
            return cleaned[:64]
    return re.sub(r"[^\w]", "", caption.lower(), flags=re.UNICODE)[:64]


def _get_buffer_org_id() -> str:
    global _CACHED_ORG_ID
    if _CACHED_ORG_ID:
        return _CACHED_ORG_ID
    try:
        resp = requests.post(
            BUFFER_GRAPHQL_URL,
            headers={
                "Authorization": f"Bearer {BUFFER_API_TOKEN}",
                "Content-Type": "application/json",
            },
            json={"query": "{ account { organizations { id } } }"},
            timeout=15,
        )
        if resp.status_code == 200:
            orgs = _safe_json(resp).get("data", {}).get("account", {}).get("organizations", [])
            if orgs and orgs[0].get("id"):
                _CACHED_ORG_ID = orgs[0]["id"]
                return _CACHED_ORG_ID
    except Exception as e:
        logger.debug(f"Buffer org_id olishda ogohlantirish: {e}")
    return BUFFER_ORG_ID_DEFAULT


def _is_duplicate_in_buffer(caption: str) -> bool:
    """
    Post yuborishdan OLDIN ham Buffer'dagi oxirgi 25 ta postni (status != 'error'),
    ham lokal kesh faylni tekshiradi. Bir xil post ikkinchi marta ketishini 100% bloklaydi!
    """
    fp = _caption_fingerprint(caption)
    if not fp:
        return False

    # 1. Lokal / Repo fayl keshi bo'yicha tekshirish
    try:
        if os.path.exists(RECENT_BUFFER_FILE):
            with open(RECENT_BUFFER_FILE, "r", encoding="utf-8") as rf:
                saved = json.load(rf)
            if fp in saved:
                logger.warning(f"🛑 DUBLIKAT BLOKLANDI (lokal jurnalda bor): {fp[:36]}...")
                return True
    except Exception as read_err:
        logger.debug(f"Buffer lokal jurnal o'qishda ogohlantirish: {read_err}")

    # 2. Buffer GraphQL serveridan oxirgi postlarni jonli tekshirish
    try:
        org_id = _get_buffer_org_id()
        q = """
        query CheckRecentPosts($input: PostsInput!) {
          posts(input: $input, first: 25) {
            edges {
              node {
                id
                status
                text
              }
            }
          }
        }
        """
        resp = requests.post(
            BUFFER_GRAPHQL_URL,
            headers={
                "Authorization": f"Bearer {BUFFER_API_TOKEN}",
                "Content-Type": "application/json",
            },
            json={
                "query": q,
                "variables": {
                    "input": {
                        "organizationId": org_id,
                        "filter": {"channelIds": [BUFFER_CHANNEL_ID]},
                    }
                },
            },
            timeout=20,
        )
        if resp.status_code == 200:
            edges = _safe_json(resp).get("data", {}).get("posts", {}).get("edges", [])
            for edge in edges:
                node = edge.get("node") or {}
                status = (node.get("status") or "").lower()
                if status == "error":
                    continue
                existing_fp = _caption_fingerprint(node.get("text") or "")
                if existing_fp and existing_fp == fp:
                    logger.warning(
                        f"🛑 DUBLIKAT BLOKLANDI (Buffer serverida allaqachon mavjud, ID={node.get('id')}, status={status})!"
                    )
                    _record_local_post(caption)
                    return True
    except Exception as e:
        logger.warning(f"Buffer dublikat tekshiruvida ogohlantirish: {e}")

    return False


def _record_local_post(caption: str) -> None:
    fp = _caption_fingerprint(caption)
    if not fp:
        return
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        saved: list[str] = []
        if os.path.exists(RECENT_BUFFER_FILE):
            with open(RECENT_BUFFER_FILE, "r", encoding="utf-8") as rf:
                saved = json.load(rf)
        if fp not in saved:
            saved.append(fp)
        with open(RECENT_BUFFER_FILE, "w", encoding="utf-8") as wf:
            json.dump(saved[-80:], wf, indent=2, ensure_ascii=False)
    except Exception as write_err:
        logger.debug(f"Buffer lokal jurnal yozishda ogohlantirish: {write_err}")


def _upload_image_to_freeimage(file_path: str) -> Optional[str]:
    """
    Rasmni freeimage.host (iili.io) orqali yuklaydi va to'g'ridan-to'g'ri URL qaytaradi.
    Telegram kanaliga tegilmaydi, kanal toza qoladi!
    """
    try:
        with open(file_path, "rb") as f:
            b64_data = base64.b64encode(f.read()).decode()

        resp = requests.post(
            "https://freeimage.host/api/1/upload",
            data={
                "key": FREEIMAGE_API_KEY,
                "action": "upload",
                "source": b64_data,
                "format": "json",
            },
            timeout=45,
        )

        if resp.status_code == 200:
            data = _safe_json(resp)
            image_url = data.get("image", {}).get("url")
            if image_url:
                logger.info(f"✅ Rasm xosting qilindi: {image_url}")
                return image_url
        logger.warning(f"freeimage yuklashda xatolik: {resp.status_code} - {resp.text[:200]}")
        return None

    except Exception as e:
        logger.error(f"Rasm hosting xatolik: {e}")
        return None


def _upload_video_to_telegram_private(file_path: str) -> tuple[Optional[str], Optional[int]]:
    """
    Videoni faqat adminning shaxsiy chatiga (kanalga emas!) 3 martalik retry+backoff bilan yuborib, URL oladi.
    Shu orqali jamoat kanali (@ainewssuz) toza qoladi va ConnectionResetError xatosi bartaraf etiladi.
    """
    if not TELEGRAM_BOT_TOKEN or not USER_CHAT_ID:
        logger.info("ℹ️ Telegram shaxsiy video xosting o'tkazildi (TELEGRAM_BOT_TOKEN yoki FOUNDER_CHAT_ID yo'q).")
        return None, None

    for attempt in range(3):
        try:
            with open(file_path, "rb") as f:
                resp = requests.post(
                    f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendVideo",
                    data={
                        "chat_id": USER_CHAT_ID,
                        "disable_notification": True,
                    },
                    files={"video": ("reel.mp4", f, "video/mp4")},
                    timeout=120,
                )

            data = _safe_json(resp)
            if resp.status_code != 200 or not data.get("ok"):
                logger.warning(f"Telegram video upload xatolik (urinish {attempt + 1}/3): {data or resp.status_code}")
                time.sleep(2 * (2 ** attempt))
                continue

            msg_id = data["result"]["message_id"]
            file_id = data["result"]["video"]["file_id"]

            resp2 = requests.get(
                f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getFile",
                params={"file_id": file_id},
                timeout=30,
            )
            file_data = _safe_json(resp2)

            if file_data.get("ok"):
                file_path_remote = file_data["result"]["file_path"]
                url = f"https://api.telegram.org/file/bot{TELEGRAM_BOT_TOKEN}/{file_path_remote}"
                return url, msg_id
            else:
                logger.warning(f"Telegram getFile video xatolik: {file_data}")
                return None, msg_id

        except Exception as e:
            logger.warning(f"Telegram video upload xatolik (urinish {attempt + 1}/3): {e}")
            if attempt < 2:
                time.sleep(2 * (2 ** attempt))

    return None, None


def _upload_video_to_gdrive(file_path: str) -> Optional[str]:
    """Nega TV uslubi: gdrive CLI mavjud bo'lsa Google Drive orqali 0-xato direct-download URL yaratadi."""
    gdrive_bin = shutil.which("gdrive")
    if not gdrive_bin:
        return None
    try:
        up = subprocess.run(
            [gdrive_bin, "mutate", "upload", file_path],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if up.returncode != 0:
            logger.warning(f"gdrive upload ogohlantirish: {(up.stderr or up.stdout)[:200]}")
            return None
        combined = f"{up.stdout}\n{up.stderr}"
        m = re.search(r"(?:id|ID)[\"':\s=]+([A-Za-z0-9_-]{20,})", combined)
        if not m:
            return None
        file_id = m.group(1)
        sh = subprocess.run(
            [gdrive_bin, "mutate", "share", file_id, "--type", "anyone", "--role", "reader"],
            capture_output=True,
            text=True,
            timeout=25,
        )
        if sh.returncode == 0:
            url = f"https://drive.google.com/uc?export=download&id={file_id}"
            logger.info(f"☁️ Google Drive Reels xosting tayyor: {url}")
            return url
    except Exception as e:
        logger.warning(f"gdrive video xosting ogohlantirish: {e}")
    return None


def _upload_video_to_litterbox(file_path: str) -> Optional[str]:
    """$0 zaxira xosting (24 soatlik to'g'ridan-to'g'ri HTTPS .mp4 — GitHub Actions uchun ham ishlaydi)."""
    try:
        with open(file_path, "rb") as f:
            resp = requests.post(
                "https://litterbox.catbox.moe/resources/internals/api.php",
                data={"reqtype": "fileupload", "time": "24h"},
                files={"fileToUpload": ("reel.mp4", f, "video/mp4")},
                timeout=120,
            )
        if resp.status_code == 200:
            url = (resp.text or "").strip()
            if url.startswith("https://"):
                logger.info(f"📦 Litterbox 24h Reels xosting tayyor: {url}")
                return url
    except Exception as e:
        logger.warning(f"Litterbox video xosting ogohlantirish: {e}")
    return None


def _upload_video_resilient(file_path: str) -> tuple[Optional[str], Optional[int]]:
    """3-bosqichli uzilmas Reels xosting kaskadi: Telegram (3x retry) -> Google Drive -> Litterbox 24h."""
    url, msg_id = _upload_video_to_telegram_private(file_path)
    if url:
        return url, msg_id

    logger.info("🔄 Telegram upload o'tmadi — Google Drive (Nega TV pipeline) sinab ko'rilmoqda...")
    gdrive_url = _upload_video_to_gdrive(file_path)
    if gdrive_url:
        return gdrive_url, None

    logger.info("🔄 Litterbox 24h ($0 HTTPS) zaxira xosting sinab ko'rilmoqda...")
    lb_url = _upload_video_to_litterbox(file_path)
    if lb_url:
        return lb_url, None

    return None, msg_id


def post_carousel_to_buffer(
    slides_paths: list[str],
    caption: str,
    link: str = "",
    mode: str = "shareNow",
) -> bool:
    """
    Instagram'ga 4 slaydli Karusel post joylaydi.
    Rasmlar to'g'ridan-to'g'ri bulutli hosting orqali ketadi.
    """
    if not BUFFER_API_TOKEN or not BUFFER_CHANNEL_ID:
        logger.error("❌ Buffer sozlamalari to'liq emas")
        return False

    if not _check_channel_connected():
        return False

    if _is_duplicate_in_buffer(caption):
        return True

    valid_paths = [p for p in slides_paths if p and os.path.exists(p)]
    if not valid_paths:
        logger.error("❌ Slayd fayllari topilmadi")
        return False

    logger.info(f"📤 {len(valid_paths)} ta slayd tashqi xostingga yuklanmoqda...")

    uploaded_urls = []
    for p in valid_paths:
        url = _upload_image_to_freeimage(p)
        if url:
            uploaded_urls.append(url)
        time.sleep(1)

    if not uploaded_urls:
        logger.error("❌ Slaydlar yuklanmadi")
        return False

    assets = [{"image": {"url": u}} for u in uploaded_urls]

    mutation = """
    mutation CreatePost($input: CreatePostInput!) {
      createPost(input: $input) {
        __typename
        ... on PostActionSuccess {
          post {
            id
            status
          }
        }
        ... on InvalidInputError { message }
        ... on LimitReachedError { message }
        ... on UnauthorizedError { message }
        ... on NotFoundError { message }
        ... on UnexpectedError { message }
        ... on RestProxyError { message }
      }
    }
    """

    variables = {
        "input": {
            "channelId": BUFFER_CHANNEL_ID,
            "text": caption,
            "assets": assets,
            "mode": mode,
            "schedulingType": "automatic",
            "needsApproval": False,
            "metadata": {
                "instagram": {
                    "type": "post",
                    "shouldShareToFeed": True,
                }
            },
        }
    }

    try:
        resp = requests.post(
            BUFFER_GRAPHQL_URL,
            headers={
                "Authorization": f"Bearer {BUFFER_API_TOKEN}",
                "Content-Type": "application/json",
            },
            json={"query": mutation, "variables": variables},
            timeout=60,
        )

        if resp.status_code != 200:
            logger.error(f"❌ Buffer API xatolik: {resp.status_code} - {resp.text[:400]}")
            return False

        data = _safe_json(resp).get("data", {}).get("createPost", {})
        typename = data.get("__typename")

        if typename == "PostActionSuccess":
            post_info = data.get("post", {})
            logger.info(
                f"🎉 Instagram Karusel muvaffaqiyatli post qilindi! "
                f"ID: {post_info.get('id')}, Status: {post_info.get('status')}"
            )
            _record_local_post(caption)
            if link:
                mark_as_posted(link, "instagram")
            return True
        else:
            err_msg = data.get("message", "Noma'lum xatolik")
            logger.error(f"❌ Buffer xatolik ({typename}): {err_msg}")
            return False

    except Exception as e:
        logger.error(f"❌ Buffer Karusel xatolik: {e}")
        return False


def post_reel_to_buffer(
    video_path: str,
    caption: str,
    link: str = "",
    mode: str = "shareNow",
    cover_path: str | None = None,
    share_to_feed: bool = False,
    post_story: bool = True,
) -> bool:
    """
    Instagram Reels — Buffer API orqali Reels video joylaydi.
    share_to_feed=False: video asosiy post panjarasiga tushmaydi, faqat Reels bo'limida turadi.
    cover_path: Reels uchun alohida muqova (obloshka) rasmi.
    """
    if not BUFFER_API_TOKEN or not BUFFER_CHANNEL_ID:
        logger.error("❌ Buffer sozlamalari to'liq emas")
        return False

    if not _check_channel_connected():
        return False

    if _is_duplicate_in_buffer(caption):
        return True

    if not video_path or not os.path.exists(video_path):
        logger.error(f"❌ Video fayli topilmadi: {video_path}")
        return False

    logger.info("📤 Reels video 3-bosqichli uzilmas xosting orqali tayyorlanmoqda...")
    video_url, msg_id = _upload_video_resilient(video_path)

    if not video_url:
        logger.error("❌ Reels video tayyorlanmadi")
        return False

    video_asset: dict = {
        "url": video_url,
        # Muqova videoning 0-ms kadriga joylangan, shuning uchun thumbnailOffset = 0
        "metadata": {"thumbnailOffset": 0},
    }

    mutation = """
    mutation CreatePost($input: CreatePostInput!) {
      createPost(input: $input) {
        __typename
        ... on PostActionSuccess {
          post {
            id
            status
          }
        }
        ... on InvalidInputError { message }
        ... on LimitReachedError { message }
        ... on UnauthorizedError { message }
        ... on NotFoundError { message }
        ... on UnexpectedError { message }
        ... on RestProxyError { message }
      }
    }
    """

    variables = {
        "input": {
            "channelId": BUFFER_CHANNEL_ID,
            "text": caption,
            "assets": [{"video": video_asset}],
            "mode": mode,
            "schedulingType": "automatic",
            "needsApproval": False,
            "metadata": {
                "instagram": {
                    "type": "reel",
                    "shouldShareToFeed": share_to_feed,
                }
            },
        }
    }

    try:
        resp = requests.post(
            BUFFER_GRAPHQL_URL,
            headers={
                "Authorization": f"Bearer {BUFFER_API_TOKEN}",
                "Content-Type": "application/json",
            },
            json={"query": mutation, "variables": variables},
            timeout=120,
        )

        if resp.status_code != 200:
            logger.error(f"❌ Buffer Reels API xatolik: {resp.status_code} - {resp.text[:400]}")
            return False

        data = _safe_json(resp).get("data", {}).get("createPost", {})
        typename = data.get("__typename")

        if typename == "PostActionSuccess":
            post_info = data.get("post", {})
            _record_local_post(caption)
            if link:
                mark_as_posted(link, "instagram")
            logger.info(
                f"🎉 Instagram Reels muvaffaqiyatli yuborildi (faqat Reels bo'limiga)! "
                f"ID: {post_info.get('id')}, Status: {post_info.get('status')}"
            )

            # ─── Shuningdek, avtomatik ravishda Instagram Story'ga ham joylash ───
            try:
                if not post_story:
                    return True
                first_line = (caption or "").strip().splitlines()[0].strip() if caption else ""
                story_text = first_line[:90] if first_line else "Yangi AI Reels chiqdi"
                story_variables = {
                    "input": {
                        "channelId": BUFFER_CHANNEL_ID,
                        "text": story_text,
                        "assets": [{"video": {"url": video_url}}],
                        "mode": mode,
                        "schedulingType": "automatic",
                        "needsApproval": False,
                        "metadata": {
                            "instagram": {
                                "type": "story",
                                "shouldShareToFeed": False,
                            }
                        },
                    }
                }
                resp_story = requests.post(
                    BUFFER_GRAPHQL_URL,
                    headers={
                        "Authorization": f"Bearer {BUFFER_API_TOKEN}",
                        "Content-Type": "application/json",
                    },
                    json={"query": mutation, "variables": story_variables},
                    timeout=60,
                )
                story_data = _safe_json(resp_story).get("data", {}).get("createPost", {})
                if resp_story.status_code == 200 and story_data.get("__typename") == "PostActionSuccess":
                    logger.info("🎉 Instagram Story ham avtomatik joylandi!")
                else:
                    logger.warning(f"Story joylash natijasi ({resp_story.status_code}): {story_data}")
            except Exception as e:
                logger.warning(f"Story joylashda xatolik: {e}")

            return True
        else:
            err_msg = data.get("message", "Noma'lum xatolik")
            logger.error(f"❌ Buffer Reels xatolik ({typename}): {err_msg}")
            return False

    except Exception as e:
        logger.error(f"❌ Buffer Reels xatolik: {e}")
        return False

    finally:
        if msg_id and mode == "shareNow" and USER_CHAT_ID:
            time.sleep(25)
            try:
                requests.post(
                    f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/deleteMessage",
                    data={"chat_id": USER_CHAT_ID, "message_id": msg_id},
                    timeout=10,
                )
            except Exception as del_err:
                logger.debug(f"Vaqtinchalik Telegram video o'chirishda ogohlantirish: {del_err}")


def post_single_to_buffer(
    image_path: str,
    caption: str,
    link: str = "",
) -> bool:
    """Yakka rasm bilan post joylash."""
    if not image_path or not os.path.exists(image_path):
        logger.error(f"❌ Rasm fayli topilmadi: {image_path}")
        return False
    return post_carousel_to_buffer(
        slides_paths=[image_path],
        caption=caption,
        link=link,
    )
