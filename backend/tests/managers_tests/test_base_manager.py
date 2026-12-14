# @file backend/tests/managers_tests/test_base_manager.py
# @brief BaseManager interface and AppContainer instantiation tests

from managers import (
    BaseManager,
    CollectorManager,
    CuratorManager,
    ExporterManager,
    ReviewerManager,
    SessionManager,
)

ALL_MANAGER_CLASSES = [
    SessionManager,
    CollectorManager,
    CuratorManager,
    ReviewerManager,
    ExporterManager,
]


class TestBaseManagerInterface:
    def test_all_business_managers_inherit_base_manager(self):
        for cls in ALL_MANAGER_CLASSES:
            assert issubclass(cls, BaseManager), f"{cls.__name__} does not inherit BaseManager"

    def test_container_managers_inherit_base_manager(self, container):
        for instance in [
            container.sessions,
            container.collector,
            container.curator,
            container.reviewer,
            container.exporter,
        ]:
            assert isinstance(instance, BaseManager)


class TestErrorResult:
    def test_structure(self):
        bm = BaseManager()
        assert bm.error_result("s1", "session not found") == {
            "session_id": "s1",
            "error": "session not found",
        }
