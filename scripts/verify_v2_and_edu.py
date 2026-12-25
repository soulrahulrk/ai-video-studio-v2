"""Smoke-test all 56 animation components, SQLite AssetLibrary semantic search, 6 engines, and build Edu Demo visuals + spec."""

import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, r"c:\Users\rahul\Videos\gta")
sys.path.insert(0, r"c:\Users\rahul\Videos\gta\DostiStudio\lib")

from studio_v2.animations import ANIMATIONS, list_animations
from studio_v2.asset_library import AssetLibrary
from studio_v2.engines import ENGINES, select_engine
from studio_v2.media_toolkit import get_toolkit_report
from studio_v2.schema import (
    AudioSpec, CameraKey, CardSpec, HudSpec, PaletteSpec, ProjectSpec, RenderSpec, ThreadSpec, VoiceLine,
)

# 1. Smoke-test ALL 56 animation functions!
a = np.full((64, 64, 3), 120, dtype=np.uint8)
b = np.full((64, 64, 3), 200, dtype=np.uint8)
dm = np.linspace(0, 1, 64 * 64, dtype=np.float32).reshape(64, 64)
passed = 0
for name, fn in ANIMATIONS.items():
    if name.startswith("trans_"):
        out = fn(a, b, 0.5)
    elif name == "depth_25d_warp":
        out = fn(a, dm, 0.4, -0.2)
    elif name in ("light_vignette_cinematic", "light_rim_bloom", "grade_golden_hour", "grade_teal_orange", "grade_film_grain", "grade_archival_sepia"):
        out = fn(a)
    elif name in ("depth_focus_pull",):
        out = fn(a, 0.4)
    elif name in ("motion_directional_blur",):
        out = fn(a)
    elif name in ("motion_smooth_trail",):
        out = fn(a, b)
    elif name == "depth_layer_stack":
        out = fn(10.0)
    elif name == "map_arc_route" or name == "diag_curved_thread":
        out = fn((0, 0), (100, 100), 0.7)
    elif name == "map_traveling_packet":
        out = fn([(0, 0), (50, 50), (100, 100)], 0.5)
    elif name == "diag_callout_leader":
        out = fn((0, 0), (80, 60), 0.6)
    elif name == "chart_count_up":
        out = fn(0.8, 100.0)
    else:
        out = fn(0.5)
    assert out is not None, f"{name} returned None"
    passed += 1
print(f"ANIMATIONS OK: {passed}/{len(list_animations())} components passed smoke test")

# 2. Test SQLite Asset Library + Semantic Cosine Search + Dedup!
lib = AssetLibrary()
n_idx = lib.index_directory(pathlib.Path(r"c:\Users\rahul\Videos\gta\haryana-kisan\assets"), tags="haryana agriculture kisan", license_name="verified_local/wikimedia", source="haryana-kisan")
print("ASSET LIBRARY STATS:", json.dumps(lib.stats()))
hits = lib.search("golden wheat hands grain", asset_type="image", limit=3)
print("SEMANTIC SEARCH 'golden wheat hands grain':", [(h["name"], h["score"]) for h in hits])

# 3. Verify 6 engines + auto-router + toolkit report
print("ENGINES:", list(ENGINES.keys()))
print("ROUTER SAMPLES:", {k: select_engine(k, allow_fallback=False) for k in ["hindi_doc", "kinetic_type", "math", "3d_cinematic", "3d_webgl", "vector_choreo"]})
tk = get_toolkit_report()
print(f"MEDIA TOOLKIT: {tk['models_found_on_disk']} local model files on disk")

# 4. Generate 3 crisp educational diagram slides (Photosynthesis) via PyQt6!
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QGuiApplication, QImage, QLinearGradient, QPainter, QPen, QRadialGradient

app = QGuiApplication.instance() or QGuiApplication([])
edu_dir = pathlib.Path(r"c:\Users\rahul\Videos\gta\studio_v2\projects\edu_photosynthesis")
img_dir = edu_dir / "assets"
img_dir.mkdir(parents=True, exist_ok=True)


def make_edu_card(filename, title, subtitle, bg1, bg2, accent, draw_fn):
    W, H = 900, 1200
    qi = QImage(W, H, QImage.Format.Format_RGB32)
    p = QPainter(qi)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    g = QLinearGradient(0, 0, 0, H)
    g.setColorAt(0.0, QColor(*bg1))
    g.setColorAt(1.0, QColor(*bg2))
    p.fillRect(0, 0, W, H, g)
    draw_fn(p, W, H, QColor(*accent))
    # Title bar
    ft = QFont("Segoe UI"); ft.setPixelSize(56); ft.setBold(True)
    p.setFont(ft); p.setPen(QColor(*accent))
    tw = QFontMetricsF(ft).horizontalAdvance(title)
    p.drawText(QPointF((W - tw) * 0.5, 130), title)
    fs = QFont("Segoe UI"); fs.setPixelSize(30); fs.setBold(False)
    p.setFont(fs); p.setPen(QColor(235, 244, 232))
    sw = QFontMetricsF(fs).horizontalAdvance(subtitle)
    p.drawText(QPointF((W - sw) * 0.5, H - 80), subtitle)
    p.end()
    out = img_dir / filename
    qi.save(str(out), "JPG", 94)
    return str(out)


