# Google Colab Guide — AI Video Studio V2 (16 GB T4 vs L4/A100)

## Should You Use Google Colab for AI Video?
**YES — specifically for true live-action AI Image-to-Video (I2V) & Text-to-Video (T2V).**
Your local **RTX 3050 6 GB laptop** is awesome and ultra-fast for:
- Rendering finished videos (**59.7s** for 900 full-bleed `1080×1920` frames via PyQt6 + `h264_nvenc`)
- Flawless Hindi/Devanagari shaping (Windows DirectWrite/HarfBuzz)
- Audio (`edge-tts` + procedural Indian scores + sidechain ducking)
- CPU monocular depth (`Vada/depth.onnx`, `0.24s` cached)

Google Colab's **free Tesla T4 (~15 GB usable VRAM, ~12.7 GB system RAM)** unlocks real **AI diffusion video generation** that cannot fit comfortably in 6 GB VRAM locally — **as long as you pick the right model and offload properly**.

## Best Open-Weight Models by GPU Tier (₹0 / Free Tier First)

| GPU Tier | Best Video Model(s) | Mode | Safe Settings | Notes |
|---|---|---|---|---|
| **Colab Free T4 (15 GB VRAM)** | **LTX-Video** (`fp16` + CPU offload) | I2V / T2V | `512×768` or `768×512`, `49–81` frames (`2–3.5s`) | Fastest & most stable on T4; animates your Haryana photos cleanly |
| **Colab Free T4 (15 GB VRAM)** | **Wan 2.1 T2V 1.3B** (`fp16` + CPU offload) | T2V | `480×832` (9:16), `49–81` frames | Very fast, zero OOM on T4; great for B-roll / hook clips |
| **Colab Free T4 (15 GB VRAM)** | **Wan 2.1 / 2.2 5B GGUF (Q4/Q6)** via ComfyUI / `Wan2GP` | I2V / T2V | `480p`/`540p`, `3–5s` | Best motion quality on free T4 if using ComfyUI low-VRAM offloading |
| **Colab Pro L4 (24 GB VRAM)** | **FramePack** (Apache 2.0) / **LTX-Video 13B** | Long I2V | Up to `1 min` @ `30 fps` | Ideal if you ever upgrade to Colab Pro (~$10/mo) |
| **Colab Pro A100 (40/80 GB)** | **Wan 2.2 14B** | Cinematic I2V/T2V | `720p`+, `5s+` | Top open-weight cinema quality |

> **Important T4 limits:** Free T4 lacks native `bf16`/`fp8` tensor cores, so stick to `fp16` (or GGUF quants), generate `3–5s` clips at `480p–540p`, enable `enable_model_cpu_offload()` + `vae.enable_tiling()`, and **always save outputs to Google Drive** because free Colab sessions disconnect unpredictably.

## Recommended Hybrid Workflow (Best Quality, ₹0 Cost)
1. **Generate raw 3–5s live-motion clips in Colab** (`Colab_AI_Video_Studio_V2.ipynb`) using your Haryana photos (`wheat_hands.jpg`, `sarson_dawn.jpg`, `sunset_finale.jpg`) + a T2V macro steaming-roti hook clip.
2. **Download the 4–5 MP4 clips** from Google Drive back into `haryana-kisan/clips/`.
3. **Finish locally in ~60 seconds on your RTX 3050** — Studio V2 stitches them, upscales (`1080×1920`), adds crisp DirectWrite/HarfBuzz Hindi subtitles, India/Haryana map act, and your `48 kHz` *bansuri/tanpura* master soundtrack!
