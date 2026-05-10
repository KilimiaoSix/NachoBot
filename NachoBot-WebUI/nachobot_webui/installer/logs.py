from __future__ import annotations

import subprocess
from pathlib import Path

from .deployer import SERVICE_META
from .paths import logs_dir


def tail_log(repo_root: Path, service: str, lines: int = 200) -> dict[str, str]:
    local_path = logs_dir(repo_root) / f"{service}.log"
    if local_path.exists():
        return {"service": service, "source": str(local_path), "content": _tail_file(local_path, lines)}

    container = SERVICE_META.get(service, {}).get("container")
    if container:
        result = subprocess.run(
            ["docker", "logs", "--tail", str(lines), container],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        content = (result.stdout or "") + (result.stderr or "")
        return {"service": service, "source": f"docker:{container}", "content": content[-20000:]}

    return {"service": service, "source": "", "content": ""}


def _tail_file(path: Path, lines: int) -> str:
    with path.open("rb") as handle:
        handle.seek(0, 2)
        end = handle.tell()
        size = min(end, 65536)
        handle.seek(end - size)
        content = handle.read().decode("utf-8", errors="replace")
    return "\n".join(content.splitlines()[-lines:])
