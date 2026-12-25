# AGENTS.md — AI Video Studio V2 Guide

Permanent instructions for future AI agents working in `c:\Users\rahul\Videos\gta`.

## Do NOT Rebuild — Reuse `studio_v2/`
The workspace already contains a permanent, zero-paid-API (`₹0`) modular video studio at `c:\Users\rahul\Videos\gta\studio_v2\`.

### Hardware & Constraints
- **GPU:** NVIDIA RTX 3050 Laptop (**6 GB VRAM**), Driver `621.40`
- **CPU / RAM:** AMD Ryzen 5 6600H (6C/12T), `15.3 GB` RAM
- **Disk:** `C:` (~`85+ GB` free)
- **Encoders:** FFmpeg `9.1` with **`h264_nvenc`**, `hevc_nvenc`, `av1_nvenc`
- **Python:** `3.14.11` default; PyQt6 `6.12.1` bundled in `DostiStudio\lib` (use PyQt6 `QPainter` for flawless Devanagari/Hindi shaping — NOT `skia-python drawString`)
- **Existing AI Models (do NOT redownload):**
  - `Vada\depth.onnx` (26 MB, CPU monocular depth — **0.24s cached / 0.86s cold**, 0 VRAM)
  - `DostiStudio\motion4\rife426.pth` (23.5 MB), `ltx.safetensors` (4.26 GB), `t5.gguf` (2.19 GB)
  - `DostiStudio\neural\sr.pth` (4.7 MB) + LivePortrait weights
  - `C:\Users\rahul\.venvs\video_edit\Scripts\python.exe` already has **`torch` + `faster_whisper` + `whisper` + `cv2` + `onnxruntime` + `scipy`**
- **Blender 4.5.9 LTS:** `neon-pulse-3d\blender\blender-4.5.9-windows-x64\blender.exe` (`BLENDER_EEVEE_NEXT`)
- **Three.js `0.187.0`:** already in root `node_modules\three`

### Core Modules
| Module | Purpose |
|---|---|
| `studio_v2/schema.py` | Unified `ProjectSpec` JSON schema |
| `studio_v2/animations.py` | **56 reusable animation components** (`ANIMATIONS` dict, 11 categories) |
| `studio_v2/depth.py` | Cached `Vada/depth.onnx` + `cv2.remap` 2.5D parallax |
| `studio_v2/audio.py` | `edge-tts` VO + procedural scores (`indian_doc`, `edu_calm`, etc.) + sidechain ducking |
| `studio_v2/asset_library.py` | SQLite + semantic cosine search + SHA-256/dHash dedup + quality/license tracking |
| `studio_v2/media_toolkit.py` | 6GB VRAM sequential toolkit registry + `sequential_cleanup()` |
| `studio_v2/timeline.py` | JSON multitrack timeline + `fast`/`balanced`/`cinema` modes + selective scene regen |
| `studio_v2/director.py` | End-to-end AI Director + checkpoint resume (`studio_v2/state/progress.json`) |
| `studio_v2/engines/` | 7 engines (`reel`, `pyqt6`, `remotion`, `manim`, `blender`, `threejs`, `motion_canvas`) + `router.py` |
| `studio_v2/reel.py` | **V2.1** one-command reel: TTS → auto-timed plan → [local AI clips] → music/ducking/−14 LUFS → render → QC |
| `studio_v2/qc.py` | `ffprobe` + `ebur128` loudness + V1-vs-V2 side-by-side contact sheets |

### V2.1 Reel Pipeline (default for new AI videos)
Shot-based, full-bleed reels: `studio_v2/reel.py`, `reel_plan.py`, `tts.py`, `ai_video.py`, `engines/reel_engine.py`, `workers/`. Full field reference: `studio_v2/README.md`.
```powershell
python -m studio_v2.cli scaffold --name "Topic" --source script.txt --media "c:/path/media" --spec-out "studio_v2/projects/topic/spec.json" --output-mp4 "c:/Users/rahul/Videos/gta/Topic.mp4"
python -m studio_v2.cli reel "studio_v2/projects/topic/spec.json" --probe     # contact sheet: ALWAYS look at it before a full render
python -m studio_v2.cli reel "studio_v2/projects/topic/spec.json" [--gen-ai] [--mode fast|balanced|cinema]
```
- Write the spec yourself as an agent: one shot per narration beat; never hand-place timestamps (narration drives timing).
- Narration: Hindi → Kokoro offline (`~/.venvs/kokoro`, voices `hm_omega`, `hf_alpha`, `hf_beta`, `DostiStudio/hm_psi.pt`). English → edge-tts (online; Hindi edge voices were refusing connections on 2026-12-24) with Windows SAPI as offline fallback. Kokoro English is NOT available (misaki needs a spaCy model that isn't installed).
- Local AI motion: add `"ai": {"prompt": "<detailed English scene + motion description>"}` to a shot with an image, run with `--gen-ai`. LTX distilled 2B in `~/.venvs/indicf5`, peak 3.9 GB VRAM, ~25 s per 4 s clip + ~3 min one-time T5 encode per new prompt (cached in `ai_clips/_cache`). Do not run two GPU jobs at once.
- No local text-to-image model exists. Stills must come from the user, the asset library, or LTX `t2v` (lower quality). Ask before adding any online image service or downloading image models.
- Shots without media render narration as big centred text; don't give them `center`/`stat`/`quote` titles (planner warns).
- Caption timing is calibrated per backend (`tts.TIMING_SHIFT`; Kokoro −75 ms, measured with faster-whisper). Cache stores raw spoken-word times; display/caption text edits never re-synthesize voice.
- Outputs reach about −14 LUFS (two-pass loudnorm). Check `plan.json` warnings, `qc_report.json` and `qc_contact_sheet.jpg` after every render.

### Single-Prompt Video Workflow (V2.0 card-board engine)
```powershell
# 1. Check system health
python -m studio_v2.cli doctor

# 2. Ingest prompt / PDF / notes / CSV / images -> ProjectSpec JSON
python -m studio_v2.cli ingest --name "Topic" --work-dir "c:/Users/rahul/Videos/gta/studio_v2/projects/my_proj" --output-mp4 "c:/Users/rahul/Videos/gta/My_Video.mp4" --spec-out "c:/Users/rahul/Videos/gta/studio_v2/projects/my_proj/spec.json" --source "notes.pdf"

# 3. Quick visual probe
python -m studio_v2.cli render "studio_v2/projects/my_proj/spec.json" --probe

# 4. Full render (audio + 2.5D depth + h264_nvenc)
python -m studio_v2.cli render "studio_v2/projects/my_proj/spec.json"
```

### Non-Destructive Rules
- Never overwrite `Haryana_Kisan_Diwas_2026.mp4` or delete existing models in `DostiStudio\` / `Vada\`.
- `studio_v2/workers/ltx_worker.py` reads `DostiStudio\motion4` weights and packages; never write into that folder.
- Always check `studio_v2/state/progress.json` when resuming interrupted jobs.
- Ask user approval before multi-GB downloads (FramePack ~30GB, ComfyUI checkpoints).
