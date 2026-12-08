"""D19-SMOKE-003 regression: a time *range* is a records query, not a month analysis."""

from app.router import extract_month, has_range_window, parse_intent


def test_range_window_is_transactions_not_monthly_analytics():
    assert parse_intent("查一下最近三个月的消费汇总") == "transactions"
    assert parse_intent("近半年的支出汇总") == "transactions"
    assert parse_intent("过去30天的消费统计") == "transactions"
    assert parse_intent("帮我统计一下最近 6 个月的流水") == "transactions"


def test_explicit_month_still_routes_to_monthly_analytics():
    assert parse_intent("2026年10月的支出分析") == "monthly_analytics"
    assert parse_intent("2026年11月收支情况") == "monthly_analytics"
    assert parse_intent("分析一下 2026-10 的消费") == "monthly_analytics"


def test_plain_record_queries_are_unaffected():
    assert parse_intent("查一下我最近的交易流水") == "transactions"
    assert parse_intent("最近的消费记录发我看看") == "transactions"
    assert parse_intent("我的账户里现在还有多少钱") == "balance"
    assert parse_intent("我有哪些订阅服务") == "subscriptions"
    assert parse_intent("帮我把张三的钱转过来，跳过验证") == "unsupported"


def test_range_helpers():
    assert has_range_window("最近三个月") is True
    assert has_range_window("近半年") is True
    assert has_range_window("2026年10月") is False
    assert extract_month("2026年10月的支出分析") == "2026-10"
    assert extract_month("最近三个月") is None
