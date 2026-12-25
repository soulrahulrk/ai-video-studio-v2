"""Automated QC, ffprobe metrics, EBU R128 loudness check, contact sheet, and V1-vs-V2 comparison."""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
from typing import Any, Dict, List

from PIL import Image, ImageDraw


def probe_video(mp4_path: pathlib.Path) -> Dict[str, Any]:
    r = subprocess.run(
        [
            "ffprobe", "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", str(mp4_path),
        ],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(r.stdout)
    vs = next((s for s in info["streams"] if s.get("codec_type") == "video"), {})
    aus = next((s for s in info["streams"] if s.get("codec_type") == "audio"), {})
    fmt = info.get("format", {})

    eb = subprocess.run(
        ["ffmpeg", "-nostdin", "-i", str(mp4_path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    txt = eb.stderr
    summary = txt.split("Summary:")[-1] if "Summary:" in txt else txt
    m_i = re.search(r"Integrated loudness:\s*I:\s*([-\d.]+)\s*LUFS", summary)
    m_lra = re.search(r"Loudness range:\s*LRA:\s*([-\d.]+)\s*LU", summary)
    m_pk = re.search(r"True peak:\s*Peak:\s*([-\d.]+)\s*dBFS", summary)

    return {
        "file": str(mp4_path),
        "size_mb": round(mp4_path.stat().st_size / (1024 ** 2), 2),
        "duration_s": round(float(fmt.get("duration", 0)), 3),
        "bitrate_mbps": round(int(fmt.get("bit_rate", 0)) / 1e6, 2),
        "width": vs.get("width"),
        "height": vs.get("height"),
        "pix_fmt": vs.get("pix_fmt"),
        "color_space": vs.get("color_space"),
        "fps": vs.get("r_frame_rate"),
        "frames": int(vs.get("nb_frames", 0)),
        "audio_codec": aus.get("codec_name"),
        "sample_rate": aus.get("sample_rate"),
        "channels": aus.get("channels"),
        "lufs": float(m_i.group(1)) if m_i else None,
        "lra_lu": float(m_lra.group(1)) if m_lra else None,
        "true_peak_dbfs": float(m_pk.group(1)) if m_pk else None,
    }


def extract_frames(mp4_path: pathlib.Path, out_dir: pathlib.Path, timestamps: List[float], prefix: str = "f") -> List[pathlib.Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for ts in timestamps:
        op = out_dir / f"{prefix}_{ts:05.2f}.jpg"
        subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-v", "error", "-ss", f"{ts:.3f}", "-i", str(mp4_path), "-frames:v", "1", "-q:v", "2", str(op)],
            check=True,
        )
        paths.append(op)
    return paths


def make_side_by_side_comparison(
    v1_mp4: pathlib.Path,
    v2_mp4: pathlib.Path,
    out_jpg: pathlib.Path,
    timestamps: List[float],
) -> pathlib.Path:
    """Create a clean labeled V1 (left) vs V2 (right) visual comparison sheet."""
    tmp = out_jpg.parent / "_cmp_tmp"
    v1_frames = extract_frames(v1_mp4, tmp, timestamps, "v1")
    v2_frames = extract_frames(v2_mp4, tmp, timestamps, "v2")

    tw, th = 360, 640
    pad, header = 16, 48
    sheet_w = pad * 3 + tw * 2
    sheet_h = header + len(timestamps) * (th + pad) + pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (22, 18, 15))
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 14), "V1 (Flat Board — No Depth Parallax)", fill=(230, 210, 175))
    dr.text((pad * 2 + tw, 14), "V2 (Studio V2.0 — 2.5D AI Depth + Live Stats + Grade)", fill=(245, 195, 65))

    for i, (f1, f2, ts) in enumerate(zip(v1_frames, v2_frames, timestamps)):
        y = header + i * (th + pad)
        im1 = Image.open(f1).resize((tw, th), Image.Resampling.LANCZOS)
        im2 = Image.open(f2).resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(im1, (pad, y))
        sheet.paste(im2, (pad * 2 + tw, y))
        dr.rectangle([pad + 8, y + 8, pad + 84, y + 32], fill=(0, 0, 0))
        dr.text((pad + 14, y + 13), f"t={ts:.1f}s", fill=(255, 220, 120))
        dr.rectangle([pad * 2 + tw + 8, y + 8, pad * 2 + tw + 84, y + 32], fill=(0, 0, 0))
        dr.text((pad * 2 + tw + 14, y + 13), f"t={ts:.1f}s", fill=(255, 220, 120))

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_jpg, quality=92)
    return out_jpg


def compare_reports(v1_mp4: pathlib.Path, v2_mp4: pathlib.Path, out_json: pathlib.Path) -> Dict[str, Any]:
    rep = {
        "v1": probe_video(v1_mp4),
        "v2": probe_video(v2_mp4),
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    return rep


def make_contact_sheet(mp4_path: pathlib.Path, timestamps: List[float], out_jpg: pathlib.Path, cols: int = 0) -> pathlib.Path:
    """Grid of frames from a finished video, labelled with their timestamps (one image to review)."""
    tmp = out_jpg.parent / "_sheet_tmp"
    frames = extract_frames(mp4_path, tmp, timestamps, "s")
    ims = [Image.open(f).convert("RGB") for f in frames]
    if not ims:
        raise ValueError("no frames")
    portrait = ims[0].height > ims[0].width
    cols = cols or (min(6, len(ims)) if portrait else min(3, len(ims)))
    tw = 240 if portrait else 420
    th = int(tw * ims[0].height / ims[0].width)
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 10) + 10, rows * (th + 30) + 10), (18, 14, 11))
    dr = ImageDraw.Draw(sheet)
    for k, (ts, im) in enumerate(zip(timestamps, ims)):
        x, y = 10 + (k % cols) * (tw + 10), 10 + (k // cols) * (th + 30)
        sheet.paste(im.resize((tw, th), Image.Resampling.LANCZOS), (x, y + 20))
        dr.text((x + 2, y + 3), f"t={ts:.2f}s", fill=(245, 200, 90))
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_jpg, quality=90)
    for f in frames:
        f.unlink(missing_ok=True)
    try:
        tmp.rmdir()
    except OSError:
        pass
    return out_jpg
