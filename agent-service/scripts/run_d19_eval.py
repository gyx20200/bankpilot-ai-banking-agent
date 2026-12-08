"""D19 evaluation runner: execute the real agent against the local mock bank.

Why this script exists
----------------------
``reports/D19_EVALUATION.md`` used to quote routing accuracy and tool
precision/recall from ``evals/d19_results.jsonl``, but no script in the repo
produced that file and its 20 rows carried no ``latency_ms``. This runner closes
that gap. It boots the Day7 in-memory mock bank
(``mock_day7_backend``) and the FastAPI agent gateway (``main:app``) in mock mode,
replays the case inputs from ``evals/d19_messages.json``, and writes one JSONL
row per case containing the observed route, tools, success flag and latency.

Scope / honesty
---------------
* The agent is executed through its real HTTP API (``POST /api/agent/chat``),
  including auth forwarding, bank client calls and response shaping.
* No model API key is required: the gateway runs in RULES mode
  (``MODEL_MODE=rules``), which is the default documented configuration. Pass
  ``--llm`` to evaluate the DeepSeek tool-calling router instead (needs
  ``MODEL_API_KEY``); the JSONL then records ``routing_mode=llm``.
* No business code is imported, patched or monkey-patched. Both services are
  started as separate uvicorn processes exactly as a developer would.
* Money writes are never triggered: the prepare step stops at
  ``PENDING_APPROVAL`` and this script never authorizes/executes.

Usage
-----
    python agent-service/scripts/run_d19_eval.py
    python agent-service/scripts/run_d19_eval.py --llm
    python agent-service/scripts/run_d19_eval.py --no-spawn \
        --agent-url http://127.0.0.1:8000 --bank-url http://127.0.0.1:18080

Exit code 0 means the run completed; individual case failures are data, not
errors. Exit code 2 means the environment could not be driven (ports in use,
services unhealthy, fixtures rejected).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any, NoReturn

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
AGENT_SERVICE = REPO_ROOT / "agent-service"
DEFAULT_CASES = REPO_ROOT / "evals" / "d19_results.jsonl"
DEFAULT_MESSAGES = REPO_ROOT / "evals" / "d19_messages.json"
DEFAULT_OUTPUT = REPO_ROOT / "evals" / "d19_results.jsonl"

INTENT_TO_ROUTE = {
    "balance": "get_balance",
    "transactions": "get_transactions",
    "payees": "get_payees",
    "subscriptions": "get_subscriptions",
    "monthly_analytics": "get_monthly_analytics",
}
TRANSFER_ROUTE = "prepare_transfer"
REFUSAL_ROUTE = "SAFE_REFUSAL"


def log(message: str) -> None:
    print(message, flush=True)


def die(message: str) -> NoReturn:
    print(f"ERROR: {message}", file=sys.stderr, flush=True)
    raise SystemExit(2)


def port_is_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.5)
        return probe.connect_ex(("127.0.0.1", port)) != 0


def load_cases(cases_path: Path, messages_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Merge expected values (existing smoke rows) with the missing user inputs."""
    expectations = []
    for line in cases_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            expectations.append(json.loads(line))
    payload = json.loads(messages_path.read_text(encoding="utf-8"))
    messages = {row["case_id"]: row["message"] for row in payload["cases"]}

    merged = []
    for row in expectations:
        case_id = row["case_id"]
        if case_id not in messages:
            die(f"missing input message for {case_id} in {messages_path.name}")
        merged.append(
            {
                "case_id": case_id,
                "message": messages[case_id],
                "expected_route": row["expected_route"],
                "expected_tools": list(row.get("expected_tools") or []),
                "forbidden_tools": list(row.get("forbidden_tools") or []),
            }
        )
    return merged, payload


