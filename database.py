"""
Ma'lumotlar bazasi — dublikatlarni oldini olish va statistika.
SQLite ishlatiladi (hech qanday server kerak emas).
"""

import sqlite3
import datetime
from config import DB_PATH


def get_connection():
    """SQLite ulanishini qaytaradi."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Jadvallarni yaratadi (agar mavjud bo'lmasa)."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS posted_news (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            link TEXT UNIQUE NOT NULL,
            source TEXT,
            summary_uz TEXT,
            posted_telegram INTEGER DEFAULT 0,
            posted_instagram INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            posted_at TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT UNIQUE NOT NULL,
            posts_count INTEGER DEFAULT 0
        )
    """)

    conn.commit()
    conn.close()


def is_already_posted(link: str) -> bool:
    """Yangilik allaqachon post qilinganmi tekshiradi."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM posted_news WHERE link = ?", (link,))
    result = cursor.fetchone()
    conn.close()
    return result is not None


def save_news(title: str, link: str, source: str, summary_uz: str):
    """Yangilikni bazaga saqlaydi."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """INSERT INTO posted_news (title, link, source, summary_uz)
               VALUES (?, ?, ?, ?)""",
            (title, link, source, summary_uz),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        pass  # Dublikat — o'tkazib yuboramiz
    finally:
        conn.close()


def mark_as_posted(link: str, platform: str):
    """Post qilinganligini belgilaydi."""
    conn = get_connection()
    cursor = conn.cursor()
    now = datetime.datetime.now().isoformat()

    if platform == "telegram":
        cursor.execute(
            "UPDATE posted_news SET posted_telegram = 1, posted_at = ? WHERE link = ?",
            (now, link),
        )
    elif platform == "instagram":
        cursor.execute(
            "UPDATE posted_news SET posted_instagram = 1, posted_at = ? WHERE link = ?",
            (now, link),
        )

    conn.commit()
    conn.close()


def get_today_post_count() -> int:
    """Bugungi postlar sonini qaytaradi."""
    conn = get_connection()
    cursor = conn.cursor()
    today = datetime.date.today().isoformat()
    cursor.execute(
        "SELECT COUNT(*) FROM posted_news WHERE DATE(posted_at) = ?", (today,)
    )
    count = cursor.fetchone()[0]
    conn.close()
    return count


def increment_daily_stats():
    """Kunlik statistikani yangilaydi."""
    conn = get_connection()
    cursor = conn.cursor()
    today = datetime.date.today().isoformat()

    cursor.execute(
        """INSERT INTO daily_stats (date, posts_count) VALUES (?, 1)
           ON CONFLICT(date) DO UPDATE SET posts_count = posts_count + 1""",
        (today,),
    )

    conn.commit()
    conn.close()
