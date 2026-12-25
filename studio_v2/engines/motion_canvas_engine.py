"""Engine F — Motion Canvas Adapter (MIT License; editor-driven export; use Revideo for headless CLI)."""

from __future__ import annotations

import pathlib
from typing import Any, Dict, Optional

from ..schema import ProjectSpec
from .base import BaseEngine

MC_DIR = pathlib.Path(r"c:\Users\rahul\Videos\gta\studio_v2\motion_canvas_app")


class MotionCanvasEngine(BaseEngine):
    name = "motion_canvas"

    def capabilities(self) -> Dict[str, Any]:
        return {
            "engine": "motion_canvas",
            "installed": (MC_DIR / "node_modules").exists(),
            "app_dir": str(MC_DIR),
            "license": "MIT License (free for commercial use)",
            "headless_note": "Motion Canvas natively exports via Vite browser editor; use Revideo or Remotion/PyQt6 for pure headless CLI.",
            "best_for": ["Vector explainer diagrams", "Signal/flow choreography", "Algorithm walkthroughs"],
        }

    def render(self, spec: ProjectSpec, audio_wav: Optional[pathlib.Path] = None, probe_only: bool = False) -> pathlib.Path:
        raise RuntimeError(
            f"Motion Canvas is an editor-driven Vite engine ({MC_DIR}).\n"
            "Scene template is ready at motion_canvas_app/scene.ts; use 'pyqt6' or 'remotion' for automated headless CLI renders."
        )
