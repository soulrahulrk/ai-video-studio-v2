"""Upgrade 5 — Universal JSON Multitrack Timeline, Production Modes & Selective Regeneration."""

from __future__ import annotations

import copy
import json
import pathlib
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List

from .schema import ProjectSpec

PRODUCTION_MODES: Dict[str, Dict[str, Any]] = {
    "fast": {
        "enable_depth_parallax": False,
        "enable_grain": False,
        "enable_light_leaks": False,
        "enable_vignette": True,
        "cq": 22,
        "bitrate": "9M",
        "maxrate": "14M",
        "depth_scale": 0.0,
    },
    "balanced": {
        "enable_depth_parallax": True,
        "enable_grain": True,
        "enable_light_leaks": True,
        "enable_vignette": True,
        "cq": 16,
        "bitrate": "16M",
        "maxrate": "26M",
        "depth_scale": 1.0,
    },
    "cinema": {
        "enable_depth_parallax": True,
        "enable_grain": True,
        "enable_light_leaks": True,
        "enable_vignette": True,
        "cq": 14,
        "bitrate": "22M",
        "maxrate": "34M",
        "depth_scale": 1.25,
    },
}


@dataclass
class TimelineClip:
    id: str
    track: str  # video | audio | overlay | subtitle
    engine: str
    start_s: float
    end_s: float
    asset: str = ""
    animations: List[str] = field(default_factory=list)
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class UniversalTimeline:
    name: str
    mode: str
    duration_s: float
    clips: List[TimelineClip] = field(default_factory=list)

    def to_json(self, path: pathlib.Path) -> pathlib.Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    def replace_clip(self, clip_id: str, **updates: Any) -> bool:
        """Selective single-scene regeneration support."""
        for c in self.clips:
            if c.id == clip_id:
                for k, v in updates.items():
                    if hasattr(c, k):
                        setattr(c, k, v)
                return True
        return False


def apply_mode(spec: ProjectSpec, mode: str) -> ProjectSpec:
    """Apply Fast, Balanced, or Cinema presets cleanly without mutating the source spec."""
    m = mode.lower().strip()
    if m not in PRODUCTION_MODES:
        raise ValueError(f"Unknown mode '{mode}'. Choose: fast, balanced, cinema")
    cfg = PRODUCTION_MODES[m]
    out = copy.deepcopy(spec)
    out.render.enable_depth_parallax = cfg["enable_depth_parallax"]
    out.render.cq = cfg["cq"]
    out.render.bitrate = cfg["bitrate"]
    out.render.maxrate = cfg["maxrate"]
    out.hud.enable_grain = cfg["enable_grain"]
    out.hud.enable_light_leaks = cfg["enable_light_leaks"]
    out.hud.enable_vignette = cfg["enable_vignette"]
    for c in out.cards:
        c.depth_strength *= cfg["depth_scale"]
    return out


def build_timeline_from_spec(spec: ProjectSpec, mode: str = "balanced") -> UniversalTimeline:
    clips: List[TimelineClip] = []
    for i, c in enumerate(spec.cards):
        st = spec.camera[i].t if i < len(spec.camera) else 0.0
        en = spec.camera[i + 1].t if i + 1 < len(spec.camera) else spec.render.duration_s
        clips.append(TimelineClip(
            id=f"scene_{c.id}",
            track="video",
            engine=spec.render.engine,
            start_s=round(st, 2),
            end_s=round(en, 2),
            asset=c.image,
            animations=["depth_25d_warp", "cam_handheld_breathe", "light_sun_leak"],
        ))
    for ln in spec.audio.lines:
        clips.append(TimelineClip(
            id=f"vo_{ln.id}",
            track="subtitle",
            engine="pyqt6",
            start_s=ln.start,
            end_s=round(ln.start + 3.0, 2),
            params={"text": ln.display_text, "voice": spec.audio.voice},
        ))
    return UniversalTimeline(name=spec.name, mode=mode, duration_s=spec.render.duration_s, clips=clips)
