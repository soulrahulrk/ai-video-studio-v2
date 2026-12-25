"""Engine G — Full-bleed AI Reel renderer (Studio V2.1).

Each shot is a still (2.5D depth parallax + camera move), a video / AI clip (conformed,
slow-mo blended, gentle Ken Burns) or a palette title card. Shots are joined with the
animations.py transitions, colour-graded with fast LUTs, then PyQt6 paints karaoke captions
(word timings from the TTS engine), titles, badge and progress bar in screen-safe zones.
Frames stream as raw BGRA into FFmpeg h264_nvenc.
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import subprocess
import sys
import time
from typing import Callable, Dict, List, Optional, Tuple

import cv2
import numpy as np

from .. import animations as A
from ..depth import depth_for_array
from ..schema import PaletteSpec, ProjectSpec
from .base import BaseEngine

from ..config import PATHS

PYQT_LIB = PATHS.pyqt_lib_dir or (pathlib.Path(__file__).resolve().parents[2] / "DostiStudio" / "lib")
OS_STILL = 1.16   # overscan for camera moves on stills
OS_VIDEO = 1.07   # overscan for gentle moves on video


def _c01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def _ease(u: float) -> float:
    u = _c01(u)
    return u * u * (3 - 2 * u)


def _ease_io(u: float) -> float:
    u = _c01(u)
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def _spring(u: float) -> float:
    u = _c01(u)
    if u in (0.0, 1.0):
        return u
    return 1.0 - math.exp(-7.0 * u) * math.cos(u * math.pi * 2.0)


def _even(x: float) -> int:
    return int(round(x / 2.0)) * 2


# ====================================================================== image loading
def _load_rgb(path: str) -> np.ndarray:
    data = np.fromfile(path, dtype=np.uint8)
    bgr = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if bgr is None:
        raise RuntimeError(f"Cannot read image {path}")
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def _cover(rgb: np.ndarray, W: int, H: int, focus=(0.5, 0.5)) -> np.ndarray:
    h, w = rgb.shape[:2]
    s = max(W / w, H / h)
    nw, nh = max(W, int(math.ceil(w * s))), max(H, int(math.ceil(h * s)))
    interp = cv2.INTER_AREA if s < 1 else cv2.INTER_LANCZOS4
    r = cv2.resize(rgb, (nw, nh), interpolation=interp)
    x0 = int(round((nw - W) * _c01(focus[0])))
    y0 = int(round((nh - H) * _c01(focus[1])))
    return np.ascontiguousarray(r[y0:y0 + H, x0:x0 + W])


def _contain_canvas(rgb: np.ndarray, Wc: int, Hc: int, W: int, H: int, band=(0.25, 0.64)) -> np.ndarray:
    """Blurred, darkened cover background + the whole image fitted in a vertical band of the output
    frame (between the title zone and the caption zone, so on-screen text never covers it)."""
    small = _cover(rgb, max(2, Wc // 8), max(2, Hc // 8))
    bg = cv2.resize(cv2.GaussianBlur(small, (0, 0), 6), (Wc, Hc), interpolation=cv2.INTER_CUBIC)
    bg = (bg.astype(np.float32) * 0.42).astype(np.uint8)
    h, w = rgb.shape[:2]
    b0, b1 = band
    s = min(W * 0.92 / w, H * (b1 - b0) / h)
    fw, fh = int(w * s), int(h * s)
    fg = cv2.resize(rgb, (fw, fh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LANCZOS4)
    x0, y0 = (Wc - fw) // 2, int((Hc - H) / 2 + H * (b0 + b1) / 2 - fh / 2)
    sh = np.zeros((Hc, Wc), np.float32)
    sh[y0 + 18:y0 + fh + 30, x0 + 8:x0 + fw + 8] = 1.0
    sh = cv2.GaussianBlur(sh, (0, 0), 18)[..., None]
    bg = (bg.astype(np.float32) * (1 - 0.55 * sh)).astype(np.uint8)
    bg[y0:y0 + fh, x0:x0 + fw] = fg
    return bg


def _card_canvas(Wc: int, Hc: int, pal: PaletteSpec) -> np.ndarray:
    yy, xx = np.mgrid[0:Hc, 0:Wc].astype(np.float32)
    r = np.sqrt(((xx - Wc * 0.5) / (Wc * 0.9)) ** 2 + ((yy - Hc * 0.42) / (Hc * 0.75)) ** 2)
    c0, c1, c2 = (np.array(c, np.float32) for c in (pal.bg_center, pal.bg_mid, pal.bg_edge))
    a = np.clip(r / 0.55, 0, 1)[..., None]
    b = np.clip((r - 0.55) / 0.6, 0, 1)[..., None]
    img = c0 * (1 - a) + c1 * a
    img = img * (1 - b) + c2 * b
    rng = np.random.default_rng(7)
    img += rng.normal(0, 2.2, img.shape[:2]).astype(np.float32)[..., None]
    return np.clip(img, 0, 255).astype(np.uint8)


# ====================================================================== camera moves
def camera(motion: str, u: float, t: float, s: float, mx: float, my: float, focus) -> Tuple[float, float, float, float, float, float]:
    """-> (zoom, off_x, off_y, lateral_x, lateral_y, radial). Offsets in source px, clamped by caller.

    Mostly-linear progress (never zero velocity) keeps the camera alive through shot ends and
    transitions; a pure ease-in-out stalls for ~0.4 s at each end of the shot.
    """
    e = 0.6 * _c01(u) + 0.4 * _ease_io(u)
    fx, fy = (focus[0] - 0.5) * 2, (focus[1] - 0.5) * 2
    if motion == "push_in":
        return 1.0 + 0.11 * s * e, fx * mx * 0.5 * e, fy * my * 0.5 * e, 0.0, 0.0, 0.07 * s * e
    if motion == "pull_out":
        return 1.0 + 0.11 * s * (1 - e), fx * mx * 0.5 * (1 - e), fy * my * 0.5 * (1 - e), 0.0, 0.0, 0.07 * s * (1 - e)
    if motion in ("pan_right", "pan_left"):
        d = 1 if motion == "pan_right" else -1
        k = (2 * e - 1) * d
        return 1.02, k * mx * 0.85, fy * my * 0.3, 34 * s * k, 0.0, 0.0
    if motion in ("pan_up", "pan_down"):
        d = -1 if motion == "pan_up" else 1
        k = (2 * e - 1) * d
        return 1.02 + 0.03 * s * e, fx * mx * 0.3, k * my * 0.85, 0.0, 30 * s * k, 0.02 * s * e
    if motion == "drift":
        return (1.03 + 0.03 * s * e, math.sin(t * 0.55) * 14 * s, math.cos(t * 0.41) * 10 * s,
                math.sin(t * 0.62) * 18 * s, math.cos(t * 0.47) * 10 * s, 0.015 * s)
    return 1.0 + 0.018 * e, 0.0, 0.0, 0.0, 0.0, 0.0  # static


class StillLayer:
    def __init__(self, path: str, kind: str, W: int, H: int, motion: str, strength: float, use_depth: bool,
                 fit: str, focus, depth_cache: pathlib.Path, pal: PaletteSpec, band=(0.25, 0.64)):
        self.W, self.H, self.motion, self.s, self.focus = W, H, motion, strength, focus
        Ws, Hs = _even(W * OS_STILL), _even(H * OS_STILL)
        self.Ws, self.Hs = Ws, Hs
        self.dn = None
        if kind == "card":
            self.rgb = _card_canvas(Ws, Hs, pal)
        else:
            src = _load_rgb(path)
            if fit == "contain":
                self.rgb = _contain_canvas(src, Ws, Hs, W, H, band)
                self.s = strength * 0.5  # keep the framed image (and its text) inside the band
            else:
                self.rgb = _cover(src, Ws, Hs, focus)
                if use_depth:
                    p = pathlib.Path(path)
                    key = f"reel_{p.stem}_{p.stat().st_size}_{Ws}x{Hs}_{focus[0]:.2f}_{focus[1]:.2f}.npy"
                    d = depth_for_array(self.rgb, depth_cache / key)
                    if d is not None:
                        self.dn = (d - 0.45).astype(np.float32)
        self.xs = np.arange(W, dtype=np.float32) - W * 0.5
        self.ys = np.arange(H, dtype=np.float32) - H * 0.5

    def frame(self, u: float, t: float) -> np.ndarray:
        W, H, Ws, Hs = self.W, self.H, self.Ws, self.Hs
        mx_all, my_all = (Ws - W) * 0.5, (Hs - H) * 0.5
        z, ox, oy, lx, ly, rad = camera(self.motion, u, t, self.s, mx_all, my_all, self.focus)
        z = max(1.0, z)
        lim_x, lim_y = (Ws - W / z) * 0.5 - 2, (Hs - H / z) * 0.5 - 2
        cx = Ws * 0.5 + float(np.clip(ox, -lim_x, lim_x))
        cy = Hs * 0.5 + float(np.clip(oy, -lim_y, lim_y))
        M = np.array([[1 / z, 0, cx - W * 0.5 / z], [0, 1 / z, cy - H * 0.5 / z]], np.float32)
        if self.dn is None or (lx == 0 and ly == 0 and rad == 0):
            return cv2.warpAffine(self.rgb, M, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)
        dn = cv2.warpAffine(self.dn, M, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)
        rx, ry = self.xs / z, self.ys / z
        mapx = dn * (lx - rad * rx)[None, :]
        mapx += (cx + rx)[None, :]
        mapy = dn * (ly - rad * ry)[:, None]
        mapy += (cy + ry)[:, None]
        return cv2.remap(self.rgb, mapx, mapy, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    def close(self) -> None:
        pass


def _probe_media(path: str) -> Tuple[float, float]:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=r_frame_rate,duration:format=duration", "-of", "json", path],
                       capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    st = (d.get("streams") or [{}])[0]
    num, den = (st.get("r_frame_rate") or "30/1").split("/")
    fps = float(num) / max(1.0, float(den))
    dur = float(st.get("duration") or d.get("format", {}).get("duration") or 0.0)
    return dur, fps


class VideoLayer:
    """Sequential FFmpeg reader: conform to cover-size, blend-interpolated slow-mo, hold last frame."""

    def __init__(self, path: str, W: int, H: int, fps: int, need_s: float, speed: float, clip_start: float,
                 motion: str, strength: float, focus):
        self.path, self.W, self.H, self.fps = path, W, H, fps
        self.Ws, self.Hs = _even(W * OS_VIDEO), _even(H * OS_VIDEO)
        self.motion, self.s, self.focus = motion, strength * 0.5, focus
        dur, _ = _probe_media(path)
        avail = max(0.1, dur - clip_start)
        if speed <= 0:
            speed = 1.0 if avail >= need_s else max(0.6, avail / need_s)
        self.speed, self.clip_start = speed, clip_start
        self.n_frames = max(1, int(avail / speed * fps) - 1)
        self.proc: Optional[subprocess.Popen] = None
        self.pos = -1
        self.last: Optional[np.ndarray] = None
        self.fsize = self.Ws * self.Hs * 3

    def _open(self, idx: int) -> None:
        self.close()
        ss = self.clip_start + idx / self.fps * self.speed
        fx, fy = _c01(self.focus[0]), _c01(self.focus[1])
        vf = (f"setpts=(PTS-STARTPTS)/{self.speed:.5f},framerate=fps={self.fps},"
              f"scale={self.Ws}:{self.Hs}:force_original_aspect_ratio=increase:flags=lanczos,"
              f"crop={self.Ws}:{self.Hs}:(iw-{self.Ws})*{fx:.3f}:(ih-{self.Hs})*{fy:.3f},format=rgb24")
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{ss:.3f}", "-i", self.path, "-an", "-vf", vf,
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=self.fsize * 2)
        self.pos = idx - 1

    def _read(self) -> bool:
        assert self.proc is not None and self.proc.stdout is not None
        buf = self.proc.stdout.read(self.fsize)
        if len(buf) < self.fsize:
            return False
        self.last = np.frombuffer(buf, np.uint8).reshape(self.Hs, self.Ws, 3)
        self.pos += 1
        return True

    def _source(self, local_t: float) -> np.ndarray:
        idx = min(self.n_frames, max(0, int(round(local_t * self.fps))))
        if self.proc is None or idx < self.pos or idx > self.pos + 45:
            self._open(idx)
        while self.pos < idx:
            if not self._read():
                self.n_frames = max(0, self.pos)
                break
        if self.last is None:  # very short or failed decode
            self._open(0)
            self._read()
        if self.last is None:
            raise RuntimeError(f"Could not decode video {self.path}")
        return self.last

    def frame(self, u: float, t: float, local_t: float = 0.0) -> np.ndarray:
        src = self._source(local_t)
        W, H, Ws, Hs = self.W, self.H, self.Ws, self.Hs
        z, ox, oy, _, _, _ = camera(self.motion, u, t, self.s, (Ws - W) * 0.5, (Hs - H) * 0.5, self.focus)
        z = max(1.0, z)
        lim_x, lim_y = (Ws - W / z) * 0.5 - 1, (Hs - H / z) * 0.5 - 1
        cx = Ws * 0.5 + float(np.clip(ox, -lim_x, lim_x))
        cy = Hs * 0.5 + float(np.clip(oy, -lim_y, lim_y))
        M = np.array([[1 / z, 0, cx - W * 0.5 / z], [0, 1 / z, cy - H * 0.5 / z]], np.float32)
        return cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)

    def close(self) -> None:
        if self.proc is not None:
            try:
                self.proc.kill()
                self.proc.wait(timeout=5)
            except Exception:
                pass
            self.proc = None


# ====================================================================== grade & finish
GRADES: Dict[str, Dict[str, float]] = {
    "none": {},
    "warm_doc": {"sat": 1.06, "r": 1.045, "g": 1.0, "b": 0.93, "contrast": 0.22, "lift": 0.022},
    "teal_orange": {"sat": 1.10, "r": 1.03, "g": 0.99, "b": 0.97, "contrast": 0.28, "lift": 0.0, "split": 1.0},
    "cool_clean": {"sat": 1.02, "r": 0.97, "g": 1.0, "b": 1.045, "contrast": 0.16, "lift": 0.01},
    "mono_film": {"sat": 0.0, "r": 1.04, "g": 1.0, "b": 0.93, "contrast": 0.30, "lift": 0.035},
    "vivid": {"sat": 1.26, "r": 1.0, "g": 1.0, "b": 1.0, "contrast": 0.24, "lift": 0.0},
}


def make_grade(name: str, strength: float) -> Optional[Callable[[np.ndarray], np.ndarray]]:
    g = GRADES.get(name, {})
    if not g or strength <= 0:
        return None
    k = _c01(strength)

    def mix(v, ident):
        return ident + (v - ident) * k

    sat = mix(g.get("sat", 1.0), 1.0)
    L = np.array([0.299, 0.587, 0.114], np.float32)
    M = (1 - sat) * np.tile(L, (3, 1)) + sat * np.eye(3, dtype=np.float32)
    M = np.diag([mix(g.get("r", 1), 1), mix(g.get("g", 1), 1), mix(g.get("b", 1), 1)]).astype(np.float32) @ M
    x = np.arange(256, dtype=np.float32) / 255.0
    sm = x * x * (3 - 2 * x)
    base = x + (sm - x) * mix(g.get("contrast", 0.0), 0.0)
    lift = mix(g.get("lift", 0.0), 0.0)
    base = lift + (1 - lift) * base
    curves = [base.copy(), base.copy(), base.copy()]
    if g.get("split"):
        sp = 0.05 * k
        curves[0] = np.clip(base + sp * (x - 0.5) * 2 * (x > 0.5), 0, 1)        # warm highlights
        curves[2] = np.clip(base + sp * (0.5 - x) * 2 * (x < 0.5), 0, 1)        # teal shadows
    lut = np.stack([np.clip(c * 255, 0, 255).astype(np.uint8) for c in curves], axis=-1).reshape(256, 1, 3)

    def apply(frame: np.ndarray) -> np.ndarray:
        return cv2.LUT(cv2.transform(frame, M), lut)

    return apply


def make_vignette(W: int, H: int, strength: float = 0.38) -> np.ndarray:
    yy, xx = np.ogrid[:H, :W]
    r = np.sqrt(((xx - W * 0.5) / (W * 0.62)) ** 2 + ((yy - H * 0.48) / (H * 0.62)) ** 2)
    m = 1.0 - np.clip((r - 0.62) / 0.75, 0, 1) ** 1.6 * strength
    return np.repeat((m * 255).astype(np.uint8)[..., None], 3, axis=2)


TRANSITIONS: Dict[str, Callable[..., np.ndarray]] = {
    "crossfade": A.trans_crossfade,
    "dip": A.trans_dip_to_warm,
    "flash": A.trans_flash_bloom,
    "wipe": A.trans_wipe_horizontal,
    "zoom_blur": A.trans_zoom_blur_cut,
    "slide": A.trans_slide_spring,
    "iris": A.trans_iris_reveal,
}


# ====================================================================== engine
class ReelEngine(BaseEngine):
    name = "reel"

    def capabilities(self) -> Dict[str, object]:
        return {
            "engine": "reel",
            "license": "Own code (PyQt6 GPL v3 runtime; rendered MP4s unrestricted)",
            "best_for": [
                "Full-bleed 9:16 / 16:9 AI reels from images, stock clips and local LTX AI clips",
                "Auto-timed narration with word-accurate karaoke captions (Hindi + English)",
                "2.5D depth camera moves on stills, transitions, LUT grades",
            ],
        }

    def render(self, spec: ProjectSpec, audio_wav: Optional[pathlib.Path] = None, probe_only: bool = False,
               plan=None, probe_times: Optional[List[float]] = None, log=print) -> pathlib.Path:
        if plan is None:
            from ..reel import prepare_plan
            plan = prepare_plan(spec, log=log)
        if str(PYQT_LIB) not in sys.path and PYQT_LIB.exists():
            sys.path.insert(0, str(PYQT_LIB))
        from PyQt6.QtCore import QPointF, QRectF, Qt
        from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QGuiApplication, QImage, QPainter, QPainterPath, QPen, QRadialGradient

        app = QGuiApplication.instance() or QGuiApplication([])
        _ = app
        W, H, FPS = spec.render.width, spec.render.height, spec.render.fps
        DUR = plan.total
        total_frames = int(round(DUR * FPS))
        pal, hud, rs = spec.palette, spec.hud, spec.reel
        work = pathlib.Path(spec.work_dir)
        depth_cache = work / "depth_cache"
        scale_ui = W / 1080.0

        # ---------- layers (lazy: built when a shot first becomes visible, closed after it ends)
        layers: Dict[int, object] = {}

        def layer_for(i: int):
            if i not in layers:
                p = plan.shots[i]
                sh = p.shot
                use_depth = sh.depth and spec.render.enable_depth_parallax
                if p.kind == "video":
                    layers[i] = VideoLayer(p.media, W, H, FPS, p.dur, sh.speed, sh.clip_start, p.motion, sh.motion_strength, sh.focus)
                else:
                    layers[i] = StillLayer(p.media, p.kind, W, H, p.motion, sh.motion_strength, use_depth, sh.fit, sh.focus,
                                           depth_cache, pal, band=(0.27 if any(t.style == "hook" for t in sh.titles) else 0.19,
                                                                   (cap_zone_top - 30 * scale_ui) / H if rs.captions else 0.86))
            return layers[i]

        def shot_frame(i: int, t: float) -> np.ndarray:
            p = plan.shots[i]
            u = (t - p.start) / max(1e-3, p.dur)
            lay = layer_for(i)
            if isinstance(lay, VideoLayer):
                return lay.frame(u, t, local_t=max(0.0, t - p.start))
            return lay.frame(u, t)

        grade = make_grade(rs.grade, rs.grade_strength)
        vignette = make_vignette(W, H) if hud.enable_vignette else None
        dip_bg = tuple(int(c) for c in pal.bg_edge)

        def background(t: float) -> np.ndarray:
            act = [i for i, p in enumerate(plan.shots) if p.start <= t < p.end] or [len(plan.shots) - 1]
            i = act[0]
            p = plan.shots[i]
            if len(act) > 1:
                j = act[1]
                tr = TRANSITIONS.get(p.trans_out, A.trans_crossfade)
                u = (t - (p.end - p.trans_out_s)) / max(1e-3, p.trans_out_s)
                a, b = shot_frame(i, t), shot_frame(j, t)
                if p.trans_out == "dip":
                    frame = tr(a, b, _c01(u), bg=dip_bg)
                elif p.trans_out == "flash":
                    frame = tr(a, b, _c01(u), color=tuple(int(c) for c in pal.cream))
                else:
                    frame = tr(a, b, _c01(u))
            else:
                frame = shot_frame(i, t)
            for k in list(layers):
                if plan.shots[k].end < t - 0.05:
                    layers.pop(k).close()
            if grade is not None:
                frame = grade(frame)
            if vignette is not None:
                frame = cv2.multiply(frame, vignette, scale=1 / 255.0)
            return frame

        # ---------- typography
        def qc(rgb, a: float = 255) -> QColor:
            return QColor(int(rgb[0]), int(rgb[1]), int(rgb[2]), int(max(0, min(255, a))))

        def font(px: float, bold: bool = True, family: Optional[str] = None) -> QFont:
            f = QFont(family or hud.font_primary)
            f.setPixelSize(max(8, int(px * scale_ui)))
            f.setBold(bold)
            return f

        def wrap(text: str, f: QFont, max_w: float) -> List[str]:
            fm = QFontMetricsF(f)
            ws = text.split()
            if fm.horizontalAdvance(text) > max_w and len(ws) > 1:  # try an even 2-line split first
                best = None
                for k in range(1, len(ws)):
                    a, b = fm.horizontalAdvance(" ".join(ws[:k])), fm.horizontalAdvance(" ".join(ws[k:]))
                    if a <= max_w and b <= max_w and (best is None or max(a, b) < best[0]):
                        best = (max(a, b), k)
                if best is not None:
                    return [" ".join(ws[:best[1]]), " ".join(ws[best[1]:])]
            lines, cur = [], ""
            for w in text.split():
                cand = f"{cur} {w}".strip()
                if cur and fm.horizontalAdvance(cand) > max_w:
                    lines.append(cur)
                    cur = w
                else:
                    cur = cand
            if cur:
                lines.append(cur)
            return lines

        cap_font = font(rs.caption_size)
        cap_fm = QFontMetricsF(cap_font)
        cap_asc, cap_desc = cap_fm.ascent(), cap_fm.descent()
        cap_line_h = max(rs.caption_size * scale_ui * 1.32, (cap_asc + cap_desc) * 1.02)
        cap_max_w = W - 160 * scale_ui
        sp_w = cap_fm.horizontalAdvance(" ")
        cap_cy = H * rs.caption_y
        # Top edge of the tallest possible caption block (incl. pop-in rise) -> lower-thirds sit above it.
        cap_zone_top = cap_cy - (rs.caption_max_lines - 1) * cap_line_h * 0.5 - (cap_asc + cap_desc) * 0.5 - 22 * scale_ui

        # Two caption styles: "lower" (pills in the lower safe zone) and "big" (kinetic type centred on
        # media-less title cards, replacing a separate title so the narration never appears twice).
        big_font = font(rs.caption_size * 1.5)
        big_fm = QFontMetricsF(big_font)
        STY = {
            "lower": dict(font=cap_font, fm=cap_fm, asc=cap_asc, desc=cap_desc, line_h=cap_line_h, max_w=cap_max_w,
                          max_lines=rs.caption_max_lines, cy=cap_cy, pill=True),
            "big": dict(font=big_font, fm=big_fm, asc=big_fm.ascent(), desc=big_fm.descent(),
                        line_h=(big_fm.ascent() + big_fm.descent()) * 1.08, max_w=W - 200 * scale_ui,
                        max_lines=3, cy=H * 0.44, pill=False),
        }

        def text_w(ws, st) -> float:
            fm = st["fm"]
            return sum(fm.horizontalAdvance(w[0]) for w in ws) + fm.horizontalAdvance(" ") * max(0, len(ws) - 1)

        def balance(ws, st):
            """Split one page's words into the fewest lines that fit, with similar widths (no orphans)."""
            mw = st["max_w"]
            if text_w(ws, st) <= mw or len(ws) < 2:
                return [ws]
            n = len(ws)
            best = None
            for i in range(1, n):                      # two lines
                a, b = text_w(ws[:i], st), text_w(ws[i:], st)
                if a <= mw and b <= mw and (best is None or max(a, b) < best[0]):
                    best = (max(a, b), [ws[:i], ws[i:]])
            if best is None and st["max_lines"] >= 3:   # three lines
                for i in range(1, n - 1):
                    a = text_w(ws[:i], st)
                    if a > mw:
                        break
                    for j in range(i + 1, n):
                        b, c = text_w(ws[i:j], st), text_w(ws[j:], st)
                        if b <= mw and c <= mw and (best is None or max(a, b, c) < best[0]):
                            best = (max(a, b, c), [ws[:i], ws[i:j], ws[j:]])
            if best is not None:
                return best[1]
            out, cur = [], []
            for wd in ws:
                if cur and text_w(cur + [wd], st) > mw:
                    out.append(cur)
                    cur = []
                cur.append(wd)
            return out + ([cur] if cur else [])

        shot_cut = {p.shot.id: p.end - p.trans_out_s * 0.45 for p in plan.shots}
        shot_kind = {p.shot.id: p.kind for p in plan.shots}
        pages = []  # [t0, t1, [[(word, s, e), ...] per line], style]
        for cl in plan.captions:
            sty = "big" if shot_kind.get(cl.id) == "card" else "lower"
            st = STY[sty]
            greedy, cur = [], []
            for wd in cl.words:
                if cur and text_w(cur + [wd], st) > st["max_w"]:
                    greedy.append(cur)
                    cur = []
                cur.append(wd)
            if cur:
                greedy.append(cur)
            per = min(2, rs.caption_max_lines) if sty == "lower" else st["max_lines"]
            n_pages = max(1, math.ceil(len(greedy) / per))
            # Split the words into n_pages chunks of similar width (no one-word orphan pages).
            widths = [st["fm"].horizontalAdvance(w[0] + " ") for w in cl.words]
            cum = np.cumsum(widths)
            total_w = float(cum[-1])
            cuts, last = [], 0
            for k in range(1, n_pages):  # cut after word i; prefer punctuation near the even-width target
                target = total_w * k / n_pages
                cands = list(range(last + 1, len(cl.words) - (n_pages - k)))
                if not cands:
                    break
                near = [i for i in cands if abs(cum[i - 1] - target) <= total_w / n_pages * 0.3]
                punct = [i for i in near if re.search(r"[,.;:!?।…]$", cl.words[i - 1][0])]
                best = min(punct or near or cands, key=lambda i: abs(cum[i - 1] - target))
                cuts.append(best)
                last = best
            chunks = [cl.words[a:b] for a, b in zip([0] + cuts, cuts + [len(cl.words)])]
            cut = shot_cut.get(cl.id, DUR)
            for ci, ws in enumerate(chunks):
                grp = balance(ws, st)
                # On a card the caption IS the picture: hold its last page until the shot cuts.
                hold = sty == "big" and ci == len(chunks) - 1
                pages.append([grp[0][0][1], cut if hold else min(grp[-1][-1][2] + 0.22, cut), grp, sty])
        for k in range(len(pages)):
            pages[k][0] -= 0.10
            nxt = pages[k + 1][0] if k + 1 < len(pages) else DUR
            pages[k][1] = min(pages[k][1], nxt - 0.02)

        def draw_captions(p: QPainter, t: float) -> None:
            if not rs.captions:
                return
            pg = next((pg for pg in pages if pg[0] <= t <= pg[1]), None)
            if pg is None:
                return
            t0, t1, grp, sty = pg
            st = STY[sty]
            fm, line_h = st["fm"], st["line_h"]
            sp_w = fm.horizontalAdvance(" ")
            op = min(_c01((t - t0) / 0.14), _c01((t1 - t) / 0.16))
            rise = (1 - _ease(_c01((t - t0) / 0.22))) * 14 * scale_ui
            n = len(grp)
            y0 = st["cy"] - (n - 1) * line_h * 0.5 + rise   # vertical centre of line 0
            p.setFont(st["font"])
            asc, desc = st["asc"], st["desc"]
            flat = [wd for ln in grp for wd in ln]
            started = [k for k, wd in enumerate(flat) if wd[1] <= t]
            act_k = started[-1] if (started and t <= flat[-1][2] + 0.25) else -1
            pad, gap = 20 * scale_ui, 5 * scale_ui
            geo = []
            box = QPainterPath()
            for li, ln in enumerate(grp):
                lw = sum(fm.horizontalAdvance(w) for w, _, _ in ln) + sp_w * (len(ln) - 1)
                x = (W - lw) * 0.5
                yc = y0 + li * line_h
                yb = yc + (asc - desc) * 0.5            # baseline that centres ascent+descent on yc
                geo.append((ln, x, yb))
                box.addRoundedRect(QRectF(x - pad, yc - (asc + desc) * 0.5 - gap, lw + pad * 2, asc + desc + gap * 2), 12 * scale_ui, 12 * scale_ui)
            p.setPen(Qt.PenStyle.NoPen)
            if st["pill"]:
                p.setBrush(qc([14, 10, 8], 205 * op))
                p.drawPath(box.simplified())                # one merged shape: no double-dark overlaps, no clipped matras
            k_word = 0
            for ln, x, yb in geo:
                for w, s, e in ln:
                    ww = fm.horizontalAdvance(w)
                    active = rs.caption_style == "karaoke" and k_word == act_k
                    k_word += 1
                    if active:
                        pop = 1 + 0.06 * (1 - _ease(_c01((t - s) / 0.12)))
                        p.save()
                        p.translate(x + ww * 0.5, yb)
                        p.scale(pop, pop)
                        p.setPen(Qt.PenStyle.NoPen)
                        p.setBrush(qc(pal.accent, 245 * op))
                        p.drawRoundedRect(QRectF(-ww * 0.5 - 8 * scale_ui, -asc * 0.92, ww + 16 * scale_ui, asc * 0.92 + desc * 0.95), 8 * scale_ui, 8 * scale_ui)
                        p.setPen(qc(pal.dark, 255 * op))
                        p.drawText(QPointF(-ww * 0.5, 0), w)
                        p.restore()
                    else:
                        a = 255 if (t >= s or rs.caption_style != "karaoke") else 205
                        p.setPen(qc(pal.cream, a * op))
                        p.drawText(QPointF(x, yb), w)
                    x += ww + sp_w

        num_re = re.compile(r"^(\D*?)([\d][\d,]*\.?\d*)(.*)$")

        def draw_title(p: QPainter, t: float, sp, ti) -> None:
            t_in = sp.start + (plan.shots[sp.idx - 1].trans_out_s if sp.idx > 0 else 0.0) + ti.t_in
            t_out = sp.end - sp.trans_out_s * 0.5 if ti.t_out < 0 else sp.start + ti.t_out
            if not (t_in <= t <= t_out):
                return
            k = _c01((t - t_in) / 0.6)
            op = min(_c01((t - t_in) / 0.22), _c01((t_out - t) / 0.25))
            spr = _spring(k)
            if ti.style == "hook":
                f = font(66)
                lines = wrap(ti.text, f, W - 170 * scale_ui)
                fm = QFontMetricsF(f)
                lh = fm.height() * 1.08
                y = H * 0.155
                for li, ln in enumerate(lines):
                    tw = fm.horizontalAdvance(ln)
                    x0 = (W - tw) * 0.5
                    sw = _c01(_spring(_c01((t - t_in - li * 0.08) / 0.55)))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(qc(pal.accent, 245 * op))
                    p.drawRoundedRect(QRectF(x0 - 24 * scale_ui, y + li * lh, (tw + 48 * scale_ui) * sw, lh * 0.96), 10 * scale_ui, 10 * scale_ui)
                    if sw > 0.25:
                        p.setFont(f)
                        p.setPen(qc(pal.dark, 255 * op))
                        p.drawText(QPointF(x0, y + li * lh + fm.ascent() + lh * 0.02), ln)
                return
            if ti.style in ("center", "stat", "quote"):
                if ti.style == "stat":
                    m = num_re.match(ti.text.strip()) if ti.count else None
                    if m:
                        pre, num, suf = m.groups()
                        val = float(num.replace(",", ""))
                        dec = len(num.split(".")[1]) if "." in num else 0
                        cur = val * _ease(_c01((t - t_in) / 1.1))
                        txt = f"{pre}{cur:,.{dec}f}{suf}" if "," in num else f"{pre}{cur:.{dec}f}{suf}"
                    else:
                        txt = ti.text
                    f1, f2 = font(150, True, hud.font_numbers), font(44)
                    cy = H * 0.30
                else:
                    txt = ti.text
                    f1, f2 = font(78 if ti.style == "center" else 60), font(44)
                    cy = H * (0.40 if ti.style == "center" else 0.30)
                l1 = [txt] if ti.style == "stat" else wrap(txt, f1, W - 200 * scale_ui)
                l2 = wrap(ti.sub, f2, W - 220 * scale_ui) if ti.sub else []
                fm1, fm2 = QFontMetricsF(f1), QFontMetricsF(f2)
                h1, h2 = fm1.height() * 1.02, fm2.height() * 1.15
                bw = max([fm1.horizontalAdvance(x) for x in l1] + [fm2.horizontalAdvance(x) for x in l2]) + 90 * scale_ui
                bh = len(l1) * h1 + len(l2) * h2 + 60 * scale_ui
                p.save()
                p.translate(W * 0.5, cy)
                sc = 0.9 + 0.1 * spr
                p.scale(sc, sc)
                p.setPen(QPen(qc(pal.accent, 235 * op), 3.5 * scale_ui))
                p.setBrush(qc([16, 11, 8], (215 if ti.style != "quote" else 0) * op))
                if ti.style == "quote":
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(qc(pal.accent, 240 * op))
                p.drawRoundedRect(QRectF(-bw * 0.5, -bh * 0.5, bw, bh), 18 * scale_ui, 18 * scale_ui)
                y = -bh * 0.5 + 30 * scale_ui
                for ln in l1:
                    p.setFont(f1)
                    p.setPen(qc(pal.dark if ti.style == "quote" else pal.accent, 255 * op))
                    p.drawText(QPointF(-fm1.horizontalAdvance(ln) * 0.5, y + fm1.ascent()), ln)
                    y += h1
                for ln in l2:
                    p.setFont(f2)
                    p.setPen(qc(pal.dark if ti.style == "quote" else pal.cream, 255 * op))
                    p.drawText(QPointF(-fm2.horizontalAdvance(ln) * 0.5, y + fm2.ascent()), ln)
                    y += h2
                p.restore()
                return
            if ti.style == "lower":
                f1, f2 = font(50), font(36, False)
                fm1, fm2 = QFontMetricsF(f1), QFontMetricsF(f2)
                slide = (1 - _ease(k)) * -60 * scale_ui
                x = 70 * scale_ui + slide
                box_h = fm1.height() + (fm2.height() if ti.sub else 0) + 30 * scale_ui
                yb = cap_zone_top - 28 * scale_ui - box_h + fm1.ascent() + 16 * scale_ui
                tw = max(fm1.horizontalAdvance(ti.text), fm2.horizontalAdvance(ti.sub) if ti.sub else 0)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc([14, 10, 8], 205 * op))
                p.drawRoundedRect(QRectF(x - 6 * scale_ui, yb - fm1.ascent() - 16 * scale_ui, tw + 52 * scale_ui,
                                         fm1.height() + (fm2.height() if ti.sub else 0) + 30 * scale_ui), 10 * scale_ui, 10 * scale_ui)
                p.setBrush(qc(pal.accent, 255 * op))
                p.drawRect(QRectF(x - 6 * scale_ui, yb - fm1.ascent() - 16 * scale_ui, 8 * scale_ui,
                                  fm1.height() + (fm2.height() if ti.sub else 0) + 30 * scale_ui))
                p.setFont(f1)
                p.setPen(qc(pal.cream, 255 * op))
                p.drawText(QPointF(x + 24 * scale_ui, yb), ti.text)
                if ti.sub:
                    p.setFont(f2)
                    p.setPen(qc(pal.accent, 255 * op))
                    p.drawText(QPointF(x + 24 * scale_ui, yb + fm2.height()), ti.sub)

        rng = np.random.default_rng(2026)
        grain_tile = rng.integers(108, 148, size=(256, 256, 4), dtype=np.uint8)
        grain_tile[:, :, 3] = 14
        grain_qi = QImage(grain_tile.tobytes(), 256, 256, 256 * 4, QImage.Format.Format_RGBA8888).copy()
        badge_end = rs.badge_s if rs.badge_s > 0 else DUR - rs.end_fade_s

        def overlay(p: QPainter, t: float) -> None:
            if hud.enable_light_leaks:
                lx = W * (0.2 + 0.6 * (0.5 + 0.5 * math.sin(t * 0.37)))
                g = QRadialGradient(lx, H * 0.12, W * 0.75)
                g.setColorAt(0.0, qc([255, 214, 140], 26))
                g.setColorAt(1.0, qc([255, 214, 140], 0))
                p.fillRect(0, 0, W, H, g)
            if hud.enable_grain:
                ox, oy = int((t * 173) % 256), int((t * 97) % 256)
                for gy in range(-oy, H, 256):
                    for gx in range(-ox, W, 256):
                        p.drawImage(gx, gy, grain_qi)
            for sp in plan.shots:
                if sp.start - 0.1 <= t <= sp.end + 0.1:
                    for ti in sp.shot.titles:
                        draw_title(p, t, sp, ti)
            draw_captions(p, t)
            if hud.top_badge and 0.1 <= t <= badge_end:
                op = min(_c01((t - 0.1) / 0.3), _c01((badge_end - t) / 0.3))
                fb = font(31)
                bw = QFontMetricsF(fb).horizontalAdvance(hud.top_badge)
                bx = (W - bw) * 0.5
                p.setBrush(qc([20, 13, 9], 210 * op))
                p.setPen(QPen(qc(pal.accent, 230 * op), 2.5 * scale_ui))
                p.drawRoundedRect(QRectF(bx - 30 * scale_ui, 124 * scale_ui, bw + 60 * scale_ui, 58 * scale_ui), 29 * scale_ui, 29 * scale_ui)
                p.setFont(fb)
                p.setPen(qc(pal.accent, 255 * op))
                p.drawText(QPointF(bx, 164 * scale_ui), hud.top_badge)
            if rs.progress_bar:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc([255, 255, 255], 36))
                p.drawRect(QRectF(0, 0, W, 6 * scale_ui))
                p.setBrush(qc(pal.accent, 235))
                p.drawRect(QRectF(0, 0, W * _c01(t / max(0.1, DUR)), 6 * scale_ui))
            fade = max(_c01((t - (DUR - rs.end_fade_s)) / max(0.05, rs.end_fade_s)), 1 - _c01(t / 0.25))
            if fade > 0:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc([0, 0, 0], 255 * fade))
                p.drawRect(QRectF(0, 0, W, H))

        def compose(t: float) -> np.ndarray:
            bg = background(t)
            bgra = cv2.cvtColor(bg, cv2.COLOR_RGB2BGRA)
            img = QImage(bgra.data, W, H, W * 4, QImage.Format.Format_RGB32)
            p = QPainter(img)
            p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing | QPainter.RenderHint.SmoothPixmapTransform)
            overlay(p, t)
            p.end()
            return np.frombuffer(img.constBits().asstring(img.sizeInBytes()), np.uint8).reshape(H, W, 4)

        try:
            if probe_only:
                return self._probe(spec, plan, compose, probe_times, log)
            out_mp4 = pathlib.Path(spec.output_mp4)
            out_mp4.parent.mkdir(parents=True, exist_ok=True)
            if spec.render.use_nvenc:
                vcodec = ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", str(spec.render.cq),
                          "-b:v", spec.render.bitrate, "-maxrate", spec.render.maxrate, "-bufsize", spec.render.maxrate]
            else:
                vcodec = ["-c:v", "libx264", "-preset", "medium", "-crf", str(max(14, spec.render.cq + 2))]
            cmd = ["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
                   "-r", str(FPS), "-i", "-"]
            if audio_wav and pathlib.Path(audio_wav).exists():
                cmd += ["-i", str(audio_wav), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "256k", "-ar", "48000"]
            else:
                cmd += ["-map", "0:v"]
            cmd += [*vcodec, "-g", str(FPS * 2), "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
                    "-color_trc", "bt709", "-t", f"{DUR:.3f}", "-movflags", "+faststart", str(out_mp4)]
            t0 = time.time()
            enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            assert enc.stdin is not None
            for n in range(total_frames):
                enc.stdin.write(compose(n / FPS).tobytes())
                if (n + 1) % 150 == 0 or n + 1 == total_frames:
                    el = time.time() - t0
                    log(f"[Reel] {n + 1}/{total_frames} frames ({(n + 1) / total_frames * 100:.0f}%) {el:.1f}s, ~{el / (n + 1) * (total_frames - n - 1):.0f}s left")
            enc.stdin.close()
            if enc.wait() != 0:
                raise RuntimeError("FFmpeg encode failed")
            log(f"[Reel] DONE {DUR:.1f}s video in {time.time() - t0:.1f}s -> {out_mp4}")
            return out_mp4
        finally:
            for lay in layers.values():
                lay.close()

    @staticmethod
    def _probe(spec: ProjectSpec, plan, compose, probe_times, log) -> pathlib.Path:
        from PIL import Image, ImageDraw

        out = pathlib.Path(spec.work_dir) / "probe"
        out.mkdir(parents=True, exist_ok=True)
        if not probe_times:
            probe_times = []
            for p in plan.shots:
                if p.vo_start is not None:
                    probe_times.append(min(p.end - 0.3, p.vo_start + min(1.4, p.vo.duration * 0.45)))
                else:
                    probe_times.append(p.start + p.dur * 0.55)
                if p.trans_out != "cut" and p is not plan.shots[-1]:
                    probe_times.append(p.end - p.trans_out_s * 0.5)
        probe_times = sorted(set(round(min(max(0.3, x), plan.total - 0.05), 2) for x in probe_times))
        thumbs = []
        for ts in probe_times:
            bgra = compose(ts)
            rgb = cv2.cvtColor(bgra, cv2.COLOR_BGRA2RGB)
            im = Image.fromarray(rgb)
            im.save(out / f"t_{ts:06.2f}.jpg", quality=90)
            thumbs.append((ts, im))
        cols = 5 if spec.render.width < spec.render.height else 3
        tw = 270 if spec.render.width < spec.render.height else 480
        th = int(tw * spec.render.height / spec.render.width)
        rows = (len(thumbs) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * (tw + 10) + 10, rows * (th + 34) + 10), (18, 14, 11))
        dr = ImageDraw.Draw(sheet)
        for k, (ts, im) in enumerate(thumbs):
            x, y = 10 + (k % cols) * (tw + 10), 10 + (k // cols) * (th + 34)
            sheet.paste(im.resize((tw, th), Image.Resampling.LANCZOS), (x, y + 24))
            sid = next((p.shot.id for p in plan.shots if p.start <= ts < p.end), "")
            dr.text((x + 2, y + 4), f"t={ts:.2f}s  {sid}", fill=(245, 200, 90))
        sheet_p = out / "contact_sheet.jpg"
        sheet.save(sheet_p, quality=90)
        log(f"[Reel] {len(thumbs)} probe frames + contact sheet -> {sheet_p}")
        return sheet_p
