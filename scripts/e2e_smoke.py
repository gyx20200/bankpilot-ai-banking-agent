#!/usr/bin/env python
"""端到端冒烟脚本：登录 → 余额 → 流水 → 预约列表 → 转账准备并拒绝 → 理财只读。

设计原则：
- 只调用 Agent 网关与 Java 银行接口，不直连数据库；
- 只做可回滚动作（拒绝审批、只读查询），不产生真实资金变化；
- 任一步骤失败即以非 0 退出，便于 CI / 演示前自检。

Docker 环境（推荐）：
    docker compose exec -T agent-service python - < scripts/e2e_smoke.py

本机环境：
    set JAVA_BASE=http://127.0.0.1:8080
    set AGENT_BASE=http://127.0.0.1:8000
    python scripts/e2e_smoke.py

可选环境变量：E2E_USER / E2E_PASS（默认 xiaoming / Demo@123456）；
登录失败时会自动注册一个随机手机号的演示用户。
"""
from __future__ import annotations

import os
import random
import sys
import time
import uuid

import httpx

_IN_DOCKER = os.path.exists("/.dockerenv")
JAVA = os.environ.get(
    "JAVA_BASE", "http://banking-backend:8080" if _IN_DOCKER else "http://127.0.0.1:8080"
).rstrip("/")
AGENT = os.environ.get("AGENT_BASE", "http://127.0.0.1:8000").rstrip("/")
USER = os.environ.get("E2E_USER", "xiaoming")
PASSWORD = os.environ.get("E2E_PASS", "Demo@123456")

_results: list[tuple[str, str, int, float]] = []


def _rid() -> str:
    return uuid.uuid4().hex


def call(name: str, method: str, url: str, **kwargs) -> tuple[int, dict]:
    started = time.perf_counter()
    try:
        with httpx.Client(timeout=60.0) as client:
            response = client.request(method, url, **kwargs)
        elapsed = (time.perf_counter() - started) * 1000
    except Exception as exc:  # noqa: BLE001 - 冒烟脚本需要把网络异常也记为失败
        _results.append((name, f"ERROR {type(exc).__name__}", 0, 0.0))
        return 0, {}
    try:
        body = response.json()
    except Exception:  # noqa: BLE001
        body = {"_raw": response.text[:200]}
    detail = ""
    if isinstance(body, dict):
        detail = str(
            body.get("status")
            or body.get("code")
            or body.get("reply", "")[:40]
            or body.get("error", "")
        )
    ok = 200 <= response.status_code < 300
    _results.append((name, detail, response.status_code, elapsed))
    return (response.status_code if ok else 0), body if isinstance(body, dict) else {}


def login() -> str | None:
    status, body = call(
        "登录",
        "POST",
        f"{JAVA}/api/auth/login",
        json={"username": USER, "password": PASSWORD},
    )
    if not status:
        suffix = f"{random.randint(1000, 9999)}"
        phone = f"139{random.randint(10_000_000, 99_999_999)}"
        call(
            "注册演示用户",
            "POST",
            f"{JAVA}/api/auth/register",
            json={
                "username": f"e2e_{suffix}",
                "password": PASSWORD,
                "realName": "E2E演示",
                "phone": phone,
                "email": f"e2e_{suffix}@bankpilot.test",
            },
        )
        status, body = call(
            "登录(新用户)",
            "POST",
            f"{JAVA}/api/auth/login",
            json={"username": f"e2e_{suffix}", "password": PASSWORD},
        )
    if not status:
        return None
    # 登录返回的是不透明 token（非 JWT），直接原样用于 Authorization 头
    return body.get("token") or body.get("accessToken")


def agent_start(headers: dict, conversation: str, message: str) -> dict:
    request_id = _rid()
    call(
        "  · 记录 USER 消息",
        "POST",
        f"{AGENT}/api/agent/conversations/{conversation}/messages",
        headers=headers,
        json={"content": message, "requestId": request_id},
    )
    _, body = call(
        f"对话·{message[:8]}",
        "POST",
        f"{AGENT}/api/agent/workflows/dynamic/start",
        headers=headers,
        json={
            "conversationId": conversation,
            "message": message,
            "userMessageRequestId": request_id,
        },
    )
    return body


def main() -> int:
    token = login()
    if token is None:
        print("[FAIL] 无法登录，检查 Java 服务与演示账号是否可用")
        return 1
    headers = {"Authorization": f"Bearer {token}", "X-Agent-Request-Id": _rid()}

    call("Agent 健康检查", "GET", f"{AGENT}/api/agent/health")

    _, created = call(
        "创建会话",
        "POST",
        f"{AGENT}/api/agent/conversations",
        headers=headers,
        json={"title": "E2E 冒烟"},
    )
    conversation = str(
        created.get("id") or created.get("conversationId") or created.get("conversation_id") or ""
    )
    if not conversation:
        print("[FAIL] 无法创建会话")
        return 1
    balance = agent_start(headers, conversation, "帮我查一下账户余额")
    transactions = agent_start(headers, conversation, "帮我查一下上个月的流水")
    schedules = agent_start(headers, conversation, "查看预约转账记录")

    transfer = agent_start(
        headers,
        conversation,
        "给李四转1元，备注自检",
    )
    if transfer.get("status") in {
        "WAITING_TRANSFER_APPROVAL",
        "WAITING_TRANSFER_AUTH",
        "WAITING_TRANSFER_OTP",
    }:
        call(
            "拒绝转账(不产生资金变动)",
            "POST",
            f"{AGENT}/api/agent/workflows/dynamic/resume",
            headers=headers,
            json={
                "threadId": transfer.get("threadId") or "",
                "approved": False,
            },
        )

    call("理财画像(只读)", "GET", f"{AGENT}/api/agent/investments/profile", headers=headers)

    width = max(len(row[0]) for row in _results)
    print(f"{'步骤'.ljust(width)}  {'HTTP':>4}  {'耗时(ms)':>8}  状态")
    for name, detail, code, elapsed in _results:
        flag = "OK " if 200 <= code < 300 else "FAIL"
        print(f"{name.ljust(width)}  {code:>4}  {elapsed:>8.0f}  {flag} {detail}")

    failed = [row[0] for row in _results if not 200 <= row[2] < 300]
    if failed:
        print(f"\n[FAIL] {len(failed)} 个步骤失败：{'、'.join(failed)}")
        return 1
    print(f"\n[PASS] 全部 {len(_results)} 个步骤通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
