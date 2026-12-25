"""Engine E — Three.js 0.187.0 + Playwright/System Chrome WebGL Engine (local HTTP server avoids file:// CORS)."""

from __future__ import annotations

import functools
import http.server
import pathlib
import socketserver
import threading
from typing import Any, Dict, Optional

from ..schema import ProjectSpec
from .base import BaseEngine

WORKSPACE_ROOT = pathlib.Path(r"c:\Users\rahul\Videos\gta")
THREE_PKG = WORKSPACE_ROOT / "node_modules" / "three"
CHROME_EXE = pathlib.Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
TEMPLATE_HTML = WORKSPACE_ROOT / "studio_v2" / "threejs_templates" / "scene_3d.html"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


class ThreeJSEngine(BaseEngine):
    name = "threejs"

    def capabilities(self) -> Dict[str, Any]:
        return {
            "engine": "threejs",
            "installed": THREE_PKG.exists() and CHROME_EXE.exists(),
            "three_path": str(THREE_PKG),
            "chrome_path": str(CHROME_EXE),
            "license": "MIT License (free for commercial use)",
            "template": str(TEMPLATE_HTML),
            "best_for": ["Real-time WebGL 3D reels", "Shader FX & wireframes", "Particle clouds", "Interactive product shots"],
        }

    def render(self, spec: ProjectSpec, audio_wav: Optional[pathlib.Path] = None, probe_only: bool = False) -> pathlib.Path:
        from playwright.sync_api import sync_playwright

        out_dir = pathlib.Path(spec.work_dir) / "threejs_out"
        out_dir.mkdir(parents=True, exist_ok=True)
        shot = out_dir / "threejs_probe.png"

        handler = functools.partial(_QuietHandler, directory=str(WORKSPACE_ROOT))
        with socketserver.TCPServer(("127.0.0.1", 0), handler) as httpd:
            port = httpd.server_address[1]
            th = threading.Thread(target=httpd.serve_forever, daemon=True)
            th.start()
            try:
                rel = TEMPLATE_HTML.relative_to(WORKSPACE_ROOT).as_posix()
                url = f"http://127.0.0.1:{port}/{rel}"
                with sync_playwright() as p:
                    browser = p.chromium.launch(
                        executable_path=str(CHROME_EXE) if CHROME_EXE.exists() else None,
                        args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
                    )
                    page = browser.new_page(viewport={"width": spec.render.width, "height": spec.render.height})
                    page.goto(url, wait_until="networkidle")
                    page.wait_for_timeout(450)
                    page.screenshot(path=str(shot))
                    browser.close()
            finally:
                httpd.shutdown()
        return shot
