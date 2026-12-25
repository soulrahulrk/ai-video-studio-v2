"""Reusable Studio V2.0 Audio Pipeline: multilingual edge-tts + procedural scores + sidechain ducking."""

from __future__ import annotations

import asyncio
import json
import re
import pathlib
import subprocess
import wave
from typing import List, Optional

import edge_tts
import numpy as np
from scipy import signal

from .schema import AudioSpec


def _add_st(buf: np.ndarray, sr: int, t0: float, sig: np.ndarray, pan: float = 0.0, gain: float = 1.0) -> None:
    n = buf.shape[1]
    i0 = int(round(t0 * sr))
    if i0 < 0 or i0 >= n:
        return
    i1 = min(n, i0 + len(sig))
    seg = sig[: i1 - i0] * gain
    lg = np.sqrt(0.5 * (1.0 - np.clip(pan, -1.0, 1.0)))
    rg = np.sqrt(0.5 * (1.0 + np.clip(pan, -1.0, 1.0)))
    buf[0, i0:i1] += seg * lg
    buf[1, i0:i1] += seg * rg


async def _synth_lines(spec: AudioSpec, dur_s: float, aud_dir: pathlib.Path) -> tuple[np.ndarray, List[dict]]:
    sr = spec.sample_rate
    n = int(sr * dur_s)
    vo_track = np.zeros(n, dtype=np.float32)
    meta = []

    for ln in spec.lines:
        mp3 = aud_dir / f"{ln.id}.mp3"
        wav = aud_dir / f"{ln.id}.wav"
        for attempt in range(4):
            try:
                comm = edge_tts.Communicate(ln.speak_text, spec.voice, rate=spec.rate, pitch=spec.pitch)
                await comm.save(str(mp3))
                break
            except Exception as e:
                if attempt == 3:
                    raise RuntimeError(f"edge-tts failed for {ln.id}: {e}") from e
                await asyncio.sleep(0.8)

        af = (
            "silenceremove=start_periods=1:start_threshold=-45dB,"
            "areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
            "highpass=f=70,equalizer=f=175:t=q:w=1.0:g=2.8,equalizer=f=3100:t=q:w=1.2:g=1.8"
        )
        subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(mp3), "-af", af, "-ar", str(sr), "-ac", "1", str(wav)],
            check=True,
        )
        mp3.unlink(missing_ok=True)
        with wave.open(str(wav), "rb") as wf:
            raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        d = len(raw) / sr
        rms = float(np.sqrt(np.mean(raw ** 2))) + 1e-6
        raw = np.tanh(raw * (0.145 / rms) * 1.1)
        i0 = int(round(ln.start * sr))
        i1 = min(n, i0 + len(raw))
        vo_track[i0:i1] += raw[: i1 - i0]
        meta.append({
            "id": ln.id,
            "start": ln.start,
            "end": round(ln.start + d, 3),
            "duration": round(d, 3),
            "text": ln.display_text,
        })

    (aud_dir / "vo_timing.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return vo_track, meta


def _build_score(spec: AudioSpec, dur_s: float, whoosh_times: Optional[List[float]] = None) -> np.ndarray:
    sr = spec.sample_rate
    n = int(sr * dur_s)
    rng = np.random.default_rng(2312)
    buf = np.zeros((2, n), dtype=np.float32)
    t = np.arange(n, dtype=np.float32) / sr
    k_lp = np.exp(-np.arange(200) / 45.0)
    k_lp /= k_lp.sum()

    # Opening cinematic bass impact
    nb = int(1.6 * sr)
    ub = np.arange(nb) / sr
    f0 = 105.0 * np.exp(-ub * 6.0) + 36.7
    boom = np.sin(2 * np.pi * np.cumsum(f0) / sr) * np.exp(-ub * 2.4)
    _add_st(buf, sr, 0.0, boom, 0.0, 0.62)

    # Subtle ambient breeze
    wind = np.convolve(rng.normal(0, 1, n), k_lp, mode="same")
    w_env = 0.042 + 0.018 * np.sin(2 * np.pi * 0.15 * t)
    buf[0] += wind * w_env
    buf[1] += np.roll(wind, 800) * w_env

    # Emotional heartbeats (if specified)
    for ht in spec.heartbeat_times:
        for off, g in [(0.0, 0.34), (0.14, 0.18)]:
            nh = int(0.18 * sr)
            uh = np.arange(nh) / sr
            fh = 58.0 * np.exp(-uh * 16) + 34.0
            hb = np.sin(2 * np.pi * np.cumsum(fh) / sr) * np.exp(-uh * 18)
            _add_st(buf, sr, ht + off, hb, 0.0, g)

    if spec.mood == "indian_doc":
        # Rich Tanpura drone + harmonic overtone shimmer (D2/A2/D3/A3)
        drone = (
            0.46 * np.sin(2 * np.pi * 73.42 * t)
            + 0.28 * np.sin(2 * np.pi * 110.0 * t) * (0.72 + 0.28 * np.sin(2 * np.pi * 0.24 * t))
            + 0.17 * np.sin(2 * np.pi * 146.83 * t) * (0.68 + 0.32 * np.sin(2 * np.pi * 0.35 * t + 1.1))
            + 0.09 * np.sin(2 * np.pi * 220.0 * t)
        )
        t_env = np.clip(t / 1.4, 0, 1) * np.clip((dur_s - t) / 1.6, 0, 1)
        buf[0] += drone * t_env * 0.115
        buf[1] += drone * t_env * 0.115

        # Soft dholak/tabla-inspired warm low pulse entering gently at 7.5..21.5s for momentum
        for bt in np.arange(7.8, min(21.6, dur_s - 4.0), 1.15):
            npu = int(0.28 * sr)
            up = np.arange(npu) / sr
            pf = 115.0 * np.exp(-up * 11.0) + 64.0
            pulse = np.sin(2 * np.pi * np.cumsum(pf) / sr) * np.exp(-up * 9.5)
            _add_st(buf, sr, float(bt), pulse, -0.08 if int(bt) % 2 == 0 else 0.08, 0.16)

        # Expressive Raag Bhupali Bansuri melody
        melody = [
            (3.0, 2.2, 62), (5.3, 1.9, 64), (7.3, 2.1, 66),
            (9.6, 2.6, 69), (12.4, 2.1, 66), (14.7, 2.2, 64),
            (17.1, 2.4, 69), (19.6, 2.0, 71), (21.8, 2.8, 74),
            (24.8, 3.6, 69), (27.6, 2.2, 62),
        ]
        for st, dn, midi in melody:
            if st >= dur_s - 0.5:
                continue
            nn = int(min(dn, dur_s - st) * sr)
            un = np.arange(nn) / sr
            fq = 440.0 * 2 ** ((midi - 69) / 12.0)
            vib = 1.0 + 0.0055 * np.sin(2 * np.pi * 5.2 * un) * np.clip(un / 0.5, 0, 1)
            ph = 2 * np.pi * np.cumsum(fq * vib) / sr
            flute = 0.72 * np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.06 * np.sin(3 * ph)
            breath = np.convolve(rng.normal(0, 1, nn), k_lp, mode="same") * 0.09
            env = np.sin(np.pi * np.clip(un / dn, 0, 1)) ** 0.75 * np.clip(un / 0.18, 0, 1)
            _add_st(buf, sr, st, (flute + breath) * env, -0.15 if midi % 2 == 0 else 0.15, 0.155)

        chords = [(0.5, 8.0, [50, 57, 62, 66]), (8.0, 9.0, [52, 59, 64, 69]), (16.5, max(2.0, dur_s - 16.5), [50, 57, 62, 66, 74])]
    else:
        # Clean neutral atmospheric pad for corporate / edu / sci-fi moods
        chords = [(0.3, dur_s * 0.5, [48, 55, 60, 64]), (dur_s * 0.45, dur_s * 0.55, [50, 57, 62, 65])]

    for st, cd, notes in chords:
        nc = min(int(cd * sr), n - int(st * sr))
        if nc <= 0:
            continue
        uc = np.arange(nc) / sr
        cenv = np.sin(np.pi * np.clip(uc / cd, 0, 1)) ** 1.15
        lift = 1.48 if st > 15 else 0.9
        for j, m in enumerate(notes):
            fq = 440.0 * 2 ** ((m - 69) / 12.0)
            pad = (np.sin(2 * np.pi * fq * 0.997 * uc) + np.sin(2 * np.pi * fq * 1.003 * uc)) * 0.5
            _add_st(buf, sr, st, pad * cenv, -0.45 + j * 0.25, 0.052 * lift)

    # Tribute / transition chimes
    for ct in spec.chime_times:
        nc = int(3.0 * sr)
        uc = np.arange(nc) / sr
        chime = (
            np.sin(2 * np.pi * 587.3 * uc)
            + 0.42 * np.sin(2 * np.pi * 1174.7 * uc) * np.exp(-uc * 2.0)
            + 0.22 * np.sin(2 * np.pi * 1762.0 * uc) * np.exp(-uc * 3.5)
        ) * np.exp(-uc * 1.3)
        _add_st(buf, sr, ct, chime, 0.1, 0.125)

    # Subtle cinematic whoosh right before map zoom (8.0s) & finale reveal (21.9s) if long enough
    if whoosh_times is None:
        whoosh_times = [7.7, 21.8] if (spec.mood == "indian_doc" and dur_s >= 25.0) else []
    if whoosh_times:
        for wt in whoosh_times:
            nw = int(0.85 * sr)
            uw = np.arange(nw) / sr
            noise = np.convolve(rng.normal(0, 1, nw), k_lp, mode="same")
            wenv = np.sin(np.pi * (uw / 0.85)) ** 2.2
            _add_st(buf, sr, wt, noise * wenv, 0.0, 0.22)

    sos = signal.butter(2, 5400, btype="lowpass", fs=sr, output="sos")
    buf[0] = signal.sosfilt(sos, buf[0])
    buf[1] = signal.sosfilt(sos, buf[1])
    return buf


def build_master_audio(spec: AudioSpec, dur_s: float, aud_dir: pathlib.Path, out_name: str = "master_v2.wav") -> pathlib.Path:
    aud_dir.mkdir(parents=True, exist_ok=True)
    vo, _ = asyncio.run(_synth_lines(spec, dur_s, aud_dir))
    bed = _build_score(spec, dur_s)

    sr = spec.sample_rate
    n = int(sr * dur_s)
    win = int(0.18 * sr)
    vo_env = np.convolve(np.abs(vo), np.ones(win) / win, mode="same")
    duck = 1.0 - spec.duck_strength * np.clip(vo_env * 8.0, 0.0, 1.0)

    mix = np.zeros((2, n), dtype=np.float32)
    mix[0] = vo * 0.94 + bed[0] * duck * 0.86
    mix[1] = vo * 0.94 + bed[1] * duck * 0.86
    mix = np.tanh(mix * 1.12)
    pk = float(np.max(np.abs(mix)))
    if pk > 0:
        mix *= (0.89 / pk)

    fo = int(spec.fade_out_s * sr)
    if fo > 0 and fo < n:
        mix[:, -fo:] *= np.linspace(1.0, 0.0, fo)

    out_wav = aud_dir / out_name
    pcm = (np.clip(mix.T, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav


# ======================================================================
# V2.1 reel audio: VO placed by the auto-timed plan + score/music + ducking + loudnorm
# ======================================================================
def _load_music(path: pathlib.Path, sr: int, n: int, gain_db: float) -> np.ndarray:
    """Decode any audio file to stereo float, loop/trim to n samples, fade in/out."""
    r = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"],
        capture_output=True, check=True,
    )
    x = np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).T.copy()
    if x.shape[1] == 0:
        return np.zeros((2, n), dtype=np.float32)
    reps = int(np.ceil(n / x.shape[1]))
    x = np.tile(x, (1, reps))[:, :n]
    fi, fo = int(0.6 * sr), int(1.5 * sr)
    x[:, :fi] *= np.linspace(0, 1, fi)
    x[:, -fo:] *= np.linspace(1, 0, fo)
    return x * (10 ** (gain_db / 20))


def _sfx(kind: str, sr: int, rng: np.random.Generator) -> np.ndarray:
    k_lp = np.exp(-np.arange(200) / 45.0)
    k_lp /= k_lp.sum()
    if kind == "impact":
        nb = int(1.4 * sr)
        ub = np.arange(nb) / sr
        f0 = 95.0 * np.exp(-ub * 6.0) + 38.0
        return (np.sin(2 * np.pi * np.cumsum(f0) / sr) * np.exp(-ub * 2.6) * 0.55).astype(np.float32)
    if kind == "chime":
        nc = int(2.6 * sr)
        uc = np.arange(nc) / sr
        return ((np.sin(2 * np.pi * 587.3 * uc) + 0.42 * np.sin(2 * np.pi * 1174.7 * uc) * np.exp(-uc * 2.0)) * np.exp(-uc * 1.4) * 0.12).astype(np.float32)
    nw = int(0.8 * sr)  # whoosh
    uw = np.arange(nw) / sr
    noise = np.convolve(rng.normal(0, 1, nw), k_lp, mode="same")
    return (noise * np.sin(np.pi * (uw / 0.8)) ** 2.2 * 0.2).astype(np.float32)


def loudnorm_wav(src: pathlib.Path, dst: pathlib.Path, target_lufs: float = -14.0, true_peak: float = -1.5, sr: int = 48000) -> dict:
    """Two-pass EBU R128 normalization (accurate, linear gain when possible)."""
    flt = f"loudnorm=I={target_lufs}:TP={true_peak}:LRA=11"
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(src), "-af", flt + ":print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(src), "-af", flt, "-ar", str(sr), str(dst)], check=True)
        return {}
    meas = json.loads(m.group(0))
    flt2 = (f"{flt}:measured_I={meas['input_i']}:measured_TP={meas['input_tp']}:measured_LRA={meas['input_lra']}"
            f":measured_thresh={meas['input_thresh']}:offset={meas['target_offset']}:linear=true")
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(src), "-af", flt2, "-ar", str(sr), "-c:a", "pcm_s16le", str(dst)], check=True)
    return meas


