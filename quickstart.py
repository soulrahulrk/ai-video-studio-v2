"""Zero-credential Quickstart: generate a real 12s 1080x1920 MP4 using ONLY free local tools!

Usage:
    python quickstart.py
    python quickstart.py --title "My Topic" --lines "Line 1." "Line 2." "Line 3." --out my_video.mp4
"""

from __future__ import annotations

import argparse
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from studio_v2.director import run_director
from studio_v2.schema import (
    AudioSpec, CameraKey, CardSpec, HudSpec, PaletteSpec, ProjectSpec, RenderSpec, ThreadSpec, VoiceLine,
)


def _make_slide(path: pathlib.Path, heading: str, body: str, bg1: tuple, bg2: tuple, accent: tuple) -> str:
    w, h = 900, 1200
    im = Image.new("RGB", (w, h), bg1)
    dr = ImageDraw.Draw(im)
    for y in range(h):
        u = y / h
        c = tuple(int(bg1[i] * (1 - u) + bg2[i] * u) for i in range(3))
        dr.line([(0, y), (w, y)], fill=c)
    dr.rounded_rectangle([54, 54, w - 54, h - 54], radius=34, outline=accent, width=6)
    try:
        fh = ImageFont.truetype("arialbd.ttf", 62)
        fb = ImageFont.truetype("arial.ttf", 38)
    except Exception:
        fh = ImageFont.load_default()
        fb = ImageFont.load_default()
    dr.text((92, 220), heading, fill=accent, font=fh)
    # Simple word wrap
    words, line, y = body.split(), "", 390
    for wd in words:
        test = (line + " " + wd).strip()
        if len(test) > 28:
            dr.text((92, y), line, fill=(242, 244, 240), font=fb)
            y += 58
            line = wd
        else:
            line = test
    if line:
        dr.text((92, y), line, fill=(242, 244, 240), font=fb)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, quality=92)
    return str(path)


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate your first Studio V2 video with zero API keys.")
    ap.add_argument("--title", default="AI Video Studio V2")
    ap.add_argument("--lines", nargs="+", default=[
        "Build videos from prompts, scripts, or PDFs.",
        "Run completely free locally or bring your own AI keys.",
        "Switch between PyQt6, Blender, Three.js, Remotion, and Manim.",
    ])
    ap.add_argument("--voice", default="en-US-AndrewMultilingualNeural")
    ap.add_argument("--out", default=str(ROOT / "quickstart_demo.mp4"))
    ap.add_argument("--mode", default="fast", choices=["fast", "balanced", "cinema"])
    args = ap.parse_args()

    work = ROOT / "_quickstart_work"
    img_dir = work / "slides"
    lines = args.lines[:4]
    slot = 4.0
    dur = max(10.0, len(lines) * slot + 1.5)

    palettes = [
        ((24, 34, 52), (10, 14, 24), (245, 194, 62)),
        ((22, 48, 42), (10, 22, 20), (118, 224, 148)),
        ((48, 28, 34), (18, 10, 14), (245, 162, 92)),
        ((32, 32, 56), (12, 12, 24), (138, 206, 255)),
    ]

    cards, cam, threads, vo_lines = [], [], [], []
    for i, text in enumerate(lines):
        bg1, bg2, acc = palettes[i % len(palettes)]
        slide = _make_slide(img_dir / f"slide_{i + 1}.jpg", f"Step {i + 1}", text, bg1, bg2, acc)
        cx, cy = 640 + i * 1320, 860
        t0 = round(0.4 + i * slot, 2)
        cards.append(CardSpec(f"s{i + 1}", slide, cx, cy, 840, 1120, -1.2 if i % 2 == 0 else 1.2, f"Part {i + 1}", depth_strength=14.0))
        cam.append(CameraKey(t0, cx, cy, 1.12 if i == 0 else 1.04))
        vo_lines.append(VoiceLine(f"vo{i + 1}", t0, text, text[:64]))
        if i > 0:
            threads.append(ThreadSpec([cx - 900, cy], [cx - 420, cy], t0 - 0.5, t0 + 0.3))
    cam.append(CameraKey(round(dur - 1.0, 2), 640 + (len(lines) - 1) * 660, 860, 0.32))
    cam.append(CameraKey(round(dur - 0.01, 2), 640 + (len(lines) - 1) * 660, 860, 0.315))

    spec = ProjectSpec(
        name=args.title,
        work_dir=str(work),
        output_mp4=str(pathlib.Path(args.out).resolve()),
        render=RenderSpec(engine="pyqt6", width=1080, height=1920, fps=30, duration_s=dur, use_nvenc=False),
        audio=AudioSpec(voice=args.voice, rate="+0%", pitch="+0Hz", mood="edu_calm", lines=vo_lines),
        palette=PaletteSpec(accent=[245, 194, 62], secondary=[234, 152, 24], highlight=[168, 52, 26], dark=[20, 16, 12], cream=[248, 244, 232], bg_center=[44, 48, 62], bg_mid=[20, 22, 30], bg_edge=[8, 10, 14]),
        hud=HudSpec(top_badge=args.title, top_badge_end=dur - 3.5, hook_text=args.title, hook_end=2.8, finale_t=dur - 3.2, finale_title=args.title, finale_subtitle="Made with Studio V2", stamp_text="READY", stamp_t=dur - 2.9, font_primary="Segoe UI", font_numbers="Impact", end_fade_start=dur - 0.6),
        cards=cards,
        camera=cam,
        threads=threads,
    )
    spec_path = work / "spec.json"
    spec.save(spec_path)
    rep = run_director(spec_path, mode=args.mode, scene_type="edu_diagram")
    print("\n=== QUICKSTART DONE ===")
    print(f"Video: {rep['file']} ({rep['duration_s']}s, {rep['size_mb']} MB, {rep['lufs']} LUFS)")


if __name__ == "__main__":
    main()
