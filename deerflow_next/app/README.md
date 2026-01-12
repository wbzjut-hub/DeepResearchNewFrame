# App (API Layer)

FastAPI 应用程序入口及路由定义。

## 关键文件

### 1. `main.py`
- **职责**: 程序入口。
- **功能**:
    - 初始化 FastAPI App。
    - 配置 CORS。
    - 挂载 Routers。

### 2. `workflow_router.py`
- **职责**: 工作流控制 API。
- **Endpoint**:
    - `POST /api/chat`: 启动新的工作流（非流式/流式触发）。
    - `GET /api/history/{thread_id}`: 获取执行历史。

### 3. `stream_router.py`
- **职责**: SSE 流式 API。
- **Endpoint**:
    - `GET /api/stream/{thread_id}`: 建立 SSE 连接，实时推送执行事件。
    - 处理 Debug 模式下的 JSON 回落逻辑。
