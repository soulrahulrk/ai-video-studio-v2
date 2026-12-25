"""Haryana Kisan Diwas 2026 — V4 AI MASTER (Real Colab LTX-Video I2V + RealVisXL V5.0 + Kokoro-82M hm_omega + Studio V2 Map & DirectWrite Hindi).

Every single scene is upgraded:
  00:00 - 01.65  LIVE AI VIDEO: roti_hook_live.mp4 (hands actually tearing warm wheat roti!)
  01.65 - 03.25  LIVE AI VIDEO: wheat_hands_live.mp4 (golden wheat pouring & bouncing into brass paraat!)
  03.25 - 05.55  2.5D DEPTH PHOTO: courtyard_dawn_gen.jpg (foggy December Haryana brick lane + farmer)
  05.55 - 07.80  LIVE AI VIDEO: sarson_live.mp4 (steaming brick tubewell + sarson + walking farmer!)
  07.80 - 16.70  FULL-SCREEN VECTOR MAP: India + Haryana granary + traveling packets + counting KPI gauges
  16.70 - 19.45  2.5D DEPTH PHOTO: woman_farmer_gen.jpg (dignified Haryanvi woman farmer in winter wheat)
  19.45 - 22.05  2.5D DEPTH PHOTO: haryana_wheat_real.jpg (authentic flat Haryana wheat field)
  22.05 - 30.00  LIVE AI VIDEO: sunset_live.mp4 (slow-mo emotional golden sunset finale — farmer turns into light!)
"""

import json
import math
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, r"c:\Users\rahul\Videos\gta")
sys.path.insert(0, r"c:\Users\rahul\Videos\gta\DostiStudio\lib")

import cv2
import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor, QFont, QFontMetricsF, QGuiApplication, QImage,
    QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient,
)

from studio_v2.animations import (
    fx_dust_motes, fx_fog_drift, grade_golden_hour,
    trans_dip_to_warm, trans_flash_bloom, trans_zoom_blur_cut,
)
from studio_v2.depth import ParallaxCard, crop_resize_rgb, get_or_compute_depth

app = QGuiApplication([])

V4_DIR = pathlib.Path(r"c:\Users\rahul\Videos\gta\studio_v2\projects\haryana_kisan_v4")
CLIPS = V4_DIR / "clips"
V4_ASSETS = V4_DIR / "assets"
HK_ASSETS = pathlib.Path(r"c:\Users\rahul\Videos\gta\haryana-kisan\assets")
AUD_DIR = V4_DIR / "audio"
CACHE = V4_DIR / "depth_cache"
OUT_MP4 = pathlib.Path(r"c:\Users\rahul\Videos\gta\Haryana_Kisan_Diwas_2026_V4_AI_MASTER.mp4")

W, H, FPS, DUR = 1080, 1920, 30, 30.0
TOTAL_FRAMES = int(FPS * DUR)

GOLD = (245, 194, 62)
SAFFRON = (234, 146, 22)
RUST = (176, 52, 24)
DARK = (32, 22, 15)
CREAM = (248, 242, 226)


def qc(rgb, a=255):
    return QColor(int(rgb[0]), int(rgb[1]), int(rgb[2]), int(max(0, min(255, a))))


def c01(x): return max(0.0, min(1.0, x))
def ease_out(t): t = c01(t); return 1 - (1 - t) ** 3
def spring(t): t = c01(t); return t if t in (0, 1) else 1 - math.exp(-7.2 * t) * math.cos(t * math.pi * 2.1)
def ramp(t, a, b): return c01((t - a) / max(1e-6, b - a))


def make_font(fam, px, bold=True):
    f = QFont(fam)
    f.setPixelSize(int(px))
    f.setBold(bold)
    return f


