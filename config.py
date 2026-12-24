"""
Konfiguratsiya fayli — barcha sozlamalar shu yerda.
"""

import os
import certifi
from dotenv import load_dotenv

# Sertifikat yo'llarini tekshirish va to'g'rilash
for var in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
    val = os.environ.get(var)
    if val and not os.path.exists(val):
        if var == "SSL_CERT_FILE":
            os.environ[var] = certifi.where()
        else:
            del os.environ[var]

load_dotenv()

# ─── API kalitlari ────────────────────────────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
HF_TOKEN = os.getenv("HF_TOKEN", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHANNEL_ID = os.getenv("TELEGRAM_CHANNEL_ID", "")
INSTAGRAM_USERNAME = os.getenv("INSTAGRAM_USERNAME", "")
INSTAGRAM_PASSWORD = os.getenv("INSTAGRAM_PASSWORD", "")

# ─── Buffer API (Instagram uchun) ─────────────────────────────
BUFFER_API_TOKEN = os.getenv("BUFFER_API_TOKEN", "")
BUFFER_CHANNEL_ID = os.getenv("BUFFER_CHANNEL_ID", "")

# ─── Rejalashtirish ──────────────────────────────────────────
POST_INTERVAL_HOURS = int(os.getenv("POST_INTERVAL_HOURS", "2"))
MAX_POSTS_PER_DAY = int(os.getenv("MAX_POSTS_PER_DAY", "10"))

# ─── RSS manbalari ────────────────────────────────────────────
RSS_FEEDS = [
    # 🏢 Rasmiy laboratoriyalar va kompaniyalar
    {
        "name": "OpenAI Official",
        "url": "https://openai.com/news/rss.xml",
    },
    {
        "name": "Google DeepMind",
        "url": "https://deepmind.google/blog/rss.xml",
    },
    {
        "name": "Hugging Face (DeepSeek & Open AI)",
        "url": "https://huggingface.co/blog/feed.xml",
    },
    {
        "name": "Google AI Official",
        "url": "https://blog.google/technology/ai/rss/",
    },
    {
        "name": "NVIDIA AI Blog",
        "url": "https://blogs.nvidia.com/feed/",
    },
    {
        "name": "VentureBeat AI",
        "url": "https://venturebeat.com/category/ai/feed/",
    },
    {
        "name": "MarkTechPost AI",
        "url": "https://www.marktechpost.com/feed/",
    },
    {
        "name": "Hacker News Top AI",
        "url": "https://hnrss.org/newest?q=AI+OR+LLM+OR+OpenAI+OR+Gemini+OR+Claude+OR+DeepSeek&points=100",
    },
    {
        "name": "The Hacker News (AI & Cyber)",
        "url": "https://feeds.feedburner.com/TheHackersNews",
    },
    # 💰 Moliya, Bankrotlik va Investitsiyalar
    {
        "name": "TechCrunch Venture & Startups",
        "url": "https://techcrunch.com/category/startups/feed/",
    },
    {
        "name": "CNBC Tech & Markets",
        "url": "https://www.cnbc.com/id/19854910/device/rss/rss.html",
    },
    # 📡 Yetakchi texnologiya nashrlari
    {
        "name": "TechCrunch AI",
        "url": "https://techcrunch.com/category/artificial-intelligence/feed/",
    },
    {
        "name": "The Verge AI",
        "url": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
    },
    {
        "name": "Wired AI",
        "url": "https://www.wired.com/feed/tag/ai/latest/rss",
    },
    {
        "name": "MIT Technology Review",
        "url": "https://www.technologyreview.com/topic/artificial-intelligence/feed",
    },
    {
        "name": "Ars Technica AI",
        "url": "https://feeds.arstechnica.com/arstechnica/technology-lab",
    },
    {
        "name": "The Guardian AI",
        "url": "https://www.theguardian.com/technology/artificialintelligenceai/rss",
    },
    {
        "name": "AI News",
        "url": "https://www.artificialintelligence-news.com/feed/",
    },
]

# ─── Fayl yo'llari ────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
IMAGES_DIR = os.path.join(BASE_DIR, "images")
DB_PATH = os.path.join(DATA_DIR, "news.db")

# Papkalarni yaratish
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(IMAGES_DIR, exist_ok=True)

# ─── Post shabloni ────────────────────────────────────────────
TELEGRAM_POST_TEMPLATE = """{category_header}

<b>{title}</b>

{summary}

📰 Manba: {source}
🔗 <a href="{link}">Batafsil maqolani o'qish</a>

📱 Telegram: https://t.me/ainewssuz
📸 Instagram: https://instagram.com/aihabaruz
{hashtags}
"""

INSTAGRAM_CAPTION_TEMPLATE = """🤖 {title}

{summary}

📰 Manba: {source}

👉 Telegram kanalimiz: https://t.me/ainewssuz
📸 Rasmiy Instagram: https://instagram.com/aihabaruz

{hashtags}
"""
