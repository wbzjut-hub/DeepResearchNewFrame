# Core Engine (执行引擎)

Engine 模块是 DeerFlow 的动力核心，负责将静态的 `Plan` 转化为动态执行的 `LangGraph` 工作流。

## 核心组件

### 1. GraphEngine (`graph_engine.py`)
*   **职责**: 工作流的主控程序。
*   **Run Loop**: 实现了 `run_until_complete` 循环。
    *   自动处理 LangGraph 的 `interrupt` (断点)。
    *   检测 `GraphRebuild` 信号，在图结构发生变化时自动重新编译并 Resume 执行。
*   **Recursion Control**: 默认递归深度限制 (100)，防止无限循环。

### 2. GraphLoader (`graph_loader.py`)
*   **职责**: 图构建与动态扩展。
*   **Dynamic Expansion**: 支持运行时修改图结构。
    *   **Dependency Rewiring**: 当父节点分裂为子节点时，自动将下游依赖从 Parent 重定向到 Sub-Tasks (Fan-Out / Fan-In)。
    *   **State Mapping**: 处理输入输出映射 (`input_mapping`/`output_mapping`)。

## 并发控制 (Concurrency)

为了支持多个并行节点同时申请修改图结构（例如3个 Researcher 同时决定裂变），Engine 引入了 **Pending Extensions** 机制：

*   **Race Condition 防护**: 节点不直接修改图，而是返回 `rebuild_delta` 和 `plan_data`。
*   **Reducer**: `WorkflowState` 使用自定义的 `extensions_reducer` 收集所有并发的扩展请求。
*   **Serial Processing**: Engine 在当前 Step 结束后，串行处理 `pending_extensions` 队列，确保图结构的原子性更新。

## 状态管理

使用 `WorkflowState` (TypedDict/Pydantic) 管理全局状态：
*   `plan`: 当前的执行计划（包含所有动态生成的步骤）。
*   `step_status`: 记录每个步骤的执行状态 (pending, running, success, error)。
*   `context`: 全局上下文存储 (Artifacts, Reports)。
