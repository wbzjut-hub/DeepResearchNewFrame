# Tools (外部工具)

Tools 模块是 Agent 与外部世界交互的触手。所有工具都应封装为符合 `BaseTool` (LangChain 兼容) 接口的形式。

## 目录结构

*   `tvly_search/`: Tavily Search API 的封装。提供高质量的 AI 搜索结果。

## 工具列表

### 1. Tavily Search (`tvly_search`)
*   **功能**: 联网搜索。推荐 AI Agent 使用。
*   **参数**:
    *   `query` (str): 搜索关键词。
    *   `max_results` (int): 返回条目数。
    *   `include_answer` (bool): 是否包含 Tavily 生成的 AI 总结。
*   **配置**: 需要在 `.env` 中配置 `TAVILY_API_KEY`。

## 添加新工具

1. 在 `tools/` 下新建目录。
2. 创建 `tool.py`，定义 `BaseTool` 子类或 `@tool` 函数。
3. 在 `roles` 中引用。
