# AI 工作台（ai-workbench）


企业级多数字员工协作平台：用户选择 Manager 与多个数字员工并描述任务，进入事件群组界面，由 Manager 展示思考与规划，用户确认后按意图链调度 Agent 协作执行，最终汇总交付并提醒验收。


## 快速开始

### 前端

```bash
cd frontend
npm install
npm run dev
```

开发服务器默认 `http://localhost:5173`，应用 `base` 为 `/`（见 `frontend/vite.config.ts`）。

```bash
npm run build
```

### 后端

后端使用 **uv** 管理依赖：

```bash
cd backend
uv sync
cp .env.development.example .env.development   # 首次：含 LINLI_WORKBENCH_PUBLIC_BASE_URL 等
uv run linli-workbench --env dev
# 或（需先 export LINLI_ENV=development）
uv run uvicorn linli_workbench.main:create_app --factory --reload --host 0.0.0.0 --port 9001
```


```bash
# 终端 1：workbench FastAPI（:9001，建议配置 LINLI_AIBRIDGE_API_KEY 与 aibridge 对齐）
cd backend && uv run linli-workbench --env dev

# 终端 2：linli-cloud-plus 中启动 linli-gateway、linli-aibridge、linli-auth、linli-system（默认 gateway :8080、aibridge :9211）

# 终端 3：前端（首次复制 env 示例）
cd frontend
cp .env.development.example .env.development
npm run dev
```


