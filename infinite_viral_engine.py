"""
Cheksiz (Infinite) Avtonom Viral AI Reels Ssenariy va Epizod Generatori (infinite_viral_engine.py).

Dastlabki 30 ta epizod tugagandan so'ng (31, 32, 33 ... ∞-qismlar), kanal hech qachon
eski videolarni takrorlamasligi va millionlab obunachi yig'uvchi sahifalar kabi har kuni
100% yangi, hayratlanarli, Saqlash (Save) va Izoh (Comment) chaqiruvchi UZ + EN
epizodlar chiqarishi uchun Gemini Studio orqali yangi viral sonlarni avtonom yaratadi.
"""
from __future__ import annotations

import json
import logging
from google import genai
from google.genai import types

from config import GEMINI_API_KEY
from translator import MODELS, is_valid_script_text

logger = logging.getLogger(__name__)

VIRAL_ARCHETYPES = [
    "SHARE-TO-FRIEND (Students/Workers): 1 Free AI Website That Does 3 Hours of Homework, Slides, or Reports in 15 Seconds — Show the exact result, direct viewers to our Telegram @ainewssuz (link in bio) for the free link, and tell viewers to SEND this to a student or coworker!",
    "WARNING / SHARE-TO-FAMILY (AI Deepfake & Cyber): How Scammers Clone Someone's Voice in 3 Seconds Using AI — Show how to spot it in 2 seconds and tell viewers to SEND this immediately to their parents & family!",
    "UZBEKISTAN BUSINESS / INCOME HACK: Turn 1 Simple Phone Photo into a $500 Studio Commercial Video in 10 Seconds for Free — Show Before/After, direct viewers to Telegram @ainewssuz (link in bio) for the free site, and tell viewers to send it to a friend with an Instagram shop!",
    "IELTS / ENGLISH SPEAKING CHEAT CODE: Free AI Tutor That Practices Speaking With You 24/7 Like a Real Examiner & Gives Your Exact Band Score — Tell viewers to SEND this to anyone preparing for IELTS!",
    "CONTROVERSIAL DEBATE: 3 Jobs in Uzbekistan That AI Will Replace Within 24 Months — Show concrete proof of AI doing those jobs in seconds, and ask viewers to argue YES or NO in comments!",
    "FREE VS PAID SHOCK: This 100% Free Open-Source AI Just Beat a $200/month Paid Giant — Show exact speed/quality proof (e.g. 2 hours -> 5 seconds) and ask viewers which side they choose!",
    "HIDDEN PHONE SUPERPOWER: 99% of Phone Owners Don't Know This Free AI Feature Exists — Show the exact Before/After magic and ask 'Did you know this? YES/NO' + send to a friend!",
    "AI HACKING & CYBER SHOCK: Real Incident Where an AI Found Critical Security Bugs Faster Than Top Human Hackers — Concrete numbers, ask viewers if they feel safe!",
    "ZERO-CODE APP BUILDER: How One Person Built a Working Mobile App & Website in 5 Minutes With ZERO Coding — Show proof & ask developers in comments: 'Are programmers still needed?'",
    "AI VS HUMAN SPEED TEST: We Gave the Same Task to a Pro Designer and a Free AI — Show the shocking 10-second result and ask viewers to vote 1 (Human) or 2 (AI)!",
    "SOLO BUSINESS AUTOMATION: How 1 Person Runs Customer Support, Content, and Sales 24/7 for $0 Using AI Agents — Direct viewers to Telegram @ainewssuz (link in bio) for the free tools list!",
    "MIND-BLOWING AI BREAKTHROUGH: Real Scientific or Medical Mystery Solved by AI in Hours (Concrete measurable feat) — Ask viewers what AI should solve next!",
    "WHY? PARADOX / MECHANISM EXPLAINER (Segment Zero 1.7M-View Style): Open with a counterintuitive AI/tech paradox ('Why did an AI model refuse to shut down?' or 'Why can AI beat doctors at X but fail at Y?') — Reveal the exact hidden mechanism in 3 punchy steps and ask viewers to send it to a tech-curious friend!",
    "MULTI-STAGE AI TIMELINE (NOW -> 2028 -> 2030): Visualize a concrete 3-stage progression of how AI transforms a real career or daily habit across NOW, 2028, and 2030 — Concrete proof on each stage + ask viewers which stage scares or excites them most!",
]

CARD_COLORS = [
    (0, 118, 255),
    (0, 172, 95),
    (130, 50, 245),
    (230, 135, 0),
]


