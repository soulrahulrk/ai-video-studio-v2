# AI Video Production Studio V2.1

Permanent, modular, zero-paid-API (`₹0`) code-driven video production framework built on Windows + RTX 3050 6GB + Python 3.14.

## Architecture

```
studio_v2/
├── schema.py            # Unified ProjectSpec JSON schema
├── doctor.py            # Hardware, VRAM, runtime, engine & license auditor
├── ingest.py            # Prompt / TXT / MD / PDF (pypdf) / CSV / JSON / YAML / images -> ProjectSpec
├── depth.py             # Cached Vada/depth.onnx monocular depth + real-time 2.5D cv2.remap parallax
├── audio.py             # edge-tts VO + procedural scores + sidechain ducking + vo_timing.json
├── qc.py                # ffprobe + EBU R128 loudness + V1-vs-V2 side-by-side contact sheets
├── cli.py               # Unified CLI entry point
├── engines/
│   ├── base.py          # Abstract rendering engine contract
│   ├── pyqt6_engine.py  # Engine A: PyQt6 DirectWrite/HarfBuzz + 2.5D depth + GeoJSON + NVENC
│   ├── remotion_engine.py # Engine B: React/TS Remotion adapter (opt-in install)
│   └── manim_engine.py    # Engine C: Manim Community adapter (MIT, Py 3.14 in v0.19.2+)
├── remotion_app/        # Reusable Remotion components (KineticTitle, AnimatedStats, SocialReel)
├── manim_templates/     # Reusable Manim scenes (stats_chart.py, math_explainer.py)
└── projects/            # Project specs, depth caches, probes, and QC reports
```

## V2.1 — AI Reels (shot-based, full-bleed) ⭐ use this for new videos

Write a list of **shots** (image, video clip, or AI-animated still + narration + optional titles).
One command voices it, times every shot to its narration, renders and checks it.

```powershell
# 0. (optional) start from a script + media folder (one paragraph per shot)
python -m studio_v2.cli scaffold --name "My Reel" --source script.txt --media "c:/path/media" `
    --spec-out "studio_v2/projects/my_reel/spec.json" --output-mp4 "c:/Users/rahul/Videos/gta/My_Reel.mp4"

# 1. fast look-check: contact sheet of key frames (~15 s)
python -m studio_v2.cli reel "studio_v2/projects/my_reel/spec.json" --probe

# 2. full render: narration -> auto-timing -> music+ducking -> -14 LUFS -> NVENC -> QC (~2x realtime)
python -m studio_v2.cli reel "studio_v2/projects/my_reel/spec.json"

