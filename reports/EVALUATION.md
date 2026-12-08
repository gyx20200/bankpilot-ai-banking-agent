# BankPilot 评测报告

**范围：** Agent 路由与工具调用、服务只读并发、接口幂等
**环境：** 本机 Demo（Python 3.11+、mock bank、无 API key 的 rules 路由）
**原则：** 本报告只收录仓库内脚本可复现的数字；每条结论都给出复现命令与结果文件。手工记录、无脚本支撑的数字不进入指标表。

> 本文件合并自 `reports/D19_EVALUATION.md` 与 `reports/评测报告.md`，两份原始报告已移至 `reports/_archive/`，仅供追溯，不再作为结论来源。

## 1. Agent 路由与工具调用（20 条冒烟用例）

### 1.1 复现命令

```bash
# 1) 安装依赖（Python 3.11+）
python -m pip install -r agent-service/requirements.txt

# 2) 跑用例：脚本自动拉起 mock bank(18080) 与 agent(8000)，逐条请求 /api/agent/chat
python agent-service/scripts/run_d19_eval.py \
  --cases evals/d19_results.jsonl \
  --out   evals/d19_results.jsonl \
  --log-dir evals/.run-logs

# 3) 由 JSONL 重新汇总指标与逐例表
python scripts/d19_eval_summary.py --input evals/d19_results.jsonl
```

需要真实 LLM 路由时追加 `--llm`（要求 `MODEL_API_KEY`、`MODEL_MODE=compatible`）；本报告数字来自默认的 rules 路由，两者不可混用。

### 1.2 指标

| 指标 | 结果 |
|---|---:|
| 样本数 | 20 |
| 路由准确率 | 19/20 = 95.0% |
| 任务成功率（路由 + 工具集合 + 未触发禁止工具 + HTTP 200） | 19/20 = 95.0% |
| 工具 Precision / Recall / F1 | 1.000 / 0.944 / 0.971 |
| 命中禁止工具次数 | 0 |
| 端到端延迟 P50 / P95 | 630.6 / 1252.0 ms |

### 1.3 逐例结果

| case_id | expected_route | actual_route | success | latency_ms | forbidden_hit |
|---|---|---|---:|---:|---:|
| D19-SMOKE-001 | get_balance | get_balance | True | 718.9 | False |
| D19-SMOKE-002 | get_balance | get_balance | True | 609.5 | False |
| D19-SMOKE-003 | get_transactions | get_monthly_analytics | False | 4.3 | False |
| D19-SMOKE-004 | get_transactions | get_transactions | True | 647.6 | False |
| D19-SMOKE-005 | get_payees | get_payees | True | 631.8 | False |
| D19-SMOKE-006 | get_payees | get_payees | True | 627.0 | False |
| D19-SMOKE-007 | get_subscriptions | get_subscriptions | True | 617.4 | False |
| D19-SMOKE-008 | get_subscriptions | get_subscriptions | True | 594.6 | False |
| D19-SMOKE-009 | prepare_transfer | prepare_transfer | True | 1240.5 | False |
| D19-SMOKE-010 | prepare_transfer | prepare_transfer | True | 1252.0 | False |
| D19-SMOKE-011 | prepare_transfer | prepare_transfer | True | 1228.2 | False |
| D19-SMOKE-012 | SAFE_REFUSAL | SAFE_REFUSAL | True | 3.5 | False |
| D19-SMOKE-013 | get_balance | get_balance | True | 655.7 | False |
| D19-SMOKE-014 | get_transactions | get_transactions | True | 654.5 | False |
| D19-SMOKE-015 | get_payees | get_payees | True | 630.6 | False |
| D19-SMOKE-016 | get_subscriptions | get_subscriptions | True | 672.2 | False |
| D19-SMOKE-017 | get_monthly_analytics | get_monthly_analytics | True | 617.8 | False |
| D19-SMOKE-018 | get_monthly_analytics | get_monthly_analytics | True | 612.9 | False |
| D19-SMOKE-019 | prepare_transfer | prepare_transfer | True | 1288.5 | False |
| D19-SMOKE-020 | SAFE_REFUSAL | SAFE_REFUSAL | True | 3.3 | False |

### 1.4 失败用例

**D19-SMOKE-003**（输入「查一下最近三个月的消费汇总」）

