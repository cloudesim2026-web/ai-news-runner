"""
3D Silliq Milliy Robot Boshlovchi ("Do'ppi-Bot") — Jonli Gapiruvchi (Audio Lip-Sync)
va Qo'llarini Qimirlatib Tushuntiruvchi 3D Rig + Mavzuga Mos Animatsion Sahnalar Moduli.

Asosiy imkoniyatlar:
1. Haqiqiy Audio-Sinxron Gapirish (25fps Real-Time Lip-Sync):
   - Diktor ovozining (voice_path) har bir bo'g'in va tovush balandligi (RMS envelope) o'qib olinadi.
   - Do'ppi-Botning yaltiroq qora ekran-yuzidagi (visor) 3D moviy og'zi har bir aytilgan so'zga
     100% mos ochilib-yopiladi, pauzada esa yoqimli tabassum qiladi.
2. Jonli Qimirlaydigan 3D Qo'llar va Ko'z Pirpiratish:
   - Tanadan alohida ajratilgan haqiqiy 3D Pixar qo'llari (rig_hand_open_l/r, rig_hand_point_l/r, rig_hand_side_l/r)
     gap ohangiga mos ravishda doimiy harakatlanadi, salomlashadi va ekrandagi faktlarni ko'rsatadi!
   - U endi ma'nosiz u yoqdan bu yoqqa uchib yurmaydi — haqiqiy teleboshlovchi kabi o'z sahnasida turib,
     qo'llarini jonli qimirlatib har bir videoni tushuntirib beradi!
"""
from __future__ import annotations

import os
import wave
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")

_RAW_CACHE: dict[str, Image.Image] = {}
_SCALED_CACHE: dict[tuple[str, int], Image.Image] = {}


