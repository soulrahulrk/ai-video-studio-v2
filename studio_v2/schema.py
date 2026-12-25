"""Unified JSON/dict schema for Studio V2.0 video projects."""

from __future__ import annotations

import json
import pathlib
import warnings
from dataclasses import asdict, dataclass, field, fields
from typing import Any, Dict, List, Optional


@dataclass
class CardSpec:
    id: str
    image: str
    x: float
    y: float
    w: int
    h: int
    rot: float = 0.0
    caption: str = ""
    depth_strength: float = 16.0  # pixel shift magnitude for 2.5D depth.onnx parallax
    pan_bias: float = 0.0         # subtle horizontal drift bias (-1..1)


@dataclass
class CameraKey:
    t: float
    x: float
    y: float
    zoom: float


@dataclass
class ThreadSpec:
    p0: List[float]
    p1: List[float]
    t_start: float
    t_end: float
    color: List[int] = field(default_factory=lambda: [245, 190, 56])
    width: int = 9
    sag: float = 55.0


@dataclass
class StatSpec:
    t_start: float
    x: float
    y: float
    target_value: float
    prefix: str = ""
    suffix: str = ""
    decimals: int = 0
    label: str = ""
    display_override: str = ""
    progress: float = 1.0  # 0..1 mini progress bar fill


@dataclass
class QuoteSpec:
    text: str
    x: float
    y: float
    t_start: float
    t_end: float = 30.0
    size: int = 54


@dataclass
class MapCity:
    name: str
    lon: float
    lat: float
    dx: float
    dy: float
    fade_at: Optional[float] = None


@dataclass
class MapRoute:
    name: str
    lon: float
    lat: float
    dx: float
    dy: float
    is_primary: bool = False


@dataclass
class MapSpec:
    geojson: str
    cx: float
    cy: float
    scale: float = 54.0
    lon0: float = 82.0
    lat0: float = 22.5
    title: str = ""
    highlight_key: str = "is_haryana"
    hub_lon: float = 76.35
    hub_lat: float = 29.30
    route_start_t: float = 12.1
    cities: List[MapCity] = field(default_factory=list)
    routes: List[MapRoute] = field(default_factory=list)
    stats: List[StatSpec] = field(default_factory=list)


@dataclass
class VoiceLine:
    id: str
    start: float
    speak_text: str
    display_text: str


@dataclass
class AudioSpec:
    voice: str = "hi-IN-MadhurNeural"
    rate: str = "-6%"
    pitch: str = "-4Hz"
    mood: str = "indian_doc"  # indian_doc | cinematic_scifi | corporate_minimal | edu_calm
    lines: List[VoiceLine] = field(default_factory=list)
    chime_times: List[float] = field(default_factory=list)
    heartbeat_times: List[float] = field(default_factory=list)
    sample_rate: int = 48000
    fade_out_s: float = 1.2
    duck_strength: float = 0.52
    # --- V2.1 reel pipeline (ignored by the legacy card renderer) ---
    tts: str = "auto"              # auto | kokoro | edge | sapi  (auto: Hindi->kokoro offline, else edge)
    kokoro_voice: str = "hm_omega"  # hm_omega | hm_psi | hf_alpha | hf_beta | af_heart | ...
    kokoro_speed: float = 0.96
    music_file: str = ""            # optional licensed track; replaces the procedural score
    music_gain_db: float = -15.0
    target_lufs: float = -14.0      # Reels/Shorts/YouTube loudness target (0 = no normalization)


@dataclass
class TitleSpec:
    """On-screen text inside a shot. Times are relative to the shot start."""
    text: str
    style: str = "hook"   # hook | center | lower | stat | quote
    sub: str = ""          # second line (stat label, subtitle, attribution)
    t_in: float = 0.15
    t_out: float = -1.0    # -1 = until the shot's outgoing transition
    count: bool = True     # stat style: count the number up (set false for phone numbers, years shown as-is)


