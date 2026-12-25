"""AI Video Studio V2 — Reusable Animation Library (56 Functional, Configurable Components).

Categories (11 total):
1. Cinematic Cameras (7)     5. Lighting & Glow (5)      9. Maps & Geo (4)
2. Transitions (7)           6. Parallax & Depth (4)     10. Diagrams & Connectors (4)
3. Kinetic Typography (6)    7. Motion Blur & Shakes (4) 11. Color Grading & Film (4)
4. Particles (5)             8. Charts & Stats (6)
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List, Tuple

import cv2
import numpy as np


def _c01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _ease_io(t: float) -> float:
    t = _c01(t)
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def _ease_out(t: float) -> float:
    t = _c01(t)
    return 1 - (1 - t) ** 3


def _spring(t: float, damping: float = 7.5, freq: float = 2.1) -> float:
    t = _c01(t)
    if t in (0.0, 1.0):
        return t
    return 1.0 - math.exp(-damping * t) * math.cos(t * math.pi * freq)


# ============================================================
# 1. CINEMATIC CAMERAS (7) -> return (dx, dy, zoom, rot_deg)
# ============================================================
def cam_push_in(t: float, start_z: float = 1.0, end_z: float = 1.18, **_) -> Tuple[float, float, float, float]:
    return (0.0, 0.0, _lerp(start_z, end_z, _ease_io(t)), 0.0)


def cam_pull_out(t: float, start_z: float = 1.24, end_z: float = 1.0, **_) -> Tuple[float, float, float, float]:
    return (0.0, 0.0, _lerp(start_z, end_z, _ease_io(t)), 0.0)


def cam_dolly_pan(t: float, x0: float = -40, x1: float = 40, y0: float = 0, y1: float = 0, zoom: float = 1.08, **_) -> Tuple[float, float, float, float]:
    u = _ease_io(t)
    return (_lerp(x0, x1, u), _lerp(y0, y1, u), zoom, 0.0)


def cam_orbit_drift(t: float, radius: float = 28.0, speed: float = 1.0, zoom: float = 1.06, **_) -> Tuple[float, float, float, float]:
    ang = t * math.pi * 2.0 * speed
    return (math.cos(ang) * radius, math.sin(ang) * radius * 0.55, zoom, math.sin(ang) * 0.8)


def cam_whip_pan(t: float, span: float = 180.0, **_) -> Tuple[float, float, float, float]:
    u = _c01(t)
    s = u * u * (3 - 2 * u) ** 2
    return (_lerp(-span, span, s), 0.0, 1.05 + 0.06 * math.sin(u * math.pi), math.sin(u * math.pi) * 2.2)


def cam_handheld_breathe(t: float, amp: float = 6.0, zoom: float = 1.03, **_) -> Tuple[float, float, float, float]:
    return (math.sin(t * 1.9) * amp, math.cos(t * 1.3) * amp * 0.7, zoom + 0.01 * math.sin(t * 0.9), math.sin(t * 1.1) * 0.35)


def cam_crane_rise(t: float, y_from: float = 60.0, y_to: float = -60.0, z_from: float = 1.16, z_to: float = 1.02, **_) -> Tuple[float, float, float, float]:
    u = _ease_io(t)
    return (0.0, _lerp(y_from, y_to, u), _lerp(z_from, z_to, u), 0.0)


# ============================================================
# 2. TRANSITIONS (7) -> blend two uint8 RGB frames
# ============================================================
def trans_crossfade(a: np.ndarray, b: np.ndarray, t: float, **_) -> np.ndarray:
    u = _ease_io(t)
    return cv2.addWeighted(a, 1.0 - u, b, u, 0.0)


def trans_wipe_horizontal(a: np.ndarray, b: np.ndarray, t: float, feather: int = 24, **_) -> np.ndarray:
    u = _ease_io(t)
    h, w = a.shape[:2]
    x = np.linspace(0, w, w, dtype=np.float32)
    edge = u * (w + feather * 2) - feather
    mask = np.clip((edge - x) / max(1.0, feather), 0.0, 1.0)[None, :, None]
    return (b * mask + a * (1.0 - mask)).astype(np.uint8)


def trans_iris_reveal(a: np.ndarray, b: np.ndarray, t: float, **_) -> np.ndarray:
    u = _ease_io(t)
    h, w = a.shape[:2]
    yy, xx = np.ogrid[:h, :w]
    dist = np.sqrt((xx - w * 0.5) ** 2 + (yy - h * 0.5) ** 2)
    max_r = math.hypot(w * 0.5, h * 0.5)
    r = u * (max_r + 60)
    mask = np.clip((r - dist) / 48.0, 0.0, 1.0)[..., None]
    return (b * mask + a * (1.0 - mask)).astype(np.uint8)


def trans_zoom_blur_cut(a: np.ndarray, b: np.ndarray, t: float, **_) -> np.ndarray:
    u = _ease_io(t)
    src = a if u < 0.5 else b
    k = 1 + int(math.sin(u * math.pi) * 24) * 2
    return cv2.GaussianBlur(src, (k, k), 0) if k > 1 else src.copy()


def trans_flash_bloom(a: np.ndarray, b: np.ndarray, t: float, color=(255, 225, 165), **_) -> np.ndarray:
    u = _c01(t)
    base = a if u < 0.5 else b
    glow = math.sin(u * math.pi) ** 1.6 * 0.85
    fc = np.full_like(base, color, dtype=np.float32)
    return np.clip(base.astype(np.float32) * (1.0 - glow * 0.4) + fc * glow, 0, 255).astype(np.uint8)


def trans_slide_spring(a: np.ndarray, b: np.ndarray, t: float, **_) -> np.ndarray:
    u = _c01(_spring(t, 7.0, 1.6))
    h, w = a.shape[:2]
    shift = int(round((1.0 - u) * w))
    out = a.copy()
    if shift < w:
        out[:, : w - shift] = b[:, shift:]
    return out


def trans_dip_to_warm(a: np.ndarray, b: np.ndarray, t: float, bg=(22, 14, 9), **_) -> np.ndarray:
    u = _c01(t)
    tone = np.full_like(a, bg, dtype=np.uint8)
    if u < 0.5:
        return cv2.addWeighted(a, 1.0 - u * 2.0, tone, u * 2.0, 0.0)
    return cv2.addWeighted(tone, 2.0 - u * 2.0, b, u * 2.0 - 1.0, 0.0)


# ============================================================
# 3. KINETIC TYPOGRAPHY (6) -> return dict state
# ============================================================
def type_highlight_sweep(t: float, **_) -> Dict[str, Any]:
    return {"reveal": _c01(_spring(t)), "opacity": _c01(t * 3.0), "offset_y": 0.0, "scale": 1.0}


def type_spring_pop(t: float, **_) -> Dict[str, Any]:
    s = _spring(t, 6.8, 2.2)
    return {"reveal": 1.0, "opacity": _c01(t * 4.0), "offset_y": (1.0 - s) * 28.0, "scale": 0.72 + 0.28 * s}


def type_word_karaoke(t: float, word_count: int = 5, **_) -> Dict[str, Any]:
    idx = min(max(0, word_count - 1), int(_c01(t) * word_count))
    return {"active_word": idx, "opacity": 1.0}


def type_stamp_slam(t: float, **_) -> Dict[str, Any]:
    s = _spring(t, 8.0, 2.0)
    return {"scale": 2.0 - 1.0 * s, "opacity": _c01(t * 3.2), "rot_deg": -8.0}


def type_typewriter(t: float, text: str = "", **_) -> Dict[str, Any]:
    n = int(round(len(text) * _c01(t)))
    return {"visible_text": text[:n], "cursor": (int(t * 10) % 2 == 0)}


def type_split_reveal(t: float, **_) -> Dict[str, Any]:
    u = _ease_out(t)
    return {"top_offset_y": (1.0 - u) * -36.0, "bottom_offset_y": (1.0 - u) * 36.0, "opacity": u}


# ============================================================
# 4. PARTICLES (5) -> deterministic positions [(x, y, r, alpha)]
# ============================================================
def _gen_particles(count: int, seed: int):
    rng = np.random.default_rng(seed)
    return rng.random((count, 5))


def fx_dust_motes(t: float, w: int = 1080, h: int = 1920, count: int = 48, seed: int = 1, **_) -> List[Tuple[float, float, float, float]]:
    p = _gen_particles(count, seed)
    return [((row[0] * w + math.sin(t * 0.7 + row[4] * 6.28) * 26) % w, (row[1] * h - t * (20 + row[2] * 35)) % h, 2.0 + row[3] * 3.5, 0.22 + 0.18 * math.sin(t * 1.4 + row[4] * 6.28)) for row in p]


def fx_golden_sparks(t: float, w: int = 1080, h: int = 1920, count: int = 36, seed: int = 2, **_) -> List[Tuple[float, float, float, float]]:
    p = _gen_particles(count, seed)
    return [((row[0] * w + math.sin(t * 2.2 + row[4] * 9.0) * 18) % w, (row[1] * h - t * (75 + row[2] * 95)) % h, 1.8 + row[3] * 3.0, 0.45 + 0.4 * math.sin(t * 4.0 + row[4] * 6.28)) for row in p]


def fx_fog_drift(t: float, w: int = 1080, h: int = 1920, count: int = 8, seed: int = 3, **_) -> List[Tuple[float, float, float, float]]:
    p = _gen_particles(count, seed)
    return [((row[0] * w + t * (16 + row[2] * 14)) % w, h * (0.45 + row[1] * 0.45), 140 + row[3] * 180, 0.08 + 0.04 * math.sin(t * 0.5 + row[4] * 6.28)) for row in p]


def fx_steam_plume(t: float, x0: float = 540, y0: float = 960, count: int = 22, seed: int = 4, **_) -> List[Tuple[float, float, float, float]]:
    p = _gen_particles(count, seed)
    out = []
    for row in p:
        age = (t * 0.65 + row[0]) % 1.0
        out.append((x0 + math.sin(age * 6.0 + row[4] * 6.28) * (18 + age * 55), y0 - age * 260, 14 + age * 46, (1.0 - age) * 0.24))
    return out


def fx_rain_streaks(t: float, w: int = 1080, h: int = 1920, count: int = 64, seed: int = 5, **_) -> List[Tuple[float, float, float, float]]:
    p = _gen_particles(count, seed)
    return [((row[0] * w - t * 65) % w, (row[1] * h + t * (480 + row[2] * 260)) % h, 14 + row[3] * 22, 0.28 + row[3] * 0.22) for row in p]


# ============================================================
# 5. LIGHTING & GLOW (5)
# ============================================================
def light_sun_leak(t: float, intensity: float = 0.22, **_) -> Dict[str, Any]:
    return {"cx": 0.2 + 0.6 * (0.5 + 0.5 * math.sin(t * 0.42)), "cy": 0.16, "intensity": intensity}


def light_god_rays(t: float, ray_count: int = 7, **_) -> List[float]:
    return [(-0.45 + i * (0.9 / max(1, ray_count - 1)) + math.sin(t * 0.3 + i) * 0.03) for i in range(ray_count)]


def light_pulse_aura(t: float, freq: float = 4.2, base: float = 0.78, **_) -> float:
    return base + (1.0 - base) * (0.5 + 0.5 * math.sin(t * freq))


def light_vignette_cinematic(frame: np.ndarray, strength: float = 0.42, **_) -> np.ndarray:
    h, w = frame.shape[:2]
    yy, xx = np.ogrid[:h, :w]
    r = np.sqrt(((xx - w * 0.5) / (w * 0.68)) ** 2 + ((yy - h * 0.48) / (h * 0.65)) ** 2)
    mask = np.clip(1.0 - np.clip((r - 0.55) / 0.85, 0.0, 1.0) * strength, 0.25, 1.0)[..., None]
    return (frame.astype(np.float32) * mask).astype(np.uint8)


def light_rim_bloom(frame: np.ndarray, threshold: int = 195, gain: float = 0.32, **_) -> np.ndarray:
    hi = np.clip(frame.astype(np.float32) - threshold, 0, 255)
    blur = cv2.GaussianBlur(hi, (0, 0), 14.0)
    return np.clip(frame.astype(np.float32) + blur * gain, 0, 255).astype(np.uint8)


# ============================================================
# 6. PARALLAX & DEPTH (4)
# ============================================================
def depth_25d_warp(rgb: np.ndarray, depth: np.ndarray, dx_norm: float, dy_norm: float, strength: float = 18.0, zoom: float = 1.05, **_) -> np.ndarray:
    h, w = rgb.shape[:2]
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    disp = (depth - 0.45) * strength
    iz = 1.0 / max(1.01, zoom)
    mx = (gx - w * 0.5) * iz + w * 0.5 - disp * dx_norm
    my = (gy - h * 0.5) * iz + h * 0.5 - disp * dy_norm
    return cv2.remap(rgb, mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def depth_layer_stack(offset: float, depths: Tuple[float, ...] = (0.15, 0.45, 0.85, 1.25), **_) -> List[float]:
    return [offset * d for d in depths]


def depth_horizon_drift(t: float, speed: float = 12.0, **_) -> Tuple[float, float]:
    return (math.sin(t * 0.35) * speed, math.cos(t * 0.28) * speed * 0.35)


def depth_focus_pull(frame: np.ndarray, t: float, max_sigma: float = 6.0, **_) -> np.ndarray:
    sig = max_sigma * (1.0 - _ease_out(t))
    return cv2.GaussianBlur(frame, (0, 0), sig) if sig > 0.3 else frame.copy()


# ============================================================
# 7. MOTION BLUR & SHAKES (4)
# ============================================================
def motion_directional_blur(frame: np.ndarray, size: int = 9, angle_deg: float = 0.0, **_) -> np.ndarray:
    s = max(3, int(size) | 1)
    k = np.zeros((s, s), dtype=np.float32)
    k[s // 2, :] = 1.0 / s
    M = cv2.getRotationMatrix2D((s / 2 - 0.5, s / 2 - 0.5), angle_deg, 1.0)
    kr = cv2.warpAffine(k, M, (s, s))
    kr /= max(1e-6, kr.sum())
    return cv2.filter2D(frame, -1, kr)


def motion_micro_shake(t: float, amp: float = 2.5, **_) -> Tuple[float, float]:
    return (math.sin(t * 37.0) * amp, math.cos(t * 29.0) * amp)


def motion_impact_jolt(t: float, amp: float = 16.0, decay: float = 9.0, **_) -> Tuple[float, float]:
    u = max(0.0, t)
    e = math.exp(-decay * u)
    return (math.sin(u * 65.0) * amp * e, math.cos(u * 52.0) * amp * 0.6 * e)


def motion_smooth_trail(prev_frame: np.ndarray, curr_frame: np.ndarray, weight: float = 0.22, **_) -> np.ndarray:
    return cv2.addWeighted(prev_frame, weight, curr_frame, 1.0 - weight, 0.0)


# ============================================================
# 8. CHARTS & STATS (6)
# ============================================================
def chart_count_up(t: float, target: float, decimals: int = 0, prefix: str = "", suffix: str = "", **_) -> str:
    v = target * _ease_out(t)
    return f"{prefix}{v:.{decimals}f}{suffix}"


def chart_progress_bar(t: float, ratio: float = 1.0, **_) -> float:
    return _c01(ratio) * _ease_out(t)


def chart_radial_gauge(t: float, ratio: float = 0.75, **_) -> float:
    return 360.0 * _c01(ratio) * _ease_out(t)


def chart_bar_race(t: float, values: List[float] = (10, 40, 80), **_) -> List[float]:
    u = _ease_out(t)
    return [v * u for v in values]


def chart_sparkline(t: float, points: List[float] = (0.1, 0.4, 0.3, 0.8, 1.0), **_) -> List[float]:
    n = max(1, int(round(len(points) * _c01(t))))
    return list(points[:n])


def chart_kpi_card(t: float, value: float = 14.0, label: str = "", **_) -> Dict[str, Any]:
    s = _spring(t)
    return {"value_text": chart_count_up(t, value, 1, "~", "%"), "label": label, "scale": 0.9 + 0.1 * s, "alpha": _c01(t * 2.5)}


# ============================================================
# 9. MAPS & GEO (4)
# ============================================================
def map_region_pulse(t: float, **_) -> Dict[str, float]:
    return {"fill_alpha": 0.35 + 0.65 * _ease_out(t), "aura_width": 16.0 + 8.0 * math.sin(t * 4.0)}


def map_arc_route(p0: Tuple[float, float], p1: Tuple[float, float], t: float, sag: float = -90.0, steps: int = 32, **_) -> List[Tuple[float, float]]:
    mx, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5 + sag
    m = max(1, int(steps * _c01(t)))
    return [((1 - i / steps) ** 2 * p0[0] + 2 * (1 - i / steps) * (i / steps) * mx + (i / steps) ** 2 * p1[0], (1 - i / steps) ** 2 * p0[1] + 2 * (1 - i / steps) * (i / steps) * my + (i / steps) ** 2 * p1[1]) for i in range(m + 1)]


def map_traveling_packet(pts: List[Tuple[float, float]], t: float, speed: float = 0.72, **_) -> Tuple[float, float]:
    if not pts:
        return (0.0, 0.0)
    idx = min(len(pts) - 1, int(((t * speed) % 1.0) * (len(pts) - 1)))
    return pts[idx]


def map_city_pin_pop(t: float, radius: float = 10.0, **_) -> Dict[str, float]:
    return {"radius": radius * _spring(t), "alpha": _c01(t * 2.8)}


# ============================================================
# 10. DIAGRAMS & CONNECTORS (4)
# ============================================================
def diag_curved_thread(p0: Tuple[float, float], p1: Tuple[float, float], t: float, sag: float = 55.0, **_) -> List[Tuple[float, float]]:
    return map_arc_route(p0, p1, t, sag=sag)


def diag_flowchart_node(t: float, **_) -> Dict[str, float]:
    s = _spring(t)
    return {"scale": 0.7 + 0.3 * s, "alpha": _c01(t * 3.0)}


def diag_timeline_ribbon(t: float, duration_s: float = 30.0, **_) -> float:
    return _c01(t / max(0.01, duration_s))


def diag_callout_leader(anchor: Tuple[float, float], label_xy: Tuple[float, float], t: float, **_) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    u = _ease_out(t)
    return (anchor, (_lerp(anchor[0], label_xy[0], u), _lerp(anchor[1], label_xy[1], u)))


# ============================================================
# 11. COLOR GRADING & FILM FINISH (4)
# ============================================================
def grade_golden_hour(frame: np.ndarray, strength: float = 0.25, **_) -> np.ndarray:
    f = frame.astype(np.float32)
    gain = np.array([1.0 + 0.22 * strength, 1.0 + 0.07 * strength, 1.0 - 0.14 * strength], dtype=np.float32)
    return np.clip(f * gain, 0, 255).astype(np.uint8)


def grade_teal_orange(frame: np.ndarray, strength: float = 0.28, **_) -> np.ndarray:
    f = frame.astype(np.float32) / 255.0
    lum = 0.299 * f[..., 0] + 0.587 * f[..., 1] + 0.114 * f[..., 2]
    sh = (1.0 - lum)[..., None] * strength
    hi = lum[..., None] * strength
    f[..., 0] += hi[..., 0] * 0.24 - sh[..., 0] * 0.16
    f[..., 2] += sh[..., 0] * 0.22 - hi[..., 0] * 0.14
    return np.clip(f * 255.0, 0, 255).astype(np.uint8)


def grade_film_grain(frame: np.ndarray, intensity: float = 7.0, seed: int = 0, **_) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = rng.normal(0.0, intensity, frame.shape[:2]).astype(np.float32)[..., None]
    return np.clip(frame.astype(np.float32) + n, 0, 255).astype(np.uint8)


def grade_archival_sepia(frame: np.ndarray, strength: float = 0.35, **_) -> np.ndarray:
    f = frame.astype(np.float32)
    sep = np.stack([
        f[..., 0] * 0.393 + f[..., 1] * 0.769 + f[..., 2] * 0.189,
        f[..., 0] * 0.349 + f[..., 1] * 0.686 + f[..., 2] * 0.168,
        f[..., 0] * 0.272 + f[..., 1] * 0.534 + f[..., 2] * 0.131,
    ], axis=-1)
    return np.clip(f * (1.0 - strength) + sep * strength, 0, 255).astype(np.uint8)


# ============================================================
# REGISTRY (56 Named Reusable Components)
# ============================================================
ANIMATIONS: Dict[str, Callable[..., Any]] = {
    # Cameras (7)
    "cam_push_in": cam_push_in,
    "cam_pull_out": cam_pull_out,
    "cam_dolly_pan": cam_dolly_pan,
    "cam_orbit_drift": cam_orbit_drift,
    "cam_whip_pan": cam_whip_pan,
    "cam_handheld_breathe": cam_handheld_breathe,
    "cam_crane_rise": cam_crane_rise,
    # Transitions (7)
    "trans_crossfade": trans_crossfade,
    "trans_wipe_horizontal": trans_wipe_horizontal,
    "trans_iris_reveal": trans_iris_reveal,
    "trans_zoom_blur_cut": trans_zoom_blur_cut,
    "trans_flash_bloom": trans_flash_bloom,
    "trans_slide_spring": trans_slide_spring,
    "trans_dip_to_warm": trans_dip_to_warm,
    # Kinetic Typography (6)
    "type_highlight_sweep": type_highlight_sweep,
    "type_spring_pop": type_spring_pop,
    "type_word_karaoke": type_word_karaoke,
    "type_stamp_slam": type_stamp_slam,
    "type_typewriter": type_typewriter,
    "type_split_reveal": type_split_reveal,
    # Particles (5)
    "fx_dust_motes": fx_dust_motes,
    "fx_golden_sparks": fx_golden_sparks,
    "fx_fog_drift": fx_fog_drift,
    "fx_steam_plume": fx_steam_plume,
    "fx_rain_streaks": fx_rain_streaks,
    # Lighting (5)
    "light_sun_leak": light_sun_leak,
    "light_god_rays": light_god_rays,
    "light_pulse_aura": light_pulse_aura,
    "light_vignette_cinematic": light_vignette_cinematic,
    "light_rim_bloom": light_rim_bloom,
    # Parallax & Depth (4)
    "depth_25d_warp": depth_25d_warp,
    "depth_layer_stack": depth_layer_stack,
    "depth_horizon_drift": depth_horizon_drift,
    "depth_focus_pull": depth_focus_pull,
    # Motion Blur & Shakes (4)
    "motion_directional_blur": motion_directional_blur,
    "motion_micro_shake": motion_micro_shake,
    "motion_impact_jolt": motion_impact_jolt,
    "motion_smooth_trail": motion_smooth_trail,
    # Charts & Stats (6)
    "chart_count_up": chart_count_up,
    "chart_progress_bar": chart_progress_bar,
    "chart_radial_gauge": chart_radial_gauge,
    "chart_bar_race": chart_bar_race,
    "chart_sparkline": chart_sparkline,
    "chart_kpi_card": chart_kpi_card,
    # Maps & Geo (4)
    "map_region_pulse": map_region_pulse,
    "map_arc_route": map_arc_route,
    "map_traveling_packet": map_traveling_packet,
    "map_city_pin_pop": map_city_pin_pop,
    # Diagrams (4)
    "diag_curved_thread": diag_curved_thread,
    "diag_flowchart_node": diag_flowchart_node,
    "diag_timeline_ribbon": diag_timeline_ribbon,
    "diag_callout_leader": diag_callout_leader,
    # Color Grading (4)
    "grade_golden_hour": grade_golden_hour,
    "grade_teal_orange": grade_teal_orange,
    "grade_film_grain": grade_film_grain,
    "grade_archival_sepia": grade_archival_sepia,
}


def list_animations() -> List[str]:
    return sorted(ANIMATIONS.keys())
