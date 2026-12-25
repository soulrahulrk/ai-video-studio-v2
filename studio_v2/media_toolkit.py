"""Upgrade 3 — AI Media Generation Toolkit (6GB VRAM Sequential Strategy & Local Model Registry)."""

from __future__ import annotations

import gc
import pathlib
from typing import Any, Dict, List

LOCAL_MODELS = {
    "depth_onnx": pathlib.Path(r"c:\Users\rahul\Videos\gta\Vada\depth.onnx"),
    "rife_v426": pathlib.Path(r"c:\Users\rahul\Videos\gta\DostiStudio\motion4\rife426.pth"),
    "sr_esrgan_lite": pathlib.Path(r"c:\Users\rahul\Videos\gta\DostiStudio\neural\sr.pth"),
    "ltx_video": pathlib.Path(r"c:\Users\rahul\Videos\gta\DostiStudio\motion4\ltx.safetensors"),
    "t5_gguf": pathlib.Path(r"c:\Users\rahul\Videos\gta\DostiStudio\motion4\t5.gguf"),
    "face_task": pathlib.Path(r"c:\Users\rahul\Videos\gta\DostiStudio\face.task"),
}

TOOLKIT_CATALOG: List[Dict[str, Any]] = [
    {
        "tool": "Depth Anything / Vada depth.onnx",
        "local_path": str(LOCAL_MODELS["depth_onnx"]),
        "installed": LOCAL_MODELS["depth_onnx"].exists(),
        "vram_gb": 0.0,
        "ram_mode": "CPUExecutionProvider (0.24s cached / 0.86s cold)",
        "license": "Depth Anything V2 Small = Apache 2.0 (Base/Large = CC-BY-NC-4.0!)",
        "status": "ACTIVE — used in Haryana Kisan V2 & Edu Demo",
    },
    {
        "tool": "RIFE v4.26 Frame Interpolation",
        "local_path": str(LOCAL_MODELS["rife_v426"]),
        "installed": LOCAL_MODELS["rife_v426"].exists(),
        "vram_gb": 1.2,
        "ram_mode": "Sequential GPU (unload before next stage)",
        "license": "MIT",
        "status": "WEIGHTS ON DISK (23.5 MB) — use inside PyTorch venv",
    },
    {
        "tool": "Real-ESRGAN / Local sr.pth Upscaler",
        "local_path": str(LOCAL_MODELS["sr_esrgan_lite"]),
        "installed": LOCAL_MODELS["sr_esrgan_lite"].exists(),
        "vram_gb": 1.5,
        "ram_mode": "Tiled 512px GPU/CPU offload",
        "license": "BSD-3-Clause",
        "status": "WEIGHTS ON DISK (4.7 MB)",
    },
    {
        "tool": "LTX-Video + T5 GGUF",
        "local_path": str(LOCAL_MODELS["ltx_video"]),
        "installed": LOCAL_MODELS["ltx_video"].exists(),
        "vram_gb": 5.8,
        "ram_mode": "Tight on 6GB VRAM — requires sequential CPU offload",
        "license": "Open Weights (check Lightricks terms)",
        "status": "WEIGHTS ON DISK (6.4 GB combined)",
    },
    {
        "tool": "FramePack (lllyasviel)",
        "local_path": None,
        "installed": False,
        "vram_gb": 6.0,
        "ram_mode": "6GB min VRAM, 32GB+ RAM strongly recommended (host has 15.3 GB!)",
        "license": "Apache-2.0",
        "status": "EVALUATED — skip local download (RAM bottleneck + ~30GB weights); use Colab L4/A100",
    },
    {
        "tool": "SAM 2 (Tiny/Small)",
        "local_path": None,
        "installed": False,
        "vram_gb": 6.0,
        "ram_mode": "Tiny/Small fits 6–8 GB VRAM sequentially",
        "license": "Apache-2.0",
        "status": "EVALUATED — opt-in install inside PyTorch venv",
    },
    {
        "tool": "Faster Whisper (INT8)",
        "local_path": r"C:\Users\rahul\.venvs\video_edit\Scripts\python.exe",
        "installed": pathlib.Path(r"C:\Users\rahul\.venvs\video_edit\Scripts\python.exe").exists(),
        "vram_gb": 2.9,
        "ram_mode": "INT8 CTranslate2 (~2.9–3 GB VRAM for large-v3, <1 GB small)",
        "license": "MIT",
        "status": "ACTIVE — verified installed in C:\\Users\\rahul\\.venvs\\video_edit (with torch + whisper + cv2 + onnxruntime)",
    },
    {
        "tool": "ComfyUI + SDXL Lightning / Quantized Image Gen",
        "local_path": None,
        "installed": False,
        "vram_gb": 5.5,
        "ram_mode": "FP8/GGUF quantized + --lowvram sequential offload",
        "license": "GPL-3.0 (ComfyUI)",
        "status": "EVALUATED — opt-in install (requires user approval for multi-GB checkpoints)",
    },
]


def sequential_cleanup() -> None:
    """Release Python & optional CUDA memory between sequential model stages on 6GB VRAM."""
    gc.collect()
    try:
        import torch  # type: ignore
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def get_toolkit_report() -> Dict[str, Any]:
    return {
        "target_gpu": "RTX 3050 6GB Laptop GPU",
        "strategy": "Sequential model loading + CPU offload (depth.onnx) + cached outputs",
        "models_found_on_disk": sum(1 for p in LOCAL_MODELS.values() if p.exists()),
        "tools": TOOLKIT_CATALOG,
    }
