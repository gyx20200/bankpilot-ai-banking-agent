
from datetime import date

from app.graph.task_planner import (
    _month_in_request,
    contextual_month_from_history,
)


TODAY = date(2026, 12, 4)


def test_chinese_explicit_month():
    assert _month_in_request(
        "查询2026年九月收支", TODAY
    ) == "2026-09"

    assert _month_in_request(
        "查询2026年十一月收支", TODAY
    ) == "2026-11"


def test_chinese_relative_year():
    assert _month_in_request(
        "查询今年九月收支", TODAY
    ) == "2026-09"

    assert _month_in_request(
        "查询去年十二月收支", TODAY
    ) == "2025-12"


def test_inherit_year_with_chinese_month():
    context = {
        "recent_messages": [
            {
                "role": "USER",
                "content": "帮我查询2026年8月的收支情况",
            }
        ]
    }

    assert contextual_month_from_history(
        "那九月呢？",
        context,
        TODAY,
    ) == "2026-09"


def test_inherit_year_with_arabic_month():
    context = {
        "recent_messages": [
            {
                "role": "USER",
                "content": "查询2026年8月收支",
            }
        ]
    }

    assert contextual_month_from_history(
        "那9月呢？",
        context,
        TODAY,
    ) == "2026-09"


def test_inherit_multiple_chinese_months():
    context = {
        "recent_messages": [
            {
                "role": "USER",
                "content": "查询2026年8月收支",
            }
        ]
    }

    assert contextual_month_from_history(
        "那十月呢？",
        context,
        TODAY,
    ) == "2026-10"

    assert contextual_month_from_history(
        "那十二月呢？",
        context,
        TODAY,
    ) == "2026-12"


def test_no_year_in_history_should_not_guess():
    context = {
        "recent_messages": [
            {
                "role": "USER",
                "content": "你好",
            }
        ]
    }

    assert contextual_month_from_history(
        "那九月呢？",
        context,
        TODAY,
    ) is None
