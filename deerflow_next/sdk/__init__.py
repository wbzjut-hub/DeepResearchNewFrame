"""
DeerFlow SDK 统一导出

提供 Role、Action、Tool、Graph 的标准化接口。
"""

# === 核心类型 ===
from deerflow_next.sdk.types import (
    ExtendedParams,
    ActionInput,
    ActionOutput,
    RoleInput,
    RoleOutput,
    ToolOutput,
    StepMeta,
)

# === Action 抽象基类 ===
from deerflow_next.sdk.action_base import (
    BaseAction,
    Action,  # 兼容别名
)

# === Role 抽象基类 ===
from deerflow_next.sdk.role_base import (
    BaseRole,
)

# === Graph 抽象基类 ===
from deerflow_next.sdk.graph_base import (
    BaseGraph,
    ExpansionMode,
)

# === Tool 装饰器 ===
from deerflow_next.sdk.tool_sdk import (
    tool,
    Tool,
    ArtifactManager,
)

# === 事件发射器协议 ===
from deerflow_next.sdk.event_emitter import (
    EventEmitterProtocol,
    NULL_EMITTER,
)


# =============================================================================
# 导出
# =============================================================================

__all__ = [
    # 类型
    "ExtendedParams",
    "ActionInput",
    "ActionOutput",
    "RoleInput",
    "RoleOutput",
    "ToolOutput",
    "StepMeta",
    
    # Action
    "BaseAction",
    "Action",
    
    # Role
    "BaseRole",
    
    # Graph
    "BaseGraph",
    "ExpansionMode",
    
    # Tool
    "tool",
    "Tool",
    "ArtifactManager",
    
    # 事件
    "EventEmitterProtocol",
    "NULL_EMITTER",
]