@dataclass
class AIClipSpec:
    """Local LTX-Video generation for a shot (runs on the RTX 3050 via ~/.venvs/indicf5)."""
    prompt: str = ""
    mode: str = "i2v"      # i2v = animate the shot's image | t2v = text only
    frames: int = 97       # must be 8k+1; 97 frames @24fps = 4.0 s
    seed: int = 2026
    width: int = 448       # multiple of 32
    height: int = 800      # multiple of 32
    upscale: bool = True   # sr.pth super-resolution to 1080x1920


@dataclass
class ShotSpec:
    """One full-bleed shot of a reel. Duration follows its narration unless fixed."""
    id: str
    source: str = ""               # image or video path; "" = palette title card
    vo: str = ""                   # narration spoken during this shot
    vo_display: str = ""           # caption text, if different from what is spoken
    duration: float = 0.0          # 0 = auto from narration
    min_duration: float = 2.4
    motion: str = "auto"           # auto | push_in | pull_out | pan_left | pan_right | pan_up | pan_down | drift | static
    motion_strength: float = 1.0
    depth: bool = True             # 2.5D depth parallax on still images
    fit: str = "cover"             # cover | contain (blurred fill behind, for diagrams/landscape images)
    focus: List[float] = field(default_factory=lambda: [0.5, 0.45])  # crop/zoom centre (0..1)
    transition: str = "crossfade"  # into the next shot: cut | crossfade | dip | flash | wipe | zoom_blur | slide | iris
    transition_s: float = 0.45
    speed: float = 0.0             # video speed; 0 = auto slow-down to fill the shot (>= 0.6x)
    clip_start: float = 0.0        # video in-point, seconds
    sfx: str = ""                  # "" | impact | whoosh | chime  (at shot start)
    titles: List[TitleSpec] = field(default_factory=list)
    ai: Optional[AIClipSpec] = None


@dataclass
class ReelSpec:
    """Global look and pacing for shot-based (full-bleed) videos."""
    grade: str = "warm_doc"        # none | warm_doc | teal_orange | cool_clean | mono_film | vivid
    grade_strength: float = 1.0
    captions: bool = True
    caption_style: str = "karaoke"  # karaoke | plain
    caption_y: float = 0.70         # caption block centre as a fraction of height (stays inside Reels/Shorts safe area)
    caption_size: int = 54
    caption_max_lines: int = 2
    lead_in_s: float = 0.35         # silence before the first line
    vo_gap_s: float = 0.30          # breathing room after each line
    tail_s: float = 1.4             # hold after the last line
    end_fade_s: float = 0.9
    progress_bar: bool = True
    badge_s: float = 0.0            # how long hud.top_badge stays up (0 = whole video)


@dataclass
class PaletteSpec:
    accent: List[int] = field(default_factory=lambda: [245, 190, 56])
    secondary: List[int] = field(default_factory=lambda: [234, 152, 24])
    highlight: List[int] = field(default_factory=lambda: [168, 52, 26])
    dark: List[int] = field(default_factory=lambda: [48, 34, 24])
    cream: List[int] = field(default_factory=lambda: [248, 241, 224])
    bg_center: List[int] = field(default_factory=lambda: [74, 52, 34])
    bg_mid: List[int] = field(default_factory=lambda: [38, 26, 18])
    bg_edge: List[int] = field(default_factory=lambda: [14, 10, 7])


@dataclass
class HudSpec:
    top_badge: str = ""
    top_badge_end: float = 21.8
    hook_text: str = ""
    hook_end: float = 2.95
    finale_t: float = 22.25
    finale_title: str = ""
    finale_subtitle: str = ""
    stamp_text: str = ""
    stamp_t: float = 22.45
    font_primary: str = "Nirmala UI"
    font_numbers: str = "Impact"
    enable_grain: bool = True
    enable_vignette: bool = True
    enable_light_leaks: bool = True
    enable_motes: bool = True
    end_fade_start: float = 29.35


