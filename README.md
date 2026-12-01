# WorkPilot AI

WorkPilot AI 是一个面向个人用户的 AI 工作平台。当前仓库已完成 Sprint 1-4，包含 Vue 3 + TypeScript 前端、FastAPI 后端，以及 MySQL、Redis、MinIO、Qdrant 的本地基础设施配置。

## 环境要求

- Windows 10/11
- Python 3.14（当前项目按此版本开发）
- Node.js LTS
- pnpm
- Docker Desktop（启动 Linux 容器引擎）

## 首次配置

```powershell
Copy-Item .env.example .env
```

如需修改数据库密码或对象存储配置，请同步修改 `.env`。`.env` 不应提交到 Git。

## 启动基础设施

先启动 Docker Desktop，然后在项目根目录执行：

```powershell
docker compose up -d
docker compose ps
```

服务地址：MySQL `localhost:13306`、Redis `localhost:16379`、MinIO API `localhost:9000`、MinIO 控制台 `localhost:9001`、Qdrant `localhost:6333`。MySQL 和 Redis 使用非标准宿主机端口，避免影响电脑上已有服务。MinIO 使用固定版本的社区镜像镜像，避免上游镜像源不可用。

停止基础设施：

```powershell
docker compose down
```

## 启动后端

```powershell
Set-Location backend
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

首次启动或数据库迁移更新后，在 `backend` 目录执行：

```powershell
.\.venv\Scripts\alembic.exe upgrade head
```

后端文档：http://localhost:8000/docs
健康检查：http://localhost:8000/api/health

健康检查会真实探测四项基础设施；服务未启动时会返回 `degraded`，不会伪造为正常。

## Sprint 2 用户接口

- `POST /api/auth/register`：注册并自动创建个人 Workspace。
- `POST /api/auth/login`：登录并返回 Access Token 和 Refresh Token。
- `POST /api/auth/refresh`：刷新 Access Token。
- `GET /api/auth/me`：获取当前用户资料。
- `GET /api/auth/workspace`：获取认证用户所属的当前 Workspace。
- `PATCH /api/auth/me`：修改个人显示名称。
- `POST /api/auth/password`：修改密码。

前端登录页：http://localhost:5173/login
前端注册页：http://localhost:5173/register

所有受保护接口都从 JWT 身份和数据库成员关系获取 Workspace，不信任客户端自行传入的 Workspace ID。

## Sprint 3 AI 助手

- `POST /api/models`：保存 OpenAI 兼容模型配置，API Key 加密存储。
- `GET /api/models`：列出当前 Workspace 的模型配置，只返回脱敏 Key。
- `POST /api/conversations`：创建对话。
- `GET /api/conversations`：列出当前用户的对话。
- `GET /api/conversations/{id}`：获取对话历史。
- `POST /api/conversations/{id}/messages/stream`：真实模型 SSE 流式输出。

前端 AI 助手：http://localhost:5173/assistant
前端模型中心：http://localhost:5173/models

没有模型配置或 API Key 时，流式接口会明确返回配置错误，不会使用 Mock 回复。

## Sprint 4 智能体中心

- `GET /api/tools`：列出内置安全工具。
- `GET/POST /api/agents`：列出或创建当前 Workspace 的智能体。
- `PATCH/DELETE /api/agents/{id}`：更新（自动生成新版本）或删除智能体。
- `POST /api/agents/{id}/execute`：执行工具或真实模型调用，并记录执行日志。
- `GET /api/agents/{id}/executions`：查看执行历史。

当前提供 `calculator`、`time_query` 和 `weather_nationwide` 三个白名单工具。`time_query` 默认返回北京时间，也支持 IANA 时区；天气查询使用 Open-Meteo 实时接口。城市/省份天气由智能体对话内部解析并映射到省会，`weather_nationwide` 通过一次批量请求返回 34 个省级区域代表城市的当前天气。工具不支持 Shell、任意 Python 或文件系统调用。前端智能体中心：http://localhost:5173/agents

## 启动前端

新开一个 PowerShell 窗口：

```powershell
Set-Location frontend
pnpm install
pnpm dev
```

打开 http://localhost:5173。Vite 会将 `/api` 请求代理到 FastAPI。

## 测试

后端：

```powershell
Set-Location backend
.\.venv\Scripts\Activate.ps1
pytest
```

前端构建检查：

```powershell
Set-Location frontend
pnpm test
```

## 当前架构

- `frontend/src/api`：前端 API 客户端。
- `frontend/src/views`：页面视图；当前提供工作台、AI 助手、模型中心和智能体中心。
- `backend/app/api`：FastAPI 路由。
- `backend/app/core`：配置与跨模块基础能力。
- `backend/app/db`：MySQL、Redis、MinIO、Qdrant 客户端和连接检查。
- `backend/alembic`：数据库迁移入口；当前迁移 head 为 `20261124_0004`，包含智能体对话与消息表。

详细设计见 [docs/architecture.md](docs/architecture.md)。
