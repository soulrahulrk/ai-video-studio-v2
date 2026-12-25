import json
import math
import os
import pathlib
import subprocess
import sys

# Reuse bundled PyQt6 6.12.1 for 100% FLAWLESS native Windows DirectWrite/HarfBuzz Devanagari shaping!
sys.path.insert(0, r"c:\Users\rahul\Videos\gta\DostiStudio\lib")
import numpy as np
from PIL import Image
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor, QFont, QFontMetricsF, QGuiApplication, QImage,
    QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient,
)

app = QGuiApplication([])

PROJ = pathlib.Path(r"c:\Users\rahul\Videos\gta\haryana-kisan")
ASSETS = PROJ / "assets"
AUD = PROJ / "audio"
OUT_MP4 = pathlib.Path(r"c:\Users\rahul\Videos\gta\Haryana_Kisan_Diwas_2026.mp4")

W, H, FPS, TOTAL_S = 1080, 1920, 30, 30.0
TOTAL_FRAMES = int(FPS * TOTAL_S)

def qc(r, g, b, a=255):
    return QColor(int(r), int(g), int(b), int(max(0, min(255, a))))

SAFFRON = (234, 152, 24)
GOLD = (245, 190, 56)
RUST = (168, 52, 26)
EARTH = (48, 34, 24)
CREAM = (248, 241, 224)

def clamp01(x): return max(0.0, min(1.0, x))
def lerp(a, b, t): return a + (b - a) * t
def ease_io(t):
    t = clamp01(t)
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2
def ease_out(t):
    t = clamp01(t)
    return 1 - (1 - t) ** 3
def ramp(t, a, b): return clamp01((t - a) / (b - a))

def make_font(family, px, bold=True):
    f = QFont(family)
    f.setPixelSize(int(px))
    f.setBold(bold)
    return f

def load_qimg(path, target_w, target_h):
    with Image.open(path) as im:
        im = im.convert("RGB")
        sr = im.width / im.height
        tr = target_w / target_h
        if sr > tr:
            nw = int(round(im.height * tr))
            l = (im.width - nw) // 2
            im = im.crop((l, 0, l + nw, im.height))
        else:
            nh = int(round(im.width / tr))
            tp = (im.height - nh) // 2
            im = im.crop((0, tp, im.width, tp + nh))
        im = im.resize((target_w, target_h), Image.Resampling.LANCZOS)
        data = im.tobytes("raw", "RGB")
        qi = QImage(data, target_w, target_h, target_w * 3, QImage.Format.Format_RGB888).copy()
        return qi

print("Loading authentic Haryana photography & India/Haryana map...", flush=True)
IM_ROTI = load_qimg(ASSETS / "haryana_roti.jpg", 900, 1200)
IM_WHEAT_HANDS = load_qimg(ASSETS / "wheat_hands.jpg", 960, 1440)
IM_SARSON = load_qimg(ASSETS / "sarson_dawn.jpg", 960, 1440)
IM_WHEAT_REAL = load_qimg(ASSETS / "haryana_wheat_real.jpg", 1080, 720)
IM_SUNSET = load_qimg(ASSETS / "sunset_finale.jpg", 1080, 1680)

VO_META = json.loads((AUD / "vo_timing.json").read_text(encoding="utf-8"))
MAP_STATES = json.loads((ASSETS / "india_haryana_lite.json").read_text(encoding="utf-8"))

# Map layout: completely clear of top photo cards and bottom wheat card!
MAP_CX, MAP_CY = 1950.0, 2760.0
MAP_SCALE = 54.0
LON0, LAT0 = 82.0, 22.5

def ll_to_world(lon, lat):
    x = MAP_CX + (lon - LON0) * MAP_SCALE * 0.92
    y = MAP_CY - (lat - LAT0) * MAP_SCALE
    return x, y

STATE_PATHS = []
HARYANA_PATH = None
for st in MAP_STATES:
    sp = QPainterPath()
    for ring in st["rings"]:
        if len(ring) < 3: continue
        x0, y0 = ll_to_world(ring[0][0], ring[0][1])
        sp.moveTo(x0, y0)
        for pt in ring[1:]:
            px, py = ll_to_world(pt[0], pt[1])
            sp.lineTo(px, py)
        sp.closeSubpath()
    if st["is_haryana"]:
        HARYANA_PATH = sp
    else:
        STATE_PATHS.append(sp)