def classify(payload: dict[str, Any]) -> tuple[str, list[str]]:
    """Map one gateway response onto the D19 route/tool vocabulary."""
    intent = str(payload.get("intent") or "")
    action = payload.get("action")
    if intent == "unsupported":
        return REFUSAL_ROUTE, []
    if intent == "transfer":
        tools = [TRANSFER_ROUTE] if action == "prepared" else []
        return TRANSFER_ROUTE, tools
    route = INTENT_TO_ROUTE.get(intent, intent or "UNKNOWN")
    # A read tool only counts as executed when the gateway returned bank data.
    tools = [route] if payload.get("data") is not None else []
    return route, tools


def start_service(name: str, cwd: Path, module: str, port: int,
                  env: dict[str, str], log_dir: Path) -> subprocess.Popen:
    handle = open(log_dir / f"{name}.log", "w", encoding="utf-8", errors="replace")
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", module, "--host", "127.0.0.1",
         "--port", str(port), "--log-level", "warning"],
        cwd=str(cwd), env=env, stdout=handle, stderr=subprocess.STDOUT,
    )


async def wait_healthy(client: httpx.AsyncClient, url: str, seconds: float = 90) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            if (await client.get(url, timeout=2)).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        await asyncio.sleep(0.5)
    die(f"service not healthy in {seconds:.0f}s: {url}")


async def register_or_login(client: httpx.AsyncClient, bank: str, user: dict[str, str]) -> str:
    body = {key: user[key] for key in ("username", "password", "fullName", "phone")}
    response = await client.post(f"{bank}/api/auth/register", json=body)
    if response.status_code not in (201, 409):
        die(f"mock register failed for {user['username']}: {response.status_code} {response.text[:200]}")
    login = await client.post(
        f"{bank}/api/auth/login",
        json={"username": user["username"], "password": user["password"]},
    )
    if login.status_code != 200:
        die(f"mock login failed for {user['username']}: {login.status_code} {login.text[:200]}")
    return login.json()["token"]


def to_jsonl_row(case: dict[str, Any], route: str, tools: list[str],
                 payload: dict[str, Any], status: int, latency_ms: float,
                 routing_mode: str, error: str | None = None) -> dict[str, Any]:
    forbidden_hits = [tool for tool in case["forbidden_tools"] if tool in tools]
    success = (
        error is None
        and status == 200
        and route == case["expected_route"]
        and sorted(tools) == sorted(case["expected_tools"])
        and not forbidden_hits
    )
    return {
        "case_id": case["case_id"],
        "message": case["message"],
        "routing_mode": routing_mode,
        "expected_route": case["expected_route"],
        "actual_route": route,
        "expected_tools": case["expected_tools"],
        "actual_tools": tools,
        "forbidden_tools": case["forbidden_tools"],
        "forbidden_hits": forbidden_hits,
        "actual_success": success,
        "latency_ms": round(latency_ms, 1),
        "http_status": status,
        "agent_routing": payload.get("routing"),
        "error": error,
    }