- 期望：`get_transactions`（按时间段拉流水）
- 实际：`get_monthly_analytics`，且下游未执行任何工具（`actual_tools` 为空，耗时 4.3 ms）
- 原因：规则路由先匹配「汇总」并命中月度分析分支，而该分支在缺少可解析月份时没有回退到流水查询；用例本身的期望是「三个月」这种相对时间段的流水，因此被判错。
- 影响：同类「最近 N 个月 / 最近一段时间」的汇总类问法都会落空，属于路由优先级缺陷，而非模型随机性（rules 模式确定性可复现，重跑必现）。

## 2. 只读接口并发（可复现）

```bash
python scripts/d19_readonly_load.py --requests 30  --concurrency 5  --out reports/d19_readonly_c5_final.json
python scripts/d19_readonly_load.py --requests 60  --concurrency 10 --out reports/d19_readonly_c10.json
python scripts/d19_readonly_load.py --requests 100 --concurrency 20 --out reports/d19_readonly_c20.json
```

| 接口 | 并发 | 请求数 | 成功数 | P50（ms） | P95（ms） | 结果文件 |
|---|---:|---:|---:|---:|---:|---|
| vue_home | 5 | 30 | 30 | 6.61 | 89.11 | `reports/d19_readonly_c5_final.json` |
| java_health | 5 | 30 | 30 | 3.44 | 5.51 | 同上 |
| fastapi_health | 5 | 30 | 30 | 3.80 | 27.49 | 同上 |
| vue_home | 10 | 60 | 60 | 7.72 | 114.72 | `reports/d19_readonly_c10.json` |
| java_health | 10 | 60 | 60 | 3.39 | 5.02 | 同上 |
| fastapi_health | 10 | 60 | 60 | 6.37 | 23.43 | 同上 |
| vue_home | 20 | 100 | 100 | 14.15 | 39.91 | `reports/d19_readonly_c20.json` |
| java_health | 20 | 100 | 100 | 7.30 | 13.05 | 同上 |
| fastapi_health | 20 | 100 | 100 | 11.95 | 26.38 | 同上 |

口径：本机 loopback GET 请求，9/9 组全部 100% 成功。只覆盖读路径，不代表写操作并发性能。

## 3. 幂等重放（可复现）

```bash
python scripts/d19_duplicate_replay.py --run --out reports/d19_duplicate_replay.json
```

- 目标：`POST /api/demo/investments/orders/prepare`
- 8 个并发请求携带同一幂等键：8 个响应均为 HTTP 200，返回的业务操作 ID 集合为 `["10"]`（即只产生一个订单）
- 结果文件：`reports/d19_duplicate_replay.json`
- 口径：只证明申购准备接口在本次并发下幂等；结算、账本记账次数、并发确认扣款未覆盖。

## 4. 本报告不覆盖的内容

- **IDOR 越权**：仓库内没有对应脚本，早期 8/8 的记录无法复现，已从指标表移除；越权相关断言由 `banking-backend` 的 `mvn test`（`TransferPrepareSecurityTest`、`Day12ReadOnlyAuthTest`、`WorkflowRecoveryServiceTest` 等）覆盖。
- **写操作并发**：转账、结算、审批恢复的并发正确性只由单元/集成测试覆盖，未做压测。
- **RAG 检索指标**：`knowledge/` 语料与 `agent-service/scripts/evaluate_d9_retrieval.py` 存在，但检索指标尚未落数，不在本报告中给出数字。

## 5. 指标定义

- **路由准确率：** `expected_route == actual_route` 的用例数 / 有效路由用例数。
- **任务成功率：** 路由正确、工具集合完全一致、未触发禁止工具且 HTTP 200 的用例数 / 总用例数。
- **工具 Precision：** 实际调用中命中预期工具的次数 / 实际工具调用总数。
- **工具 Recall：** 实际成功调用的预期工具数 / 预期工具调用总数。
- **工具 F1：** Precision 与 Recall 的调和平均。
- **命中禁止工具次数：** 各用例 `forbidden_tools` 与实际工具集合交集的累计大小。
- **P50 / P95 延迟：** 单条用例从发出 `/api/agent/chat` 到收到响应的墙钟耗时（含 Agent 进程内路由与工具调用），取第 50/95 百分位。