# Well-spaced Haryana city labels (zero overlap!)
HR_CITIES = [
    ("सिरसा", 75.03, 29.53, -124, -18),
    ("हिसार", 75.72, 29.15, -122,  36),
    ("कैथल", 76.40, 29.80,  -22, -38),
    ("करनाल", 76.99, 29.69,   26, -16),
    ("जींद",  76.32, 29.32,  -12,  52),
]
HR_HUB = ll_to_world(76.35, 29.30)
INDIA_DESTS = [
    ("दिल्ली",   77.21, 28.61,  28,  20),
    ("मुंबई",    72.88, 19.08, -102, 10),
    ("कोलकाता",  88.36, 22.57,  20, 10),
    ("बेंगलुरु",  77.59, 12.97, -116, 16),
    ("चेन्नई",   80.27, 13.08,  20, 16),
    ("गुवाहाटी",  91.73, 26.14,  18,  6),
]

# Spacious museum wall layout — ZERO overlaps!
CARDS = [
    {"id": "roti",   "im": IM_ROTI,        "x": 580,  "y": 760,  "w": 760, "h": 1013, "rot": -2.0, "cap": "चूल्हे की रोटी • हरियाणा"},
    {"id": "hands",  "im": IM_WHEAT_HANDS, "x": 1950, "y": 720,  "w": 840, "h": 1260, "rot":  1.4, "cap": "सोना उगाते हाथ"},
    {"id": "sarson", "im": IM_SARSON,      "x": 3340, "y": 980,  "w": 880, "h": 1320, "rot": -1.3, "cap": "सरसों के खेत • सुबह का कोहरा"},
    {"id": "wheat",  "im": IM_WHEAT_REAL,  "x": 390,  "y": 3500, "w": 900, "h": 600,  "rot":  1.4, "cap": "हरियाणा के गेहूँ के खेत"},
    {"id": "sunset", "im": IM_SUNSET,      "x": 3480, "y": 3480, "w": 940, "h": 1460, "rot":  0.0, "cap": "मिट्टी का असली हीरो"},
]

CAM_KEYS = [
    (0.00,   580,   760, 1.28),
    (0.95,   580,   760, 1.15),
    (1.65,  1950,   720, 1.14),
    (2.90,  1950,   800, 1.22),
    (3.85,  3340,   980, 1.13),
    (7.35,  3340,   890, 1.20),
    (8.60,  1950,  2680, 0.52),
    (11.40, 1820,  2380, 0.88),
    (13.60, 1950,  2790, 0.52),
    (16.20, 1950,  2840, 0.51),
    (17.50,  390,  3410, 0.96),
    (20.90,  420,  3380, 0.92),
    (22.35, 3480,  3480, 0.99),
    (26.70, 3480,  3430, 1.03),
    (28.45, 1950,  2280, 0.232),
    (29.99, 1950,  2280, 0.230),
]

def cam_at(t):
    if t <= CAM_KEYS[0][0]: return CAM_KEYS[0][1:]
    for (t0, x0, y0, z0), (t1, x1, y1, z1) in zip(CAM_KEYS, CAM_KEYS[1:]):
        if t <= t1:
            k = ease_io((t - t0) / max(0.001, t1 - t0))
            return lerp(x0, x1, k), lerp(y0, y1, k), lerp(z0, z1, k)
    return CAM_KEYS[-1][1:]

rng = np.random.default_rng(2312)
MOTES = [(float(rng.uniform(0, W)), float(rng.uniform(0, H)), float(rng.uniform(2, 5.5)), float(rng.uniform(18, 52)), float(rng.uniform(0, 6.28))) for _ in range(44)]

def draw_string(p, p0, p1, prog, color=GOLD, width=7, sag=75):
    if prog <= 0: return
    steps = 36
    path = QPainterPath()
    x0, y0 = p0; x1, y1 = p1
    mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5 + sag
    max_s = max(1, int(steps * clamp01(prog)))
    for i in range(max_s + 1):
        u = i / steps
        px = (1 - u) ** 2 * x0 + 2 * (1 - u) * u * mx + u ** 2 * x1
        py = (1 - u) ** 2 * y0 + 2 * (1 - u) * u * my + u ** 2 * y1
        if i == 0: path.moveTo(px, py)
        else: path.lineTo(px, py)
    pen = QPen(qc(*color, 230), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    p.setPen(pen); p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)

