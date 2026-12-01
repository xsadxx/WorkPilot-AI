# WorkPilot AI 架构设计（Sprint 1）

## 总体结构

当前采用模块化单体：Vue 3 前端通过 REST API 与 FastAPI 后端通信，后端再访问 MySQL、Redis、MinIO 和 Qdrant。模块边界先放在单一后端进程内，为未来拆分服务保留清晰的依赖方向。

```text
Browser
  └─ Vue 3 + Vite ── REST/SSE ── FastAPI
                                  ├─ MySQL：业务数据与元数据
                                  ├─ Redis：缓存与异步任务基础
                                  ├─ MinIO：原始文件对象
                                  └─ Qdrant：向量检索
```

## 关键决策

1. 前端以 `/api` 为统一 API 前缀，开发环境由 Vite 代理到 `localhost:8000`，避免在业务代码中散落环境地址。
2. 后端配置通过 Pydantic Settings 从环境变量读取，密钥和连接信息不写入源代码。
3. `/api/health` 对每项基础设施分别探测，全部正常时返回 `ok`，否则返回 `degraded` 并提供单项状态。
4. 业务数据会在后续 Sprint 统一加入 `workspace_id`，通过认证上下文进行隔离；客户端传入的 workspace 标识不能直接作为授权依据。
5. Alembic 已建立迁移入口；当前没有业务表，因此 `target_metadata` 暂为空，Sprint 2 开始接入 SQLAlchemy 模型。
6. 本地 MySQL 和 Redis 端口可能被其他 Windows 服务占用，因此 Compose 映射到宿主机 `13306` 和 `16379`；容器内部仍使用标准端口。MinIO 固定到可复现的社区镜像摘要。

## 后续演进

- Sprint 2：用户、Workspace、成员关系、JWT 和密码哈希。
- Sprint 3：模型服务抽象、对话、消息和 SSE。
- Sprint 4-8：Agent、RAG、工作流、任务和模型中心。
- 生产部署阶段再加入 Nginx、备份、监控和更严格的密钥管理。

## Sprint 2 已落地

- `users`、`workspaces`、`workspace_members` 三张表由 Alembic revision `20261124_0001` 创建。
- 注册事务会同时创建用户、个人 Workspace 和 Owner 成员关系。
- JWT 只在认证层解析；业务 Workspace 通过数据库成员关系解析，不接受前端伪造的 Workspace ID。
- Access Token 默认 30 分钟，Refresh Token 默认 14 天；密码使用 Argon2 哈希，原文不入库。

## Sprint 3 已落地

- 新增 `model_configs`、`conversations`、`messages`，所有记录带 `workspace_id`。
- 模型 API Key 使用由应用密钥派生的 Fernet 密钥加密，响应只返回脱敏值。
- 对话历史先写入 MySQL，再通过 OpenAI 兼容 SDK 进行真实流式调用；SSE 结束后保存 Assistant 消息和 Token 使用量。
- 未配置模型时返回明确的 `503`，不伪造模型响应。

## Sprint 4 已落地

- 新增 `agents`、`agent_versions`、`agent_executions`、`tool_execution_logs`，所有业务记录按 `workspace_id` 隔离。
- 智能体配置变更会生成递增版本；执行结果与工具调用参数、结果和状态可追踪。
- 内置工具采用显式注册表，当前提供 `calculator`、`time_query` 和 `weather_nationwide`；时间工具默认使用 `Asia/Shanghai`，计算器基于 AST 白名单解析。城市/省份天气由智能体对话内部解析并映射到省会，全国天气通过一次批量请求查询 34 个省级区域代表城市，均拒绝 Shell、任意代码和文件系统调用。
- 智能体可绑定内置工具，也可绑定当前 Workspace 的模型配置；没有模型配置时返回 `503`，不使用 Mock。

## Sprint 4 对话扩展

- 新增 `agent_conversations` 和 `agent_messages`，智能体对话按用户、Workspace 和智能体三层关系隔离。
- 智能体对话支持历史读取和真实模型 SSE 流式回复；首条用户消息会自动生成对话标题。

