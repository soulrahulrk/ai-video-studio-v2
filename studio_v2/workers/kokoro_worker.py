"""Kokoro-82M TTS worker. Runs inside ~/.venvs/kokoro (CPU torch), fully offline.

Input JSON: {"lang_code": "h", "voice": "hm_omega" | "<path>.pt", "speed": 0.96,
             "lines": [{"id": "vo1", "text": "...", "out": "<wav path>"}]}
For each line writes a 24 kHz mono WAV and "<wav>.json" with word timings derived from the
model's own phoneme durations (pred_dur), so captions land exactly on the spoken words.
"""

import json
import os
import pathlib
import sys

os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
from kokoro import KPipeline  # noqa: E402

SR = 24000
FRAME = 600  # samples per predicted-duration unit (25 ms @ 24 kHz)


def words_from_result(r, vocab, offset_s):
    """Split the phoneme stream on spaces and sum pred_dur per word."""
    ps = [c for c in r.phonemes if c in vocab]
    d = r.output.pred_dur.numpy().astype(np.int64)
    if len(d) != len(ps) + 2:
        return []
    cum = np.concatenate([[0], np.cumsum(d)])  # cum[k] = start frame of token k
    words, start_tok = [], None
    for i, ch in enumerate(ps):
        tok = i + 1  # token 0 is the '^' boundary
        if ch == " ":
            if start_tok is not None:
                words.append((start_tok, tok - 1))
                start_tok = None
        elif start_tok is None:
            start_tok = tok
    if start_tok is not None:
        words.append((start_tok, len(ps)))
    out = []
    for a, b in words:
        out.append([offset_s + cum[a] * FRAME / SR, offset_s + cum[b + 1] * FRAME / SR])
    graphemes = r.graphemes.split()
    if len(graphemes) == len(out):
        return [[g, s, e] for g, (s, e) in zip(graphemes, out)]
    return [["", s, e] for s, e in out]  # caller re-maps by position


def main():
    cfg = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    pipe = KPipeline(lang_code=cfg.get("lang_code", "h"), repo_id="hexgrad/Kokoro-82M", device="cpu")
    vocab = pipe.model.vocab
    for ln in cfg["lines"]:
        chunks, words, offset = [], [], 0.0
        for r in pipe(ln["text"], voice=cfg["voice"], speed=float(cfg.get("speed", 1.0))):
            a = r.audio.numpy().reshape(-1)
            try:
                words += words_from_result(r, vocab, offset)
            except Exception as e:  # timing is a bonus; never fail the voice
                print(f"WARN timing {ln['id']}: {e}", flush=True)
            chunks.append(a)
            offset += len(a) / SR
        wav = np.concatenate(chunks) if chunks else np.zeros(2400, dtype=np.float32)
        out = pathlib.Path(ln["out"])
        out.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(out), wav, SR)
        pathlib.Path(str(out) + ".json").write_text(
            json.dumps({"words": words, "duration": len(wav) / SR}, ensure_ascii=False), encoding="utf-8"
        )
        print(f"KOKORO {ln['id']}: {len(wav) / SR:.2f}s, {len(words)} words", flush=True)


if __name__ == "__main__":
    main()
