"""
Bir martalik test — sistemani sinash uchun.
Bitta yangilik olib, tarjima qilib, rasm yaratadi (post qilmaydi).
"""

import logging
from database import init_db
from news_collector import collect_all_news
from translator import translate_news
from image_generator import create_post_image, get_post_image

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)


def test_run():
    """Sistemani sinash — faqat bitta yangilik bilan."""
    logger.info("🧪 Test rejimi boshlandi...\n")

    # DB tayyorlash
    init_db()

    # 1. Yangiliklar yig'ish
    logger.info("📡 1-qadam: Yangiliklar yig'ilmoqda...")
    news = collect_all_news()

    if not news:
        logger.error("❌ Hech qanday yangilik topilmadi!")
        return

    logger.info(f"✅ {len(news)} ta yangilik topildi\n")

    # Birinchi yangilikni olish
    item = news[0]
    logger.info(f"📰 Tanlangan yangilik:")
    logger.info(f"   Sarlavha: {item['title']}")
    logger.info(f"   Manba:    {item['source']}")
    logger.info(f"   Havola:   {item['link']}")
    logger.info(f"   Xulosa:   {item['summary_en'][:200]}...\n")

    # 2. Tarjima
    logger.info("🌐 2-qadam: Tarjima qilinmoqda...")
    translation = translate_news(
        title=item["title"],
        summary_en=item["summary_en"],
        source=item["source"],
    )

    if translation:
        logger.info(f"✅ Tarjima natijasi:")
        logger.info(f"   Sarlavha: {translation['title_uz']}")
        logger.info(f"   Xulosa:   {translation['summary_uz']}")
        logger.info(f"   Teglar:   {translation['hashtags']}\n")

        # 3. Rasm olish (1-o'rinda maqoladagi asl surat, bo'lmasa yaratilgan rasm)
        logger.info("🎨 3-qadam: Rasm olinmoqda (rasmiy surat)...")
        image_path = get_post_image(
            title=translation["title_uz"],
            source=item["source"],
            link=item["link"],
            rss_image_url=item.get("image_url"),
        )
        logger.info(f"✅ Rasm tayyor: {image_path}\n")
    else:
        logger.error("❌ Tarjima muvaffaqiyatsiz bo'ldi\n")

    logger.info("=" * 50)
    logger.info("🧪 Test tugadi!")
    logger.info("   Rasm 'images/' papkasida saqlangan.")
    logger.info("   Hamma narsa ishlayotgan bo'lsa, 'python run.py' bilan botni ishga tushiring.")
    logger.info("=" * 50)


if __name__ == "__main__":
    test_run()
