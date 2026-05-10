from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:  # pragma: no cover - optional runtime helper
    import psutil
except Exception:  # pragma: no cover
    psutil = None

from .env_check import DEFAULT_PORTS
from .paths import logs_dir, runtime_dir, secure_join
from .security import mask_sensitive


SERVICE_META = {
    "core": {"port": 8000, "container": "nacho-bot-core"},
    "napcat_adapter": {"port": 8095, "container": "nacho-bot-adapters"},
    "napcat": {"port": 6099, "container": "nacho-bot-napcat"},
    "bilibili_adapter": {"container": "nacho-bot-bilibili-adapter"},
    "koishi_app": {"port": 5140, "container": "nacho-bot-koishi-app"},
    "koishi_adapter": {"container": "nacho-bot-koishi-adapter"},
    "discordvc_adapter": {"container": "nacho-bot-discord-adapter"},
    "tts_adapter": {"port": 8070, "container": "nacho-bot-tts-adapter"},
    "gpt_sovits": {"port": 9880},
    "sqlite_web": {"port": 8120, "container": "sqlite-web"},
}


@dataclass(frozen=True)
class CommandSpec:
    service: str
    cwd: Path
    command: list[str]
    env: dict[str, str] | None = None

    def display(self) -> dict[str, Any]:
        return {
            "service": self.service,
            "cwd": str(self.cwd),
            "command": self.command,
            "env": mask_sensitive(self.env or {}),
        }


