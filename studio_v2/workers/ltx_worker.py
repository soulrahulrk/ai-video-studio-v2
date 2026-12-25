"""Local AI video: LTX-Video 0.9.8 distilled (2B) image-to-video / text-to-video on a 6 GB GPU.

Run with ~/.venvs/indicf5/Scripts/python.exe (torch cu124). Reuses the weights and the
vendored LTX/diffusers packages in DostiStudio/motion4 (read-only; nothing is written there).

Stages run strictly one model at a time (6 GB VRAM):
  T5-XXL GGUF text encoder -> VAE encoder -> transformer (8 distilled steps) -> VAE decoder
  -> sr.pth super-resolution -> cover-crop to the target frame -> MP4 (24 fps).
Text embeddings and latents are cached, so an interrupted run resumes where it stopped.

Usage: python ltx_worker.py jobs.json
jobs.json = {"cache_dir": "...", "target_w": 1080, "target_h": 1920, "use_nvenc": true,
             "jobs": [{"id", "image" | null, "prompt", "frames", "seed", "width", "height", "upscale", "out"}]}
"""

import gc
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
M4 = ROOT / "DostiStudio" / "motion4"
SR_PTH = ROOT / "DostiStudio" / "neural" / "sr.pth"
sys.path[:0] = [str(M4 / "packages"), str(M4 / "LTX")]
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn as nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402
from PIL import Image, ImageOps  # noqa: E402
from safetensors import safe_open  # noqa: E402

torch.set_grad_enabled(False)
torch.set_num_threads(4)
torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.allow_tf32 = True
DTYPE = torch.bfloat16
DEV = "cuda"
WEIGHTS = M4 / "ltx.safetensors"
T5_GGUF = M4 / "t5.gguf"
SIGMAS = [1.0, 0.9937, 0.9875, 0.9812, 0.975, 0.9094, 0.725, 0.4219, 0.0]  # 0.9.8 distilled schedule
T0 = time.time()


def log(*args):
    mem = torch.cuda.memory_allocated() / 1e9 if torch.cuda.is_available() else 0
    print(f"[LTX {time.time() - T0:6.1f}s vram={mem:.2f}GB]", *args, flush=True)


def clear():
    gc.collect()
    torch.cuda.empty_cache()


