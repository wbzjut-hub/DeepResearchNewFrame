"""
DeerFlow SDK 核心类型定义

定义 Role、Action、Tool 共用的标准化数据类型。
"""

from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field
from datetime import datetime


# =============================================================================
# 扩展参数容器 (Extension Parameters Container)
# =============================================================================

class ExtendedParams(BaseModel):
    """
    扩展参数容器
    
    用于携带可选的额外参数，避免频繁修改函数签名。
    
    使用示例:
        extended = ExtendedParams(params={"recursion_depth": 1, "rationale": "..."})
        depth = extended.get("recursion_depth", 0)
        if extended.has("rationale"):
            print(extended.get("rationale"))
    """
    params: Dict[str, Any] = Field(default_factory=dict)
    
    def get(self, key: str, default: Any = None) -> Any:
        """获取扩展参数，不存在则返回默认值"""
        return self.params.get(key, default)
    
    def has(self, key: str) -> bool:
        """检查扩展参数是否存在"""
        return key in self.params
    
    def set(self, key: str, value: Any) -> None:
        """设置扩展参数"""
        self.params[key] = value
    
    def merge(self, other: Dict[str, Any]) -> "ExtendedParams":
        """合并其他参数，返回新实例"""
        merged = self.params.copy()
        merged.update(other)
        return ExtendedParams(params=merged)
    
    def __bool__(self) -> bool:
        """空判断"""
        return len(self.params) > 0


# =============================================================================
# Action 输入/输出类型 (Action I/O Types)
# =============================================================================

class ActionInput(BaseModel):
    """
    Action 标准输入基类
    
    子类应继承并定义具体的必填字段。
    
    示例:
        class SearchActionInput(ActionInput):
            query: str
            max_results: int = 5
    """
    extended: ExtendedParams = Field(default_factory=ExtendedParams)
    
    class Config:
        extra = "allow"  # 允许额外字段，兼容 **kwargs


class ActionOutput(BaseModel):
    """
    Action 标准输出基类
    
    子类可继承并定义具体的输出字段。
    """
    success: bool = True
    error: Optional[str] = None
    data: Dict[str, Any] = Field(default_factory=dict)
    extended: ExtendedParams = Field(default_factory=ExtendedParams)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典，用于 working_memory 更新"""
        result = self.data.copy()
        if self.extended:
            result["_extended"] = self.extended.params
        return result


# =============================================================================
# Role 输入/输出类型 (Role I/O Types)
# =============================================================================

class RoleInput(BaseModel):
    """
    Role 标准输入
    
    包含步骤元信息和业务参数。
    """
    step_id: str = ""
    role_type: str = ""
    params: Dict[str, Any] = Field(default_factory=dict)
    extended: ExtendedParams = Field(default_factory=ExtendedParams)
    
    class Config:
        extra = "allow"


class RoleOutput(BaseModel):
    """
    Role 标准输出
    
    包含执行结果和可选的图扩展请求。
    """
    success: bool = True
    error: Optional[str] = None
    data: Dict[str, Any] = Field(default_factory=dict)
    extensions: Optional[List[Dict[str, Any]]] = None  # 图扩展请求 (steps)
    extended: ExtendedParams = Field(default_factory=ExtendedParams)
    
    # 执行元信息
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = self.data.copy()
        if self.extensions:
            result["steps"] = self.extensions
        if self.extended:
            result["_extended"] = self.extended.params
        return result


# =============================================================================
# Tool 输入/输出类型 (Tool I/O Types - 用于装饰器增强)
# =============================================================================

class ToolOutput(BaseModel):
    """
    Tool 标准输出
    
    装饰器可将普通返回值包装为此类型。
    """
    success: bool = True
    error: Optional[str] = None
    data: Any = None
    extended: ExtendedParams = Field(default_factory=ExtendedParams)
    
    # 元信息
    tool_name: str = ""
    execution_time_ms: float = 0.0


# =============================================================================
# 元数据类型 (Metadata Types)
# =============================================================================

class StepMeta(BaseModel):
    """
    步骤元数据
    
    通过 _meta 字段传递给 Action。
    """
    step_id: str
    thread_id: str
    role_type: str
    dependencies: List[str] = Field(default_factory=list)


# =============================================================================
# 导出
# =============================================================================

__all__ = [
    "ExtendedParams",
    "ActionInput",
    "ActionOutput", 
    "RoleInput",
    "RoleOutput",
    "ToolOutput",
    "StepMeta",
]
