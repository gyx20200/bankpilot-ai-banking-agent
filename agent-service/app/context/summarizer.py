"""Rolling conversation summary for the planner context.

Before this module, ``PlannerContext.summary`` was a reserved field: the D2
context manager could carry a summary but nothing ever produced one, so long
conversations simply lost their older turns once the recent window filled up.

This module compresses the turns that fall outside the recent window into a
short running summary using the same OpenAI-compatible Chat Completions
endpoint as the task planner, so a follow-up such as "那再帮我按类别拆分一下"
can still resolve the month or payee mentioned several turns earlier.

Design constraints (same as the planner/LLM router):

* Only text that Java already persisted is summarised. No bearer token, no bank
  response payload and no account number is ever put in the model input.
* Fail-closed by default: if the model is disabled, unconfigured, times out or
  answers empty, the previous summary is returned unchanged. A broken summary
  degrades context, never authorisation.
* The summary is bounded (``MAX_SUMMARY_CHARS``) and cached per conversation so
  a long chat does not re-summarise the whole history on every turn.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Sequence
from dataclasses import dataclass

import httpx

logger = logging.getLogger(__name__)

SUMMARY_MODE_ENV = "BANKPILOT_SUMMARY_MODE"
DEFAULT_SUMMARY_MODE = "llm"
MAX_SUMMARY_CHARS = 1200
SUMMARY_MAX_TOKENS = 320
SUMMARY_TIMEOUT_SECONDS = 20

SUMMARY_SYSTEM_PROMPT = """你是银行对话的上下文压缩器，只输出摘要正文，不要解释。
把给定的历史对话压缩成不超过 400 汉字的中文摘要，必须保留：
1. 用户查询过的时间范围或具体月份（如「2026-10」「最近三个月」）；
2. 涉及的收款人姓名、金额、业务类型（余额/流水/分析/转账建单）；
3. 已经确认的结论和仍未完成的意图；
4. 用户明确表达的偏好或限制（如「不要确认」「只看支出」）。
禁止编造历史中没有出现的月份、金额、收款人或账户信息。"""


@dataclass(frozen=True)
class SummaryResult:
    """Outcome of one rolling-summary attempt."""

    summary: str
    updated: bool
    reason: str = ""


def mode() -> str:
    """Return ``llm`` or ``off`` for the rolling summary."""
    return (os.getenv(SUMMARY_MODE_ENV) or DEFAULT_SUMMARY_MODE).strip().lower()


def model_configured() -> bool:
    return bool(
        os.getenv("MODEL_API_KEY", "").strip()
        and os.getenv("MODEL_BASE_URL", "").strip()
        and os.getenv("MODEL_NAME", "").strip()
    )


def enabled() -> bool:
    return mode() != "off" and model_configured()


def _endpoint() -> str:
    base = os.getenv("MODEL_BASE_URL", "").strip().rstrip("/")
    if not base.startswith("https://"):
        raise ValueError("MODEL_BASE_URL 必须是 HTTPS 地址")
    return base if base.endswith("/chat/completions") else base + "/chat/completions"


def render_turns(turns: Sequence) -> str:
    """Render persisted turns as plain ``角色：内容`` lines."""

    lines: list[str] = []
    for turn in turns:
        role = getattr(turn, "role", None) or (turn.get("role") if isinstance(turn, dict) else None)
        content = getattr(turn, "content", None) or (turn.get("content") if isinstance(turn, dict) else None)
        if not isinstance(content, str) or not content.strip():
            continue
        label = "用户" if str(role).upper() == "USER" else "客服"
        lines.append(f"{label}：{content.strip()}")
    return "\n".join(lines)


def clamp_summary(text: str) -> str:
    """Keep a summary inside the model/context budget without splitting a word."""

    cleaned = " ".join((text or "").split())
    if len(cleaned) <= MAX_SUMMARY_CHARS:
        return cleaned
    return cleaned[: MAX_SUMMARY_CHARS - 1].rstrip() + "…"


async def summarize_turns(previous_summary: str | None, turns: Sequence) -> SummaryResult:
    """Compress ``turns`` into a summary, keeping ``previous_summary`` on failure."""

    previous = clamp_summary(previous_summary or "")
    if not turns:
        return SummaryResult(summary=previous, updated=False, reason="no_turns")
    if not enabled():
        return SummaryResult(summary=previous, updated=False, reason="summary_disabled")

    body = {
        "model": os.environ["MODEL_NAME"].strip(),
        "messages": [
            {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    "已有摘要（可能为空）：\n"
                    f"{previous or '（无）'}\n\n"
                    "需要并入摘要的历史对话：\n"
                    f"{render_turns(turns)}"
                ),
            },
        ],
        "temperature": 0,
        "max_tokens": SUMMARY_MAX_TOKENS,
    }
    headers = {
        "Authorization": "Bearer " + os.environ["MODEL_API_KEY"].strip(),
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=SUMMARY_TIMEOUT_SECONDS, follow_redirects=False) as client:
            response = await client.post(_endpoint(), headers=headers, json=body)
            response.raise_for_status()
            payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError("empty summary")
        return SummaryResult(summary=clamp_summary(content), updated=True, reason="ok")
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        logger.warning("summary_unavailable reason=%s", type(exc).__name__)
        return SummaryResult(summary=previous, updated=False, reason="summary_unavailable")


class SummaryStore:
    """In-process summary cache keyed by conversation id.

    Production would persist this next to the conversation in Java; the demo
    keeps it in memory and caps the number of tracked conversations.
    """

    def __init__(self, capacity: int = 256) -> None:
        self._items: dict[str, tuple[str, int]] = {}
        self._capacity = capacity

    def get(self, conversation_id: str) -> tuple[str, int]:
        return self._items.get(str(conversation_id), ("", 0))

    def put(self, conversation_id: str, summary: str, covered_turns: int) -> None:
        if len(self._items) >= self._capacity:
            self._items.pop(next(iter(self._items)))
        self._items[str(conversation_id)] = (summary, covered_turns)

    def clear(self) -> None:
        self._items.clear()


store = SummaryStore()
