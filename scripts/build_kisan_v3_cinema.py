"""Haryana Kisan Diwas 2026 — V3 FULL-BLEED CINEMA REEL (Studio V2 Powered).

Upgrades over V1 & V2:
- Full-bleed edge-to-edge 1080x1920 vertical cinema frames (ZERO wasted board margins!)
- 1.25x Cinema-mode 2.5D AI depth parallax (Vada/depth.onnx + cv2.remap) inside EVERY full-screen shot
- Dynamic Studio V2 animations: rising chulha steam, drifting winter fog, tubewell steam, golden god-rays, sunlit motes
- Seamless cinema transitions (flash bloom, zoom-blur cut, dip-to-warm)
- Full-screen animated India + Haryana vector map with glowing aura, traveling grain packets, counting stats & gauge bars
- Clean Reels-safe Devanagari typography (PyQt6 DirectWrite/HarfBuzz) + zero overlapping badges
- 22 Mbps cq=14 h264_nvenc + 48kHz stereo soundtrack with tubewell water shimmer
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
    fx_dust_motes, fx_fog_drift, fx_steam_plume, grade_golden_hour,
    light_god_rays, trans_dip_to_warm, trans_flash_bloom, trans_zoom_blur_cut,
)
from studio_v2.depth import ParallaxCard, crop_resize_rgb, get_or_compute_depth

app = QGuiApplication([])

ASSETS = pathlib.Path(r"c:\Users\rahul\Videos\gta\haryana-kisan\assets")
V3_DIR = pathlib.Path(r"c:\Users\rahul\Videos\gta\studio_v2\projects\haryana_kisan_v3")
CACHE = V3_DIR / "depth_cache"
AUD_DIR = V3_DIR / "audio"
OUT_MP4 = pathlib.Path(r"c:\Users\rahul\Videos\gta\Haryana_Kisan_Diwas_2026_V3_Cinema.mp4")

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
def ease_io(t): t = c01(t); return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2
def spring(t): t = c01(t); return t if t in (0, 1) else 1 - math.exp(-7.2 * t) * math.cos(t * math.pi * 2.1)
def ramp(t, a, b): return c01((t - a) / max(1e-6, b - a))


def make_font(fam, px, bold=True):
    f = QFont(fam)
    f.setPixelSize(int(px))
    f.setBold(bold)
    return f


print("[V3 Cinema] Loading full-bleed 9:16 Haryana scenes + 2.5D AI depth maps...", flush=True)
t0 = time.time()


def load_cinema_card(filename, strength, grade=0.18):
    p = ASSETS / filename
    rgb = crop_resize_rgb(p, W, H)
    if grade > 0:
        rgb = grade_golden_hour(rgb, strength=grade)
    dm = get_or_compute_depth(p, CACHE, W, H)
    return ParallaxCard(rgb, dm, strength=strength)


SC_ROTI = load_cinema_card("haryana_roti.jpg", strength=26.0, grade=0.14)
SC_HANDS = load_cinema_card("wheat_hands.jpg", strength=34.0, grade=0.18)
SC_SARSON = load_cinema_card("sarson_dawn.jpg", strength=36.0, grade=0.22)
SC_WHEAT = load_cinema_card("haryana_wheat_real.jpg", strength=28.0, grade=0.14)
SC_SUNSET = load_cinema_card("sunset_finale.jpg", strength=38.0, grade=0.24)
print(f"[V3 Cinema] Loaded 5 full-bleed 2.5D scenes in {time.time() - t0:.2f}s", flush=True)

VO_META = json.loads((AUD_DIR / "vo_timing.json").read_text(encoding="utf-8"))
MAP_STATES = json.loads((ASSETS / "india_haryana_lite.json").read_text(encoding="utf-8"))

# Full-screen vertical map layout centered cleanly inside 1080x1920!
MAP_CX, MAP_CY = 540.0, 910.0
MAP_SCALE = 29.0
LON0, LAT0 = 82.0, 22.8


def ll_to_scr(lon, lat):
    return MAP_CX + (lon - LON0) * MAP_SCALE * 0.92, MAP_CY - (lat - LAT0) * MAP_SCALE


STATE_PATHS = []
HARYANA_PATH = None
for st in MAP_STATES:
    sp = QPainterPath()
    for ring in st["rings"]:
        if len(ring) < 3:
            continue
        x0, y0 = ll_to_scr(ring[0][0], ring[0][1])
        sp.moveTo(x0, y0)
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

rng = np.random.default_rng(77)
grain_tile = rng.integers(112, 144, size=(256, 256, 4), dtype=np.uint8)
grain_tile[:, :, 3] = 14
GRAIN_QI = QImage(grain_tile.tobytes(), 256, 256, 256 * 4, QImage.Format.Format_RGBA8888).copy()


def render_map_scene(t):
    """Full-screen museum-grade cream/gold India + Haryana granary map."""
    qi = QImage(W, H, QImage.Format.Format_RGB32)
    p = QPainter(qi)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)

    bg = QRadialGradient(W * 0.5, H * 0.44, H * 0.72)
    bg.setColorAt(0.0, qc((249, 242, 224)))
    bg.setColorAt(0.7, qc((234, 222, 196)))
    bg.setColorAt(1.0, qc((208, 190, 158)))
    p.fillRect(0, 0, W, H, bg)

    # Subtle golden architectural grid
    p.setPen(QPen(qc((168, 128, 66), 34), 1))
    for gx in range(0, W, 90):
        p.drawLine(gx, 0, gx, H)
    for gy in range(0, H, 90):
        p.drawLine(0, gy, W, gy)

    # Title bar (cleanly inside Reels top safe zone)
    ft = make_font("Nirmala UI", 58, True)
    title = "भारत का अन्न भंडार — हरियाणा"
    tw = QFontMetricsF(ft).horizontalAdvance(title)
    p.setFont(ft)
    p.setPen(qc(DARK))
    p.drawText(QPointF((W - tw) * 0.5, 250), title)
    f_sub = make_font("Nirmala UI", 28, True)
    sub = "देश के हर घर की थाली तक हरियाणा का अनाज"
    sw = QFontMetricsF(f_sub).horizontalAdvance(sub)
    p.setFont(f_sub)
    p.setPen(qc((112, 72, 34)))
    p.drawText(QPointF((W - sw) * 0.5, 300), sub)

    # Gentle breathing camera zoom inside map act
    mz = 1.0 + 0.08 * math.sin(ramp(t, 7.6, 16.6) * math.pi)
    p.save()
    p.translate(W * 0.5, 860)
    p.scale(mz, mz)
    p.translate(-W * 0.5, -860)

    # India states
    p.setPen(QPen(qc((120, 96, 68), 185), 1.8))
    p.setBrush(qc((214, 198, 170)))
    for sp in STATE_PATHS:
        p.drawPath(sp)

    # Glowing Haryana aura + fill
    if HARYANA_PATH is not None:
        glow = ramp(t, 8.1, 9.5)
        pulse = 0.85 + 0.15 * math.sin(t * 4.4)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(qc(GOLD, 110 * glow * pulse), 16))
        p.drawPath(HARYANA_PATH)
        p.setBrush(qc((236, 138, 16), 248 * max(0.35, glow)))
        p.setPen(QPen(qc(RUST, 255 * pulse), 4.5))
        p.drawPath(HARYANA_PATH)

    # Haryana district markers
    fc = make_font("Nirmala UI", 24, True)
    for idx, (nm, lon, lat, dx, dy) in enumerate(HR_CITIES):
        cp = ramp(t, 9.2 + idx * 0.28, 9.6 + idx * 0.28)
        if cp <= 0:
            continue
        cx, cy = ll_to_scr(lon, lat)
        p.setBrush(qc(RUST, 255 * cp))
        p.setPen(QPen(qc(CREAM, 255 * cp), 2.5))
        p.drawEllipse(QPointF(cx, cy), 7 * spring(cp), 7 * spring(cp))
        p.setFont(fc)
        p.setPen(qc(DARK, 255 * cp))
        p.drawText(QPointF(cx + dx, cy + dy), nm)

    # Supply routes + traveling luminous grain packets
    if t >= 11.4:
        for i, (nm, lon, lat, dx, dy, is_p) in enumerate(DESTS):
            st_t = 11.4 + i * 0.22
            rp = ramp(t, st_t, st_t + 1.35)
            tx, ty = ll_to_scr(lon, lat)
            mx, my = (HR_HUB[0] + tx) * 0.5, (HR_HUB[1] + ty) * 0.5 - 75
            path = QPainterPath()
            pts = []
            steps = 36
            ms = max(1, int(steps * rp))
            for k in range(ms + 1):
                u = k / steps
                px = (1 - u) ** 2 * HR_HUB[0] + 2 * (1 - u) * u * mx + u ** 2 * tx
                py = (1 - u) ** 2 * HR_HUB[1] + 2 * (1 - u) * u * my + u ** 2 * ty
                pts.append((px, py))
                path.moveTo(px, py) if k == 0 else path.lineTo(px, py)
            col = RUST if is_p else SAFFRON
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(qc(col, 68), 11, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
            p.setPen(QPen(qc(col, 238), 4.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
            if len(pts) > 3:
                pi = min(len(pts) - 1, int(((t * 0.78 + i * 0.19) % 1.0) * (len(pts) - 1)))
                ppx, ppy = pts[pi]
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc((255, 244, 190), 245))
                p.drawEllipse(QPointF(ppx, ppy), 6.5, 6.5)
                p.setBrush(qc(GOLD, 105))
                p.drawEllipse(QPointF(ppx, ppy), 13.5, 13.5)
            if rp > 0.7:
                ap = 248 * ramp(rp, 0.7, 1.0)
                p.setBrush(qc(RUST, ap))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(tx, ty), 7.5, 7.5)
                p.setFont(fc)
                p.setPen(qc(DARK, ap))
                p.drawText(QPointF(tx + dx, ty + dy), nm)

    p.restore()

    # 3 crisp animated KPI cards neatly arrayed above subtitle safe zone!
    stats = [
        (8.4, 52, 1315, 1.4, "", "%", 1, "", "देश की धरती", 0.14),
        (11.1, 382, 1315, 14, "~", "%", 0, "", "केंद्रीय अन्न भंडार", 0.56),
        (12.6, 712, 1315, 30, "", "%", 0, "20–30%", "गेहूँ योगदान", 0.85),
    ]
    fb = make_font("Impact", 66, True)
    fl = make_font("Nirmala UI", 24, True)
    for st_t, sx, sy, tgt, pre, suf, dec, ovr, lbl, prog in stats:
        sp = spring(ramp(t, st_t, st_t + 0.65))
        if sp <= 0.01:
            continue
        cu = ease_out(ramp(t, st_t, st_t + 1.05))
        yy = sy + (1 - c01(sp)) * 30
        al = c01(sp * 1.15)
        p.setBrush(qc((34, 22, 14), 244 * al))
        p.setPen(QPen(qc(GOLD, 245 * al), 3.5))
        p.drawRoundedRect(QRectF(sx, yy, 314, 168), 16, 16)
        vs = ovr if (cu > 0.96 and ovr) else f"{pre}{tgt * cu:.{dec}f}{suf}"
        p.setFont(fb)
        p.setPen(qc(GOLD, 255 * al))
        p.drawText(QPointF(sx + 22, yy + 76), vs)
        p.setFont(fl)
        p.setPen(qc(CREAM, 255 * al))
        p.drawText(QPointF(sx + 22, yy + 116), lbl)
        # Mini gauge bar
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qc((255, 255, 255), 38 * al))
        p.drawRoundedRect(QRectF(sx + 22, yy + 136, 270, 10), 5, 5)
        p.setBrush(qc(GOLD, 246 * al))
        p.drawRoundedRect(QRectF(sx + 22, yy + 136, max(8.0, 270 * prog * cu), 10), 5, 5)

    p.end()
    ptr = qi.bits().asstring(qi.sizeInBytes())
    bgra = np.frombuffer(ptr, dtype=np.uint8).reshape(H, W, 4)
    return bgra[:, :, [2, 1, 0]].copy()  # RGB uint8


def sample_scene(t):
    """Return full-bleed 1080x1920 RGB numpy array for any timestamp t in [0..30]."""
    # Scene timings:
    # 0.00 - 1.55: SC_ROTI (push-in macro)
    # 1.55 - 3.20: SC_HANDS (golden wheat pouring, flash bloom match-cut!)
    # 3.20 - 7.60: SC_SARSON (foggy December dawn + tubewell steam)
    # 7.60 - 16.60: FULL-SCREEN INDIA + HARYANA MAP
    # 16.60 - 21.95: SC_WHEAT (golden-hour wheat fields)
    # 21.95 - 30.00: SC_SUNSET (proud backlit Haryanvi farmer finale)
    def shot_roti(u):
        return SC_ROTI.warp(math.sin(u * 1.4) * 0.65, -u * 0.55, zoom_push=1.06 + u * 0.14)

    def shot_hands(u):
        return SC_HANDS.warp(-0.5 + u * 1.0, math.sin(u * 1.2) * 0.35, zoom_push=1.05 + u * 0.11)

    def shot_sarson(u):
        return SC_SARSON.warp(-0.7 + u * 1.35, -0.15 + u * 0.3, zoom_push=1.04 + u * 0.10)

    def shot_wheat(u):
        return SC_WHEAT.warp(0.6 - u * 1.2, -0.25 + u * 0.3, zoom_push=1.05 + u * 0.11)

    def shot_sunset(u):
        return SC_SUNSET.warp(math.sin(u * 1.1) * 0.55, 0.25 - u * 0.55, zoom_push=1.04 + u * 0.13)

    if t < 1.32:
        return shot_roti(t / 1.55)
    if t < 1.72:
        return trans_flash_bloom(shot_roti(t / 1.55), shot_hands((t - 1.32) / 1.88), ramp(t, 1.32, 1.72), color=(255, 224, 155))
    if t < 2.95:
        return shot_hands((t - 1.32) / 1.88)
    if t < 3.45:
        return trans_dip_to_warm(shot_hands((t - 1.32) / 1.88), shot_sarson((t - 2.95) / 4.65), ramp(t, 2.95, 3.45), bg=(26, 18, 12))
    if t < 7.25:
        return shot_sarson((t - 2.95) / 4.65)
    if t < 7.85:
        return trans_zoom_blur_cut(shot_sarson((t - 2.95) / 4.65), render_map_scene(t), ramp(t, 7.25, 7.85))
    if t < 16.25:
        return render_map_scene(t)
    if t < 16.85:
        return trans_flash_bloom(render_map_scene(t), shot_wheat((t - 16.25) / 5.7), ramp(t, 16.25, 16.85), color=(255, 228, 160))
    if t < 21.55:
        return shot_wheat((t - 16.25) / 5.7)
    if t < 22.25:
        return trans_dip_to_warm(shot_wheat((t - 16.25) / 5.7), shot_sunset((t - 21.55) / 8.45), ramp(t, 21.55, 22.25), bg=(22, 14, 9))
    return shot_sunset((t - 21.55) / 8.45)


def draw_overlay(img, t):
    p = QPainter(img)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)

    # Top thin cinema pacing progress bar
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(qc((255, 255, 255), 34))
    p.drawRect(QRectF(0, 0, W, 6))
    p.setBrush(qc(GOLD, 240))
    p.drawRect(QRectF(0, 0, W * c01(t / DUR), 6))

    # Top & bottom subtle gradient scrims so typography pops effortlessly on full-bleed photos!
    if t < 7.5 or t > 16.5:
        top_g = QLinearGradient(0, 0, 0, 420)
        top_g.setColorAt(0.0, qc((12, 8, 5), 145))
        top_g.setColorAt(1.0, qc((12, 8, 5), 0))
        p.fillRect(0, 0, W, 420, top_g)

        bot_g = QLinearGradient(0, 1280, 0, H)
        bot_g.setColorAt(0.0, qc((12, 8, 5), 0))
        bot_g.setColorAt(1.0, qc((12, 8, 5), 195))
        p.fillRect(0, 1280, W, H - 1280, bot_g)

    # Atmospheric FX using Studio V2's 56-component animations.py (soft feathered radial steam & fog!)
    if t < 1.55:
        for sx, sy, sr, sa in fx_steam_plume(t, x0=545, y0=810, count=14, seed=11):
            sg = QRadialGradient(sx, sy, sr * 1.45)
            sg.setColorAt(0.0, qc((255, 246, 232), sa * 120))
            sg.setColorAt(1.0, qc((255, 246, 232), 0))
            p.setBrush(sg)
            p.drawEllipse(QPointF(sx, sy), sr * 1.45, sr * 1.45)
    if 3.15 <= t <= 7.65:
        for fx, fy, fr, fa in fx_fog_drift(t, w=W, h=H, count=6, seed=21):
            fg = QRadialGradient(fx, fy, fr)
            fg.setColorAt(0.0, qc((245, 238, 224), fa * 230))
            fg.setColorAt(1.0, qc((245, 238, 224), 0))
            p.setBrush(fg)
            p.drawEllipse(QPointF(fx, fy), fr, fr)
        for sx, sy, sr, sa in fx_steam_plume(t, x0=310, y0=1120, count=14, seed=22):
            sg = QRadialGradient(sx, sy, sr * 1.5)
            sg.setColorAt(0.0, qc((255, 250, 240), sa * 115))
            sg.setColorAt(1.0, qc((255, 250, 240), 0))
            p.setBrush(sg)
            p.drawEllipse(QPointF(sx, sy), sr * 1.5, sr * 1.5)
    if t >= 21.85:
        # Soft ambient golden sky glow (blends seamlessly with the real sunset rays — zero hard edge on farmer!)
        p.save()
        sun_g = QRadialGradient(W * 0.62, H * 0.44, 720)
        sun_g.setColorAt(0.0, qc((255, 214, 120), 42))
        sun_g.setColorAt(0.55, qc((245, 165, 58), 18))
        sun_g.setColorAt(1.0, qc((245, 165, 58), 0))
        p.fillRect(0, 0, W, H, sun_g)
        p.restore()

    # Sunlit dust / wheat-chaff motes (avoid map clutter)
    if t < 7.5 or t > 16.5:
        for mx, my, mr, ma in fx_dust_motes(t, w=W, h=H, count=48, seed=42):
            p.setBrush(qc((255, 226, 152), ma * 185))
            p.drawEllipse(QPointF(mx, my), mr, mr)

    # Top badge (cleanly hidden during map & finale so ZERO overlap!)
    if 0.05 <= t < 7.45:
        txt = "23 दिसम्बर 2026  •  किसान दिवस"
        fb = make_font("Nirmala UI", 31, True)
        bw = QFontMetricsF(fb).horizontalAdvance(txt)
        bx = (W - bw) * 0.5
        p.setBrush(qc((18, 12, 8), 215))
        p.setPen(QPen(qc(GOLD, 232), 2.5))
        p.drawRoundedRect(QRectF(bx - 30, 134, bw + 60, 58), 29, 29)
        p.setFont(fb)
        p.setPen(qc(GOLD))
        p.drawText(QPointF(bx, 174), txt)

    # Opening Hook Headline (0.05..2.95s)
    if 0.05 <= t <= 2.95:
        op = min(ramp(t, 0.05, 0.22), 1 - ramp(t, 2.55, 2.95))
        fh = make_font("Nirmala UI", 68, True)
        ht = "हर रोटी के पीछे..."
        tw = QFontMetricsF(fh).horizontalAdvance(ht)
        x0 = (W - tw) * 0.5
        sw = c01(spring(ramp(t, 0.08, 0.58)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qc(GOLD, 246 * op))
        p.drawRoundedRect(QRectF(x0 - 26, 250, (tw + 52) * sw, 98), 12, 12)
        if sw > 0.2:
            p.setFont(fh)
            p.setPen(qc(DARK, 255 * op))
            p.drawText(QPointF(x0, 323), ht)

    # Wheat Scene Headline Quote (16.95..21.55s)
    if 16.95 <= t <= 21.55:
        op = min(ramp(t, 16.95, 17.35), 1 - ramp(t, 21.15, 21.55))
        fq = make_font("Nirmala UI", 58, True)
        qt = "पसीना बनकर सोना उगता है।"
        qw = QFontMetricsF(fq).horizontalAdvance(qt)
        qx = (W - qw) * 0.5
        sw = c01(spring(ramp(t, 17.0, 17.55)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qc(GOLD, 244 * op))
        p.drawRoundedRect(QRectF(qx - 26, 232, (qw + 52) * sw, 86), 12, 12)
        if sw > 0.22:
            p.setFont(fq)
            p.setPen(qc(DARK, 255 * op))
            p.drawText(QPointF(qx, 296), qt)

    # Grand Finale Title + Slamming Stamp (22.25..30.0s)
    if t >= 22.25:
        sp = spring(ramp(t, 22.25, 23.05))
        op = c01(sp * 1.1)
        f1 = make_font("Nirmala UI", 78, True)
        f2 = make_font("Nirmala UI", 56, True)
        t1, t2 = "हरियाणा का किसान", "मिट्टी का असली हीरो"
        w1 = QFontMetricsF(f1).horizontalAdvance(t1)
        w2 = QFontMetricsF(f2).horizontalAdvance(t2)
        bw = max(w1, w2) + 86
        p.save()
        p.translate(W * 0.5, 290)
        sc = 0.9 + 0.1 * sp
        p.scale(sc, sc)
        p.setBrush(qc((16, 10, 7), 220 * op))
        p.setPen(QPen(qc(GOLD, 248 * op), 4))
        p.drawRoundedRect(QRectF(-bw * 0.5, -104, bw, 208), 16, 16)
        p.setFont(f1)
        p.setPen(qc(GOLD, 255 * op))
        p.drawText(QPointF(-w1 * 0.5, -10), t1)
        p.setFont(f2)
        p.setPen(qc(CREAM, 255 * op))
        p.drawText(QPointF(-w2 * 0.5, 70), t2)
        p.restore()

        if t >= 22.5:
            sk = ramp(t, 22.5, 22.95)
            ssc = 1.95 - 0.95 * spring(sk)
            sop = int(min(1.0, sk * 2.2) * 246)
            p.save()
            p.translate(W - 210, 515)
            p.rotate(-8)
            p.scale(ssc, ssc)
            fs = make_font("Nirmala UI", 38, True)
            st = "किसान दिवस"
            sw = QFontMetricsF(fs).horizontalAdvance(st)
            p.setBrush(qc((30, 12, 8), int(sop * 0.9)))
            p.setPen(QPen(qc(GOLD, sop), 5))
            p.drawRoundedRect(QRectF(-sw / 2 - 24, -40, sw + 48, 62), 8, 8)
            p.setFont(fs)
            p.setPen(qc(GOLD, sop))
            p.drawText(QPointF(-sw / 2, 5), st)
            p.restore()

    # Word-highlighted Hindi documentary subtitles (Reels safe zone)
    active = next((r for r in VO_META if r["start"] - 0.05 <= t <= r["end"] + 0.45), None)
    if active:
        words = active["text"].split()
        dur = max(0.3, active["end"] - active["start"])
        wi_act = min(len(words) - 1, max(0, int(((t - active["start"]) / dur) * len(words))))
        op = min(ramp(t, active["start"] - 0.05, active["start"] + 0.14), 1 - ramp(t, active["end"] + 0.22, active["end"] + 0.45))
        f_sub = make_font("Nirmala UI", 47, True)
        fm = QFontMetricsF(f_sub)
        lines, cur = [], []
        for i, w in enumerate(words):
            test = " ".join([x[1] for x in cur] + [w])
            if cur and fm.horizontalAdvance(test) > 890:
                lines.append(cur)
                cur = []
            cur.append((i, w))
        if cur:
            lines.append(cur)
        sp_w = fm.horizontalAdvance(" ")
        by = 1585 - (len(lines) - 1) * 70
        for li, ln in enumerate(lines):
            lw = sum(fm.horizontalAdvance(wt) for _, wt in ln) + sp_w * (len(ln) - 1)
            x = (W - lw) * 0.5
            y = by + li * 72
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qc((16, 10, 6), 224 * op))
            p.drawRoundedRect(QRectF(x - 24, y - 50, lw + 48, 70), 12, 12)
            p.setFont(f_sub)
            for wi, wt in ln:
                ww = fm.horizontalAdvance(wt)
                if wi == wi_act:
                    p.setBrush(qc(GOLD, 248 * op))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawRoundedRect(QRectF(x - 7, y - 43, ww + 14, 58), 7, 7)
                    p.setPen(qc(DARK, 255 * op))
                    p.drawText(QPointF(x, y), wt)
                else:
                    p.setPen(qc(CREAM, 255 * op))
                    p.drawText(QPointF(x, y), wt)
                x += ww + sp_w

    # Gentle cinematic vignette + organic film grain
    vig = QRadialGradient(W * 0.5, H * 0.48, H * 0.64)
    vig.setColorAt(0.56, qc((0, 0, 0), 0))
    vig.setColorAt(1.0, qc((8, 5, 3), 108))
    p.fillRect(0, 0, W, H, vig)

    ox, oy = int((t * 173) % 256), int((t * 97) % 256)
    for gy in range(-oy, H, 256):
        for gx in range(-ox, W, 256):
            p.drawImage(gx, gy, GRAIN_QI)

    if t > 29.25:
        p.setBrush(qc((8, 5, 3), int(ramp(t, 29.25, DUR) * 210)))
        p.drawRect(0, 0, W, H)
    p.end()


def render_one(t):
    rgb = sample_scene(t)
    bgra_in = np.empty((H, W, 4), dtype=np.uint8)
    bgra_in[:, :, 2] = rgb[:, :, 0]
    bgra_in[:, :, 1] = rgb[:, :, 1]
    bgra_in[:, :, 0] = rgb[:, :, 2]
    bgra_in[:, :, 3] = 255
    qi = QImage(bgra_in.tobytes(), W, H, W * 4, QImage.Format.Format_ARGB32).copy()
    draw_overlay(qi, t)
    raw = qi.bits().asstring(qi.sizeInBytes())
    return np.frombuffer(raw, dtype=np.uint8).reshape(H, W, 4).copy()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "full"
    if mode == "probe":
        pdir = V3_DIR / "probe"
        pdir.mkdir(parents=True, exist_ok=True)
        for ts in [0.6, 2.2, 5.2, 14.5, 19.0, 25.0]:
            bgra = render_one(ts)
            cv2.imwrite(str(pdir / f"v3_{ts:05.2f}.jpg"), bgra[:, :, :3], [int(cv2.IMWRITE_JPEG_QUALITY), 90])
            print(f"probe v3_{ts:05.2f}.jpg", flush=True)
        return

    t_start = time.time()
    enc = subprocess.Popen(
        [
            "ffmpeg", "-nostdin", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", str(AUD_DIR / "kisan_v3_master.wav"),
            "-map", "0:v", "-map", "1:a",
            "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "14", "-b:v", "22M", "-maxrate", "34M",
            "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-c:a", "aac", "-b:a", "256k", "-t", "30.000", "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        stdin=subprocess.PIPE,
    )
    for n in range(TOTAL_FRAMES):
        bgra = render_one(n / FPS)
        enc.stdin.write(bgra.tobytes())
        if (n + 1) % 150 == 0:
            print(f"[V3 Cinema] {n + 1}/{TOTAL_FRAMES} ({(n + 1) / TOTAL_FRAMES * 100:.0f}%) elapsed {time.time() - t_start:.1f}s", flush=True)
    enc.stdin.close()
    rc = enc.wait()
    if rc != 0:
        sys.exit(f"ffmpeg failed rc={rc}")
    print(f"[V3 Cinema] DONE in {time.time() - t_start:.2f}s -> {OUT_MP4}", flush=True)


if __name__ == "__main__":
    main()
