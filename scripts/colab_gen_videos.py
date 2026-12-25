"""Step 2 on Colab T4: Animate Haryana photos into REAL live-motion MP4 clips using Lightricks/LTX-Video I2V."""

import gc
import os
import time
import torch
from diffusers import LTXImageToVideoPipeline
from diffusers.utils import export_to_video, load_image

OUT = "/content/gen_videos"
os.makedirs(OUT, exist_ok=True)

gc.collect()
torch.cuda.empty_cache()

print("=== Loading Lightricks/LTX-Video on T4 (fp16 + CPU offload + VAE tiling) ===", flush=True)
t0 = time.time()
pipe = LTXImageToVideoPipeline.from_pretrained(
    "Lightricks/LTX-Video",
    torch_dtype=torch.float16,
)
pipe.enable_model_cpu_offload()
pipe.vae.enable_tiling()
print(f"Loaded LTX-Video in {time.time() - t0:.1f}s", flush=True)

SHOTS = [
    (
        "/content/gen_images/roti_hook_gen.jpg",
        "roti_hook_live.mp4",
        73,
        "Slow motion 100mm macro cinema shot, weathered elderly farmer hands gently tearing warm round wheat roti chapati, delicate white steam rising slowly into golden winter morning light, subtle natural hand movement, photorealistic documentary",
        11,
    ),
    (
        "/content/sarson_dawn.jpg",
        "sarson_live.mp4",
        81,
        "Slow cinematic forward camera glide through foggy December yellow mustard fields in rural Haryana India, elderly Indian farmer in white turban and brown wool shawl walking calmly along the dirt bund, cold water pouring continuously out of the brick tubewell with rising white morning steam, gentle breeze swaying yellow mustard blossoms, photorealistic documentary",
        22,
    ),
    (
        "/content/wheat_hands.jpg",
        "wheat_hands_live.mp4",
        73,
        "Slow motion macro cinema shot of weathered Indian farmer hands pouring golden wheat grains continuously into a hammered brass bowl, sunlit dust motes floating through warm golden morning light beams, subtle organic hand movement, ultra-photorealistic documentary",
        33,
    ),
    (
        "/content/sunset_finale.jpg",
        "sunset_live.mp4",
        81,
        "Slow emotional push-in camera behind a dignified Haryanvi farmer in white turban and brown wool shawl standing proudly overlooking golden wheat fields at sunset in rural India, warm evening breeze softly moving his shawl and wheat stalks, golden clouds glowing softly, photorealistic cinema",
        44,
    ),
]

NEG = "blurry, worst quality, distorted, cartoon, warping face, extra fingers, deformed hands, text, watermark, logo, mountains, palm trees, rapid camera shake"

for src, out_name, n_frames, prompt, seed in SHOTS:
    if not os.path.exists(src):
        print(f"SKIP missing {src}", flush=True)
        continue
    ts = time.time()
    img = load_image(src).resize((480, 832))
    frames = pipe(
        image=img,
        prompt=prompt,
        negative_prompt=NEG,
        width=480,
        height=832,
        num_frames=n_frames,
        num_inference_steps=28,
        guidance_scale=3.2,
        generator=torch.Generator("cpu").manual_seed(seed),
    ).frames[0]
    dst = os.path.join(OUT, out_name)
    export_to_video(frames, dst, fps=24)
    print(f"SAVED {dst} ({n_frames}f) in {time.time() - ts:.1f}s", flush=True)

del pipe
gc.collect()
torch.cuda.empty_cache()
print("=== ALL_VIDEOS_DONE ===", flush=True)