# ------------------------------------------------------------------ T5-XXL (GGUF Q3_K) encoder
def encode_prompts(prompts, cache_dir: Path):
    """Return {prompt: np.ndarray [tokens, 4096]}; cached by prompt hash."""
    out, todo = {}, []
    for p in prompts:
        f = cache_dir / f"t5_{hashlib.sha256(p.encode('utf-8')).hexdigest()[:16]}.npy"
        if f.exists():
            out[p] = np.load(f)
        elif p not in todo:
            todo.append(p)
    if not todo:
        return out
    import gguf
    from tokenizers import Tokenizer

    log(f"T5 encoding {len(todo)} prompt(s)")
    reader = gguf.GGUFReader(str(T5_GGUF))
    tensors = {t.name: t for t in reader.tensors}

    def weight(k):
        t = tensors[k + ".weight"]
        if t.tensor_type == gguf.GGMLQuantizationType.F32:
            return torch.tensor(np.array(t.data), device=DEV)
        chunks = []
        for r in range(0, len(t.data), 384):
            ar = gguf.quants.dequantize(t.data[r:r + 384], t.tensor_type)
            chunks.append(torch.from_numpy(ar.copy()).to(device=DEV, dtype=DTYPE))
        return torch.cat(chunks)

    tok_path = next((Path.home() / ".cache/huggingface/hub/models--google--flan-t5-large/snapshots").glob("*/tokenizer.json"))
    tok = Tokenizer.from_file(str(tok_path))
    seqs = [tok.encode(p, add_special_tokens=False).ids[:255] + [1] for p in todo]
    lens = [len(s) for s in seqs]
    L = max(lens)
    ids = torch.tensor([s + [0] * (L - len(s)) for s in seqs], device=DEV)
    te = tensors["token_embd.weight"]
    sub = gguf.quants.dequantize(te.data[ids.cpu().numpy().reshape(-1)], te.tensor_type)
    x = torch.tensor(sub, device=DEV, dtype=DTYPE).reshape(len(todo), L, 4096)
    pos = torch.arange(L, device=DEV)
    rel = pos[None, :] - pos[:, None]
    d = rel.abs()
    idx = (rel > 0).long() * 16 + torch.where(d < 8, d, (8 + 8 * torch.log(d.float().clamp(min=1) / 8) / math.log(16)).long().clamp(max=15))
    bias = weight("enc.blk.0.attn_rel_b")
    if bias.shape[0] != 64:
        bias = bias.T
    att = bias[:, idx][None].float() + (ids[:, None, None, :] == 0) * -10000.0

    def norm(v, w):
        return (v.float() * torch.rsqrt(v.float().square().mean(-1, keepdim=True) + 1e-6) * w).to(DTYPE)

    for layer in range(24):
        name = f"enc.blk.{layer}."

        def lin(y, key):
            return F.linear(y, weight(name + key).to(DTYPE))

        y = norm(x, weight(name + "attn_norm"))
        q, k, v = [lin(y, "attn_" + key).reshape(len(todo), L, 64, 64).transpose(1, 2) for key in "qkv"]
        z = F.scaled_dot_product_attention(q, k, v, attn_mask=att.to(DTYPE), scale=1.0).transpose(1, 2).reshape_as(x)
        x = x + lin(z, "attn_o")
        y = norm(x, weight(name + "ffn_norm"))
        x = x + lin(F.gelu(lin(y, "ffn_gate"), approximate="tanh") * lin(y, "ffn_up"), "ffn_down")
    x = norm(x, weight("enc.output_norm"))
    for i, p in enumerate(todo):
        arr = x[i, : lens[i]].float().cpu().numpy()
        np.save(cache_dir / f"t5_{hashlib.sha256(p.encode('utf-8')).hexdigest()[:16]}.npy", arr)
        out[p] = arr
    del x, att, bias, reader, tensors
    clear()
    log("T5 done")
    return out


# ------------------------------------------------------------------ LTX VAE + transformer
with safe_open(str(WEIGHTS), "pt") as _sf:
    CONFIG = json.loads(_sf.metadata()["config"])


def load_vae(kind: str):
    from ltx_video.models.autoencoders.causal_video_autoencoder import CausalVideoAutoencoder

    with torch.device("meta"):
        vae = CausalVideoAutoencoder.from_config(CONFIG["vae"])
    with safe_open(str(WEIGHTS), "pt") as sf:
        w = {k[4:]: sf.get_tensor(k) for k in sf.keys() if k.startswith("vae." + kind) or k.startswith("vae.per_channel")}
    stat = {k.split(".")[-1]: v for k, v in w.items() if k.startswith("per_channel")}
    vae.register_buffer("std_of_means", stat["std-of-means"].cuda())
    vae.register_buffer("mean_of_means", stat.get("mean-of-means", torch.zeros_like(stat["std-of-means"])).cuda())
    sub = getattr(vae, kind)
    torch.nn.Module.load_state_dict(sub, {k[len(kind) + 1:]: v for k, v in w.items() if k.startswith(kind + ".")}, assign=True)
    sub.to(device=DEV, dtype=DTYPE)
    log(f"VAE {kind} loaded")
    return vae.eval()


