"""Portable configuration loader for AI Video Studio V2.

Reads optional `.env` and environment variables so ANY user can run the studio
on Windows, macOS, or Linux without editing hardcoded paths.
"""

from __future__ import annotations

import os
import pathlib
import shutil
from dataclasses import dataclass
from typing import Optional

# Repo root = parent directory of studio_v2/
REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load_dotenv(env_path: pathlib.Path) -> None:
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


_load_dotenv(REPO_ROOT / ".env")


def _env_path(key: str, default: Optional[pathlib.Path] = None) -> Optional[pathlib.Path]:
    val = os.getenv(key, "").strip()
    if val:
        return pathlib.Path(val).expanduser().resolve()
    return default


def _find_chrome() -> Optional[pathlib.Path]:
    p = _env_path("CHROME_EXE")
    if p and p.exists():
        return p
    for cand in [
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]:
        if cand and pathlib.Path(cand).exists():
            return pathlib.Path(cand)
    return None


def _find_blender() -> Optional[pathlib.Path]:
    p = _env_path("BLENDER_EXE")
    if p and p.exists():
        return p
    found = shutil.which("blender")
    return pathlib.Path(found) if found else None


@dataclass(frozen=True)
class StudioPaths:
    repo_root: pathlib.Path = REPO_ROOT
    studio_dir: pathlib.Path = REPO_ROOT / "studio_v2"
    projects_dir: pathlib.Path = _env_path("STUDIO_PROJECTS_DIR", REPO_ROOT / "studio_v2" / "projects") or (REPO_ROOT / "studio_v2" / "projects")
    state_file: pathlib.Path = _env_path("STUDIO_STATE_FILE", REPO_ROOT / "studio_v2" / "state" / "progress.json") or (REPO_ROOT / "studio_v2" / "state" / "progress.json")
    asset_db: pathlib.Path = _env_path("STUDIO_ASSET_DB", REPO_ROOT / "studio_v2" / "assets_library.db") or (REPO_ROOT / "studio_v2" / "assets_library.db")
    depth_model: pathlib.Path = _env_path("DEPTH_MODEL_PATH", REPO_ROOT / "models" / "depth.onnx") or (REPO_ROOT / "models" / "depth.onnx")
    pyqt_lib_dir: Optional[pathlib.Path] = _env_path("PYQT_LIB_DIR")
    blender_exe: Optional[pathlib.Path] = _find_blender()
    chrome_exe: Optional[pathlib.Path] = _find_chrome()
    kokoro_python: Optional[pathlib.Path] = _env_path("KOKORO_PYTHON")
    video_edit_python: Optional[pathlib.Path] = _env_path("VIDEO_EDIT_PYTHON")
    remotion_app: pathlib.Path = REPO_ROOT / "studio_v2" / "remotion_app"
    manim_templates: pathlib.Path = REPO_ROOT / "studio_v2" / "manim_templates"
    blender_templates: pathlib.Path = REPO_ROOT / "studio_v2" / "blender_templates"
    threejs_templates: pathlib.Path = REPO_ROOT / "studio_v2" / "threejs_templates"
    motion_canvas_app: pathlib.Path = REPO_ROOT / "studio_v2" / "motion_canvas_app"


@dataclass(frozen=True)
class CredentialsStatus:
    """Boolean-only credential status (never exposes secret values)."""
    hf_token: bool = bool(os.getenv("HF_TOKEN") or (pathlib.Path.home() / ".cache" / "huggingface" / "token").exists())
    openai_api_key: bool = bool(os.getenv("OPENAI_API_KEY"))
    gemini_api_key: bool = bool(os.getenv("GEMINI_API_KEY"))
    elevenlabs_api_key: bool = bool(os.getenv("ELEVENLABS_API_KEY"))
    fal_key: bool = bool(os.getenv("FAL_KEY"))
    replicate_api_token: bool = bool(os.getenv("REPLICATE_API_TOKEN"))
    pexels_api_key: bool = bool(os.getenv("PEXELS_API_KEY"))
    pixabay_api_key: bool = bool(os.getenv("PIXABAY_API_KEY"))


PATHS = StudioPaths()


def get_credentials_status() -> dict:
    st = CredentialsStatus()
    return {
        "HF_TOKEN": st.hf_token,
        "OPENAI_API_KEY": st.openai_api_key,
        "GEMINI_API_KEY": st.gemini_api_key,
        "ELEVENLABS_API_KEY": st.elevenlabs_api_key,
        "FAL_KEY": st.fal_key,
        "REPLICATE_API_TOKEN": st.replicate_api_token,
        "PEXELS_API_KEY": st.pexels_api_key,
        "PIXABAY_API_KEY": st.pixabay_api_key,
    }


def get_secret(name: str, required: bool = False) -> str:
    val = os.getenv(name, "").strip()
    if required and not val:
        raise RuntimeError(
            f"Missing credential '{name}'. Copy .env.example to .env and set {name}, "
            f"or switch to a free local provider (see README.md)."
        )
    return val
