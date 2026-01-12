# Core Events (事件系统)

该模块实现了系统内部及对外的实时通信机制。

## 关键文件

### 1. `event_relay.py` (The Broadcaster)
- **职责**: 中央事件中转站 (Event Bus)。
- **功能**:
    - 基于 `asyncio.Queue` 实现的发布/订阅模式。
    - 处理 **Server-Sent Events (SSE)** 的流式推送。
    - 管理 `ENABLE_STREAMING` 开关（决定是实时推送还是聚合 Log）。
    - 维护 SSE 连接池。

### 2. `role_event_emitter.py` (The Reporter)
- **职责**: 角色的发声筒。
- **功能**:
    - 注入到每个 Role 实例中。
    - 提供 `emit_message()`, `emit_tool_result()`, `emit_log()` 等语义化方法。
    - 将角色产生的业务事件标准化后转发给 `EventRelay`。
