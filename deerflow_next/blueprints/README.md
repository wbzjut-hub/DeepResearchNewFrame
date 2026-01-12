# Blueprints (业务蓝图)

Blueprints 定义了标准化的工作流模板。它们是静态图骨架的工厂类。

## ReportBlueprint (长文报告生成)

这是 DeerFlow 最核心的业务场景，实现了一个混合架构 (Hybrid Architecture)，结合了固定流水线与动态并发执行。

### 流程阶段 (Stages)

1.  **Step 1: Outline Specialist (深度大纲)**
    *   **Role**: `outline_specialist`
    *   **Action**: 使用 Storm 策略（Wiki 风格）生成带有层级结构的大纲。

2.  **Step 2: Task Manager (任务拆解)**
    *   **Role**: `task_manager`
    *   **Action**: 将大纲拆解为独立的子任务列表 (`Plan`)。每个子任务对应一个章节或段落。

3.  **Step 3: Dispatcher (动态分发)**
    *   **Role**: `dispatcher`
    *   **Mechanism**: **Dynamic Graph Extension**
    *   Dispatcher 接收 Step 2 的 Plan，将其转化为图节点 (Graph Nodes)，并提交给 Engine。
    *   Engine 会自动挂载这些新节点 (e.g., `3-1`, `3-2`)，并动态修改 Step 4 的依赖关系 (Rewiring: 4 依赖 3 -> 4 依赖 3-1, 3-2...)。

4.  **Step 3-N: Execution (并行执行)**
    *   **Role**: `researcher` (or others)
    *   **Action**: 并行执行具体的调研、写作任务。支持二级裂变 (Recursion)。

5.  **Step 4: Editor (汇总粗稿)**
    *   **Role**: `editor`
    *   **Action**: 当所有并行子任务完成后，Editor 收集所有片段 (`$.context.chapters`)，拼接成初稿。

6.  **Step 5: Editor (润色定稿)**
    *   **Role**: `editor`
    *   **Action**: 对初稿进行最终的语言润色、格式调整。

## 使用方法

```python
from deerflow_next.blueprints.report_graph import ReportBlueprint

# 获取 Json 格式的 Plan 数据
plan_data = ReportBlueprint.get_initial_plan(topic="2025 AI Trends")
```
