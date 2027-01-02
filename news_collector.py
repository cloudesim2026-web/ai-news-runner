"""
Yangilik yig'uvchi — RSS feedlardan AI yangiliklarini oladi.
"""
from __future__ import annotations

import feedparser
import datetime
import logging
import requests
from typing import Optional
from bs4 import BeautifulSoup

from config import RSS_FEEDS
from database import is_already_posted

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
}


def clean_html(html_text: str) -> str:
    """HTML teglarini tozalaydi."""
    if not html_text:
        return ""
    soup = BeautifulSoup(html_text, "html.parser")
    return soup.get_text(separator=" ", strip=True)


def parse_date(entry) -> Optional[datetime.datetime]:
    """RSS entry'dan sanani ajratib oladi."""
    for attr in ("published_parsed", "updated_parsed"):
        parsed = getattr(entry, attr, None)
        if parsed:
            try:
                return datetime.datetime(*parsed[:6])
            except Exception:
                continue
    return None


def fetch_news_from_feed(feed_info: dict) -> list[dict]:
    """Bitta RSS feed'dan yangiliklarni oladi."""
    news_items = []
    name = feed_info["name"]
    url = feed_info["url"]

    try:
        logger.info(f"📡 {name} dan yangiliklar olinmoqda...")
        resp = requests.get(url, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            logger.warning(f"⚠️ {name}: HTTP {resp.status_code}")
            return []
        feed = feedparser.parse(resp.content)

        if not feed.entries:
            logger.warning(f"⚠️ {name}: feed ichida yangiliklar topilmadi")
            return []

        for entry in feed.entries[:10]:  # Har bir manbadan max 10 ta
            title = entry.get("title", "").strip()
            link = entry.get("link", "").strip()

            if not title or not link:
                continue

            # Dublikatni tekshirish
            if is_already_posted(link):
                continue

            # Tavsif/xulosa olish
            summary = ""
            if hasattr(entry, "summary"):
                summary = clean_html(entry.summary)
            elif hasattr(entry, "description"):
                summary = clean_html(entry.description)

            # Uzunlikni cheklash (Gemini uchun)
            if len(summary) > 2000:
                summary = summary[:2000] + "..."

            # Rasm URL olish
            image_url = ""
            if hasattr(entry, "media_content") and entry.media_content:
                image_url = entry.media_content[0].get("url", "")
            elif hasattr(entry, "media_thumbnail") and entry.media_thumbnail:
                image_url = entry.media_thumbnail[0].get("url", "")

            pub_date = parse_date(entry)

            news_items.append(
                {
                    "title": title,
                    "link": link,
                    "summary_en": summary,
                    "source": name,
                    "image_url": image_url,
                    "published_date": pub_date,
                }
            )

        logger.info(f"✅ {name}: {len(news_items)} ta yangi yangilik topildi")

    except Exception as e:
        logger.error(f"❌ {name} da xatolik: {e}")

    return news_items


# Yangi modellar, benchmarklar, tezlik va sifatga oid kalit so'zlar:
BOOST_KEYWORDS = [
    "model", "models", "release", "releases", "benchmark", "benchmarks", "launch",
    "deepseek", "claude", "gpt-", "gpt4", "gpt5", "gemini", "llama", "qwen", "mistral",
    "grok", "anthropic", "openai", "meta ai", "reasoning", "speed", "faster", "performance",
    "tokens", "accuracy", "coding", "coder", "agent", "agents", "swe-bench", "mmlu",
    "leaderboard", "arena", "beats", "comparison", "weights", "ranking", "rankings",
    "multimodal", "architecture", "breakthrough", "vision", "voice", "audio", "video",
    "elevenlabs", "sora", "veo", "higgsfield", "midjourney", "flux",
    "hack", "hacking", "hacker", "jailbreak", "zero-day", "exploit", "vulnerability",
    "cyber", "cybersecurity", "deception", "scheming", "escape", "rogue", "pentest",
    "open-source", "github", "free tool", "humanoid", "robotics",
    "discount", "promo", "free tier", "price drop", "cheaper", "subscription", "deal",
    "business profile", "local business", "small business", "revenue", "monetize", "earn",
    "handle", "username", "nickname", "marketplace", "new feature", "module", "plugin"
]

PENALTY_KEYWORDS = [
    "lawsuit", "sues", "sued", "suing", "court", "judge", "copyright", "antitrust",
    "legislation", "senate", "congress", "white house", "political", "politics", "ban",
    "banned", "illegal", "protest", "strike", "hearing", "fine", "fined",
    "election", "trump", "biden", "celebrity", "gossip", "nft", "memecoin",
    "podcast", "opinion:", "editorial:", "sponsored", "webinar", "hiring"
]

MIN_QUALITY_SCORE = 12


def score_news_item(item: dict) -> int:
    """Yangilikning texnologik dolzarbligi, yangi modellar va sifat/tezlik reytingini baholaydi."""
    score = 0
    title_lower = item.get("title", "").lower()
    summary_lower = item.get("summary_en", "").lower()

    # Rasmiy AI laboratoriyalariga yuqori ustunlik
    source = item.get("source", "").lower()
    if any(s in source for s in ["openai", "deepmind", "hugging face", "google ai", "nvidia"]):
        score += 25
    elif any(s in source for s in ["marktechpost", "venturebeat", "hacker news"]):
        score += 10

    # Modellar, relizlar, tezlik va sifatga oid kalit so'zlarga ball qo'shish
    for kw in BOOST_KEYWORDS:
        if kw in title_lower:
            score += 12
        elif kw in summary_lower:
            score += 4

    # Siyosat, sud, reklama va bekorchi mish-mishlarni qat'iy chetlatish
    for kw in PENALTY_KEYWORDS:
        if kw in title_lower:
            score -= 40
        elif kw in summary_lower:
            score -= 15

    return score


def collect_all_news() -> list[dict]:
    """
    Barcha RSS feedlardan yangiliklarni yig'adi.
    Bekorchi/past sifatli xabarlarni (score < MIN_QUALITY_SCORE) butunlay chiqarib tashlaydi!
    """
    all_news = []

    for feed_info in RSS_FEEDS:
        items = fetch_news_from_feed(feed_info)
        all_news.extend(items)

    # Qat'iy sifat filtri: faqat haqiqiy foydali AI xabarlari qoladi!
    filtered = [it for it in all_news if score_news_item(it) >= MIN_QUALITY_SCORE]
    dropped = len(all_news) - len(filtered)

    filtered.sort(
        key=lambda x: (
            score_news_item(x),
            x.get("published_date") or datetime.datetime.min,
        ),
        reverse=True,
    )

    logger.info(
        f"📊 Jami {len(all_news)} ta xabardan {len(filtered)} ta YUQORI SIFATLI AI yangiligi saralandi "
        f"({dropped} ta bekorchi/past balli xabar filtrlandi)"
    )
    return filtered