def draw_text_center(p, text, cx, cy, font, color):
    p.setFont(font)
    fm = QFontMetricsF(font)
    tw = fm.horizontalAdvance(text)
    p.setPen(color)
    p.drawText(QPointF(cx - tw * 0.5, cy), text)
    return tw

def draw_map(p, t):
    board = QRectF(MAP_CX - 960, MAP_CY - 1060, 1920, 2140)
    p.setPen(QPen(qc(168, 128, 66, 225), 7))
    p.setBrush(qc(242, 232, 208, 242))
    p.drawRoundedRect(board, 28, 28)

    # Crisp shaped Devanagari map title
    draw_text_center(p, "भारत का अन्न भंडार — हरियाणा", MAP_CX, MAP_CY - 960, make_font("Nirmala UI", 64, True), qc(*EARTH))

    # India states
    p.setPen(QPen(qc(112, 92, 68, 180), 2.5))
    p.setBrush(qc(216, 204, 178))
    for sp in STATE_PATHS:
        p.drawPath(sp)

    # Glowing saffron-gold HARYANA
    if HARYANA_PATH is not None:
        glow = ramp(t, 8.2, 9.6)
        pulse = 0.85 + 0.15 * math.sin(t * 4.0)
        p.setBrush(qc(234, 140, 18, int(245 * max(0.35, glow))))
        p.setPen(QPen(qc(150, 38, 18, int(255 * pulse)), 7))
        p.drawPath(HARYANA_PATH)

    # Haryana district markers (fade interior जींद smoothly when nationwide routes launch to keep map spotless)
    f_city = make_font("Nirmala UI", 30, True)
    for idx, (cname, lon, lat, dx, dy) in enumerate(HR_CITIES):
        cp = ramp(t, 9.7 + idx * 0.30, 10.1 + idx * 0.30)
        if cname == "जींद":
            cp *= (1.0 - ramp(t, 12.0, 12.4))
        if cp <= 0.01: continue
        cx, cy = ll_to_world(lon, lat)
        p.setBrush(qc(*RUST, int(255 * cp))); p.setPen(QPen(qc(*CREAM, int(255 * cp)), 3))
        r = 10 * ease_out(cp)
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setFont(f_city); p.setPen(qc(*EARTH, int(255 * cp)))
        p.drawText(QPointF(cx + dx, cy + dy), cname)

    # Animated golden grain routes across India
    if t >= 12.1:
        for i, (dname, lon, lat, ldx, ldy) in enumerate(INDIA_DESTS):
            rp = ramp(t, 12.1 + i * 0.24, 13.6 + i * 0.24)
            dx, dy = ll_to_world(lon, lat)
            draw_string(p, HR_HUB, (dx, dy), rp, color=RUST if i == 0 else SAFFRON, width=8, sag=-110)
            if rp > 0.72:
                ap = int(245 * ramp(rp, 0.72, 1.0))
                p.setBrush(qc(*RUST, ap)); p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(dx, dy), 11, 11)
                p.setFont(f_city); p.setPen(qc(*EARTH, ap))
                p.drawText(QPointF(dx + ldx, dy + ldy), dname)

    # Real verified stat cards positioned cleanly below map, clear of subtitle bar!
    stats = [
        (8.6,  MAP_CX - 870, MAP_CY + 790, "1.4%",   "देश की धरती"),
        (11.6, MAP_CX - 265, MAP_CY + 790, "~14%",   "केंद्रीय अन्न भंडार"),
        (13.2, MAP_CX + 340, MAP_CY + 790, "20–30%", "गेहूँ योगदान"),
    ]
    f_big = make_font("Impact", 88, True)
    f_sub = make_font("Nirmala UI", 34, True)
    for st_t, sx, sy, val, lbl in stats:
        sp = ease_out(ramp(t, st_t, st_t + 0.5))
        if sp <= 0: continue
        yy = sy + (1 - sp) * 30
        p.setBrush(qc(38, 26, 18, int(240 * sp)))
        p.setPen(QPen(qc(*GOLD, int(240 * sp)), 4))
        p.drawRoundedRect(QRectF(sx, yy, 530, 195), 16, 16)
        p.setFont(f_big); p.setPen(qc(*GOLD, int(255 * sp)))
        p.drawText(QPointF(sx + 34, yy + 104), val)
        p.setFont(f_sub); p.setPen(qc(*CREAM, int(255 * sp)))
        p.drawText(QPointF(sx + 34, yy + 162), lbl)

