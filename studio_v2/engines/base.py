"""Abstract contract for all Studio V2.0 rendering engines."""

from __future__ import annotations

import abc
import pathlib
from typing import Any, Dict, Optional

from ..schema import ProjectSpec


class BaseEngine(abc.ABC):
    name: str = "base"

    @abc.abstractmethod
    def capabilities(self) -> Dict[str, Any]:
        """Return license, runtime readiness, and best-fit use cases."""

    @abc.abstractmethod
    def render(self, spec: ProjectSpec, audio_wav: Optional[pathlib.Path] = None, probe_only: bool = False) -> pathlib.Path:
        """Render the project to MP4 (or probe frames when probe_only=True)."""
