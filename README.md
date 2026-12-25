# AI Video Studio V2

Modular, zero-paid-API (`₹0`) code-driven AI video production studio built for **Windows + RTX 3050 6 GB** paired with **free Google Colab Tesla T4 (15 GB VRAM)** workflows for open-weight image/video generation.

> **Code & methods only** — no generated videos, images, frames, audio files, or model weights are stored in this repository.

---

## Key Components

### 1. Core Framework (`studio_v2/` + root setup)
| Module | Purpose |
|---|---|
| `config.py` / `.env.example` | Portable OS-agnostic paths & optional BYO-AI credential loader |
| `providers.py` | Pluggable voice, image & video providers (free defaults + OpenAI, Gemini, ElevenLabs, fal.ai, Replicate, Pexels, Pixabay, HF, Colab) |
| `quickstart.py` / `setup.ps1` / `setup.sh` | 1-command setup & zero-credential demo video generator |
| `schema.py` | Unified JSON `ProjectSpec` schema (cards, camera, maps, routes, stats, audio, HUD, render settings) |
| `animations.py` | **56 reusable animation components** across 11 categories (cameras, transitions, kinetic typography, particles, lighting, 2.5D parallax, motion blur, charts, maps, diagrams, color grading) |
| `depth.py` | Cached monocular depth inference (`depth.onnx`, CPU `0 VRAM`) + real-time `cv2.remap` 2.5D parallax |
| `audio.py` / `tts.py` | Voice pipelines (**Kokoro-82M** offline Hindi, **edge-tts** multilingual) + procedural Indian & documentary scores (`tanpura`, Raag Bhupali `bansuri`, ambience, sidechain ducking) |
| `ai_video.py` / `workers/` | Local & worker adapters (`kokoro_worker.py`, `ltx_worker.py`) |
| `asset_library.py` | SQLite searchable local asset library with cosine semantic search, SHA-256 + dHash dedup, quality & license tracking |
| `media_toolkit.py` | 6 GB VRAM sequential model registry + memory cleanup helpers |
| `timeline.py` / `director.py` | Universal multitrack JSON timeline (`fast` / `balanced` / `cinema` modes), selective scene regen, end-to-end AI Director |
| `reel.py` / `reel_plan.py` | V2.1 shot-based full-bleed reel pipeline (narration-driven timing, auto-QC) |
| `qc.py` | `ffprobe` + EBU R128 loudness (`ebur128`) + side-by-side comparison sheets |
| `doctor.py` / `ingest.py` / `cli.py` | System/license auditor, universal ingest (prompt, PDF, TXT/MD, CSV, YAML/JSON, images), unified CLI |

### 2. Multi-Engine Rendering Adapters (`studio_v2/engines/`)
- **PyQt6 (`pyqt6_engine.py`, `reel_engine.py`)** — Native DirectWrite/HarfBuzz Devanagari/Hindi shaping, maps, 2.5D parallax, direct `BGRA` pipe into FFmpeg `h264_nvenc`
- **Blender 4.5.9 LTS (`blender_engine.py` + `blender_templates/`)** — Headless `BLENDER_EEVEE_NEXT` 3D rendering
- **Three.js (`threejs_engine.py` + `threejs_templates/`)** — Local HTTP WebGL stage rendered via Playwright + Chrome
- **Remotion (`remotion_engine.py` + `remotion_app/`)** — Reusable React/TypeScript kinetic type & infographic templates
- **Manim Community (`manim_engine.py` + `manim_templates/`)** — Mathematical & chart explainer scenes (MIT, Python 3.14 supported in `v0.19.2+`)
- **Motion Canvas (`motion_canvas_engine.py` + `motion_canvas_app/`)** — Vector choreography template
- **Auto-Router (`router.py`)** — Picks the optimal engine per scene type

