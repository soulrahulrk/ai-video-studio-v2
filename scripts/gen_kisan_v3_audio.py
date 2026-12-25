"""Build upgraded V3 Cinema master soundtrack for Haryana Kisan Diwas 2026 (₹0, 48 kHz stereo)."""

import asyncio
import json
import pathlib
import subprocess
import wave

import edge_tts
import numpy as np
from scipy import signal

OUT_DIR = pathlib.Path(r"c:\Users\rahul\Videos\gta\studio_v2\projects\haryana_kisan_v3\audio")
OUT_DIR.mkdir(parents=True, exist_ok=True)

SR = 48000
DUR = 30.0
N = int(SR * DUR)

VOICE = "hi-IN-MadhurNeural"
RATE = "-6%"
PITCH = "-4Hz"

LINES = [
    ("vo1", 0.25, "थाली की हर रोटी के पीछे...", "थाली की हर रोटी के पीछे..."),
    ("vo2", 3.25, "सूरज से पहले जागता है, हरियाणा का किसान।", "सूरज से पहले जागता है, हरियाणा का किसान।"),
    ("vo3", 8.00, "देश की सिर्फ डेढ़ प्रतिशत धरती...", "देश की सिर्फ 1.4% धरती..."),
    ("vo4", 11.50, "फिर भी पूरे देश का चौदह प्रतिशत अन्न, हरियाणा देता है।", "फिर भी ~14% अन्न, हरियाणा देता है।"),
    ("vo5", 17.05, "सिरसा से करनाल तक, पसीना बनकर सोना उगता है।", "सिरसा से करनाल तक, पसीना सोना बनता है।"),
    ("vo6", 22.30, "तेईस दिसम्बर, किसान दिवस। हरियाणा के हर किसान को शत् शत् नमन।", "23 दिसम्बर · किसान दिवस। हर किसान को नमन।"),
]


def add_st(buf, t0, sig, pan=0.0, gain=1.0):
    i0 = int(round(t0 * SR))
    if i0 < 0 or i0 >= N:
        return
    i1 = min(N, i0 + len(sig))
    seg = sig[: i1 - i0] * gain
    lg = np.sqrt(0.5 * (1.0 - np.clip(pan, -1.0, 1.0)))
    rg = np.sqrt(0.5 * (1.0 + np.clip(pan, -1.0, 1.0)))
    buf[0, i0:i1] += seg * lg
    buf[1, i0:i1] += seg * rg


