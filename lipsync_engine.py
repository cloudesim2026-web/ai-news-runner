"""
Wav2Lip-GAN ONNX Real-Time Audio-Driven Lip-Sync Engine (lipsync_engine.py).

Har bir o'zbekcha Gemini 3.1 Flash TTS ovoz fayliga (`voice_*.wav`) moslab
`@aihabaruz` 3D ofis boshlovchisining (`loop_1.mp4`, `loop_2.mp4`, `loop_3.mp4`)
og'iz va lab harakatlarini millisekundlik aniqlikda sinxronlaydi.

Xususiyatlari:
- 100% bepul ($0), GPU va PyTorch talab qilmaydi (`onnxruntime` + `scipy` + `numpy` + `PIL`)
- Birinchi marta ishga tushganda `wav2lip_gan.onnx` (138 MB) modelini Hugging Face'dan
  `data/models/` ga avtomatik yuklab keshlaydi (Git'ga kiritilmaydi)
- Qosh/ko'z shabloni bo'yicha FFT kross-korrelyatsiya bilan bosh harakatini
  (jumladan `loop_2.mp4` da tepaga qaraganda ham) har kadrda pikselma-piksel kuzatadi
- Faqat pastki og'iz/iyak zonasini yumshoq elliptik maska bilan birlashtiradi,
  ko'zlar, soch, monitorlar va `@aihabaruz` neon logosi 100% 720p HD asl holida qoladi.
"""
from __future__ import annotations

import os
import time
import logging
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from typing import Optional

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import signal
from scipy.io import wavfile

from config import DATA_DIR

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parent
PRESENTER_DIR = ROOT_DIR / "remotion_studio" / "public" / "presenter"
MODELS_DIR = Path(DATA_DIR) / "models"
WAV2LIP_GAN_PATH = MODELS_DIR / "wav2lip_gan.onnx"
WAV2LIP_GAN_URL = (
    "https://huggingface.co/bluefoxcreation/Wav2lip-Onnx/resolve/main/wav2lip_gan.onnx"
)

# 1280x720 presenter_studio_master.jpg ichidagi aniq S3FD-standart yuz va qosh/ko'z koordinatalari
BASE_FACE_BOX = (545, 138, 737, 330)  # 192x192 kvadrat (ko'z ~28%, burun ~50%, og'iz ~70%, iyak ~92%)
EYE_TEMPLATE_BOX = (572, 168, 710, 214)  # 138x46 yuqori kontrastli ko'z-qosh shabloni

_ORT_SESSION = None
_MEL_BASIS_CACHE: Optional[np.ndarray] = None


def _ensure_model_downloaded() -> Optional[Path]:
    if WAV2LIP_GAN_PATH.exists() and WAV2LIP_GAN_PATH.stat().st_size > 100_000_000:
        return WAV2LIP_GAN_PATH
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = WAV2LIP_GAN_PATH.with_suffix(".onnx.tmp")
    logger.info("📦 Wav2Lip-GAN ONNX modeli (138 MB) Hugging Face'dan yuklab olinmoqda...")
    try:
        # IPv4 curl (macOS va Ubuntu Actions'da barqaror)
        res = subprocess.run(
            ["curl", "-4", "-L", "-sS", "--max-time", "180", "-o", str(tmp_path), WAV2LIP_GAN_URL],
            capture_output=True,
            text=True,
            timeout=190,
        )
        if res.returncode != 0 or not tmp_path.exists() or tmp_path.stat().st_size < 100_000_000:
            # urllib zaxira
            urllib.request.urlretrieve(WAV2LIP_GAN_URL, str(tmp_path))
        if tmp_path.exists() and tmp_path.stat().st_size > 100_000_000:
            tmp_path.replace(WAV2LIP_GAN_PATH)
            logger.info(f"✅ Wav2Lip-GAN ONNX modeli tayyor: {WAV2LIP_GAN_PATH}")
            return WAV2LIP_GAN_PATH
    except Exception as e:
        logger.warning(f"⚠️ Wav2Lip-GAN modelini yuklab bo'lmadi: {e}")
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
    return None