def draw_card(p, c):
    x, y, w, h, rot = c["x"], c["y"], c["w"], c["h"], c["rot"]
    p.save()
    p.translate(x, y); p.rotate(rot)
    # Shadow
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(qc(0, 0, 0, 115))
    p.drawRoundedRect(QRectF(-w/2 - 22 + 16, -h/2 - 22 + 22, w + 44, h + 114), 10, 10)
    # Cream archival frame
    p.setBrush(qc(248, 242, 228))
    p.drawRoundedRect(QRectF(-w/2 - 22, -h/2 - 22, w + 44, h + 114), 8, 8)
    # Photo
    p.drawImage(QRectF(-w/2, -h/2, w, h), c["im"])
    # Caption (100% shaped Devanagari!)
    draw_text_center(p, c["cap"], 0, h/2 + 56, make_font("Nirmala UI", 36, True), qc(*EARTH))
    # Brass push-pin
    p.setBrush(qc(*RUST)); p.drawEllipse(QPointF(0, -h/2 - 4), 17, 17)
    p.setBrush(qc(255, 224, 180)); p.drawEllipse(QPointF(-4, -h/2 - 8), 5, 5)
    p.restore()

def draw_hud(p, t):
    # Top date badge
    if 0.05 <= t < 21.8:
        txt = "23 दिसम्बर 2026  •  किसान दिवस"
        f_b = make_font("Nirmala UI", 31, True)
        fm = QFontMetricsF(f_b); bw = fm.horizontalAdvance(txt)
        bx = (W - bw) * 0.5
        p.setBrush(qc(24, 16, 11, 215)); p.setPen(QPen(qc(*GOLD, 220), 2.5))
        p.drawRoundedRect(QRectF(bx - 30, 132, bw + 60, 58), 29, 29)
        p.setFont(f_b); p.setPen(qc(*GOLD))
        p.drawText(QPointF(bx, 172), txt)

    # Opening hook headline (0.05..2.95s)
    if 0.05 <= t <= 2.95:
        op = min(ramp(t, 0.05, 0.25), 1 - ramp(t, 2.55, 2.95))
        txt = "हर रोटी के पीछे..."
        f_h = make_font("Nirmala UI", 64, True)
        fm = QFontMetricsF(f_h); tw = fm.horizontalAdvance(txt)
        x0 = (W - tw) * 0.5
        sw = ease_out(ramp(t, 0.12, 0.55))
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(qc(*GOLD, int(244 * op)))
        p.drawRoundedRect(QRectF(x0 - 24, 266, (tw + 48) * sw, 92), 10, 10)
        if sw > 0.2:
            p.setFont(f_h); p.setPen(qc(*EARTH, int(255 * op)))
            p.drawText(QPointF(x0, 336), txt)

    # Grand emotional finale title + slamming tribute stamp (22.25..30.0s)
    if t >= 22.25:
        op = ease_out(ramp(t, 22.25, 23.0))
        f1 = make_font("Nirmala UI", 72, True)
        f2 = make_font("Nirmala UI", 54, True)
        t1, t2 = "हरियाणा का किसान", "मिट्टी का असली हीरो"
        w1 = QFontMetricsF(f1).horizontalAdvance(t1)
        box_w = max(w1, QFontMetricsF(f2).horizontalAdvance(t2)) + 76
        p.setBrush(qc(20, 12, 8, int(222 * op))); p.setPen(QPen(qc(*GOLD, int(245 * op)), 4))
        p.drawRoundedRect(QRectF((W - box_w) * 0.5, 168, box_w, 198), 14, 14)
        draw_text_center(p, t1, W * 0.5, 256, f1, qc(*GOLD, int(255 * op)))
        draw_text_center(p, t2, W * 0.5, 334, f2, qc(*CREAM, int(255 * op)))

        # Slamming tribute stamp
        sk = ramp(t, 22.45, 22.68)
        sc = 1.9 - 0.9 * ease_out(sk)
        sop = int(min(1.0, sk * 2.0) * 242)
        p.save(); p.translate(W - 220, 472); p.rotate(-8); p.scale(sc, sc)
        fs = make_font("Nirmala UI", 38, True)
        st = "किसान दिवस"
        sw = QFontMetricsF(fs).horizontalAdvance(st)
        p.setBrush(qc(32, 14, 10, int(sop * 0.88))); p.setPen(QPen(qc(*GOLD, sop), 5))
        p.drawRoundedRect(QRectF(-sw/2 - 24, -40, sw + 48, 62), 8, 8)
        p.setFont(fs); p.setPen(qc(*GOLD, sop))
        p.drawText(QPointF(-sw/2, 5), st)
        p.restore()

    # Word-highlighted Hindi documentary subtitles (Reels safe zone, crisp Nirmala UI!)
    active = next((r for r in VO_META if r["start"] - 0.05 <= t <= r["end"] + 0.45), None)
    if active:
        words = active["text"].split()
        dur = max(0.3, active["end"] - active["start"])
        wi_act = min(len(words) - 1, max(0, int(((t - active["start"]) / dur) * len(words))))
        op = min(ramp(t, active["start"] - 0.05, active["start"] + 0.14), 1 - ramp(t, active["end"] + 0.22, active["end"] + 0.45))
        f_sub = make_font("Nirmala UI", 46, True)
        fm = QFontMetricsF(f_sub)
        lines, cur = [], []
        for i, w in enumerate(words):
            test = " ".join([x[1] for x in cur] + [w])
            if cur and fm.horizontalAdvance(test) > 880:
                lines.append(cur); cur = []
            cur.append((i, w))
        if cur: lines.append(cur)
        sp_w = fm.horizontalAdvance(" ")
        by = 1580 - (len(lines) - 1) * 68
        for li, ln in enumerate(lines):
            lw = sum(fm.horizontalAdvance(wt) for _, wt in ln) + sp_w * (len(ln) - 1)
            x = (W - lw) * 0.5; y = by + li * 70
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(qc(20, 13, 9, int(220 * op)))
            p.drawRoundedRect(QRectF(x - 22, y - 48, lw + 44, 68), 10, 10)
            p.setFont(f_sub)
            for wi, wt in ln:
                ww = fm.horizontalAdvance(wt)
                if wi == wi_act:
                    p.setBrush(qc(*GOLD, int(246 * op))); p.setPen(Qt.PenStyle.NoPen)
                    p.drawRoundedRect(QRectF(x - 7, y - 42, ww + 14, 56), 6, 6)
                    p.setPen(qc(*EARTH, int(255 * op)))
                    p.drawText(QPointF(x, y), wt)
                else:
                    p.setPen(qc(*CREAM, int(255 * op)))
                    p.drawText(QPointF(x, y), wt)
                x += ww + sp_w

    # Gentle sunlit dust / golden wheat chaff motes
    p.setPen(Qt.PenStyle.NoPen)
    for mx, my, mr, mv, mph in MOTES:
        px = (mx + math.sin(t * 0.6 + mph) * 26) % W
        py = (my - mv * t) % H
        alpha = int(42 + 34 * math.sin(t * 1.4 + mph))
        p.setBrush(qc(255, 224, 150, alpha))
        p.drawEllipse(QPointF(px, py), mr, mr)

    if t > 29.25:
        p.setBrush(qc(12, 8, 5, int(ramp(t, 29.25, 30.0) * 190)))
        p.drawRect(0, 0, W, H)

