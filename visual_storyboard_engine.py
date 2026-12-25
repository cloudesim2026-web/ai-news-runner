"""
Vizual "Ko'z Oldiga Keltiruvchi" (Show-Don't-Tell) Storyboard va Demo Dvigateli.

Har bir AI yangiligi yoki viral mavzu uchun:
1. Gemini orqali aynan o'sha AI nima qilib berishini oddiy inson bir qarashda tushunadigan
   3 bosqichli ko'rgazmali reja (VisualDemoPlan) tuzadi:
   - BEFORE (AI bo'lmagandagi eski/qiyin/xom holat)
   - ACTION (AI ko'z oldingizda qanday ishlayotgani + jonli kiritiladigan promt/vazifa)
   - AFTER (AI chiqarib bergan hayratlanarli tayyor natija!)
2. Hugging Face FLUX.1-schnell (Gradio 5 tezkor REST API) orqali barcha 3 ta 9:16 vertikal
   fotorealistik/3D sahnani parallel ravishda (~6-8 soniyada, mutlaqo bepul) chizib beradi!
"""
from __future__ import annotations

import os
import json
import time
import hashlib
import logging
import urllib.parse
from io import BytesIO
import requests
from PIL import Image, ImageDraw, ImageFilter

from config import IMAGES_DIR, GEMINI_API_KEY, HF_TOKEN
from translator import MODELS

logger = logging.getLogger(__name__)

FLUX_GRADIO5_SPACES = [
    "https://black-forest-labs-flux-1-schnell.hf.space",
    "https://multimodalart-flux-1-merged.hf.space",
]


def generate_flux_vertical_image(
    prompt: str,
    out_path: str,
    width: int = 768,
    height: int = 1344,
    seed: int = 42,
    style_suffix: str | None = None,
) -> str | None:
    """
    Gradio 5 REST SSE API orqali FLUX.1-schnell modelidan fotorealistik
    tasvirni ~6 soniyada bepul generatsiya qiladi (hech qanday gradio_client versiya xatosisiz!).
    """
    if os.path.exists(out_path) and os.path.getsize(out_path) > 15000:
        return out_path

    suffix = style_suffix or (
        "vertical 9:16 composition, ultra-crisp cinematic lighting, "
        "photorealistic high contrast, vivid colors, shallow depth of field, "
        "strictly NO text, NO letters, NO watermarks"
    )
    full_prompt = f"{prompt.strip()}, {suffix}"
    headers = {"Content-Type": "application/json"}
    token = HF_TOKEN or os.getenv("HF_TOKEN", "")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    for base_url in FLUX_GRADIO5_SPACES:
        try:
            r_post = requests.post(
                f"{base_url}/gradio_api/call/infer",
                headers=headers,
                json={"data": [full_prompt, seed, True, width, height, 4]},
                timeout=20,
            )
            if r_post.status_code != 200:
                continue
            try:
                ev_id = r_post.json().get("event_id")
            except ValueError:
                continue
            if not ev_id:
                continue

            img_url = None
            with requests.get(
                f"{base_url}/gradio_api/call/infer/{ev_id}",
                headers=headers,
                stream=True,
                timeout=55,
            ) as r_sse:
                for raw_line in r_sse.iter_lines():
                    if not raw_line:
                        continue
                    dec = raw_line.decode("utf-8", errors="ignore").strip()
                    if dec.startswith("data:"):
                        payload_str = dec[5:].strip()
                        try:
                            arr = json.loads(payload_str)
                            if isinstance(arr, list) and arr and isinstance(arr[0], dict):
                                img_url = arr[0].get("url")
                                if not img_url and arr[0].get("path"):
                                    img_url = f"{base_url}/gradio_api/file={arr[0]['path']}"
                                if img_url:
                                    break
                        except Exception:
                            continue
                    elif dec.startswith("event: error"):
                        break

            if img_url:
                r_img = requests.get(img_url, timeout=25)
                if r_img.status_code == 200 and len(r_img.content) > 8000:
                    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
                    with Image.open(BytesIO(r_img.content)) as raw_im:
                        im = raw_im.convert("RGB")
                    im.save(out_path, "JPEG", quality=93)
                    logger.info(f"🖼 FLUX.1 9:16 sahna tayyor: {os.path.basename(out_path)}")
                    return out_path
        except Exception as e:
            logger.warning(f"FLUX.1 sahna ogohlantirish ({base_url}): {e}")
            continue

    # $0 Zaxira: Pollinations FLUX 9:16 endpoint (HF ZeroGPU band bo'lganda)
    try:
        enc_prompt = urllib.parse.quote(full_prompt)
        poll_url = (
            f"https://image.pollinations.ai/prompt/{enc_prompt}"
            f"?width={width}&height={height}&seed={seed}&nologo=true&model=flux"
        )
        r_poll = requests.get(poll_url, timeout=45)
        if r_poll.status_code == 200 and len(r_poll.content) > 8000:
            os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
            with Image.open(BytesIO(r_poll.content)) as raw_im:
                im = raw_im.convert("RGB")
            im.save(out_path, "JPEG", quality=93)
            logger.info(f"🖼 Pollinations FLUX 9:16 zaxira sahna tayyor: {os.path.basename(out_path)}")
            return out_path
    except Exception as e:
        logger.warning(f"Pollinations FLUX zaxira ogohlantirish: {e}")

    return None


