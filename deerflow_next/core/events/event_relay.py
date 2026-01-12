"""
EventRelay: 事件中转站模块
负责收集、封装、分发执行事件到 SSE 通道

职责：
1. 管理事件队列
2. 封装 step_id 元数据
3. 提供订阅/发布接口
"""

import asyncio
import json
import os
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, Optional, AsyncGenerator, Callable
from datetime import datetime
from enum import Enum
from deerflow_next.config import settings


class EventType(str, Enum):
    """SSE 事件类型"""
    STATUS = "status"              # 节点状态: start, finish, error
    MESSAGE_CHUNK = "message_chunk" # LLM 流式输出
    TOOL_RESULT = "tool_result"     # 工具调用结果
    LOG = "log"                     # 日志消息
    INTERRUPT = "interrupt"         # 中断请求


class StatusPayload(str, Enum):
    """节点状态值"""
    START = "start"
    FINISH = "finish"
    ERROR = "error"


@dataclass
class StreamEvent:
    """SSE 事件数据结构"""
    thread_id: str
    step_id: str
    step_name: str
    role: str
    event_type: EventType
    payload: Any
    sequence: int = 0  # Global sequence number for ordering
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    data: Any = None  # Optional data field for role results
    
    def to_sse(self) -> str:
        """转换为 SSE 格式字符串"""
        result = {
            "thread_id": self.thread_id,
            "step_id": self.step_id,
            "step_name": self.step_name,
            "role": self.role,
            "event_type": self.event_type.value if isinstance(self.event_type, EventType) else self.event_type,
            "payload": self.payload,
            "sequence": self.sequence,
            "timestamp": self.timestamp
        }
        if self.data is not None:
            result["data"] = self.data
        return f"event: {self.event_type.value if isinstance(self.event_type, EventType) else self.event_type}\ndata: {json.dumps(result, ensure_ascii=False)}\n\n"
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典 (调试模式用)"""
        result = {
            "thread_id": self.thread_id,
            "step_id": self.step_id,
            "step_name": self.step_name,
            "role": self.role,
            "event_type": self.event_type.value if isinstance(self.event_type, EventType) else self.event_type,
            "payload": self.payload,
            "sequence": self.sequence,
            "timestamp": self.timestamp
        }
        if self.data is not None:
            result["data"] = self.data
        return result


class EventRelay:
    """
    事件中转站
    
    设计原则:
    - 每个 thread_id 有独立的事件队列
    - 支持多消费者订阅同一 thread
    - 非阻塞写入，异步读取
    """
    
    def __init__(self):
        # thread_id -> asyncio.Queue
        self._queues: Dict[str, asyncio.Queue] = {}
        # thread_id -> 订阅者数量
        self._subscribers: Dict[str, int] = {}
        # ENABLE_STREAMING managed by settings
        # thread_id -> 历史事件 (调试模式用)
        self._event_history: Dict[str, list] = {}
        # Global sequence counter for ordering
        self._sequence_counter: int = 0
        import threading
        self._sequence_lock = threading.Lock()
    
    @property
    def streaming_enabled(self) -> bool:
        """是否启用流式模式"""
        return settings.ENABLE_STREAMING
    
    def _get_queue(self, thread_id: str) -> asyncio.Queue:
        """获取或创建线程的事件队列"""
        if thread_id not in self._queues:
            self._queues[thread_id] = asyncio.Queue()
            self._event_history[thread_id] = []
        return self._queues[thread_id]
    
    async def emit(
        self,
        thread_id: str,
        step_id: str,
        step_name: str,
        role: str,
        event_type: EventType,
        payload: Any,
        data: Any = None
    ) -> None:
        """
        发送事件到队列
        
        Args:
            thread_id: 工作流线程 ID
            step_id: 层级步骤 ID (如 0-1-1)
            step_name: 步骤语义名称
            role: 角色类型
            event_type: 事件类型
            payload: 事件内容
            data: 可选的角色执行结果数据
        """
        # Get next sequence number (thread-safe)
        with self._sequence_lock:
            self._sequence_counter += 1
            seq = self._sequence_counter
        
        event = StreamEvent(
            thread_id=thread_id,
            step_id=step_id,
            step_name=step_name,
            role=role,
            event_type=event_type,
            payload=payload,
            sequence=seq,
            data=data
        )
        
        # 记录历史 (调试模式用)
        if thread_id in self._event_history:
            self._event_history[thread_id].append(event.to_dict())
        
        # 放入队列 (流式模式)
        queue = self._get_queue(thread_id)
        await queue.put(event)
        
        # Only print status events (skip message_chunk, log, tool_result spam)
        if event_type == EventType.STATUS:
            print(f"[EventRelay] #{seq} {event_type.value} for step {step_id}")
    
    def emit_sync(
        self,
        thread_id: str,
        step_id: str,
        step_name: str,
        role: str,
        event_type: EventType,
        payload: Any
    ) -> None:
        """同步版本的 emit (用于非异步上下文)"""
        try:
            loop = asyncio.get_running_loop()
            asyncio.create_task(self.emit(
                thread_id, step_id, step_name, role, event_type, payload
            ))
        except RuntimeError:
            # 没有运行的事件循环，创建新的
            asyncio.run(self.emit(
                thread_id, step_id, step_name, role, event_type, payload
            ))
    
    async def subscribe(self, thread_id: str) -> AsyncGenerator[StreamEvent, None]:
        """
        订阅线程的事件流
        
        Yields:
            StreamEvent: 事件对象
        """
        queue = self._get_queue(thread_id)
        self._subscribers[thread_id] = self._subscribers.get(thread_id, 0) + 1
        
        try:
            while True:
                event = await queue.get()
                
                # 特殊事件：完成信号
                if event.event_type == EventType.STATUS and event.payload == "completed":
                    yield event
                    # Give client time to receive "completed" and close connection cleanly (avoiding onerror)
                    await asyncio.sleep(1.0)
                    break
                
                yield event
        finally:
            self._subscribers[thread_id] -= 1
            if self._subscribers[thread_id] <= 0:
                # 清理资源
                del self._subscribers[thread_id]
    
    def get_history(self, thread_id: str) -> list:
        """获取历史事件 (调试模式用)"""
        return self._event_history.get(thread_id, [])
    
    async def emit_status(
        self,
        thread_id: str,
        step_id: str,
        step_name: str,
        role: str,
        status: StatusPayload,
        data: Any = None
    ) -> None:
        """便捷方法：发送状态事件"""
        # payload保持简单字符串格式以兼容前端
        await self.emit(
            thread_id=thread_id,
            step_id=step_id,
            step_name=step_name,
            role=role,
            event_type=EventType.STATUS,
            payload=status.value,
            data=data
        )
    
    async def emit_message_chunk(
        self,
        thread_id: str,
        step_id: str,
        step_name: str,
        role: str,
        content: str
    ) -> None:
        """便捷方法：发送消息片段"""
        await self.emit(
            thread_id=thread_id,
            step_id=step_id,
            step_name=step_name,
            role=role,
            event_type=EventType.MESSAGE_CHUNK,
            payload=content
        )
    
    async def emit_complete(self, thread_id: str) -> None:
        """便捷方法：发送完成信号"""
        await self.emit(
            thread_id=thread_id,
            step_id="__graph__",
            step_name="workflow",
            role="engine",
            event_type=EventType.STATUS,
            payload="completed"
        )


# 全局单例
_event_relay: Optional[EventRelay] = None


def get_event_relay() -> EventRelay:
    """获取全局 EventRelay 实例"""
    global _event_relay
    if _event_relay is None:
        _event_relay = EventRelay()
    return _event_relay
