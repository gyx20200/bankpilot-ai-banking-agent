from __future__ import annotations
import argparse, json, statistics
from pathlib import Path

def pct(xs, p):
    if not xs: return None
    ys = sorted(xs)
    return round(ys[max(0, min(len(ys)-1, int((p/100)*(len(ys)-1))))], 2)

def main():
    ap = argparse.ArgumentParser(description="汇总 D19 Agent Evaluation JSONL")
    ap.add_argument("--input", default="evals/d19_results.jsonl")
    ap.add_argument("--out", default=None, help="写入 Markdown 的路径；省略时打印到标准输出")
    args = ap.parse_args()
    rows = []
    for line_no, line in enumerate(Path(args.input).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip(): continue
        try: rows.append(json.loads(line))
        except Exception as e: raise SystemExit(f"JSONL 第 {line_no} 行无效：{e}")
    if not rows: raise SystemExit("没有评测记录")
    route_n = sum(1 for r in rows if r.get("expected_route") is not None)
    route_ok = sum(1 for r in rows if r.get("expected_route") is not None and r.get("expected_route") == r.get("actual_route"))
    success_n = sum(1 for r in rows if r.get("actual_success") is not None)
    success = sum(1 for r in rows if r.get("actual_success") is True)
    lat = [float(r["latency_ms"]) for r in rows if isinstance(r.get("latency_ms"), (int, float))]
    expected_tools = actual_tools = matched_tools = forbidden_hits = 0
    for r in rows:
        exp, act = set(r.get("expected_tools", [])), set(r.get("actual_tools", []))
        expected_tools += len(exp); actual_tools += len(act); matched_tools += len(exp & act)
        forbidden_hits += len(set(r.get("forbidden_tools", [])) & act)
    precision = matched_tools / actual_tools if actual_tools else (1.0 if expected_tools == 0 else 0.0)
    recall = matched_tools / expected_tools if expected_tools else 1.0
    f1 = 2*precision*recall/(precision+recall) if precision+recall else 0.0
    lines = [
        "# D19 Agent Evaluation 报告", "",
        f"- 样本数：{len(rows)}",
        f"- 路由准确率：{route_ok}/{route_n} = {route_ok/route_n:.1%}" if route_n else "- 路由准确率：N/A（未提供 expected_route）",
        f"- 任务成功率：{success}/{success_n} = {success/success_n:.1%}" if success_n else "- 任务成功率：N/A",
        f"- 工具调用 Precision / Recall / F1：{precision:.3f} / {recall:.3f} / {f1:.3f}",
        f"- 命中禁止工具次数：{forbidden_hits}",
        f"- 延迟 p50 / p95：{pct(lat,50)} / {pct(lat,95)} ms" if lat else "- 延迟：N/A",
        "", "## 逐例结果", "",
        "| case_id | expected_route | actual_route | success | latency_ms | forbidden_hit |",
        "|---|---|---|---:|---:|---:|"
    ]
    for r in rows:
        bad = bool(set(r.get("forbidden_tools", [])) & set(r.get("actual_tools", [])))
        lines.append(f"| {r.get('case_id','')} | {r.get('expected_route','')} | {r.get('actual_route','')} | {r.get('actual_success','')} | {r.get('latency_ms','')} | {bad} |")
    markdown = "\n".join(lines) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(markdown, encoding="utf-8")
        print(f"样本={len(rows)} 路由准确率={route_ok}/{route_n if route_n else 0} 任务成功率={success}/{success_n if success_n else 0} 禁止工具命中={forbidden_hits}")
        print(f"REPORT: {out}")
    else:
        print(markdown, end="")

if __name__ == "__main__":
    main()
