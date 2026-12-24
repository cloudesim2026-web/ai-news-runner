"""
Scheduler — avtomatik rejalashtiruvchi.
Har X soatda yangiliklar yig'ib, tarjima qilib, post qiladi.
"""
from __future__ import annotations

import sys
import signal
import logging
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

from config import POST_INTERVAL_HOURS
from database import init_db
from main import process_and_post

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("data/bot.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


def graceful_shutdown(signum, frame):
    """Dasturni to'xtatish signalini ushlaydi."""
    logger.info("🛑 To'xtatish signali qabul qilindi. Yopilmoqda...")
    sys.exit(0)


def run_scheduler():
    """Asosiy scheduler — intervalda ishga tushadi."""
    # Ma'lumotlar bazasini tayyorlash
    init_db()

    logger.info("=" * 60)
    logger.info("🤖 AI Yangiliklar Bot ishga tushdi!")
    logger.info(f"⏰ Interval: har {POST_INTERVAL_HOURS} soatda")
    logger.info("=" * 60)

    # Signal handler
    signal.signal(signal.SIGINT, graceful_shutdown)
    signal.signal(signal.SIGTERM, graceful_shutdown)

    # Schedulerni sozlash (Asia/Tashkent vaqt mintaqasi)
    from zoneinfo import ZoneInfo
    tashkent_tz = ZoneInfo("Asia/Tashkent")
    scheduler = BlockingScheduler(timezone=tashkent_tz)

    # 1. Optimal kunlik vaqtlarda avtomatik post qilish:
    # 09:00, 12:30, 15:30, 18:30, 21:00 (O'zbekiston vaqti bo'yicha eng yuqori qamrov vaqtlari)
    posting_hours = [9, 12, 15, 18, 21]
    for h in posting_hours:
        minute = 30 if h in [12, 15, 18] else 0
        scheduler.add_job(
            process_and_post,
            trigger=CronTrigger(hour=h, minute=minute, timezone=tashkent_tz),
            id=f"post_{h}_{minute}",
            name=f"Post {h:02d}:{minute:02d}",
            max_instances=1,
            coalesce=True,
            misfire_grace_time=1800,
        )

    # 2. Shuningdek, har 3 soatda yangi dolzarb yangiliklarni tekshirib turish
    scheduler.add_job(
        process_and_post,
        trigger=IntervalTrigger(hours=3, timezone=tashkent_tz),
        id="interval_check",
        name="Doimiy Yangiliklar Tekshiruvi",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=1800,
    )

    # Birinchi ishga tushirish — darhol
    logger.info("🚀 Birinchi ishga tushirish...")
    process_and_post()

    logger.info("⏳ Keyingi postlar rejalashtirildi. Kutilmoqda...")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("🛑 Bot to'xtatildi")
        scheduler.shutdown()


if __name__ == "__main__":
    run_scheduler()