def _get_session():
    global _ORT_SESSION
    if _ORT_SESSION is not None:
        return _ORT_SESSION
    try:
        import onnxruntime as ort
    except ImportError:
        logger.info("ℹ️ onnxruntime o'rnatilmagan — oddiy presenter sikllari ishlaydi.")
        return None
    model_path = _ensure_model_downloaded()
    if not model_path:
        return None
    opts = ort.SessionOptions()
    cpu_cnt = os.cpu_count() or 4
    opts.intra_op_num_threads = max(2, min(8, cpu_cnt))
    opts.inter_op_num_threads = 1
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    _ORT_SESSION = ort.InferenceSession(
        str(model_path), opts, providers=["CPUExecutionProvider"]
    )
    return _ORT_SESSION


# ── Rasmiy Wav2Lip Slaney Mel-Spectrogram (sof numpy + scipy, librosa talab qilmaydi) ──
def _hz_to_mel_slaney(f: np.ndarray) -> np.ndarray:
    f_sp = 200.0 / 3.0
    min_log_hz, min_log_mel = 1000.0, 1000.0 / f_sp
    logstep = np.log(6.4) / 27.0
    f = np.asarray(f, dtype=np.float64)
    return np.where(
        f >= min_log_hz,
        min_log_mel + np.log(np.maximum(f, 1e-10) / min_log_hz) / logstep,
        f / f_sp,
    )


def _mel_to_hz_slaney(m: np.ndarray) -> np.ndarray:
    f_sp = 200.0 / 3.0
    min_log_hz, min_log_mel = 1000.0, 1000.0 / f_sp
    logstep = np.log(6.4) / 27.0
    m = np.asarray(m, dtype=np.float64)
    return np.where(
        m >= min_log_mel,
        min_log_hz * np.exp(logstep * (m - min_log_mel)),
        f_sp * m,
    )


