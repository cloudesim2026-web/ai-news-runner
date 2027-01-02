"""
Jonli Web Research & Cheksiz Viral AI Reels Dvigateli (infinite_viral_engine.py).

Har bir Reels oldidan JONLI Google News Search RSS + Hacker News Algolia API +
16 ta global AI RSS manbasidan AI olamidagi ENG SO'NGGI REAL FAKTLAR, YANGI MODULLAR,
OBUNA CHEGIRMALARI, BIZNES DAROMAD KEYSLARI va HAYRATLANARLI YANGILIKLARNI qidirib
topadi — eski umumiy mavzularni hech qachon takrorlamaydi ($0, 0 rate-limit!).
"""
from __future__ import annotations

import json
import time
import urllib.parse
import logging
import requests
import feedparser
from google import genai
from google.genai import types

from config import GEMINI_API_KEY
from translator import MODELS, is_valid_script_text, clean_ai_tells_uz

logger = logging.getLogger(__name__)

_HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
}

# Har bir qismda aylanadigan 10 ta REAL RESEARCH + YUQORI RETENTION viral yo'nalish!
# Format: (angle_label, google_news_query, hn_query, angle_brief)
VIRAL_RESEARCH_ANGLES = [
    (
        "NEW AI PLATFORM MODULES & BUSINESS PROFILES",
        '(OpenAI OR ChatGPT OR Claude OR Anthropic OR Gemini) ("business profile" OR "new feature" OR "handle" OR "username" OR "module" OR "marketplace" OR "locations") when:14d',
        "OpenAI OR Claude OR Gemini new feature module business",
        "BREAKING NEW AI MODULE / FEATURE: Report a brand-new concrete feature or module just added by OpenAI, Anthropic (Claude), Google Gemini, Perplexity, or Meta AI (e.g., business profiles/locations inside AI search, claimable handles/usernames, new autonomous workspace module). Open with what changed TODAY and why businesses/users must grab it before everyone else!",
    ),
    (
        "ACTIVE AI SUBSCRIPTION DISCOUNTS & FREE PRO DEALS",
        '(ChatGPT OR Claude OR Perplexity OR Cursor OR Gemini OR Grok) (discount OR "free pro" OR "price drop" OR "free for" OR promo OR "free tier" OR cheaper) when:21d',
        "AI discount OR free tier OR price drop ChatGPT Claude Gemini",
        "AI CHEGIRMA VA BEPUL PRO IMKONIYAT: Share a REAL current AI subscription discount, price drop, free Pro offer, free student/creator perk, or generous free tier (naming the exact AI service, exact discount/free limit, and how to claim it). Tell viewers to SAVE this Reel and SEND it to a friend who pays full price!",
    ),
    (
        "SMALL BUSINESS REAL AI MONETIZATION CASE STUDY",
        '("small business" OR entrepreneur OR freelancer OR shop) (OpenAI OR ChatGPT OR Claude OR AI) (revenue OR "making money" OR "per month" OR income OR profit) when:21d',
        "small business AI revenue making money ChatGPT Claude",
        "REAL AI DAROMAD VA BIZNES FAKTI: Tell a concrete, documented real-world story of how small/medium businesses or solo entrepreneurs (e.g., in the US/Europe/Asia) are earning real measurable money (like $3,000–$8,000+/month) or cutting costs drastically using a specific OpenAI/Claude/Gemini workflow. Give exact steps + ask viewers what business they would apply it to!",
    ),
    (
        "MIND-BLOWING NEW AI FACT OR UNEXPECTED BEHAVIOR",
        '(AI OR OpenAI OR Claude OR DeepSeek OR Gemini) (surprising OR shocking OR "first ever" OR record OR autonomous OR discovered OR bizarre) when:14d',
        "surprising AI autonomous discovered record benchmark",
        "HAYRATLANARLI REAL AI FAKT: Share a jaw-dropping, freshly reported real fact from the AI world (e.g., an AI model passing an impossible exam, discovering a hidden bug/drug, making a bizarre autonomous decision, or beating human experts in an unexpected field). Open with a 2-second curiosity paradox!",
    ),
    (
        "HIDDEN FREE AI TOOL BEATING EXPENSIVE SOFTWARE",
        '("open source" OR "free AI") (replaces OR beats OR alternative) (video OR design OR coding OR Photoshop OR Premiere OR audio) when:21d',
        "open source AI tool free alternative",
        "QIMMAT DASTUR O'RNIGA BEPUL AI: Name 2-3 specific real free/open-source AI tools that just replaced a $50-$200/month paid subscription, speaking EVERY tool's exact name clearly out loud with concrete speed/price proof. Direct viewers to Telegram @ainewssuz (bio'da) for direct links!",
    ),
    (
        "AI CYBERSECURITY & FAMILY SAFETY WARNING",
        '(AI OR deepfake OR "voice cloning") (scam OR warning OR hack OR bank OR fraud OR protect) when:14d',
        "AI deepfake voice scam security warning",
        "OGOHLANTIRISH / OILAGA YUBORING: Report a fresh real-world AI scam, voice-cloning trick, or security breakthrough and give the exact 5-second defense trick every Uzbek family should know. High DM-share trigger ('Ota-onangiz va yaqinlaringizga darhol yuboring!')",
    ),
    (
        "AI BUSINESS VISIBILITY & GEO / SEARCH UPDATES",
        '(ChatGPT OR "Google AI Mode" OR Perplexity) (shopping OR "local business" OR merchants OR "business listing" OR SEO OR GEO) when:21d',
        "ChatGPT shopping OR Google AI Mode business listing",
        "BIZNESINGIZ AI QIDIRUVIDA CHIQISHI: Explain a brand-new way businesses are getting free customers from ChatGPT Search / Google AI Mode / Perplexity (business profiles, local listings, product catalogs). Huge value for Uzbek shop owners & entrepreneurs!",
    ),
    (
        "AI IDENTITY, HANDLES, AGENTS & MARKETPLACE ECONOMY",
        '(Claude OR OpenAI OR "AI agent") (marketplace OR username OR handle OR "agent store" OR "custom agent" OR economy) when:21d',
        "AI agent marketplace handle username",
        "YANGI AI EKOTIZIM IMKONIYATI: Cover a fresh AI ecosystem shift (AI agent marketplaces, claimable AI usernames/handles, personal AI assistants earning/booking tasks). Show why early adopters win!",
    ),
    (
        "STUDENTS, IELTS & CAREER SUPERCHARGER (FRESH TOOL)",
        '(NotebookLM OR "Gemini Live" OR Perplexity OR ChatGPT) (students OR learning OR study OR "free for students" OR language OR coding) when:21d',
        "NotebookLM OR Gemini Live students learning free",
        "TALABA VA O'RGANUVCHILAR UCHUN YANGI AI SIR: Showcase a freshly updated free AI capability (e.g., Gemini Live voice coach, NotebookLM interactive study mode, Perplexity Deep Research) with an exact time-saved number and send-to-friend trigger!",
    ),
    (
        "HEAD-TO-HEAD MODEL SHOCK (PRICE & SPEED BREAKTHROUGH)",
        '(OpenAI OR Anthropic OR Google OR DeepSeek OR Qwen) (cheaper OR faster OR beats OR benchmark OR "price cut" OR "open weights") when:14d',
        "benchmark cheaper faster open weights model",
        "YANGI MODEL REKORDI (NARX VA TEZLIK): Cover a freshly released AI model that slashed API/subscription pricing or smashed a major benchmark against top rivals, naming the exact models and measurable gap!",
    ),
]

