"""Engine A — PyQt6 Studio V2.0 Renderer.

Preserves flawless DirectWrite/HarfBuzz Devanagari & multilingual shaping while upgrading to:
- Real 2.5D AI depth parallax inside every card (cached Vada/depth.onnx + cv2.remap)
- Animated counting stat cards + golden progress bars
- Animated glowing grain packets travelling along GeoJSON route arcs
- Volumetric warm sun-ray light leaks + subtle filmic grain + vignette
- Spring-damped stamp & headline motion + subtle top pacing bar
- Direct BGRA memory pipe into FFmpeg h264_nvenc (zero temp PNG bloat)
"""

from __future__ import annotations

import json
import math
import pathlib
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional

import numpy as np

from ..depth import ParallaxCard, crop_resize_rgb, get_or_compute_depth
from ..schema import CardSpec, MapSpec, ProjectSpec
from .base import BaseEngine

from ..config import PATHS

PYQT_LIB = PATHS.pyqt_lib_dir


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _ease_io(t: float) -> float:
    t = _clamp01(t)
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def _ease_out(t: float) -> float:
    t = _clamp01(t)
    return 1 - (1 - t) ** 3


def _spring_out(t: float) -> float:
    """Crisp damped spring overshoot for titles & stamps."""
    t = _clamp01(t)
    if t == 0 or t == 1:
        return t
    return 1.0 - math.exp(-7.5 * t) * math.cos(t * math.pi * 2.1)


def _ramp(t: float, a: float, b: float) -> float:
    return _clamp01((t - a) / max(1e-6, b - a))


