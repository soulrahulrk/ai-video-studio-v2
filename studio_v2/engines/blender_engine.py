"""Engine D — Blender 4.5.9 LTS EEVEE Next Headless Renderer."""

from __future__ import annotations

import pathlib
import subprocess
from typing import Any, Dict, Optional

from ..schema import ProjectSpec
from .base import BaseEngine

BLENDER_EXE = pathlib.Path(r"C:\Users\rahul\Videos\gta\neon-pulse-3d\blender\blender-4.5.9-windows-x64\blender.exe")
TEMPLATE_PY = pathlib.Path(r"c:\Users\rahul\Videos\gta\studio_v2\blender_templates\title_stage.py")


class BlenderEngine(BaseEngine):
    name = "blender"

    def capabilities(self) -> Dict[str, Any]:
        return {
            "engine": "blender",
            "installed": BLENDER_EXE.exists(),
            "exe": str(BLENDER_EXE),
            "render_backend": "BLENDER_EEVEE_NEXT",
            "license": "GPL-2.0+ (free for commercial use; rendered videos unrestricted)",
            "best_for": ["3D product renders", "Volumetric cinematic lighting", "Architectural flythroughs", "Logo stings"],
        }

    def render(self, spec: ProjectSpec, audio_wav: Optional[pathlib.Path] = None, probe_only: bool = False) -> pathlib.Path:
        if not BLENDER_EXE.exists():
            raise RuntimeError(f"Blender executable not found at {BLENDER_EXE}")
        out_mp4 = pathlib.Path(spec.output_mp4)
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        script = pathlib.Path(spec.extra.get("blender_script", str(TEMPLATE_PY)))
        out_path = str(out_mp4 if not probe_only else pathlib.Path(spec.work_dir) / "blender_probe.png")
        cmd = [
            str(BLENDER_EXE), "--background", "--python", str(script), "--",
            "--out", out_path,
            "--w", str(spec.render.width),
            "--h", str(spec.render.height),
            "--frames", "1" if probe_only else str(int(spec.render.fps * min(5.0, spec.render.duration_s))),
        ]
        subprocess.run(cmd, check=True)
        return pathlib.Path(out_path)