def load_clip_frames(path, grade=0.14):
    """Load all frames of a real Colab LTX-Video clip, upscale crisply to 1080x1920 RGB."""
    cap = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, bgr = cap.read()
        if not ok:
            break
        sh, sw = bgr.shape[:2]
        sr, tr = sw / sh, W / H
        if sr > tr:
            nw = int(round(sh * tr))
            l = (sw - nw) // 2
            bgr = bgr[:, l : l + nw]
        else:
            nh = int(round(sw / tr))
            tp = (sh - nh) // 2
            bgr = bgr[tp : tp + nh, :]
        bgr = cv2.resize(bgr, (W, H), interpolation=cv2.INTER_CUBIC)
        rgb = bgr[:, :, ::-1].copy()
        if grade > 0:
            rgb = grade_golden_hour(rgb, strength=grade)
        frames.append(rgb)
    cap.release()
    print(f"Loaded clip {path.name}: {len(frames)} frames", flush=True)
    return frames


def sample_clip(frames, u, zoom_start=1.0, zoom_end=1.06):
    """Smooth linear-interpolated slow-motion sampling + subtle cinema push-in."""
    n = len(frames)
    pos = c01(u) * (n - 1)
    i0 = int(pos)
    i1 = min(n - 1, i0 + 1)
    frac = pos - i0
    if frac < 1e-4 or i0 == i1:
        f = frames[i0]
    else:
        f = cv2.addWeighted(frames[i0], 1.0 - frac, frames[i1], frac, 0.0)
    z = zoom_start + (zoom_end - zoom_start) * c01(u)
    if z > 1.005:
        cw, ch = int(W / z), int(H / z)
        x0, y0 = (W - cw) // 2, (H - ch) // 2
        f = cv2.resize(f[y0 : y0 + ch, x0 : x0 + cw], (W, H), interpolation=cv2.INTER_LINEAR)
    return f


def load_depth_photo(path, strength=28.0, grade=0.14):
    rgb = crop_resize_rgb(path, W, H)
    if grade > 0:
        rgb = grade_golden_hour(rgb, strength=grade)
    dm = get_or_compute_depth(path, CACHE, W, H)
    return ParallaxCard(rgb, dm, strength=strength)


print("[V4 AI Master] Loading 4 real LTX-Video clips + 3 2.5D depth photos...", flush=True)
t0 = time.time()
CL_ROTI = load_clip_frames(CLIPS / "roti_hook_live.mp4", grade=0.10)
CL_HANDS = load_clip_frames(CLIPS / "wheat_hands_live.mp4", grade=0.14)
CL_SARSON = load_clip_frames(CLIPS / "sarson_live.mp4", grade=0.14)
CL_SUNSET = load_clip_frames(CLIPS / "sunset_live.mp4", grade=0.16)

DP_COURT = load_depth_photo(V4_ASSETS / "courtyard_dawn_gen.jpg", strength=28.0, grade=0.12)
DP_WOMAN = load_depth_photo(V4_ASSETS / "woman_farmer_gen.jpg", strength=28.0, grade=0.08)
DP_WHEAT = load_depth_photo(HK_ASSETS / "haryana_wheat_real.jpg", strength=26.0, grade=0.12)
print(f"[V4 AI Master] All media ready in {time.time() - t0:.2f}s", flush=True)

VO_META = json.loads((AUD_DIR / "vo_timing.json").read_text(encoding="utf-8"))
MAP_STATES = json.loads((HK_ASSETS / "india_haryana_lite.json").read_text(encoding="utf-8"))

MAP_CX, MAP_CY, MAP_SCALE, LON0, LAT0 = 540.0, 910.0, 29.0, 82.0, 22.8


def ll_to_scr(lon, lat):
    return MAP_CX + (lon - LON0) * MAP_SCALE * 0.92, MAP_CY - (lat - LAT0) * MAP_SCALE


STATE_PATHS, HARYANA_PATH = [], None
for st in MAP_STATES:
    sp = QPainterPath()
    for ring in st["rings"]:
        if len(ring) < 3:
            continue
        sp.moveTo(*ll_to_scr(ring[0][0], ring[0][1]))
        for pt in ring[1:]:
            sp.lineTo(*ll_to_scr(pt[0], pt[1]))
        sp.closeSubpath()
    if st["is_haryana"]:
        HARYANA_PATH = sp
    else:
        STATE_PATHS.append(sp)

