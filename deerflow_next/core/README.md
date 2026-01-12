# Core Module (核心模块)

`core/` 目录是 DeerFlow 的心脏，包含了所有基础设施、执行引擎和事件机制。遵循 **Domain-Driven Design (DDD)** 原则进行分层。

## 目录结构

- **`engine/` (执行引擎)**: 负责工作流的加载、解析、调度和执行。它是 LangGraph 的直接操作者。
- **`events/` (事件系统)**: 负责系统内的消息传递，包括 SSE 流式输出、角色间通信。
- **`infrastructure/` (基础设施)**: 封装底层服务，如 LLM 客户端、存储系统、向量数据库等。
- **`types.py`**: 定义全系统通用的数据结构（Pydantic Models），如 `Action`, `Plan`, `StreamEvent`。

## 依赖关系
`Engine` -> `Events` -> `Infrastructure`
上层模块依赖下层，严禁反向依赖。
