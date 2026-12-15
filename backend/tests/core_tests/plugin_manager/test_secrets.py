# @file backend/tests/core_tests/plugin_manager/test_secrets.py
# @brief PluginManager secrets extraction tests

import yaml

from core.plugin_manager import PluginManager


class TestPluginManagerSecrets:
    def test_get_plugin_secrets(self, temp_plugins_dir, plugin_yaml_content):
        plugin_dir = temp_plugins_dir / "collectors" / "test-plugin"
        plugin_dir.mkdir(parents=True)
        (plugin_dir / "plugin.yaml").write_text(plugin_yaml_content, encoding="utf-8")
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"collectors/test-plugin": {"enabled": True}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()

        secrets = manager.get_plugin_secrets()
        assert len(secrets) == 1
        assert secrets[0]["name"] == "TEST_API_KEY"

    def test_empty_secrets_list(self):
        manager = PluginManager(plugins_dir=None)
        manager.plugins = {}
        assert manager.get_plugin_secrets() == []

    def test_secrets_with_missing_fields(self, temp_plugins_dir):
        plugin_dir = temp_plugins_dir / "collectors" / "test"
        plugin_dir.mkdir(parents=True)
        (plugin_dir / "plugin.yaml").write_text(
            yaml.safe_dump({
                "name": "Test",
                "type": "collector",
                "secrets": [{"name": "TEST_KEY"}],
            }),
            encoding="utf-8",
        )
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"collectors/test": {"enabled": True}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()

        secrets = manager.get_plugin_secrets()
        assert len(secrets) == 1
        assert secrets[0]["description"] == ""
        assert secrets[0]["default"] is None
