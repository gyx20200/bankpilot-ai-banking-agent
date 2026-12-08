# 前端本地开发指南

`frontend/` 是一个 Vue 3 + Vite 单页应用（SPA），负责登录、对话、动态工作流卡片（审批、OTP、选收款人）、卡片/理财/生日等演示面板。它**只和 Python Agent 服务通信**（默认 `http://127.0.0.1:8000`），不直连 Java 银行服务。

## 1. 先决条件

| 依赖 | 版本 | 说明 |
|---|---|---|
| Node.js | 22+ | Vite 6 与 `npm ci` 要求 |
| Python Agent | 本仓库 `agent-service/` | 前端所有接口都要它，单独起前端无法登录 |
| Java bank-service | 本仓库 `banking-backend/` | 仅当 Agent 用 `BANK_API_MODE=java` 时需要 |
| MySQL | 8 | 仅 java 模式需要 |

## 2. 推荐：一条命令起全套后端

```powershell
# 仓库根目录
cp .env.example .env        # 填 MODEL_API_KEY（可选，为空则回复走本地兜底）
docker compose up -d --build
```

起来后前端的入口是 <http://127.0.0.1:5173>。此时不需要再 `npm run dev`。

## 3. 单独起前端开发服务器（改前端代码时）

```powershell
cd frontend
npm ci
npm run dev          # http://localhost:5173，strictPort，端口被占会直接失败
```

后端需要另外准备：

```powershell
# 终端 A：Java 银行服务（java 模式）
cd banking-backend
mvn spring-boot:run     # http://127.0.0.1:8080

# 终端 B：Python Agent
cd agent-service
uv run uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

如果只想跑 mock 演示（不连 MySQL / Java）：

```powershell
cd agent-service
$env:BANKPILOT_STAGE1_MOCK = "1"
uv run uvicorn mock_day7_backend:app --host 127.0.0.1 --port 18080
# 再把 Agent 的 BANK_API_MODE 指向 mock，见 README「方式二 · 3/4」
```

## 4. 代理配置（关键）

`frontend/vite.config.js`：

```js
server: {
  port: 5173,
  strictPort: true,
  proxy: { "/api/agent": "http://127.0.0.1:8000" },
},
```

- 只代理 `/api/agent`，因为前端**只调用 Agent**：`/api/agent/auth/{login,register,logout,me}`、`/api/agent/health`、`/api/agent/conversations`、`/api/agent/workflows/dynamic/*`（start / resume / transfer·otp·request / schedule·otp·request / recipient·select / recipient·cancel）。
- 浏览器侧全部是同源相对路径，因此**没有 CORS 配置**，也不需要 `.env`。
- 改 Agent 端口时，只改这一行代理目标；不要在前端硬编码 `http://...:8000`。
- 生产镜像（`frontend/Dockerfile` + `frontend/nginx.conf`）用 nginx 承担同样的转发职责，`/api/agent` → `http://agent-service:8000`，`/healthz` 用于健康检查。

## 5. 登录与鉴权

- 注册/登录走 `/api/agent/auth/*`，成功后 token 只保存在内存（`App.vue:22` 注释明确 “Memory only. Never write to localStorage/sessionStorage.”），刷新页面即登出。
- 后续请求带 `Authorization: Bearer <token>`，由 Agent 转给 Java 侧校验。
- 演示账号可用 README「演示指令」里的注册流程自建；手机号需 11 位大陆号码。

## 6. 常用脚本

| 命令 | 作用 |
|---|---|
| `npm run dev` | 开发服务器（HMR） |
| `npm run build` | 产出 `dist/` |
| `npm run preview` | 本地预览构建产物（同样走 vite，不含 nginx 代理，需自行保证 8000 可达） |

## 7. 目录结构

```text
frontend/
├─ index.html            # 单页入口
├─ vite.config.js        # 端口 + /api/agent 代理
├─ nginx.conf            # 生产容器内的转发与 SPA 回退
├─ Dockerfile            # node 构建 → nginx 运行
└─ src/
   ├─ main.js            # createApp(App)，引入 style.css / auth-final.css
   ├─ App.vue            # 页面骨架、登录态、会话切换、主布局
   ├─ style.css          # 基础样式
   ├─ auth-final.css     # 登录页最终样式
   └─ components/        # 19 个业务组件（含 App.vue 共 20 个 .vue），主要几类：
      ├─ DynamicWorkflowCard.vue       # 动态工作流卡片（审批 / OTP / 收款人选择）
      ├─ RecoveredTransferApproval.vue # 断点恢复后的审批页
      ├─ WorkflowRecoveryCenter.vue    # 恢复 claim 与审计入口
      ├─ ConversationSidebar.vue / D18DemoConsole.vue
      ├─ ScheduleCenter.vue / AaCenter.vue / InvestmentCenter.vue
      ├─ LifeBudgetCenter.vue / BirthdayProcurementCenter.vue
      ├─ CardCenter.vue / CardControlPanel.vue
      ├─ MonthlyAnalyticsCard.vue / AnnualAnalyticsCard.vue / TransactionAnomalyCard.vue
      ├─ KnowledgeEvidenceCard.vue     # RAG 引用与证据
      ├─ SkillEvidencePanel.vue / SkillReportCard.vue
      └─ AuthPanel.vue
```

## 8. 常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| 页面能开，操作全部 502 | Agent 没起或端口不是 8000 | 起 `uvicorn main:app --port 8000`，或改 `vite.config.js` 代理目标 |
| `npm run dev` 报端口占用 | `strictPort: true` | 关掉占用 5173 的进程，不要改端口（改了要和 Docker 映射一致） |
| 登录后刷新即退出 | token 只在内存 | 设计如此；生产要做持久化需另评估 XSS 风险 |
| 动态卡片一直 pending | Agent 的 LangGraph checkpoint 模式 / Java 侧订单状态不一致 | 看 Agent 日志与 `/api/agent/health` |
| 构建后预览白屏 | `preview` 不带 nginx 代理 | 用 `docker compose` 起的 5173 验证，或以 nginx 反代 `dist/` |
