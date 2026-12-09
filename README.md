# BankPilot｜AI 智能银行 Agent 系统

[![CI](https://github.com/gyx20200/bankpilot-ai-banking-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/gyx20200/bankpilot-ai-banking-agent/actions/workflows/ci.yml)

> 个人作品（2026）。引用或二次开发请保留版权声明与仓库链接；本项目为模拟银行系统，不连接真实银行。

> **银行业务模拟系统 · 比赛项目**。以自然语言调用受约束的银行工具，完成账户查询、收支分析、转账、订阅代扣、AA 收付款与单次定时转账。**所有账户、余额和资金交易均为模拟数据，不连接真实银行或支付网络。**

## 项目简介

BankPilot 采用 **Vue 3 + FastAPI + DeepSeek（Tool Calling）+ LangGraph + Spring Boot + MySQL** 的分层设计。用户只需输入完整业务指令，Agent 将其解析为受注册表约束的任务计划，再通过工作流执行查询或生成待审批订单；所有账户身份、OTP 验证、幂等、防重复扣款及最终资金状态由银行后端决定。

```text
Vue 3 聊天工作台 / 任务中心
        │  HTTP（登录 Token 仅保存在页面运行内存）
        ▼
FastAPI 网关（8000）
        ├─ DeepSeek Tool Calling → Task Planner → Task Registry
        └─ LangGraph（依赖调度 / 人工确认 / 工作流恢复）
                       │ 固定、白名单内的银行 API
                       ▼
           Spring Boot（8080）
                  │   └─ 登录认证 / 风控 / OTP / 业务状态 / 调度器
                  ▼
              MySQL 8
```

开发时也可将银行 API 切换至独立的 **Python 内存 Mock（18080）**，用于不依赖 MySQL 的 UI/Agent 演示。Mock 重启即清空账户与预约，不能替代正式数据库持久化验证。

### 三个设计亮点（为什么这个项目不是"套壳"）

- **参数溯源**：模型只负责在原话里定位语义，关键参数必须逐字出现在本轮输入里，金额还要贴近"转账"类动词——模型没有权限把幻觉金额变成订单。→ [机制与取舍](docs/design-moat.md#一参数溯源模型只能摘抄不能补全)
- **恢复 fail-closed**：断点恢复只接受白名单里的那一类 checkpoint + 未过期会话 + 字段完全一致的银行订单，并靠 Java 侧 claim 表（主键 + 唯一键 + `FOR UPDATE`）挡住并发重放；不满足就冻结等人对账，绝不"自动重试"。→ [机制与取舍](docs/design-moat.md#二恢复-fail-closed宁可冻结也不重放)
- **MCP 只读边界**：模型输出的是任务类型而非 tool call，8 个只读工具由代码映射；bearer 只走子进程环境变量，不进模型参数、不进日志。→ [机制与取舍](docs/design-moat.md#三mcp-只读边界模型给的是任务不是工具调用)

## 快速开始

### 方式一：Docker Compose 一键启动（推荐）

```bash
cp .env.example .env        # 可选：填 MODEL_API_KEY；留空即 RULES 模式
docker compose up -d --build
```

`docker compose` 会自动完成：MySQL 建库并导入 `database/` 全量演示数据 → Spring Boot 连接数据库 → FastAPI Agent → Vue 构建并由 nginx 托管，`/api/agent` 由 nginx 反代到 Agent 容器。

**预置演示账号**（首次启动自动创建，之后登录即可，不必再注册）：

| 用户名 | 密码 | 姓名 | 初始余额 | 用途 |
| --- | --- | --- | --- | --- |
| `xiaoming` | `Demo@123456` | 张小明 | ¥12,580.50 | 主演示账号 |
| `lisi` | `Demo@123456` | 李四 | ¥5,000.00 | 作为转账/AA 的收款人 |

账号存在 MySQL 数据卷里，`docker compose restart`、`up -d --build`、`down`（不带 `-v`）都不会丢；只有 `docker compose down -v` 才会清空并按上表重建。生产环境请通过 `.env` 覆盖 `BANKPILOT_DAY7_LEGACY_XIAOMING_PASSWORD` 等变量。

| 入口 | 地址 | 说明 |
| --- | --- | --- |
| 前端 | <http://127.0.0.1:5173> | 登录/注册、聊天、任务中心 |
| Agent API 文档 | <http://127.0.0.1:8000/docs> | FastAPI OpenAPI |
| MySQL / Java | 仅容器内网 | 不占用宿主机 3306/8080，避免和本地开发冲突 |

常用运维命令：

```bash
docker compose logs -f agent-service   # 跟踪 Agent 日志
docker compose ps                      # 查看健康状态
docker compose down                    # 停止（保留数据卷）
docker compose down -v                 # 停止并清空数据库，下次启动重新导入演示数据
```

宿主机端口被占用时，改 `.env` 里的 `AGENT_PORT` / `FRONTEND_PORT` 即可。演示容器默认打开 OTP 调试回显（`BANKPILOT_DEMO_OTP_DEBUG_ENABLED=true`）方便看验证码，真实环境必须关闭。

**Mock 模式（无 Java/MySQL）**：用 Python 内存银行也能一键拉起同一套前端，适合只演示 UI 与 Agent 交互：

```bash
docker compose -f docker-compose.mock.yml up -d --build
```

两种模式共用 8000/5173 端口，不要同时启动；Mock 重启即清空账户与预约，不能替代持久化验证。

### 方式二：本机手动启动（不用 Docker）

以下命令以 **Windows PowerShell、三个独立终端**为例，目录均相对于仓库根目录。

#### 1. MySQL 数据库

**已有 Day 6 数据库的团队联调环境：** 先备份，然后按 [`docs/部署说明.md`](部署说明.md) 创建隔离的 `bankpilot_day7_test` 数据库，恢复备份，并依次执行：

```text
database/08_user_authentication.sql
database/checks/check_recipient_uniqueness.sql    # 检查脚本
database/09_aa_collections.sql
database/10_scheduled_transfers.sql
database/11_business_audit.sql
database/permissions/grant_test_database_access.sql  # 管理员执行
database/checks/check_business_state.sql
```

> 迁移脚本不是可随意重复执行的初始化接口。操作前先备份并核实数据库目标，演示库不得使用真实客户数据。

#### 2. 启动 Java 银行服务（8080）

```powershell
cd banking-backend
$env:DB_PASSWORD = Read-Host '本地 MySQL 应用用户密码'
$env:SPRING_DATASOURCE_URL = 'jdbc:mysql://127.0.0.1:3306/bankpilot_day7_test?connectionTimeZone=UTC&forceConnectionTimeZoneToSession=true'
$env:BANKPILOT_DAY7_JOBS_ENABLED = 'true'   # 演示单次定时转账到期执行时启用
$env:BANKPILOT_DEMO_OTP_DEBUG_ENABLED = 'false'
mvn spring-boot:run
```

预约调度由 **Java 进程**负责，不是 Vue 定时器或 LangGraph 长期驻留任务。若不准备测试到期执行，可将 `BANKPILOT_DAY7_JOBS_ENABLED` 设为 `false`；注意默认配置也为 `false`。

#### 3. 启动 Python Agent（8000）

```powershell
cd agent-service
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# 编辑 .env，填入你自己的 MODEL_API_KEY，并核对全部 BANK_* URL
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Agent API 文档：<http://127.0.0.1:8000/docs>。登录/注册与动态 Agent 工作流通过 `/api/agent/...` 路由访问。**注册不自动登录**；Token 只存 Vue 运行内存，刷新页面必须重新登录。

#### 4. 启动 Vue（5173）

```powershell
cd frontend
npm ci
npm run dev
```

浏览器打开 <http://127.0.0.1:5173>。Vite 已将 `/api/agent` 代理到 `http://127.0.0.1:8000`。

#### 5. 可选：本机 Mock 银行（18080）

在第四个 PowerShell 终端：

```powershell
cd agent-service
$env:BANKPILOT_STAGE1_MOCK = '1'
.\.venv\Scripts\python.exe -m uvicorn mock_day7_backend:app --host 127.0.0.1 --port 18080
```

随后把 `agent-service/.env` 改为：`BANK_API_MODE=mock`，并将 **全部** `BANK_*_API_BASE` 和 `BANK_API_BASE` 中的 `8080` 统一改为 `18080`，重启 FastAPI。不能只改部分 URL，否则会出现 AA、预约或身份验证访问错误端口。Mock 测试 OTP 为 `246810`（**仅此本地 Mock**；Java 的 OTP 行为以其实现和环境设置为准）。

### 一键冒烟验证

整套服务起来后，可直接在 Agent 容器里跑仓库自带的冒烟脚本（只做只读查询与“准备后拒绝”，不产生真实资金变化）：

```bash
docker compose exec -T agent-service python /app/scripts/e2e_smoke.py
```

脚本依次验证：登录 → Agent 健康检查 → 账户余额 → 上月流水 → 预约转账列表 → 转账准备并拒绝审批 → 理财画像读取；任一步骤非 200 即以非 0 退出，输出每步的 HTTP 状态与耗时。本机直连时用 `JAVA_BASE` / `AGENT_BASE` 指向 8080 / 8000，详见脚本头部说明。

CI（GitHub Actions）会同时跑 `agent-service` 的 pytest 与 `docker compose config` 校验，配置见 [`.github/workflows/ci.yml`](.github/workflows/ci.yml)。

## 前端（Vue 3）

聊天工作台是一个 Vue 3 + Vite 单页应用，只调用 FastAPI Agent（默认 8000），不直连 Java 服务；浏览器侧全部同源相对路径，因此没有 CORS 与 .env。

`	ext
frontend/
├─ vite.config.js     # 5173 + /api/agent 代理到 127.0.0.1:8000
├─ nginx.conf         # 生产镜像里承担同样的转发与 SPA 回退
└─ src/
   ├─ App.vue         # 登录态、会话切换、主布局
   └─ components/     # 19 个业务组件：动态工作流卡片、断点恢复审批、
                      # 计划/理财/卡片/生日面板、RAG 引用与轨迹等
`

本地开发：cd frontend && npm ci && npm run dev；用一个 Docker 命令起整套后端见上文「快速开始」。代理、组件清单与常见问题见 [前端开发指南](docs/frontend-guide.md)。

![AI 助手：自然语言发起任务，卡片展示银行返回的结构化结果](docs/images/chat-demo.png)

*AI 助手工作台：输入业务指令后，Agent 规划任务并调用银行接口，结果以卡片呈现；涉及资金或状态变更时进入人工确认。*

![业务中心：理财、卡片、生日记忆与预算的独立入口](docs/images/business-center.png)

*业务中心：除对话外的独立业务页（理财中心、银行卡管理、生日记忆/预算、生日礼物采购），所有敏感操作仍走银行侧审批。*

## 演示指令（每条单独发送）

```text
查询我的余额，并查询最近交易流水
分析我本月的收入和支出
查看我的订阅代扣协议
给李四转200元，备注聚餐
我和张三、李四聚餐300元，三个人AA，帮我收款
明天下午3点给李四转100元，备注生活费
分析本月收支，查询订阅，并取消音乐会员自动代扣
```

请先注册足够的模拟用户并登录。姓名重复的收款人需在前端选择，AA 接收人需要**切换自己的账户**处理请求；取消订阅要求目标协议真实存在。最后一条敏感写请求只允许完成一个独立写任务。预约显示 `SCHEDULED` 只代表已授权、等待银行到期执行，不代表已扣款。

## 评测与实测数据（P1）

所有数字都由仓库内脚本生成，可用命令在本地复现；完整报告见 [`reports/EVALUATION.md`](reports/EVALUATION.md)。

### RAG 知识库扩容与检索 A/B（BGE 真实向量）

旧知识库只有 4 篇公开来源、6 个 section，`docs/d8-integration-report.md` 的 Recall@3 一直是"待填写"。P1 把语料扩到条款级 chunk，并用 BGE 真实向量跑通检索评测：

| 项目 | 值 |
| --- | --- |
| 语料 | `knowledge/corpus_v2/corpus.jsonl`：12 篇文件、**132** 条条款 chunk，由 `scripts/download_financial_docs.py` 确定性生成（离线，无外网依赖） |
| 查询集 | `knowledge/corpus_v2/queries.json`：27 条用户口吻查询，gold 标到 chunk |
| 评测 | `scripts/run_rag_eval.py`，BGE 结果落 `reports/rag_eval_bge.json`，无依赖基线落 `reports/rag_eval_p1.json` |

```powershell
# BGE 真实向量（torch/torchvision 按 requirements-rag.txt 成对锁定到 .deps-rag）
python -m pip install -r agent-service/requirements-rag.txt --target .deps-rag --no-deps
python scripts/fetch_bge_model.py --repo BAAI/bge-small-zh-v1.5 --out .cache/models/bge-small-zh-v1.5 --st-pooling cls --dim 512
python scripts/fetch_bge_model.py --repo BAAI/bge-reranker-base --out .cache/models/bge-reranker-base
$env:PYTHONPATH="$PWD/.deps-rag;$PWD/agent-service"; $env:HF_HUB_OFFLINE="1"
python scripts/run_rag_eval.py --embedder bge --rerank bge --out reports/rag_eval_bge.json

# 无模型权限时的基线（字 bigram TF-IDF + BM25）
python scripts/run_rag_eval.py --embedder tfidf --rerank lexical
```

| 配置 | hit@1 | recall@3 | MRR@3 | 单查询耗时 |
| --- | --- | --- | --- | --- |
| bge-small-zh-v1.5（CLS 池化 + L2），不重排 | 0.926（25/27） | 1.000 | 0.963 | 11.1 ms |
| bge 向量 + bge-reranker-base 重排 | **1.000（27/27）** | 1.000 | **1.000** | 322.5 ms |
| （参考）tfidf 基线 + BM25 | 0.963 | 1.000 | 0.981 | 1.2 ms |

结论：BGE 召回把 2 条"第 2 位命中"的查询交给交叉编码器重排后全部修成第 1 位（hit@1 +7.4pp、MRR 0.963→1.000），代价是约 29 倍延迟（11.1 → 322.5 ms）。recall@3 已封顶，剩余误差是"同一文档相邻条款"的排序问题；逐例明细、模型缓存与口径说明见 [`reports/EVALUATION.md`](reports/EVALUATION.md) 第 6 节。

### 多轮上下文与滚动摘要

旧实现只截取最近 10 条消息、超出即丢弃（文档里 summary 一栏写着"暂不生成"），第 3 轮以后的追问会丢月份和收款人。P1 补上真实滚动摘要并做了 A/B：

```powershell
# 需要真实模型：MODEL_MODE=compatible MODEL_NAME=deepseek-flash
python scripts/run_p1_context_eval.py
```

| 指标（13 轮 / 5 场景，其中 8 轮为继承型） | 无上下文（旧行为） | 滚动摘要 |
| --- | --- | --- |
| 继承型轮次准确率 | 0.375 | **0.750** |
| 全部轮次准确率 | 0.615 | **0.846** |

摘要失败时沿用旧摘要继续执行（fail-closed，不会因摘要异常放行任何银行操作）；逐轮实际任务与两轮真实失败案例见 [`reports/EVALUATION.md`](reports/EVALUATION.md) 第 13 节。

### 路由与工具调用（rules 基线 + 真实模型）

```powershell
# 确定性基线（无 API key）
python agent-service/scripts/run_d19_eval.py --out evals/d19_results.jsonl
# 真实模型（需 MODEL_MODE=compatible 与 MODEL_* 配置）
python agent-service/scripts/run_d19_eval.py --llm --out evals/d19_results_llm.jsonl
```

| 模式 | 路由/任务成功率 | 工具 P/R/F1 | 禁止工具命中 | P50 / P95 |
| --- | --- | --- | --- | --- |
| rules 基线 | 20/20 = 100% | 1.000 / 1.000 / 1.000 | 0 | 695 / 1301 ms |
| deepseek-flash | 20/20 = 100% | 1.000 / 1.000 / 1.000 | 0 | 2253 / 2983 ms |

P0 遗留的 D19-SMOKE-003（"最近三个月的消费汇总"被误判成单月分析）已修复：`parse_intent` 识别相对时间窗后回退流水查询，并补了 6 组回归用例（`agent-service/tests/test_router_range_window.py`）。

## 测试与提交检查

```powershell
# Agent 测试
cd agent-service
.\.venv\Scripts\python.exe -m pytest -q

# 前端构建（另一个终端）
cd frontend
npm ci
npm run build

# Java 测试（另一个终端，需要适配好的测试数据库/环境）
cd banking-backend
mvn test
```

**交付前人工验收：** 注册→登录→余额/流水、收支分析、YELLOW/RED 与 OTP、重名选择、订阅取消、AA 收/付款及拒绝、预约确认与 OTP、到期双方流水、取消预约、登出与跨账号隔离。测试完成后清除本地 Token、检查 `.env` 等敏感配置未提交。

## 安全与实现边界

- DeepSeek 只产生**受限任务计划**；不直接持有银行账户操作权限或执行 SQL。
- FastAPI 对任务参数与身份做校验，敏感操作通过 LangGraph 人工确认；Java 在每次关键交易时再次确认身份、授权和状态。
- 普通转账按累计风控规则区别 YELLOW（人工确认）与 RED（OTP）；**单次定时转账无论金额都需要预约 OTP**。
- 银行后端应负责事务一致性、双方流水、幂等和未知结果核实；模拟环境不能作为生产级资金系统。
- 项目只用于教学/竞赛演示，禁止将调试开关、固定验证码、开发密钥或无鉴权端口用于生产。

**BankPilot · AI Banking Assistant** — 让复杂的模拟银行事务，通过自然语言与可信审批流程变得直观、可核查。
