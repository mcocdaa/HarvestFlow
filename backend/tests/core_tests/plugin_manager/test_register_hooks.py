# @file backend/tests/core_tests/plugin_manager/test_register_hooks.py
# @brief PluginManager typed registration and structured YAML toggling tests

import yaml

from core.plugin_manager import PluginManager
from core.protocols import PluginRegistry


class TestPluginManagerTypedRegistration:
    def test_get_all_returns_all_plugins(self):
        manager = PluginManager(plugins_dir=None)
        manager.plugins = {
            "collectors/test1": {
                "name": "Test 1",
                "enabled": True,
                "manifest": {
                    "name": "Test Plugin 1",
                    "type": "collector",
                    "version": "1.0",
                    "description": "desc1",
                    "author": "author1",
                },
            },
            "services/test2": {
                "name": "Test 2",
                "enabled": False,
                "manifest": {
                    "name": "Test Plugin 2",
                    "type": "service",
                    "version": "2.0",
                    "description": "desc2",
                    "author": "author2",
                },
            },
        }

        result = manager.get_all()
        assert len(result) == 2
        assert result[0]["key"] == "collectors/test1"
        assert result[0]["plugin_type"] == "collectors"
        assert result[0]["enabled"] is True
        assert result[1]["enabled"] is False

    def test_load_enabled_invokes_typed_register_and_toggles_single_plugin(self, temp_plugins_dir):
        plugin_a = temp_plugins_dir / "curators" / "alpha"
        plugin_a.mkdir(parents=True)
        (plugin_a / "plugin.yaml").write_text(
            yaml.safe_dump({"name": "Alpha", "type": "curator", "version": "1.0.0"}),
            encoding="utf-8",
        )
        (plugin_a / "__init__.py").write_text(
            "LOAD_COUNT = 0\n"
            "class AlphaScorer:\n"
            "    name = 'alpha'\n"
            "    def score(self, content):\n"
            "        return {'score': 4}\n"
            "def register(registry, context):\n"
            "    global LOAD_COUNT\n"
            "    LOAD_COUNT += 1\n"
            "    registry.register_scorer(context.plugin_key, AlphaScorer())\n",
            encoding="utf-8",
        )

        plugin_b = temp_plugins_dir / "curators" / "beta"
        plugin_b.mkdir(parents=True)
        (plugin_b / "plugin.yaml").write_text(
            yaml.safe_dump({"name": "Beta", "type": "curator", "version": "1.0.0"}),
            encoding="utf-8",
        )
        (plugin_b / "__init__.py").write_text(
            "class BetaScorer:\n"
            "    name = 'beta'\n"
            "    def score(self, content):\n"
            "        return {'score': 5}\n"
            "def register(registry, context):\n"
            "    registry.register_scorer(context.plugin_key, BetaScorer())\n",
            encoding="utf-8",
        )

        # Put sibling keys before `enabled` (which fragile regex toggling failed on)
        (temp_plugins_dir / "plugins.yaml").write_text(
            "plugins:\n"
            "  curators/alpha:\n"
            "    path: curators/alpha\n"
            "    enabled: true\n"
            "  curators/beta:\n"
            "    path: curators/beta\n"
            "    enabled: false\n",
            encoding="utf-8",
        )

        registry = PluginRegistry()
        manager = PluginManager(plugins_dir=temp_plugins_dir, registry=registry)
        manager.discover()
        manager.load_enabled()

        assert [s.name for s in registry.scorers] == ["alpha"]
        alpha_mod = manager.plugin_modules["curators/alpha"]
        assert alpha_mod.LOAD_COUNT == 1

        # Enabling beta loads ONLY beta without reloading alpha
        assert manager.set_enabled("curators/beta", True) is True
        assert sorted(s.name for s in registry.scorers) == ["alpha", "beta"]
        assert alpha_mod.LOAD_COUNT == 1

        persisted = yaml.safe_load((temp_plugins_dir / "plugins.yaml").read_text(encoding="utf-8"))
        assert persisted["plugins"]["curators/beta"]["enabled"] is True
        assert persisted["plugins"]["curators/beta"]["path"] == "curators/beta"

        # Disabling beta unregisters ONLY beta
        assert manager.set_enabled("curators/beta", False) is True
        assert [s.name for s in registry.scorers] == ["alpha"]

    def test_get_all_includes_disabled_plugins(self, tmp_path):
        pm = PluginManager(plugins_dir=None)
        pm.plugins["test/disabled"] = {
            "enabled": False,
            "path": str(tmp_path),
            "name": "Disabled Plugin",
            "type": "collector",
            "manifest": {"name": "Disabled Plugin", "version": "0.1", "description": "test"},
        }
        all_plugins = pm.get_all()
        assert len(all_plugins) == 1
        assert all_plugins[0]["enabled"] is False
        assert all_plugins[0]["version"] == "0.1"