HR_HUB = ll_to_scr(76.35, 29.30)
HR_CITIES = [
    ("सिरसा", 75.03, 29.53, -84, -14),
    ("हिसार", 75.72, 29.15, -80, 30),
    ("कैथल", 76.40, 29.80, -24, -24),
    ("करनाल", 76.99, 29.69, 18, -10),
]
DESTS = [
    ("दिल्ली", 77.21, 28.61, 18, 12, True),
    ("मुंबई", 72.88, 19.08, -78, 8, False),
    ("कोलकाता", 88.36, 22.57, 16, 8, False),
    ("बेंगलुरु", 77.59, 12.97, -86, 12, False),
    ("चेन्नई", 80.27, 13.08, 14, 12, False),
    ("गुवाहाटी", 91.73, 26.14, -10, -20, False),
]

rng = np.random.default_rng(404)
grain_tile = rng.integers(114, 142, size=(256, 256, 4), dtype=np.uint8)
grain_tile[:, :, 3] = 12
GRAIN_QI = QImage(grain_tile.tobytes(), 256, 256, 256 * 4, QImage.Format.Format_RGBA8888).copy()


def render_map_scene(t):
    qi = QImage(W, H, QImage.Format.Format_RGB32)
    p = QPainter(qi)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    bg = QRadialGradient(W * 0.5, H * 0.44, H * 0.72)
    bg.setColorAt(0.0, qc((249, 242, 224)))
    bg.setColorAt(0.7, qc((234, 222, 196)))
    bg.setColorAt(1.0, qc((208, 190, 158)))
    p.fillRect(0, 0, W, H, bg)
    p.setPen(QPen(qc((168, 128, 66), 34), 1))
    for gx in range(0, W, 90): p.drawLine(gx, 0, gx, H)
    for gy in range(0, H, 90): p.drawLine(0, gy, W, gy)

    ft = make_font("Nirmala UI", 58, True)
    title = "भारत का अन्न भंडार — हरियाणा"
    p.setFont(ft); p.setPen(qc(DARK))
    p.drawText(QPointF((W - QFontMetricsF(ft).horizontalAdvance(title)) * 0.5, 250), title)
    fs = make_font("Nirmala UI", 28, True)
    sub = "देश के हर घर की थाली तक हरियाणा का अनाज"
    p.setFont(fs); p.setPen(qc((112, 72, 34)))
    p.drawText(QPointF((W - QFontMetricsF(fs).horizontalAdvance(sub)) * 0.5, 300), sub)

    mz = 1.0 + 0.08 * math.sin(ramp(t, 7.8, 16.7) * math.pi)
    p.save(); p.translate(W * 0.5, 860); p.scale(mz, mz); p.translate(-W * 0.5, -860)
    p.setPen(QPen(qc((120, 96, 68), 185), 1.8)); p.setBrush(qc((214, 198, 170)))
    for sp in STATE_PATHS: p.drawPath(sp)
    if HARYANA_PATH is not None:
        glow = ramp(t, 8.2, 9.6); pulse = 0.85 + 0.15 * math.sin(t * 4.4)
        p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(qc(GOLD, 110 * glow * pulse), 16)); p.drawPath(HARYANA_PATH)
        p.setBrush(qc((236, 138, 16), 248 * max(0.35, glow))); p.setPen(QPen(qc(RUST, 255 * pulse), 4.5)); p.drawPath(HARYANA_PATH)
    fc = make_font("Nirmala UI", 24, True)
    for idx, (nm, lon, lat, dx, dy) in enumerate(HR_CITIES):
        cp = ramp(t, 9.3 + idx * 0.28, 9.7 + idx * 0.28)
        if cp <= 0: continue
        cx, cy = ll_to_scr(lon, lat)
        p.setBrush(qc(RUST, 255 * cp)); p.setPen(QPen(qc(CREAM, 255 * cp), 2.5))
        p.drawEllipse(QPointF(cx, cy), 7 * spring(cp), 7 * spring(cp))
        p.setFont(fc); p.setPen(qc(DARK, 255 * cp)); p.drawText(QPointF(cx + dx, cy + dy), nm)
    if t >= 11.4:
        for i, (nm, lon, lat, dx, dy, is_p) in enumerate(DESTS):
            st_t = 11.4 + i * 0.22; rp = ramp(t, st_t, st_t + 1.35)
            tx, ty = ll_to_scr(lon, lat); mx, my = (HR_HUB[0] + tx) * 0.5, (HR_HUB[1] + ty) * 0.5 - 75
            path = QPainterPath(); pts = []; steps = 36
            for k in range(max(1, int(steps * rp)) + 1):
                u = k / steps
                px = (1 - u) ** 2 * HR_HUB[0] + 2 * (1 - u) * u * mx + u ** 2 * tx
                py = (1 - u) ** 2 * HR_HUB[1] + 2 * (1 - u) * u * my + u ** 2 * ty
                pts.append((px, py)); path.moveTo(px, py) if k == 0 else path.lineTo(px, py)
            col = RUST if is_p else SAFFRON
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(qc(col, 68), 11, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawPath(path)
            p.setPen(QPen(qc(col, 238), 4.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawPath(path)
            if len(pts) > 3:
                pi = min(len(pts) - 1, int(((t * 0.78 + i * 0.19) % 1.0) * (len(pts) - 1)))
                ppx, ppy = pts[pi]
                p.setPen(Qt.PenStyle.NoPen); p.setBrush(qc((255, 244, 190), 245)); p.drawEllipse(QPointF(ppx, ppy), 6.5, 6.5)
                p.setBrush(qc(GOLD, 105)); p.drawEllipse(QPointF(ppx, ppy), 13.5, 13.5)
            if rp > 0.7:
                ap = 248 * ramp(rp, 0.7, 1.0)
                p.setBrush(qc(RUST, ap)); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(QPointF(tx, ty), 7.5, 7.5)
                p.setFont(fc); p.setPen(qc(DARK, ap)); p.drawText(QPointF(tx + dx, ty + dy), nm)
    p.restore()

    fb, fl = make_font("Impact", 66, True), make_font("Nirmala UI", 24, True)
    for st_t, sx, sy, tgt, pre, suf, dec, ovr, lbl, prog in [
        (8.4, 52, 1315, 1.4, "", "%", 1, "", "देश की धरती", 0.14),
        (11.1, 382, 1315, 14, "~", "%", 0, "", "केंद्रीय अन्न भंडार", 0.56),
        (12.6, 712, 1315, 30, "", "%", 0, "20–30%", "गेहूँ योगदान", 0.85),
    ]:
        sp = spring(ramp(t, st_t, st_t + 0.65))
        if sp <= 0.01: continue
        cu = ease_out(ramp(t, st_t, st_t + 1.05))
        yy = sy + (1 - c01(sp)) * 30; al = c01(sp * 1.15)
        p.setBrush(qc((34, 22, 14), 244 * al)); p.setPen(QPen(qc(GOLD, 245 * al), 3.5))
        p.drawRoundedRect(QRectF(sx, yy, 314, 168), 16, 16)
        vs = ovr if (cu > 0.96 and ovr) else f"{pre}{tgt * cu:.{dec}f}{suf}"
        p.setFont(fb); p.setPen(qc(GOLD, 255 * al)); p.drawText(QPointF(sx + 22, yy + 76), vs)
        p.setFont(fl); p.setPen(qc(CREAM, 255 * al)); p.drawText(QPointF(sx + 22, yy + 116), lbl)
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(qc((255, 255, 255), 38 * al)); p.drawRoundedRect(QRectF(sx + 22, yy + 136, 270, 10), 5, 5)
        p.setBrush(qc(GOLD, 246 * al)); p.drawRoundedRect(QRectF(sx + 22, yy + 136, max(8.0, 270 * prog * cu), 10), 5, 5)
    p.end()
    raw = qi.bits().asstring(qi.sizeInBytes())
    return np.frombuffer(raw, dtype=np.uint8).reshape(H, W, 4)[:, :, [2, 1, 0]].copy()


def sample_scene(t):
    s_roti = lambda u: sample_clip(CL_ROTI, u, 1.02, 1.09)
    s_hands = lambda u: sample_clip(CL_HANDS, u, 1.02, 1.08)
    s_court = lambda u: DP_COURT.warp(-0.5 + u * 1.0, -u * 0.35, zoom_push=1.05 + u * 0.10)
    s_sarson = lambda u: sample_clip(CL_SARSON, u, 1.02, 1.09)
    s_woman = lambda u: DP_WOMAN.warp(0.45 - u * 0.9, -0.15 + u * 0.25, zoom_push=1.04 + u * 0.10)
    s_wheat = lambda u: DP_WHEAT.warp(-0.5 + u * 1.0, -0.15 + u * 0.25, zoom_push=1.04 + u * 0.09)
    s_sunset = lambda u: sample_clip(CL_SUNSET, u, 1.02, 1.09)

    if t < 1.45: return s_roti(t / 1.75)
    if t < 1.85: return trans_flash_bloom(s_roti(t / 1.75), s_hands((t - 1.45) / 1.95), ramp(t, 1.45, 1.85), color=(255, 224, 155))
    if t < 3.05: return s_hands((t - 1.45) / 1.95)
    if t < 3.45: return trans_dip_to_warm(s_hands((t - 1.45) / 1.95), s_court((t - 3.05) / 2.65), ramp(t, 3.05, 3.45), bg=(24, 16, 10))
    if t < 5.35: return s_court((t - 3.05) / 2.65)
    if t < 5.75: return trans_flash_bloom(s_court((t - 3.05) / 2.65), s_sarson((t - 5.35) / 2.65), ramp(t, 5.35, 5.75), color=(255, 232, 175))
    if t < 7.50: return s_sarson((t - 5.35) / 2.65)
    if t < 8.05: return trans_zoom_blur_cut(s_sarson((t - 5.35) / 2.65), render_map_scene(t), ramp(t, 7.50, 8.05))
    if t < 16.40: return render_map_scene(t)
    if t < 16.95: return trans_flash_bloom(render_map_scene(t), s_woman((t - 16.40) / 3.25), ramp(t, 16.40, 16.95), color=(255, 228, 160))
    if t < 19.25: return s_woman((t - 16.40) / 3.25)
    if t < 19.65: return trans_dip_to_warm(s_woman((t - 16.40) / 3.25), s_wheat((t - 19.25) / 2.95), ramp(t, 19.25, 19.65), bg=(22, 14, 9))
    if t < 21.75: return s_wheat((t - 19.25) / 2.95)
    if t < 22.35: return trans_dip_to_warm(s_wheat((t - 19.25) / 2.95), s_sunset((t - 21.75) / 8.25), ramp(t, 21.75, 22.35), bg=(22, 14, 9))
    return s_sunset((t - 21.75) / 8.25)


def draw_overlay(img, t):
    p = QPainter(img)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(qc((255, 255, 255), 34)); p.drawRect(QRectF(0, 0, W, 6))
    p.setBrush(qc(GOLD, 240)); p.drawRect(QRectF(0, 0, W * c01(t / DUR), 6))

    if t < 7.7 or t > 16.6:
        tg = QLinearGradient(0, 0, 0, 410); tg.setColorAt(0.0, qc((12, 8, 5), 140)); tg.setColorAt(1.0, qc((12, 8, 5), 0)); p.fillRect(0, 0, W, 410, tg)
        bg = QLinearGradient(0, 1300, 0, H); bg.setColorAt(0.0, qc((12, 8, 5), 0)); bg.setColorAt(1.0, qc((12, 8, 5), 192)); p.fillRect(0, 1300, W, H - 1300, bg)

    # Gentle December fog wisps in courtyard + sunlit dust motes
    if 3.2 <= t <= 7.8:
        for fx, fy, fr, fa in fx_fog_drift(t, w=W, h=H, count=5, seed=21):
            fg = QRadialGradient(fx, fy, fr)
            fg.setColorAt(0.0, qc((245, 238, 224), fa * 195))
            fg.setColorAt(1.0, qc((245, 238, 224), 0))
            p.setBrush(fg); p.drawEllipse(QPointF(fx, fy), fr, fr)
    if t < 7.7 or t > 16.6:
        for mx, my, mr, ma in fx_dust_motes(t, w=W, h=H, count=42, seed=42):
            p.setBrush(qc((255, 226, 152), ma * 170)); p.drawEllipse(QPointF(mx, my), mr, mr)

    if 0.05 <= t < 7.55:
        txt = "23 दिसम्बर 2026  •  किसान दिवस"
        fb = make_font("Nirmala UI", 31, True); bw = QFontMetricsF(fb).horizontalAdvance(txt); bx = (W - bw) * 0.5
        p.setBrush(qc((18, 12, 8), 215)); p.setPen(QPen(qc(GOLD, 232), 2.5))
        p.drawRoundedRect(QRectF(bx - 30, 134, bw + 60, 58), 29, 29)
        p.setFont(fb); p.setPen(qc(GOLD)); p.drawText(QPointF(bx, 174), txt)

    if 0.05 <= t <= 2.95:
        op = min(ramp(t, 0.05, 0.22), 1 - ramp(t, 2.55, 2.95))
        fh = make_font("Nirmala UI", 68, True); ht = "हर रोटी के पीछे..."
        tw = QFontMetricsF(fh).horizontalAdvance(ht); x0 = (W - tw) * 0.5; sw = c01(spring(ramp(t, 0.08, 0.58)))
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(qc(GOLD, 246 * op)); p.drawRoundedRect(QRectF(x0 - 26, 250, (tw + 52) * sw, 98), 12, 12)
        if sw > 0.2: p.setFont(fh); p.setPen(qc(DARK, 255 * op)); p.drawText(QPointF(x0, 323), ht)

    # Show golden quote ONLY over the flat Haryana wheat field (leaves the woman farmer's face 100% unobstructed!)
    if 19.60 <= t <= 21.65:
        op = min(ramp(t, 19.60, 19.95), 1 - ramp(t, 21.25, 21.65))
        fq = make_font("Nirmala UI", 58, True); qt = "पसीना बनकर सोना उगता है।"
        qw = QFontMetricsF(fq).horizontalAdvance(qt); qx = (W - qw) * 0.5; sw = c01(spring(ramp(t, 19.65, 20.15)))
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(qc(GOLD, 244 * op)); p.drawRoundedRect(QRectF(qx - 26, 232, (qw + 52) * sw, 86), 12, 12)
        if sw > 0.22: p.setFont(fq); p.setPen(qc(DARK, 255 * op)); p.drawText(QPointF(qx, 296), qt)

    if t >= 22.30:
        sp = spring(ramp(t, 22.30, 23.10)); op = c01(sp * 1.1)
        f1, f2 = make_font("Nirmala UI", 78, True), make_font("Nirmala UI", 56, True)
        t1, t2 = "हरियाणा का किसान", "मिट्टी का असली हीरो"
        w1, w2 = QFontMetricsF(f1).horizontalAdvance(t1), QFontMetricsF(f2).horizontalAdvance(t2); bw = max(w1, w2) + 86
        p.save(); p.translate(W * 0.5, 290); p.scale(0.9 + 0.1 * sp, 0.9 + 0.1 * sp)
        p.setBrush(qc((16, 10, 7), 220 * op)); p.setPen(QPen(qc(GOLD, 248 * op), 4)); p.drawRoundedRect(QRectF(-bw * 0.5, -104, bw, 208), 16, 16)
        p.setFont(f1); p.setPen(qc(GOLD, 255 * op)); p.drawText(QPointF(-w1 * 0.5, -10), t1)
        p.setFont(f2); p.setPen(qc(CREAM, 255 * op)); p.drawText(QPointF(-w2 * 0.5, 70), t2); p.restore()
        if t >= 22.55:
            sk = ramp(t, 22.55, 23.0); ssc = 1.95 - 0.95 * spring(sk); sop = int(min(1.0, sk * 2.2) * 246)
            p.save(); p.translate(W - 210, 515); p.rotate(-8); p.scale(ssc, ssc)
            fs = make_font("Nirmala UI", 38, True); st = "किसान दिवस"; sw = QFontMetricsF(fs).horizontalAdvance(st)
            p.setBrush(qc((30, 12, 8), int(sop * 0.9))); p.setPen(QPen(qc(GOLD, sop), 5)); p.drawRoundedRect(QRectF(-sw / 2 - 24, -40, sw + 48, 62), 8, 8)
            p.setFont(fs); p.setPen(qc(GOLD, sop)); p.drawText(QPointF(-sw / 2, 5), st); p.restore()

    active = next((r for r in VO_META if r["start"] - 0.05 <= t <= r["end"] + 0.45), None)
    if active:
        words = active["text"].split(); dur = max(0.3, active["end"] - active["start"])
        wi_act = min(len(words) - 1, max(0, int(((t - active["start"]) / dur) * len(words))))
        op = min(ramp(t, active["start"] - 0.05, active["start"] + 0.14), 1 - ramp(t, active["end"] + 0.22, active["end"] + 0.45))
        f_sub = make_font("Nirmala UI", 47, True); fm = QFontMetricsF(f_sub)
        lines, cur = [], []
        for i, w in enumerate(words):
            if cur and fm.horizontalAdvance(" ".join([x[1] for x in cur] + [w])) > 890:
                lines.append(cur); cur = []
            cur.append((i, w))
        if cur: lines.append(cur)
        sp_w = fm.horizontalAdvance(" "); by = 1585 - (len(lines) - 1) * 70
        for li, ln in enumerate(lines):
            lw = sum(fm.horizontalAdvance(wt) for _, wt in ln) + sp_w * (len(ln) - 1)
            x = (W - lw) * 0.5; y = by + li * 72
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(qc((16, 10, 6), 224 * op)); p.drawRoundedRect(QRectF(x - 24, y - 50, lw + 48, 70), 12, 12)
            p.setFont(f_sub)
            for wi, wt in ln:
                ww = fm.horizontalAdvance(wt)
                if wi == wi_act:
                    p.setBrush(qc(GOLD, 248 * op)); p.setPen(Qt.PenStyle.NoPen); p.drawRoundedRect(QRectF(x - 7, y - 43, ww + 14, 58), 7, 7)
                    p.setPen(qc(DARK, 255 * op)); p.drawText(QPointF(x, y), wt)
                else:
                    p.setPen(qc(CREAM, 255 * op)); p.drawText(QPointF(x, y), wt)
                x += ww + sp_w

    vig = QRadialGradient(W * 0.5, H * 0.48, H * 0.64)
    vig.setColorAt(0.56, qc((0, 0, 0), 0)); vig.setColorAt(1.0, qc((8, 5, 3), 106)); p.fillRect(0, 0, W, H, vig)
    ox, oy = int((t * 173) % 256), int((t * 97) % 256)
    for gy in range(-oy, H, 256):
        for gx in range(-ox, W, 256): p.drawImage(gx, gy, GRAIN_QI)
    if t > 29.25:
        p.setBrush(qc((8, 5, 3), int(ramp(t, 29.25, DUR) * 210))); p.drawRect(0, 0, W, H)
    p.end()


def render_one(t):
    rgb = sample_scene(t)
    bgra_in = np.empty((H, W, 4), dtype=np.uint8)
    bgra_in[:, :, 2] = rgb[:, :, 0]; bgra_in[:, :, 1] = rgb[:, :, 1]; bgra_in[:, :, 0] = rgb[:, :, 2]; bgra_in[:, :, 3] = 255
    qi = QImage(bgra_in.tobytes(), W, H, W * 4, QImage.Format.Format_ARGB32).copy()
    draw_overlay(qi, t)
    return np.frombuffer(qi.bits().asstring(qi.sizeInBytes()), dtype=np.uint8).reshape(H, W, 4).copy()


def main():
    t_start = time.time()
    enc = subprocess.Popen(
        [
            "ffmpeg", "-nostdin", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", str(AUD_DIR / "kisan_v4_kokoro_master.wav"),
            "-map", "0:v", "-map", "1:a",
            "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "14", "-b:v", "22M", "-maxrate", "34M",
            "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-c:a", "aac", "-b:a", "256k", "-t", "30.000", "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        stdin=subprocess.PIPE,
    )
    for n in range(TOTAL_FRAMES):
        enc.stdin.write(render_one(n / FPS).tobytes())
        if (n + 1) % 150 == 0:
            print(f"[V4 AI Master] {n + 1}/{TOTAL_FRAMES} ({(n + 1) / TOTAL_FRAMES * 100:.0f}%) elapsed {time.time() - t_start:.1f}s", flush=True)
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit("ffmpeg encode failed")
    print(f"[V4 AI Master] DONE in {time.time() - t_start:.2f}s -> {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