async def synth_vo():
    vo = np.zeros(N, dtype=np.float32)
    meta = []
    for lid, st, speak, disp in LINES:
        mp3 = OUT_DIR / f"{lid}.mp3"
        wav = OUT_DIR / f"{lid}.wav"
        for att in range(4):
            try:
                await edge_tts.Communicate(speak, VOICE, rate=RATE, pitch=PITCH).save(str(mp3))
                break
            except Exception:
                await asyncio.sleep(0.8)
        af = (
            "silenceremove=start_periods=1:start_threshold=-45dB,"
            "areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
            "highpass=f=68,equalizer=f=165:t=q:w=1.0:g=3.2,equalizer=f=3200:t=q:w=1.2:g=2.0"
        )
        subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(mp3), "-af", af, "-ar", str(SR), "-ac", "1", str(wav)],
            check=True,
        )
        mp3.unlink(missing_ok=True)
        with wave.open(str(wav), "rb") as wf:
            raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        d = len(raw) / SR
        rms = float(np.sqrt(np.mean(raw ** 2))) + 1e-6
        raw = np.tanh(raw * (0.15 / rms) * 1.1)
        i0 = int(round(st * SR))
        i1 = min(N, i0 + len(raw))
        vo[i0:i1] += raw[: i1 - i0]
        meta.append({"id": lid, "start": st, "end": round(st + d, 3), "duration": round(d, 3), "text": disp})
    (OUT_DIR / "vo_timing.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return vo


def build_score():
    rng = np.random.default_rng(202612)
    buf = np.zeros((2, N), dtype=np.float32)
    t = np.arange(N, dtype=np.float32) / SR
    k_lp = np.exp(-np.arange(220) / 48.0)
    k_lp /= k_lp.sum()

    # Opening cinematic bass impact
    nb = int(1.8 * SR)
    ub = np.arange(nb) / SR
    f0 = 112.0 * np.exp(-ub * 5.8) + 36.0
    boom = np.sin(2 * np.pi * np.cumsum(f0) / SR) * np.exp(-ub * 2.2)
    add_st(buf, 0.0, boom, 0.0, 0.68)

    # Gentle rural December morning breeze
    wind = np.convolve(rng.normal(0, 1, N), k_lp, mode="same")
    wenv = 0.044 + 0.022 * np.sin(2 * np.pi * 0.16 * t)
    buf[0] += wind * wenv
    buf[1] += np.roll(wind, 900) * wenv

    # Subtle trickling tubewell water shimmer during sarson_dawn scene (3.15 -> 7.6s)!
    w_sos = signal.butter(3, [900, 3800], btype="bandpass", fs=SR, output="sos")
    water_n = int(4.6 * SR)
    uw = np.arange(water_n) / SR
    water = signal.sosfilt(w_sos, rng.normal(0, 1, water_n))
    water_env = np.sin(np.pi * np.clip(uw / 4.6, 0, 1)) ** 0.8 * (0.75 + 0.25 * np.sin(2 * np.pi * 5.5 * uw))
    add_st(buf, 3.1, water * water_env, -0.35, 0.055)

    # Soft emotional heartbeats (opening hook)
    for ht in [0.62, 1.50, 2.38]:
        for off, g in [(0.0, 0.34), (0.14, 0.18)]:
            nh = int(0.18 * SR)
            uh = np.arange(nh) / SR
            fh = 58.0 * np.exp(-uh * 16) + 34.0
            hb = np.sin(2 * np.pi * np.cumsum(fh) / SR) * np.exp(-uh * 18)
            add_st(buf, ht + off, hb, 0.0, g)

    # Warm Tanpura drone (D2/A2/D3/A3)
    tanpura = (
        0.46 * np.sin(2 * np.pi * 73.42 * t)
        + 0.28 * np.sin(2 * np.pi * 110.0 * t) * (0.72 + 0.28 * np.sin(2 * np.pi * 0.22 * t))
        + 0.17 * np.sin(2 * np.pi * 146.83 * t) * (0.68 + 0.32 * np.sin(2 * np.pi * 0.34 * t + 1.0))
        + 0.09 * np.sin(2 * np.pi * 220.0 * t)
    )
    te = np.clip(t / 1.4, 0, 1) * np.clip((DUR - t) / 1.6, 0, 1)
    buf[0] += tanpura * te * 0.12
    buf[1] += tanpura * te * 0.12

    # Warm dholak-inspired momentum pulse during map + wheat sections
    for bt in np.arange(7.8, 21.6, 1.08):
        npu = int(0.3 * SR)
        up = np.arange(npu) / SR
        pf = 118.0 * np.exp(-up * 10.5) + 62.0
        pulse = np.sin(2 * np.pi * np.cumsum(pf) / SR) * np.exp(-up * 9.0)
        add_st(buf, float(bt), pulse, -0.1 if int(bt * 2) % 2 == 0 else 0.1, 0.175)

    # Soulful Raag Bhupali Bansuri melody rising into sunset finale
    melody = [
        (3.0, 2.3, 62), (5.4, 2.0, 64), (7.5, 2.1, 66),
        (9.7, 2.6, 69), (12.5, 2.1, 66), (14.8, 2.2, 64),
        (17.1, 2.4, 69), (19.6, 2.1, 71), (21.9, 3.0, 74),
        (25.0, 3.5, 69), (27.7, 2.1, 62),
    ]
    for st, dn, midi in melody:
        nn = int(min(dn, DUR - st) * SR)
        un = np.arange(nn) / SR
        fq = 440.0 * 2 ** ((midi - 69) / 12.0)
        vib = 1.0 + 0.0058 * np.sin(2 * np.pi * 5.2 * un) * np.clip(un / 0.5, 0, 1)
        ph = 2 * np.pi * np.cumsum(fq * vib) / SR
        flute = 0.72 * np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.06 * np.sin(3 * ph)
        breath = np.convolve(rng.normal(0, 1, nn), k_lp, mode="same") * 0.095
        env = np.sin(np.pi * np.clip(un / dn, 0, 1)) ** 0.72 * np.clip(un / 0.18, 0, 1)
        add_st(buf, st, (flute + breath) * env, -0.14 if midi % 2 == 0 else 0.14, 0.165)

    # Lush string swell peaking into 22..29s sunset tribute
    chords = [(0.4, 8.0, [50, 57, 62, 66]), (8.0, 9.0, [52, 59, 64, 69]), (16.5, 13.5, [50, 57, 62, 66, 74])]
    for st, cd, notes in chords:
        nc = min(int(cd * SR), N - int(st * SR))
        uc = np.arange(nc) / SR
        cenv = np.sin(np.pi * np.clip(uc / cd, 0, 1)) ** 1.12
        lift = 1.55 if st > 15 else 0.92
        for j, m in enumerate(notes):
            fq = 440.0 * 2 ** ((m - 69) / 12.0)
            pad = (np.sin(2 * np.pi * fq * 0.9965 * uc) + np.sin(2 * np.pi * fq * 1.0035 * uc)) * 0.5
            add_st(buf, st, pad * cenv, -0.48 + j * 0.24, 0.052 * lift)

    # Soft bronze/temple tribute chimes
    for ct in [22.25, 27.15]:
        nc = int(3.2 * SR)
        uc = np.arange(nc) / SR
        chime = (
            np.sin(2 * np.pi * 587.3 * uc)
            + 0.44 * np.sin(2 * np.pi * 1174.7 * uc) * np.exp(-uc * 1.9)
            + 0.22 * np.sin(2 * np.pi * 1762.0 * uc) * np.exp(-uc * 3.4)
        ) * np.exp(-uc * 1.25)
        add_st(buf, ct, chime, 0.1, 0.135)

    # Smooth transition whooshes
    for wt in [1.45, 3.05, 7.45, 16.45, 21.75]:
        nw = int(0.75 * SR)
        uw = np.arange(nw) / SR
        noise = np.convolve(rng.normal(0, 1, nw), k_lp, mode="same")
        wenv = np.sin(np.pi * (uw / 0.75)) ** 2.1
        add_st(buf, wt, noise * wenv, 0.0, 0.22)

    sos = signal.butter(2, 5400, btype="lowpass", fs=SR, output="sos")
    buf[0] = signal.sosfilt(sos, buf[0])
    buf[1] = signal.sosfilt(sos, buf[1])
    return buf


async def main():
    vo = await synth_vo()
    bed = build_score()
    win = int(0.18 * SR)
    vo_env = np.convolve(np.abs(vo), np.ones(win) / win, mode="same")
    duck = 1.0 - 0.54 * np.clip(vo_env * 8.0, 0.0, 1.0)

    mix = np.zeros((2, N), dtype=np.float32)
    mix[0] = vo * 0.96 + bed[0] * duck * 0.88
    mix[1] = vo * 0.96 + bed[1] * duck * 0.88
    mix = np.tanh(mix * 1.12)
    pk = float(np.max(np.abs(mix)))
    if pk > 0:
        mix *= 0.89 / pk

    fo = int(1.3 * SR)
    mix[:, -fo:] *= np.linspace(1.0, 0.0, fo)

    out_wav = OUT_DIR / "kisan_v3_master.wav"
    pcm = (np.clip(mix.T, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"V3 Audio ready -> {out_wav}")


if __name__ == "__main__":
    asyncio.run(main())