class DeploymentManager:
    def __init__(self, repo_root: Path):
        self.repo_root = repo_root.resolve()
        self.state_path = runtime_dir(self.repo_root) / "state.json"

    def plan(self, plan: dict[str, Any]) -> dict[str, Any]:
        if plan.get("mode") == "local":
            commands = [spec.display() for spec in self._local_commands(plan)]
        else:
            commands = [spec.display() for spec in self._docker_commands(plan)]
        return {"mode": plan.get("mode", "docker"), "commands": commands}

    def start(self, plan: dict[str, Any]) -> dict[str, Any]:
        if plan.get("dry_run"):
            return self.plan(plan)
        if plan.get("mode") == "local":
            return self._start_local(plan)
        return self._start_docker(plan)

    def stop(self, plan: dict[str, Any] | None = None) -> dict[str, Any]:
        plan = plan or {}
        if plan.get("mode") == "docker":
            return self._stop_docker(plan)
        return self._stop_local(plan)

    def restart(self, plan: dict[str, Any]) -> dict[str, Any]:
        stopped = self.stop(plan)
        started = self.start(plan)
        return {"stopped": stopped, "started": started}

    def status(self, components: list[str] | None = None, mode: str | None = None) -> list[dict[str, Any]]:
        selected = components or list(SERVICE_META)
        state = self._read_state()
        docker_state = self._docker_ps() if mode in (None, "docker") else {}
        result = []
        for service in selected:
            meta = SERVICE_META.get(service, {})
            pid = state.get(service, {}).get("pid")
            container = meta.get("container")
            docker_running = bool(container and docker_state.get(container))
            local_running = bool(pid and self._pid_running(int(pid)))
            result.append(
                {
                    "name": service,
                    "enabled": True,
                    "running": docker_running or local_running,
                    "mode": "docker" if docker_running else ("local" if local_running else mode),
                    "port": meta.get("port"),
                    "pid": pid if local_running else None,
                    "container": container,
                    "health": "running" if docker_running or local_running else "stopped",
                    "last_error": None,
                }
            )
        return result

    def _docker_commands(self, plan: dict[str, Any]) -> list[CommandSpec]:
        components = set(plan.get("components") or [])
        commands: list[CommandSpec] = [
            CommandSpec("docker_network", self.repo_root, ["docker", "network", "create", "nacho_bot"])
        ]

        root_services = []
        if "core" in components:
            root_services.append("core")
        if "napcat_adapter" in components:
            root_services.append("adapters")
        if "napcat" in components:
            root_services.append("napcat")
        if "sqlite_web" in components:
            root_services.append("sqlite-web")
        if root_services:
            commands.append(
                CommandSpec(
                    "core_stack",
                    secure_join(self.repo_root, "NachoBot"),
                    ["docker", "compose", "-f", "docker-compose.yml", "up", "-d", *root_services],
                )
            )

        compose_map = {
            "bilibili_adapter": ("NachoBot-Bilibili-Adapter", "docker-compose.yml", ["bilibili-adapter"]),
            "tts_adapter": ("NachoBot-TTS-Adapter", "docker-compose.yml", ["tts-adapter"]),
            "koishi_adapter": ("NachoBot-Koishi-Adapter", "docker-compose.yml", ["koishi-adapter"]),
            "discordvc_adapter": ("NachoBot-DiscordVC-Adapter", "docker-compose.yml", ["discord-adapter"]),
        }
        for component, (folder, compose, services) in compose_map.items():
            if component in components:
                commands.append(
                    CommandSpec(
                        component,
                        secure_join(self.repo_root, folder),
                        ["docker", "compose", "-f", compose, "up", "-d", *services],
                    )
                )

        if "koishi_app" in components:
            compose_path = self._write_koishi_compose()
            commands.append(
                CommandSpec(
                    "koishi_app",
                    compose_path.parent,
                    ["docker", "compose", "-f", compose_path.name, "up", "-d", "koishi-app"],
                )
            )
        return commands

    def _local_commands(self, plan: dict[str, Any]) -> list[CommandSpec]:
        components = set(plan.get("components") or [])
        tts_enabled = bool((plan.get("tts") or {}).get("enabled"))
        specs: list[CommandSpec] = []

        if "core" in components:
            specs.append(
                CommandSpec(
                    "core",
                    secure_join(self.repo_root, "NachoBot"),
                    ["uv", "run", "python", "bot.py"],
                    {"HOST": "127.0.0.1", "PORT": "8000"},
                )
            )
        if "gpt_sovits" in components:
            spec = self._gpt_sovits_command(plan)
            if spec:
                specs.append(spec)
        if "tts_adapter" in components:
            specs.append(
                CommandSpec("tts_adapter", secure_join(self.repo_root, "NachoBot-TTS-Adapter"), ["uv", "run", "python", "main.py"])
            )
            specs.append(
                CommandSpec(
                    "tts_control",
                    secure_join(self.repo_root, "NachoBot-TTS-Adapter"),
                    ["uv", "run", "python", "-m", "tts_src.plugins.GPT_Sovits.api_server"],
                )
            )
        if "napcat_adapter" in components:
            specs.append(
                CommandSpec(
                    "napcat_adapter",
                    secure_join(self.repo_root, "NachoBot-Napcat-Adapter"),
                    ["uv", "run", "python", "main.py"],
                    {"HOST": "0.0.0.0", "PORT": "8095"},
                )
            )
        if "napcat" in components and plan.get("napcat_shell_path"):
            shell_path = Path(plan["napcat_shell_path"]).expanduser().resolve()
            launcher = shell_path / "launcher-user.bat"
            if launcher.exists():
                specs.append(CommandSpec("napcat", shell_path, ["cmd", "/c", str(launcher)]))
        if "bilibili_adapter" in components:
            specs.append(
                CommandSpec(
                    "bilibili_adapter",
                    secure_join(self.repo_root, "NachoBot-Bilibili-Adapter"),
                    ["uv", "run", "--project", str(secure_join(self.repo_root, "NachoBot")), "python", "main.py"],
                    {
                        "PYTHONPATH": os.pathsep.join(
                            [str(secure_join(self.repo_root, "NachoBot")), str(secure_join(self.repo_root, "NachoBot-Bilibili-Adapter"))]
                        )
                    },
                )
            )
        if "koishi_app" in components:
            specs.append(CommandSpec("koishi_app", secure_join(self.repo_root, "koishi-app"), ["npm", "start"]))
        if "koishi_adapter" in components:
            specs.append(CommandSpec("koishi_adapter", secure_join(self.repo_root, "NachoBot-Koishi-Adapter"), ["uv", "run", "python", "main.py"]))
        if "discordvc_adapter" in components:
            specs.append(CommandSpec("discordvc_adapter", secure_join(self.repo_root, "NachoBot-DiscordVC-Adapter"), ["uv", "run", "python", "main.py"]))

        if tts_enabled and "tts_adapter" not in components:
            specs.append(CommandSpec("tts_adapter", secure_join(self.repo_root, "NachoBot-TTS-Adapter"), ["uv", "run", "python", "main.py"]))
        return specs

    def _start_docker(self, plan: dict[str, Any]) -> dict[str, Any]:
        results = []
        self._ensure_docker_network(results)
        for spec in self._docker_commands(plan)[1:]:
            results.append(self._run_blocking(spec))
        return {"results": results}

    def _stop_docker(self, plan: dict[str, Any]) -> dict[str, Any]:
        results = []
        for spec in self._docker_down_commands(plan):
            results.append(self._run_blocking(spec))
        return {"results": results}

    def _start_local(self, plan: dict[str, Any]) -> dict[str, Any]:
        state = self._read_state()
        results = []
        for spec in self._local_commands(plan):
            log_path = logs_dir(self.repo_root) / f"{spec.service}.log"
            log = log_path.open("ab")
            env = os.environ.copy()
            if spec.env:
                env.update(spec.env)
            creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
            process = subprocess.Popen(
                spec.command,
                cwd=spec.cwd,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=creationflags,
            )
            state[spec.service] = {"pid": process.pid, "log": str(log_path)}
            results.append({"service": spec.service, "pid": process.pid, "log": str(log_path)})
        self._write_state(state)
        return {"results": results}

    def _stop_local(self, plan: dict[str, Any]) -> dict[str, Any]:
        state = self._read_state()
        components = set(plan.get("components") or state.keys())
        results = []
        for service in list(components):
            pid = state.get(service, {}).get("pid")
            if not pid:
                continue
            stopped = self._terminate_pid(int(pid))
            results.append({"service": service, "pid": pid, "stopped": stopped})
            state.pop(service, None)
        self._write_state(state)
        return {"results": results}

    def _docker_down_commands(self, plan: dict[str, Any]) -> list[CommandSpec]:
        components = set(plan.get("components") or [])
        commands = []
        if components.intersection({"core", "napcat_adapter", "napcat", "sqlite_web"}):
            commands.append(CommandSpec("core_stack", secure_join(self.repo_root, "NachoBot"), ["docker", "compose", "-f", "docker-compose.yml", "down"]))
        for component, folder in {
            "bilibili_adapter": "NachoBot-Bilibili-Adapter",
            "tts_adapter": "NachoBot-TTS-Adapter",
            "koishi_adapter": "NachoBot-Koishi-Adapter",
            "discordvc_adapter": "NachoBot-DiscordVC-Adapter",
        }.items():
            if component in components:
                commands.append(CommandSpec(component, secure_join(self.repo_root, folder), ["docker", "compose", "-f", "docker-compose.yml", "down"]))
        if "koishi_app" in components:
            compose_path = self._write_koishi_compose()
            commands.append(CommandSpec("koishi_app", compose_path.parent, ["docker", "compose", "-f", compose_path.name, "down"]))
        return commands

    def _ensure_docker_network(self, results: list[dict[str, Any]]) -> None:
        inspect = subprocess.run(["docker", "network", "inspect", "nacho_bot"], capture_output=True, text=True, check=False)
        if inspect.returncode == 0:
            results.append({"service": "docker_network", "ok": True, "message": "nacho_bot exists"})
            return
        results.append(self._run_blocking(CommandSpec("docker_network", self.repo_root, ["docker", "network", "create", "nacho_bot"])))

    def _run_blocking(self, spec: CommandSpec) -> dict[str, Any]:
        result = subprocess.run(spec.command, cwd=spec.cwd, capture_output=True, text=True, timeout=180, check=False)
        return {
            "service": spec.service,
            "command": spec.command,
            "cwd": str(spec.cwd),
            "returncode": result.returncode,
            "stdout": result.stdout[-4000:],
            "stderr": result.stderr[-4000:],
            "ok": result.returncode == 0,
        }

    def _write_koishi_compose(self) -> Path:
        compose_path = runtime_dir(self.repo_root) / "koishi-compose.yml"
        koishi_path = secure_join(self.repo_root, "koishi-app").as_posix()
        compose_path.write_text(
            "\n".join(
                [
                    "services:",
                    "  koishi-app:",
                    "    container_name: nacho-bot-koishi-app",
                    "    image: node:lts-alpine",
                    "    working_dir: /koishi",
                    "    command: sh -lc \"corepack enable && yarn start\"",
                    "    ports:",
                    "      - \"5140:5140\"",
                    "    volumes:",
                    f"      - \"{koishi_path}:/koishi\"",
                    "    restart: always",
                    "    networks:",
                    "      - nacho_bot",
                    "networks:",
                    "  nacho_bot:",
                    "    external: true",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        return compose_path

    def _gpt_sovits_command(self, plan: dict[str, Any]) -> CommandSpec | None:
        tts = plan.get("tts") or {}
        if not tts.get("gpt_sovits_dir"):
            return None
        sovits_dir = Path(tts["gpt_sovits_dir"]).expanduser().resolve()
        api_file = sovits_dir / "api_v2.py"
        if not api_file.exists():
            api_file = sovits_dir / "api.py"
        python_exe = sovits_dir / "runtime" / "python.exe"
        python_cmd = str(python_exe) if python_exe.exists() else "python"
        return CommandSpec("gpt_sovits", sovits_dir, [python_cmd, "-s", str(api_file), "--port", "9880"])

    def _read_state(self) -> dict[str, Any]:
        if not self.state_path.exists():
            return {}
        try:
            return json.loads(self.state_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}

    def _write_state(self, state: dict[str, Any]) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    def _pid_running(self, pid: int) -> bool:
        if psutil is not None:
            return psutil.pid_exists(pid)
        if sys.platform == "win32":
            result = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True, check=False)
            return str(pid) in result.stdout
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False

    def _terminate_pid(self, pid: int) -> bool:
        if psutil is not None:
            try:
                process = psutil.Process(pid)
                process.terminate()
                return True
            except Exception:
                return False
        if sys.platform == "win32":
            result = subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, text=True, check=False)
            return result.returncode == 0
        try:
            os.kill(pid, 15)
            return True
        except OSError:
            return False

    def _docker_ps(self) -> dict[str, dict[str, Any]]:
        try:
            result = subprocess.run(
                ["docker", "ps", "--format", "{{json .}}"],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            )
        except Exception:
            return {}
        containers = {}
        for line in result.stdout.splitlines():
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            containers[item.get("Names", "")] = item
        return containers
