"""
Tarjimon — Gemini API orqali ingliz tilidan o'zbek tiliga tarjima va Reels ssenariysi.
1 ta so'rovda tarjima + Reels ssenariysini oladi (API limitini 3x tejaydi) va
hech qachon tashqi xato/reklama matnini ssenariy sifatida o'tkazib yubormaydi.
"""
from __future__ import annotations

import re
import time
import logging
from google import genai
from config import GEMINI_API_KEY

logger = logging.getLogger(__name__)

client = genai.Client(api_key=GEMINI_API_KEY)
MODELS = [
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
]

_FORBIDDEN_PHRASES = (
    "api key",
    "reached its budget",
    "raise the key budget",
    "pollinations",
    "topping up the wallet",
    "quota exceeded",
    "resource_exhausted",
    "service unavailable",
    "rate limit",
)


def is_valid_script_text(text: str) -> bool:
    """Matn haqiqiy ssenariy/tarjima ekanini tekshiradi (tashqi API xato xabarlarini rad etadi)."""
    if not text or len(text.strip()) < 25:
        return False
    low = text.lower()
    for bad in _FORBIDDEN_PHRASES:
        if bad in low:
            return False
    return True


def _verbalize_symbols_uz(text: str) -> str:
    """Zaxira ssenariyda %, $ kabi belgilarni TTS to'g'ri o'qishi uchun so'zga aylantiradi."""
    out = text.replace("%", " foiz ").replace("$", " dollar ")
    out = re.sub(r"https?://\S+", "", out)
    out = re.sub(r"\s+", " ", out).strip()
    return out


def build_safe_uz_script(title_uz: str, summary_uz: str) -> str:
    """Har doim aynan shu yangilik mavzusiga 100% mos keladigan toza o'zbekcha ssenariy."""
    clean_t = _verbalize_symbols_uz(re.sub(r"[#*_`]", "", title_uz))
    clean_s = _verbalize_symbols_uz(re.sub(r"[#*_`•]", "", summary_uz))
    # Birinchi 2 ta gapni olamiz
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean_s) if s.strip()]
    body = " ".join(sents[:2]) if sents else clean_s[:220]
    return (
        f"{clean_t}! {body} "
        f"To'liq tahlil va foydali havolalar Telegram kanalimizda — sahifamizga obuna bo'ling!"
    )


def _call_gemini_with_fallback(prompt: str) -> str:
    """Faqat tasdiqlangan Gemini modellarini 2 bosqichli qayta urinish bilan chaqiradi."""
    last_err = None
    for attempt in range(2):
        for model_name in MODELS:
            try:
                response = client.models.generate_content(model=model_name, contents=prompt)
                if response and response.text:
                    txt = response.text.strip()
                    if is_valid_script_text(txt):
                        return txt
            except Exception as e:
                last_err = e
                logger.warning(f"⚠️ Model {model_name} xatolik berdi: {e}, zaxira modelga o'tilmoqda...")
                time.sleep(1.5)
        if attempt == 0:
            time.sleep(4)

    raise last_err or RuntimeError("Barcha Gemini modellari vaqtincha band")


