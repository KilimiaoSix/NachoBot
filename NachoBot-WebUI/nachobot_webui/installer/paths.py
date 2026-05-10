from __future__ import annotations

import os
from pathlib import Path


def repo_root() -> Path:
    """Resolve the NachoBot repository root.

    The backend can run from source, from an editable install, or from an
    Electron sidecar. The environment override keeps packaged builds explicit.
    """

    override = os.environ.get("NACHOBOT_REPO_ROOT")
    if override:
        return Path(override).expanduser().resolve()

    return Path(__file__).resolve().parents[3]


def runtime_dir(root: Path | None = None) -> Path:
    base = (root or repo_root()) / "NachoBot-WebUI" / "runtime"
    base.mkdir(parents=True, exist_ok=True)
    return base


def logs_dir(root: Path | None = None) -> Path:
    base = runtime_dir(root) / "logs"
    base.mkdir(parents=True, exist_ok=True)
    return base


def secure_join(root: Path, *parts: str | os.PathLike[str]) -> Path:
    """Join paths and ensure the result stays under root."""

    base = root.resolve()
    candidate = base.joinpath(*parts).resolve()
    if candidate != base and base not in candidate.parents:
        raise ValueError(f"path escapes repository root: {candidate}")
    return candidate