CARD_COLORS = [
    (0, 118, 255),
    (0, 172, 95),
    (130, 50, 245),
    (230, 135, 0),
]


def _get_live_news_context() -> str:
    """So'nggi real AI RSS yangiliklaridan 8 ta eng yuqori balli sarlavhani oladi."""
    try:
        from news_collector import collect_all_news

        items = collect_all_news()[:8]
        if items:
            return "\n".join(
                f"- {it.get('title', '')} ({it.get('source', '')}): {it.get('summary_en', '')[:160]}"
                for it in items
            )
    except Exception as e:
        logger.warning(f"Jonli RSS kontekstini olishda ogohlantirish: {e}")
    return ""


def _run_live_ai_web_research(topic_label: str, gnews_query: str, hn_query: str, past_titles: list[str]) -> str:
    """
    100% BEPUL ($0, 0 rate-limit) JONLI WEB RESEARCH:
    1) Google News Live Search RSS (real-time Google qidiruv natijalari!)
    2) Hacker News Algolia Live Search API (so'nggi 30 kundagi eng viral AI faktlar & launches!)
    """
    findings: list[str] = []
    past_low = " ".join(past_titles or []).lower()

    # 1. Google News Live Search RSS (100% real-time Google index, zero API key!)
    try:
        q_enc = urllib.parse.quote(gnews_query)
        url = f"https://news.google.com/rss/search?q={q_enc}&hl=en-US&gl=US&ceid=US:en"
        resp = requests.get(url, headers=_HTTP_HEADERS, timeout=12)
        if resp.status_code == 200 and resp.content:
            feed = feedparser.parse(resp.content)
            for entry in feed.entries[:10]:
                title = (entry.get("title") or "").strip()
                pub = (entry.get("published") or "")[:16]
                if not title or len(title) < 18:
                    continue
                if any(w in past_low for w in [title[:28].lower()] if len(w) > 15):
                    continue
                findings.append(f"[Google News | {pub}] {title}")
                if len(findings) >= 6:
                    break
    except Exception as e:
        logger.warning(f"Google News Live Search ogohlantirish: {e}")

    # 2. Hacker News Algolia Live Search API (so'nggi 30 kun, 100% free JSON API)
    try:
        since_ts = int(time.time()) - 30 * 86400
        hn_url = "https://hn.algolia.com/api/v1/search"
        params = {
            "query": hn_query,
            "tags": "story",
            "hitsPerPage": 6,
            "numericFilters": f"created_at_i>{since_ts},points>20",
        }
        r_hn = requests.get(hn_url, params=params, headers=_HTTP_HEADERS, timeout=10)
        if r_hn.status_code == 200:
            hits = (r_hn.json() or {}).get("hits") or []
            for h in hits[:4]:
                htitle = (h.get("title") or "").strip()
                pts = h.get("points", 0)
                if htitle and len(htitle) >= 15:
                    findings.append(f"[HackerNews {pts}pts] {htitle}")
    except Exception as e:
        logger.warning(f"HN Algolia Live Search ogohlantirish: {e}")

    if findings:
        joined = "\n".join(f"- {f}" for f in findings[:9])
        logger.info(f"🔎 Jonli Google News + HN Research tayyor ({topic_label}): {len(findings)} ta yangi fakt topildi!")
        return joined[:2200]
    return ""