def draw_sun_leaf(p, W, H, acc):
    # Glowing Sun
    rg = QRadialGradient(220, 340, 210)
    rg.setColorAt(0.0, QColor(255, 230, 110, 255))
    rg.setColorAt(0.5, QColor(245, 180, 45, 120))
    rg.setColorAt(1.0, QColor(245, 180, 45, 0))
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(rg)
    p.drawEllipse(QPointF(220, 340), 210, 210)
    p.setBrush(QColor(255, 224, 92))
    p.drawEllipse(QPointF(220, 340), 82, 82)
    # Light beams hitting leaf
    p.setPen(QPen(QColor(255, 220, 100, 185), 8, Qt.PenStyle.DashLine))
    for i in range(4):
        p.drawLine(QPointF(275 + i * 18, 395), QPointF(440 + i * 55, 635))
    # Stylized green leaf
    p.setPen(QPen(QColor(180, 245, 165), 6)); p.setBrush(QColor(46, 138, 72))
    p.drawEllipse(QPointF(540, 720), 230, 145)
    p.setPen(QPen(QColor(205, 255, 185), 6))
    p.drawLine(QPointF(330, 720), QPointF(750, 720))
    f = QFont("Segoe UI"); f.setPixelSize(34); f.setBold(True)
    p.setFont(f); p.setPen(QColor(255, 255, 255))
    p.drawText(QPointF(428, 732), "Chlorophyll")
    p.setPen(acc)
    p.drawText(QPointF(150, 960), "Sunlight + CO2 + H2O")


def draw_equation(p, W, H, acc):
    boxes = [("6 CO₂", "Carbon Dioxide", 160), ("6 H₂O", "Water", 480), ("C₆H₁₂O₆", "Glucose Sugar", 160), ("6 O₂", "Oxygen", 480)]
    f_big = QFont("Segoe UI"); f_big.setPixelSize(58); f_big.setBold(True)
    f_sm = QFont("Segoe UI"); f_sm.setPixelSize(26); f_sm.setBold(False)
    for i, (val, lbl, bx) in enumerate(boxes):
        by = 300 if i < 2 else 710
        p.setBrush(QColor(22, 48, 38)); p.setPen(QPen(acc if i >= 2 else QColor(125, 212, 165), 5))
        p.drawRoundedRect(QRectF(bx, by, 280, 190), 22, 22)
        p.setFont(f_big); p.setPen(acc if i >= 2 else QColor(235, 255, 240))
        tw = QFontMetricsF(f_big).horizontalAdvance(val)
        p.drawText(QPointF(bx + (280 - tw) * 0.5, by + 102), val)
        p.setFont(f_sm); p.setPen(QColor(215, 232, 222))
        sw = QFontMetricsF(f_sm).horizontalAdvance(lbl)
        p.drawText(QPointF(bx + (280 - sw) * 0.5, by + 150), lbl)
    p.setFont(f_big); p.setPen(acc)
    p.drawText(QPointF(425, 415), "+")
    p.drawText(QPointF(425, 825), "+")
    p.setPen(QPen(acc, 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(450, 525), QPointF(450, 665))
    p.drawLine(QPointF(420, 632), QPointF(450, 668))
    p.drawLine(QPointF(480, 632), QPointF(450, 668))
    p.setFont(f_sm); p.setPen(QColor(255, 235, 160))
    p.drawText(QPointF(480, 600), "Sunlight Energy")


def draw_cycle(p, W, H, acc):
    cx, cy, r = W * 0.5, 610, 235
    p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(acc, 12, Qt.PenStyle.DashLine))
    p.drawEllipse(QPointF(cx, cy), r, r)
    nodes = [("Light Energy", 0, -r), ("ATP / NADPH", r, 0), ("Glucose", 0, r), ("Fresh O₂", -r, 0)]
    f = QFont("Segoe UI"); f.setPixelSize(30); f.setBold(True)
    for lbl, dx, dy in nodes:
        p.setBrush(QColor(24, 58, 42)); p.setPen(QPen(acc, 5))
        p.drawEllipse(QPointF(cx + dx, cy + dy), 98, 98)
        p.setFont(f); p.setPen(QColor(248, 255, 244))
        tw = QFontMetricsF(f).horizontalAdvance(lbl)
        p.drawText(QPointF(cx + dx - tw * 0.5, cy + dy + 10), lbl)
    p.setFont(f); p.setPen(acc)
    p.drawText(QPointF(cx - 108, cy + 12), "Sustains Life")


