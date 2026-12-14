# @file backend/tests/core_tests/plugin_manager/test_plugin_types.py
# @brief PluginManager plugin layout discovery tests

import yaml

from core.plugin_manager import PluginManager


class TestPluginManagerPluginTypes:
    def test_init_with_plugins(self, temp_plugins_dir, plugin_yaml_content):
        plugin_dir = temp_plugins_dir / "collectors" / "test-plugin"
        plugin_dir.mkdir(parents=True)
        (plugin_dir / "plugin.yaml").write_text(plugin_yaml_content, encoding="utf-8")
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"collectors/test-plugin": {"enabled": True}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        assert len(manager.plugins) == 1
        assert "collectors/test-plugin" in manager.plugins

    def test_py_file_plugin(self, temp_plugins_dir):
        (temp_plugins_dir / "test_plugin.py").write_text("# Test plugin\n", encoding="utf-8")
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"test_plugin": {"enabled": True, "path": "test_plugin.py"}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        assert len(manager.plugins) == 1
        assert manager.plugins["test_plugin"]["type"] == "unknown"

    def test_absolute_path_plugin(self, temp_plugins_dir):
        plugin_dir = temp_plugins_dir / "myplugin"
        plugin_dir.mkdir()
        (plugin_dir / "plugin.yaml").write_text(
            yaml.safe_dump({"name": "My Plugin", "type": "collector"}),
            encoding="utf-8",
        )
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"myplugin": {"enabled": True, "path": str(plugin_dir)}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        assert manager.plugins["myplugin"]["name"] == "My Plugin"

    def test_default_path_implicit(self, temp_plugins_dir):
        plugin_dir = temp_plugins_dir / "test_default"
        plugin_dir.mkdir()
        (plugin_dir / "plugin.yaml").write_text(
            yaml.safe_dump({"name": "Test Default", "type": "collector"}),
            encoding="utf-8",
        )
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"test_default": {"enabled": True}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        assert "test_default" in manager.plugins