def _make_fallback_cinematic_shot(stage: str, out_path: str) -> str:
    """Agar internet/Space vaqtincha band bo'lsa, boy 3D neon studiya sahnasi yaratadi."""
    w, h = 768, 1344
    palettes = {
        "before": ((28, 18, 28), (68, 28, 38), (255, 82, 82)),
        "action": ((10, 22, 48), (18, 52, 96), (0, 229, 255)),
        "after": ((8, 34, 28), (16, 78, 62), (46, 230, 166)),
    }
    c1, c2, acc = palettes.get(stage, palettes["action"])
    img = Image.new("RGB", (w, h), c1)
    d = ImageDraw.Draw(img)
    for y in range(h):
        r = y / float(h)
        col = (
            int(c1[0] * (1 - r) + c2[0] * r),
            int(c1[1] * (1 - r) + c2[1] * r),
            int(c1[2] * (1 - r) + c2[2] * r),
        )
        d.line([(0, y), (w, y)], fill=col)

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([(w // 2 - 260, h // 2 - 260), (w // 2 + 260, h // 2 + 260)], fill=(*acc, 95))
    gd.ellipse([(w // 2 - 120, h // 2 - 360), (w // 2 + 120, h // 2 - 120)], fill=(255, 255, 255, 30))
    glow = glow.filter(ImageFilter.GaussianBlur(85))
    img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    img.save(out_path, "JPEG", quality=90)
    return out_path


def _topic_hook_headline(title: str, max_chars: int = 26) -> str:
    """Fallback holatida ham umumiy shablon o'rniga mavzuning o'zidan qisqa hook yasaydi."""
    words = [w for w in (title or "").strip().split() if w]
    out = ""
    for w in words:
        cand = f"{out} {w}".strip()
        if len(cand) <= max_chars:
            out = cand
        else:
            break
    return (out or (title or "")[:max_chars]).upper()


def build_visual_demo_plan(title: str, summary: str, lang: str = "uz") -> dict:
    """
    Mavzudagi AI nima qilib berishini inson ko'z oldiga aniq keltiruvchi
    Before -> Live Prompt -> After vizual rejasini tuzadi.
    """
    topic_hook = _topic_hook_headline(title)
    default_plan = {
        "hook_headline": topic_hook or ("AI SPEED TEST" if lang == "en" else "YANGI AI NATIJA"),
        "before_label": ("OLD MANUAL WAY" if lang == "en" else "OLDIN: QO'LDA UZOQ ISH"),
        "after_label": ("NEW AI RESULT" if lang == "en" else "HOZIR: AI NATIJASI"),
        "live_prompt": (
            f"Run: {title[:38]}"
            if lang == "en"
            else f"Buyruq: {title[:38]}"
        ),
        "result_badge": ("DONE IN SECONDS" if lang == "en" else "TAYYOR NATIJA"),
        "prompt_before_en": (
            f"A person at a cluttered desk working manually on {title[:80]}, "
            f"messy papers and slow laptop screen, dark moody studio lighting, cyan rim accent, deep shadows"
        ),
        "prompt_action_en": (
            f"Close-up over-the-shoulder shot of a sleek modern screen where glowing cyan AI neural waves "
            f"process {title[:80]} in real time, dark moody studio lighting, cyan rim accent, deep shadows"
        ),
        "prompt_after_en": (
            f"Crystal-clear finished result of {title[:80]} displayed on an ultra-modern studio monitor "
            f"with clean interface, dark moody studio lighting, cyan rim accent, deep shadows"
        ),
    }

    if not GEMINI_API_KEY:
        return default_plan

    lang_name = "ENGLISH" if lang == "en" else "UZBEK (Latin script)"
    prompt = f"""You are a viral Instagram Reels visual director (Mrwhosetheboss / Fireship / Cleo Abram style).
Your job is to make the viewer VISUALLY SEE what this AI technology actually does in the first 3 seconds!

TOPIC TITLE: {title}
TOPIC SUMMARY: {summary}
UI LABEL LANGUAGE: {lang_name}

RULES FOR LABELS AND PROMPTS:
- Ban generic AI hype slop ("miracle", "game-changer", "mo'jiza", "inqilob", "unlock", "next level", stacked "?!").
- Use specific concrete facts/actions from the topic in hook_headline, live_prompt, and result_badge.
- Keep lighting/palette cohesive across prompt_before_en, prompt_action_en, and prompt_after_en (dark moody studio, cyan rim lighting, deep shadows).

Return ONLY valid JSON with these exact keys:
{{
  "hook_headline": "3 to 5 punchy ALL-CAPS words in {lang_name} specific to THIS topic (max 26 chars)",
  "before_label": "Short label in {lang_name} for the BEFORE state (max 22 chars, e.g. 'OLDIN: XIRA RASM' or 'OLD: 3 HRS WORK')",
  "after_label": "Short label in {lang_name} for the AFTER AI state (max 22 chars, e.g. 'AI: 4K TAYYOR VIDEO!' or 'AI: DONE IN 3 SEC!')",
  "live_prompt": "A concrete, relatable 1-line example input/prompt in {lang_name} a user gives this AI (max 52 chars)",
  "result_badge": "Concrete output achieved in {lang_name} (max 28 chars, e.g. 'TAYYOR DASTUR: 0$ BEPUL!')",
  "prompt_before_en": "Detailed English visual description (35-50 words) of a concrete BEFORE scene (messy input, raw photo, manual struggle). NO text/words in image.",
  "prompt_action_en": "Detailed English visual description (35-50 words) of a close-up scene showing AI actively scanning, coding, or solving the task. NO text/words in image.",
  "prompt_after_en": "Detailed English visual description (35-50 words) of the polished AFTER result produced by this AI. NO text/words in image."
}}"""

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(timeout=45000))
        for m in MODELS[:4]:
            try:
                resp = client.models.generate_content(
                    model=m,
                    contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.65),
                )
                raw = (resp.text or "").strip()
                if raw.startswith("```"):
                    raw = raw.strip("`").lstrip("json").strip()
                parsed = json.loads(raw)
                if isinstance(parsed, dict) and parsed.get("prompt_after_en"):
                    for k, v in default_plan.items():
                        if not parsed.get(k):
                            parsed[k] = v
                    return parsed
            except Exception as m_err:
                logger.warning(f"Visual plan ({m}) ogohlantirish: {m_err}")
                continue
    except Exception as e:
        logger.warning(f"Visual plan Gemini ogohlantirish: {e}")

    return default_plan


def generate_storyboard_frames(
    title: str,
    summary: str,
    lang: str = "uz",
    reel_id: str = "sb",
    fallback_photo: str | None = None,
) -> tuple[dict, dict[str, str]]:
    """
    1. Mavzu uchun VisualDemoPlan oladi.
    2. Parallel ravishda 3 ta FLUX.1 9:16 sahnasini ('before', 'action', 'after') yaratadi!
    """
    plan = build_visual_demo_plan(title, summary, lang=lang)
    tag = hashlib.md5(f"{reel_id}_{title}".encode()).hexdigest()[:8]

    targets = {
        "before": (plan["prompt_before_en"], os.path.join(IMAGES_DIR, f"sb_{tag}_before.jpg"), 101),
        "action": (plan["prompt_action_en"], os.path.join(IMAGES_DIR, f"sb_{tag}_action.jpg"), 202),
        "after": (plan["prompt_after_en"], os.path.join(IMAGES_DIR, f"sb_{tag}_after.jpg"), 303),
    }

    paths: dict[str, str] = {}
    # MUHIM: Hugging Face ZeroGPU bir vaqtda parallel so'rovlarni cheklaydi,
    # ketma-ket chaqirilganda esa har biri ~5.5 soniyada 100% fotorealistik chiqadi!
    for stage, (prm, path, sd) in targets.items():
        res_p = generate_flux_vertical_image(prm, path, 768, 1344, sd)
        if not res_p:
            time.sleep(2.0)
            res_p = generate_flux_vertical_image(prm, path, 768, 1344, sd + 7)
        if res_p and os.path.exists(res_p):
            paths[stage] = res_p
        elif fallback_photo and os.path.exists(fallback_photo) and stage == "after":
            paths[stage] = fallback_photo
        else:
            paths[stage] = _make_fallback_cinematic_shot(stage, path)

    return plan, paths
