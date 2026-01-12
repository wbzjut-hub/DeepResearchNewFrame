"""
DeerFlow SDK 工具装饰器

将普通函数转换为带有 Schema 的工具对象。
支持扩展参数 (ExtendedParams)。
"""

import inspect
import functools
import asyncio
from typing import Type, Callable, Any, Dict, Optional, List
from pydantic import BaseModel, create_model

from deerflow_next.sdk.types import ExtendedParams, ToolOutput


# =============================================================================
# 工具装饰器 (Tool Decorator)
# =============================================================================

def tool(
    name: Optional[str] = None, 
    description: Optional[str] = None,
    timeout: float = 30.0,
    max_retries: int = 0
):
    """
    将普通函数转换为带有 Schema 的工具对象。
    
    支持扩展参数: 通过 _extended 参数传递额外参数。
    
    使用示例:
    
        @tool(name="search", description="搜索网络")
        async def search(query: str, max_results: int = 5) -> Dict:
            return await call_api(query, max_results)
        
        # 调用时传递扩展参数
        result = await search.run(
            query="量子计算",
            _extended={"source": "tavily", "include_domains": ["arxiv.org"]}
        )
    
    Args:
        name: 工具名称 (默认使用函数名)
        description: 工具描述 (默认使用函数 docstring)
        timeout: 执行超时时间 (秒)
        max_retries: 最大重试次数
    """
    def decorator(func: Callable) -> "Tool":
        tool_name = name or func.__name__
        tool_desc = description or func.__doc__ or "No description provided."
        
        # 1. 提取参数 Schema
        sig = inspect.signature(func)
        params = {}
        for param_name, param in sig.parameters.items():
            if param_name == "self": 
                continue
            if param_name == "_extended":  # 跳过扩展参数
                continue
            
            annotation = param.annotation
            if annotation == inspect.Parameter.empty:
                annotation = Any
            
            default = ... if param.default == inspect.Parameter.empty else param.default
            params[param_name] = (annotation, default)
        
        # 2. 动态创建 Input Model
        input_model = create_model(f"{tool_name}_Input", **params)
        
        return Tool(
            name=tool_name,
            description=tool_desc,
            func=func,
            input_schema=input_model,
            timeout=timeout,
            max_retries=max_retries
        )
    
    return decorator


# =============================================================================
# 工具包装器 (Tool Wrapper)
# =============================================================================

class Tool(BaseModel):
    """
    工具的具体实现封装
    
    封装函数并提供:
    - Schema 生成
    - 扩展参数支持
    - 超时控制
    - 重试机制
    - 管理台元信息
    """
    name: str
    description: str
    func: Callable
    input_schema: Type[BaseModel]
    timeout: float = 30.0
    max_retries: int = 0
    
    # 管理台支持
    category: str = "default"          # 分类 (search, file, api, etc.)
    tags: List[str] = []               # 标签
    icon: str = "🔧"                   # 图标
    is_enabled: bool = True            # 是否启用
    
    model_config = {"arbitrary_types_allowed": True}
    
    async def run(self, **kwargs) -> Any:
        """
        执行工具
        
        Args:
            **kwargs: 工具参数
            _extended: 可选的扩展参数字典
            
        Returns:
            工具执行结果
        """
        # 提取扩展参数
        extended_raw = kwargs.pop("_extended", {})
        extended = ExtendedParams(params=extended_raw) if isinstance(extended_raw, dict) else extended_raw
        
        # 执行 (带重试)
        last_error = None
        attempts = self.max_retries + 1
        
        for attempt in range(attempts):
            try:
                # 检查是否是异步函数
                if asyncio.iscoroutinefunction(self.func):
                    result = await asyncio.wait_for(
                        self.func(**kwargs, _extended=extended) if self._accepts_extended() else self.func(**kwargs),
                        timeout=self.timeout
                    )
                else:
                    # 同步函数
                    result = self.func(**kwargs, _extended=extended) if self._accepts_extended() else self.func(**kwargs)
                
                return result
                
            except asyncio.TimeoutError:
                last_error = f"执行超时 ({self.timeout}s)"
                if attempt < attempts - 1:
                    continue
            except Exception as e:
                last_error = str(e)
                if attempt < attempts - 1:
                    continue
        
        # 所有重试失败
        return ToolOutput(
            success=False,
            error=last_error,
            tool_name=self.name
        ).model_dump()
    
    def run_sync(self, **kwargs) -> Any:
        """同步执行 (兼容旧代码)"""
        # 提取扩展参数
        extended_raw = kwargs.pop("_extended", {})
        
        if asyncio.iscoroutinefunction(self.func):
            raise RuntimeError(f"Tool {self.name} 是异步函数，请使用 await run() 调用")
        
        return self.func(**kwargs)
    
    def _accepts_extended(self) -> bool:
        """检查函数是否接受 _extended 参数"""
        sig = inspect.signature(self.func)
        return "_extended" in sig.parameters or any(
            p.kind == inspect.Parameter.VAR_KEYWORD 
            for p in sig.parameters.values()
        )
    
    @property
    def json_schema(self) -> Dict[str, Any]:
        """返回兼容 OpenAI Function Calling 的 Schema"""
        return self.input_schema.model_json_schema()
    
    def get_metadata(self) -> Dict[str, Any]:
        """
        获取工具完整元信息 (用于管理台展示)
        
        Returns:
            Dict: 包含所有可展示信息的字典
        """
        return {
            # 基础信息
            "name": self.name,
            "description": self.description,
            
            # 配置
            "timeout": self.timeout,
            "max_retries": self.max_retries,
            
            # 分类信息
            "category": self.category,
            "tags": self.tags,
            "icon": self.icon,
            
            # 状态
            "is_enabled": self.is_enabled,
            
            # Schema
            "schema": self.json_schema
        }
    
    def get_summary(self) -> Dict[str, Any]:
        """
        获取工具摘要信息 (用于列表展示)
        """
        return {
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "icon": self.icon,
            "is_enabled": self.is_enabled,
        }



# =============================================================================
# 资产管理器 (Artifact Manager)
# =============================================================================

class ArtifactManager:
    """
    负责将生成的二进制文件 (PDF, Image) 保存到 storage/ 目录，
    并返回 file:// URL。
    """
    @staticmethod
    def save(content: bytes, filename: str, trace_id: str, step_id: str) -> str:
        # path = f"storage/artifacts/{trace_id}/{step_id}/{filename}"
        # write file..
        # return f"file://{abs_path}"
        return f"file://mock/path/to/{filename}"


# =============================================================================
# 导出
# =============================================================================

__all__ = [
    "tool",
    "Tool",
    "ArtifactManager",
]

