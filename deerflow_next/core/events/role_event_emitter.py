"""
Role Event Emitter Implementation: 连接 Role SDK 和 EventRelay

职责：
1. 实现 EventEmitterProtocol
2. 将 Role 发出的事件转发到 EventRelay
3. 自动附加 step_id、role 等元数据

使用方式：
- GraphEngine 在执行 Role 前创建此 emitter
- 注入到 Role，Role 通过接口发送事件
"""

import asyncio
from typing import Any, Optional

from deerflow_next.sdk.event_emitter import EventEmitterProtocol
from deerflow_next.core.events.event_relay import get_event_relay, EventType


class RoleEventEmitter:
    """
    Role 事件发射器实现
    
    连接 Role SDK 和 EventRelay，自动附加元数据。
    """
    
    def __init__(
        self,
        thread_id: str,
        step_id: str,
        step_name: str,
        role: str
    ):
        self.thread_id = thread_id
        self.step_id = step_id
        self.step_name = step_name
        self.role = role
        self._relay = get_event_relay()
    
    def emit_message_chunk(self, content: str) -> None:
        """发送 LLM 消息片段"""
        self._emit_async(EventType.MESSAGE_CHUNK, content)
    
    def emit_log(self, message: str) -> None:
        """发送日志消息"""
        self._emit_async(EventType.LOG, message)
    
    def emit_tool_result(self, tool_name: str, result: Any) -> None:
        """发送工具执行结果"""
        self._emit_async(EventType.TOOL_RESULT, {
            "tool": tool_name,
            "result": result
        })
    
    def _emit_async(self, event_type: EventType, payload: Any) -> None:
        """异步发送事件（在同步上下文中调用）"""
        try:
            loop = asyncio.get_running_loop()
            asyncio.create_task(self._relay.emit(
                thread_id=self.thread_id,
                step_id=self.step_id,
                step_name=self.step_name,
                role=self.role,
                event_type=event_type,
                payload=payload
            ))
        except RuntimeError:
            # 没有运行的事件循环，使用 run
            asyncio.run(self._relay.emit(
                thread_id=self.thread_id,
                step_id=self.step_id,
                step_name=self.step_name,
                role=self.role,
                event_type=event_type,
                payload=payload
            ))


def create_role_emitter(
    thread_id: str,
    step_id: str,
    step_name: str,
    role: str
) -> RoleEventEmitter:
    """
    工厂函数：创建 Role 事件发射器
    
    由 GraphEngine 在执行 Role 前调用。
    """
    return RoleEventEmitter(
        thread_id=thread_id,
        step_id=step_id,
        step_name=step_name,
        role=role
    )
