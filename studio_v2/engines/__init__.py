"""Studio V2.0 Rendering Engine Registry (7 Engines + Auto-Router)."""

from .base import BaseEngine
from .blender_engine import BlenderEngine
from .manim_engine import ManimEngine
from .motion_canvas_engine import MotionCanvasEngine
from .pyqt6_engine import PyQt6Engine
from .reel_engine import ReelEngine
from .remotion_engine import RemotionEngine
from .router import select_engine
from .threejs_engine import ThreeJSEngine

ENGINES = {
    "pyqt6": PyQt6Engine,
    "remotion": RemotionEngine,
    "manim": ManimEngine,
    "blender": BlenderEngine,
    "threejs": ThreeJSEngine,
    "motion_canvas": MotionCanvasEngine,
    "reel": ReelEngine,
}


def get_engine(name: str) -> BaseEngine:
    key = name.lower().strip()
    if key not in ENGINES:
        raise ValueError(f"Unknown engine '{name}'. Available: {', '.join(ENGINES)}")
    return ENGINES[key]()
