"""
DeerFlow Tools 统一导出

提供所有可用工具的注册和导出。
"""

from deerflow_next.tools.tvly_search.tool import tvly_search, tvly_quick_search


# =============================================================================
# 工具注册表 (用于管理台)
# =============================================================================

REGISTERED_TOOLS = {
    "tvly_search": tvly_search,
}


def get_all_tools():
    """获取所有注册的工具"""
    return list(REGISTERED_TOOLS.values())


def get_tool(name: str):
    """根据名称获取工具"""
    return REGISTERED_TOOLS.get(name)


def get_tools_metadata():
    """获取所有工具的元信息 (用于管理台)"""
    return [tool.get_metadata() for tool in REGISTERED_TOOLS.values()]


def get_tools_summary():
    """获取所有工具的摘要 (用于列表展示)"""
    return [tool.get_summary() for tool in REGISTERED_TOOLS.values()]


# =============================================================================
# 导出
# =============================================================================

__all__ = [
    # 工具
    "tvly_search",
    "tvly_quick_search",
    
    # 注册表
    "REGISTERED_TOOLS",
    "get_all_tools",
    "get_tool",
    "get_tools_metadata",
    "get_tools_summary",
]
