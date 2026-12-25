"""Automatic AI Renderer Router — picks the optimal engine per scene type."""

from __future__ import annotations

from typing import Dict

SCENE_TO_ENGINE: Dict[str, str] = {
    "hindi_doc": "pyqt6",
    "ai_reel": "reel",
    "full_bleed": "reel",
    "shorts": "reel",
    "multilingual": "pyqt6",
    "map": "pyqt6",
    "subtitles": "pyqt6",
    "25d_photo": "pyqt6",
    "edu_diagram": "pyqt6",
    "kinetic_type": "remotion",
    "ui_ad": "remotion",
    "product_card": "remotion",
    "math": "manim",
    "equation": "manim",
    "scientific_plot": "manim",
    "3d_cinematic": "blender",
    "volumetric_stage": "blender",
    "3d_webgl": "threejs",
    "shader_fx": "threejs",
    "vector_choreo": "motion_canvas",
}


def select_engine(scene_type: str, allow_fallback: bool = True) -> str:
    eng = SCENE_TO_ENGINE.get(scene_type.lower().strip(), "pyqt6")
    # Graceful headless fallback if optional engines aren't installed locally
    if allow_fallback and eng in ("remotion", "manim", "motion_canvas"):
        return "pyqt6"
    return eng