p1 = make_edu_card("photo_1_sun.jpg", "1. Light Capture", "Chlorophyll absorbs sunlight inside leaves", (16, 42, 34), (8, 22, 18), (245, 206, 76), draw_sun_leaf)
p2 = make_edu_card("photo_2_eq.jpg", "2. The Reaction", "Water & CO₂ convert into Glucose + O₂", (14, 34, 46), (8, 20, 28), (112, 224, 152), draw_equation)
p3 = make_edu_card("photo_3_cycle.jpg", "3. Energy For Earth", "Fuels food chains & refreshes our air", (20, 44, 30), (10, 24, 16), (245, 206, 76), draw_cycle)

# Index edu assets in SQLite too!
lib.index_directory(img_dir, tags="photosynthesis biology science education diagram", license_name="generated_local/CC0", source="studio_v2_edu")

# Build Educational Demo ProjectSpec JSON (18s vertical reel, English voiceover!)
edu_spec = ProjectSpec(
    name="Photosynthesis Explained — Studio V2 Demo",
    work_dir=str(edu_dir),
    output_mp4=r"c:\Users\rahul\Videos\gta\Studio_V2_Edu_Demo.mp4",
    render=RenderSpec(engine="pyqt6", width=1080, height=1920, fps=30, duration_s=18.0, cq=16, bitrate="14M", maxrate="22M", use_nvenc=True, enable_depth_parallax=True, probe_times=[1.0, 7.0, 13.0, 17.5]),
    audio=AudioSpec(
        voice="en-IN-NeerjaNeural",
        rate="-4%",
        pitch="+0Hz",
        mood="edu_calm",
        chime_times=[12.8],
        lines=[
            VoiceLine("vo1", 0.4, "Every green leaf is a tiny solar factory.", "Every green leaf is a tiny solar factory."),
            VoiceLine("vo2", 5.2, "Sunlight turns water and carbon dioxide into glucose and oxygen.", "6 CO₂ + 6 H₂O → Glucose + 6 O₂"),
            VoiceLine("vo3", 11.4, "That single reaction feeds life and refreshes the air we breathe.", "Feeds life & refreshes Earth's air."),
        ],
    ),
    palette=PaletteSpec(
        accent=[118, 224, 148],
        secondary=[245, 206, 76],
        highlight=[56, 152, 92],
        dark=[14, 28, 22],
        cream=[240, 250, 242],
        bg_center=[28, 62, 48],
        bg_mid=[14, 34, 26],
        bg_edge=[6, 16, 12],
    ),
    hud=HudSpec(
        top_badge="SCIENCE IN 18 SECONDS  •  STUDIO V2",
        top_badge_end=12.4,
        hook_text="How Plants Eat Sunlight",
        hook_end=3.2,
        finale_t=12.6,
        finale_title="Photosynthesis",
        finale_subtitle="Nature's Solar Engine",
        stamp_text="EDU DEMO",
        stamp_t=12.9,
        font_primary="Segoe UI",
        font_numbers="Impact",
        end_fade_start=17.4,
    ),
    cards=[
        CardSpec("sun", p1, 640, 860, 840, 1120, -1.5, "Step 1 · Sunlight Absorption", depth_strength=14.0),
        CardSpec("eq", p2, 1960, 860, 840, 1120, 1.2, "Step 2 · Chemical Equation", depth_strength=14.0),
        CardSpec("cycle", p3, 3280, 860, 840, 1120, 0.0, "Step 3 · Oxygen & Energy", depth_strength=14.0),
    ],
    camera=[
        CameraKey(0.0, 640, 860, 1.18),
        CameraKey(4.4, 640, 860, 1.08),
        CameraKey(5.3, 1960, 860, 1.08),
        CameraKey(10.5, 1960, 860, 1.13),
        CameraKey(11.4, 3280, 860, 1.06),
        CameraKey(15.6, 3280, 860, 1.02),
        CameraKey(17.1, 1960, 860, 0.305),
        CameraKey(17.99, 1960, 860, 0.30),
    ],
    threads=[
        ThreadSpec([1060, 860], [1540, 860], 4.2, 5.1, [118, 224, 148], 9, 55),
        ThreadSpec([2380, 860], [2860, 860], 10.4, 11.3, [245, 206, 76], 9, 55),
    ],
)
spec_path = edu_dir / "photosynthesis.json"
edu_spec.save(spec_path)
print("SAVED EDU DEMO SPEC ->", spec_path)
