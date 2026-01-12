"""
DeerFlow SDK Role 抽象基类

定义 Role 的标准化接口和基础实现。
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Type, Optional
from datetime import datetime

from deerflow_next.sdk.types import (
    ExtendedParams,
    RoleInput,
    RoleOutput,
)
from deerflow_next.sdk.action_base import BaseAction
from deerflow_next.sdk.event_emitter import EventEmitterProtocol, NULL_EMITTER


class BaseRole(ABC):
    """
    Role 抽象基类
    
    所有 Role 应继承此类并实现 define_actions 方法。
    
    设计原则:
    1. 封装 SOP: 定义 Action 执行顺序
    2. 自包含: 可独立部署为微服务
    3. 可观测: 所有执行过程可追踪
    4. 可管理: 支持管理台展示与配置
    
    使用示例:
    
        class ResearcherRole(BaseRole):
            name = "researcher"
            description = "执行深度研究任务"
            category = "research"
            tags = ["search", "summarize", "report"]
            
            def define_actions(self) -> List[Type[BaseAction]]:
                return [
                    AnalyzeQueriesAction,
                    SearchAction,
                    SummarizeAction,
                    ReviewAndSplitAction,
                ]
            
            def define_tools(self) -> List[str]:
                return ["tvly_search", "web_scraper"]
    """
    
    # === 子类必须定义 ===
    name: str = ""
    description: str = ""
    
    # === 子类可选定义 (管理台支持) ===
    version: str = "1.0.0"
    category: str = "default"          # 分类 (research, edit, plan, etc.)
    tags: List[str] = []               # 标签 (用于搜索筛选)
    author: str = ""                   # 作者
    icon: str = "🤖"                   # 图标 (emoji 或 icon name)
    is_enabled: bool = True            # 是否启用
    is_system: bool = False            # 是否为系统内置
    
    def __init__(self):
        """初始化 Role"""
        if not self.name:
            self.name = self.__class__.__name__

    
    # === 核心抽象方法 ===
    
    @abstractmethod
    def define_actions(self) -> List[Type[BaseAction]]:
        """
        定义 Action 流水线 - 子类必须实现
        
        Returns:
            List[Type[BaseAction]]: Action 类列表，按执行顺序排列
        """
        pass
    
    # === 执行入口 ===
    
    async def react(
        self, 
        inputs: Dict[str, Any],
        event_emitter: EventEmitterProtocol = NULL_EMITTER
    ) -> Dict[str, Any]:
        """
        执行 Role 的 Action 流水线
        
        兼容旧的调用方式，返回 dict。
        
        Args:
            inputs: 输入参数字典
            event_emitter: 事件发射器
            
        Returns:
            Dict: 执行结果
        """
        output = await self.execute(inputs, event_emitter)
        return output.to_dict()
    
    async def execute(
        self,
        inputs: Dict[str, Any],
        event_emitter: EventEmitterProtocol = NULL_EMITTER
    ) -> RoleOutput:
        """
        执行 Role 的 Action 流水线 (类型化版本)
        
        Args:
            inputs: 输入参数字典
            event_emitter: 事件发射器
            
        Returns:
            RoleOutput: 类型化输出
        """
        started_at = datetime.now()
        
        # 1. 提取扩展参数
        extended_raw = inputs.pop("_extended", {})
        extended = ExtendedParams(params=extended_raw) if isinstance(extended_raw, dict) else extended_raw
        
        # 2. 提取元数据 (pop 避免重复传递)
        meta = inputs.pop("_meta", {})
        
        # 3. 初始化 working_memory (不包含 _extended 和 _meta)
        working_memory = inputs.copy()
        action_history = []
        extensions = None
        
        # 4. 执行 Action 流水线
        for action_cls in self.define_actions():
            # 实例化 Action
            action = action_cls(context=working_memory)
            action.set_event_emitter(event_emitter)
            action_name = action.name
            
            # 通知开始
            event_emitter.emit_log(f"[{self.name}] 执行 Action: {action_name}")
            print(f"[{self.name}] Executing Action: {action_name}")
            
            try:
                # 执行 Action (传递扩展参数)
                result = await action.run(**working_memory, _extended=extended.params, _meta=meta)
            except Exception as e:
                print(f"[{self.name}] Action {action_name} 失败: {e}")
                return RoleOutput(
                    success=False,
                    error=f"Action {action_name} 失败: {str(e)}",
                    data=working_memory,
                    extended=extended,
                    started_at=started_at,
                    finished_at=datetime.now()
                )
            
            # 更新 working_memory
            if isinstance(result, dict):
                # 检查是否有图扩展请求
                if "steps" in result:
                    extensions = result.pop("steps")
                
                # 提取返回的扩展参数
                if "_extended" in result:
                    extended = extended.merge(result.pop("_extended"))
                
                working_memory.update(result)
            
            # 记录历史
            action_history.append({
                "action": action_name,
                "result_keys": list(result.keys()) if isinstance(result, dict) else None
            })
        
        # 5. 构建输出
        return RoleOutput(
            success=True,
            data=working_memory,
            extensions=extensions,
            extended=extended,
            started_at=started_at,
            finished_at=datetime.now()
        )
    
    # === 辅助方法 ===
    
    def get_action_names(self) -> List[str]:
        """获取所有 Action 名称"""
        return [a.name or a.__name__ for a in self.define_actions()]
    
    def define_tools(self) -> List[str]:
        """
        定义此 Role 使用的 Tools - 子类可选实现
        
        Returns:
            List[str]: Tool 名称列表
        """
        return []
    
    def get_tool_names(self) -> List[str]:
        """获取分配给此 Role 的 Tool 名称列表"""
        return self.define_tools()
    
    def validate(self) -> bool:
        """验证 Role 配置"""
        actions = self.define_actions()
        if not actions:
            raise ValueError(f"Role {self.name} 未定义任何 Action")
        
        for action_cls in actions:
            if not issubclass(action_cls, BaseAction):
                raise TypeError(f"{action_cls} 不是 BaseAction 的子类")
        
        return True
    
    # === 元信息 (管理台支持) ===
    
    def get_metadata(self) -> Dict[str, Any]:
        """
        获取 Role 完整元信息 (用于管理台展示)
        
        Returns:
            Dict: 包含所有可展示信息的字典
        """
        return {
            # 基础信息
            "name": self.name,
            "description": self.description,
            "version": self.version,
            
            # 分类信息
            "category": self.category,
            "tags": self.tags,
            "icon": self.icon,
            "author": self.author,
            
            # 状态
            "is_enabled": self.is_enabled,
            "is_system": self.is_system,
            
            # 关联
            "actions": self.get_action_names(),
            "tools": self.get_tool_names(),
            
            # 内省
            "class_name": self.__class__.__name__,
            "module": self.__class__.__module__,
        }
    
    def get_summary(self) -> Dict[str, Any]:
        """
        获取 Role 摘要信息 (用于列表展示)
        
        Returns:
            Dict: 精简的摘要信息
        """
        return {
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "icon": self.icon,
            "is_enabled": self.is_enabled,
            "action_count": len(self.define_actions()),
            "tool_count": len(self.define_tools()),
        }
    
    @classmethod
    def get_schema(cls) -> Dict[str, Any]:
        """
        获取 Role 配置 Schema (用于动态配置)
        
        Returns:
            Dict: JSON Schema 格式的配置定义
        """
        return {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "角色名称"},
                "description": {"type": "string", "description": "角色描述"},
                "category": {"type": "string", "description": "分类"},
                "tags": {"type": "array", "items": {"type": "string"}, "description": "标签"},
                "is_enabled": {"type": "boolean", "description": "是否启用"},
            },
            "required": ["name"]
        }


# =============================================================================
# 导出
# =============================================================================

__all__ = [
    "BaseRole",
]
