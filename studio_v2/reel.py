"""Studio V2.1 one-command reel pipeline.

spec (shots) -> narration (Kokoro/edge, cached, word timings) -> auto-timed plan
-> [optional local LTX AI clips] -> score/music + ducking + -14 LUFS master
-> full-bleed render (h264_nvenc) -> QC report + contact sheet, with checkpoint state.
"""

from __future__ import annotations

import json
import pathlib
import time
from typing import Any, Dict, Optional

from .audio import build_reel_audio
from .reel_plan import ReelPlan, build_plan, vo_lines
from .schema import ProjectSpec
from .timeline import apply_mode
from .tts import synthesize

STATE_FILE = pathlib.Path(__file__).resolve().parent / "state" / "progress.json"


def _state(project: str, stage: str, extra: Optional[Dict[str, Any]] = None) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps({"project": project, "pipeline": "reel", "stage": stage, "updated_ts": time.time(),
                                      "extra": extra or {}}, indent=2, ensure_ascii=False), encoding="utf-8")


def prepare_plan(spec: ProjectSpec, log=print) -> ReelPlan:
    lines = vo_lines(spec)
    vo = synthesize(lines, spec.audio, pathlib.Path(spec.work_dir) / "audio", log=log) if lines else {}
    plan = build_plan(spec, vo)
    spec.render.duration_s = round(plan.total, 3)
    return plan


def make_reel(spec_path: pathlib.Path, mode: str = "balanced", probe: bool = False, gen_ai: bool = False,
              no_audio: bool = False, log=print) -> Dict[str, Any]:
    from .engines.reel_engine import ReelEngine
    from .qc import make_contact_sheet, probe_video

    t0 = time.time()
    spec = ProjectSpec.load(spec_path)
    if not spec.is_reel:
        raise ValueError(f"{spec_path} has no 'shots'; use `render` for card-board specs")
    spec = apply_mode(spec, mode)
    work = pathlib.Path(spec.work_dir)
    work.mkdir(parents=True, exist_ok=True)

    if gen_ai:
        from .ai_video import generate_ai_clips
        _state(spec.name, "ai_clips")
        generate_ai_clips(spec, log=log)

    _state(spec.name, "narration")
    plan = prepare_plan(spec, log=log)
    (work / "plan.json").write_text(json.dumps({"total_s": round(plan.total, 2), "shots": plan.summary()}, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"[Plan] {len(plan.shots)} shots, {plan.total:.1f}s")
    for s in plan.summary():
        warn = f"  !! {'; '.join(s['warnings'])}" if s["warnings"] else ""
        log(f"   {s['id']:<10} {s['start']:6.2f}-{s['end']:6.2f}  {s['kind']:<5} {s['motion']:<9} vo={s['vo_s']:.1f}s  -> {s['transition']}{warn}")

    eng = ReelEngine()
    if probe:
        sheet = eng.render(spec, probe_only=True, plan=plan, log=log)
        _state(spec.name, "probed", {"contact_sheet": str(sheet)})
        return {"contact_sheet": str(sheet), "total_s": plan.total}

    aud = None
    if not no_audio:
        _state(spec.name, "audio")
        placements = [(p.vo_start, p.vo.wav) for p in plan.shots if p.vo is not None]
        sfx = [(p.start, p.shot.sfx) for p in plan.shots if p.shot.sfx]
        aud = build_reel_audio(spec.audio, plan.total, placements, work / "audio", plan.transition_times(), sfx)
        log(f"[Audio] master -> {aud}")

    _state(spec.name, "rendering", {"mode": mode})
    out = eng.render(spec, audio_wav=aud, plan=plan, log=log)

    _state(spec.name, "qc")
    rep = probe_video(out)
    mids = [round(p.start + p.dur * 0.55, 2) for p in plan.shots]
    rep["contact_sheet"] = str(make_contact_sheet(out, mids, work / "qc_contact_sheet.jpg"))
    rep["production_mode"] = mode
    rep["engine"] = "reel"
    rep["shots"] = len(plan.shots)
    rep["total_pipeline_s"] = round(time.time() - t0, 1)
    (work / "qc_report.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    _state(spec.name, "done", rep)
    return rep