@dataclass
class RenderSpec:
    engine: str = "pyqt6"  # pyqt6 | remotion | manim
    width: int = 1080
    height: int = 1920
    fps: int = 30
    duration_s: float = 30.0
    cq: int = 16
    bitrate: str = "16M"
    maxrate: str = "26M"
    use_nvenc: bool = True
    enable_depth_parallax: bool = True
    probe_times: List[float] = field(default_factory=lambda: [0.4, 2.2, 5.2, 11.8, 15.0, 19.0, 25.0, 29.1])


@dataclass
class ProjectSpec:
    name: str
    work_dir: str
    output_mp4: str
    render: RenderSpec = field(default_factory=RenderSpec)
    audio: AudioSpec = field(default_factory=AudioSpec)
    palette: PaletteSpec = field(default_factory=PaletteSpec)
    hud: HudSpec = field(default_factory=HudSpec)
    cards: List[CardSpec] = field(default_factory=list)
    camera: List[CameraKey] = field(default_factory=list)
    threads: List[ThreadSpec] = field(default_factory=list)
    quotes: List[QuoteSpec] = field(default_factory=list)
    map: Optional[MapSpec] = None
    shots: List[ShotSpec] = field(default_factory=list)   # non-empty => full-bleed reel pipeline
    reel: ReelSpec = field(default_factory=ReelSpec)
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_reel(self) -> bool:
        return bool(self.shots)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def save(self, path: pathlib.Path) -> pathlib.Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: pathlib.Path) -> "ProjectSpec":
        d = json.loads(path.read_text(encoding="utf-8"))
        mp = None
        if d.get("map"):
            md = dict(d["map"])
            md["cities"] = [_mk(MapCity, c) for c in md.get("cities", [])]
            md["routes"] = [_mk(MapRoute, r) for r in md.get("routes", [])]
            md["stats"] = [_mk(StatSpec, s) for s in md.get("stats", [])]
            mp = _mk(MapSpec, md)
        aud = dict(d.get("audio", {}))
        aud["lines"] = [_mk(VoiceLine, ln) for ln in aud.get("lines", [])]
        shots = []
        for i, sd in enumerate(d.get("shots", [])):
            sd = dict(sd)
            sd.setdefault("id", f"s{i + 1}")
            sd["titles"] = [_mk(TitleSpec, ({"text": t} if isinstance(t, str) else t)) for t in sd.get("titles", [])]
            if sd.get("ai"):
                sd["ai"] = _mk(AIClipSpec, ({"prompt": sd["ai"]} if isinstance(sd["ai"], str) else sd["ai"]))
            else:
                sd["ai"] = None
            shots.append(_mk(ShotSpec, sd))
        return cls(
            name=d["name"],
            work_dir=d["work_dir"],
            output_mp4=d["output_mp4"],
            render=_mk(RenderSpec, d.get("render", {})),
            audio=_mk(AudioSpec, aud),
            palette=_mk(PaletteSpec, d.get("palette", {})),
            hud=_mk(HudSpec, d.get("hud", {})),
            cards=[_mk(CardSpec, c) for c in d.get("cards", [])],
            camera=[_mk(CameraKey, k) for k in d.get("camera", [])],
            threads=[_mk(ThreadSpec, th) for th in d.get("threads", [])],
            quotes=[_mk(QuoteSpec, q) for q in d.get("quotes", [])],
            map=mp,
            shots=shots,
            reel=_mk(ReelSpec, d.get("reel", {})),
            extra=d.get("extra", {}),
        )


def _mk(klass, data: Dict[str, Any]):
    """Build a dataclass from a dict, warning about (instead of crashing on) unknown keys."""
    names = {f.name for f in fields(klass)}
    unknown = sorted(set(data) - names)
    if unknown:
        warnings.warn(f"{klass.__name__}: ignoring unknown keys {unknown}", stacklevel=2)
    return klass(**{k: v for k, v in data.items() if k in names})
