# @file backend/tests/core_tests/secrets_manager/test_file_loading.py
# @brief SecretsManager YAML loading tests

from core.secrets_manager import SecretsManager
from core.settings import Settings


class TestSecretsManagerFileLoading:
    def test_load_from_secrets_yaml(self, tmp_path):
        yaml_path = tmp_path / "secrets.yaml"
        yaml_path.write_text(
            "secrets:\n"
            "  - name: CORE_KEY1\n"
            "    description: Core Key 1\n"
            "    level: required\n"
            "  - name: CORE_KEY2\n"
            "    description: Core Key 2\n"
            "    level: optional\n"
            "    default: default_value\n",
            encoding="utf-8",
        )
        manager = SecretsManager(settings=Settings(secrets_yaml=yaml_path))
        manager.initialize([])
        result = manager._collect_secret_defs([])

        assert len(result) == 2
        assert any(d["name"] == "CORE_KEY1" for d in result)
        assert any(d["name"] == "CORE_KEY2" for d in result)
        assert any(d["source"] == "core" for d in result)

    def test_skips_nonexistent_yaml(self, tmp_path):
        manager = SecretsManager(settings=Settings(secrets_yaml=tmp_path / "missing.yaml"))
        manager.initialize([])
        assert manager._collect_secret_defs([]) == []

    def test_handles_invalid_yaml(self, tmp_path):
        yaml_path = tmp_path / "bad.yaml"
        yaml_path.write_text("this is not valid yaml: : :", encoding="utf-8")
        manager = SecretsManager(settings=Settings(secrets_yaml=yaml_path))
        manager.initialize([])
        assert manager._collect_secret_defs([]) == []

    def test_skips_duplicate_secrets(self, tmp_path):
        yaml_path = tmp_path / "dup.yaml"
        yaml_path.write_text(
            "secrets:\n"
            "  - name: DUPLICATE_KEY\n"
            "    description: From file\n"
            "    level: optional\n",
            encoding="utf-8",
        )
        manager = SecretsManager(settings=Settings(secrets_yaml=yaml_path))
        manager.initialize([
            {"name": "DUPLICATE_KEY", "level": "optional", "source": "plugin"},
            {"name": "UNIQUE_KEY", "level": "required", "source": "plugin"},
        ])
        assert manager._get_cache("DUPLICATE_KEY") is not None
        assert manager._get_cache("UNIQUE_KEY") is not None

    def test_empty_yaml_file(self, tmp_path):
        yaml_path = tmp_path / "empty.yaml"
        yaml_path.write_text("", encoding="utf-8")
        manager = SecretsManager(settings=Settings(secrets_yaml=yaml_path))
        manager.initialize([])
        assert manager._collect_secret_defs([]) == []