def translate_news(title: str, summary_en: str, source: str) -> dict | None:
    """
    Yangilikni o'zbek tiliga tarjima qiladi VA aynan shu mavzuga mos Reels ssenariysini
    bitta so'rovda yaratadi.
    """
    prompt = f"""Sen professional AI tahlilchisi va texnologiya kanali bosh muharririsan.
Quyidagi ingliz tilidagi AI yangiligini o'zbek tiliga o'ta qiziqarli, lo'nda va professional qilib tahlil qilib ber.

QOIDALAR:
1. Quyidagi rubrikalardan ENG MOSINI tanla (mavzu Telegramda bosiladigan # heshteg bo'lsin):
   - 🚀 #YANGI_MODEL_VA_RELIZ (yangi modellar: OpenAI, DeepSeek, Claude, Gemini, Llama, Qwen, Grok, Mistral va h.k.)
   - ⚡️ #AI_REYTING_VA_TEZLIK (benchmarklar, qaysi AI kuchliroq, tezlik, kod yozish va vazifa bajarish sifati reytinglari)
   - 🛠 #FOYDALI_AI_VOSITASI (kundalik ish, dasturlash, dizayn, video, audio generatorlari va foydali bepul linklar)
   - 🔥 #AI_KIBER_VA_SIRLAR (AI'ning buzib kirish, jailbreak, kiberxavfsizlik, kutilmagan va hayratlanarli mustaqil harakatlari)
   - 🔬 #KELAJAK_VA_ILMFAN (sun'iy intellekt arxitekturasi, yutuqlar, robototexnika, ilmiy kashfiyotlar)
   - 💰 #MOLIYA_VA_BOZOR (AI bozori, startaplar, investitsiyalar)
   - 💥 #INQIROZ_VA_DRAMA (faqatgina favqulodda yirik global voqealar bo'lsa)

2. XULOSA TALABI:
   - Yangi model yoki vositaning kuchi, tezligi, raqobatchilardan ustunligi va amaliy foydasini 3-4 jumla bilan yoz.

3. SSENARIY TALABI (Reels diktori o'qiydigan VIRAL HOOK + MUHOKAMA matni, 48-64 so'z):
   - DIQQAT (1.5 SONIYALIK VIRAL HOOK): HECH QACHON kompaniya nomi bilan yoki zerikarli xabar uslubida boshlama ("OpenAI e'lon qildi...", "Bugungi yangilikda..." QAT'IYAN TAQIQLANADI!).
   - Birinchi gapda aynan SHU AI NIMA QILGANI va UNING KUCHI (aniq fakt, rekord yoki hayratlanarli natija) bilan tomoshabinni darhol to'xtatib qo'y!
   - 2 va 3-gaplarda bu AI ko'z oldingizda qanday real ishni qilib berishini va eski usuldan necha barobar ustunligini tasvirla.
   - Sof o'zbek adabiy tilida yoz; HECH QANDAY raqam (1, 2, 100%) yoki belgi (%, $) ishlatma — barcha sonlarni so'z bilan yoz ("uch soniyada", "yuz foiz", "o'n barobar").
   - Oxirini tomoshabinni MUHOKAMAGA tortadigan savol va chaqiruv bilan tugat: "Sizningcha bu foydalimi yoki xavfli? Fikringizni izohda yozing, tayyor havola Telegram kanalimizda — obuna bo'ling!"

4. ASOSCHINING SHAXSIY BIZNESLARI UCHUN FOYDALILIK FILTRI:
   Asoschining bizneslari:
   - A) O'zbekistonda o'yinchoq savdosi (Instagramda reklama yoqadi, Direct'dan yozgan mijozlarga 24/7 javob berish, mahsulot rasm/videosidan reklama kreativ yasash).
   - B) Butun dunyo sayyohlari uchun Online eSIM savdosi (ko'p tilli 24/7 mijozlarni qo'llab-quvvatlash, global sayohat/SEO kontent, sayt va to'lov avtomatizatsiyasi).
   - C) Ishlarni bepul, 24/7 davomiy va avtonom qilib beradigan ochiq/bepul AI vositalar yoki API'lar.
   Agar ushbu yangilikdagi model yoki vosita shu bizneslardan biriga HAQIQATAN AMALIY VA BEPUL (yoki xarajatsiz) foyda bersa, BIZNES_FOYDA: HA deb yoz va SHAXSIY_TAVSIYA qatorida aniq qaysi biznesga qanday ulashni 1-2 gapda yoz. Aks holda (oddiy siyosiy/korporativ xabar bo'lsa) BIZNES_FOYDA: YOQ deb yoz.

5. Format FAQAT quyidagicha bo'lsin:

RUBRIKA: [Tanlangan rubrika]
SARLAVHA: [Jozibador sarlavha]
XULOSA: [Qisqa va tahliliy xulosa]
SSENARIY: [Reels uchun diktor ssenariysi]
TEGLAR: [3-4 ta hashtag]
BIZNES_FOYDA: [HA yoki YOQ]
SHAXSIY_TAVSIYA: [Agar HA bo'lsa, asoschiga qisqa amaliy tavsiya]

YANGILIK:
Sarlavha: {title}
Manba: {source}
Matn: {summary_en}
"""

    try:
        text = _call_gemini_with_fallback(prompt)

        result = {
            "category_header": "🤖 #AI_YANGILIKLARI",
            "title_uz": "",
            "summary_uz": "",
            "reel_script_uz": "",
            "hashtags": "#AI #SuniyIntellekt #Texnologiya",
            "biznes_foyda": False,
            "shaxsiy_tavsiya": "",
        }

        current_key = None
        buffers: dict[str, list[str]] = {"summary_uz": [], "reel_script_uz": [], "shaxsiy_tavsiya": []}

        for raw_line in text.split("\n"):
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("RUBRIKA:"):
                current_key = None
                result["category_header"] = line.replace("RUBRIKA:", "").strip()
            elif line.startswith("SARLAVHA:"):
                current_key = None
                result["title_uz"] = line.replace("SARLAVHA:", "").strip()
            elif line.startswith("XULOSA:"):
                current_key = "summary_uz"
                first = line.replace("XULOSA:", "").strip()
                if first:
                    buffers["summary_uz"].append(first)
            elif line.startswith("SSENARIY:"):
                current_key = "reel_script_uz"
                first = line.replace("SSENARIY:", "").strip()
                if first:
                    buffers["reel_script_uz"].append(first)
            elif line.startswith("TEGLAR:"):
                current_key = None
                result["hashtags"] = line.replace("TEGLAR:", "").strip()
            elif line.startswith("BIZNES_FOYDA:"):
                current_key = None
                val = line.replace("BIZNES_FOYDA:", "").strip().upper()
                result["biznes_foyda"] = val.startswith("HA")
            elif line.startswith("SHAXSIY_TAVSIYA:"):
                current_key = "shaxsiy_tavsiya"
                first = line.replace("SHAXSIY_TAVSIYA:", "").strip()
                if first:
                    buffers["shaxsiy_tavsiya"].append(first)
            elif current_key in buffers:
                buffers[current_key].append(line)

        result["summary_uz"] = " ".join(buffers["summary_uz"]).strip()
        result["reel_script_uz"] = " ".join(buffers["reel_script_uz"]).strip()
        result["shaxsiy_tavsiya"] = " ".join(buffers["shaxsiy_tavsiya"]).strip()

        if not result["title_uz"] or not result["summary_uz"]:
            logger.error("❌ Tarjima maydonlari bo'sh qaytdi!")
            return None

        if not is_valid_script_text(result["reel_script_uz"]):
            result["reel_script_uz"] = build_safe_uz_script(result["title_uz"], result["summary_uz"])

        logger.info(f"✅ Tarjima va ssenariy tayyor: [{result['category_header']}] {result['title_uz'][:50]}...")
        return result

    except Exception as e:
        logger.error(f"❌ Tarjima xatoligi: {e}")
        return None


