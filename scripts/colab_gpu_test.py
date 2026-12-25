import os
import platform
import shutil
import subprocess
import sys

print("=== COLAB VM INFO ===")
print("Python:", sys.version.split()[0], "| OS:", platform.platform())
try:
    with open("/proc/meminfo") as f:
        lines = [line.strip() for line in f if line.startswith(("MemTotal", "MemAvailable"))]
    print("RAM:", " | ".join(lines))
except Exception as e:
    print("RAM error:", e)

du = shutil.disk_usage("/content")
print(f"Disk /content: {du.free / (1024**3):.1f} GB free / {du.total / (1024**3):.1f} GB total")

print("=== NVIDIA-SMI ===")
r = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total,memory.free", "--format=csv"], capture_output=True, text=True)
print(r.stdout.strip() if r.returncode == 0 else r.stderr.strip())

print("=== PYTORCH CUDA TEST ===")
try:
    import torch
    print("torch:", torch.__version__, "| cuda_available:", torch.cuda.is_available())
    if torch.cuda.is_available():
        props = torch.cuda.get_device_properties(0)
        print("Device:", props.name, f"| VRAM: {props.total_memory / (1024**3):.2f} GB | bf16:", torch.cuda.is_bf16_supported())
        x = torch.randn((2048, 2048), device="cuda")
        y = x @ x
        torch.cuda.synchronize()
        print("GPU matmul OK | shape:", tuple(y.shape), "| mean:", round(float(y.mean()), 4))
except Exception as e:
    print("torch test error:", e)

print("=== COLAB_TEST_DONE ===")
