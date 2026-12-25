import asyncio
import json
import pathlib
import subprocess
import wave
import edge_tts
import numpy as np
from scipy import signal

PROJ = pathlib.Path(r"c:\Users\rahul\Videos\gta\haryana-kisan")
AUD = PROJ / "audio"
AUD.mkdir(parents=True, exist_ok=True)

SR = 48000
DUR = 30.0
N = int(SR * DUR)

# Dignified, warm, emotional Hindi documentary voice
VOICE = "hi-IN-MadhurNeural"
RATE = "-6%"
PITCH = "-4Hz"

LINES = [
    ("vo1", 0.28, "थाली की हर रोटी के पीछे..."),
    ("vo2", 3.15, "सूरज से पहले जागता है, हरियाणा का किसान।"),
    ("vo3", 7.80, "देश की सिर्फ डेढ़ प्रतिशत धरती..."),
    ("vo4", 11.40, "फिर भी पूरे देश का चौदह प्रतिशत अन्न, हरियाणा देता है।"),
    ("vo5", 16.95, "सिरसा से करनाल तक, पसीना बनकर सोना उगता है।"),
    ("vo6", 22.25, "तेईस दिसम्बर, किसान दिवस। हरियाणा के हर किसान को शत् शत् नमन।"),
]

# Crisp display subtitles (Devanagari matching spoken lines)
SUB_TEXT = [
    "थाली की हर रोटी के पीछे...",
    "सूरज से पहले जागता है, हरियाणा का किसान।",
    "देश की सिर्फ 1.4% धरती...",
    "फिर भी ~14% अन्न, हरियाणा देता है।",
    "सिरसा से करनाल तक, पसीना सोना बनता है।",
    "23 दिसम्बर · किसान दिवस। हर किसान को नमन।",
]

