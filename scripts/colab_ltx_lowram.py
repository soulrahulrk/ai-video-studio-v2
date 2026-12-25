"""Low-RAM 2-phase LTX-Video I2V for free Colab T4 (12.7 GB RAM / 14.56 GB VRAM)!

Phase 1: Load ONLY T5 text encoder -> encode all 4 prompts -> free T5 RAM completely!
Phase 2: Load ONLY LTX transformer + VAE directly onto CUDA fp16 (~5 GB VRAM) -> render 4 live-motion clips blazingly fast!
"""

import gc
import os
import time
import torch
from diffusers import LTXImageToVideoPipeline
from diffusers.utils import export_to_video, load_image

OUT = "/content/gen_videos"
os.makedirs(OUT, exist_ok=True)

SHOTS = [
    (
        "/content/gen_images/roti_hook_gen.jpg",
        "roti_hook_live.mp4",
        73,
        "Slow motion macro cinema shot, weathered elderly farmer hands gently tearing warm round wheat roti chapati, delicate white steam rising slowly into golden winter morning light, subtle natural hand movement, photorealistic documentary",
        11,
    ),
    (
        "/content/sarson_dawn.jpg",
        "sarson_live.mp4",
        81,
        "Slow cinematic forward camera glide through foggy December yellow mustard fields in rural Haryana India, elderly Indian farmer in white turban and brown wool shawl walking calmly along the dirt path, cold water pouring continuously from the brick tubewell with rising white morning steam, gentle wind swaying mustard flowers, photorealistic documentary",
        22,
    ),
    (
        "/content/wheat_hands.jpg",
        "wheat_hands_live.mp4",
        73,
        "Slow motion macro cinema shot of weathered Indian farmer hands pouring golden wheat grains steadily into a hammered brass bowl, sunlit dust particles floating gently through warm golden morning light beams, subtle natural hand movement, ultra-photorealistic documentary",
        33,
    ),
    (
        "/content/sunset_finale.jpg",
        "sunset_live.mp4",
        81,
        "Slow emotional push-in camera behind a dignified Haryanvi farmer in white turban and brown wool shawl standing proudly overlooking golden wheat fields at sunset in rural India, warm evening breeze softly moving his shawl and wheat stalks, golden clouds glowing, photorealistic cinema",
        44,
    ),
]
NEG = "blurry, worst quality, distorted, cartoon, warping face, extra fingers, deformed hands, text, watermark, logo, mountains, palm trees, rapid camera shake"

print("=== PHASE 1: Encode prompts with T5 ONLY (low RAM -> GPU) ===", flush=True)
t0 = time.time()
from transformers import T5EncoderModel, T5Tokenizer
tok = T5Tokenizer.from_pretrained("Lightricks/LTX-Video", subfolder="tokenizer")
te = T5EncoderModel.from_pretrained(
    "Lightricks/LTX-Video",
    subfolder="text_encoder",
    torch_dtype=torch.float16,
    low_cpu_mem_usage=True,
).to("cuda")

def encode_one(text):
    ids = tok(text, padding="max_length", max_length=128, truncation=True, return_tensors="pt")
    with torch.no_grad():
        emb = te(ids.input_ids.to("cuda"), attention_mask=ids.attention_mask.to("cuda"))[0].cpu()
    return emb, ids.attention_mask.cpu()

neg_emb, neg_mask = encode_one(NEG)
encoded = []
for src, out_name, n_frames, prompt, seed in SHOTS:
    emb, mask = encode_one(prompt)
    encoded.append((src, out_name, n_frames, emb, mask, seed))
print(f"Encoded {len(encoded)} prompts in {time.time() - t0:.1f}s! Freeing T5...", flush=True)

del te, tok
gc.collect()
torch.cuda.empty_cache()

print("=== PHASE 2: Load LTX-Video transformer + VAE directly onto CUDA (NO T5!) ===", flush=True)
t1 = time.time()
pipe = LTXImageToVideoPipeline.from_pretrained(
    "Lightricks/LTX-Video",
    text_encoder=None,
    tokenizer=None,
    torch_dtype=torch.float16,
    low_cpu_mem_usage=True,
).to("cuda")
pipe.vae.enable_tiling()
print(f"Loaded LTX transformer+VAE in {time.time() - t1:.1f}s! VRAM used: {torch.cuda.memory_allocated()/1e9:.2f} GB", flush=True)

for src, out_name, n_frames, p_emb, p_mask, seed in encoded:
    if not os.path.exists(src):
        print(f"SKIP missing {src}", flush=True)
        continue
    ts = time.time()
    img = load_image(src).resize((480, 832))
    frames = pipe(
        image=img,
        prompt_embeds=p_emb.to("cuda", dtype=torch.float16),
        prompt_attention_mask=p_mask.to("cuda"),
        negative_prompt_embeds=neg_emb.to("cuda", dtype=torch.float16),
        negative_prompt_attention_mask=neg_mask.to("cuda"),
        width=480,
        height=832,
        num_frames=n_frames,
        num_inference_steps=28,
        guidance_scale=3.2,
        generator=torch.Generator("cuda").manual_seed(seed),
    ).frames[0]
    dst = os.path.join(OUT, out_name)
    export_to_video(frames, dst, fps=24)
    print(f"SAVED {dst} ({n_frames}f) in {time.time() - ts:.1f}s", flush=True)

del pipe
gc.collect()
torch.cuda.empty_cache()
print("=== ALL_LTX_LOWRAM_DONE ===", flush=True)
