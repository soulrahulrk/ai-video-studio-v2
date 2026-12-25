"""Engine C — Manim Community Rendering Adapter (MIT License, Python 3.14 supported in v0.19.2+)."""

from __future__ import annotations

import importlib.util
import pathlib
import subprocess
from typing import Any, Dict, Optional

from ..schema import ProjectSpec
from .base import BaseEngine

TEMPLATES_DIR = pathlib.Path(r"c:\Users\rahul\Videos\gta\studio_v2\manim_templates")


class ManimEngine(BaseEngine):
    name = "manim"

    def capabilities(self) -> Dict[str, Any]:
        installed = bool(importlib.util.find_spec("manim"))
        return {
            "engine": "manim",
            "installed": installed,
            "python_314_note": "Supported officially since Manim Community v0.19.2 (av>=14.0.1).",
            "license": "MIT License (free for personal & commercial use)",
            "templates_dir": str(TEMPLATES_DIR),
            "install_cmd": "pip install \"manim>=0.19.2\"",
            "best_for": [
                "Mathematical derivations & formulas",
                "Animated charts & economic visualizations",
                "Geometry & physics explainers",
                "Technical education sequences",
            ],
        }

    def render(
        self,
        spec: ProjectSpec,
        audio_wav: Optional[pathlib.Path] = None,
        probe_only: bool = False,
    ) -> pathlib.Path:
        if not importlib.util.find_spec("manim"):
            raise RuntimeError(
                "Manim Community is not yet installed (skipped automatically to avoid unapproved large downloads).\n"
                "Python 3.14 is officially supported since v0.19.2.\n"
                "Install manually when ready:\n  pip install \"manim>=0.19.2\""
            )

        tmpl = pathlib.Path(spec.extra.get("manim_script", str(TEMPLATES_DIR / "stats_chart.py")))
        scene_cls = spec.extra.get("manim_scene", "StatsChartScene")
        out_mp4 = pathlib.Path(spec.output_mp4)
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        quality = "-ql" if probe_only else "-qh"
        cmd = [
            "manim", quality, str(tmpl), scene_cls,
            "--fps", str(spec.render.fps),
            "-o", str(out_mp4.name),
            "--media_dir", str(pathlib.Path(spec.work_dir) / "manim_media"),
        ]
        subprocess.run(cmd, check=True)
        return out_mp4
