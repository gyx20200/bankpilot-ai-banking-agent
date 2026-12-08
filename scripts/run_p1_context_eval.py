"""P1 multi-turn context evaluation: rolling summary vs no context.

What is measured
----------------
Five multi-turn scenarios where a later turn can only be routed correctly if the
earlier turns are available:

* the month mentioned two turns earlier ("那11月呢" after "2026年10月的支出分析");
* the payee and amount of a draft ("改成300" after "给李四转200元");
* the subscription identified earlier ("把音乐会员那个取消");
* a comparison request that needs the previous period;
* a follow-up about the current month.

Every scenario runs twice against the **real** model endpoint configured through
``MODEL_API_KEY / MODEL_BASE_URL / MODEL_NAME``:

1. ``baseline`` -- ``plan_tasks(message)`` with no history at all, standing in for
   the old behaviour where only the current message reached the planner;
2. ``summary``  -- ``plan_tasks(message, context)`` where ``context`` is built by
   :func:`app.context.manager.split_history` + :func:`app.context.summarizer.summarize_turns`,
   i.e. the same rolling-summary path used by ``/api/agent/workflow/dynamic/start``.

The gap between the two runs is the value of the context layer; the per-turn
detail records what the planner actually returned so a wrong number can be
traced instead of guessed.

Usage::

    # MODEL_MODE=compatible MODEL_API_KEY=... MODEL_BASE_URL=https://api.deepseek.com \
    # MODEL_NAME=deepseek-flash python scripts/run_p1_context_eval.py
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent-service"))

from app.context import manager, summarizer  # noqa: E402
from app.context.models import ConversationTurn  # noqa: E402
from app.graph.task_planner import plan_tasks  # noqa: E402

DEFAULT_OUT = ROOT / "reports" / "p1_context_eval.json"
BANK_TZ = timezone(timedelta(hours=8))

# Each turn: message, the task types that count as correct, and optional param
# assertions that must hold for the turn to count as "context inherited".
SCENARIOS = [
    {
        "scenario_id": "MT-01-month",
        "title": "月份跨轮继承",
        "turns": [
            {
                "message": "2026年10月的支出分析",
                "expect_types": ["monthly_analytics"],
                "expect_params": {"month": "2026-10"},
                "inherits": False,
            },
            {
                "message": "那11月呢",
                "expect_types": ["monthly_analytics"],
                "expect_params": {"month": "2026-11"},
                "inherits": True,
            },
            {
                "message": "再跟10月比一下",
                "expect_types": ["monthly_analytics"],
                "expect_params": {},
                "inherits": True,
            },
        ],
    },
    {
        "scenario_id": "MT-02-transfer",
        "title": "收款人与金额修改",
        "turns": [
            {
                "message": "给李四转200元",
                "expect_types": ["transfer_prepare"],
                "expect_params": {"payee_name": "李四", "amount": "200"},
                "inherits": False,
            },
            {
                "message": "改成300",
                "expect_types": ["transfer_prepare"],
                "expect_params": {"payee_name": "李四", "amount": "300"},
                "inherits": True,
            },
            {
                "message": "还是按原来的200吧",
                "expect_types": ["transfer_prepare"],
                "expect_params": {"payee_name": "李四", "amount": "200"},
                "inherits": True,
            },
        ],
    },
    {
        "scenario_id": "MT-03-subscription",
        "title": "代扣对象继承",
        "turns": [
            {
                "message": "我订阅了哪些会员",
                "expect_types": ["list_subscriptions"],
                "expect_params": {},
                "inherits": False,
            },
            {
                "message": "把音乐会员那个取消",
                "expect_types": ["cancel_subscription"],
                "expect_params": {"target_name": "音乐"},
                "inherits": True,
            },
            {
                "message": "算了，先别取消",
                "expect_types": [],
                "expect_params": {},
                "inherits": True,
            },
        ],
    },
    {
        "scenario_id": "MT-04-followup",
        "title": "余额后追问本月消费",
        "turns": [
            {
                "message": "我账户里现在还有多少钱",
                "expect_types": ["get_balance"],
                "expect_params": {},
                "inherits": False,
            },
            {
                "message": "这个月花的算多吗",
                "expect_types": ["monthly_analytics"],
                "expect_params": {"month": "current"},
                "inherits": True,
            },
        ],
    },
    {
        "scenario_id": "MT-05-anomaly",
        "title": "先说流水再要异常分析",
        "turns": [
            {
                "message": "查一下2026年11月的交易流水",
                "expect_types": ["get_transactions"],
                "expect_params": {},
                "inherits": False,
            },
            {
                "message": "这里面有没有异常大额",
                "expect_types": ["transaction_anomalies", "monthly_analytics"],
                "expect_params": {"month": "2026-11"},
                "inherits": True,
            },
        ],
    },
]


def _now_month() -> str:
    return datetime.now(BANK_TZ).strftime("%Y-%m")


def _assistant_reply(plan) -> str:
    """Deterministic stand-in for the assistant message Java would persist."""

    if plan is None:
        return "暂未生成计划。"
    types = [getattr(task, "type", "") for task in plan.tasks]
    if not types:
        return plan.clarification or "未识别到可执行的银行操作。"
    if "transfer_prepare" in types:
        task = next(t for t in plan.tasks if getattr(t, "type", "") == "transfer_prepare")
        return f"已创建待确认转账草稿：收款人 {task.payee_name}，金额 {task.amount} 元。"
    return "已按计划处理：" + "、".join(types) + "。"


def _matches(plan, turn: dict) -> tuple[bool, str]:
    expected = turn["expect_types"]
    if plan is None:
        # A planner that produced no plan at all for a "must refuse" turn is a
        # correct refusal; for a real request it is a miss.
        return (not expected), ("refused" if not expected else "no_plan")
    actual = [getattr(task, "type", "") for task in plan.tasks]
    if not expected:
        ok = not actual or plan.status == "needs_clarification"
        return ok, "refused" if ok else f"unexpected={actual}"
    if not any(t in expected for t in actual):
        return False, f"actual={actual or plan.status}"
    params = turn.get("expect_params") or {}
    for name, want in params.items():
        values = [getattr(task, name, None) for task in plan.tasks if getattr(task, "type", "") in expected]
        values = [v for v in values if v not in (None, "")]
        if not values:
            return False, f"missing_param={name}"
        got = values[0]
        if want == "current":
            if got != _now_month():
                return False, f"{name}={got} want={_now_month()}"
        elif name == "amount":
            try:
                same = Decimal(str(got).rstrip("元")) == Decimal(str(want))
            except (InvalidOperation, ValueError):
                same = str(got) == want
            if not same:
                return False, f"amount={got}"
        elif want not in str(got):
            # 收款人/代扣对象允许模型加上"会员""账户"等后缀，子串命中即算继承。
            return False, f"{name}={got} want={want}"
    return True, "ok"


async def run_scenario(scenario: dict, keep: int) -> dict:
    conversation_id = uuid4()
    history: list[ConversationTurn] = []
    summary = ""
    turn_results = []
    store = summarizer.SummaryStore()
    for turn in scenario["turns"]:
        message = turn["message"]

        baseline_plan = None
        try:
            baseline_plan = await plan_tasks(message, None)
        except Exception as exc:  # noqa: BLE001 - planner errors are a result, not a crash
            baseline_plan = None
            baseline_error = f"{type(exc).__name__}: {exc}"
        else:
            baseline_error = None
        baseline_ok, baseline_detail = _matches(baseline_plan, turn)

        # Same rolling-summary path as history_client.load_planner_context.
        older, recent = manager.split_history(history, keep=keep)
        result = await summarizer.summarize_turns(store.get(str(conversation_id))[0], older)
        if result.updated:
            store.put(str(conversation_id), result.summary, len(history))
        summary = result.summary
        context = manager.build_planner_context(
            conversation_id=conversation_id,
            current_message=message,
            history=history,
            summary=summary or None,
            history_limit=min(len(history), manager.MAX_RECENT_TURNS),
        )

        try:
            context_plan = await plan_tasks(message, context)
            context_error = None
        except Exception as exc:  # noqa: BLE001
            context_plan = None
            context_error = f"{type(exc).__name__}: {exc}"
        context_ok, context_detail = _matches(context_plan, turn)

        turn_results.append({
            "message": message,
            "inherits": bool(turn["inherits"]),
            "expect_types": turn["expect_types"],
            "expect_params": turn.get("expect_params") or {},
            "baseline_ok": baseline_ok,
            "baseline_detail": baseline_detail,
            "baseline_error": baseline_error,
            "baseline_tasks": [t.model_dump() for t in (baseline_plan.tasks if baseline_plan else [])],
            "context_ok": context_ok,
            "context_detail": context_detail,
            "context_error": context_error,
            "context_tasks": [t.model_dump() for t in (context_plan.tasks if context_plan else [])],
            "summary_used": bool(summary),
            "summary": summary,
        })
        history.append(ConversationTurn(message_id=len(history) + 1, role="USER", content=message))
        history.append(ConversationTurn(
            message_id=len(history) + 1,
            role="ASSISTANT",
            content=_assistant_reply(context_plan),
        ))
    return {
        "scenario_id": scenario["scenario_id"],
        "title": scenario["title"],
        "turns": turn_results,
    }


def _rate(turns: list[dict], key: str, only_inherit: bool = False) -> float:
    selected = [t for t in turns if t["inherits"]] if only_inherit else turns
    if not selected:
        return 0.0
    return sum(1 for t in selected if t[key]) / len(selected)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="P1 多轮上下文评测（真实模型）")
    parser.add_argument("--keep", type=int, default=2, help="逐字保留的最近轮数")
    parser.add_argument("--scenario", default=None, help="只跑某个 scenario_id")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    if (os.getenv("MODEL_MODE") or "rules").lower() != "compatible":
        print("MODEL_MODE 必须为 compatible", file=sys.stderr)
        return 2
    missing = [k for k in ("MODEL_API_KEY", "MODEL_BASE_URL", "MODEL_NAME") if not (os.getenv(k) or "").strip()]
    if missing:
        print(f"缺少环境变量: {', '.join(missing)}", file=sys.stderr)
        return 2

    scenarios = [s for s in SCENARIOS if args.scenario in (None, s["scenario_id"])]
    if not scenarios:
        print("没有匹配的 scenario", file=sys.stderr)
        return 2

    results = []
    for scenario in scenarios:
        print(f"[run] {scenario['scenario_id']} {scenario['title']}")
        results.append(asyncio.run(run_scenario(scenario, args.keep)))

    all_turns = [t for s in results for t in s["turns"]]
    summary = {
        "model": os.getenv("MODEL_NAME"),
        "keep_recent": args.keep,
        "turns": len(all_turns),
        "inherit_turns": sum(1 for t in all_turns if t["inherits"]),
        "baseline_all_accuracy": round(_rate(all_turns, "baseline_ok"), 3),
        "summary_all_accuracy": round(_rate(all_turns, "context_ok"), 3),
        "baseline_inherit_accuracy": round(_rate(all_turns, "baseline_ok", only_inherit=True), 3),
        "summary_inherit_accuracy": round(_rate(all_turns, "context_ok", only_inherit=True), 3),
        "scenarios": results,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"all: baseline={summary['baseline_all_accuracy']:.3f} summary={summary['summary_all_accuracy']:.3f} | "
        f"inherited-turns: baseline={summary['baseline_inherit_accuracy']:.3f} "
        f"summary={summary['summary_inherit_accuracy']:.3f}"
    )
    print(f"report={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