class PyQt6Engine(BaseEngine):
    name = "pyqt6"

    def capabilities(self) -> Dict[str, Any]:
        return {
            "engine": "pyqt6",
            "license": "GPL v3 / Commercial (Riverbank Computing) — rendered MP4s unrestricted",
            "best_for": [
                "Hindi & multilingual typography (DirectWrite/HarfBuzz)",
                "Word-highlighted documentary subtitles",
                "GeoJSON maps & animated routes",
                "2.5D AI depth-parallax photo cards (depth.onnx)",
                "Fast procedural NVENC rendering (~38–60s per 30s 1080×1920)",
            ],
        }

    def render(
        self,
        spec: ProjectSpec,
        audio_wav: Optional[pathlib.Path] = None,
        probe_only: bool = False,
    ) -> pathlib.Path:
        if PYQT_LIB is not None and str(PYQT_LIB) not in sys.path and PYQT_LIB.exists():
            sys.path.insert(0, str(PYQT_LIB))

        from PyQt6.QtCore import QPointF, QRectF, Qt
        from PyQt6.QtGui import (
            QColor,
            QFont,
            QFontMetricsF,
            QGuiApplication,
            QImage,
            QLinearGradient,
            QPainter,
            QPainterPath,
            QPen,
            QRadialGradient,
        )

        app = QGuiApplication.instance() or QGuiApplication([])
        _ = app  # keep alive

        W, H = spec.render.width, spec.render.height
        FPS = spec.render.fps
        DUR = spec.render.duration_s
        TOTAL_FRAMES = int(round(FPS * DUR))

        work_dir = pathlib.Path(spec.work_dir)
        aud_dir = work_dir / "audio"
        depth_cache = work_dir / "depth_cache"
        out_mp4 = pathlib.Path(spec.output_mp4)
        out_mp4.parent.mkdir(parents=True, exist_ok=True)

        pal = spec.palette
        hud = spec.hud

        def qc(rgb, a: float = 255) -> QColor:
            return QColor(int(rgb[0]), int(rgb[1]), int(rgb[2]), int(max(0, min(255, a))))

        def make_font(family: str, px: float, bold: bool = True) -> QFont:
            f = QFont(family)
            f.setPixelSize(int(px))
            f.setBold(bold)
            return f

        # Load & precompute 2.5D AI depth maps (cached to disk after 1st run!)
        t_load = time.time()
        loaded_cards: List[tuple[CardSpec, ParallaxCard]] = []
        for c in spec.cards:
            img_p = pathlib.Path(c.image)
            # Slightly oversize source by 10% for super crisp parallax borders
            rw, rh = int(round(c.w * 1.12)), int(round(c.h * 1.12))
            rgb = crop_resize_rgb(img_p, rw, rh)
            dm = None
            if spec.render.enable_depth_parallax and c.depth_strength > 0:
                dm = get_or_compute_depth(img_p, depth_cache, rw, rh)
            loaded_cards.append((c, ParallaxCard(rgb, dm, strength=c.depth_strength)))
        print(f"[PyQt6 V2] Loaded {len(loaded_cards)} cards (2.5D depth={spec.render.enable_depth_parallax}) in {time.time() - t_load:.2f}s", flush=True)

        # Load VO timings for word-highlighted subtitles
        vo_meta = []
        vo_json = aud_dir / "vo_timing.json"
        if vo_json.exists():
            vo_meta = json.loads(vo_json.read_text(encoding="utf-8"))

        # Load vector map if specified
        mp: Optional[MapSpec] = spec.map
        state_paths: List[QPainterPath] = []
        highlight_path: Optional[QPainterPath] = None

        def ll_to_world(lon: float, lat: float) -> tuple[float, float]:
            assert mp is not None
            return mp.cx + (lon - mp.lon0) * mp.scale * 0.92, mp.cy - (lat - mp.lat0) * mp.scale

        if mp is not None:
            map_data = json.loads(pathlib.Path(mp.geojson).read_text(encoding="utf-8"))
            for st in map_data:
                sp = QPainterPath()
                for ring in st["rings"]:
                    if len(ring) < 3:
                        continue
                    x0, y0 = ll_to_world(ring[0][0], ring[0][1])
                    sp.moveTo(x0, y0)
                    for pt in ring[1:]:
                        px, py = ll_to_world(pt[0], pt[1])
                        sp.lineTo(px, py)
                    sp.closeSubpath()
                if st.get(mp.highlight_key):
                    highlight_path = sp
                else:
                    state_paths.append(sp)

        cam_keys = sorted(spec.camera, key=lambda k: k.t)

        def cam_at(t: float) -> tuple[float, float, float]:
            if not cam_keys:
                return 960.0, 960.0, 1.0
            if t <= cam_keys[0].t:
                return cam_keys[0].x, cam_keys[0].y, cam_keys[0].zoom
            for k0, k1 in zip(cam_keys, cam_keys[1:]):
                if t <= k1.t:
                    u = _ease_io((t - k0.t) / max(0.001, k1.t - k0.t))
                    return _lerp(k0.x, k1.x, u), _lerp(k0.y, k1.y, u), _lerp(k0.zoom, k1.zoom, u)
            return cam_keys[-1].x, cam_keys[-1].y, cam_keys[-1].zoom

        rng = np.random.default_rng(2026)
        motes = [
            (
                float(rng.uniform(0, W)),
                float(rng.uniform(0, H)),
                float(rng.uniform(2.0, 6.0)),
                float(rng.uniform(20, 60)),
                float(rng.uniform(0, 6.28)),
            )
            for _ in range(54)
        ]

        # Precompute lightweight subtle film grain tile (fast overlay!)
        grain_tile = rng.integers(112, 144, size=(256, 256, 4), dtype=np.uint8)
        grain_tile[:, :, 3] = 16
        grain_qi = QImage(grain_tile.tobytes(), 256, 256, 256 * 4, QImage.Format.Format_RGBA8888).copy()

        def draw_curve(p: QPainter, p0, p1, prog: float, color, width: float = 8, sag: float = 65.0):
            if prog <= 0:
                return
            steps = 40
            path = QPainterPath()
            x0, y0 = p0
            x1, y1 = p1
            mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5 + sag
            max_s = max(1, int(steps * _clamp01(prog)))
            pts = []
            for i in range(max_s + 1):
                u = i / steps
                px = (1 - u) ** 2 * x0 + 2 * (1 - u) * u * mx + u ** 2 * x1
                py = (1 - u) ** 2 * y0 + 2 * (1 - u) * u * my + u ** 2 * y1
                pts.append((px, py))
                if i == 0:
                    path.moveTo(px, py)
                else:
                    path.lineTo(px, py)
            # Soft outer glow
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(qc(color, 72), width * 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
            p.setPen(QPen(qc(color, 238), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
            return pts

        def draw_text_center(p: QPainter, text: str, cx: float, cy: float, font: QFont, color: QColor) -> float:
            p.setFont(font)
            tw = QFontMetricsF(font).horizontalAdvance(text)
            p.setPen(color)
            p.drawText(QPointF(cx - tw * 0.5, cy), text)
            return tw

        def draw_map(p: QPainter, t: float) -> None:
            if mp is None:
                return
            board = QRectF(mp.cx - 960, mp.cy - 1060, 1920, 2140)
            # Subtle board drop shadow
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qc([0, 0, 0], 110))
            p.drawRoundedRect(board.translated(14, 22), 30, 30)

            p.setPen(QPen(qc([180, 136, 68], 235), 7))
            p.setBrush(qc([244, 235, 214], 246))
            p.drawRoundedRect(board, 28, 28)

            if mp.title:
                draw_text_center(p, mp.title, mp.cx, mp.cy - 960, make_font(hud.font_primary, 64, True), qc(pal.dark))

            # Base states
            p.setPen(QPen(qc([112, 92, 68], 175), 2.5))
            p.setBrush(qc([216, 204, 178]))
            for sp in state_paths:
                p.drawPath(sp)

            # Glowing highlighted state (Haryana)
            if highlight_path is not None:
                glow = _ramp(t, 8.2, 9.6)
                pulse = 0.84 + 0.16 * math.sin(t * 4.4)
                # Outer aura
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(qc(pal.accent, 95 * glow * pulse), 22))
                p.drawPath(highlight_path)
                p.setBrush(qc([236, 142, 18], 248 * max(0.35, glow)))
                p.setPen(QPen(qc([150, 38, 18], 255 * pulse), 7))
                p.drawPath(highlight_path)

            # City pins
            f_city = make_font(hud.font_primary, 30, True)
            for idx, ct in enumerate(mp.cities):
                cp = _ramp(t, 9.7 + idx * 0.28, 10.08 + idx * 0.28)
                if ct.fade_at is not None:
                    cp *= 1.0 - _ramp(t, ct.fade_at, ct.fade_at + 0.4)
                if cp <= 0.01:
                    continue
                cx, cy = ll_to_world(ct.lon, ct.lat)
                p.setBrush(qc(pal.highlight, 255 * cp))
                p.setPen(QPen(qc(pal.cream, 255 * cp), 3))
                r = 10 * _spring_out(cp)
                p.drawEllipse(QPointF(cx, cy), r, r)
                p.setFont(f_city)
                p.setPen(qc(pal.dark, 255 * cp))
                p.drawText(QPointF(cx + ct.dx, cy + ct.dy), ct.name)

            # Animated glowing supply routes + traveling golden grain pulse packets
            hub = ll_to_world(mp.hub_lon, mp.hub_lat)
            if t >= mp.route_start_t:
                for i, rt in enumerate(mp.routes):
                    st_t = mp.route_start_t + i * 0.22
                    rp = _ramp(t, st_t, st_t + 1.45)
                    dx, dy = ll_to_world(rt.lon, rt.lat)
                    pts = draw_curve(
                        p,
                        hub,
                        (dx, dy),
                        rp,
                        color=pal.highlight if rt.is_primary else pal.secondary,
                        width=8,
                        sag=-110,
                    )
                    # Travelling luminous grain packet along completed arc!
                    if pts and len(pts) > 4:
                        pkt_u = ((t * 0.72 + i * 0.17) % 1.0)
                        pi = min(len(pts) - 1, int(pkt_u * (len(pts) - 1)))
                        ppx, ppy = pts[pi]
                        p.setPen(Qt.PenStyle.NoPen)
                        p.setBrush(qc([255, 240, 180], 245))
                        p.drawEllipse(QPointF(ppx, ppy), 9, 9)
                        p.setBrush(qc(pal.accent, 110))
                        p.drawEllipse(QPointF(ppx, ppy), 18, 18)

                    if rp > 0.72:
                        ap = 248 * _ramp(rp, 0.72, 1.0)
                        p.setBrush(qc(pal.highlight, ap))
                        p.setPen(Qt.PenStyle.NoPen)
                        p.drawEllipse(QPointF(dx, dy), 11, 11)
                        p.setFont(f_city)
                        p.setPen(qc(pal.dark, ap))
                        p.drawText(QPointF(dx + rt.dx, dy + rt.dy), rt.name)

            # Animated counting stat cards + golden progress bars!
            f_big = make_font(hud.font_numbers, 84, True)
            f_sub = make_font(hud.font_primary, 33, True)
            for s in mp.stats:
                sp = _spring_out(_ramp(t, s.t_start, s.t_start + 0.65))
                if sp <= 0.01:
                    continue
                count_u = _ease_out(_ramp(t, s.t_start, s.t_start + 1.05))
                yy = s.y + (1.0 - _clamp01(sp)) * 34
                alpha = _clamp01(sp * 1.15)
                p.setBrush(qc([34, 23, 16], 244 * alpha))
                p.setPen(QPen(qc(pal.accent, 245 * alpha), 4))
                p.drawRoundedRect(QRectF(s.x, yy, 530, 210), 18, 18)

                if count_u > 0.96 and s.display_override:
                    val_str = s.display_override
                else:
                    num = s.target_value * count_u
                    fmt_num = f"{num:.{s.decimals}f}"
                    val_str = f"{s.prefix}{fmt_num}{s.suffix}"
                p.setFont(f_big)
                p.setPen(qc(pal.accent, 255 * alpha))
                p.drawText(QPointF(s.x + 34, yy + 98), val_str)

                p.setFont(f_sub)
                p.setPen(qc(pal.cream, 255 * alpha))
                p.drawText(QPointF(s.x + 34, yy + 150), s.label)

                # Mini animated gauge bar at bottom of card
                bar_x, bar_y, bar_w, bar_h = s.x + 34, yy + 174, 462, 12
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc([255, 255, 255], 38 * alpha))
                p.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), 6, 6)
                fill_w = max(8.0, bar_w * _clamp01(s.progress) * count_u)
                p.setBrush(qc(pal.accent, 245 * alpha))
                p.drawRoundedRect(QRectF(bar_x, bar_y, fill_w, bar_h), 6, 6)

        def draw_card(p: QPainter, c: CardSpec, pcard: ParallaxCard, t: float, cam_x: float, cam_y: float) -> None:
            # Smooth 2.5D parallax driven by BOTH camera relative angle AND subtle living breathing drift!
            rel_x = np.clip((c.x - cam_x) / 900.0, -1.0, 1.0)
            rel_y = np.clip((c.y - cam_y) / 900.0, -1.0, 1.0)
            dx_n = float(np.clip(rel_x * 0.55 + math.sin(t * 0.95 + c.x * 0.002) * 0.72 + c.pan_bias * 0.2, -1.0, 1.0))
            dy_n = float(np.clip(rel_y * 0.35 + math.cos(t * 0.75 + c.y * 0.002) * 0.48, -1.0, 1.0))
            zoom_push = 1.045 + 0.025 * (0.5 + 0.5 * math.sin(t * 0.65 + c.x * 0.001))

            warped = pcard.warp(dx_n, dy_n, zoom_push=zoom_push)
            qi = QImage(warped.data, pcard.w, pcard.h, pcard.w * 3, QImage.Format.Format_RGB888)

            p.save()
            p.translate(c.x, c.y)
            p.rotate(c.rot)
            w, h = c.w, c.h
            # Deep layered archival shadow
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qc([0, 0, 0], 132))
            p.drawRoundedRect(QRectF(-w / 2 - 22 + 18, -h / 2 - 22 + 26, w + 44, h + 114), 12, 12)
            # Warm cream archival mount
            p.setBrush(qc([248, 242, 228]))
            p.drawRoundedRect(QRectF(-w / 2 - 22, -h / 2 - 22, w + 44, h + 114), 8, 8)
            # Live 2.5D depth-parallaxes photo!
            p.drawImage(QRectF(-w / 2, -h / 2, w, h), qi)
            # Subtle inner photo border highlight
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(qc([195, 165, 118], 130), 2))
            p.drawRect(QRectF(-w / 2, -h / 2, w, h))
            # Shaped caption
            if c.caption:
                draw_text_center(p, c.caption, 0, h / 2 + 56, make_font(hud.font_primary, 36, True), qc(pal.dark))
            # Brass push-pin
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qc(pal.highlight))
            p.drawEllipse(QPointF(0, -h / 2 - 4), 17, 17)
            p.setBrush(qc([255, 226, 180]))
            p.drawEllipse(QPointF(-4, -h / 2 - 8), 5, 5)
            p.restore()

        def draw_hud(p: QPainter, t: float) -> None:
            # Top thin pacing progress bar
            prog = _clamp01(t / max(0.1, DUR))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qc([255, 255, 255], 34))
            p.drawRect(QRectF(0, 0, W, 6))
            p.setBrush(qc(pal.accent, 235))
            p.drawRect(QRectF(0, 0, W * prog, 6))

            # Volumetric warm golden-hour light leak sweep (subtle!)
            if hud.enable_light_leaks:
                lx = W * (0.2 + 0.6 * (0.5 + 0.5 * math.sin(t * 0.42)))
                leak = QRadialGradient(lx, H * 0.16, W * 0.72)
                leak.setColorAt(0.0, qc([255, 210, 120], 34))
                leak.setColorAt(0.5, qc([240, 155, 55], 14))
                leak.setColorAt(1.0, qc([240, 155, 55], 0))
                p.fillRect(0, 0, W, H, leak)

            # Top date pill badge
            if hud.top_badge and 0.05 <= t < hud.top_badge_end:
                f_b = make_font(hud.font_primary, 31, True)
                bw = QFontMetricsF(f_b).horizontalAdvance(hud.top_badge)
                bx = (W - bw) * 0.5
                p.setBrush(qc([22, 14, 10], 222))
                p.setPen(QPen(qc(pal.accent, 232), 2.5))
                p.drawRoundedRect(QRectF(bx - 30, 132, bw + 60, 58), 29, 29)
                p.setFont(f_b)
                p.setPen(qc(pal.accent))
                p.drawText(QPointF(bx, 172), hud.top_badge)

            # Opening hook headline with spring sweep
            if hud.hook_text and 0.05 <= t <= hud.hook_end:
                op = min(_ramp(t, 0.05, 0.22), 1.0 - _ramp(t, hud.hook_end - 0.4, hud.hook_end))
                f_h = make_font(hud.font_primary, 64, True)
                tw = QFontMetricsF(f_h).horizontalAdvance(hud.hook_text)
                x0 = (W - tw) * 0.5
                sw = _clamp01(_spring_out(_ramp(t, 0.08, 0.62)))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc(pal.accent, 245 * op))
                p.drawRoundedRect(QRectF(x0 - 24, 266, (tw + 48) * sw, 92), 10, 10)
                if sw > 0.2:
                    p.setFont(f_h)
                    p.setPen(qc(pal.dark, 255 * op))
                    p.drawText(QPointF(x0, 336), hud.hook_text)

            # Grand emotional finale title + spring-slammed stamp
            if hud.finale_title and t >= hud.finale_t:
                sp = _spring_out(_ramp(t, hud.finale_t, hud.finale_t + 0.85))
                op = _clamp01(sp * 1.1)
                f1 = make_font(hud.font_primary, 72, True)
                f2 = make_font(hud.font_primary, 54, True)
                w1 = QFontMetricsF(f1).horizontalAdvance(hud.finale_title)
                w2 = QFontMetricsF(f2).horizontalAdvance(hud.finale_subtitle)
                box_w = max(w1, w2) + 82
                p.save()
                p.translate(W * 0.5, 267)
                sc_b = 0.92 + 0.08 * sp
                p.scale(sc_b, sc_b)
                p.setBrush(qc([18, 11, 7], 230 * op))
                p.setPen(QPen(qc(pal.accent, 248 * op), 4))
                p.drawRoundedRect(QRectF(-box_w * 0.5, -99, box_w, 198), 16, 16)
                draw_text_center(p, hud.finale_title, 0, -11, f1, qc(pal.accent, 255 * op))
                if hud.finale_subtitle:
                    draw_text_center(p, hud.finale_subtitle, 0, 67, f2, qc(pal.cream, 255 * op))
                p.restore()

                if hud.stamp_text and t >= hud.stamp_t:
                    sk = _ramp(t, hud.stamp_t, hud.stamp_t + 0.45)
                    ssc = 1.95 - 0.95 * _spring_out(sk)
                    sop = int(min(1.0, sk * 2.2) * 246)
                    p.save()
                    p.translate(W - 220, 472)
                    p.rotate(-8)
                    p.scale(ssc, ssc)
                    fs = make_font(hud.font_primary, 38, True)
                    sw = QFontMetricsF(fs).horizontalAdvance(hud.stamp_text)
                    p.setBrush(qc([30, 12, 8], int(sop * 0.9)))
                    p.setPen(QPen(qc(pal.accent, sop), 5))
                    p.drawRoundedRect(QRectF(-sw / 2 - 24, -40, sw + 48, 62), 8, 8)
                    p.setFont(fs)
                    p.setPen(qc(pal.accent, sop))
                    p.drawText(QPointF(-sw / 2, 5), hud.stamp_text)
                    p.restore()

            # Word-highlighted shaped multilingual subtitles
            active = next((r for r in vo_meta if r["start"] - 0.05 <= t <= r["end"] + 0.45), None)
            if active:
                words = active["text"].split()
                dur = max(0.3, active["end"] - active["start"])
                wi_act = min(len(words) - 1, max(0, int(((t - active["start"]) / dur) * len(words))))
                op = min(_ramp(t, active["start"] - 0.05, active["start"] + 0.14), 1.0 - _ramp(t, active["end"] + 0.22, active["end"] + 0.45))
                f_sub = make_font(hud.font_primary, 46, True)
                fm = QFontMetricsF(f_sub)
                lines, cur = [], []
                for i, w in enumerate(words):
                    test = " ".join([x[1] for x in cur] + [w])
                    if cur and fm.horizontalAdvance(test) > 880:
                        lines.append(cur)
                        cur = []
                    cur.append((i, w))
                if cur:
                    lines.append(cur)
                sp_w = fm.horizontalAdvance(" ")
                by = 1580 - (len(lines) - 1) * 68
                for li, ln in enumerate(lines):
                    lw = sum(fm.horizontalAdvance(wt) for _, wt in ln) + sp_w * (len(ln) - 1)
                    x = (W - lw) * 0.5
                    y = by + li * 70
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(qc([18, 11, 7], 226 * op))
                    p.drawRoundedRect(QRectF(x - 22, y - 48, lw + 44, 68), 10, 10)
                    p.setFont(f_sub)
                    for wi, wt in ln:
                        ww = fm.horizontalAdvance(wt)
                        if wi == wi_act:
                            p.setBrush(qc(pal.accent, 248 * op))
                            p.setPen(Qt.PenStyle.NoPen)
                            p.drawRoundedRect(QRectF(x - 7, y - 42, ww + 14, 56), 6, 6)
                            p.setPen(qc(pal.dark, 255 * op))
                            p.drawText(QPointF(x, y), wt)
                        else:
                            p.setPen(qc(pal.cream, 255 * op))
                            p.drawText(QPointF(x, y), wt)
                        x += ww + sp_w

            # Floating sunlit wheat-chaff dust motes
            if hud.enable_motes:
                p.setPen(Qt.PenStyle.NoPen)
                for mx, my, mr, mv, mph in motes:
                    px = (mx + math.sin(t * 0.65 + mph) * 28) % W
                    py = (my - mv * t) % H
                    alpha = int(46 + 38 * math.sin(t * 1.5 + mph))
                    p.setBrush(qc([255, 226, 152], alpha))
                    p.drawEllipse(QPointF(px, py), mr, mr)

            # Soft cinematic vignette
            if hud.enable_vignette:
                vig = QRadialGradient(W * 0.5, H * 0.48, H * 0.62)
                vig.setColorAt(0.55, qc([0, 0, 0], 0))
                vig.setColorAt(1.0, qc([8, 5, 3], 125))
                p.fillRect(0, 0, W, H, vig)

            # Subtle tiled film grain (organic cinema feel)
            if hud.enable_grain:
                ox = int((t * 173) % 256)
                oy = int((t * 97) % 256)
                for gy in range(-oy, H, 256):
                    for gx in range(-ox, W, 256):
                        p.drawImage(gx, gy, grain_qi)

            if t > hud.end_fade_start:
                p.setBrush(qc([10, 6, 4], int(_ramp(t, hud.end_fade_start, DUR) * 195)))
                p.drawRect(0, 0, W, H)

        def render_frame(img: QImage, t: float) -> None:
            p = QPainter(img)
            p.setRenderHints(
                QPainter.RenderHint.Antialiasing
                | QPainter.RenderHint.TextAntialiasing
                | QPainter.RenderHint.SmoothPixmapTransform
            )
            cx, cy, z = cam_at(t)
            grad = QRadialGradient(W * 0.5, H * 0.44, H * 0.86)
            grad.setColorAt(0.0, qc(pal.bg_center))
            grad.setColorAt(0.55, qc(pal.bg_mid))
            grad.setColorAt(1.0, qc(pal.bg_edge))
            p.fillRect(0, 0, W, H, grad)

            # Subtle architectural grid
            step = 180 * z
            if step > 18:
                ox = (-cx * z + W * 0.5) % step
                oy = (-cy * z + H * 0.5) % step
                p.setPen(QPen(qc(pal.accent, 20), 1))
                x = ox
                while x < W:
                    p.drawLine(QPointF(x, 0), QPointF(x, H))
                    x += step
                y = oy
                while y < H:
                    p.drawLine(QPointF(0, y), QPointF(W, y))
                    y += step

            # World transform
            p.save()
            p.translate(W * 0.5, H * 0.5)
            p.scale(z, z)
            p.translate(-cx, -cy)

            draw_map(p, t)

            for th in spec.threads:
                draw_curve(p, tuple(th.p0), tuple(th.p1), _ramp(t, th.t_start, th.t_end), th.color, th.width, th.sag)

            for c, pcard in loaded_cards:
                draw_card(p, c, pcard, t, cx, cy)

            for q in spec.quotes:
                if q.t_start <= t <= q.t_end:
                    hq = _clamp01(_spring_out(_ramp(t, q.t_start, q.t_start + 0.72)))
                    fq = make_font(hud.font_primary, q.size, True)
                    qw = QFontMetricsF(fq).horizontalAdvance(q.text)
                    qx, qy = q.x - qw * 0.5, q.y
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(qc(pal.accent, 244))
                    p.drawRoundedRect(QRectF(qx - 26, qy - 54, (qw + 52) * hq, 78), 10, 10)
                    if hq > 0.25:
                        p.setFont(fq)
                        p.setPen(qc(pal.dark))
                        p.drawText(QPointF(qx, qy), q.text)

            p.restore()
            draw_hud(p, t)
            p.end()

        img = QImage(W, H, QImage.Format.Format_RGB32)
        if probe_only:
            pdir = work_dir / "probe_v2"
            pdir.mkdir(parents=True, exist_ok=True)
            for ts in spec.render.probe_times:
                render_frame(img, ts)
                img.save(str(pdir / f"v2_{ts:05.2f}.jpg"), "JPG", 90)
            print(f"[PyQt6 V2] Saved {len(spec.render.probe_times)} probes -> {pdir}", flush=True)
            return pdir

        vcodec = ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", str(spec.render.cq)] if spec.render.use_nvenc else ["-c:v", "libx264", "-preset", "fast", "-crf", str(spec.render.cq)]
        cmd = [
            "ffmpeg", "-nostdin", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        ]
        if audio_wav and audio_wav.exists():
            cmd += ["-i", str(audio_wav), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "256k"]
        else:
            cmd += ["-map", "0:v"]
        cmd += [
            *vcodec, "-b:v", spec.render.bitrate, "-maxrate", spec.render.maxrate,
            "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-t", f"{DUR:.3f}", "-movflags", "+faststart", str(out_mp4),
        ]

        t0 = time.time()
        enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for n in range(TOTAL_FRAMES):
            render_frame(img, n / FPS)
            enc.stdin.write(img.bits().asstring(img.sizeInBytes()))
            if (n + 1) % 150 == 0:
                print(f"[PyQt6 V2] {n + 1}/{TOTAL_FRAMES} ({(n + 1) / TOTAL_FRAMES * 100:.0f}%) elapsed {time.time() - t0:.1f}s", flush=True)
        enc.stdin.close()
        rc = enc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg encode failed with code {rc}")
        print(f"[PyQt6 V2] DONE in {time.time() - t0:.2f}s -> {out_mp4}", flush=True)
        return out_mp4
