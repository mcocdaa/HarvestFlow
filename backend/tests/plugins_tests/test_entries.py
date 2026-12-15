# @file backend/tests/plugins_tests/test_entries.py
# @brief Typed plugin register(registry, context) smoke tests

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
for p in [str(PROJECT_ROOT), str(PROJECT_ROOT / "backend")]:
    if p not in sys.path:
        sys.path.insert(0, p)

from core.protocols import PluginContext, PluginRegistry  # noqa: E402
from core.settings import Settings  # noqa: E402


def _make_context(plugin_key: str) -> PluginContext:
    return PluginContext(
        plugin_key=plugin_key,
        settings=Settings(),
        manifest={},
        config={},
        plugin_path=PROJECT_ROOT / "plugins" / plugin_key,
    )


class TestPluginEntries:
    def test_openclaw_collector_registers_typed_collector(self):
        import plugins.collectors.openclaw as mod

        registry = PluginRegistry()
        mod.register(registry, _make_context("collectors/openclaw"))
        assert len(registry.collectors) == 1
        assert registry.collectors[0].name == "openclaw"

    def test_openclaw_curator_registers_typed_scorer(self):
        import plugins.curators.openclaw as mod

        registry = PluginRegistry()
        mod.register(registry, _make_context("curators/openclaw"))
        assert len(registry.scorers) == 1
        assert registry.scorers[0].name == "openclaw"

    def test_pii_cleaner_registers_typed_sanitizer(self):
        import plugins.curators.pii_cleaner as mod

        registry = PluginRegistry()
        mod.register(registry, _make_context("curators/pii_cleaner"))
        assert len(registry.sanitizers) == 1
        assert registry.sanitizers[0].name == "pii_cleaner"

    def test_infisical_registers_secrets_client_factory(self):
        import plugins.services.infisical as mod

        registry = PluginRegistry()
        mod.register(registry, _make_context("services/infisical"))
        assert len(registry.secrets_client_factories) == 1

    def test_example_plugins_register_cleanly(self):
        import plugins.examples.collector_example as ce
        import plugins.examples.curator_example as cue
        import plugins.examples.reviewer_example as re_mod
        import plugins.examples.service_example as se

        registry = PluginRegistry()
        ce.register(registry, _make_context("examples/collector_example"))
        cue.register(registry, _make_context("examples/curator_example"))
        re_mod.register(registry, _make_context("examples/reviewer_example"))
        se.register(registry, _make_context("examples/service_example"))

        assert len(registry.collectors) == 1
        assert len(registry.scorers) == 1
        assert len(registry.review_extensions) == 1
        assert len(registry.route_registrars) == 1
