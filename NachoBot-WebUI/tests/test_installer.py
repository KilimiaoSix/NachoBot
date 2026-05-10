from __future__ import annotations

import tempfile
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nachobot_webui.installer.config_manager import ConfigManager, update_env_value, update_toml_value
from nachobot_webui.installer.deployer import DeploymentManager
from nachobot_webui.installer.paths import secure_join
from nachobot_webui.installer.security import mask_sensitive


class InstallerTests(unittest.TestCase):
    def test_secure_join_rejects_escape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                secure_join(root, "..", "outside.txt")

    def test_mask_sensitive(self) -> None:
        masked = mask_sensitive({"api_key": "abcdef123456", "nested": {"token": "short"}})
        self.assertEqual(masked["api_key"], "abc***456")
        self.assertEqual(masked["nested"]["token"], "********")

    def test_update_env_value(self) -> None:
        text = update_env_value("HOST=0.0.0.0\n", "HOST", "127.0.0.1")
        self.assertIn("HOST=127.0.0.1", text)

    def test_update_toml_value(self) -> None:
        text = "[bot]\nnickname = \"Old\"\n"
        updated = update_toml_value(text, "bot", "nickname", "New")
        self.assertIn('nickname = "New"', updated)

    def test_config_apply_core_writes_backups_and_masks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_minimal_templates(root)
            manager = ConfigManager(root)
            result = manager.apply(
                {
                    "components": ["core", "napcat_adapter"],
                    "llm": {
                        "provider_name": "TestProvider",
                        "base_url": "https://example.test/v1",
                        "api_key": "secret-token-value",
                        "client_type": "openai",
                        "chat_model": "test-model",
                    },
                    "bot": {"platform": "qq", "nickname": "TestBot", "qq_account": "10001"},
                    "platform": {"napcat_host": "localhost", "napcat_port": 8095, "napcat_token": "napcat-secret"},
                    "tts": {"enabled": False},
                }
            )
            self.assertTrue((root / "NachoBot" / "config" / "bot_config.toml").exists())
            self.assertTrue((root / "NachoBot-Napcat-Adapter" / "config.toml").exists())
            self.assertNotIn("secret-token-value", str(result))

    def test_deploy_plan_local_contains_expected_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in (
                "NachoBot",
                "NachoBot-Napcat-Adapter",
                "NachoBot-TTS-Adapter",
                "NachoBot-Bilibili-Adapter",
                "koishi-app",
            ):
                (root / folder).mkdir(parents=True)
            plan = DeploymentManager(root).plan({"mode": "local", "components": ["core", "koishi_app"]})
            commands = plan["commands"]
            self.assertEqual(commands[0]["command"][:3], ["uv", "run", "python"])
            self.assertEqual(commands[1]["command"], ["npm", "start"])

    def _write_minimal_templates(self, root: Path) -> None:
        (root / "NachoBot" / "template").mkdir(parents=True)
        (root / "NachoBot-Napcat-Adapter" / "template").mkdir(parents=True)
        (root / "NachoBot" / "template" / "template.env").write_text("HOST=127.0.0.1\nPORT=8000\n", encoding="utf-8")
        (root / "NachoBot" / "template" / "bot_config_template.toml").write_text(
            "[bot]\nplatform = \"qq\"\nnickname = \"NachoBot\"\nqq_account = \"\"\n\n[personality]\ninterest = \"\"\n",
            encoding="utf-8",
        )
        (root / "NachoBot" / "template" / "topics_config_template.toml").write_text("[inner]\nversion = \"test\"\n", encoding="utf-8")
        (root / "NachoBot" / "template" / "model_config_template.toml").write_text(
            "[inner]\nversion = \"test\"\n\n[[api_providers]]\nname = \"Custom\"\nbase_url = \"\"\napi_key = \"\"\nclient_type = \"openai\"\n\n[[models]]\nmodel_identifier = \"old\"\nname = \"old\"\napi_provider = \"Custom\"\n\n[model_task_config.replyer0]\nmodel_list = [\"old\"]\n",
            encoding="utf-8",
        )
        (root / "NachoBot-Napcat-Adapter" / "template" / "template_config.toml").write_text(
            "[napcat_server]\nhost = \"localhost\"\nport = 8095\ntoken = \"\"\n\n[nachobot_server]\nhost = \"localhost\"\nport = 8000\n\n[voice]\nuse_tts = false\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    unittest.main()
