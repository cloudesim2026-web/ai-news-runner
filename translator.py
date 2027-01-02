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
from google.genai import types
from config import GEMINI_API_KEY

logger = logging.getLogger(__name__)

_client = None
MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
    "gemini-3.5-flash",
    "gemini-3.8-flash",
]


def _get_client() -> genai.Client:
    """Gemini mijozini kerak bo'lgandagina (45s timeout bilan) yaratadi."""
    global _client
    if _client is None:
        if not GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY o'rnatilmagan")
        _client = genai.Client(
            api_key=GEMINI_API_KEY,
            http_options=types.HttpOptions(timeout=45000),
        )
    return _client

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


_AI_CLICHE_STARTS = re.compile(
    r"^(?:"
    r"bugungi kunda(?:\s+sun['ʼ`]iy\s+intellekt(?:\s+sohasida|\s+olamida)?)?|"
    r"so['ʼ`]nggi\s+(?:yillarda|paytlarda|vaqtlarda)|"
    r"shuni\s+ta['ʼ`]kidlash\s+(?:kerakki|joizki|lozimki)|"
    r"xulosa\s+qilib\s+aytganda|"
    r"barchamizga\s+ma['ʼ`]lumki|"
    r"hech\s+kimga\s+sir\s+emaski|"
    r"sun['ʼ`]iy\s+intellekt\s+olamida|"
    r"tasavvur\s+qiling[,:]?"
    r")[,:\s—–-]+",
    flags=re.IGNORECASE,
)


def clean_ai_tells_uz(text: str) -> str:
    """Matn boshidagi sun'iy AI shablon iboralarni va ortiqcha shablon bezaklarni tozalaydi."""
    if not text:
        return ""
    cleaned = text.strip()
    for _ in range(2):
        updated = _AI_CLICHE_STARTS.sub("", cleaned).strip()
        if updated == cleaned:
            break
        cleaned = updated
    if cleaned and cleaned[0].islower():
        cleaned = cleaned[0].upper() + cleaned[1:]
    # Qisqa matnlarda bo'sh reklama chiziqchalarini yumshatish
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned


def _truncate_words(text: str, max_chars: int = 180) -> str:
    """Matnni hech qachon so'z o'rtasidan kesmasdan qisqartiradi."""
    text = (text or "").strip()
    if len(text) <= max_chars:
        return text
    cut = text[: max_chars - 1].rsplit(" ", 1)[0].rstrip(",;:-—")
    if not cut:
        cut = text[: max_chars - 1]
    return f"{cut}..."


def _call_gemini_with_fallback(prompt: str) -> str:
    """Faqat tasdiqlangan Gemini modellarini 2 bosqichli qayta urinish bilan chaqiradi."""
    client = _get_client()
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


_FIELD_LINE_RE = re.compile(
    r"^(?:[\*#\-•`>\s]*)(RUBRIKA|SARLAVHA|MUQOVA|XULOSA|SSENARIY|TEGLAR|BIZNES_FOYDA|SHAXSIY_TAVSIYA)"
    r"(?:[\*`]*)\s*[:：]\s*(?:[\*`]*)\s*(.*)$",
    flags=re.IGNORECASE,
)


def _strip_md_wrapper(val: str) -> str:
    """Qiymat bosh/oxiridagi tasodifiy Markdown bold/code belgilarini tozalaydi."""
    v = (val or "").strip()
    v = re.sub(r"^[\*`\s]+|[\*`\s]+$", "", v).strip()
    return v


