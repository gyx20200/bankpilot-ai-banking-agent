from __future__ import annotations
import argparse, concurrent.futures, json, os, statistics, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

LOOPBACK = {"127.0.0.1", "localhost", "::1"}

def percentile(values, p):
    if not values:
        return None
    xs = sorted(values)
    idx = max(0, min(len(xs) - 1, round((p / 100) * (len(xs) - 1))))
    return round(xs[idx], 2)

def request_once(endpoint, timeout):
    url = endpoint["url"]
    host = urlparse(url).hostname
    if host not in LOOPBACK:
        raise ValueError(f"拒绝访问非本机地址：{url}")
    headers = {"Accept": "application/json"}
    token_env = endpoint.get("token_env")
    if token_env:
        token = os.getenv(token_env, "")
        if not token:
            raise RuntimeError(f"缺少环境变量 {token_env}")
        headers["Authorization"] = token if token.lower().startswith("bearer ") else f"Bearer {token}"
    for k, v in endpoint.get("headers", {}).items():
        headers[k] = v
    req = Request(url, headers=headers, method="GET")
    started = time.perf_counter()
    try:
        with urlopen(req, timeout=timeout) as resp:
            status = resp.status
            resp.read(2048)
    except HTTPError as e:
        status = e.code
        try: e.read(2048)
        except Exception: pass
    except (URLError, TimeoutError, OSError) as e:
        return {"status": 0, "latency_ms": round((time.perf_counter()-started)*1000, 2), "error": str(e)}
    return {"status": status, "latency_ms": round((time.perf_counter()-started)*1000, 2), "error": None}

def main():
    ap = argparse.ArgumentParser(description="D19 本机只读 GET 并发巡检；拒绝非 loopback 地址")
    ap.add_argument("--config", default="config/d19_readonly_endpoints.example.json")
    ap.add_argument("--out", default="reports/d19_readonly_load.json")
    ap.add_argument("--requests", type=int, default=30, help="每个 endpoint 请求总数")
    ap.add_argument("--concurrency", type=int, default=5)
    ap.add_argument("--timeout", type=float, default=8)
    args = ap.parse_args()
    if args.requests < 1 or args.concurrency < 1:
        ap.error("--requests 和 --concurrency 必须大于 0")
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    results, overall_pass = [], True
    for ep in cfg.get("endpoints", []):
        if not ep.get("enabled", False):
            print(f"SKIP {ep.get('name')}: config enabled=false")
            continue
        url = ep["url"]
        if urlparse(url).hostname not in LOOPBACK:
            raise SystemExit(f"拒绝非本机 URL：{url}")
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            rows = list(pool.map(lambda _: request_once(ep, args.timeout), range(args.requests)))
        lat = [x["latency_ms"] for x in rows]
        expected = set(ep.get("expected_statuses", [200]))
        ok = sum(1 for x in rows if x["status"] in expected and x["error"] is None)
        errors = [x["error"] for x in rows if x["error"]]
        item_pass = ok == args.requests
        overall_pass = overall_pass and item_pass
        item = {
            "name": ep["name"], "url": url, "requests": args.requests,
            "concurrency": args.concurrency, "success": ok, "failure": args.requests-ok,
            "success_rate": round(ok/args.requests, 4),
            "avg_ms": round(statistics.mean(lat), 2) if lat else None,
            "p50_ms": percentile(lat, 50), "p95_ms": percentile(lat, 95),
            "max_ms": round(max(lat), 2) if lat else None,
            "status_counts": {str(s): sum(1 for x in rows if x["status"] == s) for s in sorted(set(x["status"] for x in rows))},
            "errors": errors[:5], "result": "PASS" if item_pass else "FAIL"
        }
        results.append(item)
        print(f"{item['result']} {ep['name']}: {ok}/{args.requests}, p95={item['p95_ms']} ms")
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "GET_ONLY_LOCALHOST",
        "overall": "PASS" if overall_pass and results else "FAIL",
        "results": results
    }
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"REPORT: {out}")
    if not results or not overall_pass:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
