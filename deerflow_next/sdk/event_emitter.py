"""
Event Emitter Protocol: Role SDK 事件发射接口

职责：
1. 定义事件发射的标准接口
2. 允许 Role 在不依赖 EventRelay 实现的情况下发送事件
3. 支持依赖注入，保持 SDK 解耦

使用方式：
- GraphEngine 创建具体的 EventEmitterImpl 并注入到 Role
- Role 通过 emit_xxx 方法发送事件
"""

from abc import ABC, abstractmethod
from typing import Any, Optional, Protocol, runtime_checkable


@runtime_checkable
class EventEmitterProtocol(Protocol):
    """
    事件发射器协议
    
    Role SDK 只依赖此协议，不依赖具体实现。
    具体实现由 Engine 层提供。
    """
    
    def emit_message_chunk(self, content: str) -> None:
        """发送 LLM 消息片段"""
        ...
    
    def emit_log(self, message: str) -> None:
        """发送日志消息"""
        ...
    
    def emit_tool_result(self, tool_name: str, result: Any) -> None:
        """发送工具执行结果"""
        ...


class NullEventEmitter:
    """
    空实现 - 当没有注入 emitter 时使用
    
    所有方法都是 no-op，不做任何事情。
    """
    
    def emit_message_chunk(self, content: str) -> None:
        pass
    
    def emit_log(self, message: str) -> None:
        pass
    
    def emit_tool_result(self, tool_name: str, result: Any) -> None:
        pass


# 全局默认空实现
NULL_EMITTER = NullEventEmitter()