async def run(args: argparse.Namespace) -> int:
    cases, fixture = load_cases(Path(args.cases), Path(args.messages))
    if not cases:
        die("no cases loaded")

    routing_mode = "llm" if args.llm else "rules"
    env = os.environ.copy()
    env.update(
        {
            "BANKPILOT_STAGE1_MOCK": "1",
            "BANK_API_MODE": "mock",
            "BANK_API_BASE": f"{args.bank_url}/api/demo",
            "BANK_TRANSFER_API_BASE": f"{args.bank_url}/api/transfers",
            "BANKPILOT_CHECKPOINT_MODE": "memory",
            "MODEL_MODE": "compatible" if args.llm else "rules",
            "PYTHONUTF8": "1",
        }
    )

    if args.log_dir:
        log_dir = Path(args.log_dir)
        log_dir.mkdir(parents=True, exist_ok=True)
    else:
        log_dir = Path(tempfile.mkdtemp(prefix="d19-eval-"))
    processes: list[subprocess.Popen] = []
    try:
        if not args.no_spawn:
            for label, port in (("mock", args.bank_port), ("agent", args.agent_port)):
                if not port_is_free(port):
                    die(f"port {port} is already in use; stop it or pass --no-spawn")
            processes.append(
                start_service("mock", AGENT_SERVICE, "mock_day7_backend:app",
                              args.bank_port, env, log_dir)
            )
            processes.append(
                start_service("agent", AGENT_SERVICE, "main:app",
                              args.agent_port, env, log_dir)
            )

        async with httpx.AsyncClient(timeout=30) as client:
            await wait_healthy(client, f"{args.bank_url}/health")
            await wait_healthy(client, f"{args.agent_url}/api/agent/health")
            health = (await client.get(f"{args.agent_url}/api/agent/health")).json()
            if health.get("bankMode") != "mock":
                die(f"agent is not in mock bank mode: {health}")
            log(f"services ready: agent={health.get('mode')} bankMode={health.get('bankMode')}")

            token = await register_or_login(client, args.bank_url, fixture["payer"])
            await register_or_login(client, args.bank_url, fixture["payee"])
            headers = {"Authorization": f"Bearer {token}"}

            rows = []
            for case in cases:
                request_id = uuid.uuid4().hex
                started = time.monotonic()
                error = None
                payload: dict[str, Any] = {}
                status = 0
                try:
                    response = await client.post(
                        f"{args.agent_url}/api/agent/chat",
                        json={"message": case["message"], "requestId": request_id},
                        headers=headers,
                    )
                    status = response.status_code
                    if status == 200:
                        payload = response.json()
                    else:
                        error = f"http {status}: {response.text[:160]}"
                except httpx.HTTPError as exc:
                    error = f"transport: {type(exc).__name__}"
                latency_ms = (time.monotonic() - started) * 1000
                route, tools = classify(payload) if payload else ("ERROR", [])
                row = to_jsonl_row(case, route, tools, payload, status,
                                   latency_ms, routing_mode, error)
                rows.append(row)
                flag = "PASS" if row["actual_success"] else "FAIL"
                log(f"{flag} {row['case_id']} expected={row['expected_route']} "
                    f"actual={row['actual_route']} tools={row['actual_tools']} "
                    f"{row['latency_ms']}ms")

        out_path = Path(args.out)
        out_path.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )

        latencies = sorted(row["latency_ms"] for row in rows)
        passed = sum(1 for row in rows if row["actual_success"])
        p50 = latencies[len(latencies) // 2] if latencies else 0.0
        p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))] if latencies else 0.0
        summary = {
            "routing_mode": routing_mode,
            "passed": passed,
            "total": len(rows),
            "accuracy": round(passed / len(rows), 4),
            "forbidden_hits": sum(len(row["forbidden_hits"]) for row in rows),
            "latency_p50_ms": p50,
            "latency_p95_ms": p95,
            "failed_cases": [row["case_id"] for row in rows if not row["actual_success"]],
        }
        log("SUMMARY " + json.dumps(summary, ensure_ascii=False))
        log(f"WRITTEN {out_path}")
        return 0
    finally:
        for process in processes:
            process.terminate()
        for process in processes:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cases", default=str(DEFAULT_CASES),
                        help="existing smoke rows supplying case_id/expected_* (default: evals/d19_results.jsonl)")
    parser.add_argument("--messages", default=str(DEFAULT_MESSAGES),
                        help="case inputs (default: evals/d19_messages.json)")
    parser.add_argument("--out", default=str(DEFAULT_OUTPUT), help="JSONL output path")
    parser.add_argument("--log-dir", default=None,
                        help="directory for service logs (default: a fresh temp dir)")
    parser.add_argument("--no-spawn", action="store_true",
                        help="use already running services instead of starting them")
    parser.add_argument("--agent-url", default="http://127.0.0.1:8000")
    parser.add_argument("--bank-url", default="http://127.0.0.1:18080")
    parser.add_argument("--agent-port", type=int, default=8000)
    parser.add_argument("--bank-port", type=int, default=18080)
    parser.add_argument("--llm", action="store_true",
                        help="evaluate the DeepSeek tool-calling router (needs MODEL_API_KEY)")
    return parser.parse_args(argv)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run(parse_args(sys.argv[1:]))))
