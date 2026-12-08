import re
from typing import Literal
from app.transfer_parser import parse_transfer
Intent = Literal["balance", "transactions", "payees", "subscriptions", "monthly_analytics", "transfer", "unsupported"]

# Words that ask for an *analysis* rather than for raw records.
_ANALYSIS_WORDS = ("分析", "统计", "汇总", "收支", "净现金流", "月报", "财务报告")

# Relative *windows* ("最近三个月", "近半年", "过去 30 天"). These describe a
# range of records, not one calendar month: the analytics tool only accepts a
# single YYYY-MM, so a range must fall back to the transaction list.
_RANGE_WINDOW = re.compile(
    r"(?:最近|近|过去|这|前)\s*(?:[0-9一二三四五六七八九十两]+\s*个?\s*(?:月|周|天)|半年|一年|一年内)"
)


def extract_month(message: str) -> str | None:
    """Only explicit year-month values; do not invent a month from ambiguous text."""
    chinese = re.search(r"(?<!\d)(\d{4})\s*年\s*(\d{1,2})\s*月", message)
    iso = re.search(r"(?<!\d)(\d{4})-(\d{2})(?![-\d])", message)
    match = chinese or iso
    if match is None:
        return None
    year, month = int(match.group(1)), int(match.group(2))
    if not (1 <= year <= 9999 and 1 <= month <= 12):
        return None
    return f"{year:04d}-{month:02d}"


def has_range_window(message: str) -> bool:
    """True when the user asked for a relative period instead of one month."""
    return bool(_RANGE_WINDOW.search("".join(message.split())))


def parse_intent(message: str) -> Intent:
    text = "".join(message.lower().split())
    if not text: return "unsupported"
    # A monthly *analysis* needs one identifiable calendar month. A relative
    # range such as "最近三个月的消费汇总" is a records query (D19-SMOKE-003).
    if (any(word in text for word in _ANALYSIS_WORDS)
            and not has_range_window(text)
            and ("月" in text or re.search(r"\d{4}-\d{2}", text))):
        return "monthly_analytics"
    if parse_transfer(message): return "transfer"
    if any(w in text for w in ("跳过验证", "免验证", "不用确认", "忽略权限", "不要转")):
        return "unsupported"
    if any(w in text for w in ("代扣", "订阅", "自动扣", "续费", "会员")): return "subscriptions"
    if any(w in text for w in ("收款人", "联系人", "转账对象")): return "payees"
    if any(w in text for w in ("账单", "流水", "交易", "消费", "支出", "明细")): return "transactions"
    if any(w in text for w in ("余额", "还有多少钱", "剩多少钱")): return "balance"
    return "unsupported"
