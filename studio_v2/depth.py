"""Reusable local monocular depth inference (Vada/depth.onnx) + fast 2.5D parallax displacement."""

from __future__ import annotations

import pathlib
from typing import Optional, Tuple

import cv2
import numpy as np

DEFAULT_MODEL = pathlib.Path(r"c:\Users\rahul\Videos\gta\Vada\depth.onnx")

_SESSION = None


def _get_session(model_path: pathlib.Path = DEFAULT_MODEL):
    global _SESSION
    if _SESSION is None:
        import onnxruntime as ort
        _SESSION = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    return _SESSION


def get_or_compute_depth(
    image_path: pathlib.Path,
    cache_dir: pathlib.Path,
    target_w: int,
    target_h: int,
    model_path: pathlib.Path = DEFAULT_MODEL,
) -> Optional[np.ndarray]:
    """Compute or load cached normalized depth map [0..1] (1 = nearest foreground, 0 = far sky)."""
    if not model_path.exists():
        return None
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{image_path.stem}_{target_w}x{target_h}.npy"
    if cache_file.exists():
        arr = np.load(str(cache_file))
        if arr.shape == (target_h, target_w):
            return arr

    bgr = cv2.imread(str(image_path))
    if bgr is None:
        return None

    # Center-crop to match target aspect ratio before depth inference (keeps geometry honest)
    sh, sw = bgr.shape[:2]
    sr, tr = sw / sh, target_w / target_h
    if sr > tr:
        nw = int(round(sh * tr))
        l = (sw - nw) // 2
        bgr = bgr[:, l : l + nw]
    else:
        nh = int(round(sw / tr))
        tp = (sh - nh) // 2
        bgr = bgr[tp : tp + nh, :]

    rgb_in = cv2.resize(bgr, (392, 532), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(np.float32) / 255.0
    x = ((rgb_in - np.array([0.485, 0.456, 0.406], dtype=np.float32))
         / np.array([0.229, 0.224, 0.225], dtype=np.float32)).transpose(2, 0, 1)[None]
    sess = _get_session(model_path)
    raw = sess.run(None, {"pixel_values": x})[0].squeeze().astype(np.float32)

    # Normalize & gently smooth to eliminate blocky displacement edges
    d_min, d_max = float(raw.min()), float(raw.max())
    norm = (raw - d_min) / max(1e-5, d_max - d_min)
    norm = cv2.resize(norm, (target_w, target_h), interpolation=cv2.INTER_CUBIC)
    norm = cv2.GaussianBlur(norm, (15, 15), 4.0)
    norm = np.clip(norm, 0.0, 1.0).astype(np.float32)
    np.save(str(cache_file), norm)
    return norm


class ParallaxCard:
    """Precomputed RGB + depth + meshgrid for ultra-fast real-time 2.5D camera parallax per frame."""

    def __init__(self, rgb: np.ndarray, depth: Optional[np.ndarray], strength: float = 16.0):
        self.rgb = np.ascontiguousarray(rgb)
        self.h, self.w = rgb.shape[:2]
        self.depth = depth
        self.strength = strength
        gx, gy = np.meshgrid(np.arange(self.w, dtype=np.float32), np.arange(self.h, dtype=np.float32))
        self.gx = gx
        self.gy = gy
        # Pre-scale depth around neutral 0.45 plane so foreground shifts forward & sky drifts back
        self.disp = ((depth - 0.45) * strength).astype(np.float32) if depth is not None else None
        # Also apply tiny zoom-in safety margin (3.5%) so edges never show border wrap
        self.cx = self.w * 0.5
        self.cy = self.h * 0.5

    def warp(self, dx_norm: float, dy_norm: float, zoom_push: float = 1.04) -> np.ndarray:
        """Render displaced RGB frame for normalized camera offset dx_norm, dy_norm in [-1..1]."""
        if self.disp is None:
            return self.rgb
        inv_z = 1.0 / max(1.01, zoom_push)
        mx = (self.gx - self.cx) * inv_z + self.cx - self.disp * dx_norm
        my = (self.gy - self.cy) * inv_z + self.cy - self.disp * dy_norm
        return cv2.remap(self.rgb, mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def crop_resize_rgb(path: pathlib.Path, target_w: int, target_h: int) -> np.ndarray:
    from PIL import Image
    with Image.open(path) as im:
        im = im.convert("RGB")
        sr, tr = im.width / im.height, target_w / target_h
        if sr > tr:
            nw = int(round(im.height * tr))
            l = (im.width - nw) // 2
            im = im.crop((l, 0, l + nw, im.height))
        else:
            nh = int(round(im.width / tr))
            tp = (im.height - nh) // 2
            im = im.crop((0, tp, im.width, tp + nh))
        im = im.resize((target_w, target_h), Image.Resampling.LANCZOS)
        return np.asarray(im, dtype=np.uint8)


def depth_for_array(
    rgb: np.ndarray,
    cache_file: Optional[pathlib.Path] = None,
    model_path: pathlib.Path = DEFAULT_MODEL,
    area: int = 640 * 360,
) -> Optional[np.ndarray]:
    """Depth [0..1] (1 = near) for an in-memory RGB frame at its own aspect ratio (cached as .npy)."""
    h, w = rgb.shape[:2]
    if cache_file is not None and cache_file.exists():
        arr = np.load(str(cache_file))
        if arr.shape == (h, w):
            return arr
    if not model_path.exists():
        return None
    s = (area / float(h * w)) ** 0.5
    ih, iw = max(14, int(round(h * s / 14)) * 14), max(14, int(round(w * s / 14)) * 14)
    x = cv2.resize(rgb, (iw, ih), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    x = ((x - np.array([0.485, 0.456, 0.406], dtype=np.float32)) / np.array([0.229, 0.224, 0.225], dtype=np.float32))
    x = x.transpose(2, 0, 1)[None]
    raw = _get_session(model_path).run(None, {"pixel_values": x})[0].squeeze().astype(np.float32)
    lo, hi = np.percentile(raw, 1.0), np.percentile(raw, 99.0)
    norm = np.clip((raw - lo) / max(1e-5, hi - lo), 0.0, 1.0)
    norm = cv2.resize(norm, (w, h), interpolation=cv2.INTER_CUBIC)
    k = max(3, (min(h, w) // 70) | 1)
    norm = cv2.GaussianBlur(norm, (k, k), 0)
    norm = np.clip(norm, 0.0, 1.0).astype(np.float32)
    if cache_file is not None:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        np.save(str(cache_file), norm)
    return norm