def build_reel_audio(spec: AudioSpec, total_s: float, placements, aud_dir: pathlib.Path,
                     transition_times: List[float], sfx_events, out_name: str = "reel_master.wav") -> pathlib.Path:
    """placements = [(start_s, wav_path)], sfx_events = [(t, kind)]. Writes a loudness-normalized master."""
    from .tts import _read_wav_mono  # local import avoids a cycle

    sr = spec.sample_rate
    n = int(sr * total_s)
    vo = np.zeros(n, dtype=np.float32)
    for st, wav in placements:
        x, xsr = _read_wav_mono(pathlib.Path(wav))
        if xsr != sr:
            x = signal.resample_poly(x, sr, xsr).astype(np.float32)
        i0 = int(round(st * sr))
        i1 = min(n, i0 + len(x))
        if i1 > i0:
            vo[i0:i1] += x[: i1 - i0]

    rng = np.random.default_rng(77)
    if spec.music_file and pathlib.Path(spec.music_file).exists():
        bed = _load_music(pathlib.Path(spec.music_file), sr, n, spec.music_gain_db)
    else:
        bed = _build_score(spec, total_s, whoosh_times=[max(0.0, t - 0.4) for t in transition_times])
    for t, kind in sfx_events:
        _add_st(bed, sr, t, _sfx(kind, sr, rng), 0.0, 1.0)

    win = int(0.18 * sr)
    vo_env = np.convolve(np.abs(vo), np.ones(win) / win, mode="same")
    duck = 1.0 - spec.duck_strength * np.clip(vo_env * 8.0, 0.0, 1.0)
    mix = np.stack([vo * 0.94 + bed[0] * duck * 0.86, vo * 0.94 + bed[1] * duck * 0.86])
    mix = np.tanh(mix * 1.08)
    fo = int(spec.fade_out_s * sr)
    if 0 < fo < n:
        mix[:, -fo:] *= np.linspace(1.0, 0.0, fo)
    pk = float(np.max(np.abs(mix))) or 1.0
    mix *= 0.89 / pk

    aud_dir.mkdir(parents=True, exist_ok=True)
    pre = aud_dir / "_reel_premaster.wav"
    pcm = (np.clip(mix.T, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(pre), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    out_wav = aud_dir / out_name
    if spec.target_lufs:
        loudnorm_wav(pre, out_wav, spec.target_lufs, sr=sr)
        pre.unlink(missing_ok=True)
    else:
        pre.replace(out_wav)
    return out_wav
