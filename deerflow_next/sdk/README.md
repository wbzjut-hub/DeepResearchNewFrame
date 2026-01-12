# DeerFlow SDK

开发新 Role、Action 和 Tool 所需的所有基类和协议。

## 快速开始

```python
# 统一导入
from deerflow_next.sdk import (
    BaseRole, BaseAction, ExtendedParams,
    tool, Tool,
    ActionInput, ActionOutput
)
```

## 核心文件

| 文件 | 描述 |
|------|------|
| `types.py` | 核心类型定义 (ExtendedParams, ActionInput/Output, RoleInput/Output) |
| `action_base.py` | `BaseAction` 抽象基类 |
| `role_base.py` | `BaseRole` 抽象基类 |
| `tool_sdk.py` | `@tool` 装饰器和 `Tool` 类 |
| `event_emitter.py` | 事件发射器协议 |
| `__init__.py` | 统一导出 |

## 使用示例

### 1. 创建 Tool (装饰器方式)

```python
from deerflow_next.sdk import tool

@tool(
    name="my_search",
    description="自定义搜索工具",
    timeout=30.0,
    max_retries=2
)
async def my_search(query: str, max_results: int = 5):
    return {"results": [...]}

# 设置管理台元数据
my_search.category = "search"
my_search.tags = ["web", "custom"]
my_search.icon = "🔍"
```

### 2. 创建 Action

```python
from deerflow_next.sdk import BaseAction, ActionInput, ActionOutput

class MyAction(BaseAction):
    name = "my_action"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        query = input.extended.get("query", "default")
        return self.make_output(data={"result": query})
```

### 3. 创建 Role

```python
from deerflow_next.sdk import BaseRole, BaseAction
from typing import List, Type

class MyRole(BaseRole):
    name = "my_role"
    description = "自定义角色"
    category = "custom"
    tags = ["example"]
    icon = "🤖"
    
    def define_actions(self) -> List[Type[BaseAction]]:
        return [MyAction]
    
    def define_tools(self) -> List[str]:
        return ["my_search"]
```

## 管理台支持

Role 和 Tool 都支持元数据导出:

```python
# 获取完整元信息
role.get_metadata()  # 含 name, description, category, tags, icon, actions, tools
tool.get_metadata()  # 含 name, description, category, tags, icon, schema

# 获取摘要 (用于列表)
role.get_summary()
tool.get_summary()
```