async def synth_vo():
    vo_meta = []
    vo_track = np.zeros(N, dtype=np.float32)
    for idx, (lid, start_s, text) in enumerate(LINES):
        mp3 = AUD / f"{lid}.mp3"
        wav = AUD / f"{lid}.wav"
        for attempt in range(4):
            try:
                comm = edge_tts.Communicate(text, VOICE, rate=RATE, pitch=PITCH)
                await comm.save(str(mp3))
                break
            except Exception as e:
                print(f"Retry {lid} #{attempt}: {e}")
                await asyncio.sleep(1.0)
        af = (
            "silenceremove=start_periods=1:start_threshold=-45dB,"
            "areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
            "highpass=f=70,equalizer=f=175:t=q:w=1.0:g=2.8,equalizer=f=3100:t=q:w=1.2:g=1.8"
        )
        subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(mp3), "-af", af, "-ar", str(SR), "-ac", "1", str(wav)],
            check=True,
        )
        mp3.unlink(missing_ok=True)
        with wave.open(str(wav), "rb") as wf:
            raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        dur_s = len(raw) / SR
        rms = float(np.sqrt(np.mean(raw ** 2))) + 1e-6
        raw = np.tanh(raw * (0.145 / rms) * 1.1)
        i0 = int(round(start_s * SR))
        i1 = min(N, i0 + len(raw))
        vo_track[i0:i1] += raw[:i1 - i0]
        vo_meta.append({
            "id": lid, "start": start_s, "end": round(start_s + dur_s, 3),
            "duration": round(dur_s, 3), "text": SUB_TEXT[idx],
        })
        print(f"VO {lid}: {start_s:.2f}s -> {start_s + dur_s:.2f}s ({dur_s:.2f}s) | {SUB_TEXT[idx]}")
    (AUD / "vo_timing.json").write_text(json.dumps(vo_meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return vo_track

def add_st(buf, t0, sig, pan=0.0, gain=1.0):
    i0 = int(round(t0 * SR))
    if i0 < 0 or i0 >= N:
        return
    i1 = min(N, i0 + len(sig))
    seg = sig[:i1 - i0] * gain
    lg = np.sqrt(0.5 * (1.0 - np.clip(pan, -1, 1)))
    rg = np.sqrt(0.5 * (1.0 + np.clip(pan, -1, 1)))
    buf[0, i0:i1] += seg * lg
    buf[1, i0:i1] += seg * rg

def build_indian_score():
    rng = np.random.default_rng(2312)
    buf = np.zeros((2, N), dtype=np.float32)
    t = np.arange(N, dtype=np.float32) / SR
    k_lp = np.exp(-np.arange(200) / 45.0); k_lp /= k_lp.sum()

    # 1. Immediate warm cinematic opening bass impact (0.00s) + subtle rural wind
    nb = int(1.6 * SR); ub = np.arange(nb) / SR
    f0 = 105.0 * np.exp(-ub * 6.0) + 36.7
    boom = np.sin(2 * np.pi * np.cumsum(f0) / SR) * np.exp(-ub * 2.4)
    add_st(buf, 0.0, boom, 0.0, 0.62)

    wind = np.convolve(rng.normal(0, 1, N), k_lp, mode="same")
    wind_env = 0.045 + 0.02 * np.sin(2 * np.pi * 0.15 * t)
    buf[0] += wind * wind_env
    buf[1] += np.roll(wind, 800) * wind_env

    # Soft heartbeat (0.65, 1.55, 2.45s) — emotional hook!
    for ht in [0.65, 1.55, 2.45]:
        for off, g in [(0.0, 0.34), (0.14, 0.18)]:
            nh = int(0.18 * SR); uh = np.arange(nh) / SR
            fh = 58.0 * np.exp(-uh * 16) + 34.0
            hb = np.sin(2 * np.pi * np.cumsum(fh) / SR) * np.exp(-uh * 18)
            add_st(buf, ht + off, hb, 0.0, g)

    # 2. Warm Tanpura-style drone (Sa=D2 73.4Hz, Pa=A2 110Hz, Sa=D3 146.8Hz)
    tanpura = (
        0.48 * np.sin(2 * np.pi * 73.42 * t)
        + 0.28 * np.sin(2 * np.pi * 110.0 * t) * (0.72 + 0.28 * np.sin(2 * np.pi * 0.24 * t))
        + 0.16 * np.sin(2 * np.pi * 146.83 * t) * (0.68 + 0.32 * np.sin(2 * np.pi * 0.35 * t + 1.1))
        + 0.08 * np.sin(2 * np.pi * 220.0 * t)
    )
    t_env = np.clip(t / 1.5, 0, 1) * np.clip((DUR - t) / 1.8, 0, 1)
    buf[0] += tanpura * t_env * 0.11
    buf[1] += tanpura * t_env * 0.11

    # 3. Expressive Bansuri (Indian bamboo flute) melody in Raag Bhupali (D E F# A B D)
    # Emotional soulful phrase rising smoothly into the Kisan Diwas sunset!
    melody = [
        (3.0, 2.2, 62), (5.3, 1.9, 64), (7.3, 2.1, 66),
        (9.6, 2.6, 69), (12.4, 2.1, 66), (14.7, 2.2, 64),
        (17.1, 2.4, 69), (19.6, 2.0, 71), (21.8, 2.8, 74),
        (24.8, 3.6, 69), (27.6, 2.2, 62),
    ]
    for st, dur_n, midi in melody:
        nn = int(dur_n * SR); un = np.arange(nn) / SR
        fq = 440.0 * 2 ** ((midi - 69) / 12.0)
        vib = 1.0 + 0.0055 * np.sin(2 * np.pi * 5.2 * un) * np.clip(un / 0.5, 0, 1)
        ph = 2 * np.pi * np.cumsum(fq * vib) / SR
        flute = 0.72 * np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.06 * np.sin(3 * ph)
        breath = np.convolve(rng.normal(0, 1, nn), k_lp, mode="same") * 0.09
        env = np.sin(np.pi * np.clip(un / dur_n, 0, 1)) ** 0.75 * np.clip(un / 0.18, 0, 1)
        add_st(buf, st, (flute + breath) * env, -0.15 if midi % 2 == 0 else 0.15, 0.145)

    # 4. Warm emotional string pad swell peaking during 21.5 -> 28.5s sunset finale!
    chords = [(0.5, 8.0, [50, 57, 62, 66]), (8.0, 9.0, [52, 59, 64, 69]), (16.5, 13.5, [50, 57, 62, 66, 74])]
    for st, cd, notes in chords:
        nc = min(int(cd * SR), N - int(st * SR))
        if nc <= 0:
            continue
        uc = np.arange(nc) / SR
        cenv = np.sin(np.pi * np.clip(uc / cd, 0, 1)) ** 1.15
        lift = 1.45 if st > 15 else 0.9
        for j, m in enumerate(notes):
            fq = 440.0 * 2 ** ((m - 69) / 12.0)
            pad = (np.sin(2 * np.pi * fq * 0.997 * uc) + np.sin(2 * np.pi * fq * 1.003 * uc)) * 0.5
            add_st(buf, st, pad * cenv, -0.45 + j * 0.25, 0.048 * lift)

    # 5. Soft temple/bronze tribute chime right on 23 December Kisan Diwas stamp (22.3s) & golden finale (27.2s)
    for ct in [22.25, 27.20]:
        nc = int(3.0 * SR); uc = np.arange(nc) / SR
        chime = (np.sin(2 * np.pi * 587.3 * uc) + 0.4 * np.sin(2 * np.pi * 1174.7 * uc) * np.exp(-uc * 2.0) + 0.2 * np.sin(2 * np.pi * 1762.0 * uc) * np.exp(-uc * 3.5)) * np.exp(-uc * 1.35)
        add_st(buf, ct, chime, 0.1, 0.11)

    sos = signal.butter(2, 5200, btype="lowpass", fs=SR, output="sos")
    buf[0] = signal.sosfilt(sos, buf[0])
    buf[1] = signal.sosfilt(sos, buf[1])
    return buf

async def main():
    vo = await synth_vo()
    bed = build_indian_score()

    # Smooth sidechain ducking so emotional Hindi narration stays crystal clear!
    win = int(0.18 * SR)
    vo_env = np.convolve(np.abs(vo), np.ones(win) / win, mode="same")
    duck = 1.0 - 0.52 * np.clip(vo_env * 8.0, 0.0, 1.0)

    mix = np.zeros((2, N), dtype=np.float32)
    mix[0] = vo * 0.94 + bed[0] * duck * 0.85
    mix[1] = vo * 0.94 + bed[1] * duck * 0.85
    mix = np.tanh(mix * 1.12)
    pk = float(np.max(np.abs(mix)))
    if pk > 0:
        mix *= (0.89 / pk)

    # Gentle fade-out last 1.2s
    fo = int(1.2 * SR)
    mix[:, -fo:] *= np.linspace(1.0, 0.0, fo)

    out_wav = AUD / "haryana_master.wav"
    pcm = (np.clip(mix.T, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Master soundtrack ready: {out_wav} ({DUR:.2f}s stereo 48kHz)")

if __name__ == "__main__":
    asyncio.run(main())
