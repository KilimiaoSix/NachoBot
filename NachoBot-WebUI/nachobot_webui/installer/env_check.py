from __future__ import annotations

import shutil
import socket
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any


DEFAULT_PORTS = {
    "core": 8000,
    "napcat_adapter": 8095,
    "napcat_web": 6099,
    "tts_adapter": 8070,
    "gpt_sovits": 9880,
    "tts_control": 9872,
    "koishi_onebot": 5140,
    "sqlite_web": 8120,
    "webui": 8765,
}


@dataclass(frozen=True)
class ToolCheck:
    name: str
    command: str
    path: str | None
    ok: bool
    version: str | None = None
    error: str | None = None


def _run_version(command: list[str]) -> tuple[str | None, str | None]:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=8, check=False)
    except Exception as exc:  # pragma: no cover - platform-specific failures
        return None, str(exc)
    output = (result.stdout or result.stderr).strip()
    if result.returncode != 0:
        return None, output or f"exit code {result.returncode}"
    return output.splitlines()[0] if output else None, None


def check_tool(name: str, command: str, version_args: list[str] | None = None) -> ToolCheck:
    path = shutil.which(command)
    if not path:
        return ToolCheck(name=name, command=command, path=None, ok=False, error="not found in PATH")
    version, error = _run_version([command, *(version_args or ["--version"])])
    return ToolCheck(name=name, command=command, path=path, ok=error is None, version=version, error=error)


def port_available(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError:
            return False
    return True


def check_environment(repo_root: Path) -> dict[str, Any]:
    tools = [
        check_tool("Python", "python"),
        check_tool("uv", "uv"),
        check_tool("Node.js", "node"),
        check_tool("npm", "npm"),
        check_tool("Docker", "docker"),
    ]

    docker_compose = ToolCheck("Docker Compose", "docker compose", None, False, error="docker not found")
    if shutil.which("docker"):
        version, error = _run_version(["docker", "compose", "version"])
        docker_compose = ToolCheck(
            name="Docker Compose",
            command="docker compose",
            path=shutil.which("docker"),
            ok=error is None,
            version=version,
            error=error,
        )
    tools.append(docker_compose)

    paths = {
        "repo_root": repo_root,
        "core": repo_root / "NachoBot",
        "napcat_adapter": repo_root / "NachoBot-Napcat-Adapter",
        "bilibili_adapter": repo_root / "NachoBot-Bilibili-Adapter",
        "koishi_app": repo_root / "koishi-app",
        "koishi_adapter": repo_root / "NachoBot-Koishi-Adapter",
        "discordvc_adapter": repo_root / "NachoBot-DiscordVC-Adapter",
        "tts_adapter": repo_root / "NachoBot-TTS-Adapter",
    }

    return {
        "tools": [tool.__dict__ for tool in tools],
        "ports": [
            {"service": service, "port": port, "available": port_available(port)}
            for service, port in DEFAULT_PORTS.items()
        ],
        "paths": [
            {"name": name, "path": str(path), "exists": path.exists()}
            for name, path in paths.items()
        ],
    }
