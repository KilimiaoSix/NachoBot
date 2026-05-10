from __future__ import annotations

import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from .paths import runtime_dir, secure_join
from .security import mask_sensitive


class ConfigManager:
    def __init__(self, repo_root: Path):
        self.repo_root = repo_root.resolve()

    def defaults(self) -> dict[str, Any]:
        return {
            "mode": "docker",
            "components": [
                "core",
                "napcat_adapter",
                "napcat",
                "bilibili_adapter",
                "koishi_app",
                "koishi_adapter",
                "discordvc_adapter",
                "tts_adapter",
                "gpt_sovits",
                "sqlite_web",
            ],
            "llm": {
                "provider_name": "Custom",
                "client_type": "openai",
                "base_url": "https://api.openai.com/v1",
                "api_key": "",
                "chat_model": "gpt-4.1-mini",
                "timeout": 60,
            },
            "bot": {"platform": "qq", "nickname": "NachoBot", "qq_account": ""},
            "platform": {
                "napcat_host": "localhost",
                "napcat_port": 8095,
                "discord_token": "",
                "discord_app_id": "",
                "bilibili_room_ids": [],
                "koishi_onebot_url": "ws://127.0.0.1:5140/onebot/v11/ws",
            },
            "tts": {"enabled": False, "gpt_sovits_dir": "", "speaker": "NachoChan"},
            "live": {
                "enabled": False,
                "live2d_enabled": False,
                "live2d_model_path": "./resources/NachoBot/Nachobot.model3.json",
            },
        }

    def apply(self, plan: dict[str, Any]) -> dict[str, Any]:
        components = set(plan.get("components") or [])
        changed: list[dict[str, Any]] = []

        if "core" in components:
            changed.extend(self._apply_core(plan))
        if "napcat_adapter" in components:
            changed.append(self._apply_napcat_adapter(plan))
        if "bilibili_adapter" in components:
            changed.append(self._apply_bilibili(plan))
        if "koishi_adapter" in components:
            changed.append(self._apply_koishi_adapter(plan))
        if "discordvc_adapter" in components:
            changed.append(self._apply_discordvc(plan))
        if "tts_adapter" in components or "gpt_sovits" in components:
            changed.extend(self._apply_tts(plan))

        return {"changed": changed, "plan": mask_sensitive(plan)}

    def _apply_core(self, plan: dict[str, Any]) -> list[dict[str, Any]]:
        bot = plan.get("bot") or {}
        llm = plan.get("llm") or {}
        target_config_dir = secure_join(self.repo_root, "NachoBot", "config")
        target_config_dir.mkdir(parents=True, exist_ok=True)

        env_action = self._copy_and_patch(
            source=secure_join(self.repo_root, "NachoBot", "template", "template.env"),
            target=secure_join(self.repo_root, "NachoBot", ".env"),
            patches=[("env", None, "HOST", "127.0.0.1"), ("env", None, "PORT", 8000)],
        )

        bot_patches = [
            ("toml", "bot", "platform", bot.get("platform") or "qq"),
            ("toml", "bot", "nickname", bot.get("nickname") or "NachoBot"),
            ("toml", "bot", "qq_account", bot.get("qq_account") or ""),
        ]
        for key in ("personality", "reply_style", "interest"):
            if bot.get(key):
                bot_patches.append(("toml", "personality", key, bot[key]))

        bot_action = self._copy_and_patch(
            source=secure_join(self.repo_root, "NachoBot", "template", "bot_config_template.toml"),
            target=secure_join(self.repo_root, "NachoBot", "config", "bot_config.toml"),
            patches=bot_patches,
        )

        source = secure_join(self.repo_root, "NachoBot", "template", "model_config_template.toml")
        target = secure_join(self.repo_root, "NachoBot", "config", "model_config.toml")
        text = source.read_text(encoding="utf-8")
        text = self._upsert_api_provider(text, llm)
        if llm.get("chat_model"):
            text = self._append_model_if_missing(text, llm["chat_model"], llm.get("provider_name") or "Custom")
            for section in ("replyer0", "replyer1", "planner", "utils", "utils_small", "tool_use"):
                text = update_toml_value(text, f"model_task_config.{section}", "model_list", [llm["chat_model"]])
        model_action = self._write_with_backup(target, text)

        topics_action = self._copy_and_patch(
            source=secure_join(self.repo_root, "NachoBot", "template", "topics_config_template.toml"),
            target=secure_join(self.repo_root, "NachoBot", "config", "topics_config.toml"),
            patches=[],
        )
        return [env_action, bot_action, model_action, topics_action]

    def _apply_napcat_adapter(self, plan: dict[str, Any]) -> dict[str, Any]:
        platform = plan.get("platform") or {}
        patches = [
            ("toml", "napcat_server", "host", platform.get("napcat_host") or "localhost"),
            ("toml", "napcat_server", "port", int(platform.get("napcat_port") or 8095)),
            ("toml", "napcat_server", "token", platform.get("napcat_token") or ""),
            ("toml", "nachobot_server", "host", "localhost"),
            ("toml", "nachobot_server", "port", 8000),
            ("toml", "voice", "use_tts", bool((plan.get("tts") or {}).get("enabled"))),
        ]
        return self._copy_and_patch(
            source=secure_join(self.repo_root, "NachoBot-Napcat-Adapter", "template", "template_config.toml"),
            target=secure_join(self.repo_root, "NachoBot-Napcat-Adapter", "config.toml"),
            patches=patches,
        )

    def _apply_bilibili(self, plan: dict[str, Any]) -> dict[str, Any]:
        platform = plan.get("platform") or {}
        live = plan.get("live") or {}
        patches = [
            ("toml", "nachobot_server", "host", "127.0.0.1"),
            ("toml", "nachobot_server", "port", 8000),
            ("toml", "bilibili", "bot_account", platform.get("bilibili_bot_account") or " "),
            ("toml", "live", "enable", "bilibili_adapter" in set(plan.get("components") or [])),
            ("toml", "live", "enable_live2D", bool(live.get("live2d_enabled"))),
            ("toml", "live", "live2d_model_path", live.get("live2d_model_path") or "./resources/NachoBot/Nachobot.model3.json"),
            ("toml", "live", "live2d_width", int(live.get("live2d_width") or 1600)),
            ("toml", "live", "live2d_height", int(live.get("live2d_height") or 2000)),
            ("toml", "live", "live2d_scale", float(live.get("live2d_scale") or 1.0)),
            ("toml", "live", "room_ids", platform.get("bilibili_room_ids") or []),
        ]
        return self._copy_and_patch(
            source=secure_join(self.repo_root, "config-save", "config-biliadapter.toml"),
            target=secure_join(self.repo_root, "NachoBot-Bilibili-Adapter", "config.toml"),
            patches=patches,
        )

    def _apply_koishi_adapter(self, plan: dict[str, Any]) -> dict[str, Any]:
        platform = plan.get("platform") or {}
        source = secure_join(self.repo_root, "NachoBot-Koishi-Adapter", "config.toml")
        patches = [
            ("toml", "onebot_server", "ws_url", platform.get("koishi_onebot_url") or "ws://127.0.0.1:5140/onebot/v11/ws"),
            ("toml", "nachobot_server", "host", "127.0.0.1"),
            ("toml", "nachobot_server", "port", 8070 if bool((plan.get("tts") or {}).get("enabled")) else 8000),
            ("toml", "voice", "use_tts", bool((plan.get("tts") or {}).get("enabled"))),
        ]
        return self._copy_and_patch(
            source=source,
            target=secure_join(self.repo_root, "NachoBot-Koishi-Adapter", "config.toml"),
            patches=patches,
        )

    def _apply_discordvc(self, plan: dict[str, Any]) -> dict[str, Any]:
        platform = plan.get("platform") or {}
        patches = [
            ("toml", "discord", "token", platform.get("discord_token") or "YOUR_DISCORD_BOT_TOKEN"),
            ("toml", "discord", "app_id", platform.get("discord_app_id") or "YOUR_APP_ID"),
            ("toml", "nachobot", "host", "localhost"),
            ("toml", "nachobot", "port", 8000),
            ("toml", "voice", "enabled", True),
        ]
        return self._copy_and_patch(
            source=secure_join(self.repo_root, "NachoBot-DiscordVC-Adapter", "config.toml.example"),
            target=secure_join(self.repo_root, "NachoBot-DiscordVC-Adapter", "config.toml"),
            patches=patches,
        )

    def _apply_tts(self, plan: dict[str, Any]) -> list[dict[str, Any]]:
        tts = plan.get("tts") or {}
        base_action = self._copy_and_patch(
            source=secure_join(self.repo_root, "NachoBot-TTS-Adapter", "template_configs", "base_template.toml"),
            target=secure_join(self.repo_root, "NachoBot-TTS-Adapter", "configs", "base.toml"),
            patches=[
                ("toml", "server", "host", "127.0.0.1"),
                ("toml", "server", "port", 8070),
                ("toml", "probability", "voice_probability", 1.0 if tts.get("enabled") else 0.0),
                ("toml", "plugins.GPT_Sovits", "speaker", tts.get("speaker") or "NachoChan"),
            ],
        )
        gpt_action = self._copy_and_patch(
            source=secure_join(self.repo_root, "NachoBot-TTS-Adapter", "template_configs", "gpt-sovits_template.toml"),
            target=secure_join(self.repo_root, "NachoBot-TTS-Adapter", "configs", "gpt-sovits.toml"),
            patches=[
                ("toml", "pipeline", "default_preset", "default"),
                ("toml", "tts.models.presets.default", "gpt_model", tts.get("gpt_model") or "ncnk.ckpt"),
                ("toml", "tts.models.presets.default", "sovits_model", tts.get("sovits_model") or "ncnk_fin.pth"),
                ("toml", "tts.models.presets.default", "ref_audio_path", tts.get("ref_audio_path") or "default.wav"),
                ("toml", "tts.models.presets.default", "prompt_text", tts.get("prompt_text") or ""),
                ("toml", "tts.models.presets.default", "prompt_language", tts.get("prompt_language") or "zh"),
                ("toml", "tts.models.presets.default", "text_language", tts.get("text_language") or "zh"),
            ],
        )
        return [base_action, gpt_action]

    def _copy_and_patch(
        self,
        source: Path,
        target: Path,
        patches: list[tuple[str, str | None, str, Any]],
    ) -> dict[str, Any]:
        text = source.read_text(encoding="utf-8")
        for patch_type, section, key, value in patches:
            if patch_type == "env":
                text = update_env_value(text, key, value)
            else:
                text = update_toml_value(text, section or "", key, value)
        return self._write_with_backup(target, text)

    def _write_with_backup(self, target: Path, text: str) -> dict[str, Any]:
        if self.repo_root not in target.resolve().parents and target.resolve() != self.repo_root:
            raise ValueError(f"refusing to write outside repository: {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        backup = None
        if target.exists():
            backup = self._backup_path(target)
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
        target.write_text(text, encoding="utf-8")
        return {"path": str(target), "backup": str(backup) if backup else None}

    def _backup_path(self, target: Path) -> Path:
        relative = target.resolve().relative_to(self.repo_root)
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        return runtime_dir(self.repo_root) / "backups" / relative.with_name(f"{relative.name}.bak.{timestamp}")

    def _upsert_api_provider(self, text: str, llm: dict[str, Any]) -> str:
        provider_name = llm.get("provider_name") or "Custom"
        provider = {
            "name": provider_name,
            "base_url": llm.get("base_url") or "https://api.openai.com/v1",
            "api_key": llm.get("api_key") or "",
            "client_type": llm.get("client_type") or "openai",
            "max_retry": 2,
            "timeout": int(llm.get("timeout") or 60),
            "retry_interval": 5,
        }

        blocks = list(re.finditer(r"(?ms)^\[\[api_providers\]\].*?(?=^\[\[api_providers\]\]|^\[\[models\]\]|^\[model_task_config|\Z)", text))
        for block in blocks:
            body = block.group(0)
            if re.search(rf'(?m)^name\s*=\s*"{re.escape(provider_name)}"\s*$', body):
                updated = body
                for key, value in provider.items():
                    updated = update_toml_key_in_block(updated, key, value)
                return text[: block.start()] + updated + text[block.end() :]

        provider_block = "\n[[api_providers]]\n" + "\n".join(
            f"{key} = {format_toml_value(value)}" for key, value in provider.items()
        ) + "\n"
        marker = text.find("[[models]]")
        if marker == -1:
            return text.rstrip() + provider_block
        return text[:marker].rstrip() + "\n" + provider_block + "\n" + text[marker:]

    def _append_model_if_missing(self, text: str, model_name: str, provider_name: str) -> str:
        if re.search(rf'(?m)^name\s*=\s*"{re.escape(model_name)}"\s*$', text):
            return text
        block = (
            "\n[[models]]\n"
            f'model_identifier = "{escape_toml_string(model_name)}"\n'
            f'name = "{escape_toml_string(model_name)}"\n'
            f'api_provider = "{escape_toml_string(provider_name)}"\n'
            "price_in = 0\n"
            "price_out = 0\n"
        )
        marker = text.find("[model_task_config.")
        if marker == -1:
            return text.rstrip() + "\n" + block
        return text[:marker].rstrip() + "\n" + block + "\n" + text[marker:]


def update_env_value(text: str, key: str, value: Any) -> str:
    replacement = f"{key}={value}"
    pattern = re.compile(rf"(?m)^{re.escape(key)}=.*$")
    if pattern.search(text):
        return pattern.sub(replacement, text)
    return text.rstrip() + "\n" + replacement + "\n"


def update_toml_value(text: str, section: str, key: str, value: Any) -> str:
    lines = text.splitlines()
    header = f"[{section}]"
    start = None
    for index, line in enumerate(lines):
        if line.strip() == header:
            start = index
            break
    if start is None:
        return text.rstrip() + f"\n\n{header}\n{key} = {format_toml_value(value)}\n"

    end = len(lines)
    for index in range(start + 1, len(lines)):
        stripped = lines[index].strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            end = index
            break

    key_pattern = re.compile(rf"^(\s*){re.escape(key)}\s*=")
    for index in range(start + 1, end):
        if key_pattern.match(lines[index]):
            prefix = key_pattern.match(lines[index]).group(1)
            comment = ""
            if "#" in lines[index]:
                comment = " " + lines[index].split("#", 1)[1].rstrip()
                comment = " #" + comment[1:] if not comment.lstrip().startswith("#") else comment
            lines[index] = f"{prefix}{key} = {format_toml_value(value)}{comment}"
            return "\n".join(lines) + "\n"

    lines.insert(start + 1, f"{key} = {format_toml_value(value)}")
    return "\n".join(lines) + "\n"


def update_toml_key_in_block(block: str, key: str, value: Any) -> str:
    lines = block.splitlines()
    pattern = re.compile(rf"^(\s*){re.escape(key)}\s*=")
    for index, line in enumerate(lines):
        match = pattern.match(line)
        if match:
            lines[index] = f"{match.group(1)}{key} = {format_toml_value(value)}"
            return "\n".join(lines) + "\n"
    lines.append(f"{key} = {format_toml_value(value)}")
    return "\n".join(lines) + "\n"


def format_toml_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return str(value)
    if isinstance(value, list):
        return "[" + ", ".join(format_toml_value(item) for item in value) + "]"
    return f'"{escape_toml_string(str(value))}"'


def escape_toml_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')