def _get_mel_basis() -> np.ndarray:
    global _MEL_BASIS_CACHE
    if _MEL_BASIS_CACHE is not None:
        return _MEL_BASIS_CACHE
    sr, n_fft, n_mels, fmin, fmax = 16000, 800, 80, 55.0, 7600.0
    fftfreqs = np.linspace(0.0, sr / 2.0, 1 + n_fft // 2)
    mels = np.linspace(_hz_to_mel_slaney(np.array(fmin)), _hz_to_mel_slaney(np.array(fmax)), n_mels + 2)
    mel_f = _mel_to_hz_slaney(mels)
    fdiff = np.diff(mel_f)
    ramps = mel_f[:, None] - fftfreqs[None, :]
    w = np.zeros((n_mels, len(fftfreqs)), dtype=np.float64)
    for i in range(n_mels):
        w[i] = np.maximum(0.0, np.minimum(-ramps[i] / fdiff[i], ramps[i + 2] / fdiff[i + 1]))
    w *= (2.0 / (mel_f[2 : n_mels + 2] - mel_f[:n_mels]))[:, None]
    _MEL_BASIS_CACHE = w.astype(np.float32)
    return _MEL_BASIS_CACHE


def compute_wav2lip_mel(audio_path: str) -> np.ndarray:
    """Istalgan WAV/MP3 fayldan Wav2Lip standart [80, T] Mel-spektrogramma yasaydi."""
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    fd, tmp_wav = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-i", audio_path, "-ar", "16000", "-ac", "1", tmp_wav],
            check=True,
            timeout=30,
        )
        _sr, pcm = wavfile.read(tmp_wav)
        if pcm.dtype == np.int16:
            wav = pcm.astype(np.float32) / 32768.0
        elif pcm.dtype == np.int32:
            wav = pcm.astype(np.float32) / 2147483648.0
        else:
            wav = pcm.astype(np.float32)
    finally:
        if os.path.exists(tmp_wav):
            os.remove(tmp_wav)

    y = signal.lfilter([1.0, -0.97], [1.0], wav).astype(np.float32)
    y_pad = np.pad(y, (400, 400), mode="reflect")
    win = np.hanning(800).astype(np.float32)
    n_frames = max(1, 1 + (len(y_pad) - 800) // 200)
    frames = np.lib.stride_tricks.as_strided(
        y_pad, shape=(n_frames, 800), strides=(y_pad.strides[0] * 200, y_pad.strides[0])
    )
    D = np.fft.rfft(frames * win[None, :], n=800, axis=1).T
    S = np.dot(_get_mel_basis(), np.abs(D))
    min_level = np.exp(-100.0 / 20.0 * np.log(10.0))
    db = 20.0 * np.log10(np.maximum(min_level, S)) - 20.0
    return np.clip(8.0 * ((db + 100.0) / 100.0) - 4.0, -4.0, 4.0).astype(np.float32)


def _track_head_offset(
    frame_gray: np.ndarray,
    eye_tpl_norm: np.ndarray,
    prev_dx: float,
    prev_dy: float,
) -> tuple[int, int]:
    """
    Haqiqiy Normalizatsiyalangan Kross-Korrelyatsiya (NCC) orqali qosh/ko'z shabloniga
    0-piksel xatolik bilan yopishadi (yorug' fon chetlariga chalg'imaydi!).
    """
    tx1, ty1, tx2, ty2 = EYE_TEMPLATE_BOX
    th, tw = ty2 - ty1, tx2 - tx1
    pad_x, pad_y = 32, 36
    cx1 = max(0, int(tx1 + prev_dx - pad_x))
    cy1 = max(0, int(ty1 + prev_dy - pad_y))
    cx2 = min(frame_gray.shape[1], int(tx2 + prev_dx + pad_x))
    cy2 = min(frame_gray.shape[0], int(ty2 + prev_dy + pad_y))
    patch = frame_gray[cy1:cy2, cx1:cx2].astype(np.float64)
    if patch.shape[0] < th or patch.shape[1] < tw:
        return int(round(prev_dx)), int(round(prev_dy))

    # Integral-style local mean & energy for exact NCC denominator
    tpl = eye_tpl_norm.astype(np.float64)
    n_pix = float(th * tw)
    ones = np.ones((th, tw), dtype=np.float64)
    local_sum = signal.fftconvolve(patch, ones, mode="valid")
    local_sq = signal.fftconvolve(patch * patch, ones, mode="valid")
    local_var = np.maximum(1.0, local_sq - (local_sum * local_sum) / n_pix)
    num = signal.fftconvolve(patch, tpl[::-1, ::-1], mode="valid")
    ncc = num / np.sqrt(local_var * n_pix)

    best_y, best_x = np.unravel_index(int(np.argmax(ncc)), ncc.shape)
    if float(ncc[best_y, best_x]) < 0.35:
        return int(round(prev_dx)), int(round(prev_dy))

    dx = int(np.clip((cx1 + best_x) - tx1, -36, 36))
    dy = int(np.clip((cy1 + best_y) - ty1, -40, 30))
    return dx, dy


def _build_mouth_blend_mask(size: int) -> np.ndarray:
    """
    Faqat og'iz, lab va iyak qismini (burundan pastda: y = 56%..95%) silliq birlashtiruvchi maska.
    Ko'zlar, qoshlar va burun 100% original 720p HD holida saqlanadi!
    """
    mask = Image.new("L", (size, size), 0)
    dr = ImageDraw.Draw(mask)
    dr.ellipse(
        [
            int(size * 0.16),
            int(size * 0.56),
            int(size * 0.84),
            int(size * 0.95),
        ],
        fill=255,
    )
    mask = mask.filter(ImageFilter.GaussianBlur(radius=max(4, size // 22)))
    arr = np.asarray(mask, dtype=np.float32) / 255.0
    arr[: int(size * 0.52), :] = 0.0
    return arr[:, :, None]


def _load_loop_frames(mp4_path: Path, target_fps: int) -> list[np.ndarray]:
    """MP4 studiya siklini 1280x720 RGB kadrlar ro'yxatiga o'qiydi."""
    from moviepy.editor import VideoFileClip

    frames: list[np.ndarray] = []
    with VideoFileClip(str(mp4_path)) as vc:
        dur = float(vc.duration)
        n = max(1, int(round(dur * target_fps)))
        for i in range(n):
            t = min(max(0.0, i / float(target_fps)), max(0.0, dur - 0.04))
            frames.append(vc.get_frame(t).astype(np.uint8))
    return frames


def generate_synced_presenter_video(
    *,
    audio_path: str,
    total_duration_sec: float,
    out_mp4: str,
    fps: int = 18,
    batch_size: int = 24,
) -> Optional[str]:
    """
    Berilgan o'zbekcha audio faylga 100% mos lab-sinxronizatsiyali
    `@aihabaruz` 3D ofis boshlovchisi (1280x720 H.264) videosini yaratadi.

    Sahna xoreografiyasi AiNews3DReel bilan bir xil:
    - 0%..49%: loop_1 (jonli tushuntirish)
    - 49%..74%: loop_2 (tepa 65% Before->After natijaga qarab ishora!)
    - 74%..89%: loop_1 (AI vositalari)
    - 89%..100%: loop_3 (yakuniy iliq tabassum va obuna taklifi)
    """
    if not audio_path or not os.path.exists(audio_path):
        return None
    master_jpg = PRESENTER_DIR / "studio_master.jpg"
    loop_paths = [PRESENTER_DIR / f"loop_{i}.mp4" for i in (1, 2, 3)]
    if not master_jpg.exists() or not all(p.exists() for p in loop_paths):
        logger.info("ℹ️ Presenter studiya kliplari topilmadi — lip-sync o'tkazib yuborildi.")
        return None

    sess = _get_session()
    if sess is None:
        return None

    t_start = time.time()
    try:
        mel = compute_wav2lip_mel(audio_path)
        n_total = max(16, int(round(total_duration_sec * fps)))

        # 3 ta studiya siklini xotiraga o'qish (har biri ~4s @ 18fps = 72 kadr)
        loops_rgb = [_load_loop_frames(p, fps) for p in loop_paths]
        h_vid, w_vid = loops_rgb[0][0].shape[:2]

        # Yopiq og'izli Master referensni video o'lchamiga (1280x720) 1:1 moslash!
        master_im = Image.open(master_jpg).convert("RGB")
        if master_im.size != (w_vid, h_vid):
            master_im = master_im.resize((w_vid, h_vid), Image.Resampling.LANCZOS)
        master_arr = np.asarray(master_im, dtype=np.uint8)
        master_gray = master_arr.mean(axis=2).astype(np.float32)
        tx1, ty1, tx2, ty2 = EYE_TEMPLATE_BOX
        eye_tpl = master_gray[ty1:ty2, tx1:tx2]
        eye_tpl_norm = (eye_tpl - eye_tpl.mean()) / (eye_tpl.std() + 1e-6)

        fx1, fy1, fx2, fy2 = BASE_FACE_BOX
        fw, fh = fx2 - fx1, fy2 - fy1
        ref_crop = master_im.crop(BASE_FACE_BOX).resize((96, 96), Image.Resampling.LANCZOS)
        ref_bgr = np.asarray(ref_crop, dtype=np.float32)[:, :, ::-1] / 255.0
        blend_mask = _build_mouth_blend_mask(fw)

        # Har bir kadr uchun sahnaga mos loop tanlash va bosh pozitsiyasini kuzatish
        base_frames: list[np.ndarray] = []
        boxes: list[tuple[int, int, int, int]] = []
        vid_inputs: list[np.ndarray] = []
        mel_inputs: list[np.ndarray] = []

        mel_idx_mult = 80.0 / float(fps)
        prev_dx, prev_dy = 0.0, 0.0

        # Sahnalar chegarasi (AiNews3DReel bilan sinxron)
        s2_end = int(round(n_total * 0.49))
        s3_end = int(round(n_total * 0.74))
        s4_end = int(round(n_total * 0.89))

        for i in range(n_total):
            if i < s2_end:
                src_loop = loops_rgb[0]
                local_i = i
            elif i < s3_end:
                src_loop = loops_rgb[1]
                local_i = i - s2_end
            elif i < s4_end:
                src_loop = loops_rgb[0]
                local_i = i - s3_end
            else:
                src_loop = loops_rgb[2]
                local_i = i - s4_end

            # Ping-pong silliq sikl (qaytishda sakrash bo'lmasligi uchun)
            L = len(src_loop)
            if L <= 1:
                fr = src_loop[0]
            else:
                cycle = 2 * L - 2
                pos = local_i % cycle
                idx = pos if pos < L else (cycle - pos)
                fr = src_loop[idx]

            gray = fr.mean(axis=2).astype(np.float32)
            dx, dy = _track_head_offset(gray, eye_tpl_norm, prev_dx, prev_dy)
            # Yengil eksponensial silliqlash (titrashsiz barqaror yuz qutisi)
            prev_dx = 0.65 * prev_dx + 0.35 * dx
            prev_dy = 0.65 * prev_dy + 0.35 * dy
            sdx, sdy = int(round(prev_dx)), int(round(prev_dy))

            bx1 = max(0, min(fr.shape[1] - fw, fx1 + sdx))
            by1 = max(0, min(fr.shape[0] - fh, fy1 + sdy))
            bx2, by2 = bx1 + fw, by1 + fh
            boxes.append((bx1, by1, bx2, by2))
            base_frames.append(fr)

            # Target masked crop (bottom half zeroed) + closed-mouth reference crop
            face_im = Image.fromarray(fr[by1:by2, bx1:bx2]).resize((96, 96), Image.Resampling.LANCZOS)
            face_bgr = np.asarray(face_im, dtype=np.float32)[:, :, ::-1] / 255.0
            masked_bgr = face_bgr.copy()
            masked_bgr[48:, :, :] = 0.0
            # Referens sifatida yopiq og'izli master yuz — pauzada lab 100% yopilishi uchun!
            stacked = np.concatenate([masked_bgr, ref_bgr], axis=2)  # (96, 96, 6)
            vid_inputs.append(np.transpose(stacked, (2, 0, 1)))

            # Audio mel oynasi (16 qadam = 200ms kontekst, aniq sinxron offset)
            m_start = max(0, int(round(i * mel_idx_mult)))
            m_chunk = mel[:, m_start : m_start + 16]
            if m_chunk.shape[1] < 16:
                m_chunk = np.pad(
                    m_chunk, ((0, 0), (0, 16 - m_chunk.shape[1])), constant_values=-4.0
                )
            mel_inputs.append(m_chunk[None, :, :])

        # Batch ONNX inference + to'g'ridan-to'g'ri FFmpeg pipe orqali tez MP4 yozish
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        os.makedirs(os.path.dirname(out_mp4) or ".", exist_ok=True)
        h_out, w_out = base_frames[0].shape[:2]
        ff_proc = subprocess.Popen(
            [
                ffmpeg, "-y", "-v", "error",
                "-f", "rawvideo", "-vcodec", "rawvideo",
                "-s", f"{w_out}x{h_out}", "-pix_fmt", "rgb24", "-r", str(fps),
                "-i", "-",
                "-an", "-vcodec", "libx264", "-preset", "veryfast", "-crf", "19",
                "-pix_fmt", "yuv420p", out_mp4,
            ],
            stdin=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        try:
            for start in range(0, n_total, batch_size):
                end = min(n_total, start + batch_size)
                v_batch = np.stack(vid_inputs[start:end], axis=0).astype(np.float32)
                m_batch = np.stack(mel_inputs[start:end], axis=0).astype(np.float32)
                preds = sess.run(["gen"], {"mel": m_batch, "vid": v_batch})[0]

                for j in range(end - start):
                    idx = start + j
                    fr_out = base_frames[idx].copy()
                    bx1, by1, bx2, by2 = boxes[idx]
                    pred_rgb = np.clip(
                        np.transpose(preds[j], (1, 2, 0))[:, :, ::-1] * 255.0, 0, 255
                    ).astype(np.uint8)
                    pred_up = np.asarray(
                        Image.fromarray(pred_rgb).resize((fw, fh), Image.Resampling.LANCZOS),
                        dtype=np.float32,
                    )
                    orig_patch = fr_out[by1:by2, bx1:bx2].astype(np.float32)
                    blended = orig_patch * (1.0 - blend_mask) + pred_up * blend_mask
                    fr_out[by1:by2, bx1:bx2] = np.clip(blended, 0, 255).astype(np.uint8)
                    assert ff_proc.stdin is not None
                    ff_proc.stdin.write(fr_out.tobytes())
        finally:
            if ff_proc.stdin:
                ff_proc.stdin.close()
            err_bytes = ff_proc.stderr.read() if ff_proc.stderr else b""
            ff_rc = ff_proc.wait(timeout=30)

        if ff_rc != 0 or not os.path.exists(out_mp4) or os.path.getsize(out_mp4) < 50_000:
            logger.warning(f"⚠️ Lip-sync FFmpeg xatolik (rc={ff_rc}): {err_bytes.decode('utf-8', 'replace')[-250:]}")
            return None

        elapsed = time.time() - t_start
        logger.info(
            f"👄 Wav2Lip-GAN lab-sinxronizatsiya tayyor ({n_total} kadr @ {fps}fps, {elapsed:.1f}s): {out_mp4}"
        )
        return out_mp4
    except Exception as e:
        logger.warning(f"⚠️ Lip-sync yaratishda xatolik (standart sikllar ishlaydi): {e}")
        return None