def _get_live_news_context() -> str:
    """So'nggi real AI yangiliklaridan ilhom olish uchun 5 ta eng yangi sarlavhani oladi."""
    try:
        from news_collector import collect_all_news

        items = collect_all_news()[:6]
        if items:
            return "\n".join(f"- {it.get('title', '')} ({it.get('source', '')})" for it in items)
    except Exception:
        pass
    return ""


def generate_infinite_viral_episode(episode_no: int, past_titles: list[str] | None = None) -> dict | None:
    """
    Berilgan episode_no (masalan 31, 32, 33...) uchun 100% yangi UZ va EN
    viral Reels paketini yaratadi.
    """
    if not GEMINI_API_KEY:
        return None

    archetype = VIRAL_ARCHETYPES[(episode_no - 1) % len(VIRAL_ARCHETYPES)]
    live_ctx = _get_live_news_context()
    avoid_list = "\n".join(f"- {t}" for t in (past_titles or [])[-25:]) or "- None"

    prompt = f"""You are the head viral showrunner for @aihabaruz (Uzbek + English AI Instagram Reels channel hosted by our cute 3D Uzbek robot mascot 'Do'ppi-Bot') and Telegram channel t.me/ainewssuz.

Create BRAND-NEW Viral Episode #{episode_no} following this high-retention angle:
ANGLE: {archetype}

Recent real-world AI headlines you may optionally draw real facts/tools from:
{live_ctx or "Use real, verifiable 2025-2026 AI tools, models, and documented breakthroughs."}

STRICTLY DO NOT repeat these recent topics:
{avoid_list}

CRITICAL RULES FOR BREAKING INSTAGRAM'S 150-VIEW CEILING (3-SEC HOLD + SENDS PER REACH + WATCH TIME):
1. Return ONLY valid JSON matching the exact schema below.
2. KILLER 1.5-SECOND HOOK (FIRST 5-7 WORDS):
   - NEVER start with "Bugun biz...", "Yangi AI chiqdi...", or a company name!
   - Start with an immediate pattern-interrupt, loss-aversion, or relatable shock:
     * "To'xtang! Hali ham shunga pul to'layapsizmi?!"
     * "O'zbekistonda to'qson to'qqiz foiz odam buni bilmaydi!"
     * "Buni ko'rmasangiz, ertaga kech bo'ladi!"
     * "Stop scrolling! You're still paying for this?!"
3. SHOW CONCRETE POWER & ALWAYS SPEAK THE EXACT AI NAMES OUT LOUD (100% SYNC WITH ON-SCREEN CARDS!):
   - NEVER just say "birinchi bepul AI" or "bu sayt" without saying its real name!
   - Every real AI tool/model name shown in `cards` (e.g. Perplexity, Gamma, NotebookLM, Kling, DeepSeek, Cursor, ElevenLabs, HeyGen, Qwen) MUST be spoken clearly by name in `uz.script` and `en.script` in the EXACT SAME ORDER as the cards, together with its concrete measurable proof ("Gamma uch soatlik taqdimotni o'n soniyada yasaydi", "NotebookLM darsligingizni podkastga aylantiradi").
4. HONEST LINK CTA (NEVER PROMISE AUTO-DM FOR COMMENTING 'AI'!):
   - NEVER say "Izohda AI yozing, havolani olasiz" or "Comment AI to get the link" because we do NOT use auto-DM bots!
   - Instead, direct viewers honestly to our Telegram channel in bio (`t.me/ainewssuz`): "Barcha bepul havolalar profilimizdagi Telegram kanalda!" / "All free links are in our Telegram channel in bio!"
5. MANDATORY "SEND TO A FRIEND" (DM SHARE) + GENUINE OPINION COMMENT TRIGGER:
   - Instagram's #1 algorithm signal is SENDS PER REACH! End EVERY script by naming WHO to send this Reel to AND a real opinion/debate question (e.g. "Buni hoziroq talaba yoki tadbirkor do'stingizga yuboring! Siz ham buni sinab ko'rasizmi — HA yoki YO'Q, izohda yozing, bepul havola esa profilimizdagi Telegram kanalda!").
6. ULTRA-TIGHT 12-16 SECOND VIRAL LOOP LENGTH (FOR 100%+ WATCH TIME & REPLAYS):
   - For UZBEK (`uz.script`): **28 to 38 words** (fast, punchy 13-17 second retention!). ZERO digits (0-9) and ZERO symbols (%, $) — write all numbers as Uzbek words. End cleanly with zero filler so it loops seamlessly back to the hook!
   - For ENGLISH (`en.script`): **28 to 38 words**, Mrwhosetheboss / Fireship ultra-hooky pacing with a DM-share trigger and genuine opinion question.
7. Each `cards` array must have EXACTLY 4 items (`name` max 32 chars, `tokens` max 14 chars, `score` integer 91..99). Card #4 MUST point to our Telegram channel (`"Bepul havolalar: @ainewssuz"` / `"Free links: Telegram @ainewssuz"`).
8. `cover_text` must be 3-5 punchy ALL-CAPS words (max 26 chars). `cover_sub` max 38 chars.

JSON SCHEMA:
{{
  "uz": {{
    "category": "#BEPUL_AI_SIR",
    "title": "Qisqa kuchli o'zbekcha sarlavha!",
    "cover_text": "MUQOVA UCHUN QISQA XIT",
    "cover_sub": "Qiziqtiruvchi qisqa izoh",
    "summary_bullets": [
      "• Birinchi aniq fakt yoki vosita",
      "• Ikkinchi kuchli imkoniyat",
      "• Barcha bepul havolalar Telegramda!"
    ],
    "cards": [
      {{"name": "1. Vosita — Asosiy foyda", "tokens": "100% Bepul", "score": 96}},
      {{"name": "2. Vosita — Tezkor natija", "tokens": "10x Tez", "score": 95}},
      {{"name": "3. Vosita — Pro daraja", "tokens": "Kodsiz", "score": 94}},
      {{"name": "4-SIR: Bepul havolalar!", "tokens": "Telegramda", "score": 99}}
    ],
    "script": "To'liq o'zbekcha diktor matni raqamlarsiz...",
    "b1": "Birinchi fakt caption uchun",
    "b2": "Ikkinchi fakt caption uchun",
    "b3": "Uchinchi fakt caption uchun"
  }},
  "en": {{
    "category": "#AI_SECRETS",
    "title": "Short punchy English headline!",
    "cover_text": "SHORT PUNCHY COVER HOOK",
    "cover_sub": "Curiosity-inducing subheadline",
    "summary_bullets": [
      "• First concrete fact or free AI tool",
      "• Second game-changing capability",
      "• Grab all free links on Telegram!"
    ],
    "cards": [
      {{"name": "1. Tool — Core superpower", "tokens": "100% Free", "score": 96}},
      {{"name": "2. Tool — Instant output", "tokens": "10x Faster", "score": 95}},
      {{"name": "3. Tool — Studio quality", "tokens": "Zero Code", "score": 94}},
      {{"name": "4. SECRET: Direct links!", "tokens": "On Telegram", "score": 99}}
    ],
    "script": "Full punchy English voiceover script...",
    "b1": "First bullet for caption",
    "b2": "Second bullet for caption",
    "b3": "Third bullet for caption"
  }}
}}"""

    client = genai.Client(api_key=GEMINI_API_KEY)
    for model_name in MODELS:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.82,
                ),
            )
            raw_txt = (resp.text or "").strip()
            data = json.loads(raw_txt)
            uz = data.get("uz") or {}
            en = data.get("en") or {}
            if not is_valid_script_text(uz.get("script", "")) or not is_valid_script_text(en.get("script", "")):
                continue

            for idx, c in enumerate((uz.get("cards") or [])[:4]):
                c["color"] = CARD_COLORS[idx % 4]
            for idx, c in enumerate((en.get("cards") or [])[:4]):
                c["color"] = CARD_COLORS[idx % 4]

            uz["caption"] = (
                f"✈️ {uz['title']} — foydali bo'ladigan 1 ta do'stingizga yuborib qo'ying!\n\n"
                f"1️⃣ {uz.get('b1', '')}\n"
                f"2️⃣ {uz.get('b2', '')}\n"
                f"3️⃣ {uz.get('b3', '')}\n\n"
                f"💬 Sizningcha bu foydalimi? Fikringizni izohda yozing.\n"
                f"👉 Barcha bepul havolalar Telegram kanalimizda (bio'da): https://t.me/ainewssuz"
            )
            en["caption"] = (
                f"✈️ {en['title']} — send this to 1 friend who needs to see it!\n\n"
                f"1️⃣ {en.get('b1', '')}\n"
                f"2️⃣ {en.get('b2', '')}\n"
                f"3️⃣ {en.get('b3', '')}\n\n"
                f"💬 Would you try this? Drop your thoughts below.\n"
                f"👉 All free links on our Telegram (link in bio): https://t.me/ainewssuz"
            )
            logger.info(f"✨ Cheksiz Viral Engine ({model_name}) #{episode_no}-qismni yaratdi: {uz['title']}")
            return {"id": episode_no, "uz": uz, "en": en}
        except Exception as e:
            logger.warning(f"Infinite Viral Engine ({model_name}) ogohlantirish: {e}")
            continue

    return None