### 3. Hybrid Google Colab T4 Scripts (`scripts/` + `Colab_AI_Video_Studio_V2.ipynb`)
Designed for **free-tier Tesla T4 (14.56 GB VRAM / 12.7 GB system RAM)** via `google-colab-cli`:
- `scripts/colab_gpu_test.py` — GPU, RAM, disk & PyTorch CUDA smoke test
- `scripts/colab_gen_images.py` — **`SG161222/RealVisXL_V5.0`** photorealistic 9:16 image generation (`fp16`)
- `scripts/colab_ltx_lowram.py` — **2-phase low-RAM `Lightricks/LTX-Video` I2V** recipe: encodes T5 prompt embeddings first → frees T5 RAM → runs LTX transformer + VAE directly on CUDA (`4.73 GB` VRAM, zero CPU RAM OOM!)
- `scripts/colab_mimic_full.py` — **`Tencent/MimicMotion` v1.1** pose-driven character animation with PyTorch 2.14 compatibility patches (`imageio` video writer + `safe_globals(list)`)
- `scripts/build_kisan_*.py`, `scripts/gen_kisan_*.py`, `scripts/gen_haryana_audio.py`, `scripts/prep_india_map.py`, `scripts/verify_v2_and_edu.py` — Complete reproducible generation methods across V1–V4 and the educational demo

---

## Quickstart (Any User — Windows / macOS / Linux)

### 1. Clone & Install (1 command)
```powershell
git clone https://github.com/soulrahulrk/ai-video-studio-v2.git
cd ai-video-studio-v2

# Windows:
.\setup.ps1

# macOS / Linux:
bash setup.sh
```

### 2. Run Completely Free (Zero API Keys!)
```powershell
.venv\Scripts\python.exe quickstart.py
# Or customize:
.venv\Scripts\python.exe quickstart.py --title "My Topic" --lines "Hook line." "Key fact." "Call to action." --mode balanced --out my_video.mp4
```

### 3. Optional: Bring Your Own AI Credentials (`.env`)
Copy `.env.example` → `.env` and fill **only** the keys you want (leave everything blank for free local mode):
- `OPENAI_API_KEY` — OpenAI TTS / images / scripts
- `GEMINI_API_KEY` — Google Gemini scripts / images
- `ELEVENLABS_API_KEY` — ElevenLabs voiceovers
- `FAL_KEY` / `REPLICATE_API_TOKEN` — Cloud image & video generation
- `PEXELS_API_KEY` / `PIXABAY_API_KEY` — Free-tier stock photo search
- `HF_TOKEN` — Gated Hugging Face models (`indic-parler-tts`, `FLUX`, etc.)

Run `python -m studio_v2.cli doctor` to see every ready local engine, BYO-AI provider, and boolean credential check (secrets are never printed).

### Local Studio V2 CLI
```powershell
python -m studio_v2.cli doctor
python -m studio_v2.cli ingest --name "Topic" --work-dir "./work" --output-mp4 "./out.mp4" --spec-out "./spec.json" --source "notes.pdf"
python -m studio_v2.cli render "./spec.json" --probe
python -m studio_v2.cli render "./spec.json"
```

### Remote Free Colab T4 (`google-colab-cli`)
```powershell
uv tool install google-colab-cli
colab sessions
colab run --gpu T4 scripts/colab_gpu_test.py
```

### Documentation
- [AGENTS.md](AGENTS.md) — Permanent guide for AI agents reusing this studio
- [COLAB_GUIDE.md](COLAB_GUIDE.md) — Model recommendations by VRAM tier (T4 15 GB / L4 24 GB / A100 80 GB)
- [studio_v2/README.md](studio_v2/README.md) — Detailed CLI & engine reference
- [WORKFLOW_GUIDE.md](WORKFLOW_GUIDE.md) & [STYLE_BIBLE.md](STYLE_BIBLE.md) — Production standards

---

## Requirements (Not Bundled)
- Python 3.11–3.14, FFmpeg (with `h264_nvenc` recommended), `numpy`, `scipy`, `pillow`, `opencv-python`, `onnxruntime`, `edge-tts`, `pypdf`, `pyyaml`, PyQt6 (for Indic/Devanagari shaping)
- Optional local/cloud engines: `kokoro`, `torch`, `diffusers`, `transformers`, Blender 4.5+, Node.js + Three.js / Remotion, Manim `>=0.19.2`
