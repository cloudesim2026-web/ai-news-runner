"""
Google Flow (Veo 3.1) 3D Animatsiyali AI Robotlar Reels Yig'uvchi va Nashr Qiluvchi (publish_flow_robot_reel.py).

Google Flow orqali yaratilgan real 9:16 3D animatsiyali MP4 sahnalarni:
1. Gemini 3.1 Flash TTS (aksentsiz Toshkent o'zbek adabiy tili, Charon, 1.15x) ovozi bilan birlashtiradi
2. 1-sahnaning eng tiniq kadrini oq fonli kvadrat editorial obloshkaga soladi
3. Remotion `FlowCinema3DReel` orqali 1080x1920 30fps, SFX-only, OutlinedPunchSubtitle, -14 LUFS MP4 qilib yig'adi
4. `--publish` bayrog'i bilan Instagram (`@aihabaruz`, faqat Reels) ga Buffer orqali joylaydi.
"""
from __future__ import annotations

import os
import re
import json
import time
import shutil
import logging
import argparse
import subprocess
from pathlib import Path

from moviepy.editor import AudioFileClip, VideoFileClip
from PIL import Image

from config import IMAGES_DIR
from hf_ai_engine import generate_news_voiceover, normalize_video_audio_loudness
from remotion_renderer import (
    STUDIO_DIR,
    _build_subtitle_phrases,
    _ensure_sfx_generated,
    _find_remotion_bin,
)
from video_2d_generator import create_2d_explainer_cover
from buffer_poster import post_reel_to_buffer

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


