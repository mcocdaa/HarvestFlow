# @file backend/tests/core_tests/plugin_manager/test_edge_cases.py
# @brief PluginManager edge-case tests

import importlib.util
import os
import sys

import yaml

from core.plugin_manager import PluginManager


class TestPluginManagerEdgeCases:
    def test_plugin_dir_with_init_but_no_plugin_yaml_skipped(self, temp_plugins_dir):
        plugin_dir = temp_plugins_dir / "test_plugin"
        plugin_dir.mkdir()
        (plugin_dir / "__init__.py").write_text("# Test init\n", encoding="utf-8")
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"test_plugin": {"enabled": True}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        manager.load_enabled()
        assert len(manager.plugins) == 0

    def test_not_py_file_not_dir_skipped(self, temp_plugins_dir):
        (temp_plugins_dir / "test.txt").write_text("not a python file\n", encoding="utf-8")
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"test": {"enabled": True, "path": "test.txt"}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        manager.load_enabled()
        assert len(manager.loaded_plugins) == 0

    def test_import_error_cleans_up_sys_modules(self, temp_plugins_dir):
        (temp_plugins_dir / "bad_import.py").write_text(
            "import this_module_does_not_exist_ever\n",
            encoding="utf-8",
        )
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"bad_import": {"enabled": True, "path": "bad_import.py"}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()

        module_name = "plugins.bad_import"
        assert module_name not in sys.modules
        manager.load_enabled()
        assert module_name not in sys.modules
        assert "bad_import" not in manager.loaded_plugins

    def test_load_enabled_no_plugins_dir(self):
        manager = PluginManager(plugins_dir=None)
        manager.discover()
        manager.load_enabled()
        assert len(manager.loaded_plugins) == 0

    def test_directory_plugin_with_valid_init_and_plugin_yaml(self, temp_plugins_dir):
        plugin_dir = temp_plugins_dir / "valid_plugin"
        plugin_dir.mkdir()
        (plugin_dir / "__init__.py").write_text(
            "TEST_VAR = 123\ndef register(registry, context):\n    pass\n",
            encoding="utf-8",
        )
        (plugin_dir / "plugin.yaml").write_text(
            yaml.safe_dump({"name": "Valid Plugin", "type": "collector"}),
            encoding="utf-8",
        )
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"valid_plugin": {"enabled": True}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        manager.load_enabled()

        assert len(manager.plugins) == 1
        assert "valid_plugin" in manager.loaded_plugins
        assert manager.plugin_modules["valid_plugin"].TEST_VAR == 123

    def test_plugin_yaml_read_exception_skipped(self, temp_plugins_dir):
        plugin_dir = temp_plugins_dir / "broken_yaml"
        plugin_dir.mkdir()
        (plugin_dir / "__init__.py").write_text("TEST_VAR = 123\n", encoding="utf-8")
        (plugin_dir / "plugin.yaml").write_text("this: is: invalid: yaml", encoding="utf-8")
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"broken_yaml": {"enabled": True}}}),
            encoding="utf-8",
        )

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        assert len(manager.plugins) == 0

    def test_spec_none_skips_plugin(self, temp_plugins_dir, monkeypatch):
        (temp_plugins_dir / "test.py").write_text("TEST = 1\n", encoding="utf-8")
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"test": {"enabled": True, "path": "test.py"}}}),
            encoding="utf-8",
        )
        monkeypatch.setattr(importlib.util, "spec_from_file_location", lambda *a, **k: None)

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        manager.load_enabled()
        assert len(manager.loaded_plugins) == 0

    def test_spec_loader_none_skips_plugin(self, temp_plugins_dir, monkeypatch):
        py_path = os.path.join(str(temp_plugins_dir), "test.py")
        with open(py_path, "w", encoding="utf-8") as handle:
            handle.write("TEST = 1\n")
        (temp_plugins_dir / "plugins.yaml").write_text(
            yaml.safe_dump({"plugins": {"test": {"enabled": True, "path": "test.py"}}}),
            encoding="utf-8",
        )

        original = importlib.util.spec_from_file_location

        def mock_spec(*args, **kwargs):
            spec = original(*args, **kwargs)
            spec.loader = None
            return spec

        monkeypatch.setattr(importlib.util, "spec_from_file_location", mock_spec)

        manager = PluginManager(plugins_dir=temp_plugins_dir)
        manager.discover()
        manager.load_enabled()
        assert len(manager.loaded_plugins) == 0