def _parse_translation_response(text: str) -> dict | None:
    """Gemini javobidan barcha maydonlarni Markdown bezaklariga chidamli tarzda ajratib oladi."""
    result = {
        "category_header": "🤖 #AI_YANGILIKLARI",
        "title_uz": "",
        "cover_text_uz": "",
        "summary_uz": "",
        "reel_script_uz": "",
        "hashtags": "#AI #SuniyIntellekt #Texnologiya",
        "biznes_foyda": False,
        "shaxsiy_tavsiya": "",
    }

    current_key = None
    buffers: dict[str, list[str]] = {"summary_uz": [], "reel_script_uz": [], "shaxsiy_tavsiya": []}

    for raw_line in (text or "").split("\n"):
        line = raw_line.strip()
        if not line:
            continue
        m = _FIELD_LINE_RE.match(line)
        if m:
            field = m.group(1).upper()
            val = _strip_md_wrapper(m.group(2))
            if field == "RUBRIKA":
                current_key = None
                if val:
                    result["category_header"] = val
            elif field == "SARLAVHA":
                current_key = None
                if val:
                    result["title_uz"] = val
            elif field == "MUQOVA":
                current_key = None
                if val:
                    result["cover_text_uz"] = val.upper()
            elif field == "XULOSA":
                current_key = "summary_uz"
                if val:
                    buffers["summary_uz"].append(val)
            elif field == "SSENARIY":
                current_key = "reel_script_uz"
                if val:
                    buffers["reel_script_uz"].append(val)
            elif field == "TEGLAR":
                current_key = None
                if val:
                    result["hashtags"] = val
            elif field == "BIZNES_FOYDA":
                current_key = None
                result["biznes_foyda"] = val.upper().startswith("HA")
            elif field == "SHAXSIY_TAVSIYA":
                current_key = "shaxsiy_tavsiya"
                if val:
                    buffers["shaxsiy_tavsiya"].append(val)
        elif current_key in buffers:
            buffers[current_key].append(_strip_md_wrapper(line))

    result["title_uz"] = clean_ai_tells_uz(result["title_uz"])
    result["summary_uz"] = clean_ai_tells_uz(" ".join(buffers["summary_uz"]).strip())
    result["reel_script_uz"] = clean_ai_tells_uz(" ".join(buffers["reel_script_uz"]).strip())
    result["shaxsiy_tavsiya"] = " ".join(buffers["shaxsiy_tavsiya"]).strip()

    if not result["title_uz"] or not result["summary_uz"]:
        return None

    if not is_valid_script_text(result["reel_script_uz"]):
        result["reel_script_uz"] = build_safe_uz_script(result["title_uz"], result["summary_uz"])

    return result


