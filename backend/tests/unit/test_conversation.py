"""会话清空阈值单元测试（FR-009）。"""

from src.config import get_settings
from src.services.conversation import should_clear_context


def test_under_threshold_keeps_context() -> None:
    settings = get_settings()
    assert not should_clear_context(settings.turn_limit)
    assert not should_clear_context(settings.turn_limit - 1)


def test_over_threshold_clears_context() -> None:
    settings = get_settings()
    assert should_clear_context(settings.turn_limit + 1)
