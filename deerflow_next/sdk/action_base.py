"""
DeerFlow SDK Action 抽象基类

定义 Action 的标准化接口和基础实现。
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, Type
from pydantic import BaseModel

from deerflow_next.sdk.types import (
    ExtendedParams,
    ActionInput,
    ActionOutput,
)
from deerflow_next.sdk.event_emitter import EventEmitterProtocol, NULL_EMITTER


class BaseAction(ABC):
    """
    Action 抽象基类
    
    所有 Action 应继承此类并实现 execute 方法。
    
    设计原则:
    1. 单一职责: 每个 Action 只做一件事
    2. 类型安全: 明确定义输入/输出 Schema
    3. 可扩展: 通过 ExtendedParams 支持可选参数
    
    使用示例:
    
        class SearchAction(BaseAction):
            name = "search"
            
            class Input(ActionInput):
                query: str
                max_results: int = 5
            
            class Output(ActionOutput):
                pass  # 使用默认的 data 字段
            
            input_schema = Input
            output_schema = Output
            
            async def execute(self, input: Input) -> Output:
                results = await search(input.query, input.max_results)
                return self.Output(data={"results": results})
    """
    
    # === 子类必须定义 ===
    name: str = ""
    
    # === 子类可选定义 (类型 Schema) ===
    input_schema: Type[ActionInput] = ActionInput
    output_schema: Type[ActionOutput] = ActionOutput
    
    # === 实例属性 ===
    event_emitter: EventEmitterProtocol
    
    def __init__(self, context: Optional[Dict[str, Any]] = None):
        """
        初始化 Action
        
        Args:
            context: 可选的上下文数据 (兼容旧代码)
        """
        self.context = context or {}
        self.event_emitter = NULL_EMITTER
        
        # 自动设置 name
        if not self.name:
            self.name = self.__class__.__name__
    
    # === 核心抽象方法 ===
    
    @abstractmethod
    async def execute(self, input: ActionInput) -> ActionOutput:
        """
        核心执行逻辑 - 子类必须实现
        
        Args:
            input: 类型化的输入对象
            
        Returns:
            ActionOutput: 类型化的输出对象
        """
        pass
    
    # === 运行入口 (兼容层) ===
    
    async def run(self, **kwargs) -> Dict[str, Any]:
        """
        运行 Action (兼容旧的 kwargs 调用方式)
        
        此方法将 kwargs 转换为类型化输入，调用 execute，
        然后将输出转换回 dict。
        
        Args:
            **kwargs: 参数字典，可包含 _extended 字段
            
        Returns:
            Dict: 结果字典，可包含 _extended 字段
        """
        # 1. 提取扩展参数
        extended_raw = kwargs.pop("_extended", {})
        extended = ExtendedParams(params=extended_raw) if isinstance(extended_raw, dict) else extended_raw
        
        # 2. 提取元数据
        meta = kwargs.pop("_meta", None)
        
        # 3. 构建类型化输入
        try:
            input_data = self.input_schema(extended=extended, **kwargs)
        except Exception as e:
            self.log(f"输入验证失败: {e}")
            # 降级: 使用基础 ActionInput
            input_data = ActionInput(extended=extended, **kwargs)
        
        # 4. 保存元数据到实例 (子类可访问)
        self._meta = meta
        
        # 5. 执行
        output = await self.execute(input_data)
        
        # 6. 转换为 dict
        return output.to_dict()
    
    # === 便捷方法 ===
    
    def set_event_emitter(self, emitter: EventEmitterProtocol):
        """注入事件发射器"""
        self.event_emitter = emitter
    
    def log(self, message: str):
        """发送日志事件"""
        self.event_emitter.emit_log(f"[{self.name}] {message}")
    
    def emit_chunk(self, content: str):
        """发送消息片段 (流式输出)"""
        self.event_emitter.emit_message_chunk(content)
    
    def emit_tool_result(self, tool_name: str, result: Any):
        """发送工具调用结果"""
        self.event_emitter.emit_tool_result(tool_name, result)
    
    # === 辅助方法 ===
    
    def get_step_id(self) -> str:
        """获取当前步骤 ID"""
        if self._meta and isinstance(self._meta, dict):
            return self._meta.get("step_id", "unknown")
        return "unknown"
    
    def get_thread_id(self) -> str:
        """获取当前线程 ID"""
        if self._meta and isinstance(self._meta, dict):
            return self._meta.get("thread_id", "unknown")
        return "unknown"
    
    def get_tool(self, tool_name: str):
        """
        获取工具实例 (依赖注入)
        
        使用此方法而非直接 import 工具，实现解耦。
        
        Args:
            tool_name: 工具名称
            
        Returns:
            Tool: 工具实例
            
        Raises:
            ValueError: 工具未找到
            
        使用示例:
            search_tool = self.get_tool("tvly_search")
            result = await search_tool.run(query="AI")
        """
        from deerflow_next.tools import get_tool
        tool = get_tool(tool_name)
        if not tool:
            raise ValueError(f"Tool '{tool_name}' not found in registry")
        return tool
    
    def make_output(
        self, 
        data: Dict[str, Any] = None,
        success: bool = True,
        error: str = None,
        extended: Dict[str, Any] = None
    ) -> ActionOutput:
        """
        便捷方法: 创建输出对象
        
        Args:
            data: 输出数据
            success: 是否成功
            error: 错误信息
            extended: 扩展参数
        """
        return self.output_schema(
            success=success,
            error=error,
            data=data or {},
            extended=ExtendedParams(params=extended or {})
        )


# =============================================================================
# 兼容旧代码的 Action 别名
# =============================================================================

# 保持向后兼容
Action = BaseAction


# =============================================================================
# 导出
# =============================================================================

__all__ = [
    "BaseAction",
    "Action",  # 兼容别名
]
