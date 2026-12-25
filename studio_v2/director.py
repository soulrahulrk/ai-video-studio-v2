"""Upgrade 5 — AI Director: end-to-end orchestration + resumable checkpoint state."""

from __future__ import annotations

import json
import pathlib
import time
from typing import Any, Dict, Optional

from .audio import build_master_audio
from .engines import get_engine, select_engine
from .qc import probe_video
from .schema import ProjectSpec
from .timeline import apply_mode, build_timeline_from_spec

STATE_FILE = pathlib.Path(r"c:\Users\rahul\Videos\gta\studio_v2\state\progress.json")


def save_state(project: str, stage: str, extra: Optional[Dict[str, Any]] = None) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    data = {"project": project, "stage": stage, "updated_ts": time.time(), "extra": extra or {}}
    STATE_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def load_state() -> Dict[str, Any]:
    if not STATE_FILE.exists():
        return {}
    return json.loads(STATE_FILE.read_text(encoding="utf-8"))


def run_director(
    spec_path: pathlib.Path,
    mode: str = "balanced",
    scene_type: str = "hindi_doc",
    skip_audio: bool = False,
) -> Dict[str, Any]:
    t0 = time.time()
    spec = ProjectSpec.load(spec_path)
    if spec.is_reel:  # shot-based specs use the V2.1 reel pipeline
        from .reel import make_reel
        return make_reel(spec_path, mode=mode, no_audio=skip_audio)
    spec = apply_mode(spec, mode)
    chosen_engine = select_engine(scene_type, allow_fallback=True)
    spec.render.engine = chosen_engine
    work = pathlib.Path(spec.work_dir)
    work.mkdir(parents=True, exist_ok=True)

    # 1. Save universal timeline JSON
    tl = build_timeline_from_spec(spec, mode=mode)
    tl_path = tl.to_json(work / "timeline.json")
    save_state(spec.name, "timeline_ready", {"timeline": str(tl_path), "mode": mode, "engine": chosen_engine})

    # 2. Synthesize audio master (unless reusing)
    aud_wav = work / "audio" / "master_v2.wav"
    if not skip_audio and spec.audio.lines:
        aud_wav = build_master_audio(spec.audio, spec.render.duration_s, work / "audio")
    save_state(spec.name, "audio_ready", {"audio": str(aud_wav)})

    # 3. Render video
    eng = get_engine(chosen_engine)
    out_mp4 = eng.render(spec, audio_wav=aud_wav if aud_wav.exists() else None, probe_only=False)
    save_state(spec.name, "rendered", {"mp4": str(out_mp4)})

    # 4. Automated QC probe
    qc_rep = probe_video(out_mp4)
    qc_rep["production_mode"] = mode
    qc_rep["engine"] = chosen_engine
    qc_rep["total_pipeline_s"] = round(time.time() - t0, 2)
    (work / "qc_report.json").write_text(json.dumps(qc_rep, indent=2), encoding="utf-8")
    save_state(spec.name, "done", qc_rep)
    return qc_rep
