"""Auto-timed shot plan: narration length drives every shot's duration (no hand-placed timestamps)."""

from __future__ import annotations

import hashlib
import json
import pathlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .schema import AIClipSpec, ProjectSpec, ShotSpec
from .tts import VOResult

IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
VID_EXTS = {".mp4", ".mov", ".webm", ".mkv", ".m4v", ".gif"}
AUTO_MOTIONS = ["push_in", "pan_right", "pull_out", "pan_left", "drift", "pan_up"]


@dataclass
class ShotPlan:
    idx: int
    shot: ShotSpec
    start: float
    end: float
    trans_out: str
    trans_out_s: float
    media: str
    kind: str                     # image | video | card
    motion: str
    vo: Optional[VOResult] = None
    vo_start: Optional[float] = None
    warnings: List[str] = field(default_factory=list)

    @property
    def dur(self) -> float:
        return self.end - self.start


@dataclass
class CaptionLine:
    id: str
    start: float
    end: float
    words: List[Tuple[str, float, float]]   # absolute seconds


@dataclass
class ReelPlan:
    shots: List[ShotPlan]
    total: float
    captions: List[CaptionLine]

    def transition_times(self) -> List[float]:
        return [p.end - p.trans_out_s * 0.5 for p in self.shots[:-1] if p.trans_out != "cut"]

    def summary(self) -> List[Dict]:
        return [
            {"id": p.shot.id, "start": round(p.start, 2), "end": round(p.end, 2), "kind": p.kind,
             "motion": p.motion, "media": pathlib.Path(p.media).name if p.media else "",
             "vo_s": round(p.vo.duration, 2) if p.vo else 0.0, "transition": p.trans_out, "warnings": p.warnings}
            for p in self.shots
        ]


def ai_clip_key(shot: ShotSpec, ai: AIClipSpec) -> str:
    src = pathlib.Path(shot.source)
    stamp = f"{src.stat().st_size}:{int(src.stat().st_mtime)}" if (ai.mode == "i2v" and src.exists()) else ""
    blob = json.dumps([ai.mode, shot.source if ai.mode == "i2v" else "", stamp, ai.prompt, ai.frames, ai.seed,
                       ai.width, ai.height, ai.upscale], ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:14]


def ai_clip_path(spec: ProjectSpec, shot: ShotSpec) -> Optional[pathlib.Path]:
    if shot.ai is None or not shot.ai.prompt:
        return None
    return pathlib.Path(spec.work_dir) / "ai_clips" / f"{shot.id}_{ai_clip_key(shot, shot.ai)}.mp4"


def resolve_media(spec: ProjectSpec, shot: ShotSpec) -> Tuple[str, str, List[str]]:
    warns: List[str] = []
    clip = ai_clip_path(spec, shot)
    if clip is not None:
        if clip.exists():
            return str(clip), "video", warns
        warns.append("AI clip not generated yet (run with --gen-ai); using the still image")
    if not shot.source:
        return "", "card", warns
    p = pathlib.Path(shot.source)
    if not p.exists():
        raise FileNotFoundError(f"Shot '{shot.id}': source not found: {p}")
    ext = p.suffix.lower()
    if ext in VID_EXTS:
        return str(p), "video", warns
    if ext in IMG_EXTS:
        return str(p), "image", warns
    raise ValueError(f"Shot '{shot.id}': unsupported source type {ext}")


def vo_lines(spec: ProjectSpec) -> List[Tuple[str, str, str]]:
    return [(s.id, s.vo.strip(), (s.vo_display or s.vo).strip()) for s in spec.shots if s.vo.strip()]


def build_plan(spec: ProjectSpec, vo: Dict[str, VOResult]) -> ReelPlan:
    rs = spec.reel
    plans: List[ShotPlan] = []
    prev_vo_end: Optional[float] = None
    n = len(spec.shots)
    for i, sh in enumerate(spec.shots):
        media, kind, warns = resolve_media(spec, sh)
        last = i == n - 1
        t_in = plans[-1].trans_out_s if plans else 0.0
        start = 0.0 if not plans else plans[-1].end - t_in
        trans = "cut" if last else (sh.transition or "cut")
        t_out = 0.0 if trans == "cut" else max(0.12, sh.transition_s)
        r = vo.get(sh.id)
        vo_start = None
        if r is not None:
            lead = rs.lead_in_s if i == 0 else max(0.08, t_in * 0.55)
            vo_start = start + lead
            if prev_vo_end is not None:
                vo_start = max(vo_start, prev_vo_end + 0.14)
            need_end = vo_start + r.duration + rs.vo_gap_s + t_out * 0.5
            prev_vo_end = vo_start + r.duration
        else:
            need_end = start + sh.min_duration
        end = max(start + sh.min_duration, need_end, start + t_in + t_out + 0.6)
        if sh.duration > 0:
            end = start + sh.duration
            if r is not None and vo_start + r.duration > end - t_out * 0.5:
                warns.append(f"narration ({r.duration:.1f}s) overruns fixed duration {sh.duration}s")
        if last:
            end += rs.tail_s
        if kind == "card" and r is not None and any(t.style in ("center", "stat", "quote") for t in sh.titles):
            warns.append("card shot with narration shows it as big centre text; a center/stat/quote title will overlap it (use hook/lower)")
        motion = sh.motion
        if motion == "auto":
            motion = "push_in" if kind == "video" else ("drift" if kind == "card" else AUTO_MOTIONS[i % len(AUTO_MOTIONS)])
        plans.append(ShotPlan(i, sh, start, end, trans, t_out, media, kind, motion, r, vo_start, warns))

    caps: List[CaptionLine] = []
    for p in plans:
        if p.vo is None or p.vo_start is None:
            continue
        d = p.vo.duration
        words = [(w, p.vo_start + min(s, d - 0.05), p.vo_start + min(max(e, s + 0.05), d)) for w, s, e in p.vo.words]
        if words:
            caps.append(CaptionLine(p.shot.id, words[0][1], words[-1][2], words))
    return ReelPlan(plans, plans[-1].end if plans else 0.0, caps)