def translate_news(title: str, summary_en: str, source: str) -> dict | None:
    """
    Yangilikni o'zbek tiliga tarjima qiladi VA aynan shu mavzuga mos Reels ssenariysini
    bitta so'rovda yaratadi. Agar 1-model bo'sh/noto'g'ri format qaytarsa, avtomatik zaxira modellarga o'tadi.
    """
    prompt = f"""Sen tajribali texnologiya jurnalisti va kontent-direktorsan.
Quyidagi ingliz tilidagi AI yangiligini o'zbek tiliga jonli, aniq faktlarga tayangan va tabiiy tilda yozib ber.

QOIDALAR:
1. Quyidagi rubrikalardan ENG MOSINI tanla (mavzu Telegramda bosiladigan # heshteg bo'lsin):
   - 🚀 #YANGI_MODEL_VA_RELIZ (yangi modellar: OpenAI, DeepSeek, Claude, Gemini, Llama, Qwen, Grok, Mistral va h.k.)
   - ⚡️ #AI_REYTING_VA_TEZLIK (benchmarklar, qaysi AI kuchliroq, tezlik, kod yozish va vazifa bajarish sifati reytinglari)
   - 🛠 #FOYDALI_AI_VOSITASI (kundalik ish, dasturlash, dizayn, video, audio generatorlari va foydali bepul linklar)
   - 🔥 #AI_KIBER_VA_SIRLAR (AI'ning buzib kirish, jailbreak, kiberxavfsizlik, kutilmagan va hayratlanarli mustaqil harakatlari)
   - 🔬 #KELAJAK_VA_ILMFAN (sun'iy intellekt arxitekturasi, yutuqlar, robototexnika, ilmiy kashfiyotlar)
   - 💰 #MOLIYA_VA_BOZOR (AI bozori, startaplar, investitsiyalar)
   - 💥 #INQIROZ_VA_DRAMA (faqatgina favqulodda yirik global voqealar bo'lsa)

2. INSONIY YOZUV VA COPYWRITING STANDARTI (QAT'IY MAJBURIY!):
   - "AI HIDI"NI YO'QOT: Quyidagi shablon gaplarni HECH QACHON yozma:
     * "Bugungi kunda sun'iy intellekt...", "So'nggi yillarda...", "Sun'iy intellekt olamida..."
     * "Shuni ta'kidlash kerakki...", "Xulosa qilib aytganda...", "Barchamizga ma'lumki...", "Hech kimga sir emaski..."
     * "Bu shunchaki X emas, balki Y", "X emas, Y" sun'iy qarama-qarshiliklari
     * "Inqilobiy / mislsiz / yangi davr boshlandi / o'yin qoidalarini o'zgartirdi" kabi bo'sh maqtovlar
   - FAQAT MANBADA BOR FAKTLARNI YOZ: O'ylab topilgan raqam, narx yoki test natijasi qo'shma. Manbadagi aniq son, model nomi va amaliy natijani birinchi qatorga olib chiq.
   - SARLAVHA: Qisqa, aniq, tire (—) va qo'shaloq "?!" belgisiz. Bir qarashda nima o'zgarganini ko'rsatsin.
   - XULOSA (3-4 gap): Birinchi gapda asosiy fakt yoki natijani ayt. Qisqa va uzun gaplarni aralashtirib, o'zbek o'quvchisiga do'stona tushuntirayotgan mutaxassis ohangida yoz.

3. SSENARIY TALABI (Reels diktori o'qiydigan VIRAL HOOK + MUHOKAMA matni, 45-62 so'z):
   - 3 SONIYALIK KUCHLI HOOK: Kompaniyani maqtash yoki "Bugungi yangilikda...", "To'xtang!" kabi shablonlar bilan BOSHLAMA.
   - Birinchi jumlada aynan shu AI qanday aniq natija berganini (masalan, qancha vaqt/pul tejashi yoki qaysi rekordni yangilaganini) ayt!
   - 2 va 3-gaplarda amalda nima qilishini va avvalgi usuldan aniq farqini tushuntir.
   - Sof o'zbek tilida yoz; HECH QANDAY raqam (1, 2, 100%) yoki belgi (%, $) ishlatma — barcha sonlarni so'z bilan yoz ("uch soniyada", "yuz foiz", "o'n barobar").
   - Oxirini aniq bir savol bilan tugat: "Siz buni ishingizda sinab ko'rarmidingiz? Fikringizni izohda yozing, tayyor havola Telegram kanalimizda."

4. ASOSCHINING SHAXSIY BIZNESLARI UCHUN FOYDALILIK FILTRI:
   Asoschining bizneslari:
   - A) O'zbekistonda o'yinchoq savdosi (Instagramda reklama yoqadi, Direct'dan yozgan mijozlarga 24/7 javob berish, mahsulot rasm/videosidan reklama kreativ yasash).
   - B) Butun dunyo sayyohlari uchun Online eSIM savdosi (ko'p tilli 24/7 mijozlarni qo'llab-quvvatlash, global sayohat/SEO kontent, sayt va to'lov avtomatizatsiyasi).
   - C) Ishlarni bepul, 24/7 davomiy va avtonom qilib beradigan ochiq/bepul AI vositalar yoki API'lar.
   Agar ushbu yangilikdagi model yoki vosita shu bizneslardan biriga HAQIQATAN AMALIY VA BEPUL (yoki xarajatsiz) foyda bersa, BIZNES_FOYDA: HA deb yoz va SHAXSIY_TAVSIYA qatorida aniq qaysi biznesga qanday ulashni 1-2 gapda yoz. Aks holda BIZNES_FOYDA: YOQ deb yoz.

5. Format FAQAT quyidagicha bo'lsin (Markdown ** yulduzchalarsiz!):

RUBRIKA: [Tanlangan rubrika]
SARLAVHA: [Hook bilan boshlanuvchi aniq sarlavha]
MUQOVA: [Reels muqovasi uchun 3-5 so'zlik tugallangan qisqa KATTA HARFLI sarlavha, max 30 belgi, gap o'rtasidan uzilmasin]
XULOSA: [Faktga tayangan tabiiy o'zbekcha tahlil]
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
        client = _get_client()
        for attempt in range(2):
            for model_name in MODELS:
                try:
                    response = client.models.generate_content(model=model_name, contents=prompt)
                    raw_txt = (response.text or "").strip() if response and response.text else ""
                    if not is_valid_script_text(raw_txt):
                        logger.warning(f"⚠️ Model {model_name} bo'sh/yaroqsiz javob qaytardi, zaxiraga o'tilmoqda...")
                        continue
                    parsed = _parse_translation_response(raw_txt)
                    if parsed:
                        logger.info(
                            f"✅ Tarjima va ssenariy tayyor ({model_name}): "
                            f"[{parsed['category_header']}] {parsed['title_uz'][:50]}..."
                        )
                        return parsed
                    logger.warning(
                        f"⚠️ Model {model_name} tarjima maydonlari bo'sh/noto'g'ri formatda "
                        f"({raw_txt[:110]!r}), zaxira modelga o'tilmoqda..."
                    )
                except Exception as e:
                    logger.warning(f"⚠️ Model {model_name} xatolik berdi: {e}, zaxira modelga o'tilmoqda...")
                    time.sleep(1.5)
            if attempt == 0:
                time.sleep(3)

        logger.error("❌ Barcha Gemini modellari tarjima maydonlarini to'ldira olmadi!")
        return None

    except Exception as e:
        logger.error(f"❌ Tarjima xatoligi: {e}")
        return None


def _merge_hashtags(hashtags: str, defaults: tuple[str, ...]) -> str:
    """Takroriy heshteglarsiz toza teglar satrini qaytaradi."""
    seen: set[str] = set()
    ordered: list[str] = []
    for tok in (hashtags or "").split() + list(defaults):
        clean_tok = tok.strip()
        if not clean_tok.startswith("#"):
            continue
        low = clean_tok.lower()
        if low not in seen:
            seen.add(low)
            ordered.append(clean_tok)
    return " ".join(ordered[:8])


def generate_instagram_caption(title_uz: str, summary_uz: str, source: str, hashtags: str = "") -> str:
    """
    Instagram uchun copywriting + humanizer qoidalariga mos caption:
    birinchi qatorda kuchli hook (125 belgi ichida ko'rinadi), aniq fakt va toza format.
    """
    hook = clean_ai_tells_uz(title_uz)
    body = clean_ai_tells_uz(summary_uz)
    tags = _merge_hashtags(
        hashtags,
        ("#AI", "#SuniyIntellekt", "#Texnologiya", "#AIYangiliklar", "#TechUzbekistan"),
    )
    return (
        f"⚡️ {hook}\n\n"
        f"{body}\n\n"
        f"Manba: {source}\n"
        f"To'liq tafsilot va vosita havolalari Telegramda: https://t.me/ainewssuz\n"
        f"Kundalik AI tahlillar: @aihabaruz\n\n"
        f"{tags}"
    )


def generate_reel_caption(title_uz: str, summary_uz: str, source: str = "", hashtags: str = "") -> str:
    """Reels uchun qisqa, birinchi qatorda hook beruvchi va so'z o'rtasidan kesilmaydigan caption."""
    hook = clean_ai_tells_uz(title_uz)
    body = _truncate_words(clean_ai_tells_uz(summary_uz), max_chars=185)
    tags = _merge_hashtags(
        hashtags,
        ("#Reels", "#AI", "#SuniyIntellekt", "#AIYangiliklar", "#Uzbekistan"),
    )
    src_line = f"\nManba: {source}" if source else ""
    return (
        f"⚡️ {hook}\n\n"
        f"{body}{src_line}\n\n"
        f"Bepul havola va to'liq sharh Telegramda: https://t.me/ainewssuz\n"
        f"Obuna bo'ling: @aihabaruz\n\n"
        f"{tags}"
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
        return clean_ai_tells_uz(pregenerated_script)

    prompt = f"""Quyidagi AI yangiligi asosida 45-58 so'zlik O'ZBEKCHA Reels diktor ssenariysini yoz.
QOIDALAR:
1. Birinchi gapda to'g'ridan-to'g'ri aniq fakt yoki natija bilan boshla ("Bugungi kunda...", "To'xtang!", "Shuni ta'kidlash kerakki..." kabi AI shablonlarini ishlatma, "X emas, Y" qolipini yozma).
2. Sof o'zbek tilida yoz, barcha sonlarni so'z bilan yoz (raqam va %, $ ishlatma).
3. Manbada yo'q raqam yoki fakt qo'shma.
4. Oxirini savol va CTA bilan tugat: "Siz buni sinab ko'rarmidingiz? Havola Telegram kanalimizda — obuna bo'ling!"
5. FAQAT o'qiladigan ssenariy matnini qaytar.

Yangilik: {title_uz}
Tafsilot: {summary_uz}
Manba: {source}
"""
    try:
        out = _call_gemini_with_fallback(prompt)
        if is_valid_script_text(out):
            return clean_ai_tells_uz(out)
    except Exception as e:
        logger.warning(f"Viral script Gemini xatolik, xavfsiz mavzu ssenariysi ishlatiladi: {e}")

    return build_safe_uz_script(title_uz, summary_uz)
