"""Studio V2.1 narration engine: Kokoro (offline) / edge-tts / Windows SAPI with word-level timings.

Every line is cached by a hash of (backend, voice, settings, text), so re-renders and
single-shot edits only re-synthesize the lines that changed.
"""

from __future__ import annotations

import asyncio
import difflib
import hashlib
import json
import pathlib
import re
import subprocess
import wave
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from .schema import AudioSpec

STUDIO = pathlib.Path(__file__).resolve().parent
KOKORO_PY = pathlib.Path.home() / ".venvs" / "kokoro" / "Scripts" / "python.exe"
KOKORO_WORKER = STUDIO / "workers" / "kokoro_worker.py"
KOKORO_VOICES = next(
    iter((pathlib.Path.home() / ".cache" / "huggingface" / "hub" / "models--hexgrad--Kokoro-82M" / "snapshots").glob("*/voices")),
    None,
)
DOSTI_DIR = STUDIO.parent / "DostiStudio"
SR = 48000
DEVANAGARI = re.compile(r"[\u0900-\u097F]")
CACHE_VERSION = "t2"
# Measured 2026-12-24 with faster-whisper on isolated lines: Kokoro's duration-derived word starts lag
# the audible word by ~85 ms (edge WordBoundary: ~20 ms). Shift so highlights land on the sound.
TIMING_SHIFT = {"kokoro": -0.075, "edge": -0.01, "sapi": 0.0}

Word = Tuple[str, float, float]


@dataclass
class VOResult:
    id: str
    wav: pathlib.Path          # mono 48 kHz, leading/trailing silence trimmed, loudness-matched
    duration: float
    words: List[Word] = field(default_factory=list)  # display words with (start, end) seconds from wav start
    backend: str = ""


# ---------------------------------------------------------------- helpers
def is_hindi(text: str) -> bool:
    return bool(DEVANAGARI.search(text))


