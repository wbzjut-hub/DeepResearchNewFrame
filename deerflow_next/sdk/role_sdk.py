"""
DeerFlow SDK Role 模块 (兼容层)

此模块保持向后兼容，实际实现已迁移到:
- sdk/action_base.py (BaseAction)
- sdk/role_base.py (BaseRole)
- sdk/types.py (类型定义)

新代码应直接从 sdk 导入:
    from deerflow_next.sdk import BaseRole, BaseAction, ExtendedParams
"""

import asyncio
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Type, Callable
from pydantic import BaseModel, Field
from fastapi import APIRouter, FastAPI
from sse_starlette.sse import EventSourceResponse

# === 导入新基类 ===
from deerflow_next.sdk.event_emitter import EventEmitterProtocol, NULL_EMITTER
from deerflow_next.sdk.types import ExtendedParams, ActionInput, ActionOutput, RoleInput, RoleOutput
from deerflow_next.sdk.action_base import BaseAction
from deerflow_next.sdk.role_base import BaseRole as NewBaseRole


# =============================================================================
# 兼容别名 (Backward Compatibility)
# =============================================================================

# Action 类 - 直接使用新基类
Action = BaseAction


# =============================================================================
# BaseRole 兼容层
# =============================================================================

class BaseRole(NewBaseRole):
    """
    角色基类 (兼容层)
    
    保持与旧代码的兼容性，同时支持新的类型化接口。
    
    新代码应使用 sdk.role_base.BaseRole。
    """
    
    def __init__(self, name: str = None, description: str = None, actions: List[Type[BaseAction]] = None):
        """
        初始化 Role (兼容旧的构造函数签名)
        
        Args:
            name: 角色名称
            description: 角色描述
            actions: Action 类列表
        """
        # 设置实例属性
        if name:
            self.name = name
        if description:
            self.description = description
        if actions:
            self._actions = actions
        else:
            self._actions = []
        
        # 调用父类初始化
        super().__init__()
        
        # FastAPI Integration (保持兼容)
        self.router = APIRouter()
        self._setup_routes()
    
    def set_actions(self, actions: List[Type[BaseAction]]):
        """设置 Action 列表 (兼容旧方法)"""
        self._actions = actions
    
    def define_actions(self) -> List[Type[BaseAction]]:
        """实现抽象方法: 返回 Action 列表"""
        return self._actions
    
    # === FastAPI 路由 (保持兼容，未来可移除) ===
    
    def _setup_routes(self):
        @self.router.post("/run")
        async def run_endpoint(payload: Dict[str, Any]):
            return await self.react(payload)

        @self.router.get("/stream")
        async def stream_endpoint(step_id: str):
            pass

    async def _event_generator(self, step_id: str):
        yield {"event": "ping", "data": "connected"}

    def create_app(self) -> FastAPI:
        """生成独立的 FastAPI App，用于 Sidecar 部署"""
        app = FastAPI(title=self.name, description=self.description)
        app.include_router(self.router)
        return app


# =============================================================================
# 导出
# =============================================================================

__all__ = [
    # 兼容导出
    "Action",
    "BaseRole",
    
    # 重新导出新类型
    "ExtendedParams",
    "ActionInput",
    "ActionOutput",
    "RoleInput",
    "RoleOutput",
    
    # 事件相关
    "EventEmitterProtocol",
    "NULL_EMITTER",
]

