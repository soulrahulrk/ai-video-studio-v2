"""Unified CLI for AI Video Production Studio V2.0."""

from __future__ import annotations

import argparse
import sys
import json
import pathlib

from .audio import build_master_audio
from .doctor import print_doctor_report, run_doctor
from .engines import get_engine
from .ingest import ingest_to_spec, scaffold_reel
from .qc import compare_reports, make_side_by_side_comparison, probe_video
from .schema import ProjectSpec


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(prog="studio_v2", description="AI Video Production Studio V2.0")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="Audit GPU, RAM, runtimes, engines, and licenses")

    p_ing = sub.add_parser("ingest", help="Convert prompt/PDF/TXT/CSV/images to ProjectSpec JSON")
    p_ing.add_argument("--name", required=True)
    p_ing.add_argument("--work-dir", required=True)
    p_ing.add_argument("--output-mp4", required=True)
    p_ing.add_argument("--spec-out", required=True)
    p_ing.add_argument("--prompt", default="")
    p_ing.add_argument("--source", default="")
    p_ing.add_argument("--images", default="")
    p_ing.add_argument("--engine", default="pyqt6")
    p_ing.add_argument("--voice", default="hi-IN-MadhurNeural")
    p_ing.add_argument("--mood", default="edu_calm")
    p_ing.add_argument("--duration", type=float, default=30.0)

    p_ren = sub.add_parser("render", help="Build audio (optional) and render a ProjectSpec")
    p_ren.add_argument("spec")
    p_ren.add_argument("--probe", action="store_true")
    p_ren.add_argument("--skip-audio", action="store_true")
    p_ren.add_argument("--audio-file", default="")

    p_reel = sub.add_parser("reel", help="One-command AI reel: narration -> auto-timing -> [AI clips] -> render -> QC")
    p_reel.add_argument("spec")
    p_reel.add_argument("--probe", action="store_true", help="Render a contact sheet of key frames only (fast)")
    p_reel.add_argument("--mode", default="balanced", choices=["fast", "balanced", "cinema"])
    p_reel.add_argument("--gen-ai", action="store_true", help="Generate missing local LTX AI clips first (GPU, minutes)")
    p_reel.add_argument("--no-audio", action="store_true")

    p_gen = sub.add_parser("gen-ai", help="Only generate the local LTX AI clips for a reel spec")
    p_gen.add_argument("spec")

    p_sc = sub.add_parser("scaffold", help="Script/notes + media folder -> shot-based reel spec JSON")
    p_sc.add_argument("--name", required=True)
    p_sc.add_argument("--spec-out", required=True)
    p_sc.add_argument("--output-mp4", required=True)
    p_sc.add_argument("--work-dir", default="")
    p_sc.add_argument("--prompt", default="", help="Narration text (one paragraph per shot)")
    p_sc.add_argument("--source", default="", help="TXT/MD/PDF/CSV file with the narration")
    p_sc.add_argument("--media", default="", help="Folder of images/clips, assigned to shots in name order")
    p_sc.add_argument("--tts", default="auto", choices=["auto", "kokoro", "edge", "sapi"])
    p_sc.add_argument("--voice", default="en-US-AndrewNeural", help="edge-tts voice")
    p_sc.add_argument("--kokoro-voice", default="hm_omega")
    p_sc.add_argument("--mood", default="edu_calm")
    p_sc.add_argument("--grade", default="warm_doc")
    p_sc.add_argument("--landscape", action="store_true", help="1920x1080 instead of 1080x1920")

    p_pr = sub.add_parser("probe-mp4", help="Inspect MP4 metadata and EBU R128 loudness")
    p_pr.add_argument("mp4")

    p_cmp = sub.add_parser("compare", help="Generate V1 vs V2 JSON report & side-by-side contact sheet")
    p_cmp.add_argument("v1_mp4")
    p_cmp.add_argument("v2_mp4")
    p_cmp.add_argument("--sheet", required=True)
    p_cmp.add_argument("--report", required=True)

    args = ap.parse_args()

    if args.cmd == "doctor":
        print_doctor_report(run_doctor())
        return

    if args.cmd == "ingest":
        spec = ingest_to_spec(
            name=args.name,
            work_dir=args.work_dir,
            output_mp4=args.output_mp4,
            prompt=args.prompt,
            source_path=pathlib.Path(args.source) if args.source else None,
            image_dir=pathlib.Path(args.images) if args.images else None,
            engine=args.engine,
            voice=args.voice,
            mood=args.mood,
            duration_s=args.duration,
        )
        out = spec.save(pathlib.Path(args.spec_out))
        print(f"Saved ProjectSpec -> {out}")
        return

    if args.cmd == "reel" or (args.cmd == "render" and ProjectSpec.load(pathlib.Path(args.spec)).is_reel):
        from .reel import make_reel
        rep = make_reel(pathlib.Path(args.spec), mode=getattr(args, "mode", "balanced"), probe=args.probe,
                        gen_ai=getattr(args, "gen_ai", False), no_audio=getattr(args, "no_audio", False) or getattr(args, "skip_audio", False))
        print(json.dumps(rep, indent=2, ensure_ascii=False))
        return

    if args.cmd == "gen-ai":
        from .ai_video import generate_ai_clips
        outs = generate_ai_clips(ProjectSpec.load(pathlib.Path(args.spec)))
        print("\n".join(str(o) for o in outs) or "nothing to generate")
        return

    if args.cmd == "scaffold":
        out = pathlib.Path(args.spec_out)
        spec = scaffold_reel(
            name=args.name,
            work_dir=args.work_dir or str(out.parent),
            output_mp4=args.output_mp4,
            prompt=args.prompt,
            source_path=pathlib.Path(args.source) if args.source else None,
            image_dir=pathlib.Path(args.media) if args.media else None,
            tts=args.tts, voice=args.voice, kokoro_voice=args.kokoro_voice,
            mood=args.mood, grade=args.grade, landscape=args.landscape,
        )
        spec.save(out)
        print(f"Saved reel spec ({len(spec.shots)} shots) -> {out}")
        print(f"Next: python -m studio_v2.cli reel \"{out}\" --probe")
        return

    if args.cmd == "render":
        spec = ProjectSpec.load(pathlib.Path(args.spec))
        aud_wav = pathlib.Path(args.audio_file) if args.audio_file else None
        if not args.probe and not args.skip_audio and aud_wav is None and spec.audio.lines:
            aud_wav = build_master_audio(spec.audio, spec.render.duration_s, pathlib.Path(spec.work_dir) / "audio")
            print(f"[Audio V2] Master ready -> {aud_wav}", flush=True)
        elif aud_wav is None:
            cand = pathlib.Path(spec.work_dir) / "audio" / "master_v2.wav"
            if cand.exists():
                aud_wav = cand
        eng = get_engine(spec.render.engine)
        res = eng.render(spec, audio_wav=aud_wav, probe_only=args.probe)
        print(f"[Studio V2] Output -> {res}")
        return

    if args.cmd == "probe-mp4":
        print(json.dumps(probe_video(pathlib.Path(args.mp4)), indent=2))
        return

    if args.cmd == "compare":
        rep = compare_reports(pathlib.Path(args.v1_mp4), pathlib.Path(args.v2_mp4), pathlib.Path(args.report))
        sheet = make_side_by_side_comparison(
            pathlib.Path(args.v1_mp4),
            pathlib.Path(args.v2_mp4),
            pathlib.Path(args.sheet),
            timestamps=[0.4, 5.2, 15.0, 25.0, 29.2],
        )
        print(json.dumps(rep, indent=2))
        print(f"Side-by-side sheet -> {sheet}")


if __name__ == "__main__":
    main()