def render_frame(img, t):
    p = QPainter(img)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing | QPainter.RenderHint.SmoothPixmapTransform)

    cx, cy, z = cam_at(t)
    # Warm soil-to-bronze radial documentary board backdrop
    grad = QRadialGradient(W * 0.5, H * 0.44, H * 0.85)
    grad.setColorAt(0.0, qc(68, 48, 32))
    grad.setColorAt(0.55, qc(38, 26, 18))
    grad.setColorAt(1.0, qc(18, 12, 9))
    p.fillRect(0, 0, W, H, grad)

    # Subtle world-anchored grid lines
    step = 180 * z
    if step > 18:
        ox = (-cx * z + W * 0.5) % step
        oy = (-cy * z + H * 0.5) % step
        p.setPen(QPen(qc(245, 200, 110, 18), 1))
        x = ox
        while x < W: p.drawLine(QPointF(x, 0), QPointF(x, H)); x += step
        y = oy
        while y < H: p.drawLine(QPointF(0, y), QPointF(W, y)); y += step

    # Continuous world transform
    p.save()
    p.translate(W * 0.5, H * 0.5); p.scale(z, z); p.translate(-cx, -cy)

    # Map board draw order: draw map before story threads? No, edge-to-edge threads look great drawn either way; keep clean!
    draw_map(p, t)

    # Connecting golden/saffron story threads (clean edge-to-edge, never crossing map labels!)
    draw_string(p, (960, 740), (1520, 720), ramp(t, 0.7, 1.5), color=GOLD, width=9, sag=55)
    draw_string(p, (2380, 750), (2890, 960), ramp(t, 3.0, 4.0), color=GOLD, width=9, sag=60)
    draw_string(p, (3290, 1690), (2890, 1840), ramp(t, 7.2, 8.6), color=RUST, width=10, sag=45)
    draw_string(p, (995, 3320), (855, 3440), ramp(t, 16.5, 17.6), color=GOLD, width=10, sag=55)
    draw_string(p, (2905, 3480), (2995, 3480), ramp(t, 21.0, 22.4), color=GOLD, width=11, sag=40)

    for c in CARDS:
        draw_card(p, c)

    # Highlighter quote cleanly placed ABOVE the wheat photo (zero subtitle overlap!)
    if t >= 17.0:
        hq = ease_out(ramp(t, 17.2, 18.0))
        fq = make_font("Nirmala UI", 54, True)
        qt = "पसीना बनकर सोना उगता है।"
        qw = QFontMetricsF(fq).horizontalAdvance(qt)
        qx, qy = 390 - qw * 0.5, 3110
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(qc(*GOLD, 242))
        p.drawRoundedRect(QRectF(qx - 26, qy - 54, (qw + 52) * hq, 78), 10, 10)
        if hq > 0.25:
            p.setFont(fq); p.setPen(qc(*EARTH))
            p.drawText(QPointF(qx, qy), qt)

    p.restore()
    draw_hud(p, t)
    p.end()

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "full"
    img = QImage(W, H, QImage.Format.Format_RGB32)
    if mode == "probe":
        out_dir = PROJ / "probe"
        out_dir.mkdir(exist_ok=True)
        for ts in [0.4, 2.2, 5.2, 11.8, 15.0, 19.0, 25.0, 29.1]:
            render_frame(img, ts)
            img.save(str(out_dir / f"qp_{ts:05.2f}.jpg"), "JPG", 88)
            print(f"probe qp_{ts:05.2f}.jpg", flush=True)
        return

    enc = subprocess.Popen(
        [
            "ffmpeg", "-nostdin", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", str(AUD / "haryana_master.wav"),
            "-map", "0:v", "-map", "1:a",
            "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "17", "-b:v", "14M", "-maxrate", "24M",
            "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-c:a", "aac", "-b:a", "256k", "-t", "30.000", "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        stdin=subprocess.PIPE,
    )
    for n in range(TOTAL_FRAMES):
        render_frame(img, n / FPS)
        enc.stdin.write(img.bits().asstring(img.sizeInBytes()))
        if (n + 1) % 150 == 0:
            print(f"Rendered {n + 1}/{TOTAL_FRAMES} frames ({(n+1)/TOTAL_FRAMES*100:.0f}%)", flush=True)
    enc.stdin.close()
    rc = enc.wait()
    if rc != 0:
        sys.exit(f"ffmpeg failed rc={rc}")
    print(f"DONE -> {OUT_MP4}")

if __name__ == "__main__":
    main()
