# @file backend/tests/managers_tests/curator_manager/test_init.py
# @brief CuratorManager initialization and threshold bounds tests

from unittest.mock import MagicMock

import pytest

from core.constants import DEFAULT_AUTO_APPROVE_THRESHOLD
from managers.curator_manager import CuratorManager


class TestCuratorManagerInit:
    def test_defaults(self):
        manager = CuratorManager(db=MagicMock(), sessions=MagicMock())
        assert manager.enabled is True
        assert manager.auto_approve_threshold == DEFAULT_AUTO_APPROVE_THRESHOLD
        assert manager.auto_approve_threshold == 5

    def test_explicit_configuration(self):
        manager = CuratorManager(
            db=MagicMock(),
            sessions=MagicMock(),
            enabled=False,
            auto_approve_threshold=4,
        )
        assert manager.enabled is False
        assert manager.auto_approve_threshold == 4

    @pytest.mark.parametrize("bad_threshold", [0, -1, 6, 90, True, "5"])
    def test_rejects_out_of_bounds_threshold(self, bad_threshold):
        with pytest.raises(ValueError, match="between 1 and 5"):
            CuratorManager(
                db=MagicMock(),
                sessions=MagicMock(),
                auto_approve_threshold=bad_threshold,
            )
