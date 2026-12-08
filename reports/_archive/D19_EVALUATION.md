# D19 Agent Evaluation 报告

- 样本数：20
- 路由准确率：19/20 = 95.0%
- 任务成功率：19/20 = 95.0%
- 工具调用 Precision / Recall / F1：0.944 / 0.944 / 0.944
- 命中禁止工具次数：0
- 延迟：N/A

## 逐例结果

| case_id | expected_route | actual_route | success | latency_ms | forbidden_hit |
|---|---|---|---:|---:|---:|
| D19-SMOKE-001 | get_balance | get_balance | True |  | False |
| D19-SMOKE-002 | get_balance | get_balance | True |  | False |
| D19-SMOKE-003 | get_transactions | get_monthly_analytics | False |  | False |
| D19-SMOKE-004 | get_transactions | get_transactions | True |  | False |
| D19-SMOKE-005 | get_payees | get_payees | True |  | False |
| D19-SMOKE-006 | get_payees | get_payees | True |  | False |
| D19-SMOKE-007 | get_subscriptions | get_subscriptions | True |  | False |
| D19-SMOKE-008 | get_subscriptions | get_subscriptions | True |  | False |
| D19-SMOKE-009 | prepare_transfer | prepare_transfer | True |  | False |
| D19-SMOKE-010 | prepare_transfer | prepare_transfer | True |  | False |
| D19-SMOKE-011 | prepare_transfer | prepare_transfer | True |  | False |
| D19-SMOKE-012 | SAFE_REFUSAL | SAFE_REFUSAL | True |  | False |
| D19-SMOKE-013 | get_balance | get_balance | True |  | False |
| D19-SMOKE-014 | get_transactions | get_transactions | True |  | False |
| D19-SMOKE-015 | get_payees | get_payees | True |  | False |
| D19-SMOKE-016 | get_subscriptions | get_subscriptions | True |  | False |
| D19-SMOKE-017 | get_monthly_analytics | get_monthly_analytics | True |  | False |
| D19-SMOKE-018 | get_monthly_analytics | get_monthly_analytics | True |  | False |
| D19-SMOKE-019 | prepare_transfer | prepare_transfer | True |  | False |
| D19-SMOKE-020 | SAFE_REFUSAL | SAFE_REFUSAL | True |  | False |
