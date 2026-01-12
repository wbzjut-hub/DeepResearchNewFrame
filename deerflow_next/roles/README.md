# Roles (角色定义)

存放具体业务角色的实现。每个子目录对应一个 Role。

## 标准结构

每个 Role 目录 (如 `researcher/`) 应包含：

- **`role.py`**: 核心逻辑实现。必须继承自 `sdk.BaseRole`。
- **`prompts.yaml` / `prompts.md`** (可选): 该角色专用的 Prompt 模板。

## 现有角色

1.  **Planner (规划者)**
    - 职责: 拆解用户意图，生成执行计划 (Plan)。
    - 输出: Sequence of Steps.

2.  **Researcher (研究员)**
    - 职责: 执行具体的搜索、阅读和总结任务。
    - 能力: 使用 `tvly_search` 工具。
