"""
Remotion 3D / 2.5D Motion Graphics Studio Bridge (remotion_renderer.py).

`remotion-motion-graphics`, `remotion-video-director` va `nega-tv-viral-video` skill'lari
standarti bo'yicha 1080x1920 30fps haqiqiy 3D perspektivali Remotion Reels videoni
(5-qatlamli kino sahna, spring fizika, SFX-only ovoz dizayni, -14 LUFS normalizatsiya,
0-kadrda Oq Kvadrat Muqova va 2-3 so'zli OutlinedPunchSubtitle) render qiladi.
"""
from __future__ import annotations

import os
import re
import json
import shutil
import logging
import subprocess
from pathlib import Path

from config import IMAGES_DIR
from hf_ai_engine import normalize_video_audio_loudness

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parent
STUDIO_DIR = ROOT_DIR / "remotion_studio"
ASSETS_DIR = ROOT_DIR / "assets"


def _ensure_sfx_generated() -> bool:
    sfx_dir = STUDIO_DIR / "public" / "sfx"
    required = ("pop.wav", "whoosh.wav", "tick.wav", "chime.wav", "bass_hit.wav")
    if all((sfx_dir / f).exists() for f in required):
        return True
    gen_script = STUDIO_DIR / "scripts" / "gen_sfx.mjs"
    if not gen_script.exists():
        return False
    try:
        res = subprocess.run(
            ["node", str(gen_script)],
            cwd=str(STUDIO_DIR),
            capture_output=True,
            text=True,
            timeout=20,
        )
        return res.returncode == 0
    except Exception as e:
        logger.warning(f"SFX generatsiya xatosi: {e}")
        return False


def _build_subtitle_phrases(
    spoken_script: str,
    audio_path: str,
    duration_sec: float,
    fps: int = 30,
    start_frame_offset: int = 5,
) -> list[dict]:
    """
    1-tanlov: faster-whisper (millisekundlik aniq sinxronizatsiya, agar o'rnatilgan bo'lsa).
    2-tanlov: Bo'g'in va tinish belgisi og'irligiga asoslangan aniq 2-3 so'zli o'zbekcha fraza taymingi.
    """
    # 1. Try faster-whisper if installed
    try:
        from faster_whisper import WhisperModel  # type: ignore

        model = WhisperModel("tiny", device="cpu", compute_type="int8")
        segments, _info = model.transcribe(audio_path, language="uz", word_timestamps=True)
        w_list = []
        for seg in segments:
            for w in seg.words or []:
                tok = (w.word or "").strip()
                if tok:
                    w_list.append({"word": tok, "start": float(w.start), "end": float(w.end)})
        if len(w_list) >= 6:
            phrases = []
            bucket = []
            for item in w_list:
                gap = (item["start"] - bucket[-1]["end"]) if bucket else 0.0
                ends_sent = bucket and bucket[-1]["word"][-1:] in ".!?"
                if bucket and (len(bucket) >= 3 or gap > 0.42 or ends_sent):
                    phrases.append(
                        {
                            "startFrame": max(start_frame_offset, round(bucket[0]["start"] * fps)),
                            "endFrame": max(start_frame_offset + 6, round(bucket[-1]["end"] * fps)),
                            "text": " ".join(x["word"] for x in bucket),
                        }
                    )
                    bucket = []
                bucket.append(item)
            if bucket:
                phrases.append(
                    {
                        "startFrame": max(start_frame_offset, round(bucket[0]["start"] * fps)),
                        "endFrame": max(start_frame_offset + 6, round(bucket[-1]["end"] * fps)),
                        "text": " ".join(x["word"] for x in bucket),
                    }
                )
            if phrases:
                logger.info(f"🎯 Faster-Whisper millisekundlik subtitr tayyor ({len(phrases)} fraza).")
                return phrases
    except Exception:
        pass

    # 2. Syllable & punctuation weighted deterministic 2-3 word Uzbek bursts
    raw_tokens = [tok.strip() for tok in (spoken_script or "").split() if tok.strip() and tok.strip() not in ("—", "-", "–", "|")]
    if not raw_tokens:
        return []

    weights = []
    for tok in raw_tokens:
        clean_len = max(2, len(re.sub(r"[^\w\u02bb\u02bc]", "", tok)))
        pause_bonus = 4.0 if tok.endswith((".", "!", "?")) else (1.8 if tok.endswith((",", ":", ";", "—")) else 0.0)
        weights.append(float(clean_len) + pause_bonus)

    total_w = sum(weights) or 1.0
    speech_dur = max(2.0, duration_sec - 0.35)
    phrases = []
    cur_t = start_frame_offset / float(fps)

    i = 0
    while i < len(raw_tokens):
        # 2-3 so'zli tezkor frazalar (tinish belgisida bo'linadi)
        chunk_toks = []
        chunk_w = 0.0
        while i < len(raw_tokens) and len(chunk_toks) < 3:
            tok = raw_tokens[i]
            chunk_toks.append(tok)
            chunk_w += weights[i]
            i += 1
            if tok.endswith((".", "!", "?", ",")) and len(chunk_toks) >= 2:
                break
            if sum(len(t) for t in chunk_toks) >= 18 and len(chunk_toks) >= 2:
                break

        dt = speech_dur * (chunk_w / total_w)
        sf = max(start_frame_offset, round(cur_t * fps))
        ef = max(sf + 8, round((cur_t + dt) * fps) - 1)
        clean_phrase = re.sub(r"\s+", " ", " ".join(chunk_toks)).strip()
        phrases.append({"startFrame": sf, "endFrame": ef, "text": clean_phrase})
        cur_t += dt

    return phrases


