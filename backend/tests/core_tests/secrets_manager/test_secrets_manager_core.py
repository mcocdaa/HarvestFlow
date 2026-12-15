# @file backend/tests/core_tests/secrets_manager/test_secrets_manager_core.py
# @brief SecretsManager core functionality and concurrent refresh deduplication tests

import threading
import time

from core.secrets_manager import LocalSecretsClient, SecretsManager


class TestSecretsManagerConstructor:
    def test_default_constructor_sets_local_client_class(self):
        manager = SecretsManager()
        assert manager._client_class == LocalSecretsClient
        assert manager.client is None
        assert manager.sdk_available is False

    def test_init_creates_local_client_instance(self):
        manager = SecretsManager()
        manager.initialize([])
        assert isinstance(manager.client, LocalSecretsClient)
        assert manager.sdk_available is False


class TestSecretsManagerCollectSecretDefs:
    def setup_method(self):
        self.manager = SecretsManager()
        self.manager.initialize([])

    def test_empty_collection_when_no_inputs(self):
        assert self.manager._collect_secret_defs([]) == []

    def test_plugin_secrets_added_correctly(self):
        plugin_secrets = [
            {"name": "KEY1", "description": "desc1", "level": "required"},
            {"name": "KEY2", "description": "desc2", "level": "optional"},
        ]
        result = self.manager._collect_secret_defs(plugin_secrets)
        assert [item["name"] for item in result] == ["KEY1", "KEY2"]

    def test_duplicate_plugin_secrets_skipped(self):
        plugin_secrets = [
            {"name": "KEY1", "description": "desc1"},
            {"name": "KEY1", "description": "desc2"},
        ]
        result = self.manager._collect_secret_defs(plugin_secrets)
        assert len(result) == 1


class TestSecretsManagerResolveSecretValue:
    def setup_method(self):
        self.manager = SecretsManager()
        self.manager.initialize([])

    def test_returns_default_when_no_client_value(self):
        result = self.manager._resolve_secret_value({
            "name": "TEST_KEY",
            "level": "optional",
            "default": "default_value",
        })
        assert result == ("default_value", "default")

    def test_returns_empty_when_no_default(self):
        result = self.manager._resolve_secret_value({"name": "TEST_KEY", "level": "optional"})
        assert result == ("", "default")

    def test_generates_random_for_required_when_no_client(self):
        result = self.manager._resolve_secret_value({"name": "TEST_KEY", "level": "required"})
        assert isinstance(result[0], str) and len(result[0]) > 0


class TestSecretsManagerGetSecret:
    def test_get_secret_returns_empty_when_not_in_cache(self):
        manager = SecretsManager()
        manager.initialize([])
        assert manager.get_secret("TEST_KEY") == ""


class TestRefreshConcurrency:
    def test_serial_refresh(self):
        manager = SecretsManager()
        calls = []

        class FakeClient:
            def is_available(self):
                return True

            def get_secret(self, name):
                calls.append(name)
                return "new-value"

        manager.client = FakeClient()
        manager._set_cache("KEY", "old-value")

        assert manager.refresh_secret("KEY") == "new-value"
        assert calls == ["KEY"]

    def test_concurrent_refresh_single_fetch(self):
        manager = SecretsManager()
        calls = []
        barrier = threading.Barrier(3)

        class SlowClient:
            def is_available(self):
                return True

            def get_secret(self, name):
                calls.append(name)
                time.sleep(0.2)
                return "slow-value"

        manager.client = SlowClient()
        manager._set_cache("KEY2", "old-value")

        results = []

        def worker():
            barrier.wait(timeout=5.0)
            results.append(manager.refresh_secret("KEY2"))

        threads = [threading.Thread(target=worker) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(calls) == 1
        assert results == ["slow-value", "slow-value", "slow-value"]

    def test_waiting_thread_gets_refreshed_cache(self):
        manager = SecretsManager()
        calls = []

        class GateClient:
            def is_available(self):
                return True

            def get_secret(self, name):
                calls.append(name)
                time.sleep(0.1)
                return "gated-value"

        manager.client = GateClient()
        manager._set_cache("KEY3", "old-value")

        results = []
        threads = [
            threading.Thread(target=lambda: results.append(manager.refresh_secret("KEY3")))
            for _ in range(2)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert set(results) == {"gated-value"}
        assert len(calls) == 1
