from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


ComponentName = Literal[
    "core",
    "napcat",
    "napcat_adapter",
    "bilibili_adapter",
    "koishi_app",
    "koishi_adapter",
    "discordvc_adapter",
    "tts_adapter",
    "gpt_sovits",
    "sqlite_web",
]


class LLMConfig(BaseModel):
    provider_name: str = "Custom"
    client_type: Literal["openai", "gemini"] = "openai"
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    chat_model: str = "gpt-4.1-mini"
    timeout: int = 60


class BotConfig(BaseModel):
    platform: str = "qq"
    nickname: str = "NachoBot"
    qq_account: str = ""
    personality: str = ""
    reply_style: str = ""
    interest: str = ""


class PlatformConfig(BaseModel):
    napcat_host: str = "localhost"
    napcat_port: int = 8095
    napcat_token: str = ""
    discord_token: str = ""
    discord_app_id: str = ""
    bilibili_bot_account: str = ""
    bilibili_room_ids: list[int] = Field(default_factory=list)
    koishi_onebot_url: str = "ws://127.0.0.1:5140/onebot/v11/ws"


class TTSConfig(BaseModel):
    enabled: bool = False
    gpt_sovits_dir: str = ""
    gpt_model: str = ""
    sovits_model: str = ""
    ref_audio_path: str = ""
    prompt_text: str = ""
    prompt_language: str = "zh"
    text_language: str = "zh"
    speaker: str = "NachoChan"


class LiveConfig(BaseModel):
    enabled: bool = False
    live2d_enabled: bool = False
    live2d_model_path: str = "./resources/NachoBot/Nachobot.model3.json"
    live2d_width: int = 1600
    live2d_height: int = 2000
    live2d_scale: float = 1.0


class InstallPlan(BaseModel):
    mode: Literal["docker", "local"] = "docker"
    components: list[ComponentName] = Field(default_factory=lambda: ["core", "napcat_adapter", "napcat", "sqlite_web"])
    apply_config: bool = True
    dry_run: bool = False
    llm: LLMConfig = Field(default_factory=LLMConfig)
    bot: BotConfig = Field(default_factory=BotConfig)
    platform: PlatformConfig = Field(default_factory=PlatformConfig)
    tts: TTSConfig = Field(default_factory=TTSConfig)
    live: LiveConfig = Field(default_factory=LiveConfig)
    napcat_shell_path: str = ""


class ServiceStatus(BaseModel):
    name: str
    enabled: bool
    running: bool
    mode: str | None = None
    port: int | None = None
    pid: int | None = None
    container: str | None = None
    health: str = "unknown"
    last_error: str | None = None