def _find_remotion_bin() -> str | None:
    local_bin = STUDIO_DIR / "node_modules" / ".bin" / "remotion"
    if local_bin.exists():
        return str(local_bin)
    # GitHub Actions (ubuntu-latest) da node/npm tayyor — birinchi marta avtomatik npm ci qiladi!
    if STUDIO_DIR.exists() and (STUDIO_DIR / "package.json").exists() and shutil.which("npm"):
        try:
            logger.info("📦 Remotion 3D Studio paketlari avtomatik o'rnatilmoqda (npm ci)...")
            cmd_install = (
                ["npm", "ci", "--no-audit", "--no-fund"]
                if (STUDIO_DIR / "package-lock.json").exists()
                else ["npm", "install", "--no-audit", "--no-fund"]
            )
            res = subprocess.run(
                cmd_install,
                cwd=str(STUDIO_DIR),
                capture_output=True,
                text=True,
                timeout=210,
            )
            if res.returncode == 0 and local_bin.exists():
                logger.info("✅ Remotion 3D Studio tayyor!")
                return str(local_bin)
            logger.warning(f"⚠️ npm install xatolik (code={res.returncode}): {(res.stderr or '')[-250:]}")
        except Exception as e:
            logger.warning(f"⚠️ Remotion auto-install ogohlantirish: {e}")
    if shutil.which("npx") and (STUDIO_DIR / "node_modules").exists():
        return "npx"
    return None