def vae_encode(vae, img: Image.Image, w: int, h: int):
    from ltx_video.models.autoencoders.vae_encode import normalize_latents

    pic = ImageOps.fit(img.convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
    im = torch.as_tensor(np.array(pic), device=DEV).permute(2, 0, 1)[None, :, None].to(DTYPE) / 127.5 - 1
    z = vae.encode(im).latent_dist.mode()
    return normalize_latents(z, vae, True).float()


def vae_decode(vae, z):
    from ltx_video.models.autoencoders.vae_encode import un_normalize_latents

    z = z.cuda().to(DTYPE)
    h, w = z.shape[3:]
    z = 0.975 * z + 0.025 * torch.randn_like(z)
    z = un_normalize_latents(z, vae, True)

    def run(v):
        o = vae.decode(v, target_shape=(1, 3, v.size(2) * 8, h * 32, w * 32), timestep=torch.tensor([0.05], device=DEV, dtype=DTYPE)).sample
        return ((o[0].permute(1, 2, 3, 0).float().clamp(-1, 1) + 1) * 127.5).byte().cpu().numpy()

    n = z.shape[2]
    res = []
    for off in range(0, n, 4):  # chunked temporal decode keeps VRAM low
        s = max(0, off - 2)
        e = min(n, off + 5)
        frames = run(z[:, :, s:e])
        st = 0 if off == 0 else 1 + (off - 1 - s) * 8
        res.append(frames[st:1 + (min(off + 4, n) - 1 - s) * 8])
    return np.concatenate(res)


def load_transformer():
    from ltx_video.models.transformers.transformer3d import Transformer3DModel

    model = Transformer3DModel.from_pretrained(str(WEIGHTS)).eval()
    for m in model.modules():
        for key, v in m.named_parameters(recurse=False):
            setattr(m, key, torch.nn.Parameter(v.to(device=DEV, dtype=DTYPE), requires_grad=False))
        for key, v in m.named_buffers(recurse=False):
            setattr(m, key, v.cuda())
    log("transformer ready")
    return model


def sample(model, init, cond_np, n_frames: int, seed: int, w: int, h: int, fps: float = 24.0):
    torch.manual_seed(seed)
    c = CONFIG["vae"].get("latent_channels", 128)
    lh, lw = h // 32, w // 32
    length = 1 + (n_frames - 1) // 8
    z = torch.randn((1, c, length, lh, lw), device=DEV)
    coords = torch.stack(torch.meshgrid(torch.arange(length), torch.arange(lh), torch.arange(lw), indexing="ij")).reshape(1, 3, -1).float().cuda()
    coords[:, 0] = (coords[:, 0] * 8 - 7).clamp(min=0) / fps
    coords[:, 1:] *= 32
    cond = torch.as_tensor(cond_np, device=DEV)[None].to(DTYPE)
    mask = torch.ones((1, cond.shape[1]), device=DEV, dtype=torch.long)
    for a, b in zip(SIGMAS, SIGMAS[1:]):
        scale = torch.full((1, length * lh * lw), a, device=DEV)
        if init is not None:
            scale[:, : lh * lw] = 0
            z[:, :, :1] = init + 0.105 * a * a * torch.randn_like(init)
        x = z.flatten(2).transpose(1, 2).to(DTYPE)
        vel = model(x, indices_grid=coords, encoder_hidden_states=cond, encoder_attention_mask=mask, timestep=scale, return_dict=False)[0]
        z += (b - a) * vel.float().transpose(1, 2).reshape_as(z)
    if init is not None:
        z[:, :, :1] = init
    return z.cpu()


# ------------------------------------------------------------------ super-resolution + export
def load_sr():
    p = torch.load(str(SR_PTH), map_location="cpu", weights_only=True)
    p = p.get("params_ema", p.get("params", p))
    layers = []
    for k in range(len(p)):
        key = f"body.{k}.weight"
        if key not in p:
            break
        sh = p[key].shape
        layers.append(nn.PReLU(sh[0]) if len(sh) == 1 else nn.Conv2d(sh[1], sh[0], 3, padding=1))
    net = nn.Sequential(*layers)
    net.load_state_dict({k.removeprefix("body."): v for k, v in p.items()})
    return net.eval().half().cuda().to(memory_format=torch.channels_last)


def export(frames: np.ndarray, out: Path, tw: int, th: int, sr_net, use_nvenc: bool, fps: int = 24):
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".part.mp4")
    vc = ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "15", "-b:v", "18M"] if use_nvenc else ["-c:v", "libx264", "-crf", "15", "-preset", "medium"]
    cmd = ["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{tw}x{th}", "-r", str(fps), "-i", "-",
           *vc, "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(tmp)]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fr in frames:
        a = torch.as_tensor(fr, device=DEV).permute(2, 0, 1)[None].float() / 255
        if sr_net is not None:
            ah = a.half().contiguous(memory_format=torch.channels_last)
            up = F.pixel_shuffle(sr_net(ah), 4) + F.interpolate(ah, scale_factor=4, mode="nearest")
            up = 0.85 * up.float() + 0.15 * F.interpolate(a, scale_factor=4, mode="bicubic", align_corners=False)
        else:
            up = a
        _, _, h, w = up.shape
        s = max(tw / w, th / h)
        nw, nh = max(tw, math.ceil(w * s)), max(th, math.ceil(h * s))
        up = F.interpolate(up, size=(nh, nw), mode="bicubic", align_corners=False, antialias=True)
        y0, x0 = (nh - th) // 2, (nw - tw) // 2
        up = up[:, :, y0:y0 + th, x0:x0 + tw]
        enc.stdin.write((up[0].permute(1, 2, 0).clamp(0, 1) * 255).byte().cpu().numpy().tobytes())
    enc.stdin.close()
    if enc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed for {out}")
    tmp.replace(out)


# ------------------------------------------------------------------ main
def main():
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    cache = Path(cfg["cache_dir"])
    cache.mkdir(parents=True, exist_ok=True)
    jobs = [j for j in cfg["jobs"] if not Path(j["out"]).exists()]
    if not jobs:
        log("nothing to do")
        return
    for j in jobs:
        assert j["width"] % 32 == 0 and j["height"] % 32 == 0, "width/height must be multiples of 32"
        assert (j["frames"] - 1) % 8 == 0, "frames must be 8k+1"
        j["latent"] = str(cache / (Path(j["out"]).stem + ".latent.npy"))
    log(f"{len(jobs)} job(s) on {torch.cuda.get_device_name(0)}")

    need_sample = [j for j in jobs if not Path(j["latent"]).exists()]
    if need_sample:
        emb = encode_prompts([j["prompt"] for j in need_sample], cache)
        inits = {}
        i2v = [j for j in need_sample if j.get("image")]
        if i2v:
            enc = load_vae("encoder")
            for j in i2v:
                inits[j["id"]] = vae_encode(enc, Image.open(j["image"]), j["width"], j["height"]).cpu()
            del enc
            clear()
        model = load_transformer()
        for j in need_sample:
            t = time.time()
            init = inits[j["id"]].cuda() if j["id"] in inits else None
            z = sample(model, init, emb[j["prompt"]], j["frames"], j["seed"], j["width"], j["height"])
            np.save(j["latent"], z.float().numpy())
            log(f"sampled {j['id']} ({j['frames']}f {j['width']}x{j['height']}) in {time.time() - t:.1f}s")
        del model
        clear()

    dec = load_vae("decoder")
    decoded = {}
    for j in jobs:
        decoded[j["id"]] = vae_decode(dec, torch.from_numpy(np.load(j["latent"])))
        log(f"decoded {j['id']} -> {decoded[j['id']].shape}")
    del dec
    clear()

    sr = load_sr() if any(j.get("upscale", True) for j in jobs) else None
    for j in jobs:
        export(decoded[j["id"]], Path(j["out"]), cfg.get("target_w", 1080), cfg.get("target_h", 1920),
               sr if j.get("upscale", True) else None, cfg.get("use_nvenc", True))
        Path(j["latent"]).unlink(missing_ok=True)
        log(f"wrote {j['out']}")
    log("all done")


if __name__ == "__main__":
    main()
