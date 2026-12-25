"""Step 1 on Colab T4: Generate 4 ultra-photorealistic rural Haryana Kisan Diwas images using RealVisXL V5.0 (open, ungated, fp16)."""

import gc
import os
import time
import torch
from diffusers import DPMSolverMultistepScheduler, StableDiffusionXLPipeline

OUT = "/content/gen_images"
os.makedirs(OUT, exist_ok=True)

gc.collect()
torch.cuda.empty_cache()

print("=== Loading SG161222/RealVisXL_V5.0 on T4 ===", flush=True)
t0 = time.time()
pipe = StableDiffusionXLPipeline.from_pretrained(
    "SG161222/RealVisXL_V5.0",
    torch_dtype=torch.float16,
    variant="fp16",
    use_safetensors=True,
)
pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True)
pipe.to("cuda")
print(f"Loaded RealVisXL V5.0 in {time.time() - t0:.1f}s", flush=True)

NEG = (
    "cartoon, anime, 3d render, cgi, illustration, plastic skin, waxy face, deformed hands, extra fingers, "
    "missing fingers, blurry, lowres, watermark, text, logo, signature, mountains, palm trees, coconut trees, "
    "banana leaf, South Indian food, American barn, European farm, oversaturated"
)

PROMPTS = [
    (
        "roti_hook_gen.jpg",
        "Extreme 100mm macro cinema photograph of a freshly cooked round wheat roti chapati being gently torn apart by the rough weathered hands of an elderly 58-year-old North Indian Haryanvi farmer, delicate hot white steam rising into golden December winter morning window light, dark earthy mud-brick rural Haryana kitchen background, flour dust on fingers, ultra photorealistic raw DSLR skin texture, shallow depth of field, Kodak Portra 400",
        101,
    ),
    (
        "courtyard_dawn_gen.jpg",
        "Authentic photorealistic vertical documentary photograph of a quiet rural Haryana village brick courtyard before sunrise on a cold foggy December morning, dignified 58-year-old Haryanvi farmer with grey moustache adjusting his white pagri turban wearing white kurta dhoti and earthy brown woollen shawl, stepping out past a traditional woven wooden charpoy and a black Murrah buffalo in soft white morning mist, warm lantern glow from brick house doorway, flat agricultural horizon, shot on 35mm cinema lens, ARRI Alexa",
        202,
    ),
    (
        "woman_farmer_gen.jpg",
        "Dignified authentic photorealistic vertical documentary portrait of a middle-aged Haryanvi woman farmer standing proudly in lush green winter wheat fields during a misty December morning in rural Haryana India, wearing traditional simple cotton salwar kameez and warm earthy brown woollen shawl over her shoulders, morning dew droplets sparkling on wheat leaves, natural weathered Indian face, gentle determined smile, flat agricultural plains, 50mm cinema lens, natural soft winter sunlight",
        303,
    ),
    (
        "legacy_grandson_gen.jpg",
        "Emotional photorealistic vertical cinema photograph of a dignified 58-year-old Haryanvi grandfather farmer with grey moustache in white pagri turban white kurta and earthy brown shawl kneeling beside his 8-year-old Indian grandson in flat golden mustard and wheat fields of rural Haryana, holding fertile dark soil and golden wheat grains together in their hands, warm golden December sunlight filtering through soft morning fog, authentic rural Indian clothing, shallow depth of field, heartwarming documentary",
        404,
    ),
]

for fname, prompt, seed in PROMPTS:
    ts = time.time()
    gen = torch.Generator("cuda").manual_seed(seed)
    img = pipe(
        prompt=prompt,
        negative_prompt=NEG,
        width=768,
        height=1344,
        num_inference_steps=28,
        guidance_scale=5.5,
        generator=gen,
    ).images[0]
    dst = os.path.join(OUT, fname)
    img.save(dst, quality=94)
    print(f"SAVED {dst} in {time.time() - ts:.1f}s", flush=True)

del pipe
gc.collect()
torch.cuda.empty_cache()
print("=== ALL_IMAGES_DONE ===", flush=True)