def render_remotion_3d_reel(
    *,
    reel_id: str,
    title: str,
    badge: str,
    category: str,
    spoken_script: str,
    audio_path: str,
    duration_sec: float,
    cover_image_path: str | None,
    shot_paths: dict[str, str],
    demo_plan: dict,
    cards: list[dict],
    metric_title: str = "AI NATIJASI",
    metric_value: str = "10X TEZ",
    metric_sub: str = "Soatlab ish o'rniga soniyalar",
    out_mp4: str | None = None,
) -> str | None:
    """
    Remotion 3D Studio orqali 1080x1920 30fps H.264 videoni render qiladi va -14 LUFS normallashtiradi.
    Agar Remotion o'rnatilmagan bo'lsa None qaytaradi (Python zaxiraga o'tish uchun).
    """
    remotion_bin = _find_remotion_bin()
    if not remotion_bin or not STUDIO_DIR.exists():
        logger.info("ℹ️ remotion_studio/node_modules topilmadi — standart renderer ishlaydi.")
        return None

    if not audio_path or not os.path.exists(audio_path):
        logger.error("❌ Remotion render uchun audio fayl topilmadi!")
        return None

    _ensure_sfx_generated()

    safe_job = re.sub(r"[^A-Za-z0-9_-]", "_", reel_id)[:48]
    job_rel = f"job_{safe_job}"
    job_dir = STUDIO_DIR / "public" / job_rel
    os.makedirs(job_dir, exist_ok=True)
    props_path = STUDIO_DIR / f"props_{safe_job}.json"
    final_mp4 = out_mp4 or os.path.join(IMAGES_DIR, f"{safe_job}_3d.mp4")

    try:
        def _stage(src_p: str | None, dst_name: str) -> str:
            if src_p and os.path.exists(src_p):
                dst = job_dir / dst_name
                shutil.copy2(src_p, dst)
                return f"{job_rel}/{dst_name}"
            return ""

        audio_ext = os.path.splitext(audio_path)[1] or ".wav"
        audio_rel = _stage(audio_path, f"voice{audio_ext}")
        cover_rel = _stage(cover_image_path, "cover.jpg")
        before_rel = _stage(shot_paths.get("before"), "before.jpg")
        action_rel = _stage(shot_paths.get("action"), "action.jpg")
        after_rel = _stage(shot_paths.get("after"), "after.jpg")
        mascot_point_rel = _stage(str(ASSETS_DIR / "doppi_bot_point_right.png"), "mascot_point.png")
        mascot_wave_rel = _stage(str(ASSETS_DIR / "doppi_bot_wave.png"), "mascot_wave.png")

        fps = 30
        total_dur = max(12.0, duration_sec + 0.65)
        duration_frames = int(round(total_dur * fps))
        subtitles = _build_subtitle_phrases(spoken_script, audio_path, duration_sec, fps=fps)

        # Ovozga 0.0ms mos Wav2Lip lab-sinxronizatsiyali boshlovchi videosini yaratish (15fps = 30fps bilan aniq 2:1)
        presenter_synced_rel = ""
        try:
            from lipsync_engine import generate_synced_presenter_video

            synced_dst = job_dir / "presenter_synced.mp4"
            synced_ok = generate_synced_presenter_video(
                audio_path=audio_path,
                total_duration_sec=total_dur,
                out_mp4=str(synced_dst),
                fps=15,
                batch_size=24,
            )
            if synced_ok and synced_dst.exists():
                presenter_synced_rel = f"{job_rel}/presenter_synced.mp4"
        except Exception as ls_err:
            logger.warning(f"⚠️ Lip-sync ogohlantirish (standart sikllar ishlaydi): {ls_err}")

        clean_cards = []
        for c in (cards or [])[:3]:
            clean_cards.append(
                {
                    "name": str(c.get("name", ""))[:46],
                    "tokens": str(c.get("tokens", "Bepul"))[:16],
                    "score": int(c.get("score", 96)),
                }
            )

        def _clip_words(text: str, max_len: int) -> str:
            t = re.sub(r"\s+", " ", (text or "").strip()).strip(":;,—- ")
            if len(t) <= max_len:
                return t
            out = ""
            for w in t.split():
                cand = f"{out} {w}".strip()
                if len(cand) <= max_len:
                    out = cand
                else:
                    break
            return (out or t[:max_len]).strip(":;,—- ")

        props = {
            "durationInFrames": duration_frames,
            "title": _clip_words(title, 66),
            "badge": _clip_words(badge or "AI 3D STUDIO", 16).upper(),
            "category": _clip_words(category or "#BEPUL_AI", 22),
            "beforeLabel": _clip_words(str(demo_plan.get("before_label") or "OLDIN"), 20).upper(),
            "afterLabel": _clip_words(str(demo_plan.get("after_label") or "AI NATIJA"), 20).upper(),
            "livePrompt": _clip_words(str(demo_plan.get("live_prompt") or title), 68),
            "metricTitle": _clip_words(metric_title or "AI NATIJASI", 22).upper(),
            "metricValue": _clip_words(metric_value or str(demo_plan.get("result_badge") or "10X TEZ"), 15).upper(),
            "metricSub": _clip_words(metric_sub or title, 46),
            "cards": clean_cards,
            "subtitles": subtitles,
            "audioFile": audio_rel,
            "coverFile": cover_rel,
            "beforeImageFile": before_rel or after_rel,
            "actionImageFile": action_rel or after_rel,
            "afterImageFile": after_rel or before_rel,
            "mascotPointFile": mascot_point_rel,
            "mascotWaveFile": mascot_wave_rel,
            "presenterSyncedFile": presenter_synced_rel,
        }

        with open(props_path, "w", encoding="utf-8") as pf:
            json.dump(props, pf, ensure_ascii=False, indent=2)

        cmd = (
            [remotion_bin, "render", "src/index.ts", "AiNews3DReel", final_mp4]
            if remotion_bin != "npx"
            else ["npx", "remotion", "render", "src/index.ts", "AiNews3DReel", final_mp4]
        )
        # macOS'da bo'sh joyli papkalarda (masalan 'anti tg chanel') Chromium muammosini oldini olish
        browser_exec = os.getenv("REMOTION_BROWSER_EXECUTABLE", "").strip()
        if not browser_exec and " " in str(STUDIO_DIR):
            for cand in Path("/Users/a1111/.gemini/antigravity/scratch/nega_tv_studio/node_modules/.remotion").glob(
                "**/chrome-headless-shell"
            ):
                if cand.is_file():
                    browser_exec = str(cand)
                    break
        if browser_exec and os.path.exists(browser_exec):
            cmd.append(f"--browser-executable={browser_exec}")
        cmd += [
            f"--props={props_path}",
            "--codec=h264",
            "--crf=17",
            "--pixel-format=yuv420p",
            "--concurrency=2",
            "--log=error",
        ]

        logger.info(f"🚀 Remotion 3D Studio render boshlandi ({duration_frames} kadr @ 30fps)...")
        res = subprocess.run(
            cmd,
            cwd=str(STUDIO_DIR),
            capture_output=True,
            text=True,
            timeout=420,
        )
        if res.returncode != 0 or not os.path.exists(final_mp4) or os.path.getsize(final_mp4) < 80000:
            logger.warning(
                f"⚠️ Remotion 3D render xatolik (code={res.returncode}): "
                f"{(res.stderr or res.stdout or '')[-500:]}"
            )
            return None

        # -14 LUFS broadcast audio loudness normalizatsiyasi
        normalize_video_audio_loudness(final_mp4, target_i=-14.0, target_tp=-1.5, target_lra=11.0)
        logger.info(f"🎬 Remotion 3D Motion Graphics Reel tayyor (-14 LUFS): {final_mp4}")
        return final_mp4
    except Exception as e:
        logger.warning(f"⚠️ Remotion 3D render istisnosi: {e}")
        return None
    finally:
        shutil.rmtree(job_dir, ignore_errors=True)
        if props_path.exists():
            try:
                props_path.unlink()
            except OSError:
                pass
