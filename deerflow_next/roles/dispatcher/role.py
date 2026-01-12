"""
dispatcher 角色

负责触发动态图扩展，将子任务计划转换为实际执行步骤。
"""

from typing import Dict, Any, List, Type
from deerflow_next.sdk import BaseRole, BaseAction, ActionInput, ActionOutput


# =============================================================================
# Action 定义
# =============================================================================

class DispatchAction(BaseAction):
    """
    Action: 动态分发 (Pass-through for Graph Expansion)
    
    接收 SubTaskPlan，直接返回以触发 Engine 的 Dynamic Expansion。
    """
    name = "dispatch_plan"
    
    async def execute(self, input: ActionInput) -> ActionOutput:
        """
        接收 SubTaskPlan，直接返回以触发 Engine 的 Dynamic Expansion
        """
        # 使用 model_dump() 获取所有字段（包括 extra 字段）
        inputs = input.model_dump() if hasattr(input, 'model_dump') else input.__dict__
        plan_data = inputs.get("plan_data")
        
        if not plan_data:
            self.log("错误: 未收到 Plan 数据！")
            return self.make_output(data={"output": None}, success=False, error="未收到 Plan 数据")
        
        step_count = len(plan_data.get("steps", [])) if isinstance(plan_data, dict) else 0
        self.log(f"确认计划: 包含 {step_count} 个动态步骤。")
        self.log("请求引擎执行动态注入 (Graph Injection)...")
        
        # 返回 output，GraphEngine 会捕获并展开图
        return self.make_output(data={"output": plan_data})


# =============================================================================
# Role 定义
# =============================================================================

class Dispatcher(BaseRole):
    """
    角色: 调度员 (负责触发动态图扩展)
    """
    name = "dispatcher"
    description = "负责将静态规划转换为动态图执行。"
    category = "orchestration"
    tags = ["dispatch", "graph", "expansion"]
    icon = "🚀"
    
    def define_actions(self) -> List[Type[BaseAction]]:
        return [DispatchAction]
    
    def define_tools(self) -> List[str]:
        return []  # 不使用外部工具
