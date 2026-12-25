"""One-shot patched MimicMotion 1.1 pose-driven character animation for free Colab T4 (12.7 GB RAM / 14.56 GB VRAM)."""

import gc
import os
import pathlib
import subprocess
import time

os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "max_split_size_mb:256"

def sh(cmd):
    print(f"$ {cmd}", flush=True)
    r = subprocess.run(cmd, shell=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"Failed ({r.returncode}): {cmd}")

# 1. Clone + install
if not os.path.exists("/content/MimicMotion"):
    sh("git clone --depth 1 https://github.com/Tencent/MimicMotion.git /content/MimicMotion")
sh("pip install -q omegaconf einops decord av onnxruntime-gpu diffusers transformers accelerate huggingface_hub opencv-python-headless matplotlib scipy imageio imageio-ffmpeg")

# 2. Download DWPose + MimicMotion_1-1.pth
os.makedirs("/content/MimicMotion/models/DWPose", exist_ok=True)
from huggingface_hub import hf_hub_download
for fn in ["yolox_l.onnx", "dw-ll_ucoco_384.onnx"]:
    dst = f"/content/MimicMotion/models/DWPose/{fn}"
    if not os.path.exists(dst):
        print(f"Downloading DWPose/{fn}...", flush=True)
        hf_hub_download("yzd-v/DWPose", fn, local_dir="/content/MimicMotion/models/DWPose")

if not os.path.exists("/content/MimicMotion/models/MimicMotion_1-1.pth"):
    print("Downloading MimicMotion_1-1.pth (3.05 GB)...", flush=True)
    hf_hub_download("tencent/MimicMotion", "MimicMotion_1-1.pth", local_dir="/content/MimicMotion/models")

# 3. Apply verified PyTorch 2.14 / torchvision patches
utils_p = pathlib.Path("/content/MimicMotion/mimicmotion/utils/utils.py")
us = utils_p.read_text()
if "def _imageio_write_video" not in us:
    patch_fn = """
import imageio as _imageio
import numpy as _np
def _imageio_write_video(filename, video_array, fps=15):
    arr = video_array.cpu().numpy() if hasattr(video_array, "cpu") else _np.asarray(video_array)
    if arr.dtype != _np.uint8:
        arr = _np.clip(arr, 0, 255).astype(_np.uint8)
    _imageio.mimsave(str(filename), arr, fps=fps, codec="libx264", macro_block_size=1)
"""
    us = us.replace("from torchvision.io import write_video", patch_fn).replace("write_video(", "_imageio_write_video(")
    utils_p.write_text(us)
    print("Patched utils.py -> imageio", flush=True)

loader_p = pathlib.Path("/content/MimicMotion/mimicmotion/utils/loader.py")
ls = loader_p.read_text()
if "safe_globals(*allowed_modules)" in ls:
    loader_p.write_text(ls.replace("safe_globals(*allowed_modules)", "safe_globals(allowed_modules)"))
    print("Patched loader.py -> safe_globals(list)", flush=True)

# 4. Also enable low_cpu_mem_usage=True / torch_dtype=float16 in loader if not already? Keep safe minimal patch.
# Trim driving video to 72 frames (~2.4s) to keep CPU RAM well under 12.7 GB!
os.chdir("/content/MimicMotion")
short_vid = "/content/pose_short.mp4"
subprocess.run([
    "ffmpeg", "-y", "-v", "error", "-i", "assets/example_data/videos/pose1.mp4",
    "-frames:v", "72", "-vf", "scale=512:-2", "-c:v", "libx264", "-crf", "20", "-an", short_vid,
], check=True)
print("Trimmed driving video ->", short_vid, os.path.getsize(short_vid), "bytes", flush=True)

cfg = f"""base_model_path: vdo/stable-video-diffusion-img2vid-xt-1-1
ckpt_path: models/MimicMotion_1-1.pth

test_case:
  - ref_video_path: {short_vid}
    ref_image_path: /content/kisan_ref.jpg
    num_frames: 16
    resolution: 512
    frames_overlap: 4
    num_inference_steps: 20
    noise_aug_strength: 0
    guidance_scale: 2.0
    sample_stride: 2
    fps: 10
    seed: 42
"""
open("configs/kisan_fast.yaml", "w").write(cfg)

sh("free -h")
t0 = time.time()
print("=== Streaming MimicMotion 1.1 inference on T4 ===", flush=True)
proc = subprocess.Popen(
    ["python", "-u", "inference.py", "--inference_config", "configs/kisan_fast.yaml", "--output_dir", "/content/mimic_out"],
    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
)
for line in proc.stdout:
    print(line, end="", flush=True)
rc = proc.wait()
print(f"\nDONE rc={rc} elapsed={time.time() - t0:.1f}s", flush=True)
if rc != 0:
    raise RuntimeError(f"MimicMotion failed rc={rc}")

for root, _, files in os.walk("/content/mimic_out"):
    for f in sorted(files):
        p = os.path.join(root, f)
        print("OUT:", p, os.path.getsize(p), flush=True)
print("=== MIMIC_SUCCESS ===", flush=True)