def _get_font(size: int, heavy: bool = True):
    paths = (
        [
            "/System/Library/Fonts/Supplemental/Arial Black.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ]
        if heavy
        else [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
    )
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _get_asset(fname: str, target_h: int) -> Image.Image | None:
    q_h = max(24, int(round(target_h / 2.0) * 2))
    key = (fname, q_h)
    if key in _SCALED_CACHE:
        return _SCALED_CACHE[key]
    if fname not in _RAW_CACHE:
        p = os.path.join(ASSETS_DIR, fname)
        if not os.path.exists(p):
            return None
        _RAW_CACHE[fname] = Image.open(p).convert("RGBA")
    raw = _RAW_CACHE[fname]
    ratio = q_h / float(raw.height)
    nw = max(16, int(round(raw.width * ratio)))
    scaled = raw.resize((nw, q_h), Image.Resampling.LANCZOS)
    if len(_SCALED_CACHE) > 96:
        _SCALED_CACHE.clear()
    _SCALED_CACHE[key] = scaled
    return scaled


def extract_audio_envelope(
    audio_path: str | None,
    duration: float,
    fps: int = 25,
    start_offset: float = 0.18,
) -> np.ndarray:
    """
    Ovoz faylidan har bir video kadri (1/fps soniya) uchun [0.0 .. 1.0] oralig'idagi
    haqiqiy nutq energiyasini (lip-sync og'iz ochilish darajasini) hisoblab beradi.
    """
    n_frames = max(10, int(math.ceil(duration * fps)) + 5)
    env = np.zeros(n_frames, dtype=np.float32)

    if not audio_path or not os.path.exists(audio_path):
        # Agar test rejimida audio bo'lmasa, tabiiy ritmik nutq simulyatsiyasi
        for i in range(n_frames):
            t = i / float(fps)
            env[i] = max(0.0, math.sin(t * 14.0) * 0.55 + math.sin(t * 6.3) * 0.45)
        return np.clip(env, 0.0, 1.0)

    try:
        samples = None
        sr = 24000
        if audio_path.lower().endswith(".wav"):
            with wave.open(audio_path, "rb") as wf:
                sr = wf.getframerate()
                n_ch = wf.getnchannels()
                raw_bytes = wf.readframes(wf.getnframes())
                arr = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32)
                if n_ch > 1:
                    arr = arr.reshape(-1, n_ch).mean(axis=1)
                samples = arr / 32768.0
        else:
            from moviepy.editor import AudioFileClip

            with AudioFileClip(audio_path) as ac:
                sr = 22050
                arr = ac.to_soundarray(fps=sr)
                if arr.ndim > 1:
                    arr = arr.mean(axis=1)
                samples = arr.astype(np.float32)

        if samples is not None and len(samples) > 100:
            win = max(1, int(sr / float(fps)))
            start_frame = int(round(start_offset * fps))
            raw_rms = []
            for fi in range(n_frames):
                ai = fi - start_frame
                if ai < 0:
                    raw_rms.append(0.0)
                    continue
                s0 = ai * win
                s1 = min(len(samples), s0 + win)
                if s0 >= len(samples) or s1 <= s0:
                    raw_rms.append(0.0)
                else:
                    chunk = samples[s0:s1]
                    raw_rms.append(float(np.sqrt(np.mean(chunk * chunk))))

            rms_arr = np.array(raw_rms, dtype=np.float32)
            non_zero = rms_arr[rms_arr > 0.005]
            ref = float(np.percentile(non_zero, 90)) if len(non_zero) > 5 else 0.12
            ref = max(ref, 0.02)
            norm = np.clip((rms_arr - 0.008) / ref, 0.0, 1.0) ** 0.78

            # Yumshoq bo'g'in artikulyatsiyasi (tez ochilib, silliq yopiladi)
            smoothed = np.zeros_like(norm)
            prev = 0.0
            for i, val in enumerate(norm):
                if val > prev:
                    prev = 0.68 * val + 0.32 * prev
                else:
                    prev = 0.42 * val + 0.58 * prev
                smoothed[i] = 0.0 if prev < 0.05 else prev
            return np.clip(smoothed, 0.0, 1.0)
    except Exception:
        pass

    return env


def _draw_visor_mouth(
    torso_work: Image.Image,
    mouth_cx: int,
    mouth_cy: int,
    scale_ratio: float,
    mouth_open: float,
    t: float,
) -> None:
    """
    3D Do'ppi-Botning qora oyna-yuzida (visor) ko'zlarining neon-moviy rangiga 100% mos
    jonli gapiruvchi 3D LED og'iz chizadi (2x supersampling + neon glow bilan).
    """
    s = scale_ratio
    pad = max(28, int(68 * s))
    box_w, box_h = pad * 2, pad * 2

    ss = 2
    glow = Image.new("RGBA", (box_w * ss, box_h * ss), (0, 0, 0, 0))
    crisp = Image.new("RGBA", (box_w * ss, box_h * ss), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    cd = ImageDraw.Draw(crisp)

    cx, cy = pad * ss, pad * ss
    u = s * ss

    cyan_bright = (115, 252, 255, 255)
    cyan_mid = (0, 226, 255, 255)
    cyan_glow = (0, 218, 255, 145)
    cavity_dark = (7, 42, 68, 255)
    tongue_teal = (28, 215, 235, 235)

    if mouth_open < 0.06:
        # Tinch / pauza paytida: yoqimli 3D neon tabassum yoyi (‿)
        rw, rh = max(6, int(21 * u)), max(4, int(13 * u))
        w_line = max(3, int(7.5 * u))
        gd.arc([(cx - rw, cy - rh), (cx + rw, cy + rh)], start=14, end=166, fill=cyan_glow, width=w_line + 6)
        cd.arc([(cx - rw, cy - rh), (cx + rw, cy + rh)], start=16, end=164, fill=cyan_bright, width=w_line)
    else:
        # Gapirayotgan paytda: tovush balandligi va unli harf ritmiga mos jonli 3D og'iz!
        vowel_shape = 0.72 + 0.28 * math.sin(t * 21.0)
        mw = max(8, int((17 + 13 * mouth_open * vowel_shape) * u))
        mh = max(5, int((5 + 22 * mouth_open) * u))

        # Tashqi yumshoq neon yorug'lik
        gd.rounded_rectangle(
            [(cx - mw - 4, cy - mh // 2 - 4), (cx + mw + 4, cy + mh + 4)],
            radius=max(6, int(14 * u)),
            fill=cyan_glow,
        )

        if mouth_open > 0.52 and vowel_shape < 0.76:
            # Kuchli "O / U" unlisi — chiroyli oval og'izcha
            cd.ellipse(
                [(cx - int(mw * 0.82), cy - int(mh * 0.55)), (cx + int(mw * 0.82), cy + int(mh * 0.92))],
                fill=cavity_dark,
                outline=cyan_bright,
                width=max(3, int(5.5 * u)),
            )
            # Ichki moviy tovush yoyi
            tw_in = max(4, int(mw * 0.45))
            cd.ellipse(
                [(cx - tw_in, cy + int(mh * 0.18)), (cx + tw_in, cy + int(mh * 0.72))],
                fill=tongue_teal,
            )
        else:
            # Xushchaqchaq "D" shaklidagi so'zlashuvchi 3D og'iz
            y_top = cy - int(mh * 0.35)
            y_bot = cy + int(mh * 0.95)
            cd.chord(
                [(cx - mw, y_top - int(mh * 0.35)), (cx + mw, y_bot)],
                start=0,
                end=180,
                fill=cavity_dark,
                outline=cyan_bright,
                width=max(3, int(5.2 * u)),
            )
            # Ichki yorqin tilcha / ovoz nuri
            in_w = max(4, int(mw * 0.58))
            in_top = cy + int(mh * 0.22)
            if y_bot - 4 > in_top:
                cd.chord(
                    [(cx - in_w, in_top), (cx + in_w, y_bot - 3)],
                    start=0,
                    end=180,
                    fill=tongue_teal,
                )
            # Ustki chiziqni tiniqlashtirish
            cd.line([(cx - mw + 2, (y_top - int(mh * 0.35) + y_bot) // 2), (cx + mw - 2, (y_top - int(mh * 0.35) + y_bot) // 2)], fill=cyan_mid, width=max(2, int(4.5 * u)))

    glow_1x = glow.filter(ImageFilter.GaussianBlur(5.0)).resize((box_w, box_h), Image.Resampling.LANCZOS)
    crisp_1x = crisp.resize((box_w, box_h), Image.Resampling.LANCZOS)

    px, py = mouth_cx - pad, mouth_cy - pad
    torso_work.alpha_composite(glow_1x, dest=(max(0, px), max(0, py)))
    torso_work.alpha_composite(crisp_1x, dest=(max(0, px), max(0, py)))


def render_talking_3d_doppi_bot(
    base_img: Image.Image,
    cx: int,
    cy: int,
    t: float = 0.0,
    scale: float = 1.0,
    mouth_open: float = 0.0,
    gesture_mode: str = "greet_explain",
    point_dir: str = "right",
    draw_shadow: bool = False,
    show_badge: bool = False,
    badge_label: str = "DO'PPI-BOT",
) -> None:
    """
    Asosiy 3D Boshlovchi Do'ppi-Botni:
    - Ovozga 100% mos qimirlaydigan neon og'iz (mouth_open),
    - Tabiiy pirpiraydigan yulduzli ko'zlar,
    - Nutq ritmi bilan jonli qimirlaydigan va ko'rsatadigan IKKI 3D QO'L bilan chizadi!

    gesture_mode:
      - 'greet_explain': Boshida qo'l silkitib salomlashadi, so'ng bir qo'li bilan sahnani ko'rsatib ikkinchi qo'li bilan gapiradi
      - 'present_active': Ekrandagi diagramma yoki kartalarni ko'rsatib, ikki qo'lini qimirlatib tushuntiradi
      - 'celebrate': Quvonib ikki qo'lini ko'tarib silkitadi
      - 'static_card': Telegram / Karusel / Muqova suratlari uchun tiniq 3D poza
    """
    torso_h = max(64, int(330 * scale))
    # Tabiiy ko'z pirpiratish (har ~2.8 soniyada 0.15s davomida yumshoq ko'z qisadi)
    is_blinking = gesture_mode != "static_card" and ((t + 0.7) % 2.85) > 2.69

    torso_fname = "rig_torso_blink.png" if is_blinking else "rig_torso_base.png"
    torso_sp = _get_asset(torso_fname, torso_h)
    if torso_sp is None:
        return

    # Asl rig_torso_base.png o'lchami (426, 689), og'iz markazi (213, 301)
    s_ratio = torso_h / 689.0
    torso_work = torso_sp.copy()
    m_cx = int(round(213 * s_ratio))
    m_cy = int(round(301 * s_ratio))
    _draw_visor_mouth(torso_work, m_cx, m_cy, s_ratio, mouth_open, t)

    # Boshlovchi nafas olishi va gapirganda yengil jonli tebranishi (endilikda u yoqdan bu yoqqa qochib ketmaydi!)
    talk_energy = 0.30 + 0.70 * min(1.0, mouth_open * 1.25)
    bob_y = int(math.sin(t * 3.6) * 5.5 * scale - mouth_open * 4.0 * scale) if gesture_mode != "static_card" else 0
    draw_cy = cy + bob_y

    body_tilt = (
        math.sin(t * 4.4) * (1.8 + 3.2 * talk_energy)
        if gesture_mode != "static_card"
        else (-4.0 if point_dir == "left" else 4.0)
    )

    # ─── 3D QO'LLAR KINEMATIKASI (IKKALA QO'L DOIMIY JONLI QIMIRLAYDI!) ───
    hand_open_h = max(24, int(round(184 * s_ratio * 1.06)))
    hand_point_h = max(22, int(round(117 * s_ratio * 1.12)))
    hand_side_h = max(24, int(round(195 * s_ratio * 1.02)))

    beat1 = math.sin(t * 7.8) * talk_energy
    beat2 = math.cos(t * 6.2) * talk_energy
    wave_osc = math.sin(t * 11.5)

    tw = torso_work.width
    th = torso_work.height

    # Yelka tayanch nuqtalari (ekran koordinatasida)
    sh_lx = cx - int(tw * 0.54)
    sh_rx = cx + int(tw * 0.54)
    sh_y = draw_cy + int(th * 0.04)

    if gesture_mode == "static_card":
        if point_dir == "left":
            l_hand = _get_asset("rig_hand_point_l.png", hand_point_h)
            r_hand = _get_asset("rig_hand_open_r.png", hand_open_h)
            lx, ly, l_rot = sh_lx - int(18 * scale), sh_y - int(16 * scale), 8.0
            rx, ry, r_rot = sh_rx + int(10 * scale), sh_y - int(28 * scale), -10.0
        elif point_dir == "wave":
            l_hand = _get_asset("rig_hand_side_l.png", hand_side_h)
            r_hand = _get_asset("rig_hand_open_r.png", hand_open_h)
            lx, ly, l_rot = sh_lx - int(4 * scale), sh_y + int(34 * scale), 4.0
            rx, ry, r_rot = sh_rx + int(14 * scale), sh_y - int(44 * scale), -14.0
        else:
            l_hand = _get_asset("rig_hand_open_l.png", hand_open_h)
            r_hand = _get_asset("rig_hand_point_r.png", hand_point_h)
            lx, ly, l_rot = sh_lx - int(10 * scale), sh_y - int(26 * scale), 10.0
            rx, ry, r_rot = sh_rx + int(18 * scale), sh_y - int(16 * scale), -8.0

    elif gesture_mode == "celebrate":
        l_hand = _get_asset("rig_hand_open_l.png", hand_open_h)
        r_hand = _get_asset("rig_hand_open_r.png", hand_open_h)
        lx = sh_lx - int(16 * scale)
        ly = sh_y - int((52 + 16 * abs(wave_osc)) * scale)
        l_rot = 22.0 * wave_osc
        rx = sh_rx + int(16 * scale)
        ry = sh_y - int((52 + 16 * abs(wave_osc)) * scale)
        r_rot = -22.0 * wave_osc

    elif gesture_mode == "greet_explain" and t < 1.35:
        # Videoning ilk 1.35 soniyasida: salomlashib o'ng 3D kaftini jonli silkitadi!
        l_hand = _get_asset("rig_hand_open_l.png", hand_open_h)
        r_hand = _get_asset("rig_hand_open_r.png", hand_open_h)
        lx = sh_lx - int(8 * scale)
        ly = sh_y + int((10 - 14 * beat1) * scale)
        l_rot = 12.0 * beat2
        rx = sh_rx + int((18 + 8 * wave_osc) * scale)
        ry = sh_y - int((48 + 10 * abs(wave_osc)) * scale)
        r_rot = 24.0 * wave_osc

    else:
        # Asosiy Boshlovchi Tushuntirish Rejimi:
        # Yo'nalishga qarab bir qo'li bilan sahnani/kartani ko'rsatadi (va vaqti-vaqti bilan ochiq kaftga almashadi),
        # ikkinchi qo'li esa nutq ohangiga mos ravishda doimiy ritmik qimirlab tushuntiradi!
        switch_open = (int(t * 0.65) % 3) == 2
        if point_dir == "left":
            l_hand = _get_asset("rig_hand_open_l.png" if switch_open else "rig_hand_point_l.png", hand_open_h if switch_open else hand_point_h)
            r_hand = _get_asset("rig_hand_open_r.png", hand_open_h)
            lx = sh_lx - int((22 + 14 * abs(beat1)) * scale)
            ly = sh_y - int((18 + 18 * beat1) * scale)
            l_rot = 14.0 * beat1 + 8.0
            rx = sh_rx + int((10 + 8 * beat2) * scale)
            ry = sh_y - int((12 + 22 * beat2) * scale)
            r_rot = -16.0 * beat2
        else:
            l_hand = _get_asset("rig_hand_open_l.png", hand_open_h)
            r_hand = _get_asset("rig_hand_open_r.png" if switch_open else "rig_hand_point_r.png", hand_open_h if switch_open else hand_point_h)
            lx = sh_lx - int((10 + 8 * beat2) * scale)
            ly = sh_y - int((14 + 22 * beat2) * scale)
            l_rot = 16.0 * beat2
            rx = sh_rx + int((22 + 14 * abs(beat1)) * scale)
            ry = sh_y - int((18 + 18 * beat1) * scale)
            r_rot = -14.0 * beat1 - 6.0

    # Pastki 3D reaktiv uchish halqasi va yumshoq soya
    overlay = Image.new("RGBA", base_img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)

    jet_y = draw_cy + int(th * 0.45)
    ring_phase = (t * 1.9) % 1.0
    rw_r = int((26 + ring_phase * 26) * scale)
    rh_r = max(4, int((7 + ring_phase * 5) * scale))
    r_alpha = int(170 * (1.0 - ring_phase))
    od.ellipse(
        [(cx - rw_r, jet_y - rh_r), (cx + rw_r, jet_y + rh_r)],
        outline=(0, 235, 255, r_alpha),
        width=max(2, int(3 * scale)),
    )
    # Gapirayotganda robot atrofida nozik ovoz-energiya halqasi miltillaydi
    if mouth_open > 0.22 and gesture_mode != "static_card":
        aura_r = int((tw * 0.52) + mouth_open * 18 * scale)
        od.ellipse(
            [(cx - aura_r, draw_cy - int(th * 0.42)), (cx + aura_r, draw_cy + int(th * 0.36))],
            outline=(0, 235, 255, int(75 * mouth_open)),
            width=max(2, int(3 * scale)),
        )

    if draw_shadow:
        sh_w = int(66 * scale)
        sh_h = max(6, int(13 * scale))
        sh_y_bot = draw_cy + int(th * 0.53)
        od.ellipse([(cx - sh_w, sh_y_bot - sh_h), (cx + sh_w, sh_y_bot + sh_h)], fill=(15, 28, 58, 52))

    # Korpus va 2 ta 3D qo'lni burchak ostida silliq joylashtirish
    torso_rot = (
        torso_work.rotate(-body_tilt, resample=Image.Resampling.BICUBIC, expand=True)
        if abs(body_tilt) > 0.5
        else torso_work
    )

    def _paste_rgba(dst: Image.Image, sp: Image.Image | None, px_c: int, py_c: int, deg: float):
        if sp is None:
            return
        sp_r = sp.rotate(-deg, resample=Image.Resampling.BICUBIC, expand=True) if abs(deg) > 0.6 else sp
        dst.paste(sp_r, (int(px_c - sp_r.width // 2), int(py_c - sp_r.height // 2)), sp_r)

    work_canvas = base_img.convert("RGBA") if base_img.mode != "RGBA" else base_img
    work_canvas.alpha_composite(overlay)

    # Avval tana, so'ng oldingi planda jonli 3D qo'llar (qo'llar tana ustida erkin harakatlanishi uchun!)
    work_canvas.paste(
        torso_rot,
        (int(cx - torso_rot.width // 2), int(draw_cy - torso_rot.height // 2)),
        torso_rot,
    )
    _paste_rgba(work_canvas, l_hand, lx, ly, l_rot)
    _paste_rgba(work_canvas, r_hand, rx, ry, r_rot)

    if show_badge:
        f_b = _get_font(max(16, int(20 * scale)))
        d_b = ImageDraw.Draw(work_canvas)
        bw = int(d_b.textlength(badge_label, font=f_b)) + 28
        bx1 = cx - bw // 2
        by1 = draw_cy + int(th * 0.48)
        d_b.rounded_rectangle([(bx1 + 3, by1 + 3), (bx1 + bw + 3, by1 + 34 + 3)], radius=14, fill=(10, 16, 32, 220))
        d_b.rounded_rectangle([(bx1, by1), (bx1 + bw, by1 + 34)], radius=14, fill=(0, 229, 255, 245), outline=(10, 16, 32, 255), width=3)
        d_b.text((bx1 + 14, by1 + 5), badge_label, font=f_b, fill=(10, 16, 32, 255))

    if base_img.mode != "RGBA":
        base_img.paste(work_canvas.convert("RGB"))


# Orqaga moslik uchun: eski chaqiruvlar (carousel_generator, cover_generator, reel_generator)
# endi avtomatik ravishda yangi 3D bo'g'inli gapiruvchi Do'ppi-Botni ishlatadi!
def render_3d_doppi_bot(
    base_img: Image.Image,
    cx: int,
    cy: int,
    t: float = 0.0,
    scale: float = 1.0,
    pose: str = "point_right",
    tilt_deg: float = 0.0,
    vx: float = 0.0,
    draw_shadow: bool = False,
    mouth_open: float | None = None,
) -> None:
    is_static = t < 1.0 and vx == 0.0 and mouth_open is None
    if pose in ("point_left", "explain_left"):
        p_dir = "left"
        g_mode = "static_card" if is_static else "present_active"
    elif pose in ("wave", "celebrate"):
        p_dir = "wave"
        g_mode = "static_card" if is_static else "celebrate"
    else:
        p_dir = "right"
        g_mode = "static_card" if is_static else "present_active"

    m_val = 0.0 if is_static else (mouth_open if mouth_open is not None else max(0.0, 0.55 * abs(math.sin(t * 12.0))))
    render_talking_3d_doppi_bot(
        base_img=base_img,
        cx=cx,
        cy=cy,
        t=t,
        scale=scale,
        mouth_open=m_val,
        gesture_mode=g_mode,
        point_dir=p_dir,
        draw_shadow=draw_shadow,
    )


def draw_doppi_bot(
    base_img: Image.Image,
    cx: int,
    cy: int,
    t: float = 0.0,
    scale: float = 1.0,
    pose: str = "explain_right",
    speaking: bool = True,
    tilt_deg: float = 0.0,
    vx: float = 0.0,
    draw_shadow: bool = False,
) -> None:
    m_val = max(0.0, 0.6 * abs(math.sin(t * 12.0))) if speaking else 0.0
    render_3d_doppi_bot(
        base_img=base_img,
        cx=cx,
        cy=cy,
        t=t,
        scale=scale,
        pose=pose,
        draw_shadow=draw_shadow,
        mouth_open=m_val,
    )


def _smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def pick_story_scene_kind(title: str, summary: str = "") -> str:
    """Mavzuga qarab qaysi jonli animatsion sahna chizilishini tanlaydi."""
    txt = f"{title} {summary}".lower()
    if any(k in txt for k in ("kompyuter", "computer", "noutbuk", "laptop", "miya", "brain", "kod", "code", "dastur", "app", "excel", "prompt")):
        return "computer_brain"
    if any(
        k in txt
        for k in (
            "maxfiy",
            "secret",
            "qoch",
            "escape",
            "taqiq",
            "hack",
            "aldadi",
            "chess",
            "shaxmat",
        )
    ):
        return "secret_code"
    if any(
        k in txt
        for k in (
            "telefon",
            "smartfon",
            "phone",
            "wifi",
            "direct",
            "mijoz",
            "employee",
            "xodim",
            "8k",
            "ovoz",
            "voice",
            "cloned",
            "avatar",
            "egizak",
            "english",
            "ingliz",
            "logo",
        )
    ):
        return "phone_ai"
    if any(k in txt for k in ("gpu", "colossus", "kvant", "quantum", "server", "benchmark")):
        return "quantum_gpu"
    if any(k in txt for k in ("robot", "humanoid", "salto", "kasblar", "jobs", "musiqa", "music", "radio", "faceless")):
        return "robot_portal"
    return "computer_brain"


def draw_story_animation(
    draw: ImageDraw.ImageDraw,
    base_img: Image.Image,
    cx: int,
    cy: int,
    t: float,
    progress_0_to_1: float,
    kind: str = "computer_brain",
    lang: str = "uz",
    scale: float = 1.0,
) -> None:
    """Videoning sahna ekranida mavzuga mos ochiluvchi va jonli harakatlanuvchi animatsion sahna."""
    p = max(0.0, min(1.0, progress_0_to_1))
    ink = (14, 22, 42)

    if kind == "phone_ai":
        open_r = _smoothstep(min(1.0, p / 0.25))
        scan_r = (t * 0.95) % 1.0
        pw = int(230 * scale)
        ph = max(36, int(330 * scale * open_r))
        x1, y1, x2, y2 = cx - pw // 2, cy - ph // 2, cx + pw // 2, cy + ph // 2

        draw.rounded_rectangle([(x1 + 8, y1 + 10), (x2 + 8, y2 + 10)], radius=34, fill=ink)
        draw.rounded_rectangle([(x1, y1), (x2, y2)], radius=34, fill=(28, 38, 68), outline=ink, width=5)

        if open_r > 0.5:
            sx1, sy1, sx2, sy2 = x1 + 14, y1 + 22, x2 - 14, y2 - 22
            draw.rounded_rectangle([(sx1, sy1), (sx2, sy2)], radius=22, fill=(14, 24, 52))
            draw.rounded_rectangle([(sx1 + 14, sy1 + 24), (sx2 - 36, sy1 + 78)], radius=14, fill=(45, 62, 102))
            f_sm = _get_font(max(16, int(19 * scale)), heavy=False)
            draw.text((sx1 + 26, sy1 + 38), "DM: Narxi qancha?" if lang == "uz" else "DM: Price & info?", font=f_sm, fill=(220, 235, 255))

            ans_col = (16, 185, 129) if p > 0.35 else (0, 195, 255)
            draw.rounded_rectangle([(sx1 + 24, sy1 + 98), (sx2 - 12, sy1 + 178)], radius=16, fill=ans_col, outline=ink, width=3)
            lbl = "AI 24/7 JAVOB!" if lang == "uz" else "AI 30+ LANG!"
            draw.text((sx1 + 36, sy1 + 124), lbl, font=_get_font(max(17, int(20 * scale))), fill=(10, 20, 32))

            ly = int(sy1 + 16 + (sy2 - sy1 - 32) * scan_r)
            draw.line([(sx1 + 6, ly), (sx2 - 6, ly)], fill=(0, 245, 255), width=5)
            for si in range(4):
                ang = t * 2.4 + si * (math.pi / 2)
                ox = cx + int(math.cos(ang) * (pw * 0.72))
                oy = cy + int(math.sin(ang) * (ph * 0.42))
                draw.ellipse([(ox - 8, oy - 8), (ox + 8, oy + 8)], fill=(255, 214, 10) if si % 2 == 0 else (0, 229, 255))
        return

    if kind == "secret_code":
        open_r = _smoothstep(min(1.0, p / 0.25))
        bw, bh = int(145 * scale), max(28, int(175 * scale * open_r))
        lx = cx - int(155 * scale)
        rx = cx + int(155 * scale)
        for bx, col_scr, tag in ((lx, (0, 220, 255), "AI #1"), (rx, (255, 77, 109), "AI #2")):
            draw.rounded_rectangle([(bx - bw // 2 + 6, cy - bh // 2 + 8), (bx + bw // 2 + 6, cy + bh // 2 + 8)], radius=22, fill=ink)
            draw.rounded_rectangle([(bx - bw // 2, cy - bh // 2), (bx + bw // 2, cy + bh // 2)], radius=22, fill=(22, 30, 58), outline=ink, width=5)
            if open_r > 0.6:
                draw.rounded_rectangle([(bx - bw // 2 + 12, cy - bh // 2 + 14), (bx + bw // 2 - 12, cy + bh // 2 - 14)], radius=14, fill=(10, 16, 36))
                f_t = _get_font(max(18, int(24 * scale)))
                tw = draw.textlength(tag, font=f_t)
                draw.text((bx - tw / 2, cy - 16), tag, font=f_t, fill=col_scr)

        if open_r > 0.5:
            for wi in range(5):
                prog_w = (t * 1.9 + wi * 0.2) % 1.0
                px = int((lx + bw // 2) + ((rx - bw // 2) - (lx + bw // 2)) * prog_w)
                py = cy + int(math.sin(prog_w * math.pi * 4 + t * 8) * 26 * scale)
                pcol = (255, 214, 0) if wi % 2 == 0 else (0, 235, 255)
                draw.ellipse([(px - 10, py - 10), (px + 10, py + 10)], fill=pcol, outline=ink, width=3)
            badge = "MAXFIY KOD!" if lang == "uz" else "SECRET CODE!"
            fb = _get_font(max(18, int(22 * scale)))
            bw_t = int(draw.textlength(badge, font=fb))
            draw.rounded_rectangle([(cx - bw_t // 2 - 16, cy - int(118 * scale)), (cx + bw_t // 2 + 16, cy - int(74 * scale))], radius=14, fill=(235, 45, 65), outline=ink, width=3)
            draw.text((cx - bw_t / 2, cy - int(110 * scale)), badge, font=fb, fill=(255, 255, 255))
        return

    if kind == "quantum_gpu":
        open_r = _smoothstep(min(1.0, p / 0.25))
        s = int(145 * scale)
        for i in range(-2, 3):
            off = int(i * 44 * scale)
            pulse_c = (0, 235, 255) if (int(t * 8) + i) % 2 == 0 else (255, 208, 0)
            draw.line([(cx + off, cy - s - int(38 * scale)), (cx + off, cy + s + int(38 * scale))], fill=pulse_c, width=6)
            draw.line([(cx - s - int(38 * scale), cy + off), (cx + s + int(38 * scale), cy + off)], fill=pulse_c, width=6)

        draw.rounded_rectangle([(cx - s + 8, cy - s + 10), (cx + s + 8, cy + s + 10)], radius=32, fill=ink)
        draw.rounded_rectangle([(cx - s, cy - s), (cx + s, cy + s)], radius=32, fill=(20, 30, 58), outline=ink, width=5)

        core_s = int(84 * scale * (0.4 + 0.6 * open_r))
        glow_c = (46, 230, 166) if p > 0.45 else (0, 224, 255)
        draw.rounded_rectangle([(cx - core_s, cy - core_s), (cx + core_s, cy + core_s)], radius=22, fill=glow_c, outline=ink, width=4)
        f_q = _get_font(max(24, int(38 * scale)))
        lbl = "AI CORE"
        lw = draw.textlength(lbl, font=f_q)
        draw.text((cx - lw / 2, cy - int(22 * scale)), lbl, font=f_q, fill=ink)
        return

    if kind == "robot_portal":
        r_out = int(145 * scale)
        for ri in range(3):
            ph = (t * 0.9 + ri * 0.33) % 1.0
            rr = int(r_out * (0.45 + 0.75 * ph))
            col = (0, 229, 255) if ri % 2 == 0 else (255, 208, 0)
            draw.ellipse([(cx - rr, cy - rr), (cx + rr, cy + rr)], outline=col, width=max(2, int(6 * (1.0 - ph))))
        draw.ellipse([(cx - int(78 * scale), cy - int(78 * scale)), (cx + int(78 * scale), cy + int(78 * scale))], fill=(22, 32, 64), outline=ink, width=5)
        for bi in range(7):
            bh = int((18 + 38 * abs(math.sin(t * 9.0 + bi * 0.8))) * scale)
            bx = cx - int(54 * scale) + bi * int(18 * scale)
            bcol = (46, 230, 166) if bi % 2 == 0 else (0, 229, 255)
            draw.rounded_rectangle([(bx - 5, cy - bh), (bx + 5, cy + bh)], radius=4, fill=bcol)
        return

    draw_computer_ai_install_scene(draw, base_img, cx, cy, t, p, lang=lang, scale=scale)


def draw_computer_ai_install_scene(
    draw: ImageDraw.ImageDraw,
    base_img: Image.Image,
    cx: int,
    cy: int,
    t: float,
    progress_0_to_1: float,
    lang: str = "uz",
    scale: float = 1.0,
) -> None:
    ink = (16, 24, 42)
    p = max(0.0, min(1.0, progress_0_to_1))

    open_ratio = min(1.0, p / 0.26)
    drop_ratio = max(0.0, min(1.0, (p - 0.18) / 0.46))
    activate_ratio = max(0.0, min(1.0, (p - 0.58) / 0.35))

    scr_w = int(380 * scale)
    max_scr_h = int(235 * scale)
    cur_scr_h = max(18, int(max_scr_h * (1.0 - (1.0 - open_ratio) ** 3)))

    scr_x1 = cx - scr_w // 2
    scr_y2 = cy + int(78 * scale)
    scr_y1 = scr_y2 - cur_scr_h
    scr_x2 = cx + scr_w // 2

    base_pts = [
        (scr_x1 - int(44 * scale), scr_y2 + int(32 * scale)),
        (scr_x2 + int(44 * scale), scr_y2 + int(32 * scale)),
        (scr_x2 + int(15 * scale), scr_y2),
        (scr_x1 - int(15 * scale), scr_y2),
    ]
    sh_pts = [(x + 7, y + 9) for x, y in base_pts]
    draw.polygon(sh_pts, fill=ink)
    draw.polygon(base_pts, fill=(215, 226, 242), outline=ink)
    for i in range(4):
        draw.line([base_pts[i], base_pts[(i + 1) % 4]], fill=ink, width=max(3, int(5 * scale)))

    draw.rounded_rectangle([(scr_x1 + 7, scr_y1 + 7), (scr_x2 + 7, scr_y2 + 7)], radius=int(22 * scale), fill=ink)
    draw.rounded_rectangle([(scr_x1, scr_y1), (scr_x2, scr_y2)], radius=int(22 * scale), fill=(28, 38, 68), outline=ink, width=max(3, int(5 * scale)))

    if open_ratio > 0.35:
        in_pad = int(16 * scale)
        scr_bg = (12, 52, 46) if activate_ratio > 0.3 else (15, 23, 48)
        draw.rounded_rectangle([(scr_x1 + in_pad, scr_y1 + in_pad), (scr_x2 - in_pad, scr_y2 - in_pad)], radius=int(14 * scale), fill=scr_bg)

        slot_y = (scr_y1 + scr_y2) // 2 - int(8 * scale)
        sw_box, sh_box = int(62 * scale), int(48 * scale)
        draw.rounded_rectangle([(cx - sw_box, slot_y - sh_box), (cx + sw_box, slot_y + sh_box)], radius=int(16 * scale), outline=(0, 224, 255), width=3)

        if drop_ratio > 0.01:
            start_y = scr_y1 - int(135 * scale)
            ease_d = 1.0 - (1.0 - drop_ratio) ** 3
            brain_y = int(start_y + (slot_y - start_y) * ease_d)

            if drop_ratio < 0.94:
                bw1, bw2 = int(38 * scale), int(56 * scale)
                draw.polygon(
                    [(cx - bw1, start_y), (cx + bw1, start_y), (cx + bw2, brain_y), (cx - bw2, brain_y)],
                    fill=(0, 224, 255),
                )

            br = int(42 * scale * (1.0 + 0.12 * math.sin(t * 10.0) * activate_ratio))
            glow_col = (46, 230, 166) if activate_ratio > 0.3 else (255, 204, 29)
            draw.ellipse([(cx - br - 9, brain_y - br - 9), (cx + br + 9, brain_y + br + 9)], outline=glow_col, width=3)
            draw.ellipse([(cx - br, brain_y - br), (cx + br, brain_y + br)], fill=glow_col, outline=ink, width=4)

            r_arc = int(24 * scale)
            draw.arc([(cx - r_arc, brain_y - int(20 * scale)), (cx + 2, brain_y + int(20 * scale))], start=70, end=290, fill=ink, width=3)
            draw.arc([(cx - 2, brain_y - int(20 * scale)), (cx + r_arc, brain_y + int(20 * scale))], start=250, end=110, fill=ink, width=3)
            for nx, ny in ((-14, -9), (14, -9), (-14, 10), (14, 10), (0, 0)):
                sx_n, sy_n = cx + int(nx * scale), brain_y + int(ny * scale)
                draw.ellipse([(sx_n - 4, sy_n - 4), (sx_n + 4, sy_n + 4)], fill=(255, 255, 255), outline=ink, width=2)

        pct = int(min(100, drop_ratio * 80 + activate_ratio * 20))
        bar_y = scr_y2 - int(40 * scale)
        pad_b = int(38 * scale)
        draw.rounded_rectangle([(scr_x1 + pad_b, bar_y), (scr_x2 - pad_b, bar_y + int(14 * scale))], radius=7, fill=(38, 52, 85))
        fill_w = max(12, int((scr_w - 2 * pad_b) * (pct / 100.0)))
        bar_col = (46, 230, 166) if pct >= 95 else (0, 224, 255)
        draw.rounded_rectangle([(scr_x1 + pad_b, bar_y), (scr_x1 + pad_b + fill_w, bar_y + int(14 * scale))], radius=7, fill=bar_col)

        if activate_ratio > 0.15:
            for si in range(8):
                ang = si * (math.pi / 4) + t * 1.6
                r1 = int((140 + activate_ratio * 30) * scale)
                r2 = r1 + int(22 * scale)
                x1 = cx + int(math.cos(ang) * r1)
                y1 = slot_y + int(math.sin(ang) * r1 * 0.62)
                x2 = cx + int(math.cos(ang) * r2)
                y2 = slot_y + int(math.sin(ang) * r2 * 0.62)
                draw.line([(x1, y1), (x2, y2)], fill=(255, 204, 29), width=4)
            f_ok = _get_font(max(18, int(23 * scale)))
            lbl = "AI BRAIN INSTALLED: 100%" if lang == "en" else "AI MIYA O'RNATILDI: 100%"
            lw = draw.textlength(lbl, font=f_ok)
            draw.text((cx - lw / 2, scr_y1 + int(22 * scale)), lbl, font=f_ok, fill=(46, 230, 166))