def _read_wav_mono(path: pathlib.Path) -> Tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr, ch, n = wf.getframerate(), wf.getnchannels(), wf.getnframes()
        raw = np.frombuffer(wf.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        raw = raw.reshape(-1, ch).mean(axis=1)
    return raw, sr


def _write_wav_mono(path: pathlib.Path, x: np.ndarray, sr: int = SR) -> None:
    pcm = (np.clip(x, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _voice_polish(src: pathlib.Path, dst: pathlib.Path) -> None:
    """Broadcast-style voice EQ (no silence removal: timing must stay aligned)."""
    af = "highpass=f=70,equalizer=f=175:t=q:w=1.0:g=2.4,equalizer=f=3100:t=q:w=1.2:g=1.8,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120"
    subprocess.run(
        ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(src), "-af", af, "-ar", str(SR), "-ac", "1", str(dst)],
        check=True,
    )


def _trim_and_level(x: np.ndarray, thresh_db: float = -42.0) -> Tuple[np.ndarray, float]:
    """Trim silence at both ends (returns seconds removed at the start) and match loudness."""
    env = np.convolve(np.abs(x), np.ones(240) / 240, mode="same")
    th = 10 ** (thresh_db / 20)
    idx = np.flatnonzero(env > th)
    if idx.size == 0:
        return x, 0.0
    a = max(0, idx[0] - int(0.03 * SR))
    b = min(len(x), idx[-1] + int(0.08 * SR))
    y = x[a:b]
    rms = float(np.sqrt(np.mean(y ** 2))) + 1e-6
    y = np.tanh(y * (0.15 / rms) * 1.05) * 0.97
    return y.astype(np.float32), a / SR


def estimate_words(text: str, duration: float) -> List[Word]:
    """Fallback timing: weight words by length; punctuation adds a short pause."""
    toks = text.split()
    if not toks:
        return []
    weights = [len(re.sub(r"\W", "", t)) + 1.5 + (2.5 if re.search(r"[,;:।.!?]$", t) else 0.0) for t in toks]
    total = sum(weights)
    out, t = [], 0.0
    for tok, w in zip(toks, weights):
        d = duration * w / total
        out.append((tok, t, t + d * 0.92))
        t += d
    return out


def _norm(w: str) -> str:
    return re.sub(r"[^\w\u0900-\u097F]", "", w.lower())


def _spread(words: Sequence[str], t0: float, t1: float) -> List[Word]:
    """Share [t0, t1] between words in proportion to their length."""
    wts = [len(_norm(w)) + 1 for w in words]
    tot = float(sum(wts)) or 1.0
    out, t = [], t0
    for w, k in zip(words, wts):
        d = (t1 - t0) * k / tot
        out.append((w, t, t + d))
        t += d
    return out


def map_words(display: str, timed: Sequence[Word], duration: float) -> List[Word]:
    """Map spoken-word timings onto the caption words.

    Identical counts -> one-to-one. Otherwise words that match after normalisation are anchors
    with exact times, and the differing spans in between (e.g. "14%" vs "चौदह प्रतिशत") share
    the time of the spoken span they replace.
    """
    disp = display.split()
    if not disp:
        return []
    if not timed:
        return estimate_words(display, duration)
    if len(disp) == len(timed):
        return [(w, s, e) for w, (_, s, e) in zip(disp, timed)]
    if not any(w for w, _, _ in timed):  # no spoken text available -> position mapping
        src_w = [1] * len(timed)
        src_pos = np.concatenate([[0], np.cumsum(src_w)]) / len(timed)
        src_t = np.array([timed[0][1]] + [e for _, _, e in timed])
        dl = [len(w) + 1 for w in disp]
        dpos = np.concatenate([[0], np.cumsum(dl)]) / sum(dl)
        times = np.interp(dpos, src_pos, src_t)
        return [(w, float(times[i]), float(times[i + 1]) - 0.02) for i, w in enumerate(disp)]
    sm = difflib.SequenceMatcher(a=[_norm(w) for w in disp], b=[_norm(w) for w, _, _ in timed], autojunk=False)
    out: List[Word] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            out += [(disp[i1 + k], timed[j1 + k][1], timed[j1 + k][2]) for k in range(i2 - i1)]
        elif tag == "replace":
            out += _spread(disp[i1:i2], timed[j1][1], timed[j2 - 1][2])
        elif tag == "delete":  # caption-only words: flash them at the boundary
            t = out[-1][2] if out else timed[j1][1] if j1 < len(timed) else 0.0
            out += [(w, t, t + 0.05) for w in disp[i1:i2]]
        # "insert" = spoken words not shown in the caption: nothing to place
    return out


def _key(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- backends
def _kokoro_voice_arg(voice: str) -> str:
    if KOKORO_VOICES is not None and (KOKORO_VOICES / f"{voice}.pt").exists():
        return voice
    for cand in (pathlib.Path(voice), DOSTI_DIR / f"{voice}.pt"):
        if cand.suffix == ".pt" and cand.exists():
            return str(cand)
    raise RuntimeError(f"Kokoro voice '{voice}' not found in HF cache or DostiStudio")


def _kokoro_batch(items: List[Tuple[str, str, pathlib.Path]], audio: AudioSpec, lang_code: str) -> Dict[str, Tuple[pathlib.Path, List[Word]]]:
    if not KOKORO_PY.exists():
        raise RuntimeError(f"Kokoro venv missing: {KOKORO_PY}")
    cfg_path = items[0][2].parent / "_kokoro_job.json"
    cfg = {
        "lang_code": lang_code,
        "voice": _kokoro_voice_arg(audio.kokoro_voice),
        "speed": audio.kokoro_speed,
        "lines": [{"id": i, "text": t, "out": str(p)} for i, t, p in items],
    }
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([str(KOKORO_PY), "-u", str(KOKORO_WORKER), str(cfg_path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"Kokoro worker failed:\n{r.stderr[-1500:]}")
    out = {}
    for i, _, p in items:
        meta = json.loads(pathlib.Path(str(p) + ".json").read_text(encoding="utf-8"))
        out[i] = (p, [(w, float(s), float(e)) for w, s, e in meta["words"]])
    return out


async def _edge_one(text: str, voice: str, rate: str, pitch: str, mp3: pathlib.Path) -> List[Word]:
    import edge_tts

    last = None
    for attempt in range(4):
        try:
            words: List[Word] = []
            comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
            with mp3.open("wb") as f:
                async for ch in comm.stream():
                    if ch["type"] == "audio":
                        f.write(ch["data"])
                    elif ch["type"] == "WordBoundary":
                        s = ch["offset"] / 1e7
                        words.append((ch["text"], s, s + ch["duration"] / 1e7))
            return words
        except Exception as e:  # transient service errors are common
            last = e
            await asyncio.sleep(1.0 + attempt)
    raise RuntimeError(f"edge-tts failed ({voice}): {last}")


def _sapi_one(text: str, wav: pathlib.Path) -> None:
    """Windows built-in offline voice; last-resort fallback for English."""
    ps = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.SetOutputToWaveFile('{wav}'); $s.Rate = 0; "
        "$s.Speak([Console]::In.ReadToEnd()); $s.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], input=text, text=True, encoding="utf-8", check=True, capture_output=True)


# ---------------------------------------------------------------- public API
def backend_chain(audio: AudioSpec, sample_text: str) -> List[str]:
    pref = audio.tts.lower().strip()
    hindi = is_hindi(sample_text)
    if pref == "auto":
        return ["kokoro", "edge"] if hindi else ["edge", "sapi"]
    chain = [pref] + [b for b in (["kokoro", "edge"] if hindi else ["edge", "sapi"]) if b != pref]
    if hindi:
        chain = [b for b in chain if b != "sapi"]
    return chain


def _finish(lid: str, wav: pathlib.Path, dur: float, raw_words, display: str, backend: str) -> VOResult:
    """Calibrate raw spoken-word timings and map them onto the caption words."""
    sh = TIMING_SHIFT.get(backend, 0.0)
    timed = [(w, min(dur, max(0.0, s + sh)), min(dur, max(0.0, e + sh))) for w, s, e in raw_words]
    return VOResult(lid, wav, dur, map_words(display, timed, dur), backend)


def synthesize(lines: Sequence[Tuple[str, str, str]], audio: AudioSpec, out_dir: pathlib.Path, log=print) -> Dict[str, VOResult]:
    """lines = [(id, speak_text, display_text)] -> {id: VOResult}. Cached per line."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cache = out_dir / "tts_cache"
    cache.mkdir(exist_ok=True)
    results: Dict[str, VOResult] = {}
    if not lines:
        return results
    chain = backend_chain(audio, " ".join(t for _, t, _ in lines))

    def cfg_for(b: str):
        if b == "kokoro":
            return (b, audio.kokoro_voice, audio.kokoro_speed)
        if b == "edge":
            return (b, audio.voice, audio.rate, audio.pitch)
        return (b,)

    pending = list(lines)
    for b in chain:
        if not pending:
            break
        todo = []
        for lid, speak, disp in pending:
            k = _key(CACHE_VERSION, cfg_for(b), speak)  # display text is not part of the voice
            meta_p = cache / f"{k}.json"
            if meta_p.exists():
                m = json.loads(meta_p.read_text(encoding="utf-8"))
                results[lid] = _finish(lid, cache / f"{k}.wav", m["duration"], m["raw_words"], disp or speak, b)
            else:
                todo.append((lid, speak, disp, k))
        if todo:
            log(f"[TTS] {b}: synthesizing {len(todo)} line(s)")
        try:
            raw: Dict[str, Tuple[pathlib.Path, List[Word]]] = {}
            if b == "kokoro" and todo:
                raw = _kokoro_batch([(lid, sp, cache / f"{k}_raw.wav") for lid, sp, _, k in todo], audio, "h" if is_hindi(todo[0][1]) else "a")
            elif b == "edge":
                for lid, sp, _, k in todo:
                    mp3 = cache / f"{k}_raw.mp3"
                    raw[lid] = (mp3, asyncio.run(_edge_one(sp, audio.voice, audio.rate, audio.pitch, mp3)))
            elif b == "sapi":
                for lid, sp, _, k in todo:
                    w = cache / f"{k}_raw.wav"
                    _sapi_one(sp, w)
                    raw[lid] = (w, [])
            for lid, sp, disp, k in todo:
                src, words = raw[lid]
                polished = cache / f"{k}_eq.wav"
                _voice_polish(src, polished)
                x, _ = _read_wav_mono(polished)
                y, lead = _trim_and_level(x)
                dur = len(y) / SR
                words = [(w, s - lead, e - lead) for w, s, e in words]  # raw spoken-word times on the trimmed wav
                _write_wav_mono(cache / f"{k}.wav", y)
                (cache / f"{k}.json").write_text(json.dumps({"duration": dur, "raw_words": words, "backend": b, "speak": sp},
                                                            ensure_ascii=False), encoding="utf-8")
                for tmp in (src, polished, pathlib.Path(str(src) + ".json")):
                    tmp.unlink(missing_ok=True)
                results[lid] = _finish(lid, cache / f"{k}.wav", dur, words, disp or sp, b)
            pending = [p for p in pending if p[0] not in results]
        except Exception as e:
            log(f"[TTS] {b} unavailable ({str(e).splitlines()[0][:160]}); trying next backend")
            pending = [p for p in pending if p[0] not in results]
    if pending:
        raise RuntimeError(f"No TTS backend could voice: {[p[0] for p in pending]} (tried {chain})")
    return results
