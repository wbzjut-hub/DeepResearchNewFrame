"""
Stream Router: SSE 流式输出路由模块

职责：
1. 提供 /stream/{thread_id} SSE 端点
2. 根据 ENABLE_STREAMING 切换流式/调试模式
3. 管理 SSE 连接生命周期
"""

import json
from typing import Optional
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse
from deerflow_next.core.events.event_relay import get_event_relay, EventType


router = APIRouter(prefix="/api", tags=["stream"])


async def _sse_generator(thread_id: str):
    """SSE 事件生成器"""
    relay = get_event_relay()
    
    async for event in relay.subscribe(thread_id):
        yield event.to_sse()


@router.get("/stream/{thread_id}")
async def stream_events(thread_id: str):
    """
    SSE 事件流端点
    
    根据 ENABLE_STREAMING 环境变量:
    - true: 返回 SSE 事件流
    - false: 返回 JSON 历史事件 (调试模式)
    
    Args:
        thread_id: 工作流线程 ID
        
    Returns:
        StreamingResponse (SSE) 或 JSONResponse (调试)
    """
    relay = get_event_relay()
    
    if relay.streaming_enabled:
        # 流式模式: SSE
        return StreamingResponse(
            _sse_generator(thread_id),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"  # Nginx 禁用缓冲
            }
        )
    else:
        # 调试模式: 返回历史事件
        history = relay.get_history(thread_id)
        return JSONResponse({
            "thread_id": thread_id,
            "streaming_enabled": False,
            "events": history
        })
