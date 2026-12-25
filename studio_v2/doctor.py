"""System, GPU, Python 3.14, Node, FFmpeg, Engine, and License Auditor."""

from __future__ import annotations

import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys
from typing import Any, Dict

from .config import PATHS, get_credentials_status
from .providers import list_providers

PYQT_LIB = PATHS.pyqt_lib_dir
DEPTH_MODEL = PATHS.depth_model
CHROME_EXE = PATHS.chrome_exe
REMOTION_APP = PATHS.remotion_app


def _run_cmd(cmd: list[str]) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        return (r.stdout or r.stderr).strip()
    except Exception as e:
        return f"ERROR: {e}"


def run_doctor() -> Dict[str, Any]:
    if PYQT_LIB is not None and str(PYQT_LIB) not in sys.path and PYQT_LIB.exists():
        sys.path.insert(0, str(PYQT_LIB))

    pkgs = [
        "numpy", "scipy", "PIL", "edge_tts", "cv2", "onnxruntime",
        "pypdf", "yaml", "skia", "playwright", "requests", "manim",
    ]
    pkg_status = {p: bool(importlib.util.find_spec(p)) for p in pkgs}

    pyqt_info = "missing"
    try:
        import PyQt6.QtCore as qc
        pyqt_info = f"PyQt6 {qc.PYQT_VERSION_STR} / Qt {qc.QT_VERSION_STR}"
    except Exception as e:
        pyqt_info = f"error: {e}"

    ort_info = "missing"
    if pkg_status["onnxruntime"]:
        import onnxruntime as ort
        ort_info = f"onnxruntime {ort.__version__} ({', '.join(ort.get_available_providers())})"

    gpu_info = _run_cmd([
        "nvidia-smi",
        "--query-gpu=name,driver_version,memory.total,memory.free",
        "--format=csv,noheader",
    ])
    ff_enc = _run_cmd(["ffmpeg", "-hide_banner", "-encoders"])
    nvenc = [e for e in ("h264_nvenc", "hevc_nvenc", "av1_nvenc") if e in ff_enc]

    disk = shutil.disk_usage(PATHS.repo_root)
    npm_bin = shutil.which("npm") or "npm.cmd"
    report = {
        "python": sys.version.split()[0],
        "python_exe": sys.executable,
        "node": _run_cmd(["node", "--version"]),
        "npm": _run_cmd([npm_bin, "--version"]),
        "gpu": gpu_info,
        "disk_free_gb": round(disk.free / (1024 ** 3), 1),
        "ffmpeg_nvenc": nvenc,
        "chrome_available": bool(CHROME_EXE and CHROME_EXE.exists()),
        "depth_onnx_mb": round(DEPTH_MODEL.stat().st_size / (1024 ** 2), 1) if DEPTH_MODEL.exists() else None,
        "credentials_configured": get_credentials_status(),
        "providers": list_providers(),
        "packages": pkg_status,
        "engines": {
            "pyqt6": {
                "ready": pyqt_info.startswith("PyQt6"),
                "detail": pyqt_info,
                "license": "GPL v3 / Commercial (Riverbank Computing) — rendered MP4 outputs are unrestricted",
            },
            "remotion": {
                "ready": (REMOTION_APP / "package.json").exists(),
                "node_modules_installed": (REMOTION_APP / "node_modules").exists(),
                "detail": str(REMOTION_APP),
                "license": "Free for individuals & companies <=3 employees; paid Company License for 4+",
            },
            "manim": {
                "ready": pkg_status["manim"],
                "detail": "Python 3.14 supported in Manim v0.19.2+" if not pkg_status["manim"] else "installed",
                "license": "MIT License",
            },
        },
        "ort": ort_info,
    }
    # V2.1 reel pipeline readiness
    try:
        from .ai_video import ai_ready
        from .tts import KOKORO_PY, KOKORO_VOICES
        voices = sorted(v.stem for v in KOKORO_VOICES.glob("*.pt")) if KOKORO_VOICES else []
        report["engines"]["reel"] = {
            "ready": report["engines"]["pyqt6"]["ready"],
            "tts_kokoro_offline": KOKORO_PY.exists() and bool(voices),
            "kokoro_voices": voices,
            "tts_edge_online": pkg_status["edge_tts"],
            "local_ai_video_ltx": ai_ready(),
            "detail": "python -m studio_v2.cli reel <spec.json> [--probe] [--gen-ai]",
        }
    except Exception as e:  # never let a diagnostics probe crash the doctor
        report["engines"]["reel"] = {"ready": False, "detail": f"error: {e}"}
    return report


def print_doctor_report(report: Dict[str, Any]) -> None:
    print(json.dumps(report, indent=2, ensure_ascii=False))
