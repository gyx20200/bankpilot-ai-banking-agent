from __future__ import annotations
import argparse, concurrent.futures, json, os, uuid, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

LOOPBACK = {"127.0.0.1", "localhost", "::1"}

def set_dotted(obj, dotted, value):
    parts = dotted.split(".")
    cur = obj
    for part in parts[:-1]:
        cur = cur.setdefault(part, {})
    cur[parts[-1]] = value

def get_dotted(obj, dotted):
    cur = obj
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur

def one_call(url, method, body, headers, timeout):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = Request(url, data=data, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with urlopen(req, timeout=timeout) as resp:
            raw = resp.read(1024 * 128)
            status = resp.status
    except HTTPError as e:
        status = e.code
        raw = e.read(1024 * 128)
    except (URLError, TimeoutError, OSError) as e:
        return {"status": 0, "latency_ms": round((time.perf_counter()-started)*1000, 2), "json": None, "error": str(e)}
    try:
        parsed = json.loads(raw.decode("utf-8")) if raw else None
    except Exception:
        parsed = None
    return {"status": status, "latency_ms": round((time.perf_counter()-started)*1000, 2), "json": parsed, "error": None}

def main():
    ap = argparse.ArgumentParser(description="D19 同一幂等键并发重放。仅允许本机测试环境。")
    ap.add_argument("--config", default="config/d19_duplicate_replay.example.json")
    ap.add_argument("--run", action="store_true", help="明确执行写请求")
    ap.add_argument("--out", default="reports/d19_duplicate_replay.json")
    ap.add_argument("--timeout", type=float, default=15)
    args = ap.parse_args()
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    if not args.run:
        print("DRY RUN：未发送请求。检查配置后加 --run 才会执行。")
        for c in cfg.get("cases", []):
            print(f"- {c.get('name')}: enabled={c.get('enabled')} {c.get('method')} {c.get('path')}")
        return
    if os.getenv("D19_ALLOW_WRITE") != "YES":
        raise SystemExit("拒绝执行：请先设置 $env:D19_ALLOW_WRITE='YES'")
    if cfg.get("environment") != "local-test":
        raise SystemExit("拒绝执行：config.environment 必须严格为 local-test")
    base = cfg["base_url"].rstrip("/") + "/"
    if urlparse(base).hostname not in LOOPBACK:
        raise SystemExit("拒绝执行：base_url 只能是 localhost/127.0.0.1")
    token_env = cfg.get("token_env", "D19_TOKEN_A")
    token = os.getenv(token_env, "")
    if not token:
        raise SystemExit(f"缺少环境变量 {token_env}")
    if token.lower().startswith("bearer "):
        auth = token
    else:
        auth = f"Bearer {token}"
    report_items = []
    for case in cfg.get("cases", []):
        if not case.get("enabled", False):
            print(f"SKIP {case.get('name')}: enabled=false")
            continue
        method = case.get("method", "POST").upper()
        if method not in {"POST", "PUT", "PATCH"}:
            raise SystemExit(f"{case['name']}: 仅允许 POST/PUT/PATCH")
        body = json.loads(json.dumps(case.get("body", {})))
        idem = case.get("idempotency", {})
        key = f"{idem.get('prefix', 'D19')}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:10]}"
        headers = {"Accept": "application/json", "Content-Type": "application/json", "Authorization": auth}
        if idem.get("location") == "body":
            set_dotted(body, idem.get("field", "requestId"), key)
        elif idem.get("location") == "header":
            headers[idem.get("header_name", "Idempotency-Key")] = key
        else:
            raise SystemExit(f"{case['name']}: idempotency.location 必须是 body 或 header")
        url = urljoin(base, case["path"].lstrip("/"))
        if urlparse(url).hostname not in LOOPBACK:
            raise SystemExit(f"拒绝非本机 URL：{url}")
        n = int(case.get("concurrency", 8))
        with concurrent.futures.ThreadPoolExecutor(max_workers=n) as pool:
            futures = [pool.submit(one_call, url, method, body, headers, args.timeout) for _ in range(n)]
            rows = [f.result() for f in futures]
        allowed = set(case.get("expected_statuses", [200, 201, 202, 409]))
        ids = set()
        id_path = case.get("operation_id_path", "orderId")
        for row in rows:
            value = get_dotted(row.get("json"), id_path) if row.get("json") is not None else None
            if value is not None:
                ids.add(str(value))
        status_ok = all(x["status"] in allowed and x["error"] is None for x in rows)
        if len(ids) == 1 and status_ok:
            result = "PASS"
        elif len(ids) > 1:
            result = "FAIL_MULTIPLE_OPERATION_IDS"
        elif not status_ok:
            result = "FAIL_UNEXPECTED_HTTP"
        else:
            result = "INCONCLUSIVE_NO_OPERATION_ID"
        item = {
            "name": case["name"], "method": method, "path": case["path"],
            "concurrency": n, "status_counts": {str(s): sum(1 for x in rows if x["status"] == s) for s in sorted(set(x["status"] for x in rows))},
            "operation_ids": sorted(ids), "latency_ms": [x["latency_ms"] for x in rows],
            "errors": [x["error"] for x in rows if x["error"]][:5], "result": result,
            "note": "没有返回 operation_id 时必须再查数据库订单/流水；不能仅凭 HTTP 200 宣称幂等通过。"
        }
        report_items.append(item)
        print(f"{result}: {case['name']} statuses={item['status_counts']} operation_ids={item['operation_ids']}")
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"generated_at": datetime.now(timezone.utc).isoformat(), "results": report_items}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"REPORT: {out}")
    if not report_items or any(x["result"] != "PASS" for x in report_items):
        raise SystemExit(1)

if __name__ == "__main__":
    main()