def _parse_episode_json(raw_txt: str) -> dict | None:
    """Gemini qaytargan JSON ni markdown qobiqlaridan tozalab xavfsiz o'qiydi."""
    cleaned = (raw_txt or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()
    data = json.loads(cleaned)
    return data if isinstance(data, dict) else None


def generate_infinite_viral_episode(episode_no: int, past_titles: list[str] | None = None) -> dict | None:
    """
    Berilgan episode_no uchun JONLI WEB RESEARCH + 100% O'ZBEKCHA yuqori qamrovli
    viral Reels paketini yaratadi.
    """
    if not GEMINI_API_KEY:
        return None

    client = genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(timeout=55000))
    angle_label, gnews_query, hn_query, angle_brief = VIRAL_RESEARCH_ANGLES[(episode_no - 1) % len(VIRAL_RESEARCH_ANGLES)]

    live_research = _run_live_ai_web_research(angle_label, gnews_query, hn_query, past_titles or [])
    live_rss = _get_live_news_context()
    avoid_list = "\n".join(f"- {t}" for t in (past_titles or [])[-30:]) or "- None"

    prompt = f"""You are the head viral Uzbek AI researcher & Reels showrunner for @aihabaruz (100% UZBEK Instagram Reels) and Telegram channel t.me/ainewssuz.

Our viewers are TIRED of generic recycled advice ("dizayner va AI", "yolg'iz biznes", "yashirin telefon siri").
They WANT fresh, jaw-dropping, concrete REAL AI FACTS: new modules/business profiles added by OpenAI/Claude/Google, active AI subscription discounts/free Pro perks, real businesses making real dollar revenue with AI, and verifiable tech breakthroughs!

Create BRAND-NEW 100% UZBEK Viral Episode #{episode_no}:
CATEGORY: {angle_label}
GOAL: {angle_brief}

=== LIVE GOOGLE NEWS & HACKER NEWS RESEARCH (PRIORITIZE THESE FRESH VERIFIED FACTS!) ===
{live_research or "Use verified real-world AI updates/tools from the live RSS headlines below."}

=== FRESH AI RSS HEADLINES ===
{live_rss or "None"}

STRICTLY DO NOT repeat any of these past topics:
{avoid_list}

CRITICAL RULES (VIRAL HOOK + ZERO TYPOS + 1.20x ZERO-ACCENT UZBEK):
1. Return ONLY valid JSON matching the exact schema below (100% UZBEK ONLY — NO English version!).
2. STOP-SCROLLING 2-SECOND HOOK (FIRST 6-8 WORDS — MAKE VIEWERS GASP OR STOP IMMEDIATELY!):
   - Open with the SPECIFIC surprising fact, brand name, dollar figure, discount, or new module right in sentence #1!
   - Examples of GREAT hooks:
     * "OpenAI endi biznesingizni xuddi Google Xaritadek bepul koʻrsatishni boshladi."
     * "Claude Pro obunasini hozir yarim narxda olish imkoni ochildi."
     * "AQShdagi kichik doʻkonlar ChatGPT orqali oyiga sakkiz ming dollargacha daromad qilmoqda."
     * "Sunʼiy intellekt egasining ruxsatisiz oʻziga yangi hisob ochib yubordi."
   - STRICTLY BANNED clichés: "Toʻxtang!", "Bugungi kunda...", "Shuni taʼkidlash kerakki...", "Bu shunchaki X emas, balki Y", "Yashirin sir", "Dizayner va AI tezlik", "?!".
3. ALWAYS SPEAK EXACT AI / PRODUCT NAMES CLEARLY OUT LOUD:
   - Every tool, company, or module shown in `cards` MUST be spoken clearly by name inside `uz.script` in the exact same order, with concrete proof (exact feature, price, discount, or measurable outcome).
   - NEVER invent fake facts or fake discounts — stick strictly to the real findings above!
   - DOUBLE-CHECK EVERY NUMBER: e.g. $0.03 = "uch sent" (NEVER "oʻttiz sent"!), $8,000 = "sakkiz ming dollar", 50% = "ellik foiz".
4. HONEST CTA + DM-SHARE TRIGGER:
   - NEVER promise auto-DM for commenting a word! Direct viewers to our Telegram in bio (`t.me/ainewssuz`): "Barcha rasmiy havola va qoʻllanma profilimizdagi Telegram kanalda."
   - End with a specific DM-share trigger naming WHO needs this ("Biznesi bor doʻstingizga yuborib qoʻying va obuna boʻling!").
5. CRISP 1.20x LITERARY UZBEK SCRIPT (STRICTLY 56 to 68 words -> ~23-27 seconds at 1.20x speed!):
   - Use pure Uzbek literary orthography `oʻ`, `gʻ`, `ʼ` with ZERO spelling mistakes (double-check every word — never write typos like "pulsi" instead of "pullik"!).
   - ZERO digits (0-9) and ZERO symbols (%, $) inside `uz.script` — spell out all numbers accurately in Uzbek words.
6. COVER TEXT (`cover_text`) MUST BE SHORT, COMPLETE, PUNCHY & 100% UPPERCASE (3-5 words, max 30 chars, NEVER truncated mid-thought!).
   - Good: "OPENAI BIZNES PROFILI OCHILDI", "CLAUDE PRO 50% CHEGIRMADA", "CHATGPT BILAN $8000 DAROMAD"
   - Bad: "YOLG'IZ BIZNES AVtomatlashtirish", "DASTURCHILAR CLAUDE O'RNIGA QAYSI"
7. `cover_sub` max 46 chars (clear concrete sub-line).
8. `badge_label` max 14 uppercase chars matching the topic (e.g. "AI CHEGIRMA", "YANGI MODUL", "AI DAROMAD", "AI FAKT", "AI YANGILIK").
9. Each `cards` array must have EXACTLY 4 items (`name` max 32 chars, `tokens` max 14 chars, `score` 92..99). Card #4 MUST be `"Bepul havola: @ainewssuz"` (`tokens: "Bio'da"`).
10. Return `metric_title` (2-3 uppercase words), `metric_value` (punchy short visual stat WITH digits/symbols like "$8,000 / OY", "50% ARZON", "$0.03 / DAQ", "YANGI MODUL", "10X TEZ"), and `metric_sub` (short proof).

JSON SCHEMA:
{{
  "uz": {{
    "category": "#AI_FAKT",
    "badge_label": "YANGI MODUL",
    "title": "Aniq faktli qiziqarli oʻzbekcha sarlavha",
    "cover_text": "3-5 SO'ZLIK ANIQ MUQOVA",
    "cover_sub": "Qisqa va aniq tushuntirish",
    "metric_title": "ASOSIY FAKT",
    "metric_value": "$8,000 / OY",
    "metric_sub": "Aniq isbot yoki chegirma",
    "summary_bullets": [
      "• Birinchi aniq fakt",
      "• Ikkinchi amaliy imkoniyat",
      "• Rasmiy havolalar Telegramda!"
    ],
    "cards": [
      {{"name": "1. Aniq vosita / modul nomi", "tokens": "Yangi", "score": 98}},
      {{"name": "2. Qanday foyda / chegirma", "tokens": "Aniq fakt", "score": 96}},
      {{"name": "3. Qayerdan va qanday ulash", "tokens": "Tezkor", "score": 95}},
      {{"name": "Bepul havola: @ainewssuz", "tokens": "Bio'da", "score": 99}}
    ],
    "script": "Toʻliq oʻzbekcha adabiy tildagi raqamlarsiz, kuchli hook bilan boshlanuvchi diktor matni...",
    "b1": "Birinchi fakt caption uchun",
    "b2": "Ikkinchi fakt caption uchun",
    "b3": "Uchinchi fakt caption uchun"
  }}
}}"""

    for model_name in MODELS:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.72,
                ),
            )
            data = _parse_episode_json(resp.text or "")
            if not data:
                continue
            uz = data.get("uz") or {}
            if not isinstance(uz, dict) or not uz.get("title"):
                continue
            if not is_valid_script_text(uz.get("script", "")):
                continue

            uz["title"] = clean_ai_tells_uz(str(uz["title"]))
            uz["script"] = clean_ai_tells_uz(str(uz["script"]))
            uz["cover_text"] = str(uz.get("cover_text") or uz["title"][:30]).strip().upper()
            uz["category"] = str(uz.get("category") or "#AI_FAKT")
            uz["badge_label"] = str(uz.get("badge_label") or f"{episode_no}-SON").strip().upper()[:14]

            uz_cards = [c for c in (uz.get("cards") or []) if isinstance(c, dict)][:4]
            if not uz_cards:
                continue
            for idx, c in enumerate(uz_cards):
                c["color"] = CARD_COLORS[idx % 4]
            uz["cards"] = uz_cards

            uz["caption"] = (
                f"{uz['title']}\n\n"
                f"1. {uz.get('b1', '')}\n"
                f"2. {uz.get('b2', '')}\n"
                f"3. {uz.get('b3', '')}\n\n"
                f"Siz bundan xabardormidingiz? Fikringizni izohda yozing va foydali boʻladigan doʻstingizga yuborib qoʻying!\n"
                f"Rasmiy havolalar Telegram kanalimizda (bio'da): https://t.me/ainewssuz"
            )
            logger.info(
                f"✨ Live-Research Viral Engine ({model_name}, {angle_label}) #{episode_no} (100% UZ): {uz['title']}"
            )
            return {"id": episode_no, "uz": uz, "en": None}
        except Exception as e:
            logger.warning(f"Infinite Viral Engine ({model_name}) ogohlantirish: {e}")
            continue

    return None
