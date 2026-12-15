# @file backend/tests/core_tests/plugin_manager/test_load_registry.py
# @brief PluginManager registry discovery tests

import yaml

from core.plugin_manager import PluginManager


class TestPluginManagerLoadRegistry:
    def test_init_empty_plugins_dir(self):
        manager = PluginManager(plugins_dir=None)
        manager.discover()
        assert manager.plugins_dir is None
        assert len(manager.plugins) == 0

    def test_plugins_dir_not_exists(self, tmp_path):
        manager = PluginManager(plugins_dir=tmp_path / "non_existent_plugins")
        assert manager.discover() == {}

    def test_plugins_yaml_not_exists(self, tmp_path):
        plugins_dir = tmp_path / "plugins"
        plugins_dir.mkdir()
        manager = PluginManager(plugins_dir=plugins_dir)
        assert manager.discover() == {}

    def test_plugins_yaml_invalid_yaml(self, tmp_path):
        plugins_dir = tmp_path / "plugins"
        plugins_dir.mkdir()
        (plugins_dir / "plugins.yaml").write_text("invalid: yaml: [", encoding="utf-8")

        manager = PluginManager(plugins_dir=plugins_dir)
        assert manager.discover() == {}

    def test_disabled_plugin_retained_with_flag(self, temp_plugins_dir):
        (temp_plugins_dir / "collectors" / "test-plugin").mkdir(parents=True)
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"collectors/test-plugin": {"enabled": False}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        assert len(manager.plugins) == 1
        assert manager.plugins["collectors/test-plugin"]["enabled"] is False

    def test_plugin_path_does_not_exist(self, temp_plugins_dir):
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"nonexistent/plugin": {"enabled": True}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        assert len(manager.plugins) == 0

    def test_plugin_missing_plugin_yaml(self, temp_plugins_dir):
        (temp_plugins_dir / "collectors" / "test-plugin").mkdir(parents=True)
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"collectors/test-plugin": {"enabled": True}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        assert len(manager.plugins) == 0

    def test_plugin_yaml_invalid(self, temp_plugins_dir):
        plugin_dir = temp_plugins_dir / "collectors" / "test-plugin"
        plugin_dir.mkdir(parents=True)
        (plugin_dir / "plugin.yaml").write_text("bad yaml [", encoding="utf-8")
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"collectors/test-plugin": {"enabled": True}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        assert len(manager.plugins) == 0

    def test_invalid_path_type_skipped(self, temp_plugins_dir):
        (temp_plugins_dir / "test").mkdir()
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"test": {"enabled": True, "path": "test/invalid.txt"}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        assert len(manager.plugins) == 0

    def test_none_entry_skipped(self, temp_plugins_dir):
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"test": None}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        assert len(manager.plugins) == 0