# 3. with local AI motion (LTX-Video on the RTX 3050) for shots that have an "ai" block
python -m studio_v2.cli reel "studio_v2/projects/my_reel/spec.json" --gen-ai
```

Example: `projects/haryana_kisan_v5/spec.json` → `Haryana_Kisan_Diwas_2026_V5_Reel.mp4`
(7 shots, Hindi Kokoro voice, 1 local AI clip, 28.7 s, rendered in 75 s, −13.7 LUFS).
English example: `projects/edu_reel_test/spec.json` (edge-tts, diagrams with `fit: contain`, title cards).

**Verified 2026-12-24:** full decode clean, no frozen/black stretches; caption-vs-speech timing measured with
faster-whisper: median **36 ms** (Hindi/Kokoro, after calibration) and **43 ms** (English/edge); loudness −13.7 / −13.9 LUFS.
Local i2v and t2v (`projects/_t2v_test`) both generate; Windows SAPI fallback voices English with estimated word timings.

### What happens
| Stage | Module | Notes |
|---|---|---|
| Narration | `tts.py` + `workers/kokoro_worker.py` | `auto`: Hindi → **Kokoro offline** (`hm_omega`), else **edge-tts**; fallbacks kokoro↔edge, Windows SAPI for English offline. Exact **word timings** (Kokoro phoneme durations / edge WordBoundary). Cached per line. |
| Timing | `reel_plan.py` | Shot length = narration + breathing room; transitions overlap; captions never cross a cut. `plan.json` written per project. |
| AI clips | `ai_video.py` + `workers/ltx_worker.py` | LTX-Video 0.9.8 distilled 2B (i2v or t2v), T5-GGUF, sr.pth upscale to 1080×1920. Peak **3.9 GB VRAM**; ~25 s sampling per 4 s clip (+~3 min one-time T5 encode per new prompt, cached). Uses `~/.venvs/indicf5` + `DostiStudio/motion4` weights read-only. |
| Render | `engines/reel_engine.py` | Stills: 2.5D depth camera moves (`depth.onnx`). Video: conform + blend slow-mo + gentle Ken Burns. 7 transitions, LUT grades, karaoke captions in safe zones, titles, badge. |
| Audio | `audio.build_reel_audio` | Procedural score (or `music_file`), whooshes on transitions, sidechain ducking, **two-pass loudnorm to −14 LUFS**. |
| QC | `qc.make_contact_sheet` | `qc_report.json` + `qc_contact_sheet.jpg` from the final MP4. |

### Shot fields (all optional except `id`)
```jsonc
{
  "id": "dawn",
  "source": "path/to/image.jpg | clip.mp4 | \"\" (palette title card)",
  "vo": "narration spoken in this shot",          "vo_display": "caption text if different",
  "motion": "auto|push_in|pull_out|pan_left|pan_right|pan_up|pan_down|drift|static",
  "motion_strength": 1.0, "depth": true, "fit": "cover|contain", "focus": [0.5, 0.4],
  "duration": 0, "min_duration": 2.4,              // 0 = follow narration
  "transition": "crossfade|dip|flash|wipe|zoom_blur|slide|iris|cut", "transition_s": 0.45,
  "speed": 0, "clip_start": 0, "sfx": "impact|whoosh|chime",
  "titles": [{"text": "~14%", "style": "hook|center|lower|stat|quote", "sub": "देश का अन्न", "t_in": 0.3, "count": true}],
  "ai": {"prompt": "detailed English description of the motion", "mode": "i2v|t2v",
         "frames": 97, "seed": 2026, "width": 448, "height": 800}
}
```
Global: `"reel": {"grade": "warm_doc|teal_orange|cool_clean|mono_film|vivid|none", "caption_y": 0.70, ...}`,
`"audio": {"tts": "auto|kokoro|edge|sapi", "kokoro_voice": "hm_omega", "voice": "en-US-AndrewNeural", "music_file": "", "target_lufs": -14}`.

**Layout rules (built in):** captions sit in the lower safe zone (2 balanced lines, page breaks at punctuation);
`hook` titles go in the top zone, `stat`/`quote` upper third, `lower` above the captions; `contain` images
fit between the title and caption zones; media-less shots show narration as big kinetic type, holding the last page until the shot cuts (don't add a
`center` title to them — the planner warns; a `hook` heading or `lower` box is fine). `stat` titles count their
number up; set `"count": false` for years and phone numbers (`1986`, `1915`) so they never show a wrong value. Old card-board specs (`cards`/`camera`) render exactly as before.

## V2.0 Card-Board Engine — Quick Commands

```powershell
# 1. Audit GPU, RAM, Python 3.14, Node, FFmpeg NVENC, engines & licenses
python -m studio_v2.cli doctor

# 2. Ingest a prompt, PDF, TXT, CSV, or image folder into a ProjectSpec JSON
python -m studio_v2.cli ingest --name "My Video" --work-dir "c:/path/work" --output-mp4 "c:/path/out.mp4" --spec-out "c:/path/spec.json" --source "notes.pdf" --images "c:/path/imgs"

# 3. Render quick probe frames (fast visual check)
python -m studio_v2.cli render "studio_v2/projects/haryana_kisan_v2.json" --probe

# 4. Render full video (audio + 2.5D depth + h264_nvenc)
python -m studio_v2.cli render "studio_v2/projects/haryana_kisan_v2.json"

# 5. Inspect MP4 metrics + loudness
python -m studio_v2.cli probe-mp4 "c:/Users/rahul/Videos/gta/Haryana_Kisan_Diwas_2026_V2.mp4"

# 6. Compare two renders side-by-side
python -m studio_v2.cli compare "v1.mp4" "v2.mp4" --sheet "cmp.jpg" --report "cmp.json"
```

## Optional Engine Installations (Manual Opt-In)
To avoid unapproved large downloads, Remotion and Manim dependencies are not auto-installed:
- **Remotion** (free for individuals & companies <=3 employees; Company License for 4+):
  ```powershell
  cd c:\Users\rahul\Videos\gta\studio_v2\remotion_app
  npm install
  ```
- **Manim Community** (MIT License; Python 3.14 supported since v0.19.2):
  ```powershell
  pip install "manim>=0.19.2"
  ```
