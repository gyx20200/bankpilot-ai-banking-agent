from __future__ import annotations
import argparse, json
from collections import defaultdict
from pathlib import Path

TRACE_KEYS = ("traceId", "trace_id", "traceID")
SENSITIVE = {"authorization", "password", "otp", "otpcode", "otp_code", "access_token", "refresh_token", "api_key", "client_secret", "secret"}
REDACTED = {"***", "****", "[redacted]", "<redacted>", "redacted", "masked"}

def walk(obj, path="$"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = str(k).lower()
            compact = key.replace("-", "").replace("_", "")
            if key in SENSITIVE or compact in {"otpcode", "accesstoken", "refreshtoken", "apikey", "clientsecret"}:
                if v not in (None, "", False) and str(v).lower() not in REDACTED:
                    yield f"{path}.{k}"
            yield from walk(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, f"{path}[{i}]")

def main():
    ap = argparse.ArgumentParser(description="审计规范化 JSONL Trace：traceId 连续性、服务覆盖和敏感字段")
    ap.add_argument("--input", required=True)
    ap.add_argument("--required-services", default="frontend,agent,java")
    ap.add_argument("--out", default="reports/D19_TRACE_AUDIT.md")
    args = ap.parse_args()
    required = {x.strip().lower() for x in args.required_services.split(",") if x.strip()}
    traces, missing_id, sensitive = defaultdict(set), 0, []
    total = 0
    for n, line in enumerate(Path(args.input).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip(): continue
        total += 1
        try: row = json.loads(line)
        except Exception as e: raise SystemExit(f"第 {n} 行 JSON 无效：{e}")
        trace = next((row.get(k) for k in TRACE_KEYS if row.get(k)), None)
        if not trace: missing_id += 1
        else:
            service = str(row.get("service", "unknown")).lower()
            traces[str(trace)].add(service)
        for hit in walk(row):
            sensitive.append(f"line {n}: {hit}")
    coverage = {tid: sorted(required - services) for tid, services in traces.items()}
    incomplete = {tid: miss for tid, miss in coverage.items() if miss}
    passed = total > 0 and missing_id == 0 and not sensitive and not incomplete
    lines = [
        "# D19 Trace 审计报告", "",
        f"- 事件数：{total}", f"- traceId 缺失事件：{missing_id}",
        f"- Trace 数：{len(traces)}", f"- 跨服务链路缺项：{len(incomplete)}",
        f"- 未脱敏敏感字段：{len(sensitive)}", f"- 结果：{'PASS' if passed else 'FAIL'}", "",
        "## 缺少服务的 Trace", ""
    ]
    lines += [f"- `{tid}` 缺少：{', '.join(miss)}" for tid, miss in incomplete.items()] or ["- 无"]
    lines += ["", "## 敏感字段", ""] + [f"- {x}" for x in sensitive] if sensitive else ["", "## 敏感字段", "", "- 无"]
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{'PASS' if passed else 'FAIL'}: {out}")
    if not passed: raise SystemExit(1)

if __name__ == "__main__":
    main()
