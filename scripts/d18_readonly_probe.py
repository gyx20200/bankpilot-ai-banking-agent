#!/usr/bin/env python3
"""D18 read-only contract and no-write fingerprint probe for a LOCAL demo account.

Uses the existing Java bearer, performs GET only, and never writes token or raw personal data.
Usage:
  python scripts/d18_readonly_probe.py --mode baseline --out reports/d18/before.json
  python scripts/d18_readonly_probe.py --mode compare --baseline reports/d18/before.json --out reports/d18/after.json
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

JAVA_ROUTES = {
    "identity": "/api/auth/me",
    "balance": "/api/demo/balance",
    "transactions": "/api/demo/transactions",
    "subscriptions": "/api/demo/subscriptions",
    "monthly_analytics": "/api/demo/analytics/monthly?month=2026-10",
    "investment_products": "/api/demo/investments/products",
    "investment_positions": "/api/demo/investments/portfolio",
    "investment_orders": "/api/demo/investments/orders",
    "cards": "/api/demo/cards",
    "card_applications": "/api/demo/cards/applications",
    "life_events": "/api/demo/life/events",
    "life_reservations": "/api/demo/life/reservations",
    "life_summary": "/api/demo/life/summary",
    "birthday_products": "/api/demo/birthday/products",
    "birthday_orders": "/api/demo/birthday/orders",
    "birthday_tasks": "/api/demo/birthday/tasks",
}
AGENT_ROUTES = {
    "agent_health": "/api/agent/health",
    "skills_catalog": "/api/agent/skills",
    "agent_life_events": "/api/agent/life/events",
    "agent_birthday_products": "/api/agent/birthday/products",
}
# These must not change while performing only READ-ONLY scenarios.
IMMUTABLE_DURING_READ_ONLY = (
    "balance", "transactions", "subscriptions", "investment_positions",
    "investment_orders", "cards", "card_applications", "life_events",
    "life_reservations", "life_summary", "birthday_orders", "birthday_tasks",
)


def canonical(value: Any) -> Any:
    """Sort unordered arrays, avoiding accidental hash changes due to row order."""
    if isinstance(value, dict):
        return {k: canonical(v) for k, v in sorted(value.items())}
    if isinstance(value, list):
        items = [canonical(item) for item in value]
        return sorted(items, key=lambda item: json.dumps(item, ensure_ascii=False, sort_keys=True))
    return value


def request_json(base: str, path: str, token: str | None) -> tuple[int, Any]:
    url = base.rstrip("/") + path
    hdrs = {"Accept": "application/json"}
    if token:
        hdrs["Authorization"] = token
    req = urllib.request.Request(url, headers=hdrs, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            raw = response.read(2_000_000)
            return response.status, json.loads(raw.decode("utf-8")) if raw else {}
    except urllib.error.HTTPError as exc:
        return exc.code, None  # Never store potentially sensitive error bodies.
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError):
        return 0, None


def summarize(status: int, data: Any) -> dict[str, Any]:
    row: dict[str, Any] = {"status": status, "pass": status == 200}
    if status == 200:
        row["shape"] = type(data).__name__
        if isinstance(data, list):
            row["count"] = len(data)
        normalized = json.dumps(canonical(data), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        row["fingerprint_sha256"] = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return row


def main() -> int:
    parser = argparse.ArgumentParser(description="D18 GET-only integration probe")
    parser.add_argument("--mode", choices=("baseline", "compare"), required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--baseline", help="required in compare mode")
    parser.add_argument("--java", default="http://127.0.0.1:8080")
    parser.add_argument("--agent", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    token = os.environ.get("D18_BANK_BEARER", "")
    if not token.startswith("Bearer ") or not token[7:].strip():
        parser.error("set D18_BANK_BEARER in this terminal (Bearer <token>); never paste it into source")
    if args.mode == "compare" and not args.baseline:
        parser.error("--baseline is required for --mode compare")
    report: dict[str, Any] = {
        "mode": args.mode, "utc": datetime.now(timezone.utc).isoformat(),
        "note": "GET only. Fingerprints/counts, never token or raw account data.",
        "java": {}, "agent": {}, "compared": {},
    }
    for name, path in JAVA_ROUTES.items():
        status, body = request_json(args.java, path, token)
        report["java"][name] = summarize(status, body)
        print(f"JAVA {name:24s} HTTP {status if status else 'UNREACHABLE'}")
    for name, path in AGENT_ROUTES.items():
        status, body = request_json(args.agent, path, None if name == "agent_health" else token)
        report["agent"][name] = summarize(status, body)
        print(f"AGENT {name:23s} HTTP {status if status else 'UNREACHABLE'}")
    failures = [f"{source}:{name}" for source in ("java", "agent")
                for name, row in report[source].items() if not row["pass"]]
    if args.mode == "compare":
        before = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
        for name in IMMUTABLE_DURING_READ_ONLY:
            pre = before.get("java", {}).get(name, {}).get("fingerprint_sha256")
            post = report["java"].get(name, {}).get("fingerprint_sha256")
            equal = bool(pre and post and pre == post)
            report["compared"][name] = "PASS" if equal else "CHANGED_OR_UNAVAILABLE"
            if not equal:
                failures.append("changed:" + name)
            print(f"IMMUTABLE {name:24s} {'PASS' if equal else 'CHANGED_OR_UNAVAILABLE'}")
    report["overall"] = "PASS" if not failures else "FAIL"
    report["failures"] = failures
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"D18 READ-ONLY PROBE: {report['overall']} | report={out}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
