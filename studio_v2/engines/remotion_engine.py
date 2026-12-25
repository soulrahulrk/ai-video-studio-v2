"""Engine B — Remotion (React + TypeScript) Rendering Adapter."""

from __future__ import annotations

import json
import pathlib
import subprocess
from typing import Any, Dict, Optional

from ..schema import ProjectSpec
from .base import BaseEngine

REMOTION_APP = pathlib.Path(r"c:\Users\rahul\Videos\gta\studio_v2\remotion_app")
CHROME_EXE = pathlib.Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")


class RemotionEngine(BaseEngine):
    name = "remotion"

    def capabilities(self) -> Dict[str, Any]:
        return {
            "engine": "remotion",
            "app_dir": str(REMOTION_APP),
            "installed": (REMOTION_APP / "node_modules").exists(),
            "chrome_available": CHROME_EXE.exists(),
            "license": "Free for individuals & companies <=3 employees; Company License required for 4+ employees",
            "install_cmd": f"cd \"{REMOTION_APP}\" && npm install",
            "best_for": [
                "Kinetic typography & brand promos",
                "Professional ads & product showcases",
                "Animated infographics & responsive UI demos",
                "Documentary title sequences",
            ],
        }

    def render(
        self,
        spec: ProjectSpec,
        audio_wav: Optional[pathlib.Path] = None,
        probe_only: bool = False,
    ) -> pathlib.Path:
        if not (REMOTION_APP / "node_modules").exists():
            raise RuntimeError(
                f"Remotion dependencies are not yet installed to avoid unapproved large downloads.\n"
                f"Run manually once approved:\n  cd \"{REMOTION_APP}\"; npm install\n"
                f"System Chrome detected: {CHROME_EXE.exists()} ({CHROME_EXE})"
            )

        props_file = pathlib.Path(spec.work_dir) / "remotion_props.json"
        props_file.parent.mkdir(parents=True, exist_ok=True)
        props = {
            "title": spec.hud.finale_title or spec.name,
            "subtitle": spec.hud.finale_subtitle or spec.hud.top_badge,
            "accentHex": "#{:02x}{:02x}{:02x}".format(*spec.palette.accent),
            "stats": [
                {"label": s.label, "value": s.display_override or f"{s.prefix}{s.target_value}{s.suffix}"}
                for s in (spec.map.stats if spec.map else [])
            ],
        }
        props_file.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")

        out_mp4 = pathlib.Path(spec.output_mp4)
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        import shutil
        npx_bin = shutil.which("npx") or "npx.cmd"
        comp = spec.extra.get("remotion_composition", "SocialReel")
        cmd = [
            npx_bin, "remotion", "render", "src/index.ts", comp, str(out_mp4),
            f"--props={props_file}",
        ]
        if CHROME_EXE.exists():
            cmd.append(f"--browser-executable={CHROME_EXE}")
        if probe_only:
            cmd += ["--frames=0-0"]
        subprocess.run(cmd, cwd=str(REMOTION_APP), check=True)
        return out_mp4