def build_flow_cinema_reel(
    *,
    clip_paths: list[str],
    title: str,
    cover_text: str,
    cover_sub: str,
    script: str,
    caption: str,
    badge: str = "AI ANIMATSIYA",
    top_hook: str = "",
    scene_labels: list[str] | None = None,
    accent_color: str = "#38BDF8",
    voice_path_override: str | None = None,
    reel_id: str | None = None,
    publish: bool = False,
    preview_dir: str | None = None,
) -> str | None:
    valid_clips = [p for p in clip_paths if p and os.path.exists(p)]
    if not valid_clips:
        logger.error("❌ Google Flow MP4 kliplari topilmadi!")
        return None

    rid = reel_id or f"flow_robot_{int(time.time())}"
    safe_job = re.sub(r"[^A-Za-z0-9_-]", "_", rid)[:48]

    # 1. 1-sahnaning eng tiniq kadridan Oq Kvadrat Muqova yaratish
    hero_frame_path = os.path.join(IMAGES_DIR, f"{safe_job}_hero.jpg")
    total_clips_dur = 0.0
    for idx, cp in enumerate(valid_clips):
        with VideoFileClip(cp) as vc:
            total_clips_dur += float(vc.duration)
            if idx == 0:
                t_sample = min(max(0.4, vc.duration * 0.55), max(0.1, vc.duration - 0.15))
                Image.fromarray(vc.get_frame(t_sample)).save(hero_frame_path, quality=94)

    cover_path = os.path.join(IMAGES_DIR, f"{safe_job}_cover.jpg")
    create_2d_explainer_cover(
        cover_text=cover_text,
        cover_sub=cover_sub,
        lang="uz",
        episode_no=int(time.time()) % 900,
        out_path=cover_path,
        badge_text=badge,
        title_for_mascot=title,
        official_image_path=hero_frame_path,
    )

    # 2. Sof O'zbekcha Gemini 3.1 Flash TTS ovozi (Charon, 1.15x, 0% aksent)
    if voice_path_override and os.path.exists(voice_path_override):
        voice_path = voice_path_override
        logger.info(f"🎙 Tayyor Gemini 3.1 Studio TTS ovozi qayta ishlatilmoqda: {voice_path}")
    else:
        voice_path = generate_news_voiceover(
            script=script,
            output_id=safe_job,
            voice_gender="male",
            lang="uz",
            voice_style="Charon",
        )
    if not voice_path or not os.path.exists(voice_path):
        logger.error("🛑 Aksentsiz O'zbekcha Gemini 3.1 TTS ovozi tayyorlanmadi!")
        return None

    with AudioFileClip(voice_path) as ac:
        speech_dur = float(ac.duration)

    # Video davomiyligi: ovoz va kliplar uzunligiga mukammal mos
    final_dur = min(max(speech_dur + 0.45, 10.0), max(total_clips_dur + 0.15, speech_dur + 0.3))
    fps = 30
    dur_frames = int(round(final_dur * fps))

    remotion_bin = _find_remotion_bin()
    if not remotion_bin:
        logger.error("❌ Remotion topilmadi!")
        return None
    _ensure_sfx_generated()

    job_rel = f"job_{safe_job}"
    job_dir = STUDIO_DIR / "public" / job_rel
    os.makedirs(job_dir, exist_ok=True)
    props_path = STUDIO_DIR / f"props_{safe_job}.json"
    out_mp4 = os.path.join(IMAGES_DIR, f"{safe_job}_flow3d.mp4")

    try:
        audio_ext = os.path.splitext(voice_path)[1] or ".wav"
        shutil.copy2(voice_path, job_dir / f"voice{audio_ext}")
        shutil.copy2(cover_path, job_dir / "cover.jpg")

        staged_clips = []
        for idx, cp in enumerate(valid_clips):
            dst_name = f"clip_{idx + 1}.mp4"
            shutil.copy2(cp, job_dir / dst_name)
            staged_clips.append(f"{job_rel}/{dst_name}")

        subtitles = _build_subtitle_phrases(script, voice_path, speech_dur, fps=fps, start_frame_offset=5)

        # Sentence-proportional scene durations so visual cuts hit exactly with narration beats!
        clip_durations = []
        raw_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", (script or "").strip()) if s.strip()]
        n_clips = len(staged_clips)
        if n_clips > 0 and len(raw_sents) >= n_clips:
            # Merge trailing CTA sentence into final clip if there are n_clips+1 sentences
            grouped = raw_sents[: n_clips - 1] + [" ".join(raw_sents[n_clips - 1 :])]
            weights = [max(4, len(re.sub(r"\s+", "", g))) for g in grouped]
            tot_w = float(sum(weights)) or 1.0
            usable = max(60, dur_frames - 4)
            clip_durations = [max(45, int(round(usable * (w / tot_w)))) for w in weights]
            diff = usable - sum(clip_durations)
            clip_durations[-1] = max(45, clip_durations[-1] + diff)

        props = {
            "durationInFrames": dur_frames,
            "title": title,
            "badge": badge.upper()[:16],
            "ctaLine": "OBUNA BO'LING • @aihabaruz",
            "topHook": top_hook.strip(),
            "sceneLabels": [s.strip() for s in (scene_labels or [])],
            "accentColor": accent_color.strip() or "#38BDF8",
            "audioFile": f"{job_rel}/voice{audio_ext}",
            "coverFile": f"{job_rel}/cover.jpg",
            "clipFiles": staged_clips,
            "clipDurationFrames": max(60, dur_frames // max(1, len(staged_clips))),
            "clipDurations": clip_durations,
            "subtitles": subtitles,
        }
        with open(props_path, "w", encoding="utf-8") as pf:
            json.dump(props, pf, ensure_ascii=False, indent=2)

        cmd = (
            [remotion_bin, "render", "src/index.ts", "FlowCinema3DReel", out_mp4]
            if remotion_bin != "npx"
            else ["npx", "remotion", "render", "src/index.ts", "FlowCinema3DReel", out_mp4]
        )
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
            "--crf=22",
            "--pixel-format=yuv420p",
            "--concurrency=2",
            "--log=error",
        ]

        logger.info(f"🎬 Remotion FlowCinema3DReel render boshlandi ({dur_frames} kadr, {len(staged_clips)} ta Google Flow klip)...")
        res = subprocess.run(cmd, cwd=str(STUDIO_DIR), capture_output=True, text=True, timeout=420)
        if res.returncode != 0 or not os.path.exists(out_mp4):
            logger.error(f"❌ FlowCinema3DReel render xatosi: {(res.stderr or res.stdout)[-500:]}")
            return None

        normalize_video_audio_loudness(out_mp4, target_i=-14.0, target_tp=-1.5, target_lra=11.0)
        logger.info(f"✅ Google Flow 3D Animatsiyali Reels tayyor (-14 LUFS): {out_mp4}")

        if preview_dir:
            os.makedirs(preview_dir, exist_ok=True)
            with VideoFileClip(out_mp4) as vc:
                d_v = vc.duration
                for name, ts in (
                    ("flow_final_0_cover.jpg", 0.03),
                    ("flow_final_1_s1.jpg", d_v * 0.16),
                    ("flow_final_2_s2.jpg", d_v * 0.44),
                    ("flow_final_3_s3.jpg", d_v * 0.72),
                    ("flow_final_4_s4.jpg", max(0.5, d_v - 0.8)),
                ):
                    Image.fromarray(vc.get_frame(min(d_v - 0.05, ts))).save(
                        os.path.join(preview_dir, name), quality=92
                    )

        if publish:
            logger.info("📤 Instagram (@aihabaruz) faqat Reels bo'limiga IPv4 orqali joylanmoqda...")
            from config import TELEGRAM_BOT_TOKEN, BUFFER_API_TOKEN, BUFFER_CHANNEL_ID

            ok = False
            founder_cid = os.getenv("FOUNDER_CHAT_ID", "8494094380")
            try:
                r1 = subprocess.run(
                    [
                        "curl", "-4", "-sS", "--max-time", "90",
                        "-F", f"chat_id={founder_cid}",
                        "-F", "disable_notification=true",
                        "-F", f"document=@{out_mp4}",
                        f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendDocument",
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                d1 = json.loads(r1.stdout)
                if d1.get("ok"):
                    msg_id = d1["result"]["message_id"]
                    fid = (d1["result"].get("document") or d1["result"].get("video"))["file_id"]
                    r2 = subprocess.run(
                        ["curl", "-4", "-sS", "--max-time", "20", f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getFile?file_id={fid}"],
                        capture_output=True,
                        text=True,
                        check=True,
                    )
                    fpath = json.loads(r2.stdout)["result"]["file_path"]
                    vid_url = f"https://api.telegram.org/file/bot{TELEGRAM_BOT_TOKEN}/{fpath}"
                    mut = (
                        "mutation CreatePost($input: CreatePostInput!) {"
                        " createPost(input: $input) { __typename"
                        " ... on PostActionSuccess { post { id status } }"
                        " ... on InvalidInputError { message }"
                        " ... on UnexpectedError { message }"
                        " } }"
                    )
                    payload = json.dumps(
                        {
                            "query": mut,
                            "variables": {
                                "input": {
                                    "channelId": BUFFER_CHANNEL_ID,
                                    "text": caption,
                                    "assets": [{"video": {"url": vid_url, "metadata": {"thumbnailOffset": 0}}}],
                                    "mode": "shareNow",
                                    "schedulingType": "automatic",
                                    "needsApproval": False,
                                    "metadata": {"instagram": {"type": "reel", "shouldShareToFeed": False}},
                                }
                            },
                        }
                    )
                    r3 = subprocess.run(
                        [
                            "curl", "-4", "-sS", "--max-time", "120",
                            "-X", "POST", "https://api.buffer.com/graphql",
                            "-H", f"Authorization: Bearer {BUFFER_API_TOKEN}",
                            "-H", "Content-Type: application/json",
                            "-d", payload,
                        ],
                        capture_output=True,
                        text=True,
                        check=True,
                    )
                    ok = "PostActionSuccess" in r3.stdout
                    subprocess.run(
                        ["curl", "-4", "-sS", "--max-time", "15", "-X", "POST", f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/deleteMessage", "-d", f"chat_id={founder_cid}&message_id={msg_id}"],
                        capture_output=True,
                    )
            except Exception as pub_err:
                logger.warning(f"IPv4 publish xatosi, zaxira buffer_poster ga o'tilmoqda: {pub_err}")

            if not ok:
                ok = post_reel_to_buffer(
                    video_path=out_mp4,
                    caption=caption,
                    cover_path=cover_path,
                    share_to_feed=False,
                    post_story=True,
                )
            if ok:
                logger.info("🎉 Google Flow 3D AI Robotlar Reels Instagramga muvaffaqiyatli chiqdi!")
            else:
                logger.error("❌ Buffer orqali Instagramga yuklashda xatolik!")
                return None

        return out_mp4
    finally:
        shutil.rmtree(job_dir, ignore_errors=True)
        for tmp_p in (props_path, hero_frame_path):
            if tmp_p and os.path.exists(str(tmp_p)):
                try:
                    os.remove(str(tmp_p))
                except OSError:
                    pass


def main():
    parser = argparse.ArgumentParser(description="Build & publish a Google Flow 3D AI Robots Reel")
    parser.add_argument("--clips", nargs="+", required=True, help="Downloaded Google Flow MP4 clip paths")
    parser.add_argument("--title", required=True)
    parser.add_argument("--cover-text", required=True)
    parser.add_argument("--cover-sub", default="Kelajak texnologiyalari • @aihabaruz")
    parser.add_argument("--script", required=True)
    parser.add_argument("--caption", required=True)
    parser.add_argument("--badge", default="AI ANIMATSIYA")
    parser.add_argument("--top-hook", default="", help="Big top-third visual hook for Scene 1")
    parser.add_argument("--scene-labels", default="", help="Pipe-separated per-scene top callouts, e.g. 'HOOK|0.2 SONIYA|XATOLIK|16 BELGI'")
    parser.add_argument("--accent-color", default="#38BDF8", help="Karaoke active-word highlight hex color")
    parser.add_argument("--voice-path", default=None, help="Optional pre-generated Gemini 3.1 Uzbek WAV path")
    parser.add_argument("--reel-id", default=None)
    parser.add_argument("--preview-dir", default=None)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()

    labels = [x.strip() for x in args.scene_labels.split("|")] if args.scene_labels else []

    out = build_flow_cinema_reel(
        clip_paths=args.clips,
        title=args.title,
        cover_text=args.cover_text,
        cover_sub=args.cover_sub,
        script=args.script,
        caption=args.caption,
        badge=args.badge,
        top_hook=args.top_hook,
        scene_labels=labels,
        accent_color=args.accent_color,
        voice_path_override=args.voice_path,
        reel_id=args.reel_id,
        publish=args.publish,
        preview_dir=args.preview_dir,
    )
    if not out:
        raise SystemExit(1)
    print("FLOW_REEL_OK:", out)


if __name__ == "__main__":
    main()
