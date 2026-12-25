"""Pluggable Bring-Your-Own-AI (BYO-AI) Provider Registry.

Works out-of-the-box at Rs. 0 with free local providers (edge-tts, procedural scores,
2.5D depth parallax, PyQt6), AND cleanly lets any user plug in their own API keys
(OpenAI, Gemini, ElevenLabs, fal.ai, Replicate, Pexels, Pixabay, Hugging Face, Colab)
simply by setting values in `.env`.
"""

from __future__ import annotations

import pathlib
import shutil
import requests
from typing import Any, Dict, List

from .config import PATHS, get_credentials_status, get_secret


def list_providers() -> Dict[str, List[Dict[str, Any]]]:
    creds = get_credentials_status()
    return {
        "voice": [
            {"id": "edge_tts", "cost": "free (online)", "ready": True, "requires": None},
            {"id": "kokoro", "cost": "free (local Apache-2.0)", "ready": bool(PATHS.kokoro_python and PATHS.kokoro_python.exists()) or bool(shutil.which("kokoro")), "requires": "pip install kokoro soundfile"},
            {"id": "elevenlabs", "cost": "paid BYO key", "ready": creds["ELEVENLABS_API_KEY"], "requires": "ELEVENLABS_API_KEY"},
            {"id": "openai_tts", "cost": "paid BYO key", "ready": creds["OPENAI_API_KEY"], "requires": "OPENAI_API_KEY"},
        ],
        "images": [
            {"id": "local_or_procedural", "cost": "free (offline)", "ready": True, "requires": None},
            {"id": "colab_realvisxl", "cost": "free (Colab T4)", "ready": bool(shutil.which("colab")), "requires": "google-colab-cli login"},
            {"id": "pexels", "cost": "free API key", "ready": creds["PEXELS_API_KEY"], "requires": "PEXELS_API_KEY"},
            {"id": "pixabay", "cost": "free API key", "ready": creds["PIXABAY_API_KEY"], "requires": "PIXABAY_API_KEY"},
            {"id": "openai_image", "cost": "paid BYO key", "ready": creds["OPENAI_API_KEY"], "requires": "OPENAI_API_KEY"},
            {"id": "gemini_image", "cost": "BYO key", "ready": creds["GEMINI_API_KEY"], "requires": "GEMINI_API_KEY"},
            {"id": "fal", "cost": "paid BYO key", "ready": creds["FAL_KEY"], "requires": "FAL_KEY"},
            {"id": "replicate", "cost": "paid BYO key", "ready": creds["REPLICATE_API_TOKEN"], "requires": "REPLICATE_API_TOKEN"},
        ],
        "video": [
            {"id": "depth_25d", "cost": "free (local CPU)", "ready": PATHS.depth_model.exists(), "requires": "models/depth.onnx (optional — auto-falls back to smooth pan/zoom)"},
            {"id": "colab_ltx_video", "cost": "free (Colab T4)", "ready": bool(shutil.which("colab")), "requires": "google-colab-cli + scripts/colab_ltx_lowram.py"},
            {"id": "fal_video", "cost": "paid BYO key", "ready": creds["FAL_KEY"], "requires": "FAL_KEY"},
            {"id": "replicate_video", "cost": "paid BYO key", "ready": creds["REPLICATE_API_TOKEN"], "requires": "REPLICATE_API_TOKEN"},
        ],
    }


def synthesize_elevenlabs(text: str, out_mp3: pathlib.Path, voice_id: str = "EXAVITQu4vr4xnSDxMaL", model_id: str = "eleven_multilingual_v2") -> pathlib.Path:
    """BYO-key ElevenLabs TTS helper."""
    key = get_secret("ELEVENLABS_API_KEY", required=True)
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
        headers={"xi-api-key": key, "Content-Type": "application/json"},
        json={"text": text, "model_id": model_id},
        timeout=60,
    )
    r.raise_for_status()
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    out_mp3.write_bytes(r.content)
    return out_mp3


def synthesize_openai_tts(text: str, out_mp3: pathlib.Path, voice: str = "alloy", model: str = "gpt-4o-mini-tts") -> pathlib.Path:
    """BYO-key OpenAI TTS helper."""
    key = get_secret("OPENAI_API_KEY", required=True)
    r = requests.post(
        "https://api.openai.com/v1/audio/speech",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": model, "voice": voice, "input": text},
        timeout=60,
    )
    r.raise_for_status()
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    out_mp3.write_bytes(r.content)
    return out_mp3


def fetch_pexels_photo(query: str, out_jpg: pathlib.Path, orientation: str = "portrait") -> pathlib.Path:
    """BYO-key (free tier) Pexels stock photo fetcher."""
    key = get_secret("PEXELS_API_KEY", required=True)
    r = requests.get(
        "https://api.pexels.com/v1/search",
        headers={"Authorization": key},
        params={"query": query, "per_page": 1, "orientation": orientation},
        timeout=30,
    )
    r.raise_for_status()
    photos = r.json().get("photos", [])
    if not photos:
        raise RuntimeError(f"No Pexels photo found for '{query}'")
    url = photos[0]["src"]["large2x"]
    img = requests.get(url, timeout=60)
    img.raise_for_status()
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    out_jpg.write_bytes(img.content)
    return out_jpg


def fetch_pixabay_photo(query: str, out_jpg: pathlib.Path) -> pathlib.Path:
    """BYO-key (free tier) Pixabay stock photo fetcher."""
    key = get_secret("PIXABAY_API_KEY", required=True)
    r = requests.get(
        "https://pixabay.com/api/",
        params={"key": key, "q": query, "image_type": "photo", "per_page": 3, "safesearch": "true"},
        timeout=30,
    )
    r.raise_for_status()
    hits = r.json().get("hits", [])
    if not hits:
        raise RuntimeError(f"No Pixabay photo found for '{query}'")
    img = requests.get(hits[0]["largeImageURL"], timeout=60)
    img.raise_for_status()
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    out_jpg.write_bytes(img.content)
    return out_jpg
