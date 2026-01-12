# DeerFlow Next

Modular, Event-Driven Agentic Workflow Framework.

## 核心模块导航

| 模块 | 路径 | 说明 |
| :--- | :--- | :--- |
| **Core** | [`core/`](./core/README.md) | 核心引擎、事件系统、基础设施 |
| **SDK** | [`sdk/`](./sdk/README.md) | 开发者工具包 (BaseRole, BaseTool) |
| **App** | [`app/`](./app/README.md) | FastAPI 接口与路由 |
| **Roles** | [`roles/`](./roles/README.md) | 业务角色实现 (Planner, Researcher) |
| **Config** | [`config/`](./config/README.md) | 全局配置 |

## 快速开始

1. **环境配置**:
   ```bash
   cp .env.example .env
   # 填入 API Keys
   ```

2. **启动服务**:
   ```bash
   ./start_server.sh
   ```

3. **开发指南**:
   请阅读上述各模块的 README 文档以了解详细架构。