def generate_instagram_caption(title_uz: str, summary_uz: str, source: str, hashtags: str = "") -> str:
    """Instagram uchun toza, mavzuga 100% mos caption (ortiqcha API limit sarflamaydi)."""
    extra_tags = hashtags.strip() or "#AI #SuniyIntellekt #Texnologiya"
    return (
        f"⚡️ {title_uz}\n\n"
        f"{summary_uz}\n\n"
        f"📡 Manba: {source}\n"
        f"➕ Kunlik eng muhim AI yangiliklar uchun obuna bo'ling: https://instagram.com/aihabaruz\n"
        f"👉 To'liq tahlil va bepul AI vositalar Telegramda: https://t.me/ainewssuz\n\n"
        f"{extra_tags} #AIYangiliklar #SuniyIntellektUz #NeuralNetworks #TechUzbekistan #ViralReels"
    )


def generate_viral_reel_script(
    title_uz: str,
    summary_uz: str,
    source: str,
    pregenerated_script: str | None = None,
) -> str:
    """
    Reels uchun mavzuga 100% mos ssenariyni qaytaradi.
    Agar translate_news ichida tayyorlangan bo'lsa, o'shani ishlatadi.
    """
    if pregenerated_script and is_valid_script_text(pregenerated_script):
        return pregenerated_script

    prompt = f"""Quyidagi AI yangiligi asosida 45-55 so'zlik O'ZBEKCHA Reels diktor ssenariysini yoz.
QOIDALAR:
1. To'g'ridan-to'g'ri yangilikning eng qiziq fakti bilan boshla ("To'xtang!" deb boshlama).
2. Sof o'zbek adabiy tilida yoz, barcha sonlarni so'z bilan yoz (raqam va %, $ ishlatma).
3. Oxirini "To'liq tahlil Telegram kanalimizda — sahifamizga obuna bo'ling!" deb tugat.
4. FAQAT o'qiladigan ssenariy matnini qaytar.

Yangilik: {title_uz}
Tafsilot: {summary_uz}
Manba: {source}
"""
    try:
        out = _call_gemini_with_fallback(prompt)
        if is_valid_script_text(out):
            return out
    except Exception as e:
        logger.warning(f"Viral script Gemini xatolik, xavfsiz mavzu ssenariysi ishlatiladi: {e}")

    return build_safe_uz_script(title_uz, summary_uz)
