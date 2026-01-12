"""
GeneralReportGraph - 通用报告生成 Graph

基于 HybridGraph 模式：
- L1 主干骨架：Outline -> Decompose -> Merge -> Polish
- L2 动态扩展：Decompose 裂变为多个章节任务 (chapter_planner -> researcher -> decide)
- L3 迭代扩展：chapter_planner.decide_next 可返回 JSONPlan 进一步裂变
"""

from typing import Dict, Any, List, Optional

from deerflow_next.sdk import BaseGraph, ExpansionMode
from deerflow_next.core.types import Step


class GeneralReportGraph(BaseGraph):
    """
    通用报告生成 Graph
    
    骨架流程 (L1)：
    1. outline (OutlineSpecialist) - 生成大纲
    2. decompose (TaskManager) - 任务拆解，裂变为多章节
    3. merge (Editor) - 汇聚所有章节
    4. polish (Editor) - 最终润色
    
    章节流程 (L2，由 decompose 裂变产生)：
    - chapter_planner.plan_chapter - 规划研究策略
    - researcher - 执行研究
    - chapter_planner.decide_next - 评估并决定后续
    
    迭代流程 (L3，由 decide_next 动态产生)：
    - 可返回更多 researcher 或其他角色任务
    """
    
    # === 元信息 ===
    name = "general_report_graph"
    description = "通用报告生成 Graph (General Report Generation)"
    category = "report"
    version = "2.0.0"
    scenario_type = "general"
    
    # =========================================================================
    # L1: 主干骨架
    # =========================================================================
    
    def define_backbone(self) -> List[Step]:
        """
        定义 L1 主干骨架
        
        流程：Outline -> Decompose -> Merge -> Polish
        """
        return [
            Step(
                id="outline",
                role_type="outline_specialist",
                description="生成研究大纲",
                input_mapping={"topic": "$.context.topic"},
                output_mapping={"$.context.outline": "output"},
            ),
            Step(
                id="decompose",
                role_type="task_manager",
                description="任务拆解 (产生 chapter_planner 子任务)",
                dependencies=["outline"],
                input_mapping={"outline": "$.context.outline"},
                output_mapping={"$.context.task_plan": "output"},
                is_graph_extension=True,  # L1 扩展点
            ),
            Step(
                id="merge",
                role_type="editor",
                description="汇聚章节",
                # 依赖会被动态重定向到 L2/L3 叶子节点
                input_mapping={"all_parts": "$.context.chapters"},
                output_mapping={"$.context.draft": "output"},
            ),
            Step(
                id="polish",
                role_type="editor",
                description="最终润色",
                dependencies=["merge"],
                input_mapping={"text": "$.context.draft", "mode": "polish"},
                output_mapping={"$.context.final_report": "output"},
            ),
        ]
    
    def get_expansion_points(self) -> List[str]:
        """
        声明所有扩展点
        
        - decompose: L1 -> L2 裂变 (多章节)
        - *-decide: L2 -> L3 迭代裂变 (chapter_planner.decide_next 动态产生)
        
        注意: *-decide 是动态 ID，会在运行时匹配
        """
        return ["decompose"]  # 静态扩展点
    
    def is_expansion_point(self, step_id: str) -> bool:
        """
        检查节点是否是扩展点
        
        扩展场景:
        1. decompose (静态 L1 扩展点)
        2. *-decide (动态 L2 扩展点，由 chapter_planner.decide_next 产生)
        """
        # 静态扩展点
        if step_id in self.get_expansion_points():
            return True
        
        # 动态扩展点: 所有 chapter_planner.decide_next 步骤
        if step_id.endswith("-decide"):
            return True
        
        return False
    
    # =========================================================================
    # L2/L3: 动态扩展
    # =========================================================================
    
    def get_expansion_mode(self, step_id: str, step_result: Dict) -> str:
        """
        根据 Role 输出决定扩展模式
        
        - decompose: 根据 chapters 数量决定 FISSION/LINEAR
        - *-decide: 根据 plan.steps 决定是否继续扩展
        """
        if isinstance(step_result, dict):
            # 检查 steps 或 plan.steps
            steps = step_result.get("steps") or step_result.get("plan", {}).get("steps", [])
            
            # 也检查 subtask_plan 格式 (task_manager 输出)
            if not steps:
                subtask_plan = step_result.get("subtask_plan", {})
                steps = subtask_plan.get("steps", [])
            
            if steps:
                if len(steps) > 1:
                    return ExpansionMode.FISSION  # 多任务裂变
                elif len(steps) == 1:
                    return ExpansionMode.LINEAR   # 单任务线性
        
        return ExpansionMode.NONE
    
    def get_merge_point_for(self, expansion_point_id: str) -> Optional[str]:
        """
        获取扩展点对应的汇聚节点
        
        - decompose -> merge (L1 级别)
        - *-decide -> 无 (L2/L3 级别，直接汇入上层)
        """
        if expansion_point_id == "decompose":
            return "merge"  # L1 扩展汇聚到 merge
        
        # L2/L3 的 decide 节点不需要额外汇聚
        return None
    
    # =========================================================================
    # 状态契约
    # =========================================================================
    
    def get_required_context_keys(self) -> List[str]:
        """GeneralReportGraph 需要 topic 字段"""
        return ["topic"]
    
    # =========================================================================
    # 生命周期钩子
    # =========================================================================
    
    def on_before_run(self, state):
        """执行前：验证 topic 存在"""
        if not state.context.get("topic"):
            raise ValueError("GeneralReportGraph requires 'topic' in context")
        return state
    
    def on_after_run(self, state):
        """执行后：可添加后处理逻辑"""
        return state


# =============================================================================
# 导出
# =============================================================================

__all__ = ["GeneralReportGraph"]
