"""Local AI clip generation (LTX-Video distilled on the RTX 3050) for reel shots with an `ai` block."""

from __future__ import annotations

import json
import pathlib
import subprocess
from typing import Dict, List

from .reel_plan import ai_clip_path
from .schema import ProjectSpec

STUDIO = pathlib.Path(__file__).resolve().parent
TORCH_PY = pathlib.Path.home() / ".venvs" / "indicf5" / "Scripts" / "python.exe"
WORKER = STUDIO / "workers" / "ltx_worker.py"
M4 = STUDIO.parent / "DostiStudio" / "motion4"


def ai_ready() -> Dict[str, bool]:
    return {
        "torch_venv": TORCH_PY.exists(),
        "ltx_weights": (M4 / "ltx.safetensors").exists(),
        "t5_gguf": (M4 / "t5.gguf").exists(),
        "sr_pth": (STUDIO.parent / "DostiStudio" / "neural" / "sr.pth").exists(),
    }


def pending_jobs(spec: ProjectSpec) -> List[dict]:
    jobs = []
    for sh in spec.shots:
        out = ai_clip_path(spec, sh)
        if out is None or out.exists():
            continue
        ai = sh.ai
        image = sh.source if ai.mode == "i2v" and sh.source else None
        if ai.mode == "i2v" and not image:
            raise ValueError(f"Shot '{sh.id}': ai.mode=i2v needs an image in 'source' (or use mode t2v)")
        if image and pathlib.Path(image).suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}:
            raise ValueError(f"Shot '{sh.id}': i2v source must be an image, got {image}")
        jobs.append({
            "id": sh.id, "image": image, "prompt": ai.prompt, "frames": int(ai.frames), "seed": int(ai.seed),
            "width": int(ai.width), "height": int(ai.height), "upscale": bool(ai.upscale), "out": str(out),
        })
    return jobs


def generate_ai_clips(spec: ProjectSpec, log=print) -> List[pathlib.Path]:
    jobs = pending_jobs(spec)
    if not jobs:
        log("[AI] all AI clips already generated")
        return []
    missing = [k for k, v in ai_ready().items() if not v]
    if missing:
        raise RuntimeError(f"Local AI video is unavailable, missing: {missing}")
    out_dir = pathlib.Path(spec.work_dir) / "ai_clips"
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = {
        "cache_dir": str(out_dir / "_cache"),
        "target_w": spec.render.width,
        "target_h": spec.render.height,
        "use_nvenc": spec.render.use_nvenc,
        "jobs": jobs,
    }
    job_file = out_dir / "_jobs.json"
    job_file.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"[AI] generating {len(jobs)} clip(s) with local LTX-Video (sequential, 6 GB VRAM) ...")
    proc = subprocess.Popen([str(TORCH_PY), "-u", str(WORKER), str(job_file)], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    assert proc.stdout is not None
    tail: List[str] = []
    for line in proc.stdout:
        line = line.rstrip()
        tail = (tail + [line])[-40:]
        if line.startswith("[LTX") or "Error" in line or "error" in line:
            log(line)
    if proc.wait() != 0:
        raise RuntimeError("LTX worker failed:\n" + "\n".join(tail))
    return [pathlib.Path(j["out"]) for j in jobs]
